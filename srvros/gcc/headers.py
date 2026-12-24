"""Select a C++03 header subset from the matched GCC and libstdc++ sources."""
from pathlib import Path


def selection():
    lib = 'libstdc++-v3/'
    inc = lib + 'include/'
    files = {}
    for name in ('stddef.h', 'stdarg.h', 'stdbool.h', 'float.h'):
        files['gcc/ginclude/' + name] = 'include/' + name
    for name in ('algorithm', 'utility', 'iosfwd', 'memory', 'limits', 'vector'):
        files[inc + f'std/std_{name}.h'] = 'cxx/' + name
    for name in ('cstdio', 'cstddef', 'cstring', 'climits', 'cstdlib', 'clocale',
                 'cstdarg', 'cctype', 'cwchar', 'ctime', 'cfloat', 'cassert', 'cerrno'):
        files[inc + f'c_std/std_{name}.h'] = 'cxx/' + name
    bits = ('stl_algobase stringfwd postypes functexcept stl_pair cpp_type_traits '
            'stl_relops stl_iterator_base_types stl_iterator_base_funcs concept_check '
            'stl_iterator stl_construct stl_uninitialized stl_algo stl_heap stl_tempbuf '
            'allocator stl_raw_storage_iter stl_vector stl_bvector')
    headers = ['bits/' + b + '.h' for b in bits.split()]
    for name in [*headers, 'ext/type_traits.h', 'debug/debug.h', 'ext/new_allocator.h', 'bits/vector.tcc']:
        files[inc + name] = 'cxx/' + name
    for name in ('new', 'exception', 'typeinfo', 'exception_defines.h'):
        files[lib + 'libsupc++/' + name] = 'cxx/' + name
    files['gcc/gthr-single.h'] = 'cxx/bits/gthr.h'
    files[inc + 'bits/c++config'] = 'cxx/bits/c++config.h'
    for source, target in [('os/generic/os_defines.h', 'os_defines.h'),
                           ('cpu/generic/cpu_defines.h', 'cpu_defines.h'),
                           ('allocator/new_allocator_base.h', 'c++allocator.h'),
                           ('io/c_io_stdio.h', 'c++io.h'),
                           ('locale/generic/c_locale.h', 'c++locale.h')]:
        files[lib + 'config/' + source] = 'cxx/bits/' + target
    return files


def configure(dest, sdk_include=None):
    root = dest / 'cxx'
    p = root / 'bits/c++config.h'
    data = p.read_text()
    for macro, value in [('__GLIBCXX__', '20080519'), ('_GLIBCXX_HAVE_ATTRIBUTE_VISIBILITY', '0'),
                         ('_GLIBCXX_NAMESPACE_ASSOCIATION_VERSION', '0')]:
        data = data.replace('#define ' + macro, '#define ' + macro + ' ' + value)
    p.write_text(data + '''
#define _GLIBCXX_HAVE_MBSTATE_T 1
#define _GLIBCXX_HOSTED 1
#define _GLIBCXX_USE_LONG_LONG 1
#define _GLIBCXX_USE_C99 0
#endif
''')
    for name, omit in [('cstdio', ('gets', 'putc', 'vsprintf')), ('ctime', ('asctime', 'ctime')),
                       ('cstdlib', ('mblen',))]:
        p = root / name
        text = p.read_text()
        for fn in omit:
            text = text.replace('  using ::' + fn + ';', '')
        if name == 'cstdio':
            text = text.replace('#include <stdio.h>', '#include <stdio.h>\n#include <unistd.h>')
            text = text.replace('#if _GLIBCXX_USE_C99\n', '#if 1 /* SDK has the C99 stdio subset */\n')
        p.write_text(text)
    # The SDK normally obtains its fixed-width types from TinyCC's stddef.h.
    sdk = Path(__file__).resolve().parents[1] / 'tinycc/stdint.h'
    text = sdk.read_text().replace('/* TinyCC defines the fixed-width types in stddef.h on LP64. */', '')
    text = text.replace('#include <stddef.h>', '''#include <stddef.h>
typedef long intptr_t;
typedef unsigned long uintptr_t;
typedef signed char int8_t;
typedef short int16_t;
typedef int int32_t;
typedef long int64_t;
typedef unsigned char uint8_t;
typedef unsigned short uint16_t;
typedef unsigned int uint32_t;
typedef unsigned long uint64_t;''')
    (dest / 'include/stdint.h').write_text(text.replace('__COUNTER__', '__LINE__'))
    # GCC 4.2's C frontend predates C11's identical typedef redeclarations.
    # Use guards inside private copies of the SDK headers, including when
    # the user includes them in a different order.
    sdk_include = sdk_include or Path(__file__).resolve().parents[3] / 'userspace/lib/include'
    for name in ('locale.h', 'time.h', 'wchar.h', 'string.h', 'ctype.h'):
        text = (sdk_include / name).read_text()
        text = text.replace('typedef struct srvros_locale *locale_t;', '''#ifndef SRV_GCC_LOCALE_T
#define SRV_GCC_LOCALE_T
typedef struct srvros_locale *locale_t;
#endif''')
        text = text.replace('typedef __WCHAR_TYPE__ wchar_t;', '/* stddef.h provides wchar_t. */')
        (dest / 'include' / name).write_text(text)
    # stdint.h already declares intmax_t and uintmax_t for the compiler.
    text = (sdk_include / 'inttypes.h').read_text()
    text = text.replace('typedef int64_t intmax_t;', '').replace('typedef uint64_t uintmax_t;', '')
    (dest / 'include/inttypes.h').write_text(text)
