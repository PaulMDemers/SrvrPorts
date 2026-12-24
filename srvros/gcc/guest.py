"""Prepare source-only GCC native cc1 and cc1plus builds for SrvrOS."""
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
import headers


HERE = Path(__file__).resolve().parent
PINS = {
    'core': '3b29aba3d90525d6cc4fcc2e0b99ac9f65a5cda488937346c2c742647b8b2f3b93644bfef801eda358945f9beef6a2cd108bb43071d0b13dce384f282921a7ca',
    'g++': '916966ecaf5e7554b682b230d9969e3caed1c8e83c42f3f26d407470c8def6d9dbdedb05b5dd786c1c328f5cffa77102a38dda591a24ccb726d624fb76401527',
}


def vendored(component):
    from hashlib import sha512
    file = HERE.parents[1] / 'upstream/gcc' / f'gcc-{component}-4.2.4.tar.bz2'
    if sha512(file.read_bytes()).hexdigest() != PINS[component]:
        raise SystemExit(f'GCC {component} archive mismatch')
    return file


def targets(generated):
    def sources(key):
        result = []
        for obj in generated[f'gcc/{key}.objects'].decode().split():
            if obj == 'tree-nomudflap.o':
                continue  # provided by the frontend's tree-mudflap
            obj = {'i386.o': 'config/i386/i386.o',
                   'host-linux.o': 'host-default.o'}.get(obj, obj)
            result.append('gcc/' + obj[:-2] + '.c')
        return result

    gcc = sources('c')
    cpp = sources('cp')
    backend = sources('backend')
    libraries = {
        'libcpp': ('charset directives errors expr files identifiers init lex line-map macro mkdeps '
                   'pch symtab traditional'),
        'libdecnumber': 'decContext decNumber decimal128 decimal32 decimal64 decUtility',
        'libiberty': ('alloca concat cplus-dem dyn-string fibheap fopen_unlocked getpwd getruntime '
                      'hashtab hex lbasename md5 obstack partition physmem safe-ctype splay-tree '
                      'strsignal xmalloc xmemdup xstrdup xstrerror cp-demangle xexit')
    }
    common = backend + [x for x in gcc if x in cpp and x not in backend]
    return {
        **{sub: [sub + '/' + stem + '.c' for stem in names.split()]
           for sub, names in libraries.items()},
        'backend': common,
        'c': [x for x in gcc if x not in common],
        'cp': [x for x in cpp if x not in common],
    }


