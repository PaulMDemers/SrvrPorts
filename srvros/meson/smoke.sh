set -e
export CC=/devkit/sdk/bin/cc
export AR=/fat/bin/ar
export NINJA=/devkit/sdk/bin/samu
./meson setup demo out
/devkit/sdk/bin/samu -C out
./out/hello
