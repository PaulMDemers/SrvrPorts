set -e
./gcc --version
./g++ --version
./gcc -O2 -std=gnu17 -o c-check ../port/probe.c
./c-check
./g++ -O2 -std=gnu++17 -o cpp-check ../port/probe.cc
./cpp-check
echo GCC14_NATIVE_OK
