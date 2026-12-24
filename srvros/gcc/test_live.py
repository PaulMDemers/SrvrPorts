"""Replay the native generators on Linux and optionally cross-link the front ends."""
import argparse
import os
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
    ):
        flags = ['--strip-components=1']
        subprocess.run([unpack, *flags, '--files-from=' + str(HERE / members), archive, dest], check=True)
    live.prepare(source, ROOT)
    build = source / 'build'
    # The configuration describes SrvrOS libc. The Linux test compiler
    # sees a different strsignal declaration and needs libm explicitly.
    wrapper = work / 'cc'
    wrapper.write_text('#!/bin/sh\nexec /usr/bin/cc -std=gnu89 -fcommon -w '
                       '-DHAVE_STRSIGNAL=1 -DHAVE_DECL_STRSIGNAL=1 "$@"\n')
    wrapper.chmod(0o700)
    env = dict(os.environ, GCC_AWK='awk', GCC_HEAP='-lm', GCC_STDIO='', LC_ALL='C',
               PATH=str(work) + ':' + os.environ['PATH'])
    subprocess.run(['sh', 'generate.sh'], cwd=build, check=True, env=env)
    live.finish(build)
    reference = work / 'reference'
    guest.stage(reference)
    # The offline SDK is an independent comparison after live generation.
    # Paths, condition folding and the platform config can legitimately differ.
    def units(script, compiler):
        commands = [line for line in script.read_text().splitlines() if ' -DHAVE_CONFIG_H ' in line]
        assert commands and all(line.startswith(compiler + ' -DHAVE_CONFIG_H ') for line in commands)
        return [line[len(compiler):] for line in commands]

    expected = units(reference / 'build.sh', '/build/sdk/bootstrap/workcc')
    assert units(build / 'build.sh', 'cc') == expected
    assert units(build / 'stage2.sh', './gcc -fuse-ld=bfd -std=gnu89') == expected
    for name in ['options.c', 'options.h', 'genrtl.c', 'genrtl.h', 'tree-check.h',
                 'gt-c-decl.h', 'gt-cp-tree.h', 'gtype-c.h', 'gtype-cp.h']:
        path = Path('src/gcc') / name
        assert (build / path).read_bytes() == (reference / path).read_bytes(), path
    for folder in ['include', 'cxx']:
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
    libc = ROOT / 'userspace/lib/src'
    (build / 'stdio.c').write_text('#include "compat.h"\n' +
                                   (libc / 'posix_stdio.c').read_text())
    subprocess.run([cc, '-I.', '-I' + str(HERE.parent / 'tinycc/bootstrap'), '-I' + str(libc),
                    '-DSRVROS_DEVKIT_STDIO', '-c', '-o', '../gen-stdio.o', 'stdio.c'],
                   check=True, cwd=build)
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
