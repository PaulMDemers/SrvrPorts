# Pango for the SrvrOS Wayland client

This opt-in port stages static Pango, PangoFT2 and PangoCairo with FriBidi,
HarfBuzz and the [Cairo prefix](../cairo/PORT.md). It targets the x86_64
SrvrOS SDK. It does not change the regular desktop or SDK.

## Inputs and adaptations

[configure.py](configure.py) checks SHA-256 before extraction, including
when using cached files. The inputs are the following release archives.

| Source | SHA-256 |
| --- | --- |
| [Pango 1.56.4](https://download.gnome.org/sources/pango/1.56/pango-1.56.4.tar.xz) | `17065e2fcc5f5a5bdbffc884c956bfc7c451a96e8c4fb2f8ad837c6413cb5a01` |
| [FriBidi 1.0.16](https://github.com/fribidi/fribidi/releases/download/v1.0.16/fribidi-1.0.16.tar.xz) | `1b1cde5b235d40479e91be2f0e88a309e3214c8ab470ec8a2744d82a5a9ea05c` |
| [HarfBuzz 10.2.0](../wayland/fonts.py) from the existing font cache | `620e3468faec2ea8685d32c46a58469b850ef63040b3565cde05959825b48227` |

The [Meson patch](c-only.patch) removes Pango's unconditional C++ compiler
requirement in the private build tree. Only the Windows DirectWrite backend
and an upstream test need C++. The port builds the Fontconfig and Cairo
backends with the SDK C driver. Meson uses the host C compiler for
FriBidi's Unicode data generators, and the host `glib-mkenums` from
the GLib build or PATH for Pango's GObject types.

Pango requires OpenType metrics, variation, color and caret interfaces that
the original demo omits. Build HarfBuzz again with the SDK C++ driver,
FreeType and pthread support. The port keeps this second copy in the Pango
prefix. Avoid combining it with the smaller Wayland HarfBuzz archive.
Apple Advanced Typography and legacy HarfBuzz APIs remain disabled.

## Build and test

First follow the [Cairo build instructions](../cairo/PORT.md) in a
matched SrvrOS checkout. From the SrvrOS root run the following commands.

```sh
tools/host-env.sh python3 ports/srvros/pango/configure.py --fetch
tools/host-env.sh python3 tools/wayland_smoke.py --pango --kernel build/kernel/srvros.elf
tools/host-env.sh python3 tools/gtk3_smoke.py --target-pango build/pango/prefix
```

Omit `--fetch` for an offline build with `build/pango/archives` and
`build/fonts/archives` populated. The builder verifies a private copy
of the Cairo prefix before staging the new libraries. Each invocation uses
a fresh `build/pango/run-*/` directory. Keep the run referenced by
`build/pango/prefix`, including its manifest, Meson logs and licenses.
For target flags, isolate pkg-config to the prefix's `lib/pkgconfig`
directory and request `--static` with `pangocairo` and `pangofc`.

The Q35 smoke boots a disposable disk and launches
`run /fat/bin/deskd --bundle /fat/apps/Wayland.app`. The guest checks
bidirectional runs, character positions, glyph coverage and line wrapping.
Host pixel checks cover both scripts across day, night, title editing and
resize. The separate GTK check needs Linux GTK 3 development headers.

This milestone uses trusted bundled DejaVu fonts. System font discovery,
general fallback coverage, Thai dictionary breaks, Xft, introspection,
Pango utilities and the upstream test suite remain outside this build.
Keep all notices in `share/licenses` with the staged libraries.
