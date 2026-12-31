# GNU C and C++ 4.2.4 for x86-64 SrvrOS

## What builds

This is a native optimizing compiler for small static applications. TinyCC
compiles GCC's C implementation inside SrvrOS. The resulting `cc1` and
`cc1plus` preprocess, optimize and generate x86-64 assembly. The SrvrOS
drivers `gcc` and `g++` launch those programs, then use the installed
TinyCC-based `cc` for assembly, SDK runtime selection and linking by
default. With the optional Binutils port installed, `-fuse-ld=bfd` selects
GNU assembly and linking for one invocation. The compiler build
also produces `libcpp`, `libiberty` and `libdecnumber`
objects. This release can build the C and C++ front ends without GMP,
MPFR or a previous C++ compiler.

## Build and test

From the SrvrOS checkout, create a fresh developer volume with
`tools/host-env.sh make devkit-sources DEVKIT_TOOLS=gcc`. Use the matching
self-hosting UEFI image with `/fat/bin/cc`, `/fat/bin/ar`, the SDK libraries
under `/fat/sdk/lib` and the build workspace mounted at `/build`. Keep
the compiler suite on its own 512 MiB volume or use the 1 GiB combined
profile with Binutils. A reference cross-build used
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
The current kernel permits up to 128 MiB in an ordinary writable file
descriptor's buffer. December 22 images still have the 16 MiB limit,
below the size of `backend.o` and both compiler executables. GNU tools
use ordinary descriptors, so use a current image for large objects and
executables and allow memory for their buffers. A fresh `build.sh` compiles
the C sources and combines them with bounded `-r` links. It reports
`GCC_BUILD_backend`, `GCC_LINKED_cc1` and `GCC_LINKED_cc1plus`.

The volume's `test.sh` runs the generated build and install steps, then
`smoke.sh` links `probe.c` and `multiply.c` together with TinyCC and exercises
a C++ template and a sorted vector of integers. Look for `GCC_NATIVE_42`,
`CXX_NATIVE_42`, `CXX_VECTOR_42`,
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

The live package compiles both drivers with `-DSRVRPORTS`. They use
`/out/local/libexec/gcc` for the front ends, `/out/local/lib/gcc` for private
data, `/fat/sdk/include` for system headers and `/fat/bin/cc` for linking. For
GNU links, `SRVROS_GNU_SDK` selects the tools under `bin/` and defaults
to `/out/local`. Startup and runtime libraries come from `/fat/sdk/lib`.
Before installation the package uses `SRVROS_GCC_ROOT` to run the newly
built front ends. Temporary file errors identify the operation, path
and errno. The driver retries name collisions only.

## Dependency files

For a single compilation with either assembler, pass `-c -MMD` for
project dependencies or `-c -MD` to include compiler and SDK headers.
GCC's own preprocessor discovers the headers. Explicit `-I` paths take
precedence over the launcher's system include paths.

```sh
/devkit/sdk/bin/gcc -O2 -c -MMD -MP -MF utility.d -MQ utility.o utility.c
/devkit/sdk/bin/g++ -c -MD -MT main.o -o main.o main.cpp
```

The default dependency filename replaces the object's suffix with `.d`.
`-MF` names another file. `-MQ` quotes a make target such as an object
path with spaces or dollar signs, and `-MT` passes a literal make target.
Without either, the driver uses `-MQ` with the output path. `-MP` adds
phony rules for included headers. Use one dependency file and one target,
and keep output paths distinct from inputs and included headers. Avoid
hash signs, colons and line breaks in filenames with this GCC version.
Compiler and assembler failures leave the previous object and dependency
file in place. If the object rename fails before taking effect, the driver
restores the previous dependency file or removes the new rule. Raw assembly
has no preprocessor dependencies.

## Optional GNU assembler and linker

Fetch the [Binutils source](../binutils/PORT.md) and stage both ports
from the matched SrvrOS checkout.

```sh
python3 ports/srvros/binutils/fetch.py
tools/host-env.sh make devkit-sources DEVKIT_TOOLS="gcc binutils"
```

Run the compiler and GCC scripts above, then run these monitor commands.

```text
run /fat/bin/sh /devkit/sdk/binutils/test.sh
run /fat/bin/sh /devkit/sdk/gcc/check-gnu.sh
```

