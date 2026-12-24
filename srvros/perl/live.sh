# Work in a verified, private release tree. Build with sibling Dash and sed.
set -e
sh "$1/live.copy"
patch -p1 -i "$1/live.patch"
cp "$1/XSLoader.pm" "$1/POSIX.pm" lib
cp "$1/bootstrap.pl" "$1/generate-xs.pl" "$1/regenerate-xs.sh" .
cp "$1/smoke.sh" "$1/smoke.pl" .
cp "$1/generated/Fcntl.c" "$1/generated/Glob.c" "$1/generated/ListUtil.c" "$1/generated/IO.c" .
cp /fat/sdk/include/errno.h errno.h.in
echo 'package Config; our $Git_Data = ""; 1;' > lib/Config_git.pl
export PATH=$PWD/../sed/sed:$PATH
sed 's/=.*$//; s|.*|/^&=/d|' "$1/sdk.sh" > overrides.sed
sed -f overrides.sed uconfig64.sh > config.sh
sed -f "$1/live.sed" "$1/sdk.sh" >> config.sh
../dash/src/dash config_h.SH
echo '#include "config.h"' > workglobals.c
echo '#undef SH_PATH' >> workglobals.c
printf '#define SH_PATH "%s"\n' "$PWD/../dash/src/dash" >> workglobals.c
echo '#include "globals.c"' >> workglobals.c
sh "$1/live.build"
sh smoke.sh
./workperl -Ilib -e 'system("echo shell > shell.out") == 0 or die'
echo shell > expected
cmp expected shell.out
echo PERL_LIVE_OK
