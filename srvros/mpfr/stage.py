"""Stage a native, static MPFR build using the installed GMP headers."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

from fetch import CACHE, VERSION, verify

HERE = Path(__file__).resolve().parent


def extract(dest, archive):
    verify(archive)
    with tarfile.open(archive, "r|xz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            path = Path(entry.name).relative_to(VERSION)
            if ".." in path.parts:
                raise ValueError(path)
            if (str(path) not in {"COPYING", "COPYING.LESSER", "PATCHES", "tools/get_patches.sh",
                                  "src/Makefile.am", "src/mparam_h.in"}
                    and not (path.parts[0] == "src" and path.suffix in (".h", ".c"))):
                continue
            out = dest / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(tar.extractfile(entry).read())
    src = dest / "src"
    shutil.copyfile(src / "mparam_h.in", src / "mparam.h")
    with (src / "get_patches.c").open("wb") as out:
        subprocess.run(["sh", "tools/get_patches.sh", "PATCHES"], cwd=dest, check=True, stdout=out)
    makefile = (src / "Makefile.am").read_text().replace("\\\n", " ")
    files = re.search("^libmpfr_la_SOURCES = (.*)$", makefile, re.M)[1].split()
    return [name for name in files if name.endswith(".c")] + ["get_patches.c"]


def stage(dest, archive=CACHE):
    units = extract(dest, archive)
    for name in ("config.h", "probe.c", "smoke.sh", "install.sh"):
        shutil.copyfile(HERE / name, dest / name)
    lines = ["set -e", "cc=/devkit/sdk/bin/cc", "ar=/fat/bin/ar"]
    objects = []
    for i, src in enumerate(units):
        obj = f"m{i}.o"
        lines.append(f"$cc -DHAVE_CONFIG_H -I. -Isrc -c -o {obj} src/{src}")
        objects.append(obj)
    for i in range(0, len(objects), 10):
        lines.append("$ar rcS libmpfr.a " + " ".join(objects[i:i + 10]))
    lines.append("$ar s libmpfr.a")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--archive", type=Path, default=CACHE)
    args = parser.parse_args()
    stage(args.dest, args.archive)
