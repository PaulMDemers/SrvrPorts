#!/usr/bin/env python3
"""Cross-build a static GTK 3 Wayland client with the SrvrOS SDK."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

PORT = Path(__file__).resolve().parent
sys.path.insert(0, str(PORT.parent / 'wayland'))
from build import CC, PROTOCOLS, ROOT, SOURCES as WL_SOURCES, WAYLAND, XKB, ZIG, archives
from browser_glib_iconv import GLIB, PINS, build_env, digest
from browser_storage import StorageGuard
from fonts import library

OUT = ROOT / 'build/gtk3'
CAIRO = 'cairo-1.18.4'
GTK = 'gtk-3.24.52'
EPOXY = 'libepoxy-1.5.10'
GLVND = 'libglvnd-1.7.0'
CAIRO_SOURCE = {CAIRO: ('https://cairographics.org/releases/cairo-1.18.4.tar.xz',
                     '445ed8208a6e4823de1226a74ca319d3600e83f6369f99b14265006599c32ccb')}
SOURCES = {
    GTK: ('https://deb.debian.org/debian/pool/main/g/gtk+3.0/gtk+3.0_3.24.52.orig.tar.xz',
          '80931fa472a77b9a164f6740e3c0b444fac6770054632d35a7ff9d679e5e7b9f'),
    EPOXY: ('https://deb.debian.org/debian/pool/main/libe/libepoxy/libepoxy_1.5.10.orig.tar.gz',
            'a7ced37f4102b745ac86d6a70a9da399cc139ff168ba6b8002b4d8d43c900c15'),
    GLVND: ('https://deb.debian.org/debian/pool/main/libg/libglvnd/libglvnd_1.7.0.orig.tar.gz',
            '073e7292788d4d3eeb45ea6c7bdcce9bfdb3b3eef8d7dbd47f2f30dce046ef98'),
}


def hashes(prefix):
    return {str(f.relative_to(prefix)): digest(f) for f in sorted(prefix.rglob('*')) if f.is_file()}


def wayland(work, prefix):
    source = work / WAYLAND
    base = ROOT / 'build/wayland'
    lib, inc = prefix / 'lib', prefix / 'include'
    for name in ('wayland-client', 'xkbcommon'):
        shutil.copyfile(base / f'lib/lib{name}.a', lib / f'lib{name}.a')
    for path in (base / 'include').glob('wayland-*.h'):
        shutil.copyfile(path, inc / path.name)
    shutil.copytree(base / 'include/xkbcommon', inc / 'xkbcommon')
    for name in (WAYLAND, PROTOCOLS, XKB):
        shutil.copyfile(base / 'lib' / ('LICENSE-' + name), prefix / 'share/licenses' / name)
    (source / 'config.h').touch()
    for name, files in [('cursor', ['wayland-cursor', 'os-compatibility', 'xcursor']),
                        ('egl', ['wayland-egl'])]:
        folder = source / name
        library(lib, 'wayland-' + name, [folder / (unit + '.c') for unit in files],
                f'-I{inc}', f'-I{source}')
        for path in folder.glob('wayland-*.h'):
            shutil.copyfile(path, inc / path.name)
    for name, package, requires in [('wayland-client', WAYLAND, 'libffi'),
                                    ('wayland-cursor', WAYLAND, 'wayland-client'),
                                    ('wayland-egl', WAYLAND, 'wayland-client'),
                                    ('xkbcommon', XKB, '')]:
        (lib / f'pkgconfig/{name}.pc').write_text(f'''prefix=${{pcfiledir}}/../..
Name: {name}
Description: {name} for SrvrOS
Version: {package.rsplit('-', 1)[1]}
Requires.private: {requires}
Libs: -L${{prefix}}/lib -l{name}
Cflags: -I${{prefix}}/include
''')
    (lib / 'pkgconfig/wayland-protocols.pc').write_text(f'''pkgdatadir={work / PROTOCOLS}
Name: wayland-protocols
Description: Wayland protocol XML for the build
Version: {PROTOCOLS.rsplit('-', 1)[1]}
''')


def install_gtk(obj, prefix, target=Path('/usr')):
    # Stage only the two libraries, their generated and public headers and pc files.
    # Upstream's devel install also requires unrelated helper programs and GAIL.
    plan = json.loads((obj / 'meson-info/intro-installed.json').read_text())
    packages = ('gtk+-3.0', 'gtk+-wayland-3.0', 'gdk-3.0', 'gdk-wayland-3.0')
    for source, destination in plan.items():
        if not Path(destination).is_relative_to(target):
            continue
        rel = Path(destination).relative_to(target)
        path = prefix / rel
        if rel.parent == Path('lib/pkgconfig') and rel.stem in packages:
            text = Path(source).read_text()
            text = text.replace(f'prefix={target}\n', 'prefix=${pcfiledir}/../..\n')
            path.write_text('\n'.join(line.rstrip() for line in text.splitlines()) + '\n')
        elif (rel.parts[:2] == ('include', 'gtk-3.0') or
              str(rel) in ('lib/libgtk-3.a', 'lib/libgdk-3.a')):
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, path)
    for package in packages:
        if not (prefix / f'lib/pkgconfig/{package}.pc').is_file():
            raise ValueError(f'missing GTK metadata for {package}')


def build(work, sources, jobs):
    prefix = work / 'prefix'
    base = (ROOT / 'build/atk-gdkpixbuf/prefix').resolve(strict=True)
    shutil.copytree(base, prefix)
    if hashes(prefix) != json.loads((base.parent / 'prefix.json').read_text())['files_sha256']:
        raise ValueError('rebuild the ATK and GdkPixbuf prefix first')

    inc = prefix / 'include'
    licenses = prefix / 'share/licenses'
    for name, path in sources.items():
        with tarfile.open(path) as archive:
            if name == GLIB:
                # GTK includes this GLib source header for child properties.
                queue = 'gobject/gobjectnotifyqueue.c'
                (inc / 'glib-2.0' / queue).write_bytes(archive.extractfile(f'{GLIB}/{queue}').read())
            else:
                archive.extractall(work, filter='data')
    for name in (CAIRO, EPOXY, GTK, WAYLAND):
        shutil.copyfile(work / name / 'COPYING', licenses / name)
        patch = PORT / (name.split('-')[0] + '.patch')
        subprocess.run(['patch', '--batch', '-p1', '-F0', '-i', patch],
                       cwd=work / name, check=True, timeout=20)
    subprocess.run(['patch', '--batch', '-p1', '-F0', '-i', PORT / 'dialog.patch'],
                   cwd=work / GTK, check=True, timeout=20)
    # Only the two Khronos platform headers are needed from libglvnd.
    for header in ('EGL/eglplatform.h', 'KHR/khrplatform.h'):
        (inc / header).parent.mkdir(exist_ok=True)
        shutil.copyfile(work / GLVND / 'include' / header, inc / header)
        shutil.copyfile(inc / header, licenses / Path(header).name)
    # GDK needs a local fallback until the compositor sends its keymap.
    for name in ('us-keymap.h', 'us-keys.inc'):
        shutil.copyfile(ROOT / 'userspace/wayland' / name, work / GTK / 'gdk/wayland' / name)
    wayland(work, prefix)

    env = build_env()
    cross = work / 'sdk.ini'
    cross.write_text(f'''[binaries]
c = {str(CC)!r}
ar = [{str(ZIG)!r}, 'ar']
pkg-config = {shutil.which('pkg-config')!r}
[host_machine]
system = 'srvros'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
[properties]
needs_exe_wrapper = true
pkg_config_libdir = [{str(prefix / 'lib/pkgconfig')!r}]
[built-in options]
c_args = ['-ffunction-sections', '-fdata-sections', '-g0', '-DEGL_NO_PLATFORM_SPECIFIC_TYPES', '-I{inc}']
''')

    def compile_library(name, dest, options, targets):
        obj = work / (name + '-build')
        subprocess.run(['meson', 'setup', obj, work / name, '--cross-file', cross, '--prefix', dest,
                        '--libdir', 'lib', '--default-library', 'static', '--wrap-mode', 'nofallback',
                        '-Dbuildtype=minsize', *options],
                       env=env, check=True, timeout=300)
        subprocess.run(['ninja', '-C', obj, '-j', str(jobs), *targets],
                       env=env, check=True, timeout=2400)
        return obj

    # GTK references the Cairo PDF and PostScript surfaces even for a
    # screen-only application. Enable those in this private prefix only.
    compile_library(CAIRO, prefix, [
        '-Dpkgconfig.relocatable=true', '-Dauto_features=disabled', '-Dfreetype=enabled',
        '-Dfontconfig=enabled', '-Dglib=enabled', '-Dzlib=enabled',
        '-Dc_args=-ffunction-sections -fdata-sections -Dalloca=__builtin_alloca',
    ], ['install'])
    compile_library(EPOXY, prefix, [
        '-Dpkgconfig.relocatable=true', '-Dtests=false', '-Dglx=no', '-Dx11=false', '-Degl=yes',
    ], ['install'])
    # Use guest paths in GTK's compiled defaults. Do not install into host /usr.
    obj = compile_library(GTK, '/usr', [
        '-Dx11_backend=false', '-Dquartz_backend=false', '-Dwin32_backend=false',
        '-Dwayland_backend=true', '-Dprint_backends=file', '-Dcolord=no',
        '-Dintrospection=false', '-Dtests=false', '-Dexamples=false', '-Ddemos=false', '-Dbuiltin_immodules=none',
    ], ['gdk/libgdk-3.a', 'gtk/libgtk-3.a'])
    return obj


def stage(work, obj):
    prefix = work / 'prefix'
    install_gtk(obj, prefix)
    schemas = prefix / 'share/glib-2.0/schemas'
    schemas.mkdir(parents=True, exist_ok=True)
    subprocess.run(['glib-compile-schemas', '--strict', '--targetdir', schemas,
                    work / GTK / 'gtk'], check=True, timeout=30)
    if not (schemas / 'gschemas.compiled').is_file():
        raise ValueError('missing GTK settings schemas')
    (prefix / 'lib/pkgconfig/wayland-protocols.pc').unlink(missing_ok=True)
    current = OUT / 'prefix'
    protocols = {name: WL_SOURCES[name] for name in (WAYLAND, PROTOCOLS)}
    manifest = {'sources': {**SOURCES, **protocols, **CAIRO_SOURCE, GLIB: PINS[GLIB]},
                'files_sha256': hashes(prefix),
                'patches_sha256': {f.name: digest(f) for f in sorted(PORT.glob('*.patch'))}}
    (work / 'prefix.json').write_text(json.dumps(manifest, indent=2) + '\n')
    link = work / 'current'
    link.symlink_to(prefix)
    link.replace(current)
    print(f'SrvrOS GTK 3 prefix: {current} -> {prefix}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing pinned archives')
    parser.add_argument('--jobs', type=int, default=3)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    for tool in ('meson', 'ninja', 'pkg-config', 'patch', 'wayland-scanner', 'glib-mkenums',
                 'glib-genmarshal', 'glib-compile-resources', 'glib-compile-schemas', 'gdbus-codegen'):
        if not shutil.which(tool):
            parser.error(f'{tool} is required')
    OUT.mkdir(parents=True, exist_ok=True)
    StorageGuard(OUT).preflight()
    current = OUT / 'prefix'
    if current.exists() and not current.is_symlink():
        parser.error(f'refusing to replace {current}')
    protocols = {name: WL_SOURCES[name] for name in (WAYLAND, PROTOCOLS)}
    sources = archives(args.fetch, SOURCES, OUT / 'archives')
    sources.update(archives(args.fetch, protocols, ROOT / 'build/wayland/archives'))
    sources.update(archives(args.fetch, {GLIB: PINS[GLIB]}, ROOT / 'build/glib/archives'))
    sources.update(archives(args.fetch, CAIRO_SOURCE, ROOT / 'build/cairo/archives'))
    work = Path(tempfile.mkdtemp(prefix='run-', dir=OUT))
    print(f'GTK 3 build: {work}', flush=True)
    stage(work, build(work, sources, args.jobs))


if __name__ == '__main__':
    main()
