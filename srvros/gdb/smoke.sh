set -e
/devkit/sdk/bin/cc -c -o probe.o probe.c
./gdb -nx -batch -x smoke.gdb probe.o
