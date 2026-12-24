# Run from the verified GNU sed 4.1.5 tree with the recipe directory in $1.
set -e
cd sed
cp ../basicdefs.h ../lib/getopt.c ../lib/getopt1.c ../lib/getopt.h .
cp ../lib/obstack.c ../lib/obstack.h ../lib/strverscmp.c ../lib/strverscmp.h .
cp ../lib/regex_.h regex.h
cp ../lib/regex.c ../lib/regcomp.c ../lib/regexec.c .
cp ../lib/regex_internal.c ../lib/regex_internal.h ../lib/utils.c ../lib/utils.h .
/fat/bin/patch -p1 -i "$1/srvros.patch"
cp "$1/devkit/alloca.h" "$1/devkit/config.h" .
/fat/bin/sh "$1/devkit/build.sh" /fat/bin/cc
./sed -n -f "$1/devkit/smoke.sed" "$1/devkit/smoke.in" > smoke.out
echo SED_AUTOTOOLS_OK > smoke.expected
cmp smoke.expected smoke.out
./sed -nE 's/^(SED)_$/[\1]/p' "$1/devkit/smoke.in" > extended.out
echo '[SED]' > extended.expected
cmp extended.expected extended.out
cat smoke.out
