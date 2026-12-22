"""Verify GNU nano and prepare the native tiny build."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1] / "upstream/nano"
PACKAGE = "nano-8.4"
SHA256 = "5ad29222bbd55624d87ea677928b3106a743114d6c6f9b41f36c97be2a8e628d"
SOURCES = "chars cut files global help move nano prompt search text utils winio".split()


def stage(dest: Path):
    archive = UPSTREAM / f"{PACKAGE}.tar.xz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected GNU nano 8.4 source digest")
    dest.mkdir(parents=True, exist_ok=True)
    files = [f"{name}.c" for name in SOURCES] + ["definitions.h", "prototypes.h"]
    with tarfile.open(archive, "r:xz") as tar:
        for name in files:
            with tar.extractfile(f"{PACKAGE}/src/{name}") as src:
                (dest / name).write_bytes(src.read())
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    (dest / "revision.h").write_text("/* Release tarball, no VCS revision. */\n")
    shutil.copyfile(UPSTREAM / "COPYING", dest / "COPYING")
    for name in ("config.h", "curses.h", "terminal.c", "srvros.c", "srvros.h", "ptycheck.c", "build.sh"):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
