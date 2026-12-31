"""Check guest configuration and release selection without a VM."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from recognizer import PARTS
from stage import hosted_inputs, required, stage
import stdcxx
from target import HERE, LANGUAGES, read


def check(src, work):
    cfg = read()
    for name in required(cfg):
        if not (src / name).is_file():
            raise ValueError('missing input ' + name)
    (work.parent / 'src').symlink_to(src)
    (work.parent / 'sdk/lib').mkdir(parents=True)
    (work.parent / 'sdk/lib/app.ld').write_text('. = 0x500000;\n*(.rodata*)\n*(.data*)\nKEEP(*(.eh_frame))\n')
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
    bridge = work.parent / 'bridge-check'
    bridge.mkdir()
    subprocess.run([sys.executable, '-B', HERE / 'configure.py', '--bridge'], cwd=bridge, check=True)
    for path in bridge.iterdir():
        if path.suffix in ('.sh', '.args', '.link') and 'clang' in path.read_text():
            raise ValueError('unexpected seed in ' + path.name)
        if path.suffix == '.args':
            options = path.read_text().splitlines()
            if options[0] not in ('../bridge/cc1', '../bridge/cc1plus'):
                raise ValueError('wrong bootstrap compiler ' + options[0])
            if options[0] == '../bridge/cc1plus' and '-std=gnu++11' not in options:
                raise ValueError('incorrect bootstrap dialect')
    print('GCC14_PROFILE_OK', sum(len(cfg[group]) for group in LANGUAGES), 'compiler units')


def check_rebuild(src, work):
    for name in hosted_inputs():
        if not (src / name).is_file():
            raise ValueError('missing runtime input ' + name)
    # Check the installation and all generated compiler commands without
    # executing a target binary or using a host compiler's system headers.
    subprocess.run([sys.executable, '-B', HERE / 'stdcxx.py'], cwd=work, check=True)
    cfg = stdcxx.read()
    paths = [line.split()[0] for line in cfg['headers']]
    if len(set(paths)) != len(paths) or any(not (work / 'cxx' / p).is_file() for p in paths):
        raise ValueError('missing or repeated installed header')
    lines = (work / 'std.sh').read_text().splitlines()
    commands = [s.split() for s in lines if s.startswith('./native ')]
    expected = [row.split()[0] for row in cfg['units']]
    if [cmd[2].removeprefix('../src/libstdc++-v3/') for cmd in commands
            if cmd[3].startswith('std')] != expected:
        raise ValueError('incorrect libstdc++ source selection')
    for _, profile, path, obj in commands:
        if not (work / path).is_file() or not obj.endswith('.o'):
            raise ValueError(path)
        options = (work / profile).read_text().splitlines()
        if options[0] not in ('../work/cc1', '../work/cc1plus') or len(options) >= 112:
            raise ValueError(profile)
    stage2 = work.parent / 'stage2'
    stage2.mkdir()
    subprocess.run([sys.executable, '-B', HERE / 'configure.py', '--rebuild'], cwd=stage2, check=True)
    for script in stage2.glob('*.sh'):
        if 'clang' in script.read_text():
            raise ValueError('seed still referenced in ' + script.name)
    for group in ('backend', 'front', 'cc1', 'cc1plus'):
        args = (stage2 / (group + '.args')).read_text().splitlines()
        if args[0] != '../work/cc1plus' or '--param=ggc-min-expand=15' not in args:
            raise ValueError('incorrect rebuild profile for ' + group)
    for group in ('cc1', 'cc1plus'):
        link = (stage2 / (group + '.link')).read_text().splitlines()
        for lib in ('../work/libgcc.a', '../work/libstdc++.a'):
            if link.count(lib) != 1:
                raise ValueError('wrong link inputs for ' + group)
    print('GCC14_REBUILD_PROFILE_OK', len(paths), 'headers', len(expected), 'library sources')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path, help='verified source archive or staged directory')
    parser.add_argument('--rebuild', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        source = args.release.resolve()
        if not source.is_dir():
            source = Path(tmp) / 'release'
            stage(args.release, source, args.rebuild)
            if args.rebuild:
                names = sorted(p.relative_to(source).as_posix()
                               for p in source.rglob('*') if p.is_file())
                if names != (HERE / 'live.files').read_text().splitlines():
                    raise ValueError('live.files differs from the hosted release selection')
        check(source, Path(tmp) / 'work')
        if args.rebuild:
            check_rebuild(source, Path(tmp) / 'work')
