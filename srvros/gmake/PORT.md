# GNU Make 4.4.1 for SrvrOS

`gmake` runs alongside the smaller bootstrap `make`. The port uses the
[unmodified upstream distribution](https://ftp.gnu.org/gnu/make/make-4.4.1.tar.gz)
under `upstream/gmake/`. SHA-256 is
`dd16fb1d67bfab79a72f5e8390735c49e3e8e70b4945a15ab1f81ddb78658fb3`.
The stage checks this digest before copying the sources. The distribution
includes GPLv3+ Make and LGPL components. COPYING and LGPL texts are staged
beside the sources. The LGPL texts come from Debian's common-licenses.

## Adaptations

`stage.py` selects the POSIX source files and GNU's glob, getopt, path lookup
and portable alloca implementations. It applies `srvros.patch` only to the
generated copy. `config.h` and `alloca.h` select SDK interfaces, avoid
collisions with libc getopt and TinyCC's special alloca name, and enable
posix_spawn. The patch uses /fat/bin/sh, the SDK's default PATH, LOGNAME,
bounded formatted diagnostics, and abort on allocation failure. `srvros.c`
formats the database timestamp and reports unsupported system load averages.

Use ordinary makefiles, implicit or pattern rules, automatic variables and
shell recipes. On filesystems with second-resolution mtimes, use `-B` to
force a rebuild after rapid edits. There is no archive-member rule support,
dynamic loading, Guile, NLS, recursive jobserver or synchronized output.
Prefer serial builds. Recipes must use compiler flags accepted by SrvrOS cc.

## Checks

From the SrvrOS root with the matched TinyCC SDK, run

```sh
python3 ports/srvros/gmake/test_host.py build/kboot/cc
python3 ports/srvros/gmake/stage.py build/ports/gmake
```

The host fixture builds with the host C compiler, checks variables, shell
expansion, patterns, recursion, dry runs, stale targets and failure handling.
Supplying a TinyCC driver also cross-links a guest ELF. A second argument
can select a rebuilt guest runtime.o instead of the host seed runtime.
The host check and a separate TinyCC link with a rebuilt runtime passed at
SrvrOS ed685b4dd9d28e80218e28a98715251a8b56b89a and SrvrPorts
d1868d11259b5c72c0c93de617ab3ff37a00906a plus local self-hosting changes.

In the guest, from the staged source directory after building workcc, run

```sh
/fat/bin/sh build.sh
./gmake --version
./gmake -f smoke.mk CC=/build/sdk/bootstrap/workcc smoke
./gmake -f smoke.mk -q probe
./gmake -f smoke.mk fail
```

Expect GNU Make 4.4.1, GMAKE_PROBE_OK and GMAKE_SMOKE_OK, then status 0
for the current target. The last command deliberately exits 2 without
printing GMAKE_UNREACHABLE. The host fixture does not qualify the guest
or physical hardware.

Guest evidence from the integrated self-hosting test includes `--version`
and the successful `smoke.mk` build and run under SrvrOS. The separate
`-q` and intentional failure probes above are covered by the host fixture.

In a subsequent self-hosting run GNU Make built SrvrOS including both
Limine loaders, and the resulting image booted.
