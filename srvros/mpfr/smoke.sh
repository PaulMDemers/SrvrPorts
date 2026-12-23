set -e
/devkit/sdk/bin/cc -Isrc -o probe probe.c libmpfr.a -lgmp
./probe
