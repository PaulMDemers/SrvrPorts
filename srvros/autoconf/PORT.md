# GNU Autoconf 2.72

`stage.py` checks the unmodified [GNU release](https://ftp.gnu.org/gnu/autoconf/autoconf-2.72.tar.gz)
against SHA-256 `afb181a76e1ee72832f6581c0eddf8df032b83e2e0239ef79ebedc4467d92d6e`.
SHA-512 matched the [Alpine 3.22 package](https://raw.githubusercontent.com/alpinelinux/aports/3.22-stable/main/autoconf/APKBUILD)
at import. The release and COPYING are in `upstream/autoconf`. Observe
the GPL and the individual macro notices and exceptions. The staged tree
includes COPYINGv3 and COPYING.EXCEPTION from the same release.

Staging substitutes SDK paths in the Perl scripts, version definitions
and autom4te configuration. The guest builds small ELF launchers that
exec the static Perl interpreter. The commands are `autoconf`, `autom4te`
and `autoheader`. The guest's GNU M4 reads the M4sugar, M4sh and
Autoconf macro sources once and writes `lib/autoconf/autoconf.m4f`.
Autom4te automatically reloads this state on subsequent invocations.
Rebuild after editing the included macro definitions.
The invocation selects GNU M4's older `--error-output` spelling. The
patched guest M4 must implement `--gnu` and preserve m4wrap trace lines.
Generated configure scripts need GNU sed, chmod +x, ls -di and tr with
octal escapes. In particular, config.status uses `tr X '\015'` to obtain
a carriage return for the sed script that prepares Awk substitutions.
The developer build includes the matched userspace chmod, ls and tr
commands for older boot images. Install them alongside sed and dash
under `/devkit/sdk/bin`. Flock is disabled.
Use one generator per project at a time.

On older images the developer libc is built with
`SRVROS_DEVKIT_NULL_FALLBACK`. A read-only `/dev/null` open returns a pipe
at EOF. A writable redirect gets a private temporary file on the disposable
developer volume, unlinked before use. This suffices for shell redirects
within regular file size limits. The writable descriptor retains normal
file semantics, including seeking and reading previously written bytes.
The compatibility option does not create a kernel device or affect the
boot volume's libc. Exercise the adapter on Linux with
`python3 tools/test_devkit_null.py`.

## Checks

From SrvrOS on Linux run `python3 ports/srvros/perl/test_host.py /path/to/host-m4`.
This runs the adapted Perl sources, generates configure and runs it with
host shell utilities, then exercises Automake. To stage the guest sources,
use `python3 ports/srvros/autoconf/stage.py build/phase-autoconf/check`.

Place the staged tree under `/devkit/sdk/autoconf` alongside the matching
Perl, GNU sed and M4 builds. The Perl runtime uses `/devkit/sdk/bin/dash`. From
the installed directory run `sh build.sh` then `sh smoke.sh`. Watch for
`AUTOCONF_FROZEN`, `REDIRECT_OK`, `AUTOCONF_GENERATED`, `SRVR_CONFIGURE_OK`
and `AUTOCONF_OK`. The smoke input tests source discovery and output
generation. Larger configure
scripts can require unsupported shell utilities or compiler options.

The QEMU developer-volume test completed with `DEVKIT_AUTOCONF_OK`.
The frozen macro state (523,581 bytes) and generated configure script
(73,181 bytes) matched the Linux-hosted port byte for byte. The guest
ran configure with dash and created config.status.

## Native package

The live recipe uses the same verified release. Run
`srvrports install autoconf` after the native package bootstrap. The
driver builds Perl with Dash and sed, GNU M4 and awk with byacc. The
recipe adapts the templates, freezes the macros, builds ELF launchers
and checks an isolated copy before publication. The temporary installation
uses the same list of shared files as the final receipt. Its private Perl
can invoke the matching Dash before either tool has been installed.

The installed launchers run `/out/local/bin/perl` with the scripts in
`/out/local/share/autoconf/scripts`. Put `/out/local/bin` before
`/fat/bin` on PATH and set `CONFIG_SHELL` and `SHELL` to
`/out/local/bin/dash`. Use `autoconf -o configure configure.ac` followed by
`dash ./configure`. Keep any existing M4 override pointed at
`/out/local/bin/m4`.

On the host run `python3 -B ports/srvros/autoconf/generate_live.py`
to compare the archive selections, template changes and installation
lists for both Autoconf and Automake with the developer recipes.
Use `--write` after a deliberate update. The guest consumes the checked-in
files directly. Use `python3 -B ports/srvros/autoconf/test_live.py /path/to/host-unpack`
with a host build of the portkit unpacker to run both recipes on Linux.
This uses system Perl, M4 and shell tools in a disposable prefix. It
discards the private Autotools trees and uses the installed files to
configure, build and execute the C demo again. The optional `--perl DIR`
selects an existing Linux build with the adapted `workperl` and `lib/`.
