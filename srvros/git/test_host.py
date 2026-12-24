"""Run the local Git profile with Linux libc, then cross-link a SrvrOS ELF."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TINY = Path('build/ports/tinycc').resolve()


def run(*cmd, cwd=None, env=None):
    result = subprocess.run(cmd, cwd=cwd or work, env=env, capture_output=True)
    if result.returncode:
        sys.stderr.buffer.write(result.stdout + result.stderr)
        result.check_returncode()
    return result.stdout


def check(condition, message):
    if not condition:
        raise SystemExit(message)


with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    run(sys.executable, HERE / 'stage.py', work)
    sources = (work / 'sources').read_text().splitlines()
    run('cc', '-std=gnu99', '-fcommon', '-I.', '-Izlib', '-o', 'git',
        *(name + '.c' for name in sources))

    env = {'HOME': temp, 'GIT_CONFIG_NOSYSTEM': '1', 'PATH': os.environ['PATH'],
           'LC_ALL': 'C', 'TZ': 'UTC'}
    output = run('sh', 'smoke.sh', env=env)
    for marker in (b'A  sample.txt', b'+beta', b'GIT_HISTORY_OK', b'GIT_MERGE_OK'):
        check(marker in output, f'missing smoke result {marker!r}')
    repo = work / 'git-smoke'
    run('git', 'fsck', '--full', cwd=repo, env=env)
    check(run('git', 'rev-list', '--count', 'HEAD', cwd=repo, env=env) == b'5\n',
          'expected five commits')
    check(not run('git', 'status', '--porcelain', cwd=repo, env=env), 'dirty merge')
    check(run('git', 'show', 'HEAD:topic.txt', cwd=repo, env=env) == b'topic\n',
          'missing merged file')

    # The seed compiler's runtime lacks the floating-point conversion helpers
    # in guest bootstrap runtime.o. Add that source to a private SDK copy.
    sdk = work / 'sdk'
    sdk.mkdir()
    shutil.copytree(TINY / 'sdk/include', sdk / 'include')
    tcc = TINY / 'tcc-0.9.27'
    run('cc', '-I', tcc, f'-DSDK="{sdk}"', HERE.parent / 'tinycc/cc.c',
        tcc / 'libtcc.c', '-lm', '-o', 'workcc')
    run('./workcc', '-r', '-o', 'sdk/runtime.o', TINY / 'sdk/runtime.o', tcc / 'lib/libtcc1.c')
    run(sys.executable, HERE.parent / 'ar/stage.py', work / 'ar')
    run('cc', '-o', 'ar/ar', 'ar/ar.c')

    (work / 'git').rename(work / 'host-git')
    # Follow the guest command sequence but never run target code on Linux.
    for line in (work / 'build.sh').read_text().splitlines():
        if line.startswith('$cc ') or line.startswith('$ar '):
            cmd, *args = line.split()
            run('./workcc' if cmd == '$cc' else './ar/ar', *args)
    check((work / 'git').read_bytes()[:7] == b'\x7fELF\x02\x01\x01', 'bad target ELF')
    print('Git local history, recursive merge, system Git fsck and TinyCC cross-link passed')
