#!/usr/bin/env python3
"""Stage static text libraries for the Wayland demo, outside the SrvrOS SDK."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

from build import CC, PORT, ROOT, ZIG, archives, run

OUT = ROOT / 'build/fonts'
POOL = 'https://deb.debian.org/debian/pool/main/'
FT = 'freetype-2.14.3'
FC = 'fontconfig-2.15.0'
HB = 'harfbuzz-10.2.0'
EXPAT = 'libexpat-R_2_8_3'
SOURCES = {
    FT: (POOL + 'f/freetype/freetype_2.14.3+dfsg.orig.tar.xz',
         'dc1bec263a6fffa436029efe6428f601d6b1a0b800837508ee3e49bbab8f1006'),
    FC: (POOL + 'f/fontconfig/fontconfig_2.15.0.orig.tar.xz',
         '63a0658d0e06e0fa886106452b58ef04f21f58202ea02a94c39de0d3335d7c0e'),
    HB: (POOL + 'h/harfbuzz/harfbuzz_10.2.0.orig.tar.xz',
         '620e3468faec2ea8685d32c46a58469b850ef63040b3565cde05959825b48227'),
    EXPAT: (POOL + 'e/expat/expat_2.8.3.orig.tar.gz',
            '533659a16e0184035a99fd8e783f1ad61a887a7bf8586a8681740b9d7ed42389'),
}


def configure_fontconfig(fc, gperf):
    shutil.copyfile(PORT / 'fonts/fontconfig.h', fc / 'config.h')
    run(sys.executable, 'src/makealias.py', 'src', 'src/fcalias.h', 'src/fcaliastail.h',
        'fontconfig/fontconfig.h', 'src/fcdeprecate.h', 'fontconfig/fcprivate.h', cwd=fc)
    run(sys.executable, 'src/makealias.py', 'src', 'src/fcftalias.h', 'src/fcftaliastail.h',
        'fontconfig/fcfreetype.h', cwd=fc)
    # Mirror src/meson.build using the target preprocessor and host gperf.
    source = subprocess.check_output([CC, '-I.', '-E', '-P', '-x', 'c', 'src/fcobjshash.gperf.h'],
                                     cwd=fc, text=True)
    source = re.sub(r'CUT_OUT_BEGIN.*?CUT_OUT_END', '', source, flags=re.S)
    lines = [re.sub(r' *, *', ',', line.strip()) for line in source.splitlines() if line.strip()]
    (fc / 'src/obj.gperf').write_text('\n'.join(lines) + '\n')
    run(gperf, '--pic', '-m', '100', 'src/obj.gperf', '--output-file', 'src/fcobjshash.h', cwd=fc)


def library(lib, name, units, *flags):
    objects = []
    for unit in units:
        obj = unit.with_suffix('.o')
        cxx = unit.suffix == '.cc'
        run(CC.with_name('cxx') if cxx else CC, '-std=c++17' if cxx else '-std=gnu11',
            '-Os', '-g0', '-ffunction-sections', '-fdata-sections', *flags, '-c', unit, '-o', obj)
        objects.append(obj)
    run(ZIG, 'ar', 'rcs', lib / f'lib{name}.a', *objects)


def build(work, sources, gperf):
    for path in sources.values():
        with tarfile.open(path) as tar:
            tar.extractall(work, filter='data')
    ft, fc, hb, expat = (work / d for d in (FT, FC, HB, EXPAT))
    xml = expat / 'expat/lib'
    lib, include = work / 'lib', work / 'include'
    lib.mkdir()
    include.mkdir()
    shutil.copyfile(PORT / 'fonts/ftmodule.h', ft / 'include/freetype/config/ftmodule.h')
    shutil.copyfile(PORT / 'fonts/expat.h', xml / 'expat_config.h')
    configure_fontconfig(fc, gperf)
    base = 'ftbase ftinit ftdebug ftsystem ftglyph ftbitmap ftmm fttype1 ftbdf ftgasp ftsynth'
    modules = 'truetype psnames sfnt autofit raster smooth'
    ft_units = [ft / f'src/base/{name}.c' for name in base.split()]
    ft_units.extend(ft / f'src/{name}/{name}.c' for name in modules.split())
    ft_units.append(ft / 'src/gzip/ftgzip.c')
    # fcarch.c is a standalone host utility.
    fc_units = sorted(p for p in (fc / 'src').glob('fc*.c') if p.name != 'fcarch.c')
    fc_units.append(fc / 'src/ftglue.c')
    with ThreadPoolExecutor(max_workers=2) as pool:
        shaping = pool.submit(library, lib, 'harfbuzz', [hb / 'src/harfbuzz.cc'],
                              '-DHB_LEAN', '-DHB_NO_MT', '-DHB_NO_AAT', '-DHB_NO_LEGACY', '-DNDEBUG')
        library(lib, 'freetype', ft_units, f'-I{ft}/include', '-DFT2_BUILD_LIBRARY')
        library(lib, 'expat', [xml / f'{name}.c' for name in ('xmlparse', 'xmlrole', 'xmltok',
                                                             'random_getrandom')],
                f'-I{xml}', '-DXML_STATIC')
        library(lib, 'fontconfig', fc_units, f'-I{fc}', f'-I{fc}/src', f'-I{fc}/fc-lang',
                f'-I{fc}/fc-case', f'-I{ft}/include', f'-I{xml}', '-DHAVE_CONFIG_H', '-DXML_STATIC')
        shaping.result()

    shutil.copytree(ft / 'include', include, dirs_exist_ok=True)
    for folder, headers in [('harfbuzz', (hb / 'src').glob('hb*.h')),
                            ('fontconfig', (fc / 'fontconfig').glob('*.h'))]:
        (include / folder).mkdir()
        for header in headers:
            shutil.copyfile(header, include / folder / header.name)
    for name in (FC, HB, EXPAT):
        shutil.copyfile(work / name / 'COPYING', lib / f'LICENSE-{name}')
    shutil.copyfile(ft / 'docs/FTL.TXT', lib / f'LICENSE-{FT}')
    for directory in (lib, include):
        shutil.copytree(directory, OUT / directory.name, dirs_exist_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing pinned archives')
    parser.add_argument('--gperf', default='gperf', help='host gperf executable')
    args = parser.parse_args()
    gperf = shutil.which(args.gperf)
    if not gperf:
        parser.error('install gperf or specify --gperf PATH')
    sources = archives(args.fetch, SOURCES, OUT / 'archives')
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        build(Path(tmp), sources, Path(gperf).resolve())
    print(f'Static text libraries staged in {OUT}')


if __name__ == '__main__':
    main()
