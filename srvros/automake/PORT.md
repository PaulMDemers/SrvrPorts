# GNU Automake 1.17

`stage.py` checks the unchanged [GNU release](https://ftp.gnu.org/gnu/automake/automake-1.17.tar.xz)
against SHA-256 `8920c1fc411e13b90bf704ef9db6f29d540e76d232cb3b2c9f4dc4cc599bd990`.
SHA-512 matched the [Alpine 3.22 package](https://raw.githubusercontent.com/alpinelinux/aports/3.22-stable/main/automake/APKBUILD)
at import. See COPYING under `upstream/automake` and the individual
script and macro notices.

Staging substitutes paths in upstream aclocal, automake and Config.pm,
installs the macro library and Makefile templates and reuses the Autoconf
ELF launcher to run the scripts through static Perl. The commands use the
installed Autoconf tree and the Perl and M4 ports. Install the ls, chmod
and tr commands built by the Autoconf port alongside awk, GNU sed and
dash in `/devkit/sdk/bin`. The ls command supplies -t and -Lt for
configure timestamp checks.

## Checks

From the SrvrOS root on Linux run `python3 ports/srvros/perl/test_host.py /path/to/host-m4`.
The integration test uses the staged scripts, adapted Perl, host libc
and host shell tools. It generates aclocal.m4, Makefile.in, configure and
Makefile, then runs `make check-local` with the host C compiler.
Run `python3 tools/test_configure_commands.py` to test the ls and chmod
command sources against host file metadata.

Run `python3 ports/srvros/automake/stage.py build/phase-automake/check`.
Place this directory at `/devkit/sdk/automake` on a disposable developer
volume with the matching Autoconf, Perl, M4, dash, compiler and GNU make
installed. Run `sh build.sh` then `sh smoke.sh` from that directory.
When testing manually, pass `./configure` to dash. Passing a bare name
can make the generated script re-execute a different project's configure
from PATH.
Expect `AUTOMAKE_GENERATED`, `AUTOMAKE_HELLO_OK` and `AUTOMAKE_OK`.
The test uses a foreign project and a custom check-local recipe. It
does not establish support for the complete Automake toolchain, automatic
dependency generation or arbitrary project configure probes.

In QEMU the generator test produced aclocal.m4, Makefile.in and configure.
An initial run of config.status failed because the older tr command
treated the octal carriage return as the digit zero, corrupting the Awk
substitution program. On a disposable copy of that guest volume we
compiled and installed the updated tr in SrvrOS, ran dash on
`./configure` again and used `/fat/bin/gmake check-local`. This produced
Makefile, compiled and executed hello and printed `AUTOMAKE_HELLO_OK`
and `AUTOMAKE_OK`. The developer volume passed its filesystem check.

## Native package

Run `srvrports install automake` after the native package bootstrap.
This first builds [Autoconf and its prerequisites](../autoconf/PORT.md#native-package).
The live recipe exercises aclocal, automake, autoconf, Dash and the onboard
GNU Make with the C fixture before publishing the scripts and templates.
The installed launchers use `/out/local/bin/perl`. The versioned data trees
are `/out/local/share/automake-1.17` and `/out/local/share/aclocal-1.17`.

For an installed check in a fresh `/build` directory, run

```sh
export PATH=/out/local/bin:/fat/bin:/
export CONFIG_SHELL=/out/local/bin/dash
export SHELL=/out/local/bin/dash
export MAKE=/fat/bin/gmake
cd /build
cp /out/ports/srvros/automake/configure.ac configure.ac
cp /out/ports/srvros/automake/hello.c hello.c
sed 's|/devkit/sdk/bin/cc|/fat/bin/cc|' /out/ports/srvros/automake/Makefile.am > Makefile.am
aclocal
automake --add-missing --copy
autoconf
dash ./configure
gmake check-local
```

Expect `AUTOMAKE_HELLO_OK`. The same limits on larger projects apply.
The Autoconf guide describes the host checks for both live packages.
