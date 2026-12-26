#!/usr/bin/env python3
"""Stage static Pango, PangoFT2 and PangoCairo for x86_64 SrvrOS."""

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
from fonts import HB, SOURCES as FONT_SOURCES, library

OUT = ROOT / 'build/pango'
FRIBIDI = 'fribidi-1.0.16'
PANGO = 'pango-1.56.4'
SOURCES = {
    FRIBIDI: ('https://github.com/fribidi/fribidi/releases/download/v1.0.16/fribidi-1.0.16.tar.xz',
              '1b1cde5b235d40479e91be2f0e88a309e3214c8ab470ec8a2744d82a5a9ea05c'),
    PANGO: ('https://download.gnome.org/sources/pango/1.56/pango-1.56.4.tar.xz',
            '17065e2fcc5f5a5bdbffc884c956bfc7c451a96e8c4fb2f8ad837c6413cb5a01'),
}


def hashes(prefix):
    return {str(f.relative_to(prefix)): digest(f) for f in sorted(prefix.rglob('*')) if f.is_file()}


def harfbuzz(src, prefix):
    # The demo's HB_LEAN build omits metrics, variation and caret APIs used
    # by Pango. Keep this archive and its headers local to the Pango prefix.
    library(prefix / 'lib', 'harfbuzz', [src / 'src/harfbuzz.cc'], f'-I{prefix}/include',
            '-DHAVE_PTHREAD', '-DHB_NO_AAT', '-DHB_NO_LEGACY', '-DHAVE_FREETYPE', '-DNDEBUG')
    include = prefix / 'include/harfbuzz'
    include.mkdir()
    for header in (src / 'src').glob('hb*.h'):
        shutil.copyfile(header, include / header.name)
    (prefix / 'lib/pkgconfig/harfbuzz.pc').write_text(f'''prefix=${{pcfiledir}}/../..
libdir=${{prefix}}/lib
includedir=${{prefix}}/include
Name: HarfBuzz
Description: SrvrOS OpenType shaping with FreeType
Version: {HB.split('-')[1]}
Libs: -L${{libdir}} -lharfbuzz
Requires.private: freetype2
Cflags: -I${{includedir}}/harfbuzz
''')


def build(work, sources, jobs):
    cairo = (ROOT / 'build/cairo/prefix').resolve(strict=True)
    prefix = work / 'prefix'
    shutil.copytree(cairo, prefix)
    if hashes(prefix) != json.loads((cairo.parent / 'prefix.json').read_text())['files_sha256']:
        raise ValueError('Cairo prefix changed, rebuild ports/srvros/cairo/configure.py')
    env = build_env()
    # Prefer the host generator produced by the pinned GLib build.
    generator = (ROOT / 'build/glib/prefix').resolve().parent / 'glib-build/gobject'
    env['PATH'] = str(generator) + os.pathsep + env['PATH']
    if not shutil.which('glib-mkenums', path=env['PATH']):
        raise SystemExit('expected glib-mkenums from tools/gtk_glib.py or the host GLib package')
    for name, path in sources.items():
        with tarfile.open(path) as archive:
            archive.extractall(work, filter='data')
        shutil.copyfile(work / name / 'COPYING', prefix / 'share/licenses' / name)
    subprocess.run(['patch', '--batch', '-F0', '-p1', '-i', PORT / 'c-only.patch'],
                   cwd=work / PANGO, check=True, timeout=15)
    harfbuzz(work / HB, prefix)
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
    for name, options in [
        (FRIBIDI, ['-Ddocs=false', '-Dbin=false', '-Dtests=false']),
        (PANGO, ['-Dauto_features=disabled', '-Dfontconfig=enabled', '-Dfreetype=enabled',
                 '-Dcairo=enabled', '-Dbuild-testsuite=false', '-Dbuild-examples=false']),
    ]:
        obj = work / (name + '-build')
        subprocess.run(['meson', 'setup', obj, work / name, '--cross-file', cross, '--prefix', prefix,
                        '--libdir', 'lib', '--default-library', 'static', '--wrap-mode', 'nofallback',
                        '-Dbuildtype=release', '-Dpkgconfig.relocatable=true', *options],
                       env=env, check=True, timeout=240)
        # Exclude pango-view and other tools intended to run on the target.
        targets = ['pango/libpango-1.0.a', 'pango/libpangoft2-1.0.a', 'pango/libpangocairo-1.0.a']
        subprocess.run(['ninja', '-C', obj, '-j', str(jobs), *(targets if name == PANGO else ['install'])],
                       env=env, check=True, timeout=600)
        if name == PANGO:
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
    sources.update(archives(args.fetch, {HB: FONT_SOURCES[HB]}, ROOT / 'build/fonts/archives'))
    work = Path(tempfile.mkdtemp(prefix='run-', dir=OUT))
    print(f'Pango build: {work}', flush=True)
    prefix = build(work, sources, args.jobs)
    manifest = {'sources': {**SOURCES, HB: FONT_SOURCES[HB]}, 'files_sha256': hashes(prefix),
                'patch_sha256': digest(PORT / 'c-only.patch')}
    (work / 'prefix.json').write_text(json.dumps(manifest, indent=2) + '\n')
    link = work / 'current'
    link.symlink_to(prefix)
    link.replace(current)
    print(f'SrvrOS Pango prefix: {current} -> {prefix}')


if __name__ == '__main__':
    main()
