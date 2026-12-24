set -e
./gcc -std=gnu99 -O2 -o ar /build/sdk/ar/ar.c
./gcc -std=gnu99 -O2 -o elftools /build/sdk/elftools/elftools.c
./gcc -O2 -c multiply.c
./ar rcs libmultiply.a multiply.o
./ar t libmultiply.a
./elftools nm -g libmultiply.a
./gcc -O2 -DEXTERNAL -o linked probe.c -L. -lmultiply
./elftools size linked
./linked
echo GCC_PORTS_OK
