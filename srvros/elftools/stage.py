"""Stage the ELF utilities and the matching TinyCC ELF declarations."""
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import tarfile


def stage(destination):
    here = Path(__file__).resolve().parent
    archive = here.parents[1] / 'upstream/tinycc/tcc-0.9.27.tar.bz2'
    if sha256(archive.read_bytes()).hexdigest() != 'de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c':
        raise SystemExit('unexpected TinyCC source digest')
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        for src, dst in (('elf.h', 'elf64.h'), ('COPYING', 'COPYING')):
            (destination / dst).write_bytes(tar.extractfile('tcc-0.9.27/' + src).read())
    archive = here.parents[1] / 'upstream/nasm/nasm-2.10.09.tar.xz'
    if sha256(archive.read_bytes()).hexdigest() != '9ffd9f910c783ee798cf2986cec01ebeeb01ba0ecacef64d2d4bea927c41fbf2':
        raise SystemExit('unexpected NASM source digest')
    with tarfile.open(archive) as tar:
        for name in ('disasm.c', 'sync.c', 'insnsd.c', 'insnsn.c', 'regs.c', 'regdis.c', 'LICENSE'):
            (destination / name).write_bytes(tar.extractfile('nasm-2.10.09/' + name).read())
    # TinyCC buffers the entire initializer when it has to infer the
    # length. Spell out the pinned NASM table size on the small guest heap.
    table = destination / 'insnsd.c'
    text = table.read_text()
    if text.count('itemplate instrux[] = {') != 1 or '/* 3927 */' not in text:
        raise ValueError('unexpected NASM opcode table')
    table.write_text(text.replace('itemplate instrux[]', 'itemplate instrux[3928]'))
    shutil.copyfile(here / 'elftools.c', destination / 'elftools.c')


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
