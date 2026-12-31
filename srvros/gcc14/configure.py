"""Configure the single x86-64 target from unmodified GCC release sources."""
from pathlib import Path
import re
import shutil
import sys

from recognizer import PARTS
from target import LANGUAGES, LIBS, VERSION, read

SRC = Path('../src')
GCC = SRC / 'gcc'
SDK = Path('../sdk')
CC = '../sdk/bin/clang++'
LD = '../sdk/bin/gld'
AWK = '../sdk/bin/awk'


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError('unexpected input in ' + str(path))
    path.write_text(text.replace(old, new))


def configure(cfg):
    if (GCC / 'BASE-VER').read_text().strip() != VERSION:
        raise ValueError('wrong source release')
    Path('include').mkdir(exist_ok=True)
    for name in ('stddef', 'stdarg', 'stdbool', 'float', 'stdalign', 'stdatomic', 'stdnoreturn',
                 'stdckdint', 'iso646'):
        shutil.copyfile(GCC / 'ginclude' / (name + '.h'), Path('include') / (name + '.h'))
    shutil.copyfile(GCC / 'ginclude/stdint-gcc.h', Path('include/stdint.h'))
    for lib in ('gcc', *LIBS):
        defines = {line.split()[0]: line for line in cfg[lib]}

        def expand(m):
            name = m.group(1)
            return '#define ' + defines.pop(name) if name in defines else ''

        body = re.sub(r'^#undef (\w+)$', expand, (SRC / lib / 'config.in').read_text(), flags=re.M)
        if defines:
            raise ValueError('unused defines ' + str(defines))
        dest = Path('auto-host.h') if lib == 'gcc' else Path(lib) / 'config.h'
        dest.write_text(body)
    Path('libiberty/backtrace-supported.h').write_text('#define BACKTRACE_SUPPORTED 0\n')
    Path('libcpp/localedir.h').write_text('#define LOCALEDIR "/fat/share/locale"\n')
    Path('libdecnumber/gstdint.h').write_text('#include <stdint.h>\n')
    Path('libcody/config.h').write_text('#define NMS_CHECKING 0\n')
    Path('bversion.h').write_text(
        '#define BUILDING_GCC_MAJOR 14\n#define BUILDING_GCC_MINOR 4\n'
        '#define BUILDING_GCC_PATCHLEVEL 0\n#define BUILDING_GCC_VERSION 14004\n')
    Path('configargs.h').write_text(
        'static const char configuration_arguments[] = "SrvrOS x86-64 --enable-languages=c,c++";\n'
        'static const char thread_model[] = "posix";\n'
        'static const struct { const char *name, *value; } configure_default_options[] = '
        '{ { "cpu", "generic" }, { "arch", "x86-64" } };\n')
    for name in ('bconfig', 'config'):
        guard = 'GCC_' + name.upper() + '_H'
        Path(name + '.h').write_text(
            f'#ifndef {guard}\n#define {guard}\n#include "auto-host.h"\n'
            '#ifdef IN_GCC\n#include "ansidecl.h"\n#endif\n#endif\n')
    target = ''.join('#define ' + line + '\n' for line in cfg['target'])
    headers = ''.join('#include "' + x + '"\n' for x in cfg['tm'])
    Path('tm.h').write_text(
        '#ifndef GCC_TM_H\n#define GCC_TM_H\n' + target +
        '#ifdef IN_GCC\n#include "options.h"\n#include "insn-constants.h"\n' + headers +
        '#ifndef GENERATOR_FILE\n#ifndef USED_FOR_TARGET\n#include "insn-flags.h"\n#endif\n'
        '#include "insn-modes.h"\n#endif\n#endif\n#include "defaults.h"\n#endif\n')
    Path('tm_p.h').write_text(
        '#ifndef GCC_TM_P_H\n#define GCC_TM_P_H\n#ifdef IN_GCC\n'
        '#include "config/i386/i386-protos.h"\n#include "tm-preds.h"\n#endif\n#endif\n')
    Path('gcc-driver-name.h').write_text('#define GCC_DRIVER_NAME "gcc14"\n')
    dialects = ['c-family/c-common', 'ada/gcc-interface/ada-tree', 'c/c-tree', 'cp/cp-tree',
                'd/d-tree', 'm2/m2-tree', 'objc/objc-tree']
    Path('all-tree.def').write_text('#include "tree.def"\nEND_OF_BASE_TREE_CODES\n' +
                                    ''.join(f'#include "{stem}.def"\n' for stem in dialects))
    Path('omp-device-properties.h').write_text(''.join(
        f'const char omp_offload_device_{k}[] = "";\n' for k in ['kind', 'arch', 'isa']))
    Path('gtyp-input.list').write_text(''.join(
        ('[' + p[1:] + ']' if p.startswith(':') else p.replace('@/', str(GCC) + '/')) + '\n'
        for p in cfg['gtyp']))

    # Stage patched copies outside the source tree. The portable variants
    # bound the two former vsprintf calls by the actual output allocation.
    for path in ['gcc/genattrtab.cc', 'libiberty/xvasprintf.c']:
        shutil.copyfile(SRC / path, Path(path).name)
    replace(Path('genattrtab.cc'), 'vsprintf (str, fmt, p);',
            'if ((unsigned) vsnprintf (str, sizeof str, fmt, p) >= sizeof str) abort ();')
    replace(Path('xvasprintf.c'), '#include "vprintf-support.h"',
            '#include <stdlib.h>\n#include "vprintf-support.h"')
    replace(Path('xvasprintf.c'), 'vsprintf (result, format, args);',
            'if ((unsigned) vsnprintf (result, total_width, format, args) >= (unsigned) total_width) abort ();')

    # Keep the ISA, predicates and attributes. Limit the CPU pipeline
    # simulator to one model to fit genautomata into the guest heap.
    source = GCC / 'config/i386'
    md = (source / 'i386.md').read_text()
    includes = re.findall(r'^\(include "([^"]+\.md)"\)', md, re.M)
    if len(includes) != 22 or includes[0] != 'pentium.md' or includes[17] != 'predicates.md':
        raise ValueError('unexpected i386 machine descriptions')
    Path('md/i386.md').write_text(md)
    # sse.md includes subst.md from the same directory.
    shutil.copyfile(source / 'subst.md', Path('md/subst.md'))
    for name in includes:
        text = (source / name).read_text()
        if name in includes[1:17]:
            text = '\n'.join(x for x in re.split(r'(?m)^(?=\()', text) if x.startswith('(define_attr '))
        (Path('md') / name).write_text(text)


