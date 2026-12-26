# Static Pixman and Cairo

This opt-in port builds x86_64 SrvrOS image surfaces for software rendering.
It leaves the system SDK, normal desktop and ISO unchanged. Use the paired
SrvrOS checkout with the [Wayland and font ports](../wayland/PORT.md)
and the native GLib prefix.

## Sources and target configuration

[configure.py](configure.py) verifies SHA-256 before extracting each archive.
The two inputs come from the upstream Cairo release server.

| Archive | SHA-256 |
| --- | --- |
| [Pixman 0.46.4](https://cairographics.org/releases/pixman-0.46.4.tar.gz) | `d09c44ebc3bd5bee7021c79f922fe8fb2fb57f7320f55e97ff9914d2346a591c` |
| [Cairo 1.18.4](https://cairographics.org/releases/cairo-1.18.4.tar.xz) | `445ed8208a6e4823de1226a74ca319d3600e83f6369f99b14265006599c32ccb` |

Meson uses the SrvrOS C driver, Zig archiver and an isolated target
pkg-config directory. Both projects use unmodified source trees. The cross
file maps `alloca` to the compiler builtin for Cairo's color glyph code.
Pixman uses portable C and pthread keys. Cairo enables FreeType, Fontconfig
and GObject explicitly. The recipe copies the native GLib prefix, verifies
its manifest and adds the existing FreeType, Fontconfig and Expat archives.
The FreeType pkg-config version is `26.6.20` from FreeType 2.14.3's
`builds/unix/configure.raw` libtool version. Update it with the font pin.

The prefix includes public headers, static libraries, relocatable pkg-config
files and notices in `share/licenses`. Keep the upstream notices and
corresponding sources with redistributable builds.

## Build and exercise

Start with the parent OS's normal build, Ubuntu Wayland prerequisites,
Meson, Ninja and pkg-config. From the SrvrOS root run the following in order.

```sh
tools/host-env.sh make -j3 all srvros-sysroot
tools/host-env.sh python3 ports/srvros/wayland/build.py --fetch
tools/host-env.sh python3 ports/srvros/wayland/fonts.py --fetch
tools/host-env.sh python3 tools/gtk_glib.py --fetch --test
tools/host-env.sh python3 ports/srvros/cairo/configure.py --fetch
tools/host-env.sh python3 tools/wayland_smoke.py --cairo
```

Drop `--fetch` to require cached inputs. The graphics cache is
`build/cairo/archives/`. Each build uses a new `build/cairo/run-*/` directory
and switches `build/cairo/prefix` to its staged prefix after installation.
Keep the active run, which also contains Meson logs and `prefix.json`.
Use `--jobs N` to change the default of three Ninja jobs.

The smoke test uses the staged flags for `cairo-gobject`, `cairo-ft` and
`pixman-1`. In a disposable Q35 guest it runs
`run /fat/bin/deskd --bundle /fat/apps/Wayland.app`. Check
`build/review/wayland/serial.log` for the boxed surface marker and inspect
`day.png`, `night.png` and `resized.png`. A separate GTK compatibility
check on Linux with GTK 3 development headers is
`tools/host-env.sh python3 tools/gtk3_smoke.py --target-cairo build/cairo/prefix`.

## Boundaries

The tested path uses padded RGB24 image surfaces, built-in compositing and
bundled monochrome TrueType outlines. PNG, PDF, SVG, PostScript, X11 and
GPU rendering are outside this configuration. Cairo emits upstream warnings
for a 16-bit-per-channel Pixman format and the unreachable default in its
COLRv1 operator mapping. Those paths are outside the guest test. This is
a trusted-asset development build. Native GTK widgets and physical display
testing remain separate work.
