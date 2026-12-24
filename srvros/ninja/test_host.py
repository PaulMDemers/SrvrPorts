"""Build the staged Ninja sources on Linux and exercise a small manifest."""
from pathlib import Path
import os
import shlex
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from stage import stage


def check(root):
    stage(root)

    def run(*cmd, capture=False):
        return subprocess.run(cmd, cwd=root, check=True, text=True,
                              stdout=subprocess.PIPE if capture else None).stdout

    # Replay the guest recipe serially with the host compiler and C++ library.
    for line in (root / 'build.sh').read_text().splitlines():
        if line == 'set -e':
            continue
        path, *args = shlex.split(line)
        tool = Path(path).name
        args = [a for a in args if a not in (
            '-nostdinc++', '-nostdlib++', '-I../uclibcxx/include', '../uclibcxx/libuclibcxx.a')]
        if tool == 'g++' and '-c' in args:
            args.extend(['-std=gnu++98', '-fno-rtti', '-fno-exceptions', '-DNINJA_SHELL="/bin/sh"'])
        run(tool, *args)
    manifest = root / 'build.ninja'
    manifest.write_text(manifest.read_text().replace('/devkit/sdk/bin/cc', 'cc'))
    assert run('./ninja', '--version', capture=True).strip() == '1.7.2'
    # The SrvrOS exFAT importer gives source files with unknown timestamps
    # an mtime of zero. The file must still be usable as a build input.
    os.utime(root / 'hello.c', (0, 0))
    result = run('sh', 'smoke.sh', capture=True)
    assert result.count('NINJA_HELLO_OK') == 2 and 'no work to do' in result, result
    assert 'NINJA_BUILD_OK' in result
    # Ninja 1.7 compares mtimes as whole seconds. Backdate the built object
    # so this edit is visible even when the host completes within one second.
    source = root / 'hello.c'
    source.write_text(source.read_text().replace('HELLO_OK', 'REBUILD_OK'))
    earlier = int(source.stat().st_mtime) - 2
    os.utime(root / 'hello.o', (earlier, earlier))
    run('./ninja', '-j', '1')
    assert run('./hello', capture=True).strip() == 'NINJA_REBUILD_OK'
    source.write_text('#error intentional Ninja subprocess failure\n')
    os.utime(root / 'hello.o', (earlier, earlier))
    result = subprocess.run(['./ninja'], cwd=root, capture_output=True, text=True)
    assert result.returncode == 1 and 'intentional Ninja subprocess failure' in result.stdout


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder))
    print('Ninja host checks passed')
