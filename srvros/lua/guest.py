"""Prepare the matched SrvrOS Lua runtime and CLI for native compilation."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


here = Path(__file__).resolve().parent
os_root = here.parents[2]
upstream = here.parents[1] / 'upstream'
dest = Path(sys.argv[1]).resolve()
if upstream == dest or upstream in dest.parents:
    raise SystemExit('output must be outside the upstream source tree')
for component, pin in (('lua', '6e22fedb74cf0c9b6656e9fce8b7331db847c605'),
                       ('linenoise', 'dc83cc373ac2058030eb3cf5e404959a26fef112')):
    repo = upstream / component
    if subprocess.check_output(['git', '-C', repo, 'rev-parse', 'HEAD'], text=True).strip() != pin:
        raise SystemExit(f'unexpected {component} revision')
    subprocess.run(['git', '-C', repo, 'diff', '--quiet', 'HEAD', '--', '*.h', '*.c', 'LICENSE'], check=True)
dest.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([sys.executable, os_root / 'tools/prepare_lua_port.py',
                    upstream / 'lua', tmp], check=True)
    sources = [dest / c.name for c in Path(tmp).glob('*.c')]
    for file in Path(tmp).iterdir():
        if file.suffix in ('.c', '.h'):
            shutil.copyfile(file, dest / file.name)
(dest / 'lua_config.h').write_text((here.parent / 'lua_config.h').read_text() + '''
#if defined(__TINYC__) && !defined(__builtin_huge_val)
#define __builtin_huge_val() ((union { unsigned long bits; double value; }){0x7ff0000000000000UL}).value
#endif
''')
shutil.copyfile(os_root / 'userspace/lua/lua_srvros.c', dest / 'lua_srvros.c')
shutil.copyfile(here.parent / 'linenoise.c', dest / 'linenoise.c')
for name in ('linenoise.h', 'LICENSE'):
    shutil.copyfile(upstream / 'linenoise' / name, dest / name)
sources.extend([dest / 'linenoise.c', dest / 'lua_srvros.c'])
sources.sort()
for c in sources:
    c.write_text('#include "lua_config.h"\n' + c.read_text())
cc = '/build/sdk/bootstrap/workcc'
commands = ['set -e']
objects = []
for offset in range(0, len(sources), 6):
    part = ' '.join(c.name for c in sources[offset:offset + 6])
    obj = f'part{offset}.o'
    objects.append(obj)
    commands.append(f'{cc} -I. -DNDEBUG -Dl_signalT=int -r -o {obj} {part}')
commands.append(f'{cc} -o lua ' + ' '.join(objects))
(dest / 'build.sh').write_text('\n'.join(commands) + '\n')
