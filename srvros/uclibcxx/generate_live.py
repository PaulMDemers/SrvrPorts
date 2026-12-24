"""Check or regenerate the live C++ library and consumer manifests."""
import argparse
from pathlib import Path
import runpy
import tempfile

PORTS = Path(__file__).resolve().parents[1]


def manifests(name, root):
    stage = runpy.run_path(str(PORTS / name / 'stage.py'))
    selection = stage['stage'](root)
    staged = sorted(str(path.relative_to(root)) for path in root.rglob('*') if path.is_file())
    if name == 'uclibcxx':
        headers = [p for p in staged if p.startswith('include/')]
        selection = {p for p in staged if p.startswith('src/')}
        selection.update(p for p in headers if p != 'include/system_configuration.h')
        products = [('libuclibcxx.a', 'lib/libuclibcxx.a'),
                    ('uclibcxx/GPL-2', 'licenses/uclibcxx.GPL-2'),
                    ('uclibcxx/LGPL-2.1', 'licenses/uclibcxx.LGPL-2.1')]
        products.extend((p, 'include/uclibcxx/' + Path(p).name) for p in headers)
    elif name == 'ninja':
        selection = {p for p in staged if p.startswith('src/')} | {'COPYING', 'README'}
        products = [('ninja', 'bin/ninja'), ('COPYING', 'licenses/ninja')]
    else:
        # CMake includes one empty Visual Studio Fortran probe. Neither
        # that platform nor zero-byte data products belong on this SDK.
        selection.remove('Modules/IntelVSImplicitPath/hello.f')
        products = [('cmake', 'bin/cmake'), ('Copyright.txt', 'licenses/cmake'),
                    ('Source/kwsys/Copyright.txt', 'licenses/cmake.KWSys')]
        products.extend((p, 'share/cmake-2.8/' + p) for p in sorted(selection)
                        if p.startswith('Modules/'))
    assert len(selection) == len({p.casefold() for p in selection})
    assert len(products) == len({dst.casefold() for _, dst in products})
    return {'live.files': ''.join(p + '\n' for p in sorted(selection)),
            'live.install': ''.join(f'{{"{src}", "{dst}"}},\n' for src, dst in products)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for name in ('uclibcxx', 'ninja', 'cmake'):
        with tempfile.TemporaryDirectory() as tmp:
            for path, content in manifests(name, Path(tmp)).items():
                dest = PORTS / name / path
                if args.write:
                    dest.write_text(content)
                elif dest.read_text() != content:
                    raise SystemExit('stale live manifest: ' + str(dest))
            print(name + ' live manifests match the development selection')
