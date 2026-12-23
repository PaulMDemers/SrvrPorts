# Run at the verified Bash release root with the absolute recipe path in $1.
set -e
patch -p1 -i "$1/live.patch"
cp buildconf.h.in buildconf.h
cp pathnames.h.in pathnames.h
cp include/stdckdint.in.h include/stdckdint.h
cp "$1/live-version.h" version.h
cp "$1/live-alloca.S" alloca.S
cc -o check-stack "$1/test_alloca.c" alloca.S
./check-stack
cc -DCROSS_COMPILING -I. -Iinclude -o mksyntax mksyntax.c
cc -DCROSS_COMPILING -DHAVE_STDBOOL_H=1 -I. -Iinclude -o builtins/mkbuiltins "$1/live-builtins.c"
./mksyntax -o syntax.c
cd builtins
./mkbuiltins
cd ..
echo 'extern char *signal_names[];' > signames.h
echo 'extern void initialize_signames(void);' >> signames.h
echo '#define PIPESIZE 4096' > builtins/pipesize.h
cp "$1/config.h" config.h
cp "$1/srvros.c" srvros.c
patch -p1 -i "$1/srvros.patch"
