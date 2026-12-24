# Meson 0.44.1 for SrvrOS

The unmodified [PyPI source release](https://files.pythonhosted.org/packages/source/m/meson/meson-0.44.1.tar.gz)
and Apache 2.0 license are under `upstream/meson/`. From the SrvrOS root
run `python3 ports/srvros/meson/stage.py build/ports/meson`. It verifies
SHA-256
`b060d8115be24d89675b9e0ab7278b970088c48c12a450b30d0d3005d58bc13c`,
extracts meson.py and the mesonbuild Python package, applies
`srvros.patch` and copies the launcher and two-source demo project.

This port targets native x86_64 C executables using the SrvrOS TinyCC
driver, ar and the Samurai Ninja executor. Meson recognizes the SDK
version banner, limits compiler flags to the driver's interface and
uses Python 3.10-compatible collections imports. Test and network wrap
modules load only when needed. The launcher invokes
`/devkit/sdk/bin/python3 -B -S /devkit/sdk/meson/meson.py`.

After building Python, the C driver and Samurai, run in
`/devkit/sdk/meson` with a fresh output directory

```sh
/fat/bin/sh build.sh
/fat/bin/sh smoke.sh
```

Expect version `0.44.1` and `MESON_SMOKE_OK`. The demo configures a
project with `./meson setup demo out` and builds with
`/devkit/sdk/bin/samu -C out`. A host setup and build with a compiler
wrapper advertising the SDK banner exercised the C backend. In an offline UEFI guest, the developer-volume test used guest-built
CPython, Samurai and TinyCC for this demo. It reached `MESON_SMOKE_OK`
and `DEVKIT_MESON_OK` and passed the reboot check.

The matched SDK driver supports Meson's `-MMD -MQ -MF` compiler arguments.
Samurai imports the generated rules into `.ninja_deps` and rebuilds objects
when their project headers change. The smoke script checks for
`message.h` in this log and invokes Samurai a second time. Start with a
fresh build directory when upgrading from a driver without dependency files
or changing SDK headers. Other languages, cross builds,
network downloads, package detection, tests and installation are outside
the current supported set. Newer Meson project syntax may require a
newer release.

Run `python3 ports/srvros/meson/test_host.py /path/to/samu` from the
SrvrOS root to repeat the host test. It rejects compiler flags outside
the SDK's subset, checks a no-op build and verifies that editing
`message.h` or `message.c` rebuilds the program without recompiling `main.c`.

## Live package

Use `srvrports install meson` after the native package bootstrap.
The recipe builds Python, its SQLite and zlib prerequisites, and Samurai.
It configures the two-file C demo with the live TinyCC, checks for a
header dependency in Samurai's log, builds again and runs the executable.
The installed launcher uses `/out/local/bin/python3 -B -S` and
`/out/local/share/meson/meson.py`. It defaults to `/fat/bin/cc` and
`/out/local/bin/samu` unless the caller supplies `CC` or `NINJA`.

In a fresh live session with the source volume mounted at `/out`, run

```sh
export PATH=/out/local/bin:/fat/bin:/
cd /build
meson setup /out/ports/srvros/meson/demo out
samu -C out
./out/hello
```

Expect `MESON_SMOKE_OK`. Use a new output directory for each setup.
Run `srvrports check meson` with the matching package driver after reboot.

From the matched SrvrOS checkout on Linux, run
`python3 -B ports/srvros/meson/generate_live.py` to check the selected
archive members and install paths. Pass `--write` to regenerate both
lists after a deliberate source update. Run
`python3 -B ports/srvros/meson/test_live.py /path/to/host-unpack` with a
host build of the portkit unpacker. It runs the native package driver
against a private prefix, builds the dependency graph and checks installed
files, the Python debugger, the C demo and rejection of an edited file.
The compiler, shell, math and threading libraries in this check are Linux
tools. The in-guest build exercises the live compiler and runtime.
