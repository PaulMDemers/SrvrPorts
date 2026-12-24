# Muon 0.7.1 for SrvrOS

Muon reads Meson projects and generates Ninja build files. This live port
targets small native C executables using the SrvrOS TinyCC driver and
[Samurai](../samurai/PORT.md). The package builds Muon and its runtime
script generator from C. Python and a prior Meson installation are
unnecessary in the guest.

## Live build

Use a matched self-hosted image with `srvrports` already built.

```sh
export PATH=/build:/out/local/bin:/fat/bin:/
srvrports fetch muon
srvrports install muon
srvrports check muon
muon version
```

For offline use, put the checked archive at `/out/distfiles/0.7.1.tar.gz`
and use `srvrports verify muon` in place of the fetch. A fresh install
builds Samurai first, then runs the Muon smoke test using the sibling
`../samurai/samu`. Look for `muon 0.7.1-srvros`, `MUON_BUILD_OK`,
`MUON_HEADER_OK` and `MUON_SMOKE_OK`. Repeating an existing install
checks the receipt. To exercise the installed programs again, run this
in a fresh writable directory.

```sh
recipe=/out/ports/srvros/muon
sh "$recipe/smoke.sh" "$recipe" /out/local/bin/muon /out/local/bin/samu
```

For another project, change to the directory containing its `meson.build`.
Choose a fresh output directory and use short paths without spaces.

```sh
export CC=cc
export NINJA=/out/local/bin/samu
muon setup out
samu -C out -j 1
```

Use trusted projects. Build definitions can execute commands. The SDK
compiler profile emits GCC-style dependency files and omits unsupported
debug, optimization and PIC flags. It assumes a static C executable.
There is no bundled Ninja command, network wrap support or claim of
general Meson compatibility. The reported Meson language version comes
from the upstream release. The guest shell's argument and command length
limits still apply.

## Source and changes

The [upstream release archive](https://github.com/muon-build/muon/archive/refs/tags/0.7.1.tar.gz)
corresponds to [commit dca69ab](https://github.com/muon-build/muon/tree/dca69abaa0ee71063fc89c5f2df9acf35f1512ab).
The package catalog pins 671416 bytes and SHA-256
`967a99ade648a850807d5637c80d55043ded34556e9dcbfec8736d6de52f96c5`.
The project uses GPL-3.0-only and carries file-specific SPDX notices.
The manifest includes REUSE.toml and all five upstream license texts.
The package installs those texts under `/out/local/licenses/muon*`.

`live.files` selects the headers and source files for the POSIX amalgamation,
the embedder and the 22 runtime files listed by `src/script/meson.build`.
`srvros.patch` makes the embedder read those filenames from the manifest
to fit the guest command line. The resulting executable contains all 22
files. The patch also registers the SrvrOS machine and compiler, fills
the upstream version template, avoids libc symbol clashes, omits SIGBUS,
and adapts array bounds, a time conversion and the unreachable-code
intrinsic for TinyCC 0.9.27.

The main and scratch arenas each start with a 128 KiB block on SrvrOS.
Upstream's two 4 MiB blocks exceed the roughly 6 MiB heap available
after loading the static executable. The original growth rules still
allocate more blocks or larger individual blocks on demand. Larger
projects can still exhaust the process heap.

## Linux host checks

From the SrvrOS checkout, with the pinned archive and a built SDK, run

```sh
python3 ports/srvros/muon/test_host.py 0.7.1.tar.gz build/ports/tinycc/host-cc
```

The script checks the release digest, builds Samurai and Muon from
source, then runs the live test with a host compiler reporting the SDK
banner. It checks the dependency log and verifies that changing
`message.h` rebuilds only `message.c` and relinks the application.
It repeats `version` and `setup` under a Linux 4 MiB data limit and
builds the resulting graph with the normal host compiler limits.
The optional final argument also links the embedder, Muon and the demo
as static SrvrOS ELFs using the generated compile and link commands.
Expect `MUON_HOST_OK`, `MUON_HEAP_OK` and `MUON_CROSS_LINK_OK`. Run the live commands
above to check guest execution separately.
