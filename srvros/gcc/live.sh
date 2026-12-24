# Core is already extracted. All archive inputs were checked by srvrports.
set -e
recipe=$1
/build/unpack --strip-components=1 --files-from=$recipe/cxx.files gcc/gcc-g++-4.2.4.tar.bz2 extra
/build/unpack --files-from=$recipe/generated.files srvros/gcc/x86-64.tar.xz generated
export PYTHONHOME=$PWD/../python3
export PYTHONPATH=$PYTHONHOME/Lib
../python3/python3 -B -S "$recipe/live.py" "$SRVROS_OS"
cd build
sh build.sh
export SRVROS_GCC_ROOT=$PWD
sh smoke.sh
echo GCC_LIVE_OK
