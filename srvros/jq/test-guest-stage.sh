#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 "$root/ports/srvros/jq/guest.py" "$tmp/jq"
cd "$tmp/jq"
cc -D_DEFAULT_SOURCE -I. -Isrc -Ivendor -o jq src/*.c vendor/decNumber/*.c dirname.c entropy.c -lm -pthread
test "$(printf '[2,3,7]\n' | ./jq 'map(. * 2) | add')" = 24
./jq --run-tests upstream-selected.test
echo 'jq staged host checks passed'
