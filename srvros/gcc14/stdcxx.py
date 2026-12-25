"""Build the installed header tree from the GCC release inside SrvrOS."""
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).parent
SRC = Path('../src')
LIB = SRC / 'libstdc++-v3'
INC = Path('cxx')


def read():
    result = {}
    for line in (ROOT / 'cxx.conf').read_text().splitlines():
        if line.startswith('['):
            group = line[1:-1]
            result[group] = []
        elif line and not line.startswith('#'):
            result[group].append(line)
    return result


def install(profile):
    for line in profile['headers']:
        name, source = line.split()
        dest = INC / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(LIB / source, dest)
    bits = INC / 'bits'
    with (bits / 'os_defines.h').open('a') as out:
        out.write((ROOT / 'hosted.h').read_text())
    config = (LIB / 'include/bits/c++config').read_text()
    for name, value in [('__GLIBCXX__', (SRC / 'gcc/DATESTAMP').read_text().strip()),
                        ('_GLIBCXX_RELEASE', 14), ('_GLIBCXX_INLINE_VERSION', 0),
                        ('_GLIBCXX_HAVE_ATTRIBUTE_VISIBILITY', 1), ('_GLIBCXX_EXTERN_TEMPLATE', 1),
                        ('_GLIBCXX_USE_DUAL_ABI', 1), ('_GLIBCXX_USE_CXX11_ABI', 1),
                        ('_GLIBCXX_USE_ALLOCATOR_NEW', 1)]:
        key = '#define ' + name
        config, count = re.subn('^' + key + ' *$', key + ' ' + str(value), config, flags=re.M)
        if count != 1:
            raise ValueError(name)
    config = config.replace('#  define _GLIBCXX_USE_FLOAT128', '#  undef _GLIBCXX_USE_FLOAT128')
    for line in profile['defines']:
        config += '#define ' + line.replace('HAVE_', '_GLIBCXX_HAVE_').replace('STDC_HEADERS', '_GLIBCXX_STDC_HEADERS') + '\n'
    (bits / 'c++config.h').write_text(config + '#endif\n')
    (bits / 'largefile-config.h').write_text('')
    for name in ['gthr', 'gthr-single', 'gthr-posix', 'gthr-default']:
        path = SRC / 'libgcc' / (name.replace('default', 'posix') + '.h')
        text = path.read_text()
        if name == 'gthr':
            text = ''.join(re.sub('[A-Z_]+', lambda m: '_GLIBCXX_' + m[0], line)
                           if line.startswith('#') and not line.startswith('#pragma') else line
                           for line in text.splitlines(True))
            text = text.replace('_GLIBCXX_SUPPORTS_WEAK', '__GXX_WEAK__')
            text = text.replace('_GLIBCXX___MINGW32_GLIBCXX___', '__MINGW32__')
        else:
            text = re.sub('UNUSED|GCC[A-Z_]*_H|[A-Z_]*USE_WEAK', lambda m: '_GLIBCXX_' + m[0], text)
            text = text.replace('SUPPORTS_WEAK', '__GXX_WEAK__')
        text = re.sub(r'^#include "([^"]+)"', r'#include <bits/\1>', text, flags=re.M)
        (bits / (name + '.h')).write_text(text)
    shutil.copyfile(SRC / 'libgcc/unwind-generic.h', INC / 'unwind.h')
    tz = (LIB / 'src/c++20/tzdata.zi').read_bytes()
    Path('tzdata.zi.h').write_bytes(b'static const char tzdata_chars[] = R"__libstdcxx__(\n' +
                                    tz + b')__libstdcxx__";\n')


def compiler(cpp):
    return ['../work/cc1plus' if cpp else '../work/cc1', '-quiet', '-w', '-nostdinc',
            '-fno-pie', '-fno-stack-protector', '-ffunction-sections', '-fdata-sections',
            '-D__SRVROS__', '-D__srvros__', '-fmax-errors=10'] + (
        ['-fno-use-cxa-atexit', '-fno-gnu-unique', '-std=gnu++17'] if cpp else ['-std=gnu11'])


def unwind(script):
    frames = 'KEEP(*(.eh_frame))'
    if script.count(frames) != 1:
        raise ValueError('missing SDK exception frame section')
    # The compatibility pattern also accepts the old bootstrap compiler
    # which emitted .ctors rather than .init_array.
    script = script.replace('KEEP(*(.init_array))',
                            'KEEP(*(.init_array)) KEEP(*(SORT_BY_INIT_PRIORITY(.ctors.*))) KEEP(*(.ctors))')
    script = script.replace('KEEP(*(.fini_array))',
                            'KEEP(*(.fini_array)) KEEP(*(SORT_BY_INIT_PRIORITY(.dtors.*))) KEEP(*(.dtors))')
    return script.replace(frames, '__eh_frame_start = .; KEEP(*(.eh_frame)) LONG(0)')


