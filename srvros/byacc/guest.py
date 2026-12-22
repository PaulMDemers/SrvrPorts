"""Prepare Berkeley Yacc for compilation by workcc within the guest."""
from pathlib import Path
import shutil
import subprocess
import sys


here = Path(__file__).resolve().parent
os_root = here.parents[2]
src = here.parents[1] / 'upstream/byacc'
dest = Path(sys.argv[1]).resolve()
if (src / 'VERSION').read_text().strip() != '20260126':
    raise SystemExit('unexpected Berkeley Yacc snapshot')
dest.mkdir(exist_ok=True, parents=True)
names = ('closure error graph lalr lr0 mkpar mstring output reader symtab '
         'verbose warshall yaccpar main').split()
for file in ('defs.h', 'LICENSE', 'VERSION'):
    shutil.copyfile(src / file, dest / file)
shutil.copyfile(here.parent / 'byacc_config.h', dest / 'byacc_config.h')
subprocess.run([sys.executable, os_root / 'tools/prepare_byacc_port.py',
                src / 'main.c', dest / 'main.c'], check=True)
for name in names:
    c = name + '.c'
    text = ((dest if name == 'main' else src) / c).read_text()
    (dest / c).write_text('#include "byacc_config.h"\n' + text)
# The guest shell accepts at most 16 arguments after the program name.
# Keep both commands short by partially linking the first seven sources.
cc = '/build/sdk/bootstrap/workcc'
sources = [name + '.c' for name in names]
commands = [
    'set -e',
    f'{cc} -I. -r -o parser.o ' + ' '.join(sources[:7]),
    f'{cc} -I. -o byacc parser.o ' + ' '.join(sources[7:]),
]
(dest / 'build.sh').write_text('\n'.join(commands) + '\n')
