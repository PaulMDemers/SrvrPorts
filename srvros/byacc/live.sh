set -e
patch -p1 -i "$1/srvros.patch"
cp "$1/../byacc_config.h" config.h
cc -I. -DHAVE_CONFIG_H -r -o parser.o closure.c error.c graph.c lalr.c lr0.c mkpar.c mstring.c
cc -I. -DHAVE_CONFIG_H -o byacc parser.o output.c reader.c symtab.c verbose.c warshall.c yaccpar.c main.c /build/devkit-alloc.o
./byacc -d -b test "$1/smoke.y"
cc -o test test.tab.c
./test > result
echo BYACC_LIVE_OK > expected
cmp expected result
cat result
