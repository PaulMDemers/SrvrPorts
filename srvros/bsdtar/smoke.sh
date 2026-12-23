set -e
./bsdtar --version
mkdir -p demo/src unpacked plain
cp config.h demo/src/example.h
./bsdtar -czf demo.tar.gz demo
./bsdtar -tf demo.tar.gz
./bsdtar -xf demo.tar.gz --strip-components=1 -C unpacked
cmp config.h unpacked/src/example.h
./bsdtar -cf demo.tar -C demo src
./bsdtar -xf demo.tar -C plain
cmp config.h plain/src/example.h
echo BSDTAR_SMOKE_OK
