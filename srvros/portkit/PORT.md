# Native package recipes

The SrvrOS `srvrports` command compiles this catalog into its driver.
Build it with the matching SrvrOS checkout and the live compiler.
For each release the driver checks the SHA-256 in `catalog.h` and
extracts it with one leading path component removed. For individual
source files it checks each digest while copying from the matched checkout.
Only trusted checkouts are supported. Recipes execute with the
calling user's privileges.

Each entry names the package, version, optional space-separated prerequisites,
upstream directory, archive with digest or a list of source files,
source-to-install path pairs, and the optional release server and byte
limit. For releases outside the repository use a null upstream directory
and a `live.files` list with the exact members to extract. A bundled
archive can also supply a selection list, as Nano does. Supplemental
files for an archive are relative to `upstream/`. A supplemental path
starting with `srvros/` names an adaptation input in the checkout, such
as GCC's target source archive. The driver checks
their digests and copies them into the source tree before running
the recipe. Dash uses this for TinyCC's alloca implementation.
Use the `PRODUCTS` macro or a null-terminated array for the outputs.
Use relative paths within the package directory. The driver runs
`sh RECIPE/live.sh RECIPE` in a new release tree with prerequisites
in sibling directories. Each script builds and tests its products
before returning success. It must preserve the source and license
files named in the catalog. The install prefix is `/out/local`. Put
commands in `bin/` and private executables in `libexec/`. The driver
checks that installed files are regular files, checks execute access
for those two directories and compares the bytes with the receipt.

| Name | Product | Dependency |
| --- | --- | --- |
| [git](../git/PORT.md) | Git 2.56.1 with HTTPS | zlib and the matched OS network sources |
| [python3](../python3/PORT.md) | Python 3.10 and standard library | SQLite and zlib |
| [meson](../meson/PORT.md) | Meson | Python and Samurai |
| [autoconf](../autoconf/PORT.md) | Autoconf | Perl, M4 and Awk |
| [automake](../automake/PORT.md) | Automake and aclocal | Autoconf |
| [gcc](../gcc/PORT.md) | GCC and G++ | Python and the pinned generated target tables |
| [uclibcxx](../uclibcxx/PORT.md) | uClibc++ headers and archive | GCC |
| [ninja](../ninja/PORT.md) | Ninja | uClibc++ |
| [cmake](../cmake/PORT.md) | CMake and modules | uClibc++ |
| [byacc](../byacc/PORT.md) | `byacc` | |
| [awk](../awk/PORT.md) | `awk` | byacc and Awk submodule |
| [bison](../bison/PORT.md) | `bison` and C skeletons | m4 |
| [gdb](../gdb/PORT.md) | `gdb` for trusted local ELF inspection | |
| [perl](../perl/PORT.md) | `perl` and static extension modules | dash and sed |
| [jq](../jq/PORT.md) | `jq` | |
| [bash](../bash/PORT.md) | `bash` | pinned download |
| [binutils](../binutils/PORT.md) | `gas`, `gld`, `addr2line`, `c++filt` | pinned download |
| [bsdtar](../bsdtar/PORT.md) | `bsdtar` | zlib and pinned download |
| [dash](../dash/PORT.md) | `dash` | bundled TinyCC alloca source |
| [lua](../lua/PORT.md) | `lua`, headers and static library | Lua submodule |
| [nano](../nano/PORT.md) | `nano` | |
| [sed](../sed/PORT.md) | GNU `sed` | |
| [gmp](../gmp/PORT.md) | GMP archive and header | pinned download |
| [mpfr](../mpfr/PORT.md) | MPFR archive and headers | gmp and pinned download |
| [mpc](../mpc/PORT.md) | MPC archive and header | mpfr and pinned download |
| [m4](../m4/PORT.md) | `m4` | |
| [flex](../flex/PORT.md) | `flex` | m4 |
| [pkgconf](../pkgconf/PORT.md) | `pkgconf`, `pkg-config` | |
| [samurai](../samurai/PORT.md) | `samu` | |
| [muon](../muon/PORT.md) | `muon` | samurai and pinned download |
| [sqlite](../sqlite/README.md) | `sqlite3`, headers and static library | |
| [zlib](../zlib/PORT.md) | headers and static library | |
| [minigzip](../minigzip/PORT.md) | `minigzip` | zlib |

To exercise the receipts and refusal paths on Linux use
`python3 -B tools/portkit/test_ports.py --deps build/native-prep` from
the SrvrOS checkout. See the SrvrOS portkit guide for guest testing.

Run `python3 -B ports/srvros/portkit/test_live.py UNPACK [CC]` with
a Linux build of the SrvrOS portkit unpacker. The test installs Byacc,
Awk, jq, M4 and Bison in a temporary prefix through the actual package
driver, runs generated parsers and filters and checks that a modified
Bison skeleton invalidates the receipt. An optional archive-enabled
SrvrOS TinyCC cross driver checks the four new programs against the
target SDK. Run the live installation in SrvrOS for guest validation.