def profiles(native=False, bridge=False):
    def write(name, flags, cpp=True):
        if bridge:
            # GCC 4.9 takes --param and its value as two distinct arguments.
            options = ['../bridge/cc1plus' if cpp else '../bridge/cc1',
                       '-quiet', '-w', '-nostdinc', '-fno-stack-protector',
                       '-ffunction-sections', '-fdata-sections', '-D__SRVROS__', '-D__srvros__',
                       '-fmax-errors=6', '--param', 'ggc-min-expand=15', '--param', 'ggc-min-heapsize=8192']
            if cpp:
                options += ['-std=gnu++11', '-fno-rtti', '-fno-exceptions', '-fno-threadsafe-statics',
                            '-fno-use-cxa-atexit', '-fno-gnu-unique', '-Wno-narrowing',
                            '-I../bridge/cxx', '-include', 'cstdlib', '-include', 'iosfwd']
            else:
                options += ['-std=gnu11']
            options += ['-I../bridge/include', '-DGCC49_BRIDGE']
            if name == 'sdk':
                options += ['-include', '../port/gcc49.h']
        elif native:
            from stdcxx import compiler
            options = compiler(cpp) + ['-DGCC14_COMPILER']
            # GCC's default heuristic sees all guest RAM. A single compiler
            # process has a smaller page-table budget, including the executable
            # and stack. Collect early when compiling the generated matches.
            options += ['--param=ggc-min-expand=15', '--param=ggc-min-heapsize=8192']
            if cpp:
                options += ['-fno-exceptions', '-fno-rtti', '-Wno-narrowing',
                            '-isystem', '../work/cxx']
            options += ['-isystem', '../work/include', '-isystem', '../sdk/include']
        else:
            options = ['-triple', 'x86_64-unknown-none', '-nostdsysteminc', '-nobuiltininc',
                       '-mrelocation-model', 'static', '-emit-obj', '-w', '-O0', '-ffunction-sections',
                       '-fdata-sections', '-Wno-c++11-narrowing', '-fgnuc-version=4.2.1', '-D__SRVROS__', '-fno-use-cxa-atexit']
            if cpp:
                options += ['-x', 'c++', '-std=gnu++17', '-fno-rtti', '-D_LIBCPP_HAS_THREAD_API_PTHREAD',
                            '-D_LIBCPP_PROVIDES_DEFAULT_RUNE_TABLE', '-D_LIBCPP_DISABLE_EXTERN_TEMPLATE',
                            '-include', '../sdk/math.hpp', '-include', '../port/compat.hpp',
                            '-isystem', '../sdk/cxx']
            else:
                options += ['-x', 'c', '-std=gnu11']
            options += ['-isystem', '../sdk/builtin', '-isystem', '../sdk/include']
        options += ['-I../src/include', '-DHAVE_CONFIG_H', *flags]
        if bridge:
            options.append('-I../sdk/include')
        if name in ('libiberty', 'generator'):
            options += ['-D' + key + '=gcc14_' + key for key in
                        ('getopt', 'optind', 'optarg', 'opterr', 'optopt')]
        Path(name + '.args').write_text('\n'.join(options) + '\n')

    if bridge:
        write('containers', [])
    write('sdk', ['-DSRVROS_DEVKIT_STDIO', '-fno-builtin'], False)
    for lib in (*LIBS, 'libcody'):
        extra = ['-DSRCDIR="../src/libcody"'] if lib == 'libcody' else []
        write(lib, [*extra, '-I' + lib, '-I../src/' + lib, '-I../src/' + lib + '/include',
                    '-I../src/' + lib + '/dpd'], lib in ('libcpp', 'libcody'))
    flags = ['-DIN_GCC', '-DCROSS_DIRECTORY_STRUCTURE', '-I.', '-I../src/gcc',
             '-I../src/libcpp/include', '-I../src/libdecnumber', '-I../src/libdecnumber/dpd',
             '-Ilibdecnumber', '-I../src/libbacktrace', '-I../src/libcody', '-DBASEVER="' + VERSION + '"']
    write('generator', flags + ['-DGENERATOR_FILE', '-DDEVPHASE=""', '-DDATESTAMP=""',
                                '-DREVISION=""', '-DPKGVERSION="(SrvrOS) "',
                                '-DBUGURL="<https://gcc.gnu.org/bugs/>"'])
    flags += ['-DTARGET_NAME="x86_64-srvros"', '-DTARGET_MACHINE="x86_64-srvros"',
              '-DHOST_MACHINE="x86_64-srvros"', '-DPREFIX="/out/local"',
              '-DLOCALEDIR="/out/local/share/locale"', '-DSTANDARD_EXEC_PREFIX="/out/local/lib/gcc/"',
              '-DGCC_INCLUDE_DIR="/fat/sdk/include"', '-DNATIVE_SYSTEM_HEADER_DIR="/fat/sdk/include"']
    write('backend', flags)
    for name, sub in [('front', 'c-family'), ('cc1', 'c'), ('cc1plus', 'cp')]:
        write(name, flags + ['-DIN_GCC_FRONTEND', '-I../src/gcc/' + sub])


