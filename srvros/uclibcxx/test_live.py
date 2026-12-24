"""Replay live C++ package preparation and compare with the offline SDK."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from generate_live import PORTS, manifests


def check(work, name, unpack):
    recipe = PORTS / name
    offline = work / 'reference' / name
    offline.mkdir(parents=True)
    for file, expected in manifests(name, offline).items():
        assert (recipe / file).read_text() == expected, (name, file)
    live = work / name
    upstream = PORTS.parent / 'upstream' / name
    archive, = upstream.glob('*.tar.*')
    subprocess.run([unpack, '--strip-components=1', '--files-from=' + str(recipe / 'live.files'),
                    archive, live], check=True)
    if name == 'uclibcxx':
        (live / name).mkdir()
        for license in ('GPL-2', 'LGPL-2.1'):
            shutil.copyfile(upstream / license, live / name / license)
    script = (recipe / 'live.sh').read_text()
    before, after = script.split('\nsh build.sh\n')
    assert name.upper() + '_LIVE_OK' in after
    subprocess.run(['sh', '-c', before, 'live.sh', recipe], cwd=live,
                   env=dict(os.environ, PATH=str(work / 'bin') + os.pathsep + os.environ['PATH']),
                   check=True)
    # Check all generated headers and command lists. The live layout
    # selects the new drivers, releases intermediates and uses a larger heap.
    for file in offline.rglob('*'):
        if not file.is_file():
            continue
        rel = file.relative_to(offline)
        if str(rel) in ('smoke.sh', 'Modules/IntelVSImplicitPath/hello.f'):
            continue
        if name == 'uclibcxx' and file.name in ('GPL-2', 'LGPL-2.1'):
            rel = Path(name) / rel
        actual = (live / rel).read_bytes()
        expected = file.read_bytes()
        if str(rel) == 'build.sh':
            actual = b''.join(line for line in actual.splitlines(keepends=True)
                              if not line.startswith(b'rm '))
            expected = expected.replace(b'/devkit/sdk/bin/cc', b'/fat/bin/cc')
            expected = expected.replace(b'/devkit/sdk/bin/', b'../gcc/build/')
            if name == 'cmake':
                expected = expected.rstrip() + b' /build/devkit-alloc.o\n'
        elif str(rel) == 'cmConfigure.h':
            expected = expected.replace(b'/devkit/sdk/cmake', b'/out/local/share/cmake-2.8')
        elif str(rel) in ('Modules/CMakeDetermineCompilerId.cmake', 'Modules/Compiler/TinyCC-C.cmake',
                           'build.ninja'):
            expected = expected.replace(b'/devkit/sdk/bin/cc', b'/fat/bin/cc')
        assert actual == expected, (name, rel)
    for item in (recipe / 'live.install').read_text().splitlines():
        src, dest = re.fullmatch(r'\{"([^"]+)", "([^"]+)"\},', item).groups()
        assert not Path(dest).is_absolute() and '..' not in Path(dest).parts
        if src not in ('libuclibcxx.a', 'cmake', 'ninja'):
            assert (live / src).stat().st_size, (name, src)
    print(name, 'live sources, generated headers and recipes match')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unpack', type=Path, help='host build of the SrvrOS unpacker')
    parser.add_argument('--patch', type=Path, help='optional Linux-hosted SrvrOS patch')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'bin').mkdir()
        if args.patch:
            (root / 'bin/patch').symlink_to(args.patch.resolve(strict=True))
        (root / 'python3').mkdir()
        wrapper = root / 'python3/python3'
        wrapper.write_text('#!/bin/sh\nunset PYTHONHOME PYTHONPATH\nexec python3 "$@"\n')
        wrapper.chmod(0o755)
        for package in ('uclibcxx', 'ninja', 'cmake'):
            check(root, package, args.unpack.resolve(strict=True))
