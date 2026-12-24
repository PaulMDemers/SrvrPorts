"""Build the live recipe on Linux and compare it with the developer disk."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from stage import ARCHIVE, HERE, stage


def check(work, unpack, cc):
    reference = work / 'reference'
    stage(reference)  # Verifies the release digest.
    root = work / 'release'
    subprocess.run([unpack, '--strip-components=1', ARCHIVE, root], check=True)
    tree = root / 'sed'
    recipe = work / 'recipe'
    shutil.copytree(HERE / 'devkit', recipe / 'devkit')
    shutil.copyfile(HERE / 'srvros.patch', recipe / 'srvros.patch')
    script = (HERE / 'live.sh').read_text().replace('/fat/bin/', '/usr/bin/')
    build = recipe / 'devkit/build.sh'
    # This historical release uses declarations with unspecified arguments.
    build.write_text(build.read_text().replace('$cc ', '$cc -std=gnu99 '))
    output = subprocess.check_output(['sh', '-ec', script, 'live.sh', recipe], cwd=root)
    assert b'SED_AUTOTOOLS_OK' in output.splitlines()
    assert b'GNU sed version 4.1.5' in output.splitlines()
    assert (root / 'COPYING').read_bytes() == (reference / 'COPYING').read_bytes()
    for path in reference.glob('*.[ch]'):
        assert (tree / path.name).read_bytes() == path.read_bytes(), path.name
    print('GNU sed live recipe passed')

    if cc:
        # Run only the build commands. Never execute a guest binary on Linux.
        if (cc.parent / 'sdk').is_dir():
            sdk = tree / 'build/ports/tinycc/sdk'
            sdk.parent.mkdir(parents=True)
            sdk.symlink_to(cc.parent / 'sdk', target_is_directory=True)
        for line in (reference / 'build.sh').read_text().splitlines():
            if line.startswith('$cc '):
                subprocess.run([cc, *line.split()[1:]], cwd=tree, check=True)
        binary = (tree / 'sed').read_bytes()
        assert binary[:7] == b'\x7fELF\x02\x01\x01' and binary[16:20] == b'\x02\0\x3e\0'
        print('GNU sed TinyCC cross-link passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--unpack', type=Path, required=True, help='Linux-hosted SrvrOS unpack')
    parser.add_argument('--cc', type=Path, help='optional Linux-hosted SDK compiler')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), args.unpack.resolve(), args.cc.resolve() if args.cc else None)
