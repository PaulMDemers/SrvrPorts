"""Verify and stage the upstream Meson Python frontend for the development disk."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
PACKAGE = "meson-0.44.1"
ARCHIVE = HERE.parents[1] / "upstream/meson" / f"{PACKAGE}.tar.gz"
SHA256 = "b060d8115be24d89675b9e0ab7278b970088c48c12a450b30d0d3005d58bc13c"


def stage(dest: Path):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected Meson 0.44.1 source digest")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE, "r:gz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            rel = Path(entry.name).relative_to(PACKAGE)
            if ".." in rel.parts:
                raise ValueError(rel)
            if rel.parts[0] == "mesonbuild" and rel.suffix == ".py" or str(rel) in ("meson.py", "COPYING"):
                out = dest / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(entry) as f:
                    out.write_bytes(f.read())
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    shutil.copytree(HERE / "demo", dest / "demo", dirs_exist_ok=True)
    for name in ("build.sh", "smoke.sh", "launcher.c"):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
