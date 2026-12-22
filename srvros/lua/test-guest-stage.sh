#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 "$root/ports/srvros/lua/guest.py" "$tmp/lua"
cd "$tmp/lua"
# Use the host implementation of the line editor for a native Linux test.
cp "$root/ports/upstream/linenoise/linenoise.c" .
cc -I. -DNDEBUG -Dl_signalT=int -o lua ./*.c -lm -ldl
./lua -e 'assert(_VERSION=="Lua 5.4" and math.huge>1e308 and 6*7==42)'
echo 'Lua staged host checks passed'