def recipes(cfg, native=False, bridge=False):
    # Keep each command within the interactive shell's argument and line
    # limits. GNU ld reads its long object lists from response files.
    lines = ['set -e']

    def batch(name):
        # Reuse the seed executable for small groups. Every input still
        # gets its own frontend instance and separately checked object.
        commands = []
        pending = []

        def flush():
            if len(pending) == 1:
                commands.extend(pending)
            elif pending:
                path = Path(f'{name}-{len(commands)}.list')
                records = []
                for line in pending:
                    _, _, obj, _, flags, source = line.split()
                    records.append(f'{obj} {flags} {source}\n')
                path.write_text(''.join(records))
                commands.append(f'{CC} --batch {path}')
            pending.clear()

        for line in lines:
            if line.endswith(' insn-output.cc'):
                flush()
                commands.append(line)
            elif line.startswith(CC + ' -o '):
                pending.append(line)
                if len(pending) == 10:
                    flush()
            else:
                flush()
                commands.append(line)
        flush()
        lines[:] = commands

    def save(name):
        if not native and not bridge:
            batch(name)
        for line in lines:
            if len(line) >= 256 or len(re.findall(r'"[^"]*"|[^ ]+', line)) > 16:
                raise ValueError('guest command too long: ' + line)
        Path(name + '.sh').write_text('\n'.join(lines) + '\n')
        lines[:] = ['set -e']

    def compile_file(unit, src, obj):
        if bridge:
            lines.append(f'../bridge/native {unit}.args {src} {obj}')
        elif native:
            lines.append(f'../work/native {unit}.args {src} {obj}')
        else:
            lines.append(f'{CC} -o {obj} --profile {unit}.args {src}')
        return obj

    def archive(name, objects):
        for offset in range(0, len(objects), 8):
            lines.append('/fat/bin/ar rcS ' + name + '.a ' + ' '.join(objects[offset:offset + 8]))
        lines.append('/fat/bin/ar s ' + name + '.a')

    def link(name, objects, libraries):
        if native:
            libraries = [*libraries, '../work/hosted.o', '../work/libstdc++.a', '../work/libgcc.a']
        opts = ['-static', '--wrap=fopen', '-z', 'max-page-size=4096', '--gc-sections', '-T', 'app.ld',
                '../sdk/lib/crt0.o', *objects, 'build-support.o', 'stdio.o', 'heap.o', '--start-group',
                *libraries, '../sdk/lib/libsrvros.a', '--end-group']
        Path(name + '.link').write_text('\n'.join(opts) + '\n')
        linker = '../bfd/bin/gld' if name in ('cc1', 'cc1plus') else LD
        lines.append(f'{linker} -o {name} @{name}.link')
        lines.append(f'chmod +x {name}')

    lines.append('echo GCC14_LIBRARIES')
    compile_file('sdk', '../port/posix_stdio.c', 'stdio.o')
    compile_file('sdk', '../port/heap.c', 'heap.o')
    compile_file('libiberty', '../port/support.c', 'build-support.o')
    for lib in LIBS:
        objects = []
        for i, path in enumerate(cfg[lib + '-units']):
            src = 'xvasprintf.c' if path == 'xvasprintf.c' else SRC / lib / path
            objects.append(compile_file(lib, src, f'{lib}/{i}.o'))
        archive(lib, objects)
    # TCC-built GMP and MPFR use the TCC varargs and conversion helpers.
    runtime = [compile_file('libiberty', '../port/' + name + '.c', name + '.o')
               for name in ('va_list', 'libtcc1')]
    runtime += [compile_file('libiberty', '../src/libbacktrace/' + name + '.c', name + '.o')
                for name in ('alloc', 'state', 'nounwind')]
    if bridge:
        # The C++11 bootstrap needs the non-template tree and list methods.
        for name in ('tree', 'list'):
            runtime.append(compile_file('containers', '../bridge/' + name + '.cc', name + '.o'))
    archive('runtime', runtime)
    save('libs')

    lines.append('echo GCC14_OPTIONS')
    # opt-gather.awk uses insertion sort on 4,500 records. Preserve its
    # field separator and byte order while sorting in the Python runtime.
    records = []
    for suffix in ('', '.urls'):
        for opt in cfg['options']:
            start = True
            for line in (GCC / (opt + suffix)).read_bytes().split(b'\n'):
                if re.match(br'^[ \t]*(;|$)', line):
                    start = True
                elif line[:1] not in (b' ', b'\t'):
                    if start:
                        records.append(line)
                    else:
                        records[-1] += b'\x1c' + line
                    start = False
    Path('optionlist').write_bytes(b'\n'.join(sorted(records)) + b'\n')
    for script, target in [('opth-gen', 'options.h'), ('optc-gen', 'options.cc'),
                           ('optc-save-gen', 'options-save.cc'), ('options-urls-cc-gen', 'options-urls.cc')]:
        cmd = f'{AWK} -f {GCC}/opt-functions.awk -f {GCC}/opt-read.awk -f {GCC}/{script}.awk'
        if target != 'options.h':
            extra = ' options.h' if script == 'optc-gen' else ''
            cmd += f' -v "header_name=config.h system.h coretypes.h{extra} tm.h"'
        lines.append(cmd + ' < optionlist > ' + target)
    x86 = str(GCC / 'config/i386')
    lines.append(f'{AWK} -f {x86}/i386-builtin-types.awk {x86}/i386-builtin-types.def > i386-builtin-types.inc')
    lines.append(f'{AWK} -f {GCC}/gen-pass-instances.awk {GCC}/passes.def {x86}/i386-passes.def > pass-instances.def')
    save('options')

    def tool(stem, *actions, early=False):
        src = stem + '.cc' if stem in ('genattrtab', 'gencondmd') else GCC / (stem + '.cc')
        lines.append('echo GCC14_' + stem)
        compile_file('generator', src, stem + '.o')
        libs = ['base.a', 'libiberty.a'] if early else ['helpers.a', 'libcpp.a', 'libiberty.a']
        link(stem, [stem + '.o'], libs)
        for action in actions:
            lines.append('./' + stem + ' ' + action)

    md = f'{GCC}/common.md md/i386.md'
    first = ['errors', 'read-md']
    archive('base', [compile_file('generator', GCC / 'errors.cc', 'errors.o')])
    tool('genversion', '> version.h', early=True)
    tool('genmodes', '-m > min-insn-modes.cc', '-h > insn-modes.h',
         '-i > insn-modes-inline.h', '> insn-modes.cc', early=True)
    archive('base', [compile_file('generator', GCC / 'read-md.cc', 'read-md.o')])
    tool('genconstants', md + ' > insn-constants.h', early=True)
    tool('gengenrtl', '> genrtl.h', early=True)
    tool('genhooks', '"Target Hook" > target-hooks-def.h', '"Common Target Hook" > common/common-target-hooks-def.h',
         '"C Target Hook" > c-family/c-target-hooks-def.h', early=True)
    tool('gencheck', '> tree-check.h', early=True)
    gt = [x for x in cfg['helpers'] if x.startswith('gengtype-')]
    archive('base', [compile_file('generator', GCC / (x + '.cc'), x + '.o') for x in gt])
    tool('gengtype', f'-S {GCC} -I gtyp-input.list', early=True)
    first += gt
    objects = ['errors.o', 'read-md.o']
    for i, stem in enumerate([x for x in cfg['helpers'] if x not in first] + ['min-insn-modes']):
        src = 'min-insn-modes.cc' if stem == 'min-insn-modes' else GCC / (stem + '.cc')
        objects.append(compile_file('generator', src, f'help{i}.o'))
    archive('helpers', objects)
    tool('gencfn-macros', '-c > case-cfn-macros.h', '-o > cfn-operators.pd')
    save('helpers')

    tool('genenums', md + ' > insn-enums.cc')
    tool('genpreds', '-h ' + md + ' > tm-preds.h', '-c ' + md + ' > tm-constrs.h', md + ' > insn-preds.cc')
    tool('genconditions', md + ' > gencondmd.cc')
    tool('gencondmd', '> insn-conditions.md')
    md += ' insn-conditions.md'
    for part in ['attr', 'attr-common', 'codes', 'config', 'flags', 'target-def',
                 'automata', 'extract', 'output', 'peep', 'recog']:
        ext = 'h' if part in ('attr', 'attr-common', 'codes', 'config', 'flags', 'target-def') else 'cc'
        tool('gen' + part, md + f' > insn-{part}.{ext}')
    lines.append('../sdk/bin/python3 -B -S ../port/recognizer.py')
    tool('genopinit', md + ' -hinsn-opinit.h -cinsn-opinit.cc')
    tool('genattrtab', md + ' -Ainsn-attrtab.cc -Dinsn-dfatab.cc -Linsn-latencytab.cc')
    tool('genemit', md + ''.join(f' -Oinsn-emit-{n}.cc' for n in range(1, 11)))
    tool('genmatch')
    for mode in ['gimple', 'generic']:
        header = mode + '-match-auto.h'
        lines.append(f'./genmatch --{mode} --header={header} --include={header} {GCC}/match.pd' +
                     ''.join(f' m{n}.cc' for n in range(1, 11)))
        lines.extend(f'/fat/bin/mv m{n}.cc {mode}-match-{n}.cc' for n in range(1, 11))
    tool('genchecksum')
    lines.append('echo GCC14_GENERATORS_OK')
    save('tables')

    cody = [compile_file('libcody', '../src/libcody/' + stem + '.cc', 'libcody/' + stem + '.o')
            for stem in 'buffer client fatal netclient netserver packet resolver server'.split()]
    archive('libcody', cody)
    save('cody')
    products = {}
    for group in LANGUAGES:
        lines.append('echo GCC14_' + group)
        products[group] = []
        for i, path in enumerate(cfg[group]):
            if i % 10 == 0:
                lines.append(f'echo GCC14_{group}_{i}')
            if path == 'insn-recog.cc':
                for n in range(PARTS):
                    products[group].append(compile_file(group, f'recognizer-{n}.cc', f'recognizer-{n}.o'))
                continue
            src = path.replace('@/', str(GCC) + '/')
            products[group].append(compile_file(group, src, f'{group}-obj/{i}.o'))
        if group in ('cc1', 'cc1plus'):
            lines.append(f'./genchecksum {group}-obj/0.o auto-host.h > {group}-checksum.cc')
            checksum = compile_file(group, group + '-checksum.cc', group + '-checksum.o')
            libs = ['libcpp.a', 'libdecnumber.a', 'libiberty.a',
                    '../sdk/lib/libmpc.a', '../sdk/lib/libmpfr.a', '../sdk/lib/libgmp.a',
                    '../sdk/lib/libz.a', 'runtime.a']
            if group == 'cc1plus':
                libs.insert(0, 'libcody.a')
            link(group, products[group] + products['front'] + products['backend'] + [checksum], libs)
            lines.append('echo GCC14_LINKED_' + group)
        save(group)


if __name__ == '__main__':
    native = sys.argv[1:] == ['--rebuild']
    bridge = sys.argv[1:] == ['--bridge']
    if sys.argv[1:] and not (native or bridge):
        raise ValueError('unexpected configuration arguments')
    config = read()
    for name in [*LIBS, 'libcody', 'c-family', 'common', 'md', *(g + '-obj' for g in LANGUAGES)]:
        Path(name).mkdir(exist_ok=True)
    configure(config)
    profiles(native, bridge)
    script = (SDK / 'lib/app.ld').read_text().replace('. = 0x500000;', '. = 0x1000000;')
    # Keep empty load segments page-congruent with GNU ld, including
    # for applications with no global data or string constants.
    for section in ('rodata', 'data'):
        marker = f'*(.{section}*)'
        if script.count(marker) != 1:
            raise ValueError('unexpected SDK linker script')
        script = script.replace(marker, marker + '\n        BYTE(0)')
    if native:
        from stdcxx import unwind
        script = unwind(script)
    Path('app.ld').write_text(script)
    recipes(config, native, bridge)
    print('GCC14_REBUILD_CONFIGURED' if native else 'GCC14_CONFIGURED')
