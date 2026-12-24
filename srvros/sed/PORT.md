# GNU sed 4.10 on SrvrOS

`gsed` uses GNU sed's script compiler, executor, regex engine and DFA in the
C locale. It accepts one regular input file or finite stdin and writes to
stdout. The existing SrvrOS `sed` command stays available.

```sh
gsed -En 's/^([0-9]+): (.*)$/\1,\2/p' report.txt
```

Use `-n` for explicit printing, `-E` for extended regex syntax, repeated
`-e SCRIPT`, or one `-f SCRIPT_FILE`. Options precede the implicit script
and any input operand. `--` ends options and `-` selects stdin. The command
profile accepts `p`, `d` and `s`, including addresses and ranges, capture
replacements, and the substitution flags `g` and `p`. Script-triggered file
access, external programs, branching, multiline pattern space, and in-place
output are excluded.

The script budget is 1024 bytes across expressions (including one separator
per expression boundary), with at most 16 commands. The data budget is
256 KiB, 8192 records and 64 KiB per record including the newline when
present. Input including scripts is checked for NUL bytes. Data admission
reads to EOF into an unlinked SDK temporary file before transformation.
The pattern-space limit is 256 KiB and stdout is capped at 1 MiB. A runtime
failure after output starts can leave a prefix on stdout.

Status 0 means success, 1 means an invalid or unsupported script or option,
and 2 means the data operand could not be opened. Runtime failures, including
output, memory, and data limits, or failure to open a script file, return 4.
Ctrl-C returns 130. Cooperative cancellation polls from SDK I/O and the
GNU executor and selected regex/DFA loops. A 16 MiB page-aligned SDK break
limit bounds the mapped heap arena. Stack, executable, and file storage are
outside that measurement.

The release archive is `upstream/sed/sed-4.10.tar.xz`. GNU published SHA-256
`b8e72182b2ec96a3574e2998c47b7aaa64cc20ce000d8e9ac313cc07cecf28c7`.
The detached signature was checked against the published signing fingerprint
`155D3FC500C834486D1EEA677FD9FCCB000BEEEE` using PGPy, which does not check
revocation. The pristine archive contains the GNU GPL and gnulib license
notices. [Release announcement](https://lists.gnu.org/archive/html/info-gnu/2026-04/msg00009.html)

The build verifies the archive and prepares an isolated source copy, then
cross-configures with the matched SrvrOS SDK and the bundled GNU regex.
The SDK provides `getdelim` and the existing Diffutils compatibility
headers provide named wide-character classifications. The port selects
GNU's single-byte path explicitly for the C locale. Static linking uses
the SDK linker script and break wrapper. Only the diagnostic test binary
contains heap reporting, forced refusal, and substitution checkpoint
controls.

## GNU sed for the developer volume

The developer-volume command `sed` needs multiline pattern space, labels,
conditional branches and hold space to execute Autoconf output. The boot
profile for `gsed` above remains unchanged. The separate `stage.py` uses the
smaller pre-gnulib bootstrap build of [GNU sed 4.1.5](https://ftp.gnu.org/gnu/sed/sed-4.1.5.tar.gz)
with the release's own GNU regular expression implementation.
SHA-256 is `be955bef7a81d69222e929689e0de0ecf64c13dc5b15b2ee5696d5ef66fdeec0`.
At import gpgv verified the detached GNU signature against the GNU keyring
using signing fingerprint `F39598E2DD357C9D11C8BF172684F9ACA750566F`.
See the release's COPYING and individual source notices.

The native build uses SDK getline, mkstemp and libc byte operations,
separate names for bundled regex and getopt symbols and a small `-E`
alias for `-r`. Empty DFA node sets use a capacity of one so the regex
engine can distinguish zero-size requests from allocation failures. It runs in single-byte mode without the popen extension.
Use this historical implementation only on trusted local scripts and data.
Its resource and command limits differ from the separate gsed profile.

From the OS root on Linux run

```sh
python3 ports/srvros/sed/stage.py build/phase-sed/check
cd build/phase-sed/check
sh build.sh 'gcc -std=gnu99'
sh smoke.sh
```

Run `python3 ports/srvros/sed/test_devkit.py` from the OS root for a Linux
regression check with SrvrOS zero-size allocations. The host test and
isolated guest TinyCC link passed. Host dash also
completed the Autoconf and Automake fixtures with this sed on PATH.
On the developer volume run `sh build.sh` and `sh smoke.sh` from
`/devkit/sdk/sed`. Expect `SED_AUTOTOOLS_OK`.

The developer-volume QEMU run compiled this sed profile and passed the
multiline substitution and branch fixture with `SED_AUTOTOOLS_OK` and
`DEVKIT_SED_OK`. Staging replaces the nonstandard script-open mode
`rt` with `r` for SrvrOS stdio.

## Live package on a self-hosted USB image

The live package uses the same GNU sed 4.1.5 release, source patch, headers
and build commands as the developer volume. The bundled release is available
offline. With the [package driver](../portkit/PORT.md) on PATH, run

```sh
srvrports verify sed
srvrports install sed
srvrports check sed
/out/local/bin/sed --version
/out/local/bin/sed -nE 's/^(SED)_$/[\1]/p' /out/ports/srvros/sed/devkit/smoke.in
```

The build checks multiline substitution, branching and the extended regular
expression alias before printing `SED_AUTOTOOLS_OK`. The final example prints
`[SED]`. The installer copies the executable to `/out/local/bin/sed` and the
GPL license to `/out/local/licenses/sed`. Use the absolute executable path
to distinguish this version from `/fat/bin/sed`. The separate `gsed` build
still targets GNU sed 4.10.

On Linux, pass a host-built SrvrOS unpacker to compare the live sources
with the developer volume and run the command checks. The optional
`--cc` argument also links an x86-64 guest executable without running it.

```sh
python3 -B ports/srvros/sed/test_live.py --unpack /path/to/unpack --cc build/ports/tinycc/host-cc
```
