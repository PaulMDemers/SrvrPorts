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
