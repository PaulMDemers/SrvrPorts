set -e
mkdir build-gnulib bin
cp "$1/local.c" local.c
sed 's|/devkit/sdk/gdb|/out/local/bin|g' "$1/config.h" > config.h
patch -p1 -i "$1/srvros.patch"
cc -o prepare "$1/live.c"
./prepare "$1/sources"
sh build.sh
cc -c -o probe.o "$1/probe.c"
./bin/gdb -nx -batch -x "$1/smoke.gdb" probe.o > result
grep 'Symbol "srvr_square"' result
grep 'End of assembler dump.' result
grep 'GDB_SCRIPT_OK 42' result
