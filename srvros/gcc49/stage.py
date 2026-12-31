"""Verify upstream bytes and the native GCC bridge extraction list."""
from pathlib import Path
import posixpath
import sys
try:
    from _sha512 import sha512
except ImportError:
    from hashlib import sha512

from bridge import BASE, RTL, TOOLS, GROUPS, LIBS, HERE, profile

VERSION = '4.9.4'
ARCHIVE = 'gcc-4.9.4.tar.bz2'
SHA512 = ('93abb78e16277454f41a8e9810f41f66c0fdffdc539a762ff6b67d3037f78db9'
          '71378683fd2ebf707d1d51c059fad2161fe42d110c330027f40214b7db0f3efe')


def verify(path):
    digest = sha512()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(65536), b''):
            digest.update(chunk)
    if digest.hexdigest() != SHA512:
        raise ValueError('GCC bridge release SHA-512 mismatch')
    print('GCC_RELEASE_VERIFIED', VERSION)


def required():
    cfg = profile()
    for lib in ('gcc',*LIBS):
        yield lib + '/config.in'
    for lib in LIBS:
        for name in cfg[lib+'-units']:
            yield lib+'/'+name
    for section in (*GROUPS,'gtyp'):
        for name in cfg[section]:
            if name.startswith('@/'):
                yield posixpath.normpath('gcc/'+name[2:])
    for name in (*BASE,*RTL,*TOOLS):
        yield 'gcc/'+name+'.c'
    for name in cfg['options'] + ('BASE-VER DATESTAMP gcov-io.c gcov-iov.c opt-gather.awk gen-pass-instances.awk config/i386/i386-builtin-types.awk opt-functions.awk opt-read.awk '
                                  'opth-gen.awk optc-gen.awk optc-save-gen.awk').split():
        yield 'gcc/'+name
    for name in ('alloc','state','nounwind'):
        yield 'libbacktrace/'+name+'.c'
    for line in (HERE/'headers.conf').read_text().splitlines():
        yield 'libstdc++-v3/'+line.split()[1]
    yield 'libstdc++-v3/include/bits/c++config'
    yield 'libgcc/gthr-single.h'
    yield 'libstdc++-v3/src/c++98/list.cc'
    yield 'libstdc++-v3/src/c++98/tree.cc'


def select(archive):
    import tarfile
    wanted = set(required())
    paths = set()
    with tarfile.open(archive,'r|bz2') as tar:
        for member in tar:
            path = Path(member.name).relative_to('gcc-'+VERSION)
            if not member.isfile() or 'testsuite' in path.parts:
                continue
            if path.name.startswith('COPYING') and len(path.parts) <= 2:
                paths.add(str(path))
            elif path.suffix in ('.h','.def','.inc','.md'):
                if path.parts[0] in (*LIBS,'libbacktrace','include'):
                    paths.add(str(path))
                if path.parts[0]=='gcc' and (len(path.parts)<=3 or path.parts[1]!='config' or path.parts[2]=='i386'):
                    paths.add(str(path))
            if str(path) in wanted:
                paths.add(str(path))
    if wanted-paths:
        raise ValueError('missing GCC bridge inputs '+str(wanted-paths))
    return ''.join(s+'\n' for s in sorted(paths))


if __name__ == '__main__':
    archive = Path(sys.argv[1])
    verify(archive)
    if len(sys.argv)>2:
        text=select(archive)
        dest=HERE/'live.files'
        if sys.argv[2:] == ['--write']:
            dest.write_text(text)
        elif sys.argv[2:] != ['--check'] or text != dest.read_text():
            raise ValueError('unexpected bridge manifest')
