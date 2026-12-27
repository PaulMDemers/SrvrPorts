#!/usr/bin/env python3
"""Stage ATK and GdkPixbuf with built-in PNG and GIF support for the SrvrOS SDK."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

PORT = Path(__file__).resolve().parent
sys.path.insert(0, str(PORT.parent / 'wayland'))
from build import CC, ROOT, ZIG, archives
from browser_glib_iconv import build_env, digest
from browser_storage import StorageGuard
from fonts import library

OUT = ROOT / 'build/atk-gdkpixbuf'
ATK = 'at-spi2-core-2.58.9'
PIXBUF = 'gdk-pixbuf-2.44.8'
PNG = 'libpng-1.6.59'
SOURCES = {
    ATK: ('https://download.gnome.org/sources/at-spi2-core/2.58/at-spi2-core-2.58.9.tar.xz',
          'c8eacbe2640038178f2c2cd7abef2c23c7a4777909119f9d815c7151b39fb82a'),
    PIXBUF: ('https://download.gnome.org/sources/gdk-pixbuf/2.44/gdk-pixbuf-2.44.8.tar.xz',
             '919f529512961a12e81cd4b4b466a48c3933469e7f9a310c6513cd4fb252ba3c'),
    PNG: ('https://deb.debian.org/debian/pool/main/libp/libpng1.6/libpng1.6_1.6.59.orig.tar.gz',
          '2540302a1844ad2b2b501977abecfa850f265f97b78f065a712ab4074a89f5b5'),
}


def hashes(prefix):
    return {str(f.relative_to(prefix)): digest(f) for f in sorted(prefix.rglob('*')) if f.is_file()}


def libpng(src, prefix):
    # Upstream's portable configuration and the zlib already staged by GLib.
    shutil.copyfile(src / 'scripts/pnglibconf.h.prebuilt', src / 'pnglibconf.h')
    units = sorted(path for path in src.glob('png*.c') if path.name != 'pngtest.c')
    library(prefix / 'lib', 'png16', units, f'-I{prefix}/include')
    for name in ('png.h', 'pngconf.h', 'pnglibconf.h'):
        shutil.copyfile(src / name, prefix / 'include' / name)
    (prefix / 'lib/pkgconfig/libpng.pc').write_text(f'''prefix=${{pcfiledir}}/../..
libdir=${{prefix}}/lib
includedir=${{prefix}}/include
Name: libpng
Description: PNG image codec
Version: {PNG.split('-')[1]}
Libs: -L${{libdir}} -lpng16
Requires.private: zlib
Cflags: -I${{includedir}}
''')


def build(work, sources, jobs):
    base = (ROOT / 'build/pango/prefix').resolve(strict=True)
    prefix = work / 'prefix'
    shutil.copytree(base, prefix)
    if hashes(prefix) != json.loads((base.parent / 'prefix.json').read_text())['files_sha256']:
        raise ValueError('Pango prefix changed, rebuild ports/srvros/pango/configure.py')

    env = build_env()
    generator = (ROOT / 'build/glib/prefix').resolve().parent / 'glib-build/gobject'
    env['PATH'] = str(generator) + os.pathsep + env['PATH']
    for tool in ('glib-mkenums', 'glib-genmarshal'):
        if not shutil.which(tool, path=env['PATH']):
            raise SystemExit(f'expected {tool} from tools/gtk_glib.py or the host GLib package')
    for name, path in sources.items():
        with tarfile.open(path) as archive:
            archive.extractall(work, filter='data')
        src = work / name
        notice = 'LICENSE' if name == PNG else 'COPYING'
        shutil.copyfile(src / notice, prefix / 'share/licenses' / name)
        if name != PNG:
            patch = PORT / (name.rsplit('-', 1)[0] + '.patch')
            subprocess.run(['patch', '--batch', '-F0', '-p1', '-i', patch],
                           cwd=src, check=True, timeout=15)
    libpng(work / PNG, prefix)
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
c_args = ['-ffunction-sections', '-fdata-sections']
''')
    for name, target, options in [
        (ATK, 'atk/libatk-1.0.a', ['-Datk_only=true', '-Duse_systemd=false', '-Dgtk2_atk_adaptor=false']),
        (PIXBUF, 'gdk-pixbuf/libgdk_pixbuf-2.0.a',
         ['-Dtests=false', '-Dinstalled_tests=false', '-Dman=false', '-Dgio_sniffing=false',
          '-Dpng=enabled', '-Dgif=enabled', '-Dbuiltin_loaders=png,gif']),
    ]:
        obj = work / (name + '-build')
        subprocess.run(['meson', 'setup', obj, work / name, '--cross-file', cross, '--prefix', prefix,
                        '--libdir', 'lib', '--default-library', 'static', '--wrap-mode', 'nofallback',
                        '-Dbuildtype=release', '-Dpkgconfig.relocatable=true', '-Dauto_features=disabled',
                        *options], env=env, check=True, timeout=240)
        subprocess.run(['ninja', '-C', obj, '-j', str(jobs), target], env=env, check=True, timeout=600)
        subprocess.run(['meson', 'install', '-C', obj, '--no-rebuild', '--tags', 'devel'],
                       env=env, check=True, timeout=60)
    return prefix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing pinned archives')
    parser.add_argument('--jobs', type=int, default=3)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    for tool in ('meson', 'ninja', 'pkg-config', 'patch'):
        if not shutil.which(tool):
            parser.error(f'{tool} is required')
    OUT.mkdir(parents=True, exist_ok=True)
    StorageGuard(OUT).preflight()
    current = OUT / 'prefix'
    if current.exists() and not current.is_symlink():
        parser.error(f'refusing to replace {current}')
    sources = archives(args.fetch, SOURCES, OUT / 'archives')
    work = Path(tempfile.mkdtemp(prefix='run-', dir=OUT))
    print(f'ATK and GdkPixbuf build: {work}', flush=True)
    prefix = build(work, sources, args.jobs)
    manifest = {'sources': SOURCES, 'files_sha256': hashes(prefix),
                'patches_sha256': {f.name: digest(f) for f in sorted(PORT.glob('*.patch'))}}
    (work / 'prefix.json').write_text(json.dumps(manifest, indent=2) + '\n')
    link = work / 'current'
    link.symlink_to(prefix)
    link.replace(current)
    print(f'SrvrOS ATK and GdkPixbuf prefix: {current} -> {prefix}')


if __name__ == '__main__':
    main()
