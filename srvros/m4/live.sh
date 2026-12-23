# Run at the verified release root with the absolute recipe directory as $1.
set -e
cd src
cp ../lib/getopt_.h getopt.h
cp ../lib/getopt.c ../lib/getopt1.c ../lib/getopt_int.h ../lib/gettext.h .
cp ../lib/obstack.c ../lib/obstack.h ../lib/regex.c ../lib/regex.h .
cp ../lib/regex_internal.h ../lib/regex_internal.c ../lib/regcomp.c ../lib/regexec.c .
/fat/bin/patch -p1 -i "$1/srvros.patch"
cp "$1/config.h" "$1/srvros.h" "$1/srvros.c" .
/fat/bin/sh "$1/build.sh" /fat/bin/cc
./m4 --gnu "$1/smoke.m4" > smoke.out
echo M4_SMOKE_OK > smoke.expected
echo ab-cd >> smoke.expected
cmp smoke.expected smoke.out
cat smoke.out
