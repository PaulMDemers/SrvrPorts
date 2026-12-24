set -e
cc -I../zlib -o minigzip test/minigzip.c ../zlib/libz.a
echo 'SrvrOS source port round trip' > original
./minigzip < original > compressed
./minigzip -d < compressed > copy
cmp original copy
echo MINIGZIP_LIVE_OK
