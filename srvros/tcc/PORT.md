# TinyCC for SrvrOS

The [Debian source archive](https://deb.debian.org/debian/pool/main/t/tcc/tcc_0.9.27+git20200814.62c30a4a.orig.tar.bz2)
contains TinyCC 0.9.27 at 62c30a4a. The recipe checks SHA-256
`d63c113bcdd657f51c8ee197a0b0a24203603313e19a52b5f678d40ab7f5df35`
before unpacking under `build/tcc/src`. See the upstream `COPYING`
(LGPL 2.1) and individual source notices. The image includes `COPYING`.
No upstream submodule changes are required.

From the matched Linux SrvrOS checkout run `make -j2 build/tcc/tcc`.
The host needs curl, sha256sum, bzip2, tar and patch in addition to the
SDK prerequisites. The source archive can also be placed under
`build/tcc/` with its original name for an offline compiler build.
`make -j2 node-gyp-image` stages the compiler as `/fat/bin/tcc`, with
the compiler's headers, a fixed-width integer header for its LP64 ABI,
selected SDK headers and the pinned public C Node-API headers under
`/fat/apps/tcc.app/include`.

The compiler runs as a single-threaded SrvrOS process. The adapter
disables in-memory execution, backtraces and the libtcc thread lock.
The tested use is compilation and linking of self-contained C modules.
The Node loader resolves their imports. The compiler image does not
include general-purpose startup objects, a shared libc or a C++ compiler.

```text
run /fat/bin/tcc -shared -nostdlib -Wl,-section-alignment=1000 -o /fat/sample.node /fat/sample.c
```

TinyCC interprets the section alignment as hexadecimal. The node-gyp
backend supplies the compiler arguments including the target macros.
Run `make -j2 test-node-gyp NODE_APP_FLAGS=--kvm` for the integrated
build and load checks. See [the Node port](../node/PORT.md) for the
matched revisions and supported GYP inputs.

## Mixed C and C++ linking

On the M9 disk, [Clang](../clang/PORT.md) produces PIC objects and
TinyCC links them alongside any C sources. The backend adds
`-Wl,-Bsymbolic` to bind module-local references. The guest patch
resolves local x86-64 PC-relative relocations at link time and aligns
the ELF section header table to eight bytes. This keeps the module
within the Node loader's existing relocation and alignment rules.
Run `make -j2 test-node-cxx NODE_APP_FLAGS=--kvm` for the mixed build.

## Static archives

The [M11 backend](../node/PORT.md#native-sqlite-and-static-addon-libraries-m11)
invokes `tcc -c` per C source, then `tcc -ar rcs` with an object list
in a response file. The SDK syncs named streams at each buffer flush.
The archiver uses 64 KiB buffers for the intermediate and final files,
copies the intermediate in bounded chunks and checks for I/O errors
before reporting success. On the M11 QEMU run the ten-member zlib
archive took about six seconds to assemble. Its 147,392 bytes matched
the archive from the previous 1 KiB buffering configuration.

The ELF writer batches section data in a 64 KiB stream buffer and
reports write and close errors. The Node developer disks include the
matching SQLite header. See the [M12 build](../node/PORT.md#registry-better-sqlite3-m12)
for a larger C++ object linked by the guest compiler.
