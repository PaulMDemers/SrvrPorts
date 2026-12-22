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
