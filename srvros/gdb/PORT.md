# GNU GDB 7.6.2 for local ELF inspection

## Provenance

The unmodified [GNU release](https://ftp.gnu.org/gnu/gdb/gdb-7.6.2.tar.bz2)
has SHA-256 `2f6a0e2ce1c66c9dedeb7f58a8d1298ad602ddcdaf15d23104e1f7832b96d0e8`.
At import, both the bzip2 and gzip releases decompressed to the same tar
stream. The [gzip release](https://ftp.gnu.org/gnu/gdb/gdb-7.6.2.tar.gz)
matched the SHA-256 in the [OpenEmbedded recipe](https://raw.githubusercontent.com/openembedded/openembedded-core/daisy/meta/recipes-devtools/gdb/gdb-7.6.2.inc).
The source archive and its COPYING, COPYING3, COPYING.LIB and COPYING3.LIB
notices are in `upstream/gdb`. Retain per-file notices.

## Profile

This historical C release builds with the SrvrOS x86-64 TinyCC compiler.
Use it only with trusted local development artifacts and scripts. It has no
native process or remote debugging backend, Python integration, compressed
debug sections or plugins. Terminal editing and core dumps remain untested.
Instruction decoding predates newer x86 extensions. Use DWARF4 or earlier
for source lines. The guest compiler currently produces ordinary ELF symbols
without source line information.

`stage.py` validates the archive, extracts selected source files, prepares
x86-64 BFD headers and uses the upstream observer generator. The source
manifest follows GDB's common, CLI and x86 target lists plus BFD, opcodes,
libdecnumber, libiberty and Readline. TinyCC needs complete enum definitions
before function declarations and an explicit callback conversion. The port
omits unsupported terminal operations and password enumeration. The local
adapter reuses the release's hex and filename helpers for file readers.
The stage contains source and headers only. The guest compiles and links
all 326 translation units with repeated partial links.

## Checks

From the SrvrOS root run `python3 ports/srvros/gdb/test_host.py` on x86-64
Linux with GCC. The host test checks an unstripped relocatable object,
then repeats with DWARF4 and verifies the function's source line.

Run `python3 ports/srvros/gdb/stage.py build/phase-gdb/check` for an
isolated source tree. The developer-volume harness substitutes
`/devkit/sdk/bin/cc` for the bootstrap compiler in build.sh. Allow at
least 80 MiB including sources, intermediate objects and the executable.
From `/devkit/sdk/gdb` run `/fat/bin/sh build.sh` and then
`/fat/bin/sh smoke.sh`. This compiles probe.c in the guest and asks GDB
to resolve srvr_square, disassemble it and evaluate an expression. Expect
the named symbol, an assembler dump and `GDB_SCRIPT_OK 42`.

Use `./gdb -nx -batch -ex "info functions" probe.o` for symbol inspection.
For a trusted DWARF4 object use `-ex "info line srvr_square"`.
The host test and TinyCC cross-link preflight are separate from actual
execution inside SrvrOS.

The source-only GDB developer volume passed the offline QEMU build
and reboot tests. GDB identified the srvr_square symbol, printed
its disassembly and evaluated 6 * 7. After remount, the guest
filesystem reported zero errors and the installed ELF matched the
program built from source.
