# Generate KWSys headers from the verified bootstrap and templates in SrvrOS.
set -e
recipe=$1
patch -p1 -i "$recipe/srvros.patch"
cp "$recipe/cmVersionConfig.h" cmVersionConfig.h
cp "$recipe/smoke.cmake" smoke.cmake
mkdir demo
cp "$recipe/demo/CMakeLists.txt" demo/CMakeLists.txt
cp "$recipe/demo/main.c" demo/main.c
export SRVROS_GCC_ROOT=$PWD/../gcc/build
export PYTHONHOME=$PWD/../python3
export PYTHONPATH=$PYTHONHOME/Lib
../python3/python3 -B -S "$recipe/stage.py" --live
sh build.sh
export CMAKE_ROOT=$PWD
./cmake -P smoke.cmake
mkdir out
cd out
../cmake -DCMAKE_SYSTEM_NAME=Generic -DCMAKE_C_COMPILER:FILEPATH=/fat/bin/cc -DCMAKE_MAKE_PROGRAM=/fat/bin/gmake ../demo
/fat/bin/gmake
./hello
echo CMAKE_LIVE_OK
