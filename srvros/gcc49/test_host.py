"""Check the C++98 bootstrap recipes with the exact GNU release archive."""
from pathlib import Path
import argparse
import os
import subprocess
import sys
import tempfile

from bridge import GROUPS, HERE, profile
from stage import select, verify


def check(work):
    cfg = profile()
    subprocess.run([sys.executable, '-B', HERE/'bridge.py'], cwd=work, check=True)
    subprocess.run([sys.executable, '-B', HERE/'headers.py'], cwd=work, check=True)
    gcc = work.parent/'gcc49/gcc'
    gathered = subprocess.check_output(['awk', '-f', gcc/'opt-gather.awk',
                                         *(gcc/name for name in cfg['options'])],
                                        env={**os.environ, 'LC_ALL':'C'})
    if gathered != (work/'optionlist').read_bytes():
        raise ValueError('option order differs from GCC')
    for path in work.glob('*.args'):
        args = path.read_text().splitlines()
        if args[0] not in ('./old-c', './old-cxx') or len(args) >= 112:
            raise ValueError('unexpected compiler arguments '+path.name)
        if args[0] == './old-cxx' and '-std=gnu++98' not in args:
            raise ValueError('bridge requires newer C++')
    for link in work.glob('*.link'):
        paths = link.read_text().splitlines()
        for name in ('crt.o', 'libc.a'):
            if paths.count('/fat/sdk/lib/' + name) != 1:
                raise ValueError('expected a live SDK input in ' + link.name)
    for group in ('cc1','cc1plus'):
        paths = (work/(group+'.link')).read_text().splitlines()
        for key in ('backend','front', group):
            for i in range(len(cfg[key])):
                if paths.count(f'{key}-{i}.o') != 1:
                    raise ValueError('incorrect compiler inputs for '+group)
    for path in work.glob('*.sh'):
        subprocess.run(['sh', '-n', path], check=True)
        for line in path.read_text().splitlines():
            if not line.startswith('./native '):
                continue
            _,args,src,obj = line.split()
            if not (work/args).is_file() or not obj.endswith('.o'):
                raise ValueError(line)
            if src.startswith('../gcc49/') and not (work/src).is_file():
                raise ValueError('unstaged source '+src)
    print('GCC49_PROFILE_OK', sum(len(cfg[k]) for k in GROUPS), 'compiler units')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('unpack', type=Path, help='host version of the SrvrOS archive tool')
    args = parser.parse_args()
    verify(args.archive)
    manifest = HERE/'live.files'
    if select(args.archive) != manifest.read_text():
        raise ValueError('bridge input selection changed')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run([args.unpack.resolve(), '--strip-components=1', '--files-from='+str(manifest),
                        args.archive.resolve(), root/'gcc49'], check=True)
        (root/'port').mkdir()
        (root/'port/hosted.h').write_bytes((HERE.parent/'gcc14/hosted.h').read_bytes())
        (root/'bridge').mkdir()
        check(root/'bridge')