The combined check runs `gnu.sh` in the GCC directory. Look for
`gnu.o: gnu.c gnu.h`, `GCC_GNU_C_OK`, `GCC_NATIVE_42`, `multiply`, `gnu.c:4`,
`GCC_GNU_CXX_OK` and `GCC_GNU_OK`. It compiles and runs C and C++
applications, repeats the two-source link with GNU Binutils and looks
up the first instruction in the C object.
These example commands run from a writable project directory.

```sh
/devkit/sdk/bin/gcc -fuse-ld=bfd -g -MMD -c utility.c
/devkit/sdk/bin/gcc -fuse-ld=bfd -g -o demo main.c utility.o
/devkit/sdk/bin/g++ -fuse-ld=bfd -O2 -g -o example example.cpp
```

Pass `-fuse-ld=bfd` at both compile and link time. It selects
`/devkit/sdk/bin/gas --64` and `/devkit/sdk/bin/gld`. Override the root
for these tools and the `lib/` directory with `SRVROS_GNU_SDK`.
The linker uses the staged `app.ld` under `SRVROS_GCC_ROOT`, based on
the matched OS application script with a 16 MiB image base and 4 KiB
pages. A padding byte in each of `.rodata` and `.data` keeps GNU ld from
emitting a misaligned empty segment for programs without constants or
global data. The driver links `crt.o` first, preserves explicit input order and searches
`libsrvrui.a` and `libc.a` as a group. `-nostdlib` omits the startup
object and implicit libraries, including C++ support.

GNU mode runs the preprocessor for `.S` files and sends `.s` directly
to the assembler. `-g` or `-gdwarf-2` requests DWARF2 debug information.
The default assembler path accepts these flags only for `-S` output.

## Shared libraries with GNU Binutils

Use the live GCC and Binutils packages with a matched SrvrOS image.
For a single-disk source checkout under `/out`, start in a writable
project directory. These commands build the two linked libraries, a
second copy of the client with no provider on its link line, and a
static test executable.

```sh
export PATH=/out/local/bin:/fat/bin:/
gcc -fuse-ld=bfd -shared -o add.so /out/os/tools/test_dlfcn_module.c
gcc -fuse-ld=bfd -fPIC -c -o client.o /out/os/tools/test_dlfcn_client.c
gcc -fuse-ld=bfd -shared -o client.so client.o add.so
gcc -fuse-ld=bfd -shared -o plugin.so client.o
/fat/bin/cc -o check /out/os/tools/test_dlfcn_guest.c
./check "$PWD/add.so" "$PWD/client.so" "$PWD/plugin.so"
```

Expect `DLFCN_IMPORTS_OK` and `DLFCN_SMOKE_OK`. Opening `client.so`
loads the provider in the same directory. Opening `plugin.so` requires
an explicit `RTLD_GLOBAL` provider. Only use trusted modules and
directories. See the SrvrOS `docs/native-modules.md` contract for
the supported relocations, symbol visibility and handle lifetimes.

The driver uses the output basename as SONAME and requests a SysV
hash, immediate binding, RELRO, 4 KiB pages and a non-executable
stack. It omits startup objects and implicit runtime libraries.
`-shared` implies `-fPIC` for sources compiled in the same command.
Use `-fPIC` on separate compilations. Pass explicit sibling `.so`
files and a simple output basename. Dynamic executable startup,
host symbol lookup, constructors and TLS in modules are unavailable.

The GNU library example was checked on Linux with the adapted GCC
4.2.4 front end, Binutils 2.24 and the SrvrOS loader using Linux
mapping calls. These checks cover the host tools and loader only.
The command sequence above is the guest test procedure.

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
* No PCH, dynamically linked executables, GCC specs, multilib, GCC bootstrap comparison
  or full libgcc runtime. Unwind data and optional alignment,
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

The offline SDK stager `guest.py` retains `x86-64.tar.xz` as a reference
snapshot. The live package does not read it.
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
and marker checks. It reproduces SrvrOS `mkstemp` name reuse, checks
multi-source links and stale intermediates, verifies error reporting and
cleanup, and exercises the marker transformation on a graph with cycles,
shared nodes and repeated collections. Pass the GCC staging directory as
an optional argument to check that preprocessing selects malloc-backed
page groups. Guest scripts exercise actual compiler output.

