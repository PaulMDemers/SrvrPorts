#!/usr/bin/env python3
"""Build static Pixman and Cairo against the matched SrvrOS text and GLib ports."""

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
from build import CC, ROOT, ZIG, archives
from browser_glib_iconv import build_env, digest
from browser_storage import StorageGuard
from fonts import FC, FT, EXPAT

OUT = ROOT / 'build/cairo'
PIXMAN = 'pixman-0.46.4'
CAIRO = 'cairo-1.18.4'
SOURCES = {
    PIXMAN: ('https://cairographics.org/releases/pixman-0.46.4.tar.gz',
             'd09c44ebc3bd5bee7021c79f922fe8fb2fb57f7320f55e97ff9914d2346a591c'),
    CAIRO: ('https://cairographics.org/releases/cairo-1.18.4.tar.xz',
            '445ed8208a6e4823de1226a74ca319d3600e83f6369f99b14265006599c32ccb'),
}


def stage_dependencies(prefix):
    glib = (ROOT / 'build/glib/prefix').resolve(strict=True)
    manifest = json.loads((glib.parent / 'prefix.json').read_text())
    shutil.copytree(glib, prefix)
    if {str(f.relative_to(prefix)): digest(f) for f in prefix.rglob('*') if f.is_file()} != manifest['files_sha256']:
        raise ValueError('GLib prefix changed, rebuild with tools/gtk_glib.py')

    fonts = ROOT / 'build/fonts'
    for name in ('freetype', 'fontconfig'):
        shutil.copytree(fonts / 'include' / name, prefix / 'include' / name)
    shutil.copyfile(fonts / 'include/ft2build.h', prefix / 'include/ft2build.h')
    for name in ('freetype', 'fontconfig', 'expat'):
        shutil.copyfile(fonts / f'lib/lib{name}.a', prefix / f'lib/lib{name}.a')
    for source in (FT, FC, EXPAT):
        shutil.copyfile(fonts / f'lib/LICENSE-{source}', prefix / 'share/licenses' / source)

    # FreeType reports the libtool version_info tuple in freetype2.pc.
    for name, version, libs in [('freetype2', '26.6.20', '-lfreetype'),
                                ('fontconfig', FC.split('-')[1], '-lfontconfig -lexpat -lfreetype')]:
        (prefix / f'lib/pkgconfig/{name}.pc').write_text(f'''prefix=${{pcfiledir}}/../..
includedir=${{prefix}}/include
libdir=${{prefix}}/lib

Name: {name}
Description: SrvrOS static {name}
Version: {version}
Libs: -L${{libdir}} {libs}
Cflags: -I${{includedir}}
''')


def build(work, sources, jobs):
    prefix = work / 'prefix'
    stage_dependencies(prefix)
    sdk = work / 'sdk.ini'
    sdk.write_text(f'''[binaries]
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
# Cairo's COLRv1 renderer uses alloca and this SDK has no alloca.h.
c_args = ['-ffunction-sections', '-fdata-sections', '-Dalloca=__builtin_alloca']
''')
    env = build_env()
    for name, options in [(PIXMAN, []), (CAIRO, ['-Dfreetype=enabled', '-Dfontconfig=enabled', '-Dglib=enabled'])]:
        with tarfile.open(sources[name]) as archive:
            archive.extractall(work, filter='data')
        src, obj = work / name, work / (name + '-build')
        subprocess.run(['meson', 'setup', obj, src, '--cross-file', sdk,
                        '--prefix', prefix, '--libdir', 'lib', '--default-library', 'static',
                        '--wrap-mode', 'nofallback', '-Dauto_features=disabled', '-Dbuildtype=release',
                        '-Dpkgconfig.relocatable=true', *options], env=env, check=True, timeout=240)
        subprocess.run(['ninja', '-C', obj, '-j', str(jobs), 'install'],
                       env=env, check=True, timeout=600)
        for notice in src.glob('COPYING*'):
            shutil.copyfile(notice, prefix / 'share/licenses' / f'{name}-{notice.name}')
    return prefix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing pinned archives')
    parser.add_argument('--jobs', type=int, default=3)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    for program in ('meson', 'ninja', 'pkg-config'):
        if not shutil.which(program):
            parser.error(f'{program} is required')
    OUT.mkdir(parents=True, exist_ok=True)
    StorageGuard(OUT).preflight()
    current = OUT / 'prefix'
    if current.exists() and not current.is_symlink():
        parser.error(f'refusing to replace {current}')
    sources = archives(args.fetch, SOURCES, OUT / 'archives')
    work = Path(tempfile.mkdtemp(prefix='run-', dir=OUT))
    print(f'Graphics build: {work}', flush=True)
    prefix = build(work, sources, args.jobs)
    hashes = {str(f.relative_to(prefix)): digest(f) for f in sorted(prefix.rglob('*')) if f.is_file()}
    (work / 'prefix.json').write_text(json.dumps({'sources': SOURCES, 'files_sha256': hashes}, indent=2) + '\n')
    link = work / 'current'
    link.symlink_to(prefix)
    link.replace(current)
    print(f'SrvrOS graphics prefix: {current} -> {prefix}')


if __name__ == '__main__':
    main()
