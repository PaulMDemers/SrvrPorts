#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
recipe="$root/ports/srvros/sqlite"
python3 "$recipe/guest.py" "$tmp/sqlite"
cd "$tmp/sqlite"
cmp config.h "$recipe/live.h"
cc -I. -o sqlite3 sqlite3.c vfs.c shell.c -lm
./sqlite3 probe.db 'create table values1(x); insert into values1 values(6),(7); begin; delete from values1; rollback;'
test "$(./sqlite3 probe.db 'select sum(x) from values1;')" = 13
if ./sqlite3 probe.db "attach 'other.db' as other;" 2>/dev/null; then
    echo "unexpected ATTACH success" >&2
    exit 1
fi
echo 'SQLite staged host checks passed'

mkdir "$tmp/live"
cd "$tmp/live"
for name in sqlite3.c sqlite3.h sqlite3ext.h shell.c; do
    cp "$root/ports/upstream/sqlite/$name" .
done
# Linux supplies ceil and floor in libm. The guest links these from libc.
sed '/^cc -o sqlite3 /s/$/ -lm/' "$recipe/live.sh" > host.sh
sh host.sh "$recipe"
cat > consumer.c <<'EOF'
#include "sqlite3.h"
int main(void) {
    sqlite3 *db;
    sqlite3_stmt *s;
    if (sqlite3_threadsafe() || sqlite3_libversion_number() != SQLITE_VERSION_NUMBER) return 1;
    if (sqlite3_open("smoke.db", &db) != SQLITE_OK) return 2;
    if (sqlite3_prepare_v2(db, "select sum(x) from numbers", -1, &s, 0) != SQLITE_OK) return 3;
    if (sqlite3_step(s) != SQLITE_ROW || sqlite3_column_int(s, 0) != 13) return 4;
    if (sqlite3_finalize(s) != SQLITE_OK || sqlite3_close(db) != SQLITE_OK) return 5;
    return 0;
}
EOF
cc -I. -o consumer consumer.c libsqlite3.a -lm
./consumer
if ./sqlite3 smoke.db "attach 'other.db' as other;" 2>/dev/null; then
    echo "unexpected live ATTACH success" >&2
    exit 1
fi
echo 'SQLite live library and shell checks passed'
