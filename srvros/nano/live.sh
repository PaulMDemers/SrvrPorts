# Build at the verified release root. Reuse the tiny profile's compiler inputs.
set -e
cd src
patch -p1 -i "$1/srvros.patch"
cp "$1/config.h" "$1/curses.h" "$1/terminal.c" "$1/srvros.c" "$1/srvros.h" .
echo '/* Release tarball, no VCS revision. */' > revision.h
sed 's|/build/sdk/bootstrap/workcc|cc|' "$1/build.sh" > build.sh
sh build.sh
cc -o ptycheck "$1/ptycheck.c"
./nano --version
./ptycheck
echo NANO_LIVE_OK
