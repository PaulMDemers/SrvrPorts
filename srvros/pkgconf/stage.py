"""Stage the pinned pkgconf CLI and library against the SrvrOS SDK."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / 'upstream/pkgconf/pkgconf-2.5.1.tar.xz'
DIGEST = 'cd05c9589b9f86ecf044c10a2269822bc9eb001eced2582cfffd658b0a50c243'


def stage(dest):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected pkgconf source digest')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE) as src:
        for member in src:
            name = member.name.removeprefix('pkgconf-2.5.1/')
            if not member.isfile():
                continue
            if name not in ('COPYING', 'AUTHORS') and not (
                    Path(name).parent.as_posix() in ('libpkgconf', 'cli') and name.endswith(('.c', '.h'))):
                continue
            path = dest / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(src.extractfile(member).read())
    subprocess.run(['patch', '-p1', '-i', HERE / 'srvros.patch'], cwd=dest, check=True)
    shutil.copyfile(HERE / 'config.h', dest / 'libpkgconf/config.h')
    for name in ('build.sh', 'smoke.sh', 'demo.pc', 'base.pc'):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
