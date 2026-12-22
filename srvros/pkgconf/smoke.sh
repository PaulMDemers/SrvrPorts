set -e
export PKG_CONFIG_PATH=.
./pkgconf --exists demo
./pkgconf --atleast-version=1.2 base
./pkg-config --modversion demo
./pkg-config --cflags --libs demo
echo PKGCONF_OK
