set -e
/devkit/sdk/bin/cc -I. -o probe probe.c libgmp.a
./probe
