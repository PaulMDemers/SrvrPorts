# Core is already extracted. All archive inputs were checked by srvrports.
set -e
recipe=$1
/build/unpack --strip-components=1 --files-from=$recipe/cxx.files gcc/gcc-g++-4.2.4.tar.bz2 extra
export GCC_AWK=$PWD/../awk/awk
export GCC_HEAP=/build/devkit-alloc.o
export GCC_STDIO=$PWD/gen-stdio.o
# The live SDK may store the raw libc sources without the TinyCC preamble.
# Use the matching checkout and the same wrapper as test_live.py.
echo '#include "compat.h"' > stdio.c
cat "$SRVROS_OS/userspace/lib/src/posix_stdio.c" >> stdio.c
cc -I/build -I$recipe/../tinycc/bootstrap -I$SRVROS_OS/userspace/lib/src -DSRVROS_DEVKIT_STDIO -c -o "$GCC_STDIO" stdio.c
export PYTHONHOME=$PWD/../python3
export PYTHONPATH=$PYTHONHOME/Lib
../python3/python3 -B -S "$recipe/live.py" "$SRVROS_OS"
cd build
sh generate.sh
cd ..
../python3/python3 -B -S "$recipe/live.py" --finish
cd build
sh build.sh
export SRVROS_GCC_ROOT=$PWD
sh smoke.sh
echo GCC_LIVE_OK
