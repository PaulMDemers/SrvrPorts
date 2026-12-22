# Static Perl 5.38.5 for SrvrOS

This port targets small build scripts and the GNU Autoconf and Automake
front ends. The guest builds both `miniperl` and `perl` from source. It
uses neither an installed host Perl nor precompiled extensions.

## Provenance

The [upstream release](https://cpan.metacpan.org/authors/id/S/SH/SHAY/perl-5.38.5.tar.xz)
is stored unchanged under `upstream/perl`. The staging digest is
`293efd3c7d100c470624a56a18f85fd656207bf124460e76709d94b8bae14422`.
The SHA-512 also matched the
[Alpine 3.19 package](https://raw.githubusercontent.com/alpinelinux/aports/3.19-stable/main/perl/APKBUILD)
at import. The terms in Artistic, Copying, README and individual module
notices apply.

## Adaptation

`stage.py` prepares the release's LP64 `uconfig64.sh` with the SDK feature
selections in `sdk.sh`. It runs upstream `config_h.SH` with host sh and
sed during source staging. It adapts one diagnostic format declaration
for TinyCC and changes the miniperl default module directory from the
current directory to `/devkit/sdk/perl/lib`. The shell for pipe and
compound system commands is `/devkit/sdk/bin/dash`. Use the developer
SDK allocator. The host allocation probe observed about 13,000 live
allocations during XS generation and 29,000 when loading Automake.

The native build compiles `generate_uudmap.c` to produce the encoding
and magic headers. It compiles the core, links miniperl and runs upstream
`configpm` and `ExtUtils::Constant` in that interpreter. The constant
generators come from the Fcntl and File::Glob Makefile.PL scripts.
IO uses the bundled core headers in place of the compatibility header
for old Perls. The second link registers the compiled Fcntl, List::Util,
IO and File::Glob boot functions. List::Util also supplies Scalar::Util
and Sub::Util.

### XS generation and verification

The initial guest's ExtUtils::ParseXS 3.51 invocation exited with status
139 on the first extension. A Linux-native build with TinyCC 0.9.27
reproduced this in the regex engine's `S_regmatch`. The compiler reused
one stack slot for locals declared after a break and before the next
case label. Staging moves `case GOSUB:` above that block's declarations.
The patched TinyCC build generated all four expected C sources on Linux.

`generated/` contains the four reference C translation units. Staging
verifies the SHA-256 digest of each against `generated/SHA256SUMS`. These
files retain the source modules' license terms. The guest compiler builds
all extension objects. The interpreter and extension binaries are absent
from the staged source volume.

The sources were regenerated with a Linux-hosted build of this release's
miniperl and the staged Perl modules. The fixed-module `generate-xs.pl`
calls ExtUtils::ParseXS directly with file output and no line directives.
The `argtypes => 0` option selects simple argument lists. List::Util's
sole inline argument type is moved to a following declaration line.
All four generated C files also matched the typed-argument parser
byte-for-byte in the Linux test.

The default build calls `sh regenerate-xs.sh` in the Perl directory
to write into a separate `regenerated/` directory and compare the
results against the reference files. It then compiles the newly generated
sources. Expect `PERL_XS_MATCH` when the comparison succeeds. The Linux
host test performs the same regeneration and checks.
For further diagnosis, `sh xs-probe.sh` tests module loading, typemap
processing, xsubpp startup and each generation step separately.

`XSLoader.pm` dispatches only statically linked boot functions. The
Errno generator uses the SDK's integer definitions and the upstream
constant and tied-hash code. `POSIX.pm` exports only the wait-status
functions in the current SrvrOS sys/wait.h profile. The pure Perl library
is a selection for build tools. Dynamic extensions, threads, the complete
POSIX module, networking, the full Unicode database and arbitrary CPAN
builds are outside the profile.

## Checks

From the matched OS root on Linux with a C compiler

```sh
python3 ports/srvros/perl/test_host.py
python3 ports/srvros/perl/stage.py build/phase-perl/check
```

An optional argument to `test_host.py` is the path to a hosted GNU M4
executable. This adds the Autoconf and Automake integration check. The
host test runs the staged sources with Linux libc and a host shell. It
checks configuration, static libraries, temporary files, argument parsing,
regular expressions and file readback. The TinyCC cross-link was separately
checked with a private SDK and the simulated guest allocator.

On a disposable guest with the new libc, workcc and its runtime installed,
place the staged tree at `/devkit/sdk/perl`. Allow approximately 60 MiB
for sources and intermediate files. Run

```sh
cd /devkit/sdk/perl
sh build.sh
sh smoke.sh
```

The expected markers are `MINIPERL_BUILT`, `PERL_XS_MATCH`, `PERL_BUILT`,
`MINIPERL_OK` and `PERL_STATIC_OK`.

The QEMU developer-volume test recompiled the patched regex engine and
linked miniperl against the other core objects from an earlier SrvrOS
build. In that session miniperl generated all four XS wrappers, `cmp`
verified each byte against the reference and guest TinyCC compiled the
regenerated sources. The resulting Perl passed the regex regression and
static-module smoke test, ending with `DEVKIT_PERL_OK`.
