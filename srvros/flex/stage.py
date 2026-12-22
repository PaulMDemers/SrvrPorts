"""Verify the flex release and stage its self-contained C sources."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1] / "upstream/flex"
PACKAGE = "flex-2.6.4"
SHA256 = "e87aae032bf07c26f85ac0ed3250998c37621d95f8bd748b31f15b33c45ee995"
FILES = """
buf.c ccl.c dfa.c ecs.c filter.c gen.c main.c misc.c nfa.c options.c parse.c
regex.c scan.c scanflags.c scanopt.c skel.c sym.c tables.c tables_shared.c
tblcmp.c yylex.c flexdef.h flexint.h gettext.h options.h parse.h scanopt.h
tables.h tables_shared.h version.h
""".split()


def stage(dest: Path):
    archive = UPSTREAM / f"{PACKAGE}.tar.gz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected flex 2.6.4 source digest")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        for name in FILES:
            with tar.extractfile(f"{PACKAGE}/src/{name}") as src:
                (dest / name).write_bytes(src.read())
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    shutil.copyfile(UPSTREAM / "COPYING", dest / "COPYING")
    for name in ("config.h", "build.sh", "smoke.l"):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
