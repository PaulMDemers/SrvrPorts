# GNU GMP 6.3.0 for SrvrOS

This optional static C library supplies `gmp.h` and `libgmp.a` for native
programs, including the [MPFR port](../mpfr/PORT.md). It requires the
developer-volume compiler and the native archive tool.

## Source and adaptation

`fetch.py` caches the [GNU release](https://ftp.gnu.org/gnu/gmp/gmp-6.3.0.tar.xz)
under `build/ports/gmp`. Its SHA-256
`a3c2b80201b89e68616f4ad30bc66aee4927c3ce50e33929ca819d5c43538898`
matches the [Buildroot checksum](https://raw.githubusercontent.com/buildroot/buildroot/master/package/gmp/gmp.hash).
The port verifies this digest before staging. No detached signature was
verified locally. For offline use, set `SRVROS_GMP_ARCHIVE` to the matching
tarball. Keep COPYING, COPYINGv2, COPYINGv3, COPYING.LESSERv3 and per-file
notices with the staged sources.

The stage uses the release's Makefile.am and configure.ac source lists.
It selects the generic C implementations with 64-bit limbs, no nails,
reentrant heap allocation and no assembly. It generates the LP64 header
from gmp-h.in, recognizes the SDK stdio guard and uses the SDK declaration
of alloca. Two formatted-output helpers use a range test and vsnprintf
for libc compatibility. The native build compiles seven table generators,
runs them for nine outputs and compiles 516 library translation units.
It builds the archive in small batches and indexes it once. C++ bindings,
shared libraries and architecture-specific tuning are outside this port.

## Host checks

Use x86-64 Linux, Python 3.11+, GCC, GNU binutils and the host driver and
SDK from `make test-native-cc`. Run from the matched OS root.

```sh
python3 ports/srvros/gmp/fetch.py
python3 ports/srvros/gmp/test_host.py --cc build/ports/tinycc/host-cc --work build/ports/gmp/check
python3 ports/srvros/gmp/stage.py build/ports/gmp/source
```

Use a new `--work` directory to retain both archives for MPFR and MPC.
Without `--cc` the test runs only the GCC build. The cross-check links
all library members against the SDK and supplies the TinyCC conversion
helpers already present in the native startup object. Separate Linux
links run the TinyCC-built generators and arithmetic probe with host libc.
The test requires byte-identical generated tables from GCC and TinyCC.
These focused checks cover large integers, rationals and floating-point
arithmetic. They do not run the complete GMP test suite.

## Guest check

From `/devkit/sdk/gmp` on a disposable developer volume run

```sh
/fat/bin/sh build.sh
/fat/bin/sh install.sh
/fat/bin/sh smoke.sh
```

Expect `GMP_SMOKE_OK`. The install step copies the public header and archive
to `/devkit/sdk/include` and `/devkit/sdk/lib`. After remount, check the
installed files from the same directory.

```sh
/devkit/sdk/bin/cc -o reopen probe.c -lgmp
./reopen
```
