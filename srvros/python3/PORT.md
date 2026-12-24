# CPython 3.10.19 for the SrvrOS development disk

The [unmodified source release](https://www.python.org/ftp/python/3.10.19/Python-3.10.19.tar.xz)
is in `upstream/python3` with its LICENSE. The staging script checks SHA-256
`c8f4a596572201d81dd7df91f70e177e19a70f1d489968b54b5fbbf29a97c076`
recorded at download. No detached signature was verified.

The static build uses the shipped parser, generated headers and frozen
importlib tables. It builds the interpreter and a subset of builtin
modules with TinyCC. The port substitutes an x86-64 configuration for
configure, derives the compilation list from Makefile.pre.in and Modules/Setup
and generates the static module table from Modules/config.c.in. It omits
ttyname_r, which requires a sysconf key outside the SDK profile.
The interpreter calls the SDK's getrandom for hash initialization. Static
modules include math, select, fcntl, _posixsubprocess, _sha512, _random,
zlib and _sqlite3.
The private hyperbolic functions use the existing exponential helpers.

The Python `zlib` extension links the DEFLATE and inflate sources from
`upstream/zlib` (1.3.2, gitlink `da607da739fa6047df13e66a2af6b8bec7c2a498`).
Initialize that submodule before staging. The recipe copies the selected
sources, headers and license to `zlib/` on the disk. TinyCC groups them
into one relocatable object to fit the guest command limits. The shipped
`gzip`, `zipfile` and `zipimport` modules use the built-in extension.
Neither a system libz nor a dynamic extension loader is required.

The `sqlite3` package uses CPython's built-in `_sqlite3` binding with
the public-domain SQLite 3.53.1 amalgamation, configuration and VFS
from the [native SQLite port](../sqlite/README.md). The staging script
reuses that port's source preparation and omits its command shell.
The amalgamation needs the large-heap development compiler. The staged
Python binding reports `threadsafety = 0`, rejects enabling shared cache
and omits loadable extensions.

Use a single thread and one persistent database connection per process.
Keep DELETE rollback journals and FULL synchronous mode. Python does
not enforce these settings. The VFS holds a write lock for the lifetime
of the connection, including read-only connections. Never open or
manipulate a database or its journal through another file descriptor
while it is open. Close the database explicitly before unmounting.
The reopen test checks a clean remount only. Crash recovery and
power-loss durability are outside this profile.

## Build and check

Prepare with `python3 ports/srvros/python3/stage.py DEST`. The integrated
developer disk sets the compiler in the generated Makefile, stages the
updated libc, and provides the import prefix `/devkit/sdk/python3`.
From that directory in SrvrOS run the following commands.

```sh
/fat/bin/sh build.sh
./python3 -B -S smoke.py
```

The smoke script checks Python 3.10 semantics and writes and rereads a JSON
manifest. It rejects truncated zlib data, copies a partial decompression
stream, round-trips binary data through `payload.gz` and a DEFLATED entry
in `package.zip`, verifies the ZIP CRCs and imports a package from that
archive. Expect `CPYTHON_ZLIB_OK` followed by `CPYTHON_SMOKE_OK`.

To check persistence, run the write command once with a fresh filename
in a writable directory. Close the guest cleanly, remount the same disk,
return to that directory and run the read command.

```sh
./python3 -B -S sqlite_smoke.py write smoke.db
# After remount
./python3 -B -S sqlite_smoke.py read smoke.db
```

Expect `CPYTHON_SQLITE_WRITE_OK` and then `CPYTHON_SQLITE_READ_OK`.
The first process commits two rows including binary data and rolls back
a deletion. Both processes check database integrity and the exact rows.
Read mode fails for a missing database.

Run `python3 -B ports/srvros/python3/test_host.py` on x86-64 Linux with
GNU Make and a C compiler. It checks guest command sizes, builds the staged
interpreter and runs the smoke script, then reads both archives with the
host Python. It also exercises SQLite write and reopen in separate
processes on a single host filesystem. The Linux build enables glibc's
`timegm` and links the system math and pthread libraries. Cross-linking
with the SDK compiler exercises compilation only.

Use trusted scripts. The staged subset covers basic local scripting. Extension loading,
pip, complete standard-library coverage, native threading and non-ASCII
filenames remain outside this profile. Python source files for some optional
modules are present even if their dependencies are unavailable.

Before the zlib and SQLite additions an offline UEFI guest built the
interpreter with GNU Make and the development
compiler and printed `Python 3.10.19` and `CPYTHON_SMOKE_OK`. The same
interpreter configured the Meson C demo, launched compiler checks and
produced the Ninja manifest. The development disk remounted writable.

## Native package and interactive debugger

From a matching single-volume checkout, bootstrap `srvrports` and run
`srvrports install python3`. The recipe uses the vendored release, first
building SQLite and zlib in the same temporary tree. GNU Make compiles
159 translation units, partially links short batches and links the static
interpreter with the development allocator. The recipe runs compression,
archive import and SQLite write and reopen checks before installation.
The package places `python3` in `/out/local/bin` and the selected library
in `/out/local/lib/python3.10`. Run `srvrports check python3` to check
the full receipt including dependencies.

For a trusted Python program, use the standard debugger without adding
any annotations. In the live shell run

```sh
/out/local/bin/python3 -B -S -m pdb /out/ports/srvros/python3/smoke.py
```

On the developer disk, substitute `/devkit/sdk/bin/python3` and
`/devkit/sdk/python3/smoke.py`. At the prompt, use a temporary breakpoint
on the list comprehension. The same source line is also used by its body.

```text
tbreak 9
continue
next
p numbers[6] + 6
quit
```

Expect `42` before the script creates any output files. This debugs
Python source in the interpreter. It does not inspect native extension
internals.

From the matched host checkout run
`python3 -B ports/srvros/python3/generate_live.py` to compare the selected
archive inputs, adapted source and installation manifest against the
development-disk staging rules. Use `--write` when intentionally updating
them. The guest requires only the checked-in recipe files. See the
[Meson package test](../meson/PORT.md#live-package) for the paired Linux
build, debugger and receipt checks.