def recipes(dest, groups, live=False, second=False):
    # Keep below the guest shell's 256-byte lines and argument limit.
    cc = 'cc' if live else '/build/sdk/bootstrap/workcc'
    lines = ['set -e']
    if live:
        # Refresh command lookup in shells predating inherited PATH support.
        lines.append('export PATH=$PATH')
    # Reuse the intermediate filenames to keep the volatile workspace small.
    # The first-stage drivers and front ends remain intact in the parent.
    output = ''
    linker = cc
    if second:
        output = 'stage2/'
        lines.extend(['export SRVROS_GCC_ROOT=$PWD', 'mkdir stage2',
                      'echo GCC_STAGE2_START'])
        cc = './gcc -fuse-ld=bfd -std=gnu89'
        linker = '/out/local/bin/gld'
    number = 0

    def merge(objs, out):
        nonlocal number
        while len(objs) > 10:
            merged = []
            for i in range(0, len(objs), 10):
                part = f'p{number}.o'
                number += 1
                lines.append(f'{linker} -r -o {part} ' + ' '.join(objs[i:i + 10]))
                merged.append(part)
            objs = merged
        lines.append(f'{linker} -r -o {out}.o ' + ' '.join(objs))

    for group, files in groups.items():
        lines.append('echo GCC_BUILD_' + group)
        objs = []
        for path in files:
            if path.startswith('gcc/'):
                flags = '-DIN_GCC -Isrc/gcc -Isrc/include -Isrc/libcpp/include -Isrc/libdecnumber'
                if path.startswith('gcc/cp/'):
                    flags += ' -Isrc/gcc/cp'
            else:
                flags = f'-Isrc/{group} -Isrc/include'
                if group == 'libcpp':
                    flags += ' -Isrc/libcpp/include'
            obj = f'u{number}.o'
            if number % 25 == 0:
                lines.append(f'echo GCC_UNIT_{number}')
            number += 1
            lines.append(f'{cc} -DHAVE_CONFIG_H {flags} -c -o {obj} src/{path}')
            objs.append(obj)
        merge(objs, group)
        if group in ('c', 'cp'):
            name = 'cc1' if group == 'c' else 'cc1plus'
            heap = ' /build/devkit-alloc.o ../gen-stdio.o' if live else ''
            lines.append(f'{cc} -o {output}{name} {group}.o backend.o libcpp.o libdecnumber.o libiberty.o{heap}')
            lines.append(f'echo GCC_LINKED_{name}')
    driver = cc + (' -DSRVRPORTS' if live else '')
    if second:
        # The SrvrOS launcher uses C99 loop declarations.
        driver = './gcc -fuse-ld=bfd -std=gnu99 -DSRVRPORTS'
    lines.extend([f'{cc} -c -o {output}support.o support.c', f'{driver} -o {output}gcc driver.c',
                  f'{driver} -o {output}g++ driver.c'])
    if second:
        for name in ('app.ld', 'smoke.sh', 'probe.c', 'multiply.c', 'probe.cpp', 'container.cpp'):
            lines.append(f'cp {name} stage2/{name}')
        for folder in ('include', 'cxx'):
            for path in sorted((dest / folder).rglob('*')):
                rel = path.relative_to(dest)
                if path.is_file():
                    lines.append(f'mkdir -p stage2/{rel.parent}')
                    lines.append(f'cp {rel} stage2/{rel}')
        lines.extend(['cd stage2', 'export SRVROS_GCC_ROOT=$PWD', 'sh smoke.sh',
                      './gcc -fuse-ld=bfd -O2 -o gnu-test probe.c', './gnu-test',
                      'echo GCC_STAGE2_OK'])
    if any(len(s) >= 256 or len(s.split()) > 16 for s in lines):
        raise SystemExit('GCC build recipe exceeds guest command limits')
    (dest / ('stage2.sh' if second else 'build.sh')).write_text('\n'.join(lines) + '\n')


def iterative_tree_marker(path):
    # The generated scanner has a 2768-byte frame when built by TinyCC.
    # Keep GCC's language-specific chain marking and field scanner intact.
    # Schedule each newly marked chain once and finish all work before
    # returning to the root walker, which next processes weak references.
    text = path.read_text()
    marker = 'void\ngt_ggc_mx_lang_tree_node (void *x_p)\n{\n'
    head, sep, tail = text.partition(marker)
    mark, loop, scan = tail.partition('  while (x != xlimit)\n')
    if not sep or not loop or 'while (ggc_test_and_set_mark (xlimit))' not in mark or '}' in mark:
        raise SystemExit('unexpected GCC tree marker in ' + str(path))
    path.write_text(head + '''/* SrvrOS: bound the stack used by recursive language-tree edges.  */
static void srvr_scan_tree_chain (union lang_tree_node *, union lang_tree_node *);

''' + marker + '''  struct chain {
    union lang_tree_node *first, *limit;
  };
  static struct chain *pending;
  static size_t count, capacity;
  static int scanning;
''' + mark + '''  if (x == xlimit)
    return;
  if (count == capacity)
    {
      capacity = capacity ? capacity * 2 : 64;
      pending = XRESIZEVEC (struct chain, pending, capacity);
    }
  pending[count].first = x;
  pending[count++].limit = xlimit;
  if (scanning)
    return;

  scanning = 1;
  while (count)
    {
      --count;
      srvr_scan_tree_chain (pending[count].first, pending[count].limit);
    }
  scanning = 0;
}

static void
srvr_scan_tree_chain (union lang_tree_node *x, union lang_tree_node *xlimit)
{
''' + loop + scan)


