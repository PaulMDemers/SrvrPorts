"""Rebuild the x86-64 GCC 4.2.4 generated C and headers on Linux."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

from guest import HERE, vendored


def snapshot(build, output):
    with tarfile.open(output, 'w:xz', preset=5) as result:
        for folder in ('gcc', 'libcpp', 'libiberty', 'libdecnumber'):
            for path in sorted((build / folder).iterdir()):
                if path.suffix not in ('.c', '.h', '.objects'):
                    continue
                if path.name.startswith('cs-') or path.name.endswith('-checksum.c'):
                    continue
                info = tarfile.TarInfo(folder + '/' + path.name)
                info.size = path.stat().st_size
                with path.open('rb') as f:
                    result.addfile(info, f)


def generate(output):
    with tempfile.TemporaryDirectory() as tmp:
        for component in ('core', 'g++'):
            with tarfile.open(vendored(component)) as src:
                src.extractall(tmp, filter='data')
        build = Path(tmp) / 'build'
        build.mkdir()
        flags = {'CFLAGS': '-std=gnu89 -fcommon -O0 -g0 -w',
                 'CXXFLAGS': '-std=gnu++98 -fcommon -O0 -g0 -w',
                 'LC_ALL': 'C'}
        subprocess.run(['../gcc-4.2.4/configure', '--disable-bootstrap', '--disable-multilib',
                        '--disable-nls', '--enable-languages=c,c++', '--disable-libssp',
                        '--disable-libgomp', '--disable-shared', '--disable-threads',
                        '--disable-checking', '--disable-werror', '--without-headers'],
                       cwd=build, check=True, env={**os.environ, **flags})
        subprocess.run(['make', '-j1', 'configure-gcc', 'all-build-libiberty', 'all-libiberty',
                        'all-libcpp', 'all-libdecnumber'], cwd=build, check=True)
        shutil.copyfile(HERE / 'guest.mk', build / 'gcc/guest.mk')
        subprocess.run(['make', '-j1', '-f', 'guest.mk', 'list-guest', 'source-guest'],
                       cwd=build / 'gcc', check=True)
        snapshot(build, output)


if __name__ == '__main__':
    generate(Path(sys.argv[1]))
