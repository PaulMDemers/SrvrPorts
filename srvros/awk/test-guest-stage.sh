#!/bin/sh
# Check the native source inputs without running any target binaries.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 "$root/ports/srvros/byacc/guest.py" "$tmp/byacc"
python3 "$root/ports/srvros/awk/guest.py" "$tmp/awk"
cd "$tmp/byacc"
# Exercise the staged recipes, including the partial link for the bounded
# argument vector of SrvrOS sh. Their inputs have no quoted whitespace.
awk 'NF > 17 || length >= 256 { exit 1 }' build.sh ../awk/build.sh
sed 's|/build/sdk/bootstrap/workcc|cc|' build.sh >host.sh
sh host.sh
cd ../awk
test ! -e awkgram.tab.c
test ! -e proctab.c
# Substitute the native Linux compiler in a disposable copy of the recipe.
sed 's|/build/sdk/bootstrap/workcc|cc|; / -o awk /s/$/ -lm/' build.sh >host.sh
sh host.sh
result=$(printf 'alpha 7\nbeta 35\n' | ./awk '{s += $2} END {print NR, s, toupper("Abc")}')
test "$result" = '2 42 ABC'
echo 'Berkeley Yacc and Awk staged host checks passed'
