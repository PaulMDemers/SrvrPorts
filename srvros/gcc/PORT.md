# GNU C and C++ 4.2.4 for x86-64 SrvrOS

## What builds

This is a native optimizing compiler for small static applications. TinyCC
compiles GCC's C implementation inside SrvrOS. The resulting `cc1` and
`cc1plus` preprocess, optimize and generate x86-64 assembly. The SrvrOS
drivers `gcc` and `g++` launch those programs, then use the installed
TinyCC-based `cc` for assembly, SDK runtime selection and linking. The
compiler build also produces `libcpp`, `libiberty` and `libdecnumber`
objects. This release can build the C and C++ front ends without GMP,
MPFR or a previous C++ compiler.

## Build and test

From the SrvrOS checkout, create a fresh developer volume with
`tools/host-env.sh make devkit-sources DEVKIT_TOOLS=gcc`. Use the matching
self-hosting UEFI image with `/fat/bin/cc`, `/fat/bin/ar`, the SDK libraries
under `/fat/sdk/lib` and the build workspace mounted at `/build`. Keep
the compiler suite on its own 512 MiB volume. A reference cross-build used
193 MiB for the GCC tree alone, including a 26.1 MiB `backend.o`, 18.2 MiB
`cc1` and 19.9 MiB `cc1plus`. Allow extra space for filesystem allocation,
the developer SDK, tests and intermediate writes.

At the SrvrOS monitor, with the source volume attached as virtio0, run

```text
mount exfat virtio0 /devkit
run /fat/bin/sh /devkit/sdk/compiler.sh
run /fat/bin/sh /devkit/sdk/gcc/test.sh
```

Wait for `DEVKIT_CC_OK` before starting GCC. The developer compiler uses
the SDK's large-heap configuration and streams large ELF files to exFAT.
The ordinary descriptor path has a 16 MiB limit, below the size of
`backend.o` and both compiler executables. A fresh `build.sh` compiles
the C sources and combines them with bounded `-r` links. It reports
`GCC_BUILD_backend`, `GCC_LINKED_cc1` and `GCC_LINKED_cc1plus`.

The volume's `test.sh` runs the generated build and install steps, then
`smoke.sh` exercises optimized C, a C++ template and a sorted vector of
integers. Look for `GCC_NATIVE_42`, `CXX_NATIVE_42`, `CXX_VECTOR_42`,
`GCC_PORTS_OK` and `DEVKIT_GCC_OK`. The final step runs `port.sh` with the mounted
`/build/sdk` sources to rebuild SrvrOS `ar` and `elftools`. It creates
a static archive, inspects its symbols and size of the linked executable,
links with `-L. -lmultiply`, runs the result and prints `GCC_PORTS_OK`.
Test outputs stay in the compiler directory.

## Guest validation

The December 21 SrvrOS QEMU run relinked both compiler executables using
objects compiled in earlier SrvrOS sessions. It rebuilt `support.o` and
the launchers, installed `gcc` and `g++` and passed all three optimized
application tests. The separate `port.sh` test rebuilt the archiver and
ELF tools, found the exported `result` symbol in `multiply.o`, linked the
application against the archive and ran it successfully. The run ended
with `GCC_PORTS_OK` and `DEVKIT_GCC_OK`.

A subsequent QEMU run compiled GCC from `GCC_UNIT_0` through both front
ends and repeated the application and port tests successfully. It also
built uClibc++ and Ninja. This run included the iterative tree marker.
It reached CMake's `Source/cmMakefile.cxx` before GCC exhausted the
process's mmap regions. The page group change below followed that run.

On December 22 the updated collector compiled `cmMakefile.cxx` and
five other large CMake units in SrvrOS. A clean source-only run then
built both front ends with the updated collector, passed the optimized
application and port tests, and built uClibc++, Ninja and the complete
85-unit CMake bootstrap in one boot. The installed drivers compiled
and ran new optimized C and C++ programs after reboot.

An earlier optimized vector test exited with status 139. The assembler
had filled an executable loop alignment gap with zeros, and execution fell
through into those bytes. The SrvrOS TinyCC assembler now uses x86 NOPs
for default executable alignment. The GCC driver also requests one-byte
alignment explicitly because GCC 4.2 interprets zero as the processor
default. The corrected guest program printed `CXX_VECTOR_42`.

## Using the installed drivers

The installed launchers in `/devkit/sdk/bin` can run from another directory.
For example, in a writable project directory

```sh
/devkit/sdk/bin/gcc -O2 -std=gnu99 -c utility.c
/devkit/sdk/bin/gcc -O2 -Iinclude main.c utility.o -o demo
/devkit/sdk/bin/g++ -O2 example.cpp -o demo-cxx
```

The launcher looks for front ends, `include/`, `cxx/` and `support.o` under
`/devkit/sdk/gcc`. It searches `/devkit/sdk/include` and then
`/fat/sdk/include`. It uses `/devkit/sdk/bin/cc` or a `cc` on PATH.
Override these defaults with `SRVROS_GCC_ROOT`, `SRVROS_INCLUDE` and
`SRVROS_CC` respectively. Use absolute paths for relocatable builds.

## Supported subset

* One source per `-E`, `-S` or `-c` call. Link multiple C or C++ sources,
  assembly files, objects and static archives. Use `g++` for a C++ link.
  It treats `.c` as C++ and adds `support.o`. File suffixes select the
  language, including `.cpp`, `.cc`, `.cxx`, `.C`, `.s` and `.S`.
