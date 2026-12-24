"""Check guest configuration and release selection without a VM."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from recognizer import PARTS
from stage import required, stage
from target import HERE, LANGUAGES, read


def check(src, work):
    cfg = read()
    for name in required(cfg):
        if not (src / name).is_file():
            raise ValueError('missing input ' + name)
    (work.parent / 'src').symlink_to(src)
    (work.parent / 'sdk/lib').mkdir(parents=True)
    (work.parent / 'sdk/lib/app.ld').write_text('. = 0x500000;\n*(.rodata*)\n*(.data*)\n')
    work.mkdir()
    subprocess.run([sys.executable, '-B', HERE / 'configure.py'], cwd=work, check=True)
    inputs = [src / 'gcc' / (opt + suffix)
              for suffix in ('', '.urls') for opt in cfg['options']]
    upstream = subprocess.check_output(
        ['awk', '-f', src / 'gcc/opt-gather.awk'],
        input=b''.join(path.read_bytes() + b'\n' for path in inputs),
        env={**os.environ, 'LC_ALL': 'C'})
    if (work / 'optionlist').read_bytes() != upstream:
        raise ValueError('GCC option ordering changed')
    for group in ('cc1', 'cc1plus'):
        link = (work / (group + '.link')).read_text().splitlines()
        for part in ('backend', 'front', group):
            for i, name in enumerate(cfg[part]):
                objects = ([f'recognizer-{n}.o' for n in range(PARTS)] if name == 'insn-recog.cc'
                           else [f'{part}-obj/{i}.o'])
                if any(link.count(obj) != 1 for obj in objects):
                    raise ValueError(f'incorrect link inputs for {group}')
    for path in work.glob('*.list'):
        if path.name == 'gtyp-input.list':
            continue
        lines = path.read_text().splitlines()
        if not 2 <= len(lines) <= 10:
            raise ValueError(str(path))
        for line in lines:
            obj, flags, source = line.split(' ')
            if not (work / flags).is_file() or not obj.endswith('.o') or not source:
                raise ValueError(line)
    print('GCC14_PROFILE_OK', sum(len(cfg[group]) for group in LANGUAGES), 'compiler units')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path, help='verified source archive or staged directory')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        source = args.release.resolve()
        if not source.is_dir():
            source = Path(tmp) / 'release'
            stage(args.release, source)
        check(source, Path(tmp) / 'work')
