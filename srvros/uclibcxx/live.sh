# Reuse this transaction's GCC and Python builds before installation.
set -e
recipe=$1
patch -p1 -i "$recipe/srvros.patch"
cp "$recipe/system_configuration.h" include/system_configuration.h
cp "$recipe/smoke.cpp" smoke.cpp
export SRVROS_GCC_ROOT=$PWD/../gcc/build
export PYTHONHOME=$PWD/../python3
export PYTHONPATH=$PYTHONHOME/Lib
../python3/python3 -B -S "$recipe/stage.py" --live
sh build.sh
../gcc/build/g++ -nostdinc++ -nostdlib++ -Iinclude -o smoke smoke.cpp libuclibcxx.a
./smoke
echo UCLIBCXX_LIVE_OK
