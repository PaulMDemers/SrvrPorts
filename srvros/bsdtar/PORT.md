# bsdtar 3.8.12

This optional command creates, lists and extracts trusted source trees in
plain or gzip-compressed tar archives. It supports GNU tar, ustar and pax
names, `-C`, `--strip-components`, exclusions and streaming through `-`.
Install as `bsdtar` alongside the system `tar`. Keep the port build's
dedicated unpacker for extracting checked inputs into new directories.

## Sources and configuration

The staging script downloads the
[libarchive 3.8.12 release](https://www.libarchive.org/downloads/libarchive-3.8.12.tar.xz)
or reads a local copy selected by `SRVROS_BSDTAR_ARCHIVE`. Both paths
require 6,834,248 bytes and SHA-256
`eee4c0cd98fd69ca77fa1d8aaca8fc5ecbb93551f3f577ab4fa81cee86faa950`.
The size and digest match the
[upstream release asset metadata](https://api.github.com/repos/libarchive/libarchive/releases/tags/v3.8.12).
No detached signature was checked. The compressor comes from
`upstream/zlib` at gitlink `da607da739fa6047df13e66a2af6b8bec7c2a498`.
The staged tree includes the release COPYING file, individual source
notices and zlib/LICENSE.

`units.txt` lists the upstream C files. `config.h` selects the x86-64
SrvrOS APIs. `srvros.patch` limits format and filter registration to the
selected sources, rejects external compression programs, adjusts help and
version reporting, and disables automatic owner and extended metadata
restoration when running as root. Use ordinary files and directories.
Links, device nodes, special permission bits, ACLs and extended attributes
are outside the supported profile. The port does not enable xz, bzip2
or ZIP archives. Extraction can replace existing files.

## Build and verify

From the matched OS root, initialize the zlib gitlink and run the
following commands with Python, GNU patch, GCC, binutils and the host
TinyCC SDK from `make test-native-cc`. Omit the compiler path for hosted
checks only. The optional environment variable accepts the absolute path
of the original release archive for offline staging.

```sh
python3 -B ports/srvros/bsdtar/test_host.py build/ports/tinycc/host-cc
python3 -B ports/srvros/bsdtar/stage.py build/ports/bsdtar
```

The host test replays the guest recipe, checks a gzip archive from a
directory with 300 files and a nested path longer than 100 bytes, verifies
contents with Python's tar reader and extracts GNU, pax and ustar fixtures.
It also checks malformed input and refusals for unsupported filters and
formats. Expect `BSDTAR_HOST_OK` and, with the SDK,
`BSDTAR_CROSS_LINK_OK`. The static ELF check covers linking only.

The generated recipe uses `/build/sdk/bootstrap/workcc`. Developer disk
staging substitutes `/devkit/sdk/bin/cc`. Run in the staged directory
on a disposable writable guest disk.

```sh
/fat/bin/sh build.sh
./bsdtar --version
/fat/bin/sh smoke.sh
```

Expect `bsdtar 3.8.12` and `BSDTAR_SMOKE_OK`. The script creates and
extracts plain and compressed archives and compares the recovered files.
After a clean remount, return to the same directory and check
`./bsdtar -tf demo.tar.gz` for `demo/src/example.h`.

## Live source build

The live package builder selects the checked release files listed in
`live.files`, with the archive's top-level directory stripped. It builds
[zlib](../zlib/PORT.md) in the sibling `../zlib` directory first. In the
fresh libarchive release root run

```sh
/fat/bin/sh /out/ports/srvros/bsdtar/live.sh /out/ports/srvros/bsdtar
```

This applies the same patch as the developer volume, compiles with the
live `cc`, links `../zlib/libz.a` and runs the same archive checks. Expect
`BSDTAR_SMOKE_OK`. The package outputs are `bsdtar` and `COPYING`.
After changing source selection or compiler commands, regenerate both
live files from the OS checkout with
`python3 ports/srvros/bsdtar/stage.py --refresh-live`. The host test checks
the manifest and live commands against the staged build.
