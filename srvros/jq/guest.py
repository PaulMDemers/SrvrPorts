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
(dest / 'config.h').write_text((here / 'config.h').read_text() + '''#ifdef __TINYC__
#ifndef __builtin_nanf
#define __builtin_nanf(x) ((union { unsigned bits; float value; }){0x7fc00000U}).value
#endif
#ifndef __builtin_huge_valf
#define __builtin_huge_valf() ((union { unsigned bits; float value; }){0x7f800000U}).value
#endif
#include <stdint.h>
#ifndef INTMAX_MIN
#define INTMAX_MIN INT64_MIN
#define INTMAX_MAX INT64_MAX
#endif
#ifndef __PTRDIFF_MAX__
#define __PTRDIFF_MAX__ INT64_MAX
#endif
#include <math.h>
#include <float.h>
#undef isnormal
#define isnormal(n) (isfinite(n) && ((n)>=DBL_MIN || (n)<=-DBL_MIN))
#endif
''')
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
