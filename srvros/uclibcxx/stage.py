"""Verify and stage the uClibc++ narrow-stream, C++98 static library."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1] / "upstream/uclibcxx"
PACKAGE = "uClibc++-0.2.5"
SHA256 = "596fb9ed7295564ce4c70ae6076a18f92e72f70310d70c98520bbca85c77895a"
# The unexpanded configuration instantiates containers and streams from
# headers. Only the following C++98 source files emit library definitions.
UNITS = """
abi/abi char_traits del_op del_opnt del_opv del_opvnt func_exception ios
new_handler new_op new_opnt new_opv new_opvnt
""".split()
EXCLUDE = {"Makefile", "Makefile.in", "complex", "valarray", "unwind-cxx.h",
           "cwchar", "cwctype"}


def stage(dest):
    import hashlib
    import shutil
    import subprocess
    import tarfile

    archive = UPSTREAM / f"{PACKAGE}.tar.xz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected uClibc++ release digest")
    dest.mkdir(parents=True, exist_ok=True)
    sources = {Path(f"src/{name}.cpp") for name in UNITS}
    with tarfile.open(archive, "r:xz") as tar:
        for member in tar:
            if not member.isfile():
                continue
            rel = Path(member.name).relative_to(PACKAGE)
            if rel not in sources and (rel.parent != Path("include") or rel.name in EXCLUDE):
                continue
            path = dest / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as f:
                path.write_bytes(f.read())
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    for license_name in ("GPL-2", "LGPL-2.1"):
        shutil.copyfile(UPSTREAM / license_name, dest / license_name)
    shutil.copyfile(HERE / "system_configuration.h", dest / "include/system_configuration.h")
    for name in ("smoke.cpp", "smoke.sh"):
        shutil.copyfile(HERE / name, dest / name)
    recipe(dest)


def recipe(dest, live=False):
    cxx = "../gcc/build/g++" if live else "/devkit/sdk/bin/g++"
    lines = ["set -e"]
    objects = []
    for unit in UNITS:
        obj = Path(unit).name + ".o"
        objects.append(obj)
        lines.append(f"{cxx} -nostdinc++ -Iinclude -c -o {obj} src/{unit}.cpp")
    lines.append("/fat/bin/ar rcs libuclibcxx.a " + " ".join(objects))
    if live:
        lines.append("rm " + " ".join(objects))
    if any(len(line) >= 256 or len(line.split()) > 16 for line in lines):
        raise ValueError("native shell limits exceeded")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["--live"]:
        recipe(Path.cwd(), live=True)
        sys.exit(0)
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
