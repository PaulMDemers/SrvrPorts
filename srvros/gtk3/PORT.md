# GTK 3 on SrvrOS Wayland

This opt-in port builds static GDK and GTK libraries for the x86_64
SrvrOS SDK. Only the Wayland backend is enabled. The Hello GTK sample
uses Cairo, a bundled DejaVu face, the built-in Adwaita theme and GTK's
simple input context.

## Build

Start with the matching SrvrOS checkout. Follow the [Wayland](../wayland/PORT.md)
and [ATK and GdkPixbuf](../atk-gdkpixbuf/PORT.md) guides. Keep the
Wayland and GLib archive caches as well as the staged libraries.
The host needs Meson, Ninja, pkg-config, patch, wayland-scanner,
glib-mkenums, glib-genmarshal, glib-compile-resources, glib-compile-schemas and
gdbus-codegen on PATH. Ubuntu 26.04 supplies the resource compiler
and code generators in libgio-2.0-dev-bin.

From the SrvrOS root, with the SDK, desktop programs and ISO stage ready,
run the following commands.

```sh
tools/host-env.sh python3 ports/srvros/gtk3/configure.py --fetch
tools/host-env.sh python3 tools/wayland_smoke.py --gtk --kernel build/kernel/srvros.elf
```

Omit `--fetch` when the caches are populated. The builder verifies the
copied dependency tree, then prepares a fresh `build/gtk3/run-*/prefix`.
Keep the run selected by `build/gtk3/prefix`, its manifest and licenses.
For static consumers, isolate pkg-config to the prefix's `lib/pkgconfig`
directory and request `--static` with `gtk+-wayland-3.0`. Meson uses
guest paths for GTK's compiled defaults. The builder copies the selected
files from its install plan into the prefix without installing to /usr.

## Inputs and adaptations

[configure.py](configure.py) checks the SHA-256 of all release archives
before extraction, including cached files.

| Source | SHA-256 |
| --- | --- |
| [GTK 3.24.52](https://deb.debian.org/debian/pool/main/g/gtk+3.0/gtk+3.0_3.24.52.orig.tar.xz) | `80931fa472a77b9a164f6740e3c0b444fac6770054632d35a7ff9d679e5e7b9f` |
| [libepoxy 1.5.10](https://deb.debian.org/debian/pool/main/libe/libepoxy/libepoxy_1.5.10.orig.tar.gz) | `a7ced37f4102b745ac86d6a70a9da399cc139ff168ba6b8002b4d8d43c900c15` |
| [libglvnd 1.7.0](https://deb.debian.org/debian/pool/main/libg/libglvnd/libglvnd_1.7.0.orig.tar.gz) | `073e7292788d4d3eeb45ea6c7bdcce9bfdb3b3eef8d7dbd47f2f30dce046ef98` |

- The [Wayland recipe](../wayland/build.py) supplies pins for Wayland
  1.23.1 and wayland-protocols 1.43. Build the cursor and EGL window
  helpers against the staged client. The [cursor patch](wayland.patch)
  allocates one fixed pool for all built-in cursors, including aliases.
  External cursor themes and growing cursor pools are unsupported.
  Use the matching GLib 2.90.1 archive
  for the source header `gobjectnotifyqueue.c` used by GTK child properties.
- GTK references Cairo PDF and PostScript surfaces. Rebuild the pinned
  [Cairo 1.18.4](../cairo/PORT.md) with zlib in this private prefix. The
  [Cairo patch](cairo.patch) formats PostScript timestamps with localtime_r
  and strftime on the SDK and omits the standalone script interpreter.
- Only the Khronos platform headers come from libglvnd. The
  [libepoxy patch](libepoxy.patch) reports an unopened library as absent
  for a query when the SDK lacks RTLD_NOLOAD. The sample disables GL.
- The [GTK patch](gtk.patch) creates anonymous pool files inside the
  bridge's private runtime directory, supplies evdev button constants
  and splits window button layouts while preserving empty fields.
  Before the first compositor keymap event, GDK loads the same complete
  US keymap as the bridge from the matched OS checkout. Both paths
  avoid X11 include directories. GTK's math fallbacks handle rint and
  fmin. GLib supplies the square root of two constant.
- The host compiles GTK's settings schemas and embeds the GTK and GDK
  resource bundles in the libraries. Hello GTK points GSettings at
  its bundled schema directory and uses the memory backend.

## Desktop file selection

The [dialog patch](dialog.patch) connects GtkFileChooserNative and
gtk_dialog_run on an unshown GtkFileChooserDialog to the SrvrOS SDK.
The chooser keeps its normal GFile result and affirmative response ID.
Native requests are deferred until GTK has installed its response handler.
The desktop call itself is synchronous. GtkFileChooserNative constructs
the fallback widget only when needed and replays the folder and name.
The matched SDK supports Open with multiple local files, Select Folder
for one existing directory, and named GtkFileFilter pattern groups.
The chooser returns GFiles in listing order and retains the selected
filter. GtkFileFilter groups may combine basename patterns with MIME
types such as `image/jpeg` or `text/*`. The SDK matches MIME rules by
extension. Patterns support bracket sets, ranges, negation and escapes.
Unknown MIME types, callback rules, previews, extra widgets, GTK-managed
overwrite confirmation and requests without the bridge keep the GTK path. The editor handles overwrite confirmation itself.

Run `tools/host-env.sh python3 tools/wayland_smoke.py --gtk-editor --windows --kernel build/kernel/srvros.elf`
from the matched OS tree to exercise the native chooser through the editor.
The full GTK fallback browser is outside the guest checks.

Both native entry points use version 3 of the matched selection SDK.
After acceptance, `g_object_get_data(G_OBJECT(chooser), SRV_DOCUMENT_SELECTION_KEY)`
returns a borrowed `struct srv_document_selection` with one snapshot
per returned path. Copy the result before reuse or destruction. The GTK
editor takes ownership, verifies the file descriptor on Open and uses
guarded publication on Save As. GTK fallback dialogs supply no snapshot.

## Guest scope

Launch `run /fat/bin/deskd --bundle /fat/apps/HelloGtk.app` on the
disposable smoke disk. The bridge supplies the inherited Wayland socket.
The GTK client uses an entry, a button and a label. Type a name and press
Enter or click **Say hello**. Close with Super+W.

The build targets the software-rendered sample. External display sockets,
GPU drivers, X11, AT-SPI, dynamic input modules, print services and the
full upstream GTK test suite are outside this milestone. The GdkPixbuf
prefix supplies PNG and GIF decoding after rebuilding both ports. Preserve the notices under `share/licenses`.
