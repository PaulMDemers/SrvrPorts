set -e
export CC=cc
export NINJA="$3"
mkdir demo
cd demo
cp "$1/meson.build" meson.build
cp "$1/main.c" main.c
cp "$1/message.c" message.c
echo '#define MESSAGE "MUON_BUILD_OK"' > message.h
"$2" setup out
"$NINJA" -C out -j 1
./out/hello MUON_BUILD_OK
"$NINJA" -C out -j 1
sleep 1
echo '#define MESSAGE "MUON_HEADER_OK"' > message.h
"$NINJA" -C out -j 1
./out/hello MUON_HEADER_OK
echo MUON_SMOKE_OK
