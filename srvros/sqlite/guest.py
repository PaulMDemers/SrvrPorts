"""Stage SQLite's amalgamation and the same static shell/VFS as build.mk."""
from pathlib import Path
import shutil
import sys


here = Path(__file__).resolve().parent
src = here.parents[1] / 'upstream/sqlite'
dest = Path(sys.argv[1]).resolve()
if src == dest or src in dest.parents:
    raise SystemExit('output must be separate from upstream')
dest.mkdir(exist_ok=True, parents=True)
flags = (here / 'build.mk').read_text().replace('\\\n', ' ').split('SQLITE_CLI_FLAGS := ', 1)[1].splitlines()[0]
with (dest / 'config.h').open('w') as output:
    for flag in flags.split():
        if not flag.startswith('-D'):
            raise SystemExit('unexpected SQLite configuration')
        key, _, value = flag[2:].partition('=')
        print('#define', key, value or '1', file=output)
    output.write('''#ifdef __TINYC__
#ifndef __builtin_nanf
#define __builtin_nanf(x) ((union { unsigned bits; float value; }){0x7fc00000U}).value
#endif
#ifndef __builtin_huge_valf
#define __builtin_huge_valf() ((union { unsigned bits; float value; }){0x7f800000U}).value
#endif
#endif
''')
for name in ('README.srvros', 'sqlite3.h', 'sqlite3ext.h'):
    shutil.copyfile(src / name, dest / name)
shutil.copyfile(src / 'shell.c', dest / 'upstream_shell.c')
shutil.copyfile(here / 'memory.h', dest / 'memory.h')
for name in ('sqlite3.c', 'vfs.c', 'shell.c'):
    contents = ((src if name == 'sqlite3.c' else here) / name).read_text()
    if name == 'shell.c':
        contents = contents.replace('../../upstream/sqlite/shell.c', 'upstream_shell.c')
    (dest / name).write_text('#include "config.h"\n' + contents)
(dest / 'build.sh').write_text("""set -e
/build/sdk/bootstrap/workcc -I. -c -o sqlite3.o sqlite3.c
/build/sdk/bootstrap/workcc -I. -o sqlite3 vfs.c shell.c sqlite3.o
""")
