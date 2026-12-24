set -e
# Use the same x86-64 alloca helper as the developer build.
/build/unpack --strip-components=1 --files-from="$1/tinycc.files" tinycc/tcc-0.9.27.tar.bz2 helper
cp "$1/config.h" src/config.h
cp "$1/generated/builtins.c" src/builtins.c
cp "$1/generated/builtins.h" src/builtins.h
cp "$1/generated/init.c" src/init.c
cp "$1/generated/nodes.c" src/nodes.c
cp "$1/generated/nodes.h" src/nodes.h
cp "$1/generated/signames.c" src/signames.c
cp "$1/generated/syntax.c" src/syntax.c
cp "$1/generated/syntax.h" src/syntax.h
cp "$1/generated/token.h" src/token.h
cp "$1/generated/token_vars.h" src/token_vars.h
patch -p1 -i "$1/srvros.patch"
cd src
cc -I. -DBSD -DHAVE_GETPWNAM -DHAVE_FNMATCH -DNSIG=65 -r -o dash0.o alias.c arith_yacc.c arith_yylex.c cd.c error.c eval.c
cc -I. -DBSD -DHAVE_GETPWNAM -DHAVE_FNMATCH -DNSIG=65 -r -o dash6.o exec.c expand.c histedit.c input.c jobs.c mail.c
cc -I. -DBSD -DHAVE_GETPWNAM -DHAVE_FNMATCH -DNSIG=65 -r -o dash12.o main.c memalloc.c miscbltin.c mystring.c options.c parser.c
cc -I. -DBSD -DHAVE_GETPWNAM -DHAVE_FNMATCH -DNSIG=65 -r -o dash18.o redir.c show.c trap.c output.c bltin/printf.c system.c
cc -I. -DBSD -DHAVE_GETPWNAM -DHAVE_FNMATCH -DNSIG=65 -r -o dash24.o bltin/test.c bltin/times.c var.c builtins.c init.c nodes.c
cc -I. -DBSD -DHAVE_GETPWNAM -DHAVE_FNMATCH -DNSIG=65 -r -o dash30.o signames.c syntax.c
cc -o dash ../helper/lib/alloca86_64.S dash0.o dash6.o dash12.o dash18.o dash24.o dash30.o
./dash "$1/smoke.sh"
./dash "$1/live-smoke.sh"
