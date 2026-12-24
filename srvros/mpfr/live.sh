# MPFR 4.2.2 has an empty PATCHES list. Preserve its C template and notices.
set -e
cp "$1/config.h" config.h
cp src/mparam_h.in src/mparam.h
cp tools/get_patches.sh src/get_patches.c
patch -p1 -i "$1/srvros.patch"
../gmp/gen-recipe mpfr "$1/live.files" > library.sh
sh library.sh
cc -Isrc -I../gmp -o probe "$1/probe.c" libmpfr.a ../gmp/libgmp.a
./probe
echo MPFR_LIVE_OK
