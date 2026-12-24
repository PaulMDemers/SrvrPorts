#!/bin/sh
# Linux host checks, optionally followed by a link with the SrvrOS SDK.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
lua=$here/../../upstream/lua
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if test "$#" = 1; then compiler=$(realpath "$1"); fi
test "$(git -C "$lua" rev-parse HEAD)" = 6e22fedb74cf0c9b6656e9fce8b7331db847c605
git -C "$lua" diff --exit-code HEAD -- '*.c' '*.h'
cd "$work"
git -C "$lua" ls-files '*.c' '*.h' | while read -r source; do
    case "$source" in */*|ltests.c|ltests.h|lopnames.h) continue ;; esac
    cp "$lua/$source" .
done
# Linux keeps the math functions in a separate library.
sed 's/-llua$/-llua -lm/' "$here/live.sh" > host.sh
sh host.sh "$here"
./lua -E -e 'assert(math.huge > 1e308 and math.floor(6.5) * 7 == 42)'
if ./lua -E -e 'error("expected failure")' 2> errors; then exit 1; fi
grep -q 'expected failure' errors
echo LUA_LIVE_HOST_OK
if test "$#" = 1; then
    mkdir -p build/ports/tinycc
    ln -s "$(dirname "$compiler")/sdk" build/ports/tinycc/sdk
    rm -f liblua.a live.o lua embed
    # Only replay compile/archive/link commands. Never run a guest ELF.
    sed -n -e 's/^cc /"$compiler" /p' -e '/^ar /p' "$here/live.sh" > cross.sh
    export compiler
    sh -e cross.sh "$here"
    for file in lua embed; do
        readelf -hl "$file" > headers
        grep -q 'X86-64' headers
        grep -q 'EXEC ' headers
        if grep -q INTERP headers; then exit 1; fi
    done
    echo LUA_LIVE_CROSS_LINK_OK
fi
