set -e
cd /out/sdk/stage2
sh ../port/check.sh
./g++ -std=gnu++17 -pthread -o hosted-test ../port/hosted.cc
./hosted-test
./g++ -std=gnu++23 -o modern-test ../port/modern.cc
./modern-test
echo GCC14_REBUILD_OK
