# GNU Bison 3.0.5 for SrvrOS

The unmodified [GNU release](https://ftp.gnu.org/gnu/bison/bison-3.0.5.tar.gz)
and its GPLv3 license are under `upstream/bison/`. `stage.py` verifies
SHA-256
`cd399d2bee33afa712bac4b1f4434e20379e9b4099bce47189e09a7675a2d566`.
The release includes the generated C parser and scanners. This avoids
needing a prebuilt Bison or flex for the bootstrap. See the skeletons
for the license exception for generated parsers.

`stage.py` selects the C skeletons and required gnulib sources, renders
getopt headers, applies `srvros.patch` and writes a native build recipe.
`srvros.c` connects GNU M4 with pipes and posix_spawnp and supplies
SDK-specific gnulib helpers. The default M4 binary and data directory are
`/devkit/sdk/m4/m4` and `/devkit/sdk/bison/data`. Set `M4` and
`BISON_PKGDATADIR` to relocate them. Only C generation is staged.
Diagnostics assume single-column bytes. Message catalogs are omitted.

From the SrvrOS root run

```sh
python3 ports/srvros/bison/stage.py build/ports/bison
python3 ports/srvros/bison/test_host.py build/kboot/cc
```

The shared test builds host copies of M4, flex and Bison, generates C,
checks valid and invalid input, and cross-links guest executables. An
optional second path selects a rebuilt runtime.o for the generator links.
The development baseline is SrvrOS ed685b4dd9d28e80218e28a98715251a8b56b89a
and SrvrPorts d1868d11259b5c72c0c93de617ab3ff37a00906a with self-hosting
changes. Guest execution is a separate check.

From the staged Bison directory after building M4 and flex, run

```sh
/fat/bin/sh build.sh
./bison -o smoke.c smoke.y
/devkit/sdk/bin/cc -o smoke smoke.c
./smoke
export M4=/devkit/sdk/m4/m4
./bison -d -o calc.c calc.y
../flex/flex -o lex.c calc.l
/devkit/sdk/bin/cc -o calc calc.c lex.c
echo '6 * 7' | ./calc
```

Expect `BISON_SMOKE_OK` and `PRODUCT=42`. The source recipe uses bootstrap
workcc, replaced with `/devkit/sdk/bin/cc` on the development disk.

This build uses the SDK's strtok implementation. With the updated M4
regex allocation fix, the SrvrOS development disk run `gen2/test2`
generated the parser without regex diagnostics, compiled it and printed
`BISON_SMOKE_OK` and `DEVKIT_BISON_OK`. The combined calculator and its
invalid input case are covered by the host fixture.

## Live source package

Run `srvrports install bison` with the live package manager. The recipe
builds M4 from the matched release in a sibling directory. It extracts
the files selected by `live.files`, adapts the getopt templates and
uses the same scanner, parser and gnulib sources as the offline build.
It generates, compiles and executes the grammar from `smoke.y`. Expect
`BISON_SMOKE_OK`. The live binary uses `/out/local/bin/m4` and C
skeletons in `/out/local/share/bison` by default. The [catalog](../portkit/PORT.md)
tracks each installed skeleton in the Bison receipt.
