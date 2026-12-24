# GCC 14.4.0 for x86-64 SrvrOS

This bootstrap builds GCC's optimizing C and C++ front ends in a running
SrvrOS session. Use a separate development volume. The [GCC 4.2.4
port](../gcc/PORT.md) remains available for a TinyCC-only bootstrap.

## Inputs

* A self-hosted UEFI image with the live SDK, including TinyCC, ar, patch
  and the system libraries. Use a kernel with support for large executable
  files, 128 MiB writable file buffers and growable page tracking
  (SrvrOS a7f16849e or later). Older kernels with a fixed 65,536-page
  limit reject the compilers' allocations.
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
python3 -B ports/srvros/gcc14/test_host.py build/ports/gcc14/gcc-14.4.0.tar.xz
tools/host-env.sh python3 -Bu tools/gcc14_smoke.py --kvm \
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

The test compiles and runs the C17 and C++17 programs in [check.sh](check.sh),
checks the filesystem, reboots and runs the application checks again.
After mounting the volume at `/out`, use `/out/sdk/work/gcc` or
`/out/sdk/work/g++`. Keep the live SDK mounted at `/fat`.

## Scope

This profile targets single-threaded, statically linked x86-64 SrvrOS
applications. The launchers use the [SrvrOS driver](../gcc/driver.c)
and the minimal allocation ABI. C++ language support does not include
a complete libstdc++ installation, exceptions or RTTI. The bootstrap
does not build the GNU driver, libgcc, LTO, other languages or a second
generation of GCC. Internal compiler errors use the no-unwinder variant
of libbacktrace. The x86 machine description retains instruction patterns
and attributes, with only the Pentium scheduling automaton enabled to
limit generator memory. Use the default x86-64 target.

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
