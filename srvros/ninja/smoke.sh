set -e
./ninja --version
./ninja -t targets
./ninja -j 1
./hello
./ninja -j 1
./ninja -t clean
./ninja
./hello
echo NINJA_BUILD_OK
