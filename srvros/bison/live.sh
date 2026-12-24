set -e
patch -p1 -i "$1/srvros.patch"
patch -p1 -i "$1/getopt.patch"
mv lib/getopt-cdefs.in.h lib/getopt-cdefs.h
mv lib/getopt.in.h lib/getopt.h
cp "$1/srvros.c" srvros.c
echo '#define SRVRPORTS 1' > live.h
cat live.h "$1/config.h" > config.h
echo '#include "config.h"' > configmake.h
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b0.o lib/abitset.c lib/argmatch.c lib/basename-lgpl.c lib/bitset.c lib/bitset_stats.c lib/bitsetv-print.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b1.o lib/bitsetv.c lib/c-ctype.c lib/c-strcasecmp.c lib/c-strncasecmp.c lib/concat-filename.c lib/dirname-lgpl.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b2.o lib/ebitset.c lib/error.c lib/exitfail.c lib/get-errno.c lib/getopt.c lib/getopt1.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b3.o lib/hash.c lib/lbitset.c lib/obstack.c lib/progname.c lib/quotearg.c lib/strverscmp.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b4.o lib/timevar.c lib/vbitset.c lib/xalloc-die.c lib/xconcat-filename.c lib/xmalloc.c lib/xmemdup0.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b5.o lib/xstrndup.c src/AnnotationList.c src/InadequacyList.c src/LR0.c src/Sbitset.c src/assoc.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b6.o src/closure.c src/complain.c src/conflicts.c src/derives.c src/files.c src/getargs.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b7.o src/gram.c src/graphviz.c src/ielr.c src/lalr.c src/location.c src/main.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b8.o src/muscle-tab.c src/named-ref.c src/nullable.c src/output.c src/parse-gram.c src/print-xml.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b9.o src/print.c src/print_graph.c src/reader.c src/reduce.c src/relation.c src/scan-code-c.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b10.o src/scan-gram-c.c src/scan-skel-c.c src/state.c src/symlist.c src/symtab.c src/tables.c
cc -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o b11.o src/uniqstr.c srvros.c
cc -o bison b0.o b1.o b2.o b3.o b4.o b5.o b6.o b7.o b8.o b9.o b10.o b11.o /build/devkit-alloc.o
export M4=../m4/src/m4
export BISON_PKGDATADIR=data
./bison -o smoke.c "$1/smoke.y"
cc -o smoke smoke.c
./smoke > smoke.out
echo BISON_SMOKE_OK > expected
cmp expected smoke.out
cat smoke.out
