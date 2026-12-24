# Run in the selected release tree. The portkit puts /fat/bin first.
set -e
cp "$1/config.h" config.h
cp gmp-h.in gmp.h
cp mpn/generic/gmp-mparam.h gmp-mparam.h
echo '#include <stddef.h>' > alloca.h
patch -p1 -i "$1/srvros.patch"
cc -o gen-recipe "$1/live.c"
./gen-recipe gmp "$1/live.files" > library.sh
cc -I. -o gen-fac gen-fac.c
cc -I. -o gen-sieve gen-sieve.c
cc -I. -o gen-fib gen-fib.c
cc -I. -o gen-bases gen-bases.c
cc -I. -o gen-trialdivtab gen-trialdivtab.c
cc -I. -o gen-jacobitab gen-jacobitab.c
cc -I. -o gen-psqr gen-psqr.c
./gen-fac 64 0 > fac_table.h
./gen-sieve 64 > sieve_table.h
./gen-fib header 64 0 > fib_table.h
./gen-fib table 64 0 > mpn/fib_table.c
./gen-bases header 64 0 > mp_bases.h
./gen-bases table 64 0 > mpn/mp_bases.c
./gen-trialdivtab 64 8000 > trialdivtab.h
./gen-jacobitab > mpn/jacobitab.h
./gen-psqr 64 0 > mpn/perfsqr.h
sh library.sh
cc -I. -o probe "$1/probe.c" libgmp.a
./probe
echo GMP_LIVE_OK
