# GNU MPFR 4.2.2 for SrvrOS

The static C port uses the public [GMP interface](../gmp/PORT.md).
Build and install GMP first. The library provides multiple-precision
floating-point arithmetic for the SDK and the [MPC port](../mpc/PORT.md).

## Source and adaptation

`fetch.py` caches the [GNU release](https://ftp.gnu.org/gnu/mpfr/mpfr-4.2.2.tar.xz)
in `build/ports/mpfr`. The [release announcement](https://gcc.gnu.org/pipermail/gcc/2025-March/245769.html)
gives SHA-256 `b67ba0383ef7e8a8563734e2e889ef5ec3c3b898a01d00fa0a6869ad81c6ce01`.
Staging verifies the digest. No detached signature was verified locally.
Set `SRVROS_MPFR_ARCHIVE` to the matching archive for offline builds.
Retain COPYING, COPYING.LESSER and the individual source notices.

The host stage selects sources from src/Makefile.am and uses upstream
get_patches.sh and mparam_h.in. TinyCC builds all 257 C translation
units in the guest. The target is x86-64 LP64 with binary64 double,
extended long double and heap temporaries. This configuration uses
process-wide rounding state and caches. Use one thread. Shared libraries,
decimal floating-point extensions and binary128 are outside this profile.

## Live system

With the matching [portkit](../portkit/PORT.md) and cached GMP and MPFR
releases, run `srvrports install mpfr` and `srvrports check mpfr`.
The live recipe uses the sibling GMP build for its header, static archive
and recipe generator. It copies `mparam_h.in` and patches the upstream
`get_patches.sh` template to emit exactly the C source for this release's
empty patch list. Both public headers, `libmpfr.a` and the licenses install
under `/out/local`. Expect `MPFR_SMOKE_OK` and `MPFR_LIVE_OK` during the
build. The [GMP host checks](../gmp/PORT.md#host-checks) cover the live
recipes together.

## Host checks

Use the Linux host setup and retained `--work build/ports/gmp/check` from
the [GMP check](../gmp/PORT.md). From the matched OS root run

```sh
python3 ports/srvros/mpfr/fetch.py
python3 ports/srvros/mpfr/test_host.py --gmp build/ports/gmp/check --cc build/ports/tinycc/host-cc --work build/ports/mpfr/check
python3 ports/srvros/mpfr/stage.py build/ports/mpfr/source
```

Use a fresh `--work` directory. The test runs the arithmetic probe against
each compiler's archives using Linux libc. It cross-links both the
ordinary probe and all MPFR and GMP members against the matched SDK.
The probe checks exact square roots, adjacent directed roundings of one
third and formatted digits of pi. Full upstream tests remain unverified.

## Guest check

From `/devkit/sdk/mpfr` on a disposable developer volume run

```sh
/fat/bin/sh build.sh
/fat/bin/sh install.sh
/fat/bin/sh smoke.sh
```

Expect `MPFR_SMOKE_OK`. The install step copies `mpfr.h`, `mpf2mpfr.h`
and `libmpfr.a` into the SDK. After remount, test the installed library.

```sh
/devkit/sdk/bin/cc -o reopen probe.c -lmpfr -lgmp
./reopen
```
