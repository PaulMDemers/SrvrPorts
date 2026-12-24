"""Prepare the Samurai Ninja-file runner for native SrvrOS cc."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / 'upstream/samurai/samurai-1.3.tar.gz'
DIGEST = '1bc020a9e133432df51911ac71cc34322f828934d9a2282ba2916d88c15976af'


def stage(dest):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected Samurai source digest')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE) as src:
        for member in src:
            name = member.name.removeprefix('samurai-1.3/')
            if member.isfile() and '/' not in name and (
                    name.endswith(('.c', '.h')) or name in ('LICENSE', 'samu.1')):
                (dest / name).write_bytes(src.extractfile(member).read())
    subprocess.run(['patch', '-p1', '-i', HERE / 'srvros.patch'], cwd=dest, check=True)
    for name in ('build.sh', 'smoke.sh', 'build.ninja', 'hello.c'):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
