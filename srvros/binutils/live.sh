# Build from the selected 2.24 release files with /fat/bin on PATH.
set -e
mkdir bin
cp "$1/config.h" config.in
cp "$1/scripts.h" scripts.h
cp bfd/version.h bfdver.h
patch -p1 -i "$1/srvros.patch"
mv opcodes/i386-tbl.h opcodes/i386-tbl.in
cc -o prepare "$1/live.c"
./prepare "$1/sources"
# GNU assembly and partial links of GCC need the development allocator.
# The Linux recipe test uses its host libc.
case "x$SRVROS_OS" in
    x) export BFD_HEAP= ;;
    *) export BFD_HEAP=/build/devkit-alloc.o ;;
esac
sh build.sh
cd bin
cp "$1/probe.s" probe.s
sh "$1/smoke.sh"
./gld -shared -z noexecstack --hash-style=sysv -z max-page-size=4096 -o square.so combined.o
cc -o check-module "$1/check-module.c"
./check-module
echo BINUTILS_LIVE_OK
