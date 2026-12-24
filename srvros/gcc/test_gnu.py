"""Exercise the GNU tool path with native Linux tools or a prepared cross SDK."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from guest import HERE, app_script


def linux_sdk(sdk):
    # This small Linux runtime lets us run the exact static images from gld.
    # Never run a real SrvrOS executable on the host.
    for name in ('bin', 'gcc', 'include', 'lib'):
        (sdk / name).mkdir(parents=True)
    for cc, name in [('gcc', 'cc1'), ('g++', 'cc1plus')]:
        program = subprocess.check_output([cc, '-print-prog-name=' + name], text=True).strip()
        (sdk / 'gcc' / name).symlink_to(program)
    for name, tool in [('gas', 'as'), ('gld', 'ld.bfd'), ('addr2line', 'addr2line')]:
        (sdk / 'bin' / name).symlink_to(shutil.which(tool))
    (sdk / 'gcc/app.ld').write_text(app_script())
    (sdk / 'include/stdio.h').write_text('int puts(const char *);\n')
    for name, source in [('lib/crt.o', '''
            .text
            .globl _start
        _start:
            call main
            mov %eax,%edi
            mov $60,%eax
            syscall
            .data
            .long 1
            .section .tbss,"awT",@nobits
            .space 32
        '''), ('puts.o', '.globl puts\nputs: xor %eax,%eax\nret\n'), ('gcc/support.o', '')]:
        subprocess.run(['as', '--64', '-o', sdk / name], input=source, text=True, check=True)
    subprocess.run(['ar', 'rcs', sdk / 'lib/libc.a', sdk / 'puts.o'], check=True)
    subprocess.run(['ar', 'rcs', sdk / 'lib/libsrvrui.a'], check=True)


def check_image(path, tls=True):
    with path.open('rb') as stream:
        header = stream.read(64)
        assert header[:7] == b'\x7fELF\x02\x01\x01'
        assert struct.unpack_from('<HH', header, 16) == (2, 62)
        entry, offset = struct.unpack_from('<QQ', header, 24)
        stride, count = struct.unpack_from('<HH', header, 54)
        stream.seek(offset)
        segments = [struct.unpack_from('<IIQQQQQQ', stream.read(stride)) for _ in range(count)]
    # The SDK maps FILEHDR and PHDRS on the page before .text and
    # reserves a read-only PT_GNU_EH_FRAME even for no-unwind programs.
    assert [s[:2] for s in segments] == [(1, 5), (1, 4), (1, 6), (7, 4), (0x6474e550, 4)]
    assert segments[0][2:4] == (0, 0xfff000)
    assert 0x1000000 <= entry < segments[0][3] + segments[0][5]
    assert all(s[7] == 4096 and s[3] % 4096 == s[2] % 4096 for s in segments[:3])
    assert not segments[3][5] and segments[3][6] <= 4096
    assert bool(segments[3][6]) == tls


def check(work, cross, live):
    sdk = cross or work / 'sdk'
    if not cross:
        linux_sdk(sdk)
    flags = []
    if live:
        # The GNU tools and front ends live on /out. A link must pick up
        # crt.o and the runtime archives from the independent /fat SDK.
        prefix = work / 'out/local'
        (prefix / 'lib').mkdir(parents=True)
        (prefix / 'bin').symlink_to(sdk / 'bin')
        (prefix / 'lib/gcc').symlink_to(sdk / 'gcc')
        (prefix / 'libexec').mkdir()
        (prefix / 'libexec/gcc').symlink_to(sdk / 'gcc')
        (work / 'fat').mkdir()
        (work / 'fat/sdk').symlink_to(sdk)
        flags = ['-DSRVRPORTS', f'-DSRVROS_FS_ROOT="{work}"']
        env = {k: v for k, v in os.environ.items() if not k.startswith('SRVROS_')}
    else:
        env = dict(os.environ, SRVROS_GCC_ROOT=str(sdk / 'gcc'),
                   SRVROS_INCLUDE=str(sdk / 'include'), SRVROS_GNU_SDK=str(sdk))

    def run(*args):
        return subprocess.check_output(args, cwd=work, env=env, text=True, timeout=120)

    for name in ('gnu.c', 'gnu.cpp', 'gnu.h', 'probe.cpp', 'probe.c', 'multiply.c'):
        shutil.copyfile(HERE / name, work / name)
    run('cc', '-O2', '-Wall', '-Wextra', '-Werror', *flags, '-o', 'gcc', HERE / 'driver.c')
    (work / 'g++').hardlink_to(work / 'gcc')
    c, cpp = ('./gcc', '-fuse-ld=bfd'), ('./g++', '-fuse-ld=bfd')
    run(*c, '-g', '-MMD', '-MF', 'gnu.d', '-MQ', 'gnu.o', '-c', 'gnu.c', '-o', 'gnu.o')
    assert (work / 'gnu.d').read_text().strip() == 'gnu.o: gnu.c gnu.h'
    addr = sdk / 'bin/addr2line'
    assert run(addr, '-fs', '-j', '.text', '-e', 'gnu.o', '0').splitlines() == ['multiply', 'gnu.c:4']
    run(*c, '-o', 'gnu-c', 'gnu.o')
    run(*c, '-O2', '-DEXTERNAL', '-o', 'gnu-multi', 'probe.c', 'multiply.c')
    run(*cpp, '-O2', '-g', '-o', 'gnu-cxx', 'gnu.cpp' if cross else 'probe.cpp')
    for executable in ('gnu-c', 'gnu-multi', 'gnu-cxx'):
        check_image(work / executable)
        assert not list(work.glob(executable + '.*'))
        if not cross:
            run('./' + executable)
    (work / 'provider.c').write_text('int offset = 2; int plus(int a,int b) {return a+b;}\n')
    (work / 'client.c').write_text('extern int offset, plus(int,int);\n'
                                   'int adjust(int a) {return plus(a,offset);}\n')
    run(*c, '-shared', '-o', 'provider.so', 'provider.c')
    run(*c, '-fPIC', '-c', '-o', 'client.o', 'client.c')
    run(*c, '-shared', '-o', 'client.so', 'client.o', './provider.so')
    dynamic = run('readelf', '-dWr', 'client.so')
    assert '[provider.so]' in dynamic and '[client.so]' in dynamic and 'TEXTREL' not in dynamic
    assert 'R_X86_64_GLOB_DAT' in dynamic and 'R_X86_64_JUMP_SLOT' in dynamic
    for library in ('provider.so', 'client.so'):
        path = work / library
        assert struct.unpack_from('<HH', path.read_bytes(), 16) == (3, 62)
        assert not path.stat().st_mode & 0o111
    (work / 'minimal.c').write_text('int main(void) { return 0; }\n')
    run(*c, '-o', 'minimal', 'minimal.c')
    check_image(work / 'minimal')
    (work / 'minimal.s').write_text('.text\n.globl _start\n_start: ret\n')
    run(*c, '-nostdlib', '-o', 'bare', 'minimal.s')
    check_image(work / 'bare', tls=False)
    run(*c, '-MD', '-MTliteral', '-MP', '-MFfull.d', '-c', 'gnu.c', '-o', 'full.o')
    rule = (work / 'full.d').read_text()
    assert 'literal:' in rule and 'stdio.h' in rule and '\ngnu.h:' in rule
    run(*c, '-MMD', '-c', 'gnu.c', '-o', 'quoted $target.o')
    assert (work / 'quoted $target.d').read_text().strip() == r'quoted\ $$target.o: gnu.c gnu.h'
    (work / 'big.S').write_text('#ifndef __ASSEMBLER__\n#error missing CPP\n#endif\n'
                                '#include "gnu.h"\n.section .rodata\n.space SIZE\n')
    run(*c, '-DSIZE=16777216', '-MMD', '-c', 'big.S')
    assert (work / 'big.d').read_text().strip() == 'big.o: big.S gnu.h'
    run(*c, '-o', 'large', 'gnu.o', 'big.o')
    assert (work / 'large').stat().st_size > (work / 'big.o').stat().st_size > 16777216
    check_image(work / 'large')
    symbol = next(line.split()[0] for line in run('nm', 'large').splitlines()
                  if line.endswith(' T multiply'))
    assert run(addr, '-fs', '-e', 'large', symbol).splitlines() == ['multiply', 'gnu.c:4']
    if not cross:
        run('./large')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', type=Path, help='cross SDK with Linux-hosted GNU tools')
    args = parser.parse_args()
    for live in (False, True):
        with tempfile.TemporaryDirectory() as folder:
            check(Path(folder), args.sdk.resolve() if args.sdk else None, live)
    print('GNU driver cross-link checks passed' if args.sdk else 'GNU driver Linux checks passed')
