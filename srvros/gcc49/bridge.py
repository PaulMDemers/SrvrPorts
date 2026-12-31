"""Build the private GCC 4.9.4 bridge with the native TinyCC-built GCC 4.2."""
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
SRC = Path('../gcc49')
GCC = SRC / 'gcc'
LIBS = ('libiberty', 'libcpp', 'libdecnumber')
GROUPS = ('backend', 'front', 'cc1', 'cc1plus')
BASE = ('errors', 'read-md', 'gengtype-lex', 'gengtype-parse', 'gengtype-state', 'version')
RTL = ('rtl', 'read-rtl', 'ggc-none', 'vec', 'gensupport', 'print-rtl')
SIMPLE = 'attr attr-common codes config flags automata emit extract output peep recog'.split()
TOOLS = ['gen'+key for key in SIMPLE + 'modes constants enums genrtl hooks check gtype preds conditions opinit attrtab checksum'.split()]


def profile():
    data = {}
    for s in (HERE / 'target.conf').read_text().splitlines():
        if s.startswith('['):
            section = s[1:-1]
            data[section] = []
        elif s and not s.startswith('#'):
            data[section].append(s)
    return data


def configure(cfg):
    if (GCC / 'BASE-VER').read_text().strip() != '4.9.4':
        raise ValueError('wrong bridge release')
    for name in (*LIBS, 'md', 'common', 'c-family', 'include'):
        Path(name).mkdir(exist_ok=True)
    for lib in ('gcc', *LIBS):
        defines = {line.split()[0]: line for line in cfg[lib]}

        def expand(m):
            name = m.group(1)
            return '#define ' + defines.pop(name) if name in defines else ''

        text = re.sub(r'^#undef (\w+)$', expand, (SRC/lib/'config.in').read_text(), flags=re.M)
        if defines:
            raise ValueError('unknown configuration keys ' + str(defines))
        dest = Path('auto-host.h') if lib == 'gcc' else Path(lib)/'config.h'
        dest.write_text(text)
    Path('libcpp/localedir.h').write_text('#define LOCALEDIR "/fat/share/locale"\n')
    Path('libdecnumber/gstdint.h').write_text('#include <stdint.h>\n')
    Path('libiberty/backtrace-supported.h').write_text('#define BACKTRACE_SUPPORTED 0\n')
    for name in ('bconfig', 'config'):
        guard = 'GCC_' + name.upper() + '_H'
        Path(name + '.h').write_text(
            f'#ifndef {guard}\n#define {guard}\n#include "auto-host.h"\n'
            '#ifdef IN_GCC\n#include "ansidecl.h"\n#endif\n#endif\n')
    Path('configargs.h').write_text(
        'static const char configuration_arguments[] = "SrvrOS x86-64 --enable-languages=c,c++";\n'
        'static const char thread_model[] = "single";\n'
        'static const struct { const char *name, *value; } configure_default_options[] = '
        '{ { "cpu", "generic" }, { "arch", "x86-64" } };\n')
    Path('bversion.h').write_text(
        '#define BUILDING_GCC_MAJOR 4\n#define BUILDING_GCC_MINOR 9\n'
        '#define BUILDING_GCC_PATCHLEVEL 4\n#define BUILDING_GCC_VERSION 4009\n')
    Path('tm.h').write_text(
        '#ifndef GCC_TM_H\n#define GCC_TM_H\n#define LIBC_GLIBC 1\n'
        '#define LIBC_UCLIBC 2\n#define LIBC_BIONIC 3\n'
        '#ifdef IN_GCC\n#include "options.h"\n#include "insn-constants.h"\n' +
        ''.join(f'#include "{name}"\n' for name in cfg['tm']) +
        '#ifndef GENERATOR_FILE\n#ifndef USED_FOR_TARGET\n#include "insn-flags.h"\n#endif\n'
        '#include "insn-modes.h"\n#endif\n#endif\n#include "defaults.h"\n#endif\n')
    Path('tm_p.h').write_text(
        '#ifndef GCC_TM_P_H\n#define GCC_TM_P_H\n#ifdef IN_GCC\n'
        '#include "config/i386/i386-protos.h"\n#include "tm-preds.h"\n#endif\n#endif\n')
    dialects = ['c-family/c-common', 'ada/gcc-interface/ada-tree', 'cp/cp-tree', 'java/java-tree', 'objc/objc-tree']
    Path('all-tree.def').write_text('#include "tree.def"\nEND_OF_BASE_TREE_CODES\n' +
                                    ''.join(f'#include "{stem}.def"\n' for stem in dialects))
    Path('gtyp-input.list').write_text(''.join(
        ('[' + p[1:] + ']' if p.startswith(':') else p.replace('@/', str(GCC) + '/')) + '\n'
        for p in cfg['gtyp']))
    attr = (GCC/'genattrtab.c').read_text()
    if attr.count('vsprintf (str, fmt, p);') != 1:
        raise ValueError('unexpected genattrtab')
    Path('genattrtab.c').write_text(attr.replace('vsprintf (str, fmt, p);',
        'if ((unsigned) vsnprintf (str, sizeof str, fmt, p) >= sizeof str) abort ();'))
    # Only one pipeline model is needed for an unoptimized build compiler.
    machine = GCC/'config/i386'
    md = (machine/'i386.md').read_text()
    includes = re.findall(r'^\(include "([^"]+\.md)"\)', md, re.M)
    if includes[0] != 'pentium.md' or includes[11] != 'predicates.md':
        raise ValueError('unexpected x86 machine descriptions')
    Path('md/i386.md').write_text(md)
    shutil.copyfile(machine / "subst.md", Path("md/subst.md"))
    for name in includes:
        body = (machine/name).read_text()
        if name in includes[1:11]:
            body = '\n'.join(x for x in re.split(r'(?m)^(?=\()',body) if x.startswith('(define_attr '))
        (Path('md')/name).write_text(body)
    for name in 'stddef stdarg stdbool float stdalign stdatomic stdnoreturn iso646'.split():
        shutil.copyfile(GCC/'ginclude'/(name+'.h'),Path('include')/(name+'.h'))
    shutil.copyfile(GCC/'ginclude/stdint-gcc.h',Path('include/stdint.h'))


