"""Apply target-only patches without invalidating unchanged Node headers."""
import filecmp
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def prepare(src):
    patch = Path(__file__).resolve().with_name("runtime.patch")
    with tempfile.TemporaryDirectory(dir=src.parent) as temp:
        stage = Path(temp)
        for name in ("deps/ncrypto", "deps/openssl", "deps/uv", "deps/cares", "deps/uvwasi", "deps/sqlite", "src"):
            shutil.copytree(src / name, stage / (name + "-srvros"))
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", patch],
                       cwd=stage, check=True)
        for source in stage.rglob("*"):
            if source.is_file():
                dest = src / source.relative_to(stage)
                if not dest.exists() or not filecmp.cmp(source, dest, shallow=False):
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, dest)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
