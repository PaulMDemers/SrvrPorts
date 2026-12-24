# The portkit builds GMP and MPFR in sibling directories first.
set -e
cp "$1/config.h" config.h
../gmp/gen-recipe mpc "$1/live.files" > library.sh
sh library.sh
cc -Isrc -I../mpfr/src -I../gmp -o probe "$1/probe.c" libmpc.a ../mpfr/libmpfr.a ../gmp/libgmp.a
./probe
echo MPC_LIVE_OK
