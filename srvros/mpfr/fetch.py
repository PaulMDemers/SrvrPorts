"""Cache the original GNU release outside the source tree."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

VERSION = "mpfr-4.2.2"
NAME = VERSION + ".tar.xz"
URL = "https://ftp.gnu.org/gnu/mpfr/" + NAME
SHA256 = "b67ba0383ef7e8a8563734e2e889ef5ec3c3b898a01d00fa0a6869ad81c6ce01"
CACHE = Path(os.environ.get("SRVROS_MPFR_ARCHIVE", Path("build/ports/mpfr") / NAME))


def verify(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise ValueError(f"Unexpected archive digest for {path}")


def fetch(path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            download = Path(tmp) / NAME
            with urlopen(URL, timeout=90) as source, download.open("wb") as out:
                shutil.copyfileobj(source, out)
            verify(download)
            download.replace(path)
    else:
        verify(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=CACHE)
    args = parser.parse_args()
    fetch(args.path)
    print(args.path)
