# Use the freshly built uClibc++ archive and the onboard C compiler.
set -e
recipe=$1
patch -p1 -i "$recipe/srvros.patch"
cp "$recipe/hello.c" hello.c
sed 's|/devkit/sdk/bin/cc|/fat/bin/cc|' "$recipe/build.ninja" > build.ninja
export SRVROS_GCC_ROOT=$PWD/../gcc/build
export PYTHONHOME=$PWD/../python3
export PYTHONPATH=$PYTHONHOME/Lib
../python3/python3 -B -S "$recipe/stage.py" --live
sh build.sh
sh "$recipe/smoke.sh"
echo NINJA_LIVE_OK
