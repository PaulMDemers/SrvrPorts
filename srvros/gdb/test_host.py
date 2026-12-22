"""Check file-only GDB against a local x86-64 object with and without DWARF4."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def run(*args):
    result = subprocess.run(args, cwd=work, env=env, capture_output=True)
    if result.returncode:
        sys.stderr.buffer.write(result.stdout + result.stderr)
        result.check_returncode()
    return result.stdout.decode()


with tempfile.TemporaryDirectory() as name:
    work = Path(name)
    env = {'HOME': name, 'PATH': os.environ['PATH'], 'LC_ALL': 'C'}
    run(sys.executable, HERE / 'stage.py', work)
    # GCC 14+ diagnoses old-style declarations in the bundled readline.
    # Keep the C89 declarations here rather than changing the guest build.
    flags = ['-std=gnu99', '-D_GNU_SOURCE', '-fcommon', '-Wno-error=implicit-int',
             '-Wno-error=implicit-function-declaration', '-Wno-error=incompatible-pointer-types',
             '-Wno-error=int-conversion']
    for line in (work / 'build.sh').read_text().splitlines():
        if line.startswith('$cc '):
            args = line.split()[1:]
            libs = ['-lm'] if args[:2] == ['-o', 'gdb'] else []
            run('gcc', *flags, *args, *libs)
    for dwarf in (False, True):
        run('gcc', '-gdwarf-4' if dwarf else '-g0', '-c', '-o', 'probe.o', 'probe.c')
        extra = ['-ex', 'info line srvr_square'] if dwarf else []
        out = run('./gdb', '-nx', '-batch', '-x', 'smoke.gdb', *extra, 'probe.o')
        if not all(s in out for s in ['Symbol "srvr_square"', 'imul', 'End of assembler dump.',
                                      'GDB_SCRIPT_OK 42']):
            raise RuntimeError(out)
        if dwarf and 'Line 2 of "probe.c"' not in out:
            raise RuntimeError(out)
        print(out, end='')
