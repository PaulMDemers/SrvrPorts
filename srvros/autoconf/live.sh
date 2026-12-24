# Build both the final launchers and a temporary installation for guest checks.
set -e
recipe=$1
patch -p1 -i "$recipe/live.patch"
cp "$recipe/launcher.c" launcher.c
cp "$recipe/configure.ac" configure.ac
mkdir -p work/bin
cp ../perl/workperl work/bin/perl
cp ../m4/src/m4 work/bin/m4
cp ../sed/sed/sed work/bin/sed
cp ../dash/src/dash work/bin/dash
cp ../awk/awk work/bin/awk
chmod 755 work/bin/perl
chmod 755 work/bin/m4
chmod 755 work/bin/sed
chmod 755 work/bin/dash
chmod 755 work/bin/awk
cp lib/version.in lib/version.m4
work/bin/m4 --gnu --fatal-warning --nesting-limit=1024 --include=lib --freeze-state=lib/autoconf/autoconf.m4f lib/m4sugar/m4sugar.m4 lib/m4sugar/m4sh.m4 lib/autoconf/autoconf.m4
echo AUTOCONF_FROZEN
cc -o prepare "$recipe/prepare.c"
./prepare "$PWD/work"
cc -o autoconf autoconf.c
cc -o autom4te autom4te.c
cc -o autoheader autoheader.c
cc -o work/bin/autoconf work-autoconf.c
cc -o work/bin/autom4te work-autom4te.c
cc -o work/bin/autoheader work-autoheader.c
export PATH=$PWD/work/bin:/fat/bin:/
export CONFIG_SHELL=$PWD/work/bin/dash
export SHELL=$CONFIG_SHELL
export MAKE=/fat/bin/gmake
export PERL5LIB=$PWD/../perl/lib
export M4=$PWD/work/bin/m4
work/bin/autoconf --version
work/bin/autoconf -o configure configure.ac
echo AUTOCONF_GENERATED
work/bin/dash ./configure
echo AUTOCONF_LIVE_OK