def profiles():
    def write(name, flags, cpp=True):
        opts = ['./old-cxx' if cpp else './old-c', '-quiet', '-w',
                '-nostdinc', '--param', 'ggc-min-expand=15', '--param', 'ggc-min-heapsize=8192',
                '-fno-stack-protector', '-ffunction-sections', '-fdata-sections',
                '-D__SRVROS__', '-D__srvros__', '-I../gcc49/include', '-DHAVE_CONFIG_H']
        if cpp:
            opts += ['-include',str(HERE/'compat.h'),'-std=gnu++98', '-fno-exceptions', '-fno-rtti', '-fno-use-cxa-atexit',
                     '-fno-threadsafe-statics', '-isystem', '/out/local/lib/gcc/cxx']
        else:
            opts += ['-std=gnu99']
        opts += ['-isystem','/out/local/lib/gcc/include','-isystem','../sdk/include']
        if name in ('libiberty','generator'):
            opts += ['-D'+key+'=gcc49_'+key for key in ('getopt','optind','optarg','opterr','optopt')]
        Path(name+'.args').write_text('\n'.join(opts + flags) + '\n')
    for lib in LIBS:
        write(lib, ['-I'+lib,'-I../gcc49/'+lib,'-I../gcc49/'+lib+'/include','-I../gcc49/'+lib+'/dpd'], lib=='libcpp')
    flags = ['-DIN_GCC','-DCROSS_DIRECTORY_STRUCTURE','-I.','-I../gcc49/gcc',
             '-I../gcc49/libcpp/include','-I../gcc49/libdecnumber','-I../gcc49/libdecnumber/dpd',
             '-Ilibdecnumber','-I../gcc49/libbacktrace','-DBASEVER="4.9.4"','-DDEVPHASE=""',
             '-DDATESTAMP=""','-DREVISION=""','-DPKGVERSION="(SrvrOS) "',
             '-DBUGURL="<https://gcc.gnu.org/bugs/>"']
    write('generator', flags + ['-DGENERATOR_FILE'])
    flags += ['-DTARGET_NAME="x86_64-srvros"', '-DTARGET_MACHINE="x86_64-srvros"',
              '-DHOST_MACHINE="x86_64-srvros"', '-DPREFIX="/out/local"',
              '-DLOCALEDIR="/out/local/share/locale"', '-DSTANDARD_EXEC_PREFIX="/out/local/lib/gcc/"',
              '-DGCC_INCLUDE_DIR="/fat/sdk/include"', '-DNATIVE_SYSTEM_HEADER_DIR="/fat/sdk/include"']
    write('backend',flags)
    for name, sub in [('front','c-family'), ('cc1','c'), ('cc1plus','cp')]:
        write(name,flags+['-DIN_GCC_FRONTEND','-I../gcc49/gcc/'+sub])


