#!/bin/sh
# Exercise the live recipe on x86-64 Linux, optionally checking SDK linkage.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
archive=$here/../../upstream/dash/dash-0.5.12.tar.gz
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if test "$#" = 1; then compiler=$(realpath "$1"); fi
cd "$work"
echo "6a474ac46e8b0b32916c4c60df694c82058d3297d8b385b74508030ca4a8f28a  $archive" | sha256sum -c -
tar -xzf "$archive" --strip-components=1

# Supply the additional archive normally verified by srvrports.
cp "$here/../../upstream/tinycc/tcc-0.9.27.tar.bz2" tcc.tar.bz2
sha256sum -c "$here/tinycc.sha256"
sed 's,^,tcc-0.9.27/,' "$here/tinycc.files" > tinycc.list
sed 's,/fat/bin/,/usr/bin/,g' "$here/smoke.sh" > src/host-smoke.sh
sed -e 's,^/build/unpack .*,mkdir helper\ntar -xjf tcc.tar.bz2 -C helper --strip-components=1 -T tinycc.list,' \
    -e 's,^cc -I\. ,cc -std=gnu11 -D_GNU_SOURCE -DHAVE_KILLPG -include sys/stat.h -I. ,' \
    -e 's,"$1/smoke.sh",host-smoke.sh,' "$here/live.sh" > host.sh
sh host.sh "$here" > host.log 2>&1 || { cat host.log; exit 1; }
grep -x DASH_SMOKE_OK host.log
grep -x DASH_LIVE_OK host.log
cd src
./dash -c 'false | true'
if ./dash -c 'true | false'; then exit 1; fi
if ./dash -c 'set -e; false; exit 0'; then exit 1; fi
echo DASH_LIVE_HOST_OK

if test "$#" = 1; then
    mkdir -p build/ports/tinycc
    ln -s "$(dirname "$compiler")/sdk" build/ports/tinycc/sdk
    rm -f dash dash*.o
    sed -n 's/^cc /"$compiler" /p' "$here/live.sh" > cross.sh
    export compiler
    sh -e cross.sh
    readelf -hl dash > headers
    grep -q 'X86-64' headers
    grep -q 'EXEC ' headers
    if grep -q INTERP headers; then exit 1; fi
    echo DASH_LIVE_CROSS_LINK_OK
fi
