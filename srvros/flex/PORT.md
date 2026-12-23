# flex 2.6.4 for SrvrOS

The [upstream release](https://github.com/westes/flex/releases/download/v2.6.4/flex-2.6.4.tar.gz)
in `upstream/flex/` is unmodified. Its BSD-style license is in COPYING.
`stage.py` checks SHA-256
`e87aae032bf07c26f85ac0ed3250998c37621d95f8bd748b31f15b33c45ee995`
and extracts release C sources including scan.c, parse.c and skel.c.
No prebuilt generator is needed to compile flex.

The port selects the SDK's C and process interfaces. `srvros.patch`
extracts the program name without libgen, buffers generated output in
8 KiB chunks and closes the native stdout
descriptor before waiting for filter children, so they see EOF. Scanner
generation needs GNU M4. Use C scanners with `%option noyywrap` or provide
yywrap. The development disk omits libfl and the C++ scanner headers.

From the SrvrOS root run

```sh
python3 ports/srvros/flex/stage.py build/ports/flex
python3 ports/srvros/bison/test_host.py build/kboot/cc
```

The shared host fixture exercises a generated scanner and a combined
scanner and parser. On the development disk, after building M4, run
these commands in the staged flex directory

```sh
/fat/bin/sh build.sh
export M4=/devkit/sdk/m4/m4
./flex -o smoke.c smoke.l
/devkit/sdk/bin/cc -o smoke smoke.c
./smoke
```

Expect `FLEX_SMOKE_42`. The source build script uses bootstrap workcc,
replaced with `/devkit/sdk/bin/cc` on the development disk.

## Live source build

Build [GNU M4](../m4/PORT.md) first. Extract the verified flex release
into an empty sibling directory, stripping the archive's top-level
directory. From the flex release root on the live system run

```sh
/fat/bin/sh /out/ports/srvros/flex/live.sh /out/ports/srvros/flex
```

The script applies the same patch as host staging and passes `/fat/bin/cc`
to the shared `build.sh`. It uses `../m4/src/m4` relative to the release
root to generate a scanner, compiles it and checks its complete output
against `FLEX_SMOKE_42`. The executable remains at `src/flex`. The
archive-capable SDK includes the TinyCC conversion helpers in crt.o.
For subsequent scanner generation, put M4 on PATH or set its absolute
path with `export M4=/out/local/bin/m4` after installing both tools in
`/out/local/bin`.

In the SrvrOS development disk run `gen2/test2`, flex generated a scanner
with GNU M4. The native C compiler built it, the scanner printed
`FLEX_SMOKE_42` and the harness reported `DEVKIT_FLEX_OK`.
