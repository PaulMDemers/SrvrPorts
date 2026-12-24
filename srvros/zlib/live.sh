set -e
cc -DHAVE_UNISTD_H -I. -r -o core.o adler32.c compress.c crc32.c deflate.c trees.c zutil.c
cc -DHAVE_UNISTD_H -I. -r -o inflate.o infback.c inffast.c inflate.c inftrees.c uncompr.c
cc -DHAVE_UNISTD_H -I. -r -o gzip.o gzclose.c gzlib.c gzread.c gzwrite.c
ar rcs libz.a core.o inflate.o gzip.o
cc -I. -o example test/example.c libz.a
./example
echo ZLIB_LIVE_OK
