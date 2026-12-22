"""Verify the pinned archive before adapting a disposable source copy."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

here = Path(__file__).resolve().parent
archive = here.parents[1] / 'upstream/tinycc/tcc-0.9.27.tar.bz2'
if hashlib.sha256(archive.read_bytes()).hexdigest() != 'de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c':
    raise SystemExit('unexpected TinyCC source digest')
dest = Path('build/ports/tinycc')
src = dest / 'tcc-0.9.27'
if src.exists():
    shutil.rmtree(src)
with tarfile.open(archive) as tar:
    tar.extractall(dest, filter='data')
subprocess.run(['patch', '-p1', '-i', here / 'srvros.patch'], cwd=src, check=True)
shutil.copyfile(here / 'config.h', src / 'config.h')
