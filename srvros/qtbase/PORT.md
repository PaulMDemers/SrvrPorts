# Qt Base 6.10.2 for SrvrOS

This experimental static build uses the matched C++20 SDK and the
[Wayland client port](../wayland/PORT.md). The quick compiler probe and
the native library build have separate output trees. Neither changes
the normal system image.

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

## Native build

Use the same prerequisites, including the SDK headers from the matching
SrvrOS checkout. Run the following from the OS root. The smoke test
requires QEMU and uses KVM when available.

```sh
tools/host-env.sh python3 ports/srvros/qtbase/configure.py --build core
tools/host-env.sh python3 tools/qt_core_smoke.py
```

The [native patch](native.patch) applies only in `build/qt/native/`.
SrvrOS uses UTC, 64-bit file offsets, `statvfs` and `fcntl` locks.
Thread completion uses normal returns. The SDK lacks pthread cancellation,
so `QThread::terminate()` warns and does not stop the thread. Use cooperative
shutdown. The build requires native `ppoll` because eventfd descriptors
start at 3000, above the 1024-descriptor range of the select fallback.

The [CMake targets](CMakeLists.txt) live in the Qt build tree. Use
`--build widgets` to build the greeting, editor, upstream Calculator and clipboard test clients. To
continue after a core build with the same host tools on PATH, run
`ninja -C build/qt/native/target -j2 srvros_hello srvros_editor srvros_calculator srvros_clipboard`. With a private Qt
prefix export its `lib/x86_64-linux-gnu` in `LD_LIBRARY_PATH` first.
Rerunning the Python driver re-extracts Qt and configures from scratch.

The target link includes the static Wayland integration and xdg-shell
plugins via Qt's CMake targets and imports them in the application. The
port requires Qt clipboard and Wayland data-device support. The SrvrOS
desktop supplies the pointer and a multi-format clipboard. Qt menus use xdg
popups. The editor uses the standard QFileDialog convenience functions.
The [shared memory patch](shm.patch) unlinks each Wayland temporary file
immediately after creation, before Qt resizes it. Open descriptors and
mappings retain the pixels in memory. This avoids writing a full-size
backing store to the runtime volume when Qt closes the file.
Native builds require Qt's draganddrop feature. The [clipboard patch](editor.patch)
retries short writes on pipes. The [drag patch](drag.patch) gives editable
text a copy default and prevents a refused drop from confirming a move.

For a compile-only check, run the following from SrvrOS with the same host
prefix and scanner as the full build.

```sh
tools/host-env.sh python3 ports/srvros/qtbase/configure.py --build drag-probe
```

The probe extracts the pinned source into `build/qt/drag-probe/`, runs
Qt's header, protocol and meta-object generators and compiles the drag,
text control, Wayland integration and editor objects against the target
SDK. It leaves the staged libraries and editor in `build/qt/native/`
unchanged. Run `--build widgets` to link a new editor before testing
native Qt selection drags. Older staged editors retain the local gesture.

After building the Wayland fonts, run the following from the OS checkout
to exercise the application on a disposable desktop.

```sh
tools/host-env.sh python3 ports/srvros/wayland/fonts.py --fetch
tools/host-env.sh python3 tools/wayland_smoke.py --qt --editor --windows --kernel build/kernel/srvros.elf
```

## Image and item widget builds

`--build media-probe` configures a separate non-unity build under
`build/qt/media-probe`. It compiles a bundled libpng unit, the PNG
handler, QListWidget, QTreeWidget, QTableWidget and the editor without
linking. Use `--build media` to request these features in the full
native build and link the `srvros_viewer` PNG viewer. Run the paired
OS test with `tools/host-env.sh python3 tools/wayland_smoke.py --viewer --clipboard`.
The default Widgets build keeps its reduced codec set.
The expanded build uses Qt Base’s bundled libpng. Retain its license
from `src/3rdparty/libpng/LICENSE` in redistributed bundles.

The optional Qt Calculator target builds the BSD-licensed button and
calculator classes directly from `examples/widgets/widgets/calculator`
with Qt's meta-object compiler and the SrvrOS launcher. Run the paired
OS test with `tools/host-env.sh python3 tools/wayland_smoke.py --calculator`.

The clipboard client is only staged by the SrvrOS `--clipboard` smoke
test on a disposable image. Its base Widgets variant receives PNG bytes
and returns them to GTK for decoding. The media variant checks the pixel
in Qt and returns a newly encoded PNG with a distinct second color.

## Wayland keyboard

The [XKB patch](xkb.patch) lets Qt discover libxkbcommon on the SrvrOS
Wayland target independently of the X11 checks. Both native builds require
the headers and static archive from the [Wayland port](../wayland/PORT.md).
The driver passes those paths to Qt's FindXKB module and requires
`QT_FEATURE_xkbcommon` to be enabled. The compiler probe is unchanged.

Qt reads the complete two-group keymap from the seat descriptor. Its XKB context
does not search system include paths or use environment layout names.
The bridge supplies the modifier masks and Qt translates the evdev codes
into key events. Rebuild the matched Wayland port before Qt. The static
`QComposePlatformInputContextPlugin` loads its in-memory UTF-8 rules on
first use, using the seat's XKB context without an X11 layout database.
Pending sequences reset on a change of focus. Use the OS `--compose` test
to check dead keys and Multi_key with both native editors.
The optional guest tests exercise a line edit, Return, a button and a
multiline editor with modal dialogs, menus and clipboard transfers.

## Native file dialogs

The widget build enables `QT_FEATURE_filedialog`. The [dialog patch](dialog.patch)
selects the [SrvrOS helper](qsrvrosfiledialog_p.h) for QFileDialog in
a private Wayland session. It carries the starting directory or file,
supports ExistingFiles and Directory, and returns local URLs and the
chosen name filter. The matched SDK supports up to 16 files and eight
named groups of six wildcard patterns. The helper asks before replacing
a file unless the application suppresses confirmation. The Qt editor
handles that prompt itself.

With the matched version 3 SDK, the helper sets a QByteArray property
named `SRV_DOCUMENT_SELECTION_KEY` on the QFileDialog after successful
selection. A caller that needs identity must retain the dialog instance,
check the payload length, copy it into `srv_document_selection` and match
each path. Static convenience calls expose only paths. The helper omits
the property when it appends a default suffix. The native editor uses
guarded publication for Save As and the viewer retains per-file snapshots.

QFileDialog can also use `setMimeTypeFilters()` and
`selectMimeTypeFilter()`. The paired desktop can inspect file prefixes and fall back to
case-insensitive extensions for known MIME types and families. The helper reports the
chosen type through `selectedMimeTypeFilter()`. A subsequent
`setNameFilters()` replaces the MIME list and supports bracket sets,
ranges, negation and escaped literals. Unsupported rules and explicit
non-native dialogs retain the Qt widget path.

After rebuilding with `--build widgets`, run
`tools/host-env.sh python3 tools/wayland_smoke.py --editor --windows --kernel build/kernel/srvros.elf`
in the matched OS tree. This exercises the native desktop picker, cancellation,
a missing file, clipboard editing and reopening the persisted document.

## Limits

The raster profile excludes OpenGL, Vulkan, cursor themes and accessibility.
Qt warns that disabling accessibility is unsupported. The build selects
bundled FreeType and HarfBuzz. The bridge passes the bundle root
and Wayland socket to the client. Qt uses the shared desktop fonts with a `Contents/resources` fallback.
The paired OS image includes the Qt editor when both toolkit ports are
staged. Calculator and the clipboard probes are optional guest fixtures.
