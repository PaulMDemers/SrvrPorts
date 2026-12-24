"""Compare the live recipe to the SDK stage and exercise the live linker on Linux."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from stage import CACHE, HERE, stage
from test_host import TOOLS, check_elf


def compare(work, reference):
    for header in reference.glob('*.h'):
        expected = header.read_text()
        if header.name == 'config.h':
            expected = expected.replace('/devkit/sdk/binutils', '/out/local/lib')
            expected = expected.replace('/devkit/sdk/bin', '/out/local/bin')
        assert (work / header.name).read_text() == expected, header.name
    for path in ('binutils/bucomm.c', 'opcodes/i386-tbl.h'):
        assert (work / path).read_bytes() == (reference / 's' / path).read_bytes(), path

    # Upstream genscripts.sh emits 13 default script variants on the host.
    # Only replace the get_script function body for the live configuration.
    source = 'ld/eelf_x86_64.c'
    text = (reference / 's' / source).read_text()
    start = text.index('\n{', text.index('gldelf_x86_64_get_script (int *isfile)'))
    end = text.index('; }\n', start) + 4
    assert (work / source).read_text() == text[:start] + '\n#include "scripts.h"\n' + text[end:]
    recipe = (work / 'build.sh').read_text().splitlines()
    expected = (reference / 'build.sh').read_text().splitlines()[2:]
    for i, line in enumerate(expected):
        line = line.replace('$cc ', 'cc ').replace(' -Is ', ' ').replace('-Is/', '-I')
        line = line.replace(' s/', ' ')
        for tool in TOOLS:
            line = line.replace(' -o ' + tool + ' ', ' -o bin/' + tool + ' ')
        if line.startswith(('cc -o bin/gas ', 'cc -o bin/gld ')):
            line += ' $BFD_HEAP'
        expected[i] = line
    assert recipe == ['set -e', *expected]
    assert all(len(line) < 255 and len(line.split()) < 16 for line in recipe)


def check_blocks(work):
    config = work / 'config.in'
    original = config.read_bytes()
    prepare = [work / 'prepare', HERE / 'sources']
    # Put the replacement key across the 16 KiB boundary, following lines
    # of the maximum accepted length (511 bytes including the newline).
    prefix = (b'x' * 510 + b'\n') * 32 + b'x' * 24
    config.write_bytes(prefix + b'/devkit/sdk/binutils\n')
    subprocess.run(prepare, cwd=work, check=True)
    assert (work / 'config.h').read_bytes() == prefix + b'/out/local/lib\n'
    for bad in (b'x' * 511 + b'\n', b'missing newline', b'embedded\0nul\n'):
        config.write_bytes(bad)
        result = subprocess.run(prepare, cwd=work, capture_output=True)
        assert result.returncode == 1 and b'template line' in result.stderr
    config.write_bytes(original)
    subprocess.run(prepare, cwd=work, check=True)


def test(root, args):
    reference = root / 'reference'
    stage(reference, args.archive)
    work = root / 'live'
    manifest = HERE / 'live.files'
    files = manifest.read_text().splitlines()
    assert len(files) == len({name.casefold() for name in files})
    subprocess.run([args.unpack, '--strip-components=1', '--files-from=' + str(manifest),
                    args.archive, work], check=True)
    assert set(files) == {str(p.relative_to(work)) for p in work.rglob('*') if p.is_file()}

    # Use the release's dialect and tentative definitions on modern GCC.
    compiler = root / 'cc'
    compiler.write_text('#!/bin/sh\nexec gcc -std=gnu99 -fcommon -D_GNU_SOURCE -no-pie "$@"\n')
    compiler.chmod(0o755)
    env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ['PATH'])
    env.pop('SRVROS_OS', None)
    out = subprocess.check_output(['sh', HERE / 'live.sh', HERE], cwd=work, env=env,
                                  text=True, timeout=300)
    assert out.splitlines()[-6:] == ['srvr_square(int)', 'srvr_square', 'probe.s:5',
                                    'GNU_BINUTILS_OK', 'GNU_MODULE_OK', 'BINUTILS_LIVE_OK'], out
    print(out, end='')
    check_blocks(work)
    compare(work, reference)
    tools = work / 'bin'
    check_elf(tools / 'square.so', 3)
    subprocess.run([tools / 'gld', '-static', '-z', 'max-page-size=4096', '-e', 'srvr_square',
                    '-o', 'static', 'combined.o'], cwd=tools, check=True)
    check_elf(tools / 'static', 2)
    # The matching OS harness also exercises a relocated data pointer and BSS
    # with the actual SrvrOS dlopen implementation on Linux.
    subprocess.run([sys.executable, '-B', HERE.parents[2] / 'tools/test_dlfcn.py',
                    '--gas', tools / 'gas', '--gld', tools / 'gld'], check=True)
    if args.cc:
        cc = args.cc.resolve()
        sdk = work / 'build/ports/tinycc/sdk'
        sdk.parent.mkdir(parents=True)
        sdk.symlink_to(cc.parent / 'sdk', target_is_directory=True)
        for program in ('live', 'check-module'):
            subprocess.run([cc, '-o', program, HERE / (program + '.c')], cwd=work, check=True)
        for line in (work / 'build.sh').read_text().splitlines()[1:]:
            subprocess.run([cc, *line.replace('$BFD_HEAP', '').split()[1:]], cwd=work, check=True)
        for name in TOOLS:
            check_elf(tools / name, 2)
        print('Live Binutils cross-links passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, default=CACHE)
    parser.add_argument('--unpack', type=Path, required=True, help='host-built SrvrOS unpack')
    parser.add_argument('--cc', type=Path, help='optional SrvrOS TinyCC host driver')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        test(Path(folder).resolve(), args)
