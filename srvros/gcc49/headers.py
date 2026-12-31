"""Install a private C++11 header subset solely for compiling GCC 14."""
from pathlib import Path
import re
import shutil

SRC = Path('../gcc49')
LIB = SRC/'libstdc++-v3'
INC = Path('cxx')


def install():
    for line in Path(__file__).with_name('headers.conf').read_text().splitlines():
        name, source = line.split()
        dest = INC/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(LIB/source,dest)
    bits = INC/'bits'
    with (bits/'os_defines.h').open('a') as f:
        f.write(Path('../port/hosted.h').read_text())
    config = (LIB/'include/bits/c++config').read_text()
    for name, value in [('__GLIBCXX__', (SRC/'gcc/DATESTAMP').read_text().strip()),
                        ('_GLIBCXX_INLINE_VERSION', 0), ('_GLIBCXX_HAVE_ATTRIBUTE_VISIBILITY', 1),
                        ('_GLIBCXX_EXTERN_TEMPLATE', 0)]:
        key = '#define '+name
        config,n = re.subn('^'+key+' *$',key+' '+str(value),config,flags=re.M)
        if n != 1:
            raise ValueError(name)
    config += "#define _GLIBCXX_STDIO_EOF -1\n#define _GLIBCXX_HAVE_MBSTATE_T 1\n"
    for feature in ('HOSTED HAVE_STDINT_H HAVE_STDLIB_H HAVE_UNISTD_H HAVE_SYS_TYPES_H HAVE_SYS_STAT_H '
                    'HAVE_WCHAR_H HAVE_WCSTOF USE_C99 USE_C99_STDINT_TR1 USE_C99_INTTYPES_TR1 '
                    'USE_LONG_LONG USE_WCHAR_T USE_ALLOCATOR_NEW HAVE_TLS HAVE_ATOMIC_LOCK_POLICY').split():
        config += '#define _GLIBCXX_'+feature+' 1\n'
    (bits/'c++config.h').write_text(config+'#endif\n')
    shutil.copyfile(SRC/'libgcc/gthr-single.h',bits/'gthr.h')
    shutil.copyfile(LIB/'src/c++98/list.cc', 'list.cc')
    shutil.copyfile(LIB/'src/c++98/tree.cc', 'tree.cc')


if __name__ == '__main__':
    install()
