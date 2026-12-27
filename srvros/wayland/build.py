#!/usr/bin/env python3
"""Cross-build the private-socket Wayland subset for the matched SrvrOS SDK."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

PORT = Path(__file__).resolve().parent
ROOT = PORT.parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from browser_glib_iconv import LIBFFI, PINS, build_libffi, digest, extract_archive

OUT = ROOT / 'build/wayland'
CC = ROOT / 'ports/srvros/webkit/cc'
ZIG = ROOT / 'build/tooling/zig/zig'
WAYLAND = 'wayland-1.23.1'
PROTOCOLS = 'wayland-protocols-1.43'
WESTON = 'weston-14.0.2'
XKB = 'libxkbcommon-1.7.0'
SOURCES = {
    WAYLAND: ('https://deb.debian.org/debian/pool/main/w/wayland/wayland_1.23.1.orig.tar.gz',
              '158ec49af498f2558c7fbf7e8b070d010d4e270cc6076003a18a6c813f87e244'),
    PROTOCOLS: ('https://deb.debian.org/debian/pool/main/w/wayland-protocols/wayland-protocols_1.43.orig.tar.xz',
                'ba3c3425dd27c57b5291e93dba97be12479601e00bcab24d26471948cb643653'),
    WESTON: ('https://deb.debian.org/debian/pool/main/w/weston/weston_14.0.2.orig.tar.xz',
             'b47216b3530da76d02a3a1acbf1846a9cd41d24caa86448f9c46f78f20b6e0ac'),
    XKB: ('https://deb.debian.org/debian/pool/main/libx/libxkbcommon/libxkbcommon_1.7.0.orig.tar.xz',
          '65782f0a10a4b455af9c6baab7040e2f537520caa2ec2092805cdfd36863b247'),
    LIBFFI: PINS[LIBFFI],
}


def run(*args, **kwargs):
    subprocess.run(args, check=True, timeout=180, **kwargs)


def archives(fetch, sources=SOURCES, cache=OUT / 'archives'):
    cache.mkdir(parents=True, exist_ok=True)
    result = {}
    for name, (url, sha) in sources.items():
        path = cache / url.split('/')[-1]
        if fetch and not path.exists():
            with tempfile.NamedTemporaryFile(dir=cache) as tmp:
                run('curl', '--proto', '=https', '-fsSL', url, stdout=tmp)
                tmp.flush()
                if digest(Path(tmp.name)) != sha:
                    raise ValueError(f'checksum mismatch for {name}')
                shutil.copyfile(tmp.name, path)
        if not path.is_file() or digest(path) != sha:
            raise ValueError(f'expected {path} with sha256 {sha}')
        result[name] = path
    return result


def libffi(work, archive):
    cpu = {'arm64': 'aarch64'}.get(platform.machine(), platform.machine())
    build = f'{cpu}-apple-darwin' if platform.system() == 'Darwin' else f'{cpu}-pc-linux-gnu'
    target = [f'--build={build}', '--host=x86_64-unknown-none', '--disable-shared', '--enable-static']
    env = {k: v for k, v in os.environ.items() if k not in (
        'CFLAGS', 'LDFLAGS', 'CPPFLAGS', 'CPATH', 'LIBS', 'MAKEFLAGS', 'SDKROOT', 'C_INCLUDE_PATH')}
    env.update(CC=str(CC), CFLAGS='-O2', AR=f'{ZIG} ar', RANLIB=f'{ZIG} ranlib',
               LC_ALL='C', CONFIG_SITE='/dev/null')
    return build_libffi(extract_archive(archive, LIBFFI, work), work, target, env,
                        shutil.which('gmake') or 'make', ROOT / 'tools/libffi-srvros-closures.patch')


def xkbcommon(work, include, lib):
    # Use the complete seat keymap and the pinned UTF-8 Compose table.
    source = work / XKB
    shutil.copyfile(PORT / 'xkb-config.h', source / 'config.h')
    run('bison', '--defines=parser.h', '-o', 'parser.c', '-p', '_xkbcommon_',
        'src/xkbcomp/parser.y', cwd=source)
    core = ('atom', 'context', 'context-priv', 'keysym', 'keysym-utf', 'keymap',
            'keymap-priv', 'state', 'text', 'utf8', 'utils')
    units = [source / 'src' / f'{name}.c' for name in core]
    units.extend(sorted((source / 'src/xkbcomp').glob('*.c')))
    units.extend(sorted((source / 'src/compose').glob('*.c')))
    objects = []
    for unit in [*units, source / 'parser.c']:
        obj = source / f'{unit.parent.name}-{unit.stem}.o'
        run(CC, '-std=gnu11', '-O2', '-ffunction-sections', '-fdata-sections',
            '-I.', '-Iinclude', '-Isrc', '-Isrc/xkbcomp', '-c', unit, '-o', obj, cwd=source)
        objects.append(obj)
    run(ZIG, 'ar', 'rcs', lib / 'libxkbcommon.a', *objects)
    headers = include / 'xkbcommon'
    headers.mkdir()
    for name in ('xkbcommon.h', 'xkbcommon-keysyms.h', 'xkbcommon-names.h', 'xkbcommon-compat.h',
                 'xkbcommon-compose.h'):
        shutil.copyfile(source / 'include/xkbcommon' / name, headers / name)
    # Keep the upstream data in the matched build, alongside its LICENSE.
    # Only clients using this helper link the table into their binaries.
    table = source / 'test/data/locale/en_US.UTF-8/Compose'
    with (headers / 'srvros-compose.h').open('w', encoding='utf-8') as out:
        out.write('#pragma once\n#include <xkbcommon/xkbcommon-compose.h>\n'
                  'static inline struct xkb_compose_table *srvros_compose_table(struct xkb_context *ctx) {\n'
                  '    static const char rules[] =\n')
        for line in table.read_text(encoding='utf-8').splitlines(keepends=True):
            if line.strip() and not line.lstrip().startswith('#'):
                out.write(json.dumps(line, ensure_ascii=False) + '\n')
        out.write('    ;\n    return xkb_compose_table_new_from_buffer(ctx, rules, sizeof(rules) - 1,\n'
                  '        "en_US.UTF-8", XKB_COMPOSE_FORMAT_TEXT_V1, XKB_COMPOSE_COMPILE_NO_FLAGS);\n}\n')


def weston_sample(work, include, lib):
    # Both upstream units are intact. The keyboard handler needs KEY_ESC.
    source = work / WESTON
    (source / 'config.h').write_text('#define HAVE_MKOSTEMP 1\n')
    (source / 'linux').mkdir()
    (source / 'linux/input.h').write_text('#define KEY_ESC 1\n')
    shutil.copyfile(include / 'xdg-client.h', source / 'xdg-shell-client-protocol.h')
    objects = []
    for unit in ('clients/simple-shm.c', 'shared/os-compatibility.c'):
        obj = work / (Path(unit).stem + '.o')
        run(CC, '-O2', '-ffunction-sections', '-Depoll_create(n)=epoll_create1(0)',
            f'-I{include}', f'-I{source}', f'-I{source}/include', '-c', source / unit, '-o', obj)
        objects.append(obj)
    run(CC, *objects, lib / 'xdg.o', lib / 'libwayland-client.a', lib / 'libffi.a',
        '-o', OUT / 'weston-simple-shm')


def build(work, sources, scanner):
    for name in (WAYLAND, PROTOCOLS, WESTON, XKB):
        with tarfile.open(sources[name]) as archive:
            archive.extractall(work, filter='data')
    source = work / WAYLAND
    protocols = work / PROTOCOLS
    run('patch', '--batch', '-p1', '-F0', '-i', PORT / 'srvros.patch', cwd=source)
    ffi = libffi(work, sources[LIBFFI])
    src = source / 'src'
    (source / 'config.h').touch()
    version = WAYLAND.removeprefix('wayland-')
    header = (src / 'wayland-version.h.in').read_text().replace('@WAYLAND_VERSION@', version)
    for key, value in zip(('MAJOR', 'MINOR', 'MICRO'), version.split('.'), strict=True):
        header = header.replace(f'@WAYLAND_VERSION_{key}@', value)
    (src / 'wayland-version.h').write_text(header)
    core = source / 'protocol/wayland.xml'
    # Cursor-shape references tablet-tool metadata even for pointer-only
    # compositors. No tablet global is advertised.
    extensions = {
        'xdg': 'stable/xdg-shell/xdg-shell.xml',
        'cursor': 'staging/cursor-shape/cursor-shape-v1.xml',
        'tablet': 'stable/tablet/tablet-v2.xml',
    }
    for side in ('client', 'server'):
        run(scanner, f'{side}-header', core, src / f'wayland-{side}-protocol.h')
        for name in ('xdg', 'cursor'):
            run(scanner, f'{side}-header', protocols / extensions[name], src / f'{name}-{side}.h')
    run(scanner, 'public-code', core, src / 'protocol.c')
    for name, xml in extensions.items():
        run(scanner, 'private-code', protocols / xml, src / f'{name}.c')

    include = work / 'include'
    include.mkdir()
    lib = work / 'lib'
    lib.mkdir()
    for header in src.glob('*.h'):
        if 'private' not in header.name and header.name != 'wayland-os.h':
            shutil.copyfile(header, include / header.name)
    shutil.copyfile(ffi / 'lib/libffi.a', lib / 'libffi.a')
    common = ['wayland-util', 'wayland-os', 'connection', 'protocol']
    common.extend(['cursor', 'tablet'])
    sides = {'client': ['wayland-client'], 'server': ['wayland-server', 'event-loop', 'wayland-shm']}
    for name in [*common, *sides['client'], *sides['server'], 'xdg']:
        run(CC, '-std=gnu11', '-O2', '-ffunction-sections', '-fdata-sections',
            f'-I{src}', f'-I{source}', f'-I{ffi}/include', '-c', src / f'{name}.c',
            '-o', work / f'{name}.o')
    for side, files in sides.items():
        run(ZIG, 'ar', 'rcs', lib / f'libwayland-{side}.a', *(work / f'{n}.o' for n in common + files))
    shutil.copyfile(work / 'xdg.o', lib / 'xdg.o')
    # Recompile the same protocol descriptors with the Linux host compiler.
    (OUT / 'protocol').mkdir(exist_ok=True)
    for name in extensions:
        shutil.copyfile(src / f'{name}.c', OUT / f'protocol/{name}.c')
    xkbcommon(work, include, lib)
    weston_sample(work, include, lib)
    for path, label in [(work / XKB / 'LICENSE', XKB), (work / WESTON / 'COPYING', WESTON),
                        (source / 'COPYING', WAYLAND), (protocols / 'COPYING', PROTOCOLS),
                        (ffi / 'share/LICENSE', LIBFFI)]:
        shutil.copyfile(path, lib / f'LICENSE-{label}')
    for directory in (include, lib):
        shutil.copytree(directory, OUT / directory.name, dirs_exist_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing pinned archives')
    parser.add_argument('--scanner', default='wayland-scanner')
    args = parser.parse_args()
    run(args.scanner, '--version')
    sources = archives(args.fetch)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        build(Path(tmp), sources, args.scanner)
    print(f'Static Wayland subset staged in {OUT}')


if __name__ == '__main__':
    main()
