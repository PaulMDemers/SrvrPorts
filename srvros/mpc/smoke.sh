set -e
/devkit/sdk/bin/cc -Isrc -o probe probe.c libmpc.a -lmpfr -lgmp
./probe
