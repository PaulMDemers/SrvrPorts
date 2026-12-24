"""Regenerate live member lists from verified GCC source releases."""
from pathlib import Path
import sys
import tarfile

import guest
import headers
import native


def manifests():
    _, includes, selected = guest.selection(native.groups())
    extra = set(native.inputs())
    for component, out in (('core', 'live.files'), ('g++', 'cxx.files')):
        with tarfile.open(guest.vendored(component), 'r:bz2') as tar:
            names = [Path(m.name).relative_to('gcc-4.2.4') for m in tar if m.isfile()]
        yield out, sorted(str(p) for p in names if selected(p) or str(p) in includes or str(p) in extra)
        extra.difference_update(map(str, names))
    if extra:
        raise ValueError('missing generator inputs ' + str(extra))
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
