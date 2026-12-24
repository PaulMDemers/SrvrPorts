# Static interpreter with the live SQLite and zlib libraries.
set -e
recipe=$1
patch -p1 -i "$recipe/live.patch"
cp Modules/config.c.in Modules/config.c
cp "$recipe/hyperbolic.h" hyperbolic.h
sed 's|^#define PREFIX "/devkit/sdk/python3"|#define PREFIX "/out/local"|' "$recipe/pyconfig.h" > pyconfig.h
echo 'This interpreter links its extension modules statically.' > static.txt
gmake -rs -f "$recipe/live.mk" RECIPE="$recipe"
export PYTHONHOME=$PWD
export PYTHONPATH=$PWD/Lib
./python3 -B -S "$recipe/smoke.py"
./python3 -B -S "$recipe/sqlite_smoke.py" write smoke.db
./python3 -B -S "$recipe/sqlite_smoke.py" read smoke.db
./python3 -B -S -c 'import pdb'
echo PYTHON_LIVE_OK