* Supports `-o FILE`, `-I`, `-D`, `-U`, `-O` levels, GCC 4.2 `-std=` modes
  and front-end warnings, `-pedantic`, `-ffreestanding`, `-fno-builtin`
  and selected `-fno-` switches. Pass library flags as `-Ldir -lname`.
  `-nostdinc`, `-nostdinc++`, `-nostdlib`, `-nostdlib++` and `-static`
  are recognized. Use `--version`, `-v`, `-dumpversion`, `-dumpfullversion`
  or `-dumpmachine` as the sole option. Limit 64 arguments including argv[0].
  The interactive shell may impose a lower limit.
* GCC's C++98/03 front end has a matched subset of libstdc++ 4.2.4 headers,
  including `<vector>`, `<utility>`, `<algorithm>` and selected C wrappers.
  See `headers.py` for the exact files. `support.c` provides basic scalar
  and array allocation, deletion and fail-fast error handlers. There is no
  complete libstdc++ runtime. In particular, iostreams, std::string, thread
  support, exceptions and RTTI are outside this subset. Use
  `-nostdinc++ -nostdlib++` with suitable separate include and library
  arguments when supplying an independent C++ runtime.
* No PCH, dynamic linking, GCC specs, multilib, GCC bootstrap comparison,
  GNU assembler or full libgcc runtime. Unwind data and optional alignment,
  weak symbol and section merging features are restricted. Some assembler
  directives, SSE instructions, compiler helper calls and C++ static
  initialization patterns can still fail. GNU extensions beyond this
  release and current C++ standards are unavailable. The system's primary
  self-hosting compiler remains TinyCC.

## Inputs and reproducibility

The original GNU [4.2.4 release](https://ftp.gnu.org/gnu/gcc/gcc-4.2.4/)
core and G++ archives are under `ports/upstream/gcc`. See
`README.srvros` for provenance and digests. `guest.py` verifies both
SHA-512 pins, extracts selected files, preserves upstream notices and
COPYING files, and applies the SrvrOS changes only to that staging copy.
Compiler sources include GPLv3-or-later code. The selected libstdc++
headers include the original GPLv2-or-later notices and special exception.
Other files carry their respective licenses.

`x86-64.tar.xz` is a generated source snapshot used instead of building
GCC's configuration and machine-description generators in the guest.
It contains C, headers and three text lists of object names. The tarball
has no compiled objects or host executables. `guest.py` checks its SHA-256.
On Linux x86-64 with a C compiler, GNU make, standard GNU build utilities
and Python supporting tarfile's data extraction filter, regenerate it
from the SrvrOS root with

```sh
python3 ports/srvros/gcc/generate.py /tmp/gcc-source.tar.xz
cmp /tmp/gcc-source.tar.xz ports/srvros/gcc/x86-64.tar.xz
```

`generate.py` configures the release with single-threaded x86-64 C and
C++ support. `guest.mk` selects GCC's ordinary generator targets and
frontend/backend object lists. The tar member order and metadata are
fixed. The snapshot includes configure probes, so changing the host
toolchain may require reviewing differences. Regeneration on the original
build host produced identical bytes.

`guest.py` removes unavailable host APIs, uses the generic host hooks,
defines `__srvros__` in the x86-64 ELF backend and adapts the timestamp,
version and PCH paths. The backend emits compatible mnemonics, BSS labels,
word and space directives, and constructor/destructor arrays.
`guest.py` also adapts the generated C and C++ garbage collectors. TinyCC's
large stack frame for the generated tree scanner exhausted the 2 MiB stack
when compiling CMake's `Source/cmake.cxx`. Each frontend now marks chains
with GCC's original traversal rule and queues the newly marked ranges on
the heap. The outermost tree marker drains this worklist before returning.
The field scanner, collection thresholds and weak reference handling stay
unchanged.

The collector in `gcc/ggc-page.c` uses GCC's existing malloc-backed page
groups. Releasing individual pages inside large mappings can split them
into more than the 512 regions allowed per SrvrOS process. In a Linux
test harness using the guest-built compiler objects, compiling CMake's
`Source/cmMakefile.cxx` took 2,041 regions at peak with the original
allocator. With page groups and the SDK heap implementation, it emitted
identical assembly with no collector mmap calls and a 71.4 MiB peak heap.
These are host measurements. The change is local to the collector.

`headers.py` supplies GCC's built-in headers and private copies of selected
SDK headers with fixed-width types and typedef guards for this release.
The generated `build.sh` uses bounded partial links to stay within SrvrOS
shell limits. Standalone source staging is available via
`python3 ports/srvros/gcc/guest.py DEST`. The developer volume builder
substitutes `/devkit/sdk/bin/cc` for the standalone recipe's
`/build/sdk/bootstrap/workcc` placeholder and adds the install and test
scripts. Use that volume for the full native build.

Run `python3 ports/srvros/gcc/test_host.py` on Linux for fast launcher
and marker checks. It records subprocess arguments, tests failure propagation
and cleanup, and exercises the marker transformation on a graph with cycles,
shared nodes and repeated collections. Pass the GCC staging directory as
an optional argument to check that preprocessing selects malloc-backed
page groups. Guest scripts exercise actual compiler output.
