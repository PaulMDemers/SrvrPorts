# Samurai 1.3 for SrvrOS

Samurai is a C implementation of the Ninja build format. Its command is
`samu`. The upstream `--version` option prints the compatible Ninja format
version, 1.9.0. Ninja's C++ implementation remains a separate port.

`stage.py` verifies the unchanged [release](https://github.com/michaelforney/samurai/releases/download/1.3/samurai-1.3.tar.gz)
in `upstream/samurai` against SHA-256
`1bc020a9e133432df51911ac71cc34322f828934d9a2282ba2916d88c15976af`.
At import its SHA-512 also matched the
[Alpine package](https://raw.githubusercontent.com/alpinelinux/aports/master/main/samurai/APKBUILD).
See LICENSE and the included samu.1 manual.

`stage.py` applies `srvros.patch` with `patch -p1` on the host. The
patched copy uses `/fat/bin/sh`, includes unistd.h for rename,
prints signal numbers and defaults to one job to conserve guest resources.
The allocation helpers reserve one byte for empty arrays because SrvrOS
returns NULL for a zero-size request. A fresh .ninja_deps log begins with
zero old entries. Non-console jobs receive EOF on stdin through a pipe
whose writer has been closed. This works on boot images without a
`/dev/null` device. Explicit `-j` options still work in the dispatcher. Use trusted manifests
with shell commands within the guest's argument and line limits. Generated
files retain the normal upstream .ninja_log and .ninja_deps conventions.

Run `python3 ports/srvros/samurai/test_host.py` from the SrvrOS root to
exercise the first and incremental builds using Linux libc and GNU linker
wrappers for SrvrOS zero-size allocations. For a manual Linux build use

```sh
python3 ports/srvros/samurai/stage.py build/phase-samurai/check
cd build/phase-samurai/check
cc -std=c99 -DSAMU_SHELL='"/bin/sh"' -o samu build.c deps.c env.c graph.c htab.c log.c parse.c samu.c scan.c tool.c tree.c util.c os-posix.c
sed 's|/build/sdk/bootstrap/workcc|cc|' build.ninja > host.ninja
./samu -t targets
./samu -f host.ninja
./hello
./samu -f host.ninja
```

For a disposable guest, copy the staged sources and run `sh build.sh`
and `sh smoke.sh` in that directory. The workload builds and links hello
through two edges, runs hello and repeats the build. Expect `SAMU_HELLO_OK`,
a no-op rebuild and `SAMU_BUILD_OK`. The SDK needs the new libc strtok and
`/build/sdk/bootstrap/workcc`. Linux runtime tests and a TinyCC cross-link
passed. Guest parallelism and signal handling still need separate checks.

For a live source build, unpack the verified archive into a fresh directory.
Enter its release root and set `recipe` to the absolute path of
`ports/srvros/samurai` on the guest. The live profile uses `/fat/bin/cc`
and the matching archive SDK with TinyCC helpers in crt.o. The separate
sample manifest keeps the staged developer compiler path unchanged.

```sh
/fat/bin/patch -p1 -i "$recipe/srvros.patch"
/fat/bin/sh "$recipe/build.sh" live
cp "$recipe/hello.c" hello.c
cp "$recipe/build-live.ninja" build.ninja
/fat/bin/sh "$recipe/smoke.sh"
```

The QEMU developer-volume run built the command from source and passed
the two-edge build, executable check and no-op rebuild. Its
`/devkit/sdk/samurai/test.sh` printed `DEVKIT_SAMURAI_OK`.
