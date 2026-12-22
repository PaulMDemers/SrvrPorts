"""Prepare GNU Make for native TinyCC without configure or a host compiler."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1] / "upstream/gmake"
PACKAGE = "make-4.4.1"
SHA256 = "dd16fb1d67bfab79a72f5e8390735c49e3e8e70b4945a15ab1f81ddb78658fb3"
CC = "/build/sdk/bootstrap/workcc"

# Keep individual invocations short like the SDK bootstrap recipes.
CORE = """
commands.c default.c dir.c expand.c file.c function.c
getopt.c getopt1.c guile.c hash.c implicit.c job.c
load.c loadapi.c main.c misc.c output.c posixos.c
read.c remake.c remote-stub.c rule.c shuffle.c signame.c
strcache.c variable.c version.c vpath.c
commands.h debug.h dep.h filedef.h getopt.h gettext.h gnumake.h hash.h
job.h makeint.h mkconfig.h mkcustom.h os.h output.h rule.h shuffle.h variable.h
""".split()
LIB = """
alloca.c concat-filename.c findprog-in.c glob.c
concat-filename.h filename.h findprog.h glob.in.h
""".split()


def stage(dest: Path):
    archive = UPSTREAM / f"{PACKAGE}.tar.gz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected GNU Make 4.4.1 source digest")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        for folder, files in (("src", CORE), ("lib", LIB)):
            for name in files:
                with tar.extractfile(f"{PACKAGE}/{folder}/{name}") as src:
                    (dest / name.replace("glob.in.h", "glob.h")).write_bytes(src.read())
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    for name in ("COPYING", "LGPL-2", "LGPL-2.1", "LGPL-3"):
        shutil.copyfile(UPSTREAM / name, dest / name)
    for name in ("config.h", "alloca.h", "srvros.c", "smoke.mk", "probe.c"):
        shutil.copyfile(HERE / name, dest / name)

    sources = [f for f in CORE + LIB if f.endswith(".c")] + ["srvros.c"]
    lines = ["set -e"]
    objs = []
    for i in range(0, len(sources), 6):
        obj = f"part{len(objs)}.o"
        objs.append(obj)
        files = " ".join(sources[i:i + 6])
        lines.append(f"{CC} -DHAVE_CONFIG_H -I. -r -o {obj} {files}")
    lines.append(f"{CC} -o gmake {' '.join(objs)}")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
