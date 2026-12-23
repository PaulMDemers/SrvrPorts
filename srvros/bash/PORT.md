# GNU Bash 5.3.0

This opt-in port targets trusted, noninteractive configure and build scripts
on the SrvrOS developer volume. It installs `/devkit/sdk/bin/bash` alongside
`/fat/bin/sh`. The default developer profile and `--tools all` remain offline.

## Sources and local changes

`stage.py` fetches the unmodified [GNU Bash 5.3 release](https://ftp.gnu.org/gnu/bash/bash-5.3.tar.gz).
Set `SRVROS_BASH_ARCHIVE` to the absolute path of a local copy to stage offline.
Both paths check 11,355,854 bytes and SHA-256
`0d5cd86965f869a26cf64f4b71be7b96f90a3ba8b3d74e27e8e9d9d5550f31ba`.
The digest matched [FreeBSD's recorded release digest](https://lists.freebsd.org/archives/dev-commits-ports-main/2026-June/196378.html).
No signature was verified. This pins the base release without later upstream
patches. Observe the GPLv3+ terms in the staged sources and COPYING. The
x86-64 alloca routine and COPYING.tcc come from the checked TinyCC 0.9.27
archive under `upstream/tinycc`, SHA-256
`de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c`.

Staging uses host `cc`, `sh` and `patch` plus Python with tar extraction
filters. It runs Bash's own syntax, builtin and version generators, copies
the release parser and selects source inputs for the target compiler.
The build on SrvrOS combines small groups of C files with TinyCC's `-r`
option before the final link.

`config.h` selects a single-byte shell with arrays, arithmetic, functions,
command substitution, conditional commands, globbing and ordinary pipelines.
`srvros.patch` guards job-control and multibyte code, selects the read timeout
path without Readline and removes the unsupported pipefail option from the
generated set builtin and help. `srvros.c` keeps stdout and stderr unbuffered
around fork and redirects, and reports unavailable alarm and tty name queries.
The port leaves out job control, interactive editing, process substitution,
regular-expression matching and reliable per-stage pipeline status. Pipeline
status follows the last command. `set -o pipefail` returns an error.

## Checks

From the matched SrvrOS checkout on x86-64 Linux, run the first command for
the hosted checks. Use the second to include an SDK cross-link after building
the host TinyCC driver and SDK.

```sh
python3 ports/srvros/bash/test_host.py
python3 ports/srvros/bash/test_host.py build/ports/tinycc/host-cc
```

The hosted shell runs the smoke script, checks error paths and runs the
complete Dash 0.5.12 configure script from `upstream/dash`. The test requires
config.status to select this shell and generate config.h and both Makefiles.
The optional cross-link inspects the SrvrOS ELF without executing it on Linux.

To inspect only the source tree, run
`python3 ports/srvros/bash/stage.py build/bash-sources`. For a new disposable
developer volume, prepare the matched selfhost sources and run
`python3 tools/devkit/stage.py build/bash.exfat --tools bash`. Boot the
matched image with the developer volume mounted at `/devkit`. In the guest run

```sh
/fat/bin/sh /devkit/sdk/compiler.sh
/fat/bin/sh /devkit/sdk/bash/test.sh
```

Look for `BASH_SMOKE_OK` and `DEVKIT_BASH_OK`. The smoke script exercises
/dev/null, pipelines, a here-document, descriptor duplication, a compiler
probe, command substitution, cache sourcing and cleanup. It needs the kernel
null device, `cat`, `mkdir`, `rm` and the developer compiler. For a project
with its required external utilities installed, explicitly select Bash with

```sh
export PATH=/devkit/sdk/bin:/fat/bin:/
export CONFIG_SHELL=/devkit/sdk/bin/bash
export SHELL=/devkit/sdk/bin/bash
/devkit/sdk/bin/bash ./configure
```

The Linux configure test does not establish that each project's external
commands, compiler options or generated scripts work in SrvrOS.
