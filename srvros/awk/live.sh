set -e
patch -p1 -i "$1/srvros.patch"
cp "$1/config.h" "$1/compat.c" .
mv awk.h original.h
cat config.h original.h > awk.h
../byacc/byacc -d -b awkgram awkgram.y
cc -I. -o maketab maketab.c
./maketab awkgram.tab.h > proctab.c
cc -I. -o awk awkgram.tab.c b.c main.c parse.c proctab.c tran.c lib.c run.c lex.c compat.c /build/devkit-alloc.o
echo 'alpha 7' > sample
echo 'beta 35' >> sample
./awk '{s += $2} END {print NR, s, toupper("Abc")}' sample > result
echo '2 42 ABC' > expected
cmp expected result
echo AWK_LIVE_OK
