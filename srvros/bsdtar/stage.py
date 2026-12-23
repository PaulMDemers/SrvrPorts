"""Stage a tar-only bsdtar and libarchive with static zlib for SrvrOS."""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
PACKAGE = "libarchive-3.8.12"
NAME = PACKAGE + ".tar.xz"
URL = "https://www.libarchive.org/downloads/" + NAME
SIZE = 6834248
DIGEST = "eee4c0cd98fd69ca77fa1d8aaca8fc5ecbb93551f3f577ab4fa81cee86faa950"
UNITS = (HERE / "units.txt").read_text().split()
ZLIB = HERE.parents[1] / "upstream/zlib"
ZFILES = ["zlib/" + unit + ".c" for unit in
          "adler32 crc32 deflate inffast inflate inftrees trees zutil".split()]
FLAGS = "-DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -Izlib"


def release():
    path = os.environ.get("SRVROS_BSDTAR_ARCHIVE")
    if path:
        data = Path(path).read_bytes()
    else:
        with urlopen(URL, timeout=90) as stream:
            data = stream.read(SIZE + 1)
    if len(data) != SIZE or sha256(data).hexdigest() != DIGEST:
        raise ValueError("unexpected libarchive release")
    return data


def recipe(live=False):
    cc = "cc" if live else "/build/sdk/bootstrap/workcc"
    flags = FLAGS.replace("-Izlib", "-I../zlib") if live else FLAGS
    lines = ["set -e", "cc=" + cc]
    if live:
        lines.extend(['patch -p1 -i "$1/srvros.patch"', 'cp "$1/config.h" config.h'])
    objects = []
    # Three long libarchive source paths fit one guest command.
    for i in range(0, len(UNITS), 3):
        obj = f"t{i}.o"
        lines.append(f"$cc {flags} -r -o {obj} " + " ".join(UNITS[i:i+3]))
        objects.append(obj)
    if not live:
        lines.append("$cc -Izlib -r -o z.o " + " ".join(ZFILES))
    groups = []
    for i in range(0, len(objects), 10):
        group = f"group{i}.o"
        lines.append(f"$cc -r -o {group} " + " ".join(objects[i:i+10]))
        groups.append(group)
    lines.append("$cc -o bsdtar " + " ".join(groups) + (" ../zlib/libz.a" if live else " z.o"))
    if live:
        lines.append('sh "$1/smoke.sh"')
    if any(len(s.replace("$cc", cc)) > 255 or len(s.split()) > 16 for s in lines):
        raise ValueError("bsdtar command exceeds guest limits")
    return "\n".join(lines) + "\n"


def extract(dest):
    required = set(UNITS) | {"COPYING"}
    with tarfile.open(fileobj=BytesIO(release()), mode="r:xz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            path = Path(entry.name).relative_to(PACKAGE)
            if ".." in path.parts:
                raise ValueError(path)
            if str(path) not in required and not (
                    path.suffix == ".h" and str(path.parent) in ("tar", "libarchive", "libarchive_fe")):
                continue
            out = dest / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(tar.extractfile(entry).read())
            required.discard(str(path))
    if required:
        raise ValueError(f"missing libarchive sources: {sorted(required)}")


def live_files(dest):
    names = sorted(str(p.relative_to(dest)) for p in dest.rglob("*")
                   if p.is_file() and (p.name == "COPYING" or p.parent.name in
                                       ("tar", "libarchive", "libarchive_fe")))
    return "\n".join(names) + "\n"


def stage(dest):
    extract(dest)
    subprocess.run(["patch", "--fuzz=0", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    (dest / "zlib").mkdir(exist_ok=True)
    for src in [*ZLIB.glob("*.h"), ZLIB / "LICENSE", *(ZLIB / Path(f).name for f in ZFILES)]:
        shutil.copyfile(src, dest / "zlib" / src.name)
    for name in ("config.h", "smoke.sh"):
        shutil.copyfile(HERE / name, dest / name)
    (dest / "build.sh").write_text(recipe())


if __name__ == "__main__":
    if sys.argv[1:] == ["--refresh-live"]:
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)
            extract(dest)
            (HERE / "live.files").write_text(live_files(dest))
            (HERE / "live.sh").write_text(recipe(live=True))
    else:
        stage(Path(sys.argv[1]))
