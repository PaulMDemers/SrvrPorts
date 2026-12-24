"""Stage selected GCC sources with the native Python interpreter.

The live unpacker has already verified and extracted the release members.
Keep archive codecs and host build programs out of this path.
"""
from pathlib import Path
import sys

import guest
import headers
import native


def prepare(work, os_root):
    recipe = guest.HERE
    groups = native.groups()
    extra = set(native.inputs())
    _, includes, select = guest.selection(groups)
    dest = work / 'build'
    dest.mkdir()

    def copy(source, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())

    for root, manifest in ((work, 'live.files'), (work / 'extra', 'cxx.files')):
        for line in (recipe / manifest).read_text().splitlines():
            path = Path(line)
            if select(path) or line in extra:
                copy(root / path, dest / 'src' / path)
            if line in includes:
                copy(root / path, dest / includes.pop(line))
    if includes:
        raise ValueError('missing support headers: ' + str(includes))
    headers.configure(dest, os_root / 'userspace/lib/include')
    for name in ('driver.c', 'support.c', 'probe.c', 'multiply.c', 'probe.cpp',
                 'container.cpp', 'smoke.sh'):
        copy(recipe / name, dest / name)
    (dest / 'app.ld').write_text(guest.app_script(os_root / 'userspace/app.ld'))
    native.configure(dest / 'src')
    native.script(dest)


def finish(dest):
    groups = native.groups()
    wanted, _, _ = guest.selection(groups)
    for path in wanted:
        if not (dest / 'src' / path).is_file():
            raise ValueError('missing GCC input: ' + path)
    guest.adapt(dest / 'src')
    guest.recipes(dest, groups, live=True)
    guest.recipes(dest, groups, live=True, second=True)


if __name__ == '__main__':
    if sys.argv[1] == '--finish':
        finish(Path.cwd() / 'build')
    else:
        prepare(Path.cwd(), Path(sys.argv[1]))
