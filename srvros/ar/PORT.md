# ar and ranlib for SrvrOS

These tools create and update regular GNU static archives for the x86-64
SrvrOS compiler. They work with trusted project files in writable directories.

## Source and adaptation

`stage.py` checks the [TinyCC 0.9.27 source archive](../tinycc/PORT.md)
already vendored in SrvrPorts. Its SHA-256 is
`de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c`.
Staging takes the tiny_libmaker notice, archive header and byte-order helper
from `tcctools.c` (Timppa, 2007, LGPL-2.0-or-later) and combines them with
the local `ar.c` adaptation. It also copies TinyCC's ELF declarations as
`ar_elf.h` and the release's `COPYING`. See individual notices.

The standalone command replaces the compiler-dependent entry point.
It reads existing member headers, handles the GNU long-name table and
even-byte padding, then builds a big-endian 32-bit symbol index from the
ELF section and symbol tables. Defined global and weak symbols are indexed.
Mapped input stays available while a temporary file is written, closed and
renamed into place. Headers use deterministic metadata and mode 0644.

## Build and test

From the matched SrvrOS root with the host TinyCC driver and SDK built,
use a Linux x86-64 host with GNU binutils and a C compiler.

```sh
python3 ports/srvros/ar/test_host.py build/ports/tinycc/host-cc
python3 ports/srvros/ar/stage.py build/phase-ar
```

The host test compiles both target commands and runs the same sources with
host libc. It compares archives against GNU ar, links and runs a host probe
using a TinyCC object, restores a missing index and checks listing, extraction,
replacement, deletion and rejected inputs. The target binaries require SrvrOS.

To check the guest, stage the generated directory on a disposable developer
disk. In that directory with the SDK and its compiler available, run

```sh
cc -o ar ar.c
cc -DRANLIB -o ranlib ar.c
echo 'int answer(void) { return 42; }' > one.c
echo 'extern int answer(void); int main(void) { return answer() != 42; }' > main.c
cc -c -o long_member_name.o one.c
./ar rcS libdemo.a long_member_name.o
./ranlib libdemo.a
./ar t libdemo.a
rm long_member_name.o
./ar x libdemo.a
./ar rcs libdemo.a long_member_name.o
cc -o probe main.c libdemo.a
./probe
```

Expect `long_member_name.o` in the listing and a zero exit from the probe.
The link step needs a compiler driver that accepts `.a`. A copy of `ar`
installed under the name `ranlib` also selects the reindexing entry point.

## Command profile

* `ar rcs lib.a file.o ...` replaces the first matching basename or appends
  new members. `ar q` always appends. `ar d` removes all named matches.
* `ar t lib.a [name ...]` lists basenames. `ar x lib.a [name ...]` extracts
  into the current directory, replacing existing files. Directory components
  in stored names are rejected. Duplicate names extract in archive order.
* All writes regenerate the index unless `S` is set. `ranlib lib.a` and
  `ar s lib.a` rebuild it. `c` and `D` are accepted on creation. `v` prints
  member actions. Combine flags in one argument with an optional leading dash.
* Only regular GNU archives and ordinary little-endian x86-64 relocatable
  ELF objects are supported for linking. Other non-ELF data can be archived
  without symbols. Thin archives, BSD headers, ELF extended section numbering
  and 64-bit indexes are unsupported. The total mapped input per invocation
  and resulting archive are each capped at 64 MiB. Guest memory, filesystem
  and shell argument limits can be lower. Add objects in batches with `ar r`.

## Guest integration check

On a disposable transition CD guest with SDK sources under `/build`, the
monitor command `run /fat/bin/sh /build/sdk/toolchain.sh` passed the archive,
ranlib and selective TinyCC linking checks using `libc.a` and `libsrvrui.a`.
