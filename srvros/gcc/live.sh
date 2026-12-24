# Core is already extracted. All archive inputs were checked by srvrports.
set -e
recipe=$1
/build/unpack --strip-components=1 --files-from=$recipe/cxx.files gcc/gcc-g++-4.2.4.tar.bz2 extra
export GCC_AWK=$PWD/../awk/awk
export GCC_HEAP=/build/devkit-alloc.o
export GCC_STDIO=$PWD/gen-stdio.o
cc -I/build/sdk/bootstrap -I/build -DSRVROS_DEVKIT_STDIO -c -o "$GCC_STDIO" /build/sdk/bootstrap/lib/posix_stdio.c
export PYTHONHOME=$PWD/../python3
export PYTHONPATH=$PYTHONHOME/Lib
../python3/python3 -B -S "$recipe/live.py" "$SRVROS_OS"
cd build
sh generate.sh
cd ..
../python3/python3 -B -S "$recipe/live.py" --finish
cd build
sh build.sh
export SRVROS_GCC_ROOT=$PWD
sh smoke.sh
echo GCC_LIVE_OK
