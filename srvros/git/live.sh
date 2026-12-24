# Recreate the onboard network client from the matched checkouts.
set -e
dest=$PWD
os=$SRVROS_OS
cd $os/..
work=$PWD
cd $work/xz/linux/lib/xz
cc -DXZ_USE_CRC64 -I../../include/linux -I../../../userspace -r -o /build/git-xz.o xz_crc32.c xz_crc64.c xz_dec_stream.c xz_dec_lzma2.c
cd /out/ports/upstream/cjson
cc -I. -c -o /build/git-json.o cJSON.c
cd $os/tools/selfhost/native
cc -DSRVRPORTS_GIT -DXZ_USE_CRC64 -I$work/xz/linux/include/linux -I$work/bzip2 -I/out/ports/upstream/zlib -I/out/ports/upstream/cjson -I../../../kernel/include -c -o /build/git-prep.o prepare.c
cd /build
cc -I$os/kernel/include -o git-prep git-prep.o git-json.o git-xz.o unpack-bz.o unpack-z.o $os/kernel/src/sha256.c
echo '#include "compat.h"' > git-stdio.c
cat $os/userspace/lib/src/posix_stdio.c >> git-stdio.c
cc -DSRVROS_DEVKIT_STDIO -I. -I/out/ports/srvros/tinycc/bootstrap -I$os/userspace/lib/src -c -o devkit-stdio.o git-stdio.c
./git-prep $os /out $work $dest
cd $dest/system/mbedtls
sh build.sh
cd ../curl
sh build.sh
cd ../git
sh build.sh
./git init demo
cd demo
echo git-live > hello
../git add hello
../git ls-files > files
echo hello > expected
cmp expected files
echo GIT_LIVE_OK
