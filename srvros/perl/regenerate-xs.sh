set -e
mkdir -p regenerated
./miniperl -Ilib generate-xs.pl Glob
cmp Glob.c regenerated/Glob.c
./miniperl -Ilib generate-xs.pl Fcntl
cmp Fcntl.c regenerated/Fcntl.c
./miniperl -Ilib generate-xs.pl ListUtil
cmp ListUtil.c regenerated/ListUtil.c
./miniperl -Ilib generate-xs.pl IO
cmp IO.c regenerated/IO.c
echo PERL_XS_MATCH
