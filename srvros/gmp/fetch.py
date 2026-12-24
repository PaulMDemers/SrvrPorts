"""Cache the original GNU release outside the source tree."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

VERSION = "gmp-6.3.0"
NAME = VERSION + ".tar.xz"
URL = "https://ftp.gnu.org/gnu/gmp/" + NAME
SHA256 = "a3c2b80201b89e68616f4ad30bc66aee4927c3ce50e33929ca819d5c43538898"
CACHE = Path(os.environ.get("SRVROS_GMP_ARCHIVE", Path("build/ports/gmp") / NAME))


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
