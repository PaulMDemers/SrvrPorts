# GNU MPC 1.3.1 for SrvrOS

Install [GMP](../gmp/PORT.md) then [MPFR](../mpfr/PORT.md) before building
this static C library for multiple-precision complex arithmetic.

## Source and adaptation

`fetch.py` caches the [GNU release](https://ftp.gnu.org/gnu/mpc/mpc-1.3.1.tar.gz)
under `build/ports/mpc`. Its SHA-256
`ab642492f5cf882b74aa0cb730cd410a81edcdbec895183ce930e706c1c759b8`
matches the [Buildroot checksum](https://lists.buildroot.org/pipermail/buildroot/2024-March/373494.html).
Staging verifies the digest. No detached signature was verified locally.
Set `SRVROS_MPC_ARCHIVE` to the matching tarball for offline use.
Keep COPYING.LESSER and the individual source notices.

The stage follows src/Makefile.am. The guest builds 86 C translation
units with TinyCC, then assembles and indexes the archive with native ar.
Use MPC's own types. This build omits conversions to and from C99 complex
types and inherits the single-thread restriction of the MPFR build.

## Host checks

Use x86-64 Linux and keep the output directories from the GMP and MPFR
checks. From the matched OS root run

```sh
python3 ports/srvros/mpc/fetch.py
python3 ports/srvros/mpc/test_host.py --gmp build/ports/gmp/check --mpfr build/ports/mpfr/check --cc build/ports/tinycc/host-cc
python3 ports/srvros/mpc/stage.py build/ports/mpc/source
```

The test runs probes against the GCC and TinyCC archives with Linux libc.
It also cross-links the probe and all members of all three libraries
against the SDK. The probe checks the magnitude, square and division of
a complex number. These checks cover a subset of the upstream library.

## Guest check

From `/devkit/sdk/mpc` on a disposable developer volume run

```sh
/fat/bin/sh build.sh
/fat/bin/sh install.sh
/fat/bin/sh smoke.sh
```

Expect `MPC_SMOKE_OK`. The install step adds `mpc.h` and `libmpc.a` to the
SDK. After remount, verify the installed headers and archive order.

```sh
/devkit/sdk/bin/cc -o reopen probe.c -lmpc -lmpfr -lgmp
./reopen
```
