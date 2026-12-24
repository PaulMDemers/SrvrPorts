"""Check all three live recipes against source-only SDK staging, offline."""
import argparse
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

PORTS = Path(__file__).resolve().parents[1]


def check(work, args, name):
    port = PORTS / name
    release = runpy.run_path(str(port / 'fetch.py'))
    archive = release['CACHE']
    if args.archives:
        archive = args.archives / name / release['NAME']
    reference = work / 'reference' / name
    # This checks the pinned digest before handing the archive to unpack.
    subprocess.run([sys.executable, '-B', port / 'stage.py', reference, '--archive', archive],
                   check=True)
    tree = work / name
    manifest = port / 'live.files'
    subprocess.run([args.unpack, '--strip-components=1', '--files-from=' + str(manifest),
                    archive, tree], check=True)
    entries = manifest.read_text().splitlines()
    files = {p.relative_to(tree).as_posix() for p in tree.rglob('*') if p.is_file()}
    assert set(entries) == files and len(entries) == len(files)
    script = port / 'live.sh'
    prepare, sep, _ = script.read_text().partition('sh library.sh\n')
    assert sep
    if args.build:
        out = subprocess.check_output(['sh', script, port], cwd=tree, text=True, timeout=300)
        for marker in ('_SMOKE_OK', '_LIVE_OK'):
            assert name.upper() + marker in out.splitlines(), out
    else:
        subprocess.run(['sh', '-ec', prepare, script, port], cwd=tree, check=True)
    # The live script generates the same translation units and member order.
    # Sibling header paths replace the SDK's installed copies.
    generated = (tree / 'library.sh').read_text().splitlines()
    for line in generated:
        assert len(line) < 255 and len(line.split()) < 16
    commands = [line.replace(' -I../mpfr/src', '').replace(' -I../gmp', '')
                for line in generated[1:]]
    setup = [line for line in prepare.splitlines()
             if line.startswith(('cc -I. -o gen-', './gen-')) and not line.startswith('./gen-recipe')]
    expected = (reference / 'build.sh').read_text().splitlines()[3:]
    assert setup + commands == [line.removeprefix('$') for line in expected]
    generated_files = {'gmp': ['gmp.h', 'gmp-mparam.h', 'alloca.h'],
                       'mpfr': ['src/get_patches.c', 'src/mparam.h'], 'mpc': []}
    for path in generated_files[name] + ['config.h']:
        assert (tree / path).read_bytes() == (reference / path).read_bytes(), path
    for path in entries:
        if (reference / path).is_file():
            assert (tree / path).read_bytes() == (reference / path).read_bytes(), path
    print(name, 'live recipe passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--unpack', type=Path, required=True, help='host-built SrvrOS unpack')
    parser.add_argument('--archives', type=Path, help='directory containing gmp/, mpfr/, mpc/')
    parser.add_argument('--build', action='store_true', help='also compile and run all host probes')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for package in ('gmp', 'mpfr', 'mpc'):
            check(Path(tmp), args, package)
