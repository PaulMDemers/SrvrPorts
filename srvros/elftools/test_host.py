"""Standalone host checks with GNU binutils and the optional staged NASM tree."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run(*args, fail=False):
    p = subprocess.run(args, cwd=work, env=dict(os.environ, LC_ALL='C'),
                       text=True, capture_output=True)
    if p.returncode != (1 if fail else 0):
        raise SystemExit(f'{args}: {p.returncode}\n{p.stdout}\n{p.stderr}')
    return p.stdout


def elf(*args, **kwargs):
    return run('./elftools', *args, **kwargs)


with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    run(sys.executable, Path(__file__).resolve().with_name('stage.py'), work)
    run('cc', '-Wall', '-Wextra', '-Werror', '-o', 'elftools', 'elftools.c')
    (work / 'sample.S').write_text("""
.text
.globl _start
_start:
    mov $42, %eax
    ret
.data
.globl marker
marker:
    .long 123
.bss
    .space 8
""")
    (work / 'ref.c').write_text('extern int marker; int read_marker(void) {return marker;}')
    run('cc', '-c', 'sample.S', 'ref.c')
    run('ld', '-static', '-o', 'sample', 'sample.o')
    shutil.copyfile(work / 'ref.o', work / 'long_member_filename.o')
    run('ar', 'rcs', 'lib.a', 'sample.o', 'long_member_filename.o')
    for flags, file in [('-g', 'sample.o'), ('-u', 'ref.o'), ('-Ag', 'lib.a')]:
        assert elf('nm', flags, file).split() == run('nm', flags, file).split()
    for file in ['sample.o', 'sample', 'ref.o', 'lib.a']:
        assert elf('size', file).split() == run('size', file).split()
    assert 'section\tsize\taddr' in elf('size', '-A', 'sample.o')
    info = elf('readelf', '-a', 'ref.o')
    assert 'ELF64' in info and 'R_X86_64_' in info and 'UND marker' in info
    assert 'b82a0000' in elf('objdump', '-s', '-j', '.text', 'sample.o')
    assert 'read_marker' in elf('objdump', '-tr', 'ref.o')
    if len(sys.argv) == 2:
        nasm = Path(sys.argv[1]).resolve()
        run('cc', '-DHAVE_NDISASM', '-DHAVE_CONFIG_H', '-I' + str(nasm),
            '-o', 'objdump', 'elftools.c', 'disasm.c', 'sync.c', 'insnsd.c', nasm / 'insnsb.c',
            'insnsn.c', 'regs.c', 'regdis.c', nasm / 'nasmlib.c')
        assert 'mov eax,0x2a' in run('./objdump', '-d', 'sample.o')
    run('objcopy', '-O', 'binary', 'sample', 'reference')
    elf('objcopy', '-O', 'binary', 'sample', 'raw')
    assert (work / 'raw').read_bytes() == (work / 'reference').read_bytes()
    for args in [('-O', 'binary', '-j', '.text', 'sample.o', 'raw'),
                 ('--dump-section', '.text=raw', 'sample.o')]:
        elf('objcopy', *args)
        assert (work / 'raw').read_bytes() == bytes.fromhex('b82a000000c3')
    elf('strip', '-o', 'mini', 'sample')
    assert run('readelf', '-lW', 'mini').split(' Section to Segment')[0].strip() == \
        run('readelf', '-lW', 'sample').split(' Section to Segment')[0].strip()
    mini = (work / 'mini').read_bytes()
    assert len(mini) < (work / 'sample').stat().st_size
    assert 'Section headers: 0' in elf('readelf', '-h', 'mini')
    elf('strip', 'mini')
    elf('strip', '-o', 'mini', 'sample.o', fail=True)
    elf('objcopy', '-j', '.absent', '-O', 'binary', 'sample', 'mini', fail=True)
    elf('objcopy', '-j', '.text', '-O', 'binary', 'sample', 'sample', fail=True)
    bad = bytearray((work / 'sample').read_bytes())
    bad[40:48] = b'\xff' * 8
    (work / 'bad').write_bytes(bad)
    elf('strip', '-o', 'mini', 'bad', fail=True)
    (work / 'bad').write_bytes((work / 'lib.a').read_bytes()[:-3])
    elf('nm', 'bad', fail=True)
    assert (work / 'mini').read_bytes() == mini
    print('ELF utilities host checks passed')
