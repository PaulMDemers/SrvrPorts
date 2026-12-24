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

## Live system

With the matching [portkit](../portkit/PORT.md) and the 22,716,802-byte
release archive cached under `/out/distfiles`, run

```sh
srvrports install binutils
srvrports check binutils
```

The first build extracts the 239 regular files in `live.files`, applies
`srvros.patch` and uses the system compiler to build `live.c`. This helper
prepares the headers, the x86-64 emulation and a shell recipe based on
the same `sources` list as the developer-volume build. It streams the
large BFD and opcode headers to limit heap use. The live assembler and
linker use the portkit development allocator for large compiler sources
and partial links. BFD writes output directly to buffered SrvrOS file
descriptors. This avoids rewriting the entire ELF file on each stdio
buffer fill and seek. Explicit flush and close still commit the output.
The four commands build
in `bin/` and install in `/out/local/bin`. Allow about 35 MiB in the work
tree, plus space for the release archive and installed copies.

The live shell supports a subset of the upstream script generator's
features. The helper selects the C fragments for x86-64 ELF directly
from the release templates, including its PLT options. `scripts.h`
supplies embedded layouts for relocatable objects, static applications
and self-contained shared modules. Use `-z max-page-size=4096` for SrvrOS
loads. For static applications supply the startup object and libraries
explicitly or use the matched GCC driver. An explicit `-T` script
overrides the embedded layout. PIE, alternate linker emulations and
general-purpose dynamic executable support are outside this profile.

The live recipe runs the smoke test below, links `square.so` with
`-shared -z noexecstack --hash-style=sysv -z max-page-size=4096`, opens
it with `dlopen`, resolves and calls `srvr_square`, then closes it.
Look for `GNU_BINUTILS_OK`, `GNU_MODULE_OK` and `BINUTILS_LIVE_OK`.
Use an image with the matching SDK's module loader.

On x86-64 Linux with cached sources, the matching host `unpack`, GCC
and GNU build tools, check the live recipe from the OS root with

```sh
python3 -B ports/srvros/binutils/test_live.py --unpack build/foundation/unpack/unpack
```

Pass `--archive PATH` for a separate release cache and `--cc PATH` to
also cross-link the SrvrOS tools. The test compares the generated
headers, compiler commands and ELF emulation with the regular SDK stage,
allowing for installation paths and the embedded linker scripts. It
runs the live smoke test on Linux and uses the OS loader harness for
modules with local data, relative relocations and BSS.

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
