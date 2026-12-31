# GCC 14.4.0 for x86-64 SrvrOS

The live system can build both GCC front ends from a TinyCC-only
start using [GCC 4.2.4](../gcc/PORT.md) and [GCC 4.9.4](../gcc49/PORT.md).
See [the empty-volume procedure](#from-an-empty-work-volume) for this
path. The separate staged development-volume test below retains its
original local Clang input.

## Inputs

* A self-hosted UEFI image with the live SDK, including TinyCC, ar, patch
  and the system libraries. Use a kernel with support for large executable
  files, 128 MiB writable file buffers and growable page tracking
  (SrvrOS a7f16849e or later). Older kernels with a fixed 65,536-page
  limit reject the compilers' allocations. The self-rebuild also needs
  the matched SrvrOS kernel with space for 1,024 tracked page tables per
  address space. A kernel with the earlier 256-table limit can run the
  bootstrap but fault during the final second-stage link.
* A development volume with receipts for Binutils 2.24, Python 3, Awk,
  zlib, GMP, MPFR and MPC. The harness can read the three arithmetic
  libraries from a second volume. These packages must have been built for
  SrvrOS. The harness checks installed file hashes against the receipts on
  the supplied trusted volumes.
* The [Clang 14 seed](../clang/PORT.md) linked for SrvrOS, its paired SDK
  and C++ headers. This is a prebuilt bootstrap compiler. The native
  Clang frontend supplies the C++17 features needed to compile GCC.
* The [GNU GCC release archive](https://gcc.gnu.org/pub/gcc/releases/gcc-14.4.0/)
  and the pinned Binutils 2.24 archive. The latter can be read from
  `distfiles` on the first volume or supplied with `--binutils`.

## Run from the SrvrOS checkout

Use x86-64 Linux with KVM, QEMU and OVMF for the automated test. Install
the [Clang build dependencies](../clang/PORT.md#inputs-and-replay) first.
Use a new output directory on a filesystem with room for a 1.5 GiB exFAT
image and the extracted sources.

```sh
tools/host-env.sh make -j2 build/clang/clang++ srvros-sysroot
python3 -B ports/srvros/gcc14/fetch.py
python3 -B ports/srvros/gcc14/test_host.py --rebuild build/ports/gcc14/gcc-14.4.0.tar.xz
tools/host-env.sh python3 -Bu tools/gcc14_smoke.py --kvm --rebuild \
    --math /path/to/math.exfat /path/to/srvros.img /path/to/tools.exfat \
    build/ports/gcc14/gcc-14.4.0.tar.xz .local/gcc14-run
```

The harness copies the prerequisites, port recipes and selected release
sources to a new image. It boots the live SDK with the new disk on virtio0
and networking disabled. The OS runs the following commands on a fresh
volume. For manual replay, use `--stage-only`, attach the resulting
`work.exfat` as virtio0 and enter the commands at the monitor.

```text
mount exfat virtio0 /out
run /fat/bin/sh /out/sdk/port/start.sh
run /fat/bin/sh /out/sdk/port/rebuild.sh
```

[configure.py](configure.py) expands the fixed x86-64 profile in
[target.conf](target.conf), selects the upstream target headers and writes
the native build scripts. The guest orders the option records, runs GCC's
Awk scripts, builds and runs the GCC generators, compiles the shared
backend and both languages, and links the compiler executables. The final
links use GNU ld rebuilt with the development allocator in a private
demand-paged arena. [recognizer.py](recognizer.py) distributes the
generated x86 recognizer functions across eight translation units with a
common header. This keeps the compiler's peak memory bounded while
retaining the complete generated recognizer. The SrvrOS launchers use the regular GNU assembler and
linker for application builds.

## Rebuilding GCC with GCC

The default harness runs only [start.sh](start.sh), including C17 and
C++17 checks with the minimal bootstrap ABI. Use `--rebuild` when preparing
the disk to include the GNU C++ sources and run [rebuild.sh](rebuild.sh)
in the same guest. The second script expects a completed first stage and
fresh output paths. Keep the live SDK at `/fat` and the disk at `/out`.

1. TinyCC builds a small [build driver](native.c) to pass argument files to
   the first GCC. [stdcxx.py](stdcxx.py) installs the headers in
   `/out/sdk/work/cxx` and configures the runtime. The first GCC compiles
   the DWARF unwinder and required integer and TLS helpers from libgcc,
   libsupc++ and the hosted static libstdc++ library. GNU as assembles
   each unit and the live archive tool indexes the two libraries.
2. [cxx.conf](cxx.conf) records the GCC 14.4 release header destinations,
   target features and per-file dialects from the upstream include,
   libsupc++ and src makefiles. The profile uses the generic C locale,
   POSIX threads, the dual string ABI and the bundled time zone data.
   The build applies the upstream dual-ABI I/O exception vtable change.
   [hosted.c](hosted.c) registers unwind frames with libgcc at startup
   and supplies C locale adapters for the SDK.
3. The guest creates `/out/sdk/stage2` and runs the configuration, support
   library builds, generators and compiler builds again. Every C and C++
   compilation in this stage uses `/out/sdk/work/cc1` or `cc1plus`.
   The build reuses the native assembler, linker and math prerequisites.
   The application launchers are also compiled with GCC. The compiler
   collects garbage after 15 percent growth above an 8 MiB minimum heap
   to limit peak usage on the generated pattern matches.
4. [verify.sh](verify.sh) runs the C17 and C++17 bootstrap tests, then
   [hosted.cc](hosted.cc) and [modern.cc](modern.cc). These exercise
   RTTI, exception cleanup, containers, regex, file streams, filesystem,
   promises, thread-local storage, wide strings, ranges and formatting.
   The harness checks the filesystem, reboots and repeats the tests.

For application builds, use `/out/sdk/stage2/gcc` and
`/out/sdk/stage2/g++`. Keep `/out/sdk/work` for its installed headers,
startup support and libraries, and `/out/sdk/sdk` for the platform ABI
and Binutils. Try the C++23 example in the SrvrOS shell.

```sh
cd /out/sdk/stage2
./g++ -std=gnu++23 -o example ../port/modern.cc
./example
```

## Scope

This is a static x86-64 SrvrOS C and C++ port with the
[SrvrOS driver](../gcc/driver.c). The build covers the hosted static
library, including the C++17 filesystem implementation. Optional shared
libraries, symbol versioning, the experimental Filesystem TS archive,
the libstdc++ backtrace backend, the upstream GNU driver, LTO and other
languages are outside this profile. C locale character conversion follows
the SDK's ASCII support. No upstream DejaGNU conformance run is implied.

Internal compiler errors use the no-unwinder variant of libbacktrace.
The x86 machine description retains instruction patterns and attributes,
with only the Pentium scheduling automaton enabled to limit generator
memory. Use the default x86-64 target.

GCC is distributed under the GPL. See the upstream COPYING3 and
COPYING.RUNTIME files in the staged source tree. Keep the notices for
the other tools and SDK components with the development volume.

## Validation

On December 24, 2026, an offline Q35/KVM guest with 4 GiB of RAM built
both compilers in one session from a fresh volume. The run started on
SrvrOS a7f16849e with the development heap's exit-handler expansion and
this port. The SDK and prerequisites were staged before boot. The build
used no host-generated GCC tables or GCC executables. The guest built
a 54,851,666-byte cc1 and a 58,400,895-byte cc1plus, then compiled and
ran both probes at -O2. After a reboot it compiled, linked and ran both
probes again. Both filesystem checks reported zero errors. Allow about
an hour for the VM run on the MacBookAir6,1 test machine.

On December 25 the offline Q35/KVM self-rebuild finished in 3 h 32 min
including a second boot. The guest ran the recipes from Ports `902ea9b`
with the kernel tracking change `69a50f5d8` and SDK changes `1366a703c`.
It built the first GCC using the Clang seed, then compiled 957 units
with GCC, including 192 objects in libstdc++.a and 15 in libgcc.a.
The rebuilt cc1 was 49,911,032 bytes and cc1plus was 53,318,960 bytes.
The C17, C++17, hosted library and C++23 checks passed on both boots.
Both guest filesystem checks and the offline host check were clean.

The rebased revisions with identical compiler inputs are Ports
`ecd2687` and SrvrOS `deecd5959` (page tables) and `13a9e5cc9` (SDK).

## Persistent use and system builds

The matched SrvrOS `tools/gcc_system_smoke.py` installs the verified
second stage alongside [GNU as and ld 2.45.1](../binutils245/PORT.md).
It uses a fresh disposable workspace. The original verified volume is
only read. Use `/out/sdk/stage2/gcc` or `/out/sdk/stage2/g++` for the
hosted SDK. The workstation launchers use `-DSRVROS_DESKTOP` to include
the live system's `/fat/sdk/lib/libsrvrui.a` for desktop applications.
The private system driver uses the current build's headers,
startup, libc and UI library. Its network tools use the development heap
and stdio overrides. Both drivers use the same cc1 and cc1plus.

The GCC 14 launcher accepts nonrecursive `@file` arguments with quotes
and backslash escaping. The limit is 64 KiB of response storage and
512 arguments, including the program name. Long link lines are sent to
GNU ld through a temporary response file. Front-end options remain
bounded by the SrvrOS spawn ABI. Supported additions include `-r`,
`-T`, `-Wl,`, `-Xlinker`, `-nostartfiles`, `-nodefaultlibs`,
`-isystem`, `-include`, x86 machine switches and section splitting.
Use trusted build recipes. The driver implements a subset of GCC's
command-line interface. It does not interpret GCC specs files.

Run `python3 -B ports/srvros/gcc14/test_driver.py` on x86-64 Linux
for response parsing, assembly preprocessing, static linking, long
relocatable links and preservation of an earlier output on failure.

## From an empty work volume

The matched SrvrOS bootstrap script in `tools/selfhost/native` uses the
live image's TinyCC and native package builder. It extracts the hosted
profile directly from the GNU archive with the SrvrOS unpacker. The release
is 91,586,872 bytes and has SHA-256
`752b6f567beac83159c77a7680b1316bdd784738bff9a9d070112c09da90f6d9`.
The [file list](live.files) is the sorted list of regular paths relative to
the output of `stage.py --hosted`. Run `test_host.py --rebuild` on the
original tar.xz to verify both the upstream SHA-512 and this selection.

The live bootstrap keeps its native Binutils 2.24 for the system
build. The system launcher skips `-mrelax-relocations=no` for this
assembler, which predates that option. The persistent Binutils 2.45.1
profile still requests the non-relaxed PIC relocations needed by the
UEFI build. Use the matched SrvrOS `docs/developer-usb.md` procedure
for the empty work disk and offline boot check.

The live path passes `--bridge` to [start.sh](start.sh). GCC 4.9.4
compiles the SDK and the first GCC 14 in C11 and C++11 modes. The
[private compatibility header](gcc49.h) supplies checked seek offsets
and the x86-64 thread pointer for that older compiler. The resulting
GCC 14 builds its own hosted runtime and second stage with the same
recipe used by the staged development-volume test.
