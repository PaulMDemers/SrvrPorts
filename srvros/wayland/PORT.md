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
Python 3.12+, Pillow, GNU make, Bison, patch, curl and a host `wayland-scanner`
(tested with 1.24.0 from `libwayland-bin`).

```sh
tools/host-env.sh make -j4 all srvros-sysroot
tools/host-env.sh python3 ports/srvros/wayland/build.py --fetch
tools/host-env.sh python3 tools/wayland_smoke.py
```

The optional `--scanner PATH` selects a local scanner. Omit `--fetch` to
require the five exact files in `build/wayland/archives/`. The smoke
command requires the companion OS changes. It compiles the consuming
programs and runs them on a disposable exFAT disk. Guest commands include
`run /fat/bin/deskd --bundle /fat/apps/Weston.app` and
`run /fat/bin/deskd --bundle /fat/apps/Wayland.app` in separate sessions.
The short-stride refusal runs as `run /fat/bin/wlbridge /fat/bin/wlbad`.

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
  modifier masks. The build omits X11, Compose and the layout registry.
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
