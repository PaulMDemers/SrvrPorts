# Build the four verified amalgamation files with the live large-heap cc.
set -e
cp "$1/live.h" engine.c
echo '#include "sqlite3.c"' >> engine.c
cp "$1/live.h" srvros.c
cat "$1/vfs.c" >> srvros.c
cp "$1/live.h" cli.c
sed 's|\.\./\.\./upstream/sqlite/shell\.c|shell.c|' "$1/shell.c" >> cli.c
cp "$1/memory.h" memory.h
cc -I. -c -o sqlite3.o engine.c
cc -I. -c -o vfs.o srvros.c
ar rcs libsqlite3.a sqlite3.o vfs.o
cc -I. -c -o cli.o cli.c
cc -o sqlite3 cli.o libsqlite3.a
./sqlite3 smoke.db 'create table numbers(x); insert into numbers values(6),(7); begin; delete from numbers; rollback;'
./sqlite3 smoke.db 'select min(x)*max(x) from numbers;' > smoke.out
echo 42 > smoke.expected
cmp smoke.expected smoke.out
echo SQLITE_LIVE_OK
