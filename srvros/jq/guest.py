"""Stage the pinned jq release, generated sources and static port adapters."""
from pathlib import Path
import shutil
import subprocess
import sys


here = Path(__file__).resolve().parent
src = here.parents[1] / 'upstream/jq'
dest = Path(sys.argv[1]).resolve()
if src == dest or src in dest.parents:
    raise SystemExit('output must be separate from upstream')
subprocess.run([sys.executable, here / 'prepare.py', src, dest], check=True)
shutil.copyfile(here / 'tests/upstream-selected.test', dest / 'upstream-selected.test')
for name in ('COPYING', 'AUTHORS'):
    shutil.copyfile(src / name, dest / name)
for name in ('libgen.h', 'entropy.c', 'dirname.c'):
    shutil.copyfile(here / name, dest / name)
shutil.copyfile(here / 'config.h', dest / 'config.h')
for folder in ('src', 'vendor/decNumber'):
    (dest / folder).mkdir(exist_ok=True, parents=True)
    for header in (src / folder).glob('*.h'):
        if header.name != 'version.h':
            shutil.copyfile(header, dest / folder / header.name)
names = (here / 'build.mk').read_text().split('JQ_NAMES := ', 1)[1].splitlines()[0].split()
sources = ['src/' + n + '.c' for n in names] + ['vendor/decNumber/decContext.c', 'vendor/decNumber/decNumber.c']
for file in sources:
    (dest / file).write_text('#include "config.h"\n' + (src / file).read_text())
sources.extend(['dirname.c', 'entropy.c'])
cc = '/build/sdk/bootstrap/workcc'
commands = ['set -e']
objects = []
for offset in range(0, len(sources), 5):
    part = ' '.join(sources[offset:offset + 5])
    obj = f'part{offset}.o'
    objects.append(obj)
    commands.append(f'{cc} -I. -Isrc -Ivendor -r -o {obj} {part}')
commands.append(f'{cc} -o jq ' + ' '.join(objects))
(dest / 'build.sh').write_text('\n'.join(commands) + '\n')
