# Reuse the Binutils port's build and emulation generator for the large link.
set -e
cd /out/sdk/bfd
mkdir bin
cp ../port/config.h config.in
cp ../port/scripts.h scripts.h
cp bfd/version.h bfdver.h
patch -p1 -i ../port/srvros.patch
mv opcodes/i386-tbl.h opcodes/i386-tbl.in
cc -o prepare ../port/live.c
./prepare ../port/sources
export BFD_HEAP=../work/heap.o
sh build.sh
bin/gld --version
echo GCC14_LINKER_OK
