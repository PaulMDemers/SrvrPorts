set -e
export CC=/devkit/sdk/bin/cc
export AR=/fat/bin/ar
export NINJA=/devkit/sdk/bin/samu
./meson setup demo out
/devkit/sdk/bin/samu -C out
/devkit/sdk/bin/python3 -B -S -c "assert b'message.h' in open('out/.ninja_deps', 'rb').read()"
/devkit/sdk/bin/samu -C out
./out/hello