def adapt(dest):
    for name in ('gt-cp-tree.h', 'gt-c-decl.h'):
        iterative_tree_marker(dest / 'gcc' / name)

    def replace(name, match, change):
        path = dest / name
        text = path.read_text()
        if text.count(match) != 1:
            raise SystemExit('unexpected GCC source in ' + name)
        path.write_text(text.replace(match, change))

    # Keep GCC's portable bitmap counter when GCC itself compiles this
    # source. Its builtin lowers to __popcountdi2, absent from the C SDK.
    replace('gcc/bitmap.c', '#if GCC_VERSION < 3400', '#if 1')
    replace('gcc/bitmap.c', '#if GCC_VERSION >= 3400', '#if 0')

    # The offline profile can include interfaces absent from the SDK.
    # The live profile already omits these macros.
    omit = ('ICONV|LANGINFO|LC_MESSAGES|_UNLOCKED|GETRUSAGE|SYS_FILE_H|MINCORE|MEMORY_H|'
            'SYS_ERRLIST|SYS_SIGLIST|STRSIGNAL|WCSWIDTH|ALLOCA_H|LIBINTL|SBRK|SYS_MOUNT_H|'
            'PTRACE|FCNTL64|STDIO_EXT_H|__FSETLOCKING|GAS_MAX_SKIP_P2ALIGN')
    for name in ('gcc/auto-host.h', 'libcpp/config.h', 'libiberty/config.h', 'libdecnumber/config.h'):
        path = dest / name
        text = re.sub(r'^#define HAVE_.*?(?:' + omit + r').*?$', '', path.read_text(), flags=re.M)
        path.write_text(text)
    with (dest / 'gcc/auto-host.h').open('a') as config:
        config.write('''
#define TARGET_NAME "x86_64-srvros"
#define PID_TYPE "long int"
#define GCC_INCLUDE_DIR "/fat/sdk/include"
#define STANDARD_INCLUDE_DIR "/fat/sdk/include"
#define PREFIX "/fat/sdk"
#define BASEVER "4.2.4"
#define DATESTAMP ""
#define DEVPHASE ""
#define LOCALEDIR "/fat/share/locale"
''')
    # Releasing single pages from GGC's large mappings fragments the
    # process's 512 mmap regions. Use GCC's existing malloc page groups
    # only for this translation unit, keeping mmap for other purposes.
    replace('gcc/ggc-page.c', '/* Prefer MAP_ANON(YMOUS)',
            '#undef HAVE_MMAP_ANON\n#undef HAVE_MMAP_DEV_ZERO\n\n/* Prefer MAP_ANON(YMOUS)')
    replace('gcc/version.c', '#include "version.h"', '#include "config.h"\n#include "version.h"')
    replace('gcc/version.c', '#define VERSUFFIX ""', '#define VERSUFFIX " (SrvrOS)"')
    replace('gcc/version.c', 'http://gcc.gnu.org/bugs.html', 'https://github.com/PaulMDemers/SrvrPorts/issues')
    replace('gcc/config/i386/i386.c', 'const struct attribute_spec ix86_attribute_table[];',
            'extern const struct attribute_spec ix86_attribute_table[];')
    replace('gcc/config/i386/linux64.h', 'LINUX_TARGET_OS_CPP_BUILTINS();', 'builtin_define ("__srvros__");')
    replace('gcc/config/i386/linux64.h', 'x86-64 Linux/ELF', 'x86-64 SrvrOS ELF')
    replace('libcpp/macro.c', 'char *str = asctime (tb);', r'''char str[64];
                    if (!strftime (str, sizeof str, "%a %b %e %H:%M:%S %Y\n", tb))
                      strcpy(str, "??? ??? ?? ??:??:?? ????\n");''')
    # TinyCC spells the imm64 to register form movq. Its encoder emits
    # the same 64-bit immediate as GNU as would for movabsq.
    replace('gcc/insn-output.c', r'return "movabs{q}\t{%1, %0|%0, %1}";',
            r'return "mov{q}\t{%1, %0|%0, %1}";')
    replace('gcc/insn-output.c', '"{cltq|cdqe}"', r'"movs{lq|x}\t{%1,%0|%0, %1}"')
    table = dest / 'gcc/insn-output.c'
    text = table.read_text()
    if text.count('"sal{') != 54:
        raise SystemExit('unexpected GCC shift templates')
    table.write_text(text.replace('"sal{', '"shl{'))
    replace('gcc/config/elfos.h', r'"\t.zero\t"', r'"\t.space\t"')
    replace('gcc/config/i386/att.h', r'"\t.value\t"', r'"\t.word\t"')
    # Static zero-initialized variables need real BSS labels. TinyCC lacks .local.
    replace('gcc/varasm.c', 'return lcomm_section;', 'return bss_section;')
    replace('gcc/varasm.c', 'const char *section = ".ctors";', 'const char *section = ".init_array";')
    replace('gcc/varasm.c', 'const char *section = ".dtors";', 'const char *section = ".fini_array";')
    # The bootstrap doesn't build or load host-dependent PCH files.
    replace('gcc/c-pch.c', 'if (!pch_file)\n    return;', '''if (!pch_file)
    return;
  fatal_error ("SrvrOS precompiled headers are disabled");''')
    replace('gcc/c-pch.c', '  /* Perform a quick test of whether this is a valid',
            '  return 2; /* No PCH in SrvrOS. */\n  /* Perform a quick test of whether this is a valid')
    with (dest / 'gcc/c-pch.c').open('a') as output:
        output.write('\nconst unsigned char executable_checksum[16] = "SrvrOS 4.2.4";\n')


