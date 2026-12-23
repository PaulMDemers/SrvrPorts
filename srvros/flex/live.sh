# Run at the verified release root after building M4 in the sibling m4 tree.
set -e
cd src
/fat/bin/patch -p1 -i "$1/srvros.patch"
cp "$1/config.h" config.h
/fat/bin/sh "$1/build.sh" /fat/bin/cc
export M4=../../m4/src/m4
./flex -o smoke.c "$1/smoke.l"
/fat/bin/cc -o smoke smoke.c
./smoke > smoke.out
echo FLEX_SMOKE_42 > smoke.expected
cmp smoke.expected smoke.out
cat smoke.out
