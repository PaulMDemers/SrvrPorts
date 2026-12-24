"""Regenerate live member lists from verified GCC source releases."""
from hashlib import sha256
from pathlib import Path
import sys
import tarfile

import guest
import headers


def manifests():
    archive = guest.HERE / 'x86-64.tar.xz'
    if sha256(archive.read_bytes()).hexdigest() != 'a08a454528e4ceb545581208fee6f956ae8e5ac56dc4749f3df8014b79e8f213':
        raise ValueError('GCC generated source archive mismatch')
    with tarfile.open(archive) as tar:
        generated = {m.name: tar.extractfile(m).read() for m in tar}
    wanted, includes, selected = guest.selection(guest.targets(generated))
    yield 'generated.files', sorted(n for n in generated if n.endswith('.objects') or
                                   (selected(Path(n)) and not Path(n).name.startswith('cs-')))
    for component, out in (('core', 'live.files'), ('g++', 'cxx.files')):
        with tarfile.open(guest.vendored(component), 'r:bz2') as tar:
            names = [Path(m.name).relative_to('gcc-4.2.4') for m in tar if m.isfile()]
        yield out, sorted(str(p) for p in names if selected(p) or str(p) in includes)
    std = set(headers.selection().values())
    std.update('include/' + n + '.h' for n in 'stdint locale time wchar string ctype inttypes'.split())
    products = [('build/gcc', 'bin/gcc'), ('build/g++', 'bin/g++'),
                ('COPYING', 'licenses/gcc'), ('COPYING.LIB', 'licenses/gcc.LGPL')]
    for name in ('cc1', 'cc1plus'):
        products.append(('build/' + name, 'libexec/gcc/' + name))
    for name in ['support.o', 'app.ld', *sorted(std)]:
        products.append(('build/' + name, 'lib/gcc/' + name))
    yield 'live.install', ['{"%s", "%s"},' % pair for pair in products]


if __name__ == '__main__':
    for name, lines in manifests():
        path = guest.HERE / name
        text = '\n'.join(lines) + '\n'
        if '--check' in sys.argv:
            if text != path.read_text():
                raise SystemExit('stale ' + name)
        else:
            path.write_text(text)
