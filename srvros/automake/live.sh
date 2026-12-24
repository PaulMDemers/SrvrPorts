# Reuse the private Autoconf installation for all pre-install tests.
set -e
recipe=$1
patch -p1 -i "$recipe/live.patch"
cp "$recipe/../autoconf/launcher.c" launcher.c
cp "$recipe/configure.ac" configure.ac
cp "$recipe/hello.c" hello.c
sed 's|/devkit/sdk/bin/cc|/fat/bin/cc|' "$recipe/Makefile.am" > Makefile.am
cc -DAUTOMAKE -o prepare "$recipe/../autoconf/prepare.c"
work=$PWD/../autoconf/work
./prepare "$work"
cc -o aclocal aclocal.c
cc -o automake automake.c
cc -o "$work/bin/aclocal" work-aclocal.c
cc -o "$work/bin/automake" work-automake.c
export PATH=$work/bin:/fat/bin:/
export CONFIG_SHELL=$work/bin/dash
export SHELL=$CONFIG_SHELL
export MAKE=/fat/bin/gmake
export PERL5LIB=$PWD/../perl/lib
export M4=$work/bin/m4
"$work/bin/aclocal"
"$work/bin/automake" --add-missing --copy
"$work/bin/autoconf"
echo AUTOMAKE_GENERATED
"$work/bin/dash" ./configure
/fat/bin/gmake check-local
echo AUTOMAKE_LIVE_OK
