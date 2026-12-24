"""Fetch and check the original GNU GCC release archive."""
import argparse
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

from stage import verify
from target import VERSION

RELEASE = 'gcc-' + VERSION
NAME = RELEASE + '.tar.xz'
URL = 'https://gcc.gnu.org/pub/gcc/releases/' + RELEASE + '/' + NAME


def fetch(path):
    if path.exists():
        verify(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        download = Path(tmp) / NAME
        with urlopen(URL, timeout=120) as source, download.open('xb') as out:
            shutil.copyfileobj(source, out)
        verify(download)
        download.rename(path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path, nargs='?', default=Path('build/ports/gcc14') / NAME)
    args = parser.parse_args()
    fetch(args.path)
    print(args.path)
