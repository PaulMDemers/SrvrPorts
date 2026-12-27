# Wayland private-socket experiment

This opt-in build targets the x86_64 SrvrOS static SDK. It stages headers,
client and server archives, the generated xdg-shell object, libffi, libxkbcommon, license
files and the Weston simple-shm sample under `build/wayland/`. It leaves
the SDK and regular image unchanged.

## Sources and build

[build.py](build.py) pins SHA-256 digests for Debian's original Wayland
1.23.1, wayland-protocols 1.43, libxkbcommon 1.7.0 and Weston 14.0.2
source archives. It reuses
the matched SrvrOS GLib probe's verified libffi 3.8.0 source, closure patch
and static build. Extraction and patching happen in a fresh build directory.
Keep the upstream copyright and permission notices with any redistribution.

From the paired SrvrOS checkout, use the usual Ubuntu build prerequisites,
Python 3.12+, Pillow, GNU make, Bison, gperf, patch, curl and a host `wayland-scanner`
(tested with 1.24.0 from `libwayland-bin`).

```sh
tools/host-env.sh make -j4 all srvros-sysroot
tools/host-env.sh python3 ports/srvros/wayland/build.py --fetch
tools/host-env.sh python3 ports/srvros/wayland/fonts.py --fetch
tools/host-env.sh python3 tools/wayland_smoke.py
```

The optional `--scanner PATH` selects a local scanner. Omit `--fetch` to
require the five exact files in `build/wayland/archives/`. The smoke
command requires the companion OS changes. It compiles the consuming
programs and runs them on a disposable exFAT disk. Guest commands include
`run /fat/bin/deskd --bundle /fat/apps/Weston.app` and
`run /fat/bin/deskd --bundle /fat/apps/Wayland.app` in separate sessions.
The short-stride refusal runs as `run /fat/bin/wlbridge /fat/bin/wlbad`.

## Client text libraries

[fonts.py](fonts.py) separately pins Debian original archives for FreeType
2.14.3+dfsg, Fontconfig 2.15.0, HarfBuzz 10.2.0 and Expat 2.8.3. Pass
`--gperf PATH` to select a host gperf (tested with 3.3). Without `--fetch`
all four archives must be present in `build/fonts/archives/`. The script
verifies each digest, generates Fontconfig tables with the target compiler
and host gperf, then stages headers, static libraries and license notices
under `build/fonts/`. This software is based in part on the work of the
FreeType Team.

* [ftmodule.h](fonts/ftmodule.h) selects TrueType, SFNT and software
  rasterization modules. The client uses unhinted grayscale outlines.
* [fontconfig.h](fonts/fontconfig.h) describes the x86_64 SDK and supplies
  the missing timeval comparison macro. The demo registers explicit files
  in an application configuration. The port links static [Expat](fonts/expat.h)
  with general entities disabled. System XML configuration, cache management
  and discovery of user fonts are outside the tested subset.
* The C++ wrapper builds HarfBuzz's combined source with the lean OpenType
  configuration, without AAT or legacy support. The client uses blob-backed
  faces and OpenType font functions. HarfBuzz and Fontconfig are built for
  single-threaded use here.
* The guest checks DejaVu Sans and DejaVu Sans Mono family selection, Latin
  ligatures, Arabic shaping and visible antialiased glyphs. Weston and the
  bridge do not link the text libraries.

## Qt client checks

The build also stages generated xdg-shell, cursor-shape and tablet protocol
descriptors in `build/wayland/protocol/` for the host compiler. Cursor-shape
references tablet-tool metadata. The bridge exposes pointer shapes only,
keeps the native arrow and advertises no tablet device. Its seat supports
version 2 names and version 1 clients. See the [Qt Base port](../qtbase/PORT.md)
for the independent host interaction and target compilation tests.

## Compatibility contract

* [srvros.patch](srvros.patch) limits descriptor batches to four. Only
  inherited, connected Unix streams are supported. The server embedding
  must implement `srvros_private_peer` for its own previously created pair.
  This callback cannot authenticate independent system peers. The named
  socket lock path fails closed without flock.
* Display termination uses a nonblocking pipe because the event loop
  duplicates its input descriptor and the SDK refuses eventfd duplication.
  File descriptor dispatch uses the SDK's level-triggered epoll adapter.
  Signal and timer sources return ENOTSUP. Wire debug printing is disabled.
  Missing request handlers report protocol errors.
* The supported pixel formats have four bytes per pixel. The patched shm
  handler validates the row size and caps each pool at 16 MiB. Its shared
  view is read-only. SrvrOS validates the mapped extent and disallows
  shrinking a mapped file. This substitutes for the upstream SIGBUS guard
  on this SDK only. Pool growth and arbitrary additional formats are
  outside the tested contract.
* The static libxkbcommon build uses Bison for the upstream keymap parser
  and [xkb-config.h](xkb-config.h) for the SDK feature subset. Clients
  compile a complete text keymap from the Wayland descriptor and apply
  modifier masks. The static library also includes the Compose parser,
  table and state API. The generated `xkbcommon/srvros-compose.h` embeds
  the UTF-8 table from `test/data/locale/en_US.UTF-8/Compose` in the
  same verified archive. Only clients calling `srvros_compose_table`
  link those bytes. The staged upstream license covers the test data.
  The build omits X11 and the layout registry.
  No system rules database is installed. Run `run /fat/bin/wlkeys` in the
  test guest to check the map, masks and logical key transitions.
* The sample uses Weston's original `clients/simple-shm.c` and
  `shared/os-compatibility.c`. The build provides the single Linux key
  constant used by its keyboard handler, maps a legacy epoll fallback to
  epoll_create1 and uses the mkostemp path. The guest sends Escape to the
  upstream keyboard handler. No Weston compositor or Linux userspace is installed.

The guest check requires a rejected short stride, visible changing pixels,
a resized window, a native Text window, clean process exits and no leftover
pool files. General Wayland conformance, multi-client isolation, hardware
performance and toolkit support remain unverified.
