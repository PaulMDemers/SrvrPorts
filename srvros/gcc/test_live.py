"""Compare native staging with the offline SDK and optionally cross-link both frontends."""
import argparse
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

import guest
import live


HERE = guest.HERE
ROOT = HERE.parents[2]


def test(work, unpack, cc):
    source = work / 'source'
    for archive, members, dest in (
        (guest.vendored('core'), 'live.files', source),
        (guest.vendored('g++'), 'cxx.files', source / 'extra'),
        (HERE / 'x86-64.tar.xz', 'generated.files', source / 'generated'),
    ):
        flags = ['--strip-components=1'] if members != 'generated.files' else []
        subprocess.run([unpack, *flags, '--files-from=' + str(HERE / members), archive, dest], check=True)
    live.prepare(source, ROOT)
    build = source / 'build'
    reference = work / 'reference'
    guest.stage(reference)
    for folder in ['src', 'include', 'cxx']:
        def tree(root):
            return {path.relative_to(root) for path in (root / folder).rglob('*') if path.is_file()}
        assert tree(build) == tree(reference), tree(build) ^ tree(reference)
        for path in tree(build):
            assert (build / path).read_bytes() == (reference / path).read_bytes(), path
    assert (build / 'app.ld').read_bytes() == (reference / 'app.ld').read_bytes()
    print('GCC_LIVE_SOURCES_OK', flush=True)
    if not cc:
        return
    heap = build / 'devkit-alloc.o'
    (build / 'devkit_heap.inc').write_bytes((ROOT / 'tools/devkit/heap.inc').read_bytes())
    (build / 'devkit_lock.h').write_bytes((ROOT / 'tools/devkit/lock.h').read_bytes())
    (build / 'alloc.c').write_text('#include "compat.h"\n' +
                                  (ROOT / 'userspace/lib/src/posix_alloc.c').read_text())
    subprocess.run([cc, '-I.', '-I' + str(HERE.parent / 'tinycc/bootstrap'), '-DSRVROS_DEVKIT_HEAP',
                    '-c', '-o', heap, 'alloc.c'], check=True, cwd=build)
    for line in (build / 'build.sh').read_text().splitlines():
        if line.startswith('cc '):
            args = shlex.split(line.replace('/build/devkit-alloc.o', str(heap)))
            subprocess.run([cc, *args[1:]], check=True, cwd=build)
    for name in ('cc1', 'cc1plus', 'gcc', 'g++'):
        assert (build / name).read_bytes().startswith(b'\x7fELF')
    for line in (HERE / 'live.install').read_text().splitlines():
        product, dest = re.findall('"([^"]+)"', line)
        assert (source / product).stat().st_size, dest
    print('GCC_LIVE_CROSS_OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unpack', type=Path)
    parser.add_argument('--cc', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp), args.unpack.resolve(), args.cc.resolve() if args.cc else None)
