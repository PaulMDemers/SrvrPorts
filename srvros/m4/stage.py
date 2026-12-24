"""Verify the GNU M4 release and prepare a native TinyCC build."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1] / "upstream/m4"
PACKAGE = "m4-1.4.6"
SHA256 = "130402a5751721771a3f3d5a71189ae744df9deb3f9988e15087c8b16a135310"
CORE = """
builtin.c debug.c eval.c format.c freeze.c input.c m4.c m4.h macro.c
output.c path.c symtab.c
""".split()
LIB = """
getopt.c getopt1.c getopt_.h getopt_int.h gettext.h obstack.c obstack.h regex.c
regex.h regex_internal.h regex_internal.c regcomp.c regexec.c
""".split()


def stage(dest: Path):
    archive = UPSTREAM / f"{PACKAGE}.tar.gz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected GNU M4 1.4.6 source digest")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        for folder, names in (("src", CORE), ("lib", LIB)):
            for name in names:
                with tar.extractfile(f"{PACKAGE}/{folder}/{name}") as src:
                    (dest / name.replace("getopt_.h", "getopt.h")).write_bytes(src.read())
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    shutil.copyfile(UPSTREAM / "COPYING", dest / "COPYING")
    for name in ("config.h", "srvros.c", "srvros.h", "build.sh", "smoke.m4"):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
