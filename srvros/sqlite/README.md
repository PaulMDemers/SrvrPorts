# SrvrOS SQLite port

The [Node embedding](#nodejs-embedding) supports concurrent connections,
WAL, and recovery. The standalone shell uses a separate profile.

## Standalone shell

The upstream shell uses the `srvros` VFS and rollback journals. One persistent
main database may be open per process. Its whole-file POSIX write lock is held
for the lifetime of the connection; competing owners fail rather than share
access. This is a cooperative contract: other programs must respect POSIX
record locks and must not modify, unlink, or replace the database while open.
The shell tracks its file streams to prevent closing a database alias from
releasing the process-owned lock; opening the active database as a shell
input or output file fails. Shell file helpers also reject the rollback journal
by identity or by its name in the database directory, even before the journal
exists. Journal-name matching ignores ASCII case; when either name contains
non-ASCII characters, shell file operations in that directory are refused
conservatively because exFAT uses Unicode case folding. Do not bypass this guard with other raw descriptors
in applications embedding the VFS. The port is single-threaded.

Read-only SQLite connections are supported, but the database file must still
be openable for writing to acquire the lifetime write lock. Named and unnamed
temporary files use the VFS; unnamed files are uniquely created under /fat.
Paths resolve relative to the process working directory, and paths exceeding
the VFS limit fail. SQLite reports clock and random-source failures.
WAL, ATTACH, VACUUM, dynamic extensions, shell system commands, pipes, and
readline are disabled. The shell rejects settings other than DELETE journal
mode and FULL synchronous mode. The VFS itself does not enforce SQL pragmas
for other embedding applications. The shell may read scripts and CSV files and write
output files that are not aliases of the active database. Backup/restore and
other operations needing a second persistent connection fail at VFS open.
Shell file names must not be changed by another process during a file open;
pre-open identity checks prevent write-mode truncation of a database alias.

The bounded profile verifies normal commit/rollback and clean reopen, including
a clean guest reboot. It does not claim power-loss atomicity or crash durability
on the current exFAT implementation. Check explicit SQLite errors; failed writes
may have changed media.

Verification: host VFS tests and the guest diagnostic probe cover ownership,
alias refusal, temporary files, paths, realtime and basic I/O failures. The
matched OS harness `tools/sqlite_cli_smoke.py` checks CSV import/export, scripts,
transactions, restrictions, two-boot reopen and filesystem allocation. Build
its diagnostic first with `make build/userspace/sqlite-vfs-test.elf`.

## Node.js embedding

Node links [its own SQLite amalgamation](../node/PORT.md#concurrent-connections-and-wal-m13)
with `SQLITE_THREADSAFE=1` and `SRVROS_SQLITE_MULTI=1`. In this profile
[vfs.c](vfs.c) uses the [connection and index code](multi.h). The shell
helpers and single-owner globals are compiled only in the other profile.

* Each process keeps one main descriptor per active database. Local
  handles share process-owned POSIX locks under a mutex. The pending,
  reserved and shared ranges coordinate readers and writers between
  processes. A shared lock on byte zero excludes legacy whole-file
  writers. The last local handle releases the descriptor.
* Use the same absolute path for all connections. Active inode aliases
  and main filenames ending in `-journal`, `-wal` or `-shm` are refused.
  The filesystem must be writable even for read-only SQL connections.
  Never open, move, delete or replace the underlying files behind
  SQLite's back. POSIX record locks are cooperative and any close of
  the same inode in the owning process releases its locks.
* Version 2 I/O methods map the same `-shm` file in each process.
  The first participant takes an exclusive dead-man lock, discards the
  stale index and downgrades to a shared lock held until last local
  unmap. SQLite reconstructs the index from the WAL. SQLite extends the file by 32 KiB per
  index region on demand. Existing mappings remain valid in every
  process during extension. Shared lock bytes remain held
  until the last local reader releases them. Exclusive ranges are
  requested with one nonblocking lock operation.
* Use FULL synchronization and bound transaction sizes and reader
  lifetimes. The SrvrOS descriptor cache can serve databases and WAL
  files larger than RAM on eligible block-backed exFAT files. The
  shared WAL index also uses demand-paged file views. Readers that pin
  an old version can delay WAL reuse.
  The Node tests verify recovery after a controlled QEMU stop following
  successful sync. They do not prove torn-write or power-loss safety.
  No atomic commit guarantee across multiple databases is implied.

Run `make test-node-wal-host` from the matched Linux checkout to exercise
the threaded engine and `make -j2 test-node-wal NODE_APP_FLAGS=--kvm` for
the two-process ticket service, forced VM stop and recovery boots.
Run `make -j2 test-node-large-wal NODE_APP_FLAGS=--kvm` to exceed
16 MiB in both the main file and WAL with a live reader. Run
`make -j2 test-node-cached-wal NODE_APP_FLAGS=--kvm` to exceed guest RAM
in each file. See the Node manifest for matched revisions.

### Mapped reads in Node

Node enables SQLite mapped I/O at compile time. The threaded VFS supports
`xFetch` and `xUnfetch` on the main database. Enable it per connection
with `PRAGMA mmap_size=1500000000`. The default is zero. Fetches return
read-only pointers when the page is in the main file and the range fits.
SQLite resolves WAL frames first. Updates still use positional writes.
A growing file can be remapped after outstanding pointers are returned.
Failure to reserve a range falls back to `xRead`. A later unrecoverable
page fault terminates the guest process.

`PRAGMA srvros_mmap` returns the peak mapped byte length and successful
fetch count separated by a space. Run
`make -j2 test-node-mapped-wal NODE_APP_FLAGS=--kvm` on the matched OS
to require real mapped fetches in both Node processes and the cold audit.
This test uses the built-in module. The standalone shell keeps its
single-owner profile.

## Single-owner regression tests

Run the host ownership tests from the SrvrOS root on Linux. The threaded
variant also checks that exactly one of eight concurrent opens succeeds.

```sh
mkdir -p build/tests
for threads in 0 1; do
    cc -pthread -DSQLITE_THREADSAFE=$threads -Iports/upstream/sqlite \
        ports/srvros/sqlite/test_vfs.c -o build/tests/sqlite-vfs-$threads &&
        build/tests/sqlite-vfs-$threads || exit 1
done
```
