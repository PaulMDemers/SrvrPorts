# Dash 0.5.12

This port targets noninteractive configure and build scripts on the persistent
developer disk. Dash runs beside the system shell. It uses the SrvrOS
fork and waitpid implementations, native 64-bit file offsets and a search
path containing the developer programs and /fat/bin. The source loader
substitutes fork for vfork, removes a dependency on the host signal text
table and uses TinyCC's x86-64 alloca helper. Interactive job control,
stopped-child events and terminal editing are outside the supported profile.

The unchanged [Debian upstream source tarball](https://deb.debian.org/debian/pool/main/d/dash/dash_0.5.12.orig.tar.gz)
has recorded SHA-256
`6a474ac46e8b0b32916c4c60df694c82058d3297d8b385b74508030ca4a8f28a`.
No signature was checked. See the bundled COPYING and the license for
TinyCC 0.9.27 staged as COPYING.tcc.

The files under generated are C and header inputs created on x86-64 Linux.
To reproduce them, unpack the archive into a scratch directory, run
`./configure --without-libedit` and `make`, then copy the identically
named files from src. All target compilation takes place in SrvrOS.

From the OS checkout stage with `python3 ports/srvros/dash/stage.py DEST`.
Run `/fat/bin/sh build.sh` in the staged directory after bootstrapping the
compiler. The developer volume sets the compiler path automatically. Test
`./dash smoke.sh` to exercise loops, case matching, functions, pipelines,
command substitution, arithmetic and failure status handling.

## Live package

In a bootstrapped SrvrOS checkout with both bundled source archives run

```sh
srvrports verify dash
srvrports install dash
srvrports check dash
/out/local/bin/dash /out/ports/srvros/dash/smoke.sh
```

`verify` checks both the Dash archive and
`upstream/tinycc/tcc-0.9.27.tar.bz2` against the package catalog before
`/build/unpack` extracts the x86-64 alloca source and LGPL 2.1 license.
The build uses the same tracked tables as the developer volume.
`srvros.patch` applies the native process and signal adaptations,
sets the fallback interpreter to `/out/local/bin/dash` and changes the
default search path to `/out/local/bin:/fat/bin:/`. Dash inherits an
explicit `PATH` from the invoking process. The system shell is unchanged.
The package installs the license files as `/out/local/licenses/dash`
and `/out/local/licenses/dash.tcc`.

The first install runs `smoke.sh`, then runs `live-smoke.sh` in the new
source directory. Dash writes a C file using a quoted here-document,
compiles it and verifies its output with command substitution. Expect
`DASH_SMOKE_OK` and `DASH_LIVE_OK`.

From the OS checkout on x86-64 Linux run
`sh ports/srvros/dash/test-live.sh build/ports/tinycc/host-cc`. Omit
the compiler argument for the Linux test alone. It uses GNU tar for the
selected TinyCC inputs, maps the smoke script to Linux utilities, and
checks pipeline status and exit-on-error behavior. Expect
`DASH_LIVE_HOST_OK` and, with the SDK, `DASH_LIVE_CROSS_LINK_OK`.
