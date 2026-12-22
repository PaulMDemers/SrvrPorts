set -e
export CMAKE_ROOT=/devkit/sdk/cmake
./cmake -P smoke.cmake
mkdir -p out
cd out
../cmake -DCMAKE_SYSTEM_NAME=Generic -DCMAKE_C_COMPILER:FILEPATH=/devkit/sdk/bin/cc -DCMAKE_MAKE_PROGRAM=/fat/bin/gmake ../demo
/fat/bin/gmake
./hello