def support():
    Path('hosted.ld').write_text(unwind(Path('app.ld').read_text()))
    args = compiler(False) + ['-isystem', 'include', '-isystem', '../sdk/include',
                              '-fno-builtin', '-DSRVRPORTS', '-DSRVROS_GCC14', '-DSRVROS_GNU_CXX']
    Path('hosted.args').write_text('\n'.join(args) + '\n')


def scripts(profile):
    rt = Path('rt')
    rt.mkdir(exist_ok=True)
    for name in ('tconfig', 'tm', 'libgcc_tm', 'auto-target', 'coretypes', 'md-unwind-support'):
        (rt / (name + '.h')).write_text('/* x86-64 ELF */\n')
    shutil.copyfile(ROOT / 'tsystem.h', rt / 'tsystem.h')
    shutil.copyfile(SRC / 'libgcc/gthr-posix.h', rt / 'gthr-default.h')
    shutil.copyfile(INC / 'unwind.h', rt / 'unwind.h')
    for pattern in ('*intrin.h', 'cpuid.h', 'mm_malloc.h'):
        for path in (SRC / 'gcc/config/i386').glob(pattern):
            shutil.copyfile(path, Path('include') / path.name)
    lines = ['set -e']
    includes = ['-isystem', 'include', '-isystem', '../sdk/include']
    objects = []

    def unit(prefix, args, source):
        name = prefix + str(len(objects))
        Path(name + '.args').write_text('\n'.join(args) + '\n')
        lines.append(f'./native {name}.args {source} {name}.o')
        objects.append(name + '.o')

    def archive(name):
        for i in range(0, len(objects), 8):
            lines.append('/fat/bin/ar rcS ' + name + ' ' + ' '.join(objects[i:i+8]))
        lines.append('/fat/bin/ar s ' + name)
        objects.clear()

    flags = compiler(False) + ['-Irt', '-I../src/libgcc', '-I../src/include', *includes,
                               '-DIN_LIBGCC2', '-fbuilding-libgcc', '-DHAVE_CC_TLS',
                               '-DHAVE_GAS_HIDDEN', '-DGTHREAD_USE_WEAK=0', '-DMIN_UNITS_PER_WORD=8']
    for src in ['unwind-c', 'unwind-dw2', 'unwind-dw2-fde', 'emutls']:
        unit('rt', flags + ['-O1', '-fexceptions'], '../src/libgcc/' + src + '.c')
    for bits, names in [(8, 'divdi3 udivdi3 moddi3 umoddi3 udivmoddi4 muldi3 clzdi2 ctzdi2 popcountdi2'),
                        (4, 'popcountdi2 paritydi2')]:
        for op in names.split():
            unit('rt', flags + ['-O1', '-DLIBGCC2_UNITS_PER_WORD=' + str(bits), '-DL_' + op],
                 '../src/libgcc/libgcc2.c')
    archive('libgcc.a')
    lines.append('echo GCC14_UNWIND_BUILT')
    for line in profile['units']:
        name, *extra = line.split()
        if name.endswith('.c'):
            args = compiler(False) + ['-DHAVE_STRING_H', '-DHAVE_LIMITS_H', '-DHAVE_STDLIB_H']
        else:
            args = compiler(True) + ['-fexceptions', '-frtti', '-funwind-tables', '-I.',
                                     '-isystem', 'cxx', '-isystem', 'cxx/backward', '-I../src/libstdc++-v3/libsupc++',
                                     '-I../src/libgcc']
        unit('std', args + includes + ['-I../src/include'] + extra, '../src/libstdc++-v3/' + name)
    archive('libstdc++.a')
    lines.append('echo GCC14_STDCXX_BUILT')
    Path('std.sh').write_text('\n'.join(lines) + '\n')


def fix_ios():
    # libstdc++ src/c++11/Makefile.am uses the custom dual-ABI RTTI vtable.
    path = Path('unit.s')
    prefix, label, tail = path.read_text().partition('_ZTISt13__ios_failure:')
    old = '_ZTVN10__cxxabiv120__si_class_type_infoE'
    if not label or old not in tail:
        raise ValueError('missing __ios_failure type information')
    path.write_text(prefix + label + tail.replace(old, '_ZTVSt19__iosfail_type_info', 1))


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['ios']:
        fix_ios()
    elif sys.argv[1:] == ['support']:
        support()
    else:
        config = read()
        install(config)
        scripts(config)
