#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 "$root/ports/srvros/sqlite/guest.py" "$tmp/sqlite"
cd "$tmp/sqlite"
cc -I. -o sqlite3 sqlite3.c vfs.c shell.c -lm
./sqlite3 probe.db 'create table values1(x); insert into values1 values(6),(7); begin; delete from values1; rollback;'
test "$(./sqlite3 probe.db 'select sum(x) from values1;')" = 13
if ./sqlite3 probe.db "attach 'other.db' as other;" 2>/dev/null; then
    echo "unexpected ATTACH success" >&2
    exit 1
fi
echo 'SQLite staged host checks passed'
