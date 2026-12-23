# GNU Binutils 2.24 for SrvrOS

The optional port builds four commands from C source with the native
x86-64 TinyCC driver. The names `gas` and `gld` keep the existing SDK
`as` and `ld` entry points available. With both ports installed, the
[GCC and G++ drivers](../gcc/PORT.md#optional-gnu-assembler-and-linker)
accept `-fuse-ld=bfd` to use these tools for static applications.

| Command | Intended use |
| --- | --- |
| `gas --64 -g -o probe.o probe.s` | Assemble x86-64 ELF with source lines |
| `gld -r -o combined.o probe.o` | Combine relocatable ELF objects |
| `addr2line -f -s -j .text -e combined.o 0` | Find the function and source line for a section offset |
| `c++filt _Z11srvr_squarei` | Demangle a C++ symbol |

## Source

`fetch.py` downloads the unmodified [GNU release](https://ftp.gnu.org/gnu/binutils/binutils-2.24.tar.bz2)
to `build/ports/binutils` under the OS checkout. The expected SHA-256
`e5e8c5be9664e7f7f96e0d09919110ab5ad597794f5b1809871177a0f0f14137`
matches the [Buildroot source hash](https://lists.buildroot.org/pipermail/buildroot/2015-April/489131.html).
No detached signature was verified. An existing mismatched file is rejected.
For an offline build, set `SRVROS_BINUTILS_ARCHIVE` to a local copy of the
same tarball. Staging always verifies the digest before extraction and
requires no network. The staged source retains COPYING, COPYING3,
COPYING.LIB, COPYING3.LIB and per-file notices.

This historical release fits the SDK's C compiler and closely follows the
BFD profile in the GDB port. Use trusted inputs only. The target is
`elf64-x86-64`, with one linker emulation and no plugins or compressed
debug sections. Use DWARF4 or earlier. Assembly support predates recent x86
extensions. For a final executable, supply the SrvrOS startup, libraries
and a suitable linker script. A generic static ELF link on Linux does
not verify compatibility with the SrvrOS loader. Dynamic linking, other
architectures and wider GNU toolchain compatibility are untested.

## Build

From the matched OS root on x86-64 Linux with Python 3.11+, GCC, sh and sed,
run the following. The optional `--cc` check uses the host cross-compiler
and SDK built by `make test-native-cc`.

```sh
python3 ports/srvros/binutils/fetch.py
python3 ports/srvros/binutils/test_host.py --cc build/ports/tinycc/host-cc
python3 ports/srvros/binutils/stage.py build/ports/binutils/source
```

`sources` lists BFD, libiberty, utility support, GAS, x86 opcodes and
linker translation units. `stage.py` prepares LP64 headers and uses
upstream `genscripts.sh` to embed the ELF linker scripts. It uses the
release's generated scanner and parser, formats archive dates with
`strftime`, and checks explicit opcode array lengths to reduce TinyCC
heap use. The generated guest script uses small partial links to stay
within shell limits. It contains no host binaries or object files.

The host test runs the four GNU tools, checks relocatable and static links,
and exercises malformed assembly, rejected input and a missing symbol.
With `--cc` it combines a TinyCC object, the assembled function and
`sdk/runtime.o` using the host-built `gld`, the matched `userspace/app.ld`
and `-z max-page-size=4096`. It checks the resulting load segments, entry
point and zero-initialized TLS, then cross-links all four SrvrOS tools and
checks their ELF headers. Guest execution requires a separate check.

## Guest check

Allow 55 MiB including the source tree, intermediate files and installed
copies. From the staged directory `/devkit/sdk/binutils` run

```sh
/fat/bin/sh build.sh
/fat/bin/sh smoke.sh
```

The smoke script assembles `probe.s` with debug information, performs a
relocatable link, demangles a name and looks up the first instruction.
Expect these lines in order.

```text
srvr_square(int)
srvr_square
probe.s:5
GNU_BINUTILS_OK
```
