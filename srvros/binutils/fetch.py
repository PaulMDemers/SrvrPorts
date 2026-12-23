"""Cache the original GNU release outside the source tree."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

VERSION = "binutils-2.24"
NAME = VERSION + ".tar.bz2"
URL = "https://ftp.gnu.org/gnu/binutils/" + NAME
SHA256 = "e5e8c5be9664e7f7f96e0d09919110ab5ad597794f5b1809871177a0f0f14137"
CACHE = Path(os.environ.get("SRVROS_BINUTILS_ARCHIVE", Path("build/ports/binutils") / NAME))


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