def recipes(cfg):
    # Keep the live shell within 16 arguments per line. The build driver
    # passes option profiles directly to cc1 and cc1plus without shell quoting.
    lines = ['set -e']
    def save(name):
        for line in lines:
            if len(line) >= 256 or len(re.findall(r'"[^"]*"|[^ ]+', line)) > 16:
                raise ValueError('oversized guest command: ' + line)
        Path(name+'.sh').write_text('\n'.join(lines)+'\n')
        lines[:] = ['set -e']

    def compile_file(unit, source, obj):
        lines.append(f'./native {unit}.args {source} {obj}')
        return obj

    def archive(name, objs):
        for i in range(0, len(objs), 8):
            lines.append('/fat/bin/ar rcS ' + name + '.a ' + ' '.join(objs[i:i+8]))
        lines.append('/fat/bin/ar s '+name+'.a')

    def link(name, objects, libs):
        opts = ['-static','--wrap=fopen','-z','max-page-size=4096','--gc-sections','-T','app.ld',
                '/build/sdk/lib/crt.o',*objects,'support.o','stdio.o','heap.o',
                '--start-group',*libs,'/out/local/lib/gcc/support.o','/build/sdk/lib/libc.a','--end-group']
        Path(name+'.link').write_text('\n'.join(opts)+'\n')
        lines.extend([f'../sdk/bin/gld -o {name} @{name}.link', 'chmod +x '+name])

    compile_file('libiberty', '../port/support.c', 'support.o')
    for lib in LIBS:
        archive(lib, [compile_file(lib,SRC/lib/path,f'{lib}/{i}.o')
                      for i,path in enumerate(cfg[lib+'-units'])])
    runtime = [compile_file('libiberty', SRC/'libbacktrace'/(name+'.c'),name+'.o')
               for name in ('alloc','state','nounwind')]
    archive('runtime',runtime+[compile_file('libiberty', HERE/'count.c','count.o')])
    save('libs')
    awk = '../sdk/bin/awk'
    # Preserve opt-gather.awk's SUBSEP representation and C locale sort.
    records = []
    for path in cfg['options']:
        first = True
        for line in (GCC/path).read_bytes().split(b'\n'):
            if re.match(br'^[ \t]*(;|$)', line):
                first = True
            elif line[:1] not in (b' ', b'\t'):
                if first:
                    records.append(line)
                else:
                    records[-1] += b'\x1c'+line
                first = False
    Path('optionlist').write_bytes(b'\n'.join(sorted(records))+b'\n')
    for tool, target in [('opth-gen','options.h'),('optc-gen','options.c'),('optc-save-gen','options-save.c')]:
        cmd = f'{awk} -f {GCC}/opt-functions.awk -f {GCC}/opt-read.awk -f {GCC}/{tool}.awk'
        if tool != 'opth-gen':
            extra = ' options.h' if tool == 'optc-gen' else ''
            cmd += f' -v "header_name=config.h system.h coretypes.h{extra} tm.h"'
        lines.append(cmd+' < optionlist > '+target)
    lines.append(f'{awk} -f {GCC}/gen-pass-instances.awk {GCC}/passes.def > pass-instances.def')
    x86 = str(GCC / 'config/i386')
    lines.append(f'{awk} -f {x86}/i386-builtin-types.awk {x86}/i386-builtin-types.def > i386-builtin-types.inc')
    save('options')

    def tool(stem, *actions):
        src = stem+'.c' if stem in ('genattrtab','gencondmd') else GCC/(stem+'.c')
        compile_file('generator',src,stem+'.o')
        link(stem,[stem+'.o'],['helpers.a','libcpp.a','libiberty.a'])
        for action in actions:
            lines.append('./'+stem+' '+action)

    machine = 'md/i386.md'
    archive('helpers',[compile_file('generator',GCC/(s+'.c'),s+'.o') for s in BASE])
    tool('genmodes','-m > min-insn-modes.c','-h > insn-modes.h','> insn-modes.c')
    tool('genconstants',machine+' > insn-constants.h')
    tool('genenums',machine+' > insn-enums.c')
    tool('gengenrtl','> genrtl.h')
    tool('genhooks','"Target Hook" > target-hooks-def.h',
         '"Common Target Hook" > common/common-target-hooks-def.h',
         '"C Target Hook" > c-family/c-target-hooks-def.h')
    tool('gencheck','> tree-check.h')
    tool('gcov-iov','4.9.4 prerelease > gcov-iov.h')
    tool('gengtype',f'-S {GCC} -I gtyp-input.list')
    archive('helpers',[compile_file('generator',GCC/(s+'.c'),s+'.o') for s in RTL] +
            [compile_file('generator','min-insn-modes.c','min-insn-modes.o')])
    tool('genpreds',machine+' > insn-preds.c','-h '+machine+' > tm-preds.h','-c '+machine+' > tm-constrs.h')
    tool('genconditions',machine+' > gencondmd.c')
    tool('gencondmd','> insn-conditions.md')
    md = machine+' insn-conditions.md'
    for toolname in SIMPLE:
        ext = 'h' if toolname in ('attr','attr-common','codes','config','flags') else 'c'
        tool('gen'+toolname, md+f' > insn-{toolname}.{ext}')
    tool('genopinit',md+' -hinsn-opinit.h -cinsn-opinit.c')
    tool('genattrtab',md+' -Ainsn-attrtab.c -Dinsn-dfatab.c -Linsn-latencytab.c')
    tool('genchecksum')
    lines.append('echo GCC49_GENERATORS_OK')
    save('tables')

    products = {}
    for key in GROUPS:
        objs = []
        for i,path in enumerate(cfg[key]):
            obj = f'{key}-{i}.o'
            objs.append(compile_file(key,path.replace('@/',str(GCC)+'/'),obj))
        products[key] = objs
        if key.startswith('cc1'):
            lines.append(f'./genchecksum {objs[0]} auto-host.h > {key}-checksum.c')
            compile_file(key,key+'-checksum.c',key+'-checksum.o')
            link(key,objs+products['front']+products['backend']+[key+'-checksum.o'],
                 ['libcpp.a','libdecnumber.a','libiberty.a','../sdk/lib/libmpc.a',
                  '../sdk/lib/libmpfr.a','../sdk/lib/libgmp.a','../sdk/lib/libz.a','runtime.a'])
            lines.append('echo GCC49_LINKED_'+key)
        save(key)


if __name__ == '__main__':
    cfg = profile()
    configure(cfg)
    profiles()
    recipes(cfg)
    print('GCC49_CONFIGURED')
