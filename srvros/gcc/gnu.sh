set -e
./gcc -fuse-ld=bfd -g -MMD -MF gnu.d -MQ gnu.o -c gnu.c -o gnu.o
/fat/bin/cat gnu.d
./gcc -fuse-ld=bfd -o gnu-c gnu.o
./gnu-c
./gcc -fuse-ld=bfd -O2 -DEXTERNAL -o gnu-multi probe.c multiply.c
./gnu-multi
/devkit/sdk/bin/addr2line -f -s -j .text -e gnu.o 0
./g++ -fuse-ld=bfd -O2 -g -o gnu-cxx gnu.cpp
./gnu-cxx
echo GCC_GNU_OK