Run `python3 ports/srvros/gcc/test_gnu.py` on x86-64 Linux with GCC,
G++ and GNU Binutils for a real assembler and linker test. The test uses
a minimal Linux startup, checks the static C and C++ executables, verifies
make dependencies and DWARF source lines, and builds and runs a file
larger than 16 MiB. For a prepared cross SDK, add `--sdk PATH`. This
requires Linux-hosted `gcc/cc1`, `gcc/cc1plus`, `bin/gas`, `bin/gld`,
`bin/addr2line`, the staged GCC headers, `gcc/app.ld`, target
`gcc/support.o` and matching SDK `include/` and `lib/`. This mode checks
the target ELF layout and source lines without executing SrvrOS binaries.

## Native source bootstrap

On the matched single-volume checkout, start in a fresh SrvrOS shell.

```sh
sh /out/os/tools/portkit/build.sh single
/build/srvrports install gcc
/build/srvrports check gcc
```

An existing GCC receipt makes `install` verify that installation. Use
`/build/srvrports build gcc` to force a new build in RAM without installing.
The package driver checks the two original GCC archive digests, unpacks the
selected core sources and copies the G++ release into the private work tree.
The build uses the in-session Byacc, Awk, SQLite, zlib and Python packages.
It does not invoke an installed GCC or the offline SDK stager.

[The native profile](native.conf) records the fixed x86-64 single-thread
ABI choices, compiler unit lists and garbage collector scan order for
4.2.4. These correspond to the configured macros and the C, C++ and
backend object lists in `guest.mk` and the GTFILES lists in
`gcc/Makefile.in`. This port does not run a general target autodetection
or Autoconf pass. [native.py](native.py) expands the release's four
`config.in` templates, writes the target include order and creates the
generator commands. The live build uses the release lexer and parser
sources for gengtype, as shipped by GNU.

Awk processes the option specifications. TinyCC compiles the generators
and their libiberty and RTL support. They read the instruction descriptions
under `gcc/config/i386`, create the predicate, condition, instruction and
scheduling tables and scan the compiler sources for garbage collector
metadata. The generator executables use the developer heap and buffered
stdio from [the matching source tree](live-stdio.c). The stdio wrapper
uses the port builder’s private atomics so it also works on GCC-built
live images. After `GCC_GENERATORS_OK`, [live.py](live.py)
applies the backend and collector adaptations to these new files.
TinyCC builds both front ends, the support object and the SrvrOS drivers.
The smoke tests compile a multi-file C program, a C++ template and a
sorted vector. Look for `GCC_LIVE_OK` before checking the receipt.

The drivers go to `/out/local/bin`, the compiler programs to
`/out/local/libexec/gcc`, and support data under `/out/local/lib/gcc`.
The installed drivers use the boot SDK and optional GNU tools. A fresh
boot reclaims the volatile build trees.

### Rebuild GCC with GCC

For a second pass, install the matching Binutils package first. Use a
fresh workspace with the pinned Binutils archive in `/out/distfiles`.
Start after mounting the volume and running the portkit bootstrap.

```sh
/build/srvrports install binutils
/build/srvrports install gcc
```

Enter the `build` subdirectory of the path printed by `built gcc in`.
For example, if that path is `/build/ports-012345/gcc`, run

```sh
cd /build/ports-012345/gcc/build
sh stage2.sh
```

Run this in the same boot. If GCC was already installed, use
`/build/srvrports build gcc` for a fresh tree. The second pass reuses
the generated sources, SDK runtime and developer allocator and stdio
objects. It uses the first pass's GCC with GNU as and ld to recompile
the compiler and support libraries in GNU C89 mode and the SrvrOS
drivers in GNU C99 mode. GCC's own portable bitmap counter avoids a
dependency on the missing C runtime helper `__popcountdi2`.
It replaces intermediate objects in the build directory and leaves the
first compiler and installed package intact. The two new front ends,
drivers and private headers live in `stage2/` in RAM. The script runs
the C and C++ probes there and links an additional C program with GNU
Binutils. Look for `GCC_STAGE2_OK`. This is a fixed-target two-pass
build. It does not perform GCC's three-stage comparison.

## Host checks

From the matched SrvrOS root, run the manifest and generator tests.
Supply a Linux build of the portkit unpacker. The optional `--cc CC`
argument to the second command also cross-links the front ends with
the archive-capable TinyCC cross driver.

```sh
python3 -B ports/srvros/gcc/generate_live.py --check
python3 -B ports/srvros/gcc/test_live.py UNPACK
```

The test replays the guest generator commands with Linux cc and Awk.
Only after generation does it stage the reference snapshot to compare
the option tables, RTL constructors, tree checks, collector headers
and C and C++ SDK headers. This comparison is independent of the guest
package inputs.
