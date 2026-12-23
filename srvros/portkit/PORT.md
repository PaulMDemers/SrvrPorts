# Native package recipes

The SrvrOS `srvrports` command compiles this catalog into its driver.
Build it with the matching SrvrOS checkout and the live compiler.
For each release the driver checks the SHA-256 in `catalog.h` and
extracts it with one leading path component removed. For zlib it
copies and checks the listed files from the matched Git submodule.
Only trusted checkouts are supported. Recipes execute with the
calling user's privileges.

Each entry names the package, version, optional prerequisite,
upstream directory, archive with digest or a list of source files,
and source-to-install path pairs. Keep the final pair empty. Use
relative paths within the package directory. The driver runs
`sh RECIPE/live.sh RECIPE` in a new release tree with prerequisites
in sibling directories. Each script builds and tests its products
before returning success. It must preserve the source and license
files named in the catalog. The install prefix is `/out/local`.

| Name | Product | Dependency |
| --- | --- | --- |
| [m4](../m4/PORT.md) | `m4` | |
| [flex](../flex/PORT.md) | `flex` | m4 |
| [pkgconf](../pkgconf/PORT.md) | `pkgconf`, `pkg-config` | |
| [samurai](../samurai/PORT.md) | `samu` | |
| [zlib](../zlib/PORT.md) | headers and static library | |
| [minigzip](../minigzip/PORT.md) | `minigzip` | zlib |

To exercise the receipts and refusal paths on Linux use
`python3 -B tools/portkit/test_ports.py --deps build/native-prep` from
the SrvrOS checkout. See the SrvrOS portkit guide for guest testing.
