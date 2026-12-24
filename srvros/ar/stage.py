"""Prepare TinyCC archive tools without unpacking or changing the compiler tree."""
import hashlib
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
TCC = HERE.parents[1] / 'upstream/tinycc/tcc-0.9.27.tar.bz2'
DIGEST = 'de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c'


def stage(dest):
    if hashlib.sha256(TCC.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected TinyCC source digest')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(TCC) as src:
        for name, output in [('COPYING', 'COPYING'), ('elf.h', 'ar_elf.h')]:
            (dest / output).write_bytes(src.extractfile('tcc-0.9.27/' + name).read())
        tools = src.extractfile('tcc-0.9.27/tcctools.c').read().decode()
    # Keep tiny_libmaker's notice, header layout and big-endian index conversion.
    # Its command depends on compiler state and assumes a fresh, short-name archive.
    prefix = tools[:tools.index('/* Returns 1 if s contains')]
    prefix = prefix.replace('#include "tcc.h"', '#include "ar_elf.h"')
    (dest / 'ar.c').write_text(prefix + (HERE / 'ar.c').read_text())


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
