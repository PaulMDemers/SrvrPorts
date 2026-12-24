set -e
patch -p1 -i "$1/srvros.patch"
cc -Iinclude -o embedder tools/embedder.c
./embedder < "$1/live.files" > embedded_files.h
cc -I. -Iinclude -DBOOTSTRAP_NO_SAMU -DMUON_BOOTSTRAPPED -o muon src/amalgam.c
./muon version
sh "$1/smoke.sh" "$1" "$PWD/muon" "$PWD/../samurai/samu"
