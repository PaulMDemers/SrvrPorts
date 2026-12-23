set -e
case "x$1" in
    xlive) cc=/fat/bin/cc; ar=/fat/bin/ar ;;
    x) cc=/build/sdk/bootstrap/workcc; ar=/build/sdk/ar/ar ;;
    *) exit 2 ;;
esac
cd libpkgconf
$cc -I.. -DPKGCONFIG_IS_STATIC -r -o lib1.o argvsplit.c audit.c bsdstubs.c buffer.c cache.c
$cc -I.. -DPKGCONFIG_IS_STATIC -r -o lib2.o client.c dependency.c fileio.c fragment.c parser.c
$cc -I.. -DPKGCONFIG_IS_STATIC -r -o lib3.o path.c personality.c pkg.c queue.c tuple.c
cd ..
$ar rcs libpkgconf.a libpkgconf/lib1.o libpkgconf/lib2.o libpkgconf/lib3.o
$cc -I. -Icli -DPKGCONFIG_IS_STATIC -o pkgconf cli/main.c cli/getopt_long.c cli/renderer-msvc.c libpkgconf.a
cp pkgconf pkg-config
chmod 755 pkg-config
./pkg-config --version
