# pkgconf 2.5.1 for SrvrOS

`stage.py` verifies the unchanged [release](https://distfiles.dereferenced.org/pkgconf/pkgconf-2.5.1.tar.xz)
in `upstream/pkgconf` against SHA-256
`cd05c9589b9f86ecf044c10a2269822bc9eb001eced2582cfffd658b0a50c243`.
At import its SHA-512 also matched the
[Alpine 3.23 package](https://raw.githubusercontent.com/alpinelinux/aports/3.23-stable/main/pkgconf/APKBUILD).
See COPYING, AUTHORS and the individual source notices.

`stage.py` applies `srvros.patch` with `patch -p1` on the host.
The guest build compiles the upstream CLI and libpkgconf. The configuration
uses the release's BSD helper implementations, disables symlink traversal
when finding the parent of a .pc file and uses `/build/sdk/lib/pkgconfig`
and `/fat/sdk/lib/pkgconfig` by default. Set `PKG_CONFIG_PATH` to a
colon-separated list for project libraries. Use `pkgconf` or `pkg-config`
to query local package metadata. The result can include options beyond
the current compiler driver's supported flags.

Host checks from the SrvrOS root with Linux libc and a C compiler

```sh
python3 ports/srvros/pkgconf/stage.py build/phase-pkgconf/check
cd build/phase-pkgconf/check
cc -std=c99 -D_POSIX_C_SOURCE=200809L -DPKGCONFIG_IS_STATIC -I. -Icli -o pkgconf libpkgconf/*.c cli/*.c
cp pkgconf pkg-config
sh smoke.sh
PKG_CONFIG_PATH=. ./pkgconf --exists 'base >= 99'
```

Expect `2.0`, `-DDEMO=1 -I/demo/include -ldemo -L/demo/lib -lbase`,
`PKGCONF_OK` and an exit status of 1 from the last query.

For a disposable guest, copy the staged sources and run `sh build.sh`
and `sh smoke.sh` in that directory. The SDK needs the new libc strtok,
`/build/sdk/bootstrap/workcc` and `/build/sdk/ar/ar`. The library is built
as `libpkgconf.a`. Linux runtime tests and a TinyCC cross-link passed.

For a live source build, unpack the verified archive into a fresh directory.
Enter its release root and set `recipe` to the absolute path of
`ports/srvros/pkgconf` on the guest. The live profile uses `/fat/bin/cc`
and `/fat/bin/ar` from the archive-capable SDK.

```sh
/fat/bin/patch -p1 -i "$recipe/srvros.patch"
cp "$recipe/config.h" libpkgconf/config.h
/fat/bin/sh "$recipe/build.sh" live
cp "$recipe/base.pc" base.pc
cp "$recipe/demo.pc" demo.pc
/fat/bin/sh "$recipe/smoke.sh"
```

The developer-volume QEMU run compiled and tested the profile with
`/devkit/sdk/bin/cc` and `/fat/bin/ar`. Its
`/devkit/sdk/pkgconf/test.sh` printed both `PKGCONF_OK` and
`DEVKIT_PKGCONF_OK`.
