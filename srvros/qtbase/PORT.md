# Qt Base 6.10.2 for SrvrOS

This is a static cross-configuration and object compilation test. It uses the
matched C++20 SDK and the [Wayland client port](../wayland/PORT.md). It
leaves the normal system image unchanged.

[configure.py](configure.py) pins Ubuntu's original Qt Base 6.10.2+dfsg
archive and verifies SHA-256 before extraction. The local tree under
`build/qt/cross/` retains Qt's license files, notices and third-party
sources. The [source patch](srvros.patch) recognizes SrvrOS and skips the unavailable
`nl_langinfo` probe for its C-only locale. The script adds a
[POSIX platform header](qplatformdefs.h) in that tree. The [C++ driver](cxx)
uses the static SDK's response files with absolute paths. Qt's compiler
probes use fixed-address executables. The SDK provides pthread operations
in libsrvros and lacks the cancellation API used by CMake's default test.

## Reproduce

On Ubuntu x86-64 use CMake, Ninja, Python 3.12+, curl, patch, qmake6,
qt6-base-dev, qt6-base-dev-tools, qt6-qpa-plugins and wayland-scanner. Match the host tools
to Qt 6.10.2. From SrvrOS, after the Wayland prerequisites are installed:

```sh
tools/host-env.sh make -j2 all srvros-sysroot srvros-cxx-sdk
tools/host-env.sh python3 ports/srvros/wayland/build.py --fetch
tools/host-env.sh python3 ports/srvros/qtbase/configure.py --fetch
tools/host-env.sh python3 tools/qt_widgets_smoke.py
```

Use `--qt-prefix PATH` on the last two commands for an unpacked Ubuntu
Qt installation. Use `--scanner PATH` on the two port scripts for a private
scanner. Omit `--fetch` once `build/qt/archives/` and
`build/wayland/archives/` contain the checked sources.

The host test needs g++, Pillow and the Wayland client and server runtime
libraries on Linux. The target check requires Qt GUI, Widgets, Wayland client, both scanners
and xdg-shell in CMake's feature cache. It runs syncqt, generates Wayland
headers and compiles the OS sample to `build/qt/cross/hello-srvros.o`.
It also builds the bundled zlib and PCRE2 libraries, runs moc and compiles
QtCore’s `qcoreapplication.cpp`. The Linux test links host Qt and uses the real
Wayland plugin. Its test desktop supplies native events and captures pixels.

## Remaining work

The object still has unresolved Qt symbols. Build the static Core, GUI,
Widgets, Wayland client and xdg-shell libraries and import the platform
and shell plugins. The current configuration disables client cursor themes,
OpenGL and Vulkan. Qt's own bundled FreeType and HarfBuzz are selected.
Connecting the existing bundle-local fonts and keyboard map to Qt still
requires target font discovery and XKB integration. No target Qt executable
is shipped. See the paired OS guide for the guest protocol coverage.
