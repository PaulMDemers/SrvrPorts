# Native package recipes

The SrvrOS `srvrports` command compiles this catalog into its driver.
Build it with the matching SrvrOS checkout and the live compiler.
For each release the driver checks the SHA-256 in `catalog.h` and
extracts it with one leading path component removed. For Lua, zlib and SQLite it
copies and checks the listed files from the matched Git submodule.
Only trusted checkouts are supported. Recipes execute with the
calling user's privileges.

Each entry names the package, version, optional prerequisite,
upstream directory, archive with digest or a list of source files,
source-to-install path pairs, and the optional release server and byte
limit. For releases outside the repository use a null upstream directory
and a `live.files` list with the exact members to extract. A bundled
archive can also supply a selection list, as Nano does. Supplemental
files for an archive are relative to `upstream/`. The driver checks
their digests and copies them into the source tree before running
the recipe. Dash uses this for TinyCC's alloca implementation.
Keep the final pair empty. Use
relative paths within the package directory. The driver runs
`sh RECIPE/live.sh RECIPE` in a new release tree with prerequisites
in sibling directories. Each script builds and tests its products
before returning success. It must preserve the source and license
files named in the catalog. The install prefix is `/out/local`.

| Name | Product | Dependency |
| --- | --- | --- |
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
