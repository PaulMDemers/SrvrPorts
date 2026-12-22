# SrvrOS SQLite port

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

## Native build

From the OS root `python3 ports/srvros/sqlite/guest.py DEST` stages the
vendored public-domain SQLite 3.53.1 amalgamation and upstream shell
(see upstream/sqlite/README.srvros for the release archive checksum).
It uses the VFS and shell wrapper from this directory and the same flags
as build.mk. The guest adaptation adds TinyCC-compatible float infinity
and NaN definitions and adjusts the shell's include path. No generated
object file or prebuilt database is needed.

In DEST in SrvrOS run `sh build.sh`, then
`./sqlite3 :memory: 'select 6*7;'`. The result should be 42. The 9.5 MB
amalgamation requires a workcc built with large translation unit support
(`SRVROS_BIG_HEAP` when compiling libtcc.c) to keep large compiler buffers
out of the bounded process heap. The script compiles the engine first,
then links the shell and VFS. Run
`sh ports/srvros/sqlite/test-guest-stage.sh` to verify host compilation,
rollback, reopen and the shell's ATTACH restriction on Linux. Tests on
Linux do not establish exFAT behavior.

In SrvrOS under QEMU, `/devkit/sdk/sqlite/test.sh` used the large-heap
developer compiler to build and install the shell. One invocation
created `test.db` and inserted 42. A second invocation reopened the file
and selected the row, printing `42` followed by `DEVKIT_SQLITE_OK`.
This checks a same-boot reopen on exFAT. Run the script on a fresh
volume because it expects the table to be absent.
