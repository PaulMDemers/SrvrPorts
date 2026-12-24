"""Stage a static GNU MPC build using the native GMP and MPFR libraries."""
import argparse
from pathlib import Path
import re
import shutil
import tarfile

from fetch import CACHE, VERSION, verify

HERE = Path(__file__).resolve().parent


def stage(dest, archive=CACHE):
    verify(archive)
    with tarfile.open(archive, "r|gz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            path = Path(entry.name).relative_to(VERSION)
            if str(path) not in {"COPYING.LESSER", "src/Makefile.am"} and not (
                    path.parent == Path("src") and path.suffix in (".c", ".h")):
                continue
            out = dest / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(tar.extractfile(entry).read())
    makefile = (dest / "src/Makefile.am").read_text().replace("\\\n", " ")
    files = re.search("^libmpc_la_SOURCES = (.*)$", makefile, re.M)[1].split()
    units = [name for name in files if name.endswith(".c")]
    for name in ("config.h", "probe.c", "smoke.sh", "install.sh"):
        shutil.copyfile(HERE / name, dest / name)
    lines = ["set -e", "cc=/devkit/sdk/bin/cc", "ar=/fat/bin/ar"]
    objects = []
    for i, src in enumerate(units):
        obj = f"c{i}.o"
        lines.append(f"$cc -I. -Isrc -c -o {obj} src/{src}")
        objects.append(obj)
    for i in range(0, len(objects), 10):
        lines.append("$ar rcS libmpc.a " + " ".join(objects[i:i + 10]))
    lines.append("$ar s libmpc.a")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--archive", type=Path, default=CACHE)
    args = parser.parse_args()
    stage(args.dest, args.archive)
