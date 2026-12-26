"""Select release sources for a native build. No compiler generator is run here."""
import argparse
import hashlib
from pathlib import Path
import posixpath
import shutil
import tarfile
import tempfile

from target import LANGUAGES, LIBS, SHA512, VERSION, read


def verify(archive):
    digest = hashlib.sha512()
    with archive.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    if digest.hexdigest() != SHA512:
        raise ValueError('GCC release SHA-512 mismatch')


def required(cfg):
    for name in ('gcc', *LIBS):
        yield name + '/config.in'
    for name in LIBS:
        for path in cfg[name + '-units']:
            yield name + '/' + path
    for part in (*LANGUAGES, 'gtyp'):
        for name in cfg[part]:
            if name.startswith('@/'):
                yield posixpath.normpath('gcc/' + name[2:])
    for group in ('helpers', 'generators'):
        for stem in cfg[group]:
            yield 'gcc/' + stem + '.cc'
    for name in cfg['options']:
        yield 'gcc/' + name
        yield 'gcc/' + name + '.urls'
    for name in ('BASE-VER common.md match.pd config/i386/i386.md passes.def '
                 'config/i386/i386-passes.def config/i386/i386-builtin-types.awk '
                 'opt-functions.awk opt-read.awk opt-gather.awk opth-gen.awk '
                 'optc-gen.awk optc-save-gen.awk options-urls-cc-gen.awk '
                 'gen-pass-instances.awk').split():
        yield 'gcc/' + name
    for name in ('buffer client fatal netclient netserver packet resolver server').split():
        yield 'libcody/' + name + '.cc'
    for name in ('gcov-io.cc', 'gimple-range-tests.cc', 'gimple-match-head.cc', 'generic-match-head.cc'):
        yield 'gcc/' + name
    yield 'c++tools/resolver.cc'
    yield 'c++tools/resolver.h'
    for name in ("alloc", "nounwind", "state"):
        yield "libbacktrace/" + name + ".c"
    yield 'COPYING3'
    yield 'COPYING.RUNTIME'


def hosted_inputs():
    import stdcxx
    config = stdcxx.read()
    yield 'gcc/DATESTAMP'
    yield 'libstdc++-v3/include/bits/c++config'
    yield 'libstdc++-v3/src/c++20/tzdata.zi'
    for stem in ('d2s', 'f2s', 'd2fixed', 'generic_128'):
        yield 'libstdc++-v3/src/c++17/ryu/' + stem + '.c'
    for line in config['headers']:
        yield 'libstdc++-v3/' + line.split()[1]
    for line in config['units']:
        yield posixpath.normpath('libstdc++-v3/' + line.split()[0])
    for name in ['unwind-c.c', 'unwind-dw2.c', 'unwind-dw2-fde.c', 'libgcc2.c', 'emutls.c',
                 'unwind-generic.h', 'gthr.h', 'gthr-single.h', 'gthr-posix.h']:
        yield 'libgcc/' + name


def supplemental(path, hosted=False):
    if "testsuite" in path.parts:
        return False
    if path.name.startswith('COPYING'):
        return len(path.parts) <= 2
    if hosted:
        if path.parts[0] == 'libgcc' and len(path.parts) == 2:
            return path.suffix in ('.h', '.inc')
        if path.parts[:2] in (('libstdc++-v3', 'src'), ('libstdc++-v3', 'libsupc++')):
            return path.suffix in ('.h', '.cc', '.inc', '.tcc')
    if path.suffix not in ('.h', '.hh', '.def', '.inc', '.inl', '.tcc', '.md', '.pd'):
        return False
    top = path.parts[0]
    if top == 'gcc':
        return len(path.parts) <= 3 or path.parts[1] != 'config' or path.parts[2] == 'i386'
    return top in (*LIBS, 'include', 'libcody', 'libbacktrace')


def stage(archive, dest, hosted=False):
    verify(archive)
    wanted = set(required(read()))
    if hosted:
        wanted.update(hosted_inputs())
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        src = Path(tmp) / 'src'
        with tarfile.open(archive, 'r|xz') as tar:
            for member in tar:
                if not member.isfile():
                    continue
                path = Path(member.name).relative_to('gcc-' + VERSION)
                if '..' in path.parts:
                    raise ValueError(member.name)
                if str(path) not in wanted and not supplemental(path, hosted):
                    continue
                target = src / path
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as data, target.open('xb') as output:
                    shutil.copyfileobj(data, output)
                wanted.discard(str(path))
        if wanted:
            raise ValueError('missing release files ' + str(sorted(wanted)))
        src.rename(dest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--hosted', action='store_true')
    args = parser.parse_args()
    stage(args.archive, args.destination, args.hosted)
