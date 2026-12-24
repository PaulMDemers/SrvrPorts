"""Stage One True Awk to generate and compile the parser entirely in SrvrOS."""
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
from prepare import FILES, prepare_sources


here = Path(__file__).resolve().parent
src = here.parents[1] / 'upstream/awk'
dest = Path(sys.argv[1]).resolve()
prepare_sources(src, dest)
shutil.copyfile(src / 'LICENSE', dest / 'LICENSE')
shutil.copyfile(here / 'compat.c', dest / 'compat.c')
shutil.copyfile(here / 'config.h', dest / 'config.h')
for name in FILES:
    if name.endswith('.c'):
        c = dest / name
        c.write_text('#include "config.h"\n' + c.read_text())
(dest / 'build.sh').write_text("""set -e
../byacc/byacc -d -b awkgram awkgram.y
/build/sdk/bootstrap/workcc -I. -o maketab maketab.c
./maketab awkgram.tab.h > proctab.c
/build/sdk/bootstrap/workcc -I. -o awk awkgram.tab.c b.c main.c parse.c proctab.c tran.c lib.c run.c lex.c compat.c
""")
