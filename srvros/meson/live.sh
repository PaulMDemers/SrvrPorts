# Build and exercise Meson with this command's Python and Samurai prerequisites.
set -e
recipe=$1
patch -p1 -i "$recipe/srvros.patch"
cc -DSRVRPORTS -o meson "$recipe/launcher.c"
mkdir demo
cp "$recipe/demo/main.c" demo/main.c
cp "$recipe/demo/message.c" demo/message.c
cp "$recipe/demo/message.h" demo/message.h
cp "$recipe/demo/meson.build" demo/meson.build
export CC=/fat/bin/cc
export AR=/fat/bin/ar
export NINJA=$PWD/../samurai/samu
export PYTHONHOME=$PWD/../python3
export PYTHONPATH=$PYTHONHOME/Lib
../python3/python3 -B -S meson.py --version
../python3/python3 -B -S meson.py setup demo out
../samurai/samu -C out -j 1
../python3/python3 -B -S -c "assert b'message.h' in open('out/.ninja_deps', 'rb').read()"
../samurai/samu -C out -j 1
./out/hello
echo MESON_LIVE_OK