def app_script(source=None):
    # Use the same high image base as the large developer SDK applications.
    script = (source or HERE.parents[2] / 'userspace/app.ld').read_text()
    if script.count('. = 0x500000;') != 1:
        raise SystemExit('unexpected SrvrOS application linker script')
    script = script.replace('. = 0x500000;', '. = 0x1000000;')
    # BFD can put a zero-sized PT_LOAD at address zero and an unaligned
    # file offset. SrvrOS checks page congruence even on empty segments.
    # Keep both sections present for programs without constants or globals.
    for name in ('rodata', 'data'):
        marker = f'*(.{name}*)'
        if script.count(marker) != 1:
            raise SystemExit('unexpected application section ' + name)
        script = script.replace(marker, marker + '\n        BYTE(0)')
    return script


def selection(groups):
    wanted = {f for files in groups.values() for f in files}
    wanted.add('gcc/gcov-io.c')
    includes = headers.selection()
    header_dirs = {'gcc', 'gcc/cp', 'include', 'libcpp', 'libcpp/include', 'libdecnumber', 'libiberty'}
    for group, names in (('gcc/config', 'dbxelf elfos svr4 linux'),
                         ('gcc/config/i386', 'biarch64 i386 unix att x86-64 linux64 i386-protos')):
        wanted.update(group + '/' + n + '.h' for n in names.split())

    def selected(path):
        return (str(path) in wanted or path.name.startswith('COPYING') or
                (str(path.parent) in header_dirs and path.suffix in ('.h', '.def')))

    return wanted, includes, selected


def stage(dest):
    import tarfile
    from hashlib import sha256
    generated_archive = HERE / 'x86-64.tar.xz'
    if sha256(generated_archive.read_bytes()).hexdigest() != 'a08a454528e4ceb545581208fee6f956ae8e5ac56dc4749f3df8014b79e8f213':
        raise SystemExit('GCC generated source archive mismatch')
    with tarfile.open(generated_archive) as archive:
        generated = {m.name: archive.extractfile(m).read() for m in archive}
    groups = targets(generated)
    wanted, includes, selected = selection(groups)

    def write(path, data):
        target = dest / 'src' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    for component in PINS:
        with tarfile.open(vendored(component), 'r:bz2') as archive:
            for entry in archive:
                if not entry.isfile():
                    continue
                path = Path(entry.name).relative_to('gcc-4.2.4')
                if selected(path) or str(path) in includes:
                    data = archive.extractfile(entry).read()
                    if selected(path):
                        write(path, data)
                    if str(path) in includes:
                        target = dest / includes.pop(str(path))
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(data)
    if includes:
        raise SystemExit(f'missing GCC support headers {includes}')
    headers.configure(dest)
    for file, data in generated.items():
        if selected(Path(file)) and not Path(file).name.startswith('cs-'):
            write(file, data)
    for path in wanted:
        if not (dest / 'src' / path).is_file():
            raise SystemExit('missing source ' + path)
    for file in ('driver.c', 'support.c', 'probe.c', 'probe.cpp', 'container.cpp', 'smoke.sh',
                 'port.sh', 'multiply.c', 'gnu.sh', 'gnu.c', 'gnu.cpp', 'gnu.h'):
        (dest / file).write_bytes((HERE / file).read_bytes())
    (dest / 'app.ld').write_text(app_script())
    adapt(dest / 'src')
    recipes(dest, groups)


if __name__ == '__main__':
    stage(Path(sys.argv[1]).resolve())
