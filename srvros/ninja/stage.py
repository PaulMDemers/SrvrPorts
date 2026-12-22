"""Stage upstream Ninja 1.7.2 for the SrvrOS C++98 developer volume."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
NAME = 'ninja-1.7.2'
SOURCE = HERE.parents[1] / 'upstream/ninja' / (NAME + '.tar.gz')
SHA256 = '2edda0a5421ace3cf428309211270772dd35a91af60c96f93f90df6bc41b16d9'
# Upstream configure.py Unix object list, including the checked-in lexer
# and depfile parser, plus ninja.cc and the release's portable getopt.
UNITS = (
    'build build_log clean clparser debug_flags depfile_parser deps_log '
    'disk_interface edit_distance eval_env graph graphviz lexer line_printer '
    'manifest_parser metrics state util version subprocess-posix ninja'
).split()


def recipe(dest):
    sdk = '/devkit/sdk/bin'
    lines = ['set -e', f'{sdk}/gcc -std=gnu99 -Isrc -c -o getopt.o src/getopt.c']
    objects = []
    for unit in UNITS:
        obj = unit + '.o'
        lines.append(f'{sdk}/g++ -nostdinc++ -fno-threadsafe-statics -DUSE_PPOLL '
                     f'-I../uclibcxx/include -Isrc -c -o {obj} src/{unit}.cc')
        objects.append(obj)
    # Keep the partial links within the guest shell's argument limit.
    groups = []
    for i in range(0, len(objects), 7):
        group = f'part{i}.o'
        groups.append(group)
        lines.append(f'{sdk}/cc -r -o {group} ' + ' '.join(objects[i:i + 7]))
    lines.append(f'{sdk}/g++ -nostdlib++ -o ninja getopt.o ' +
                 ' '.join(groups) + ' ../uclibcxx/libuclibcxx.a')
    if any(len(line) >= 256 or len(line.split()) > 16 for line in lines):
        raise ValueError('guest command size exceeded')
    (dest / 'build.sh').write_text('\n'.join(lines) + '\n')


def stage(dest):
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SHA256:
        raise ValueError('unexpected Ninja release archive digest')
    (dest / 'src').mkdir(parents=True, exist_ok=True)
    wanted = {'COPYING', 'README', 'src/getopt.c'}
    wanted.update(f'src/{unit}.cc' for unit in UNITS)
    with tarfile.open(SOURCE) as tar:
        for member in tar:
            if not member.isfile():
                continue
            rel = Path(member.name).relative_to(NAME)
            if str(rel) in wanted or (rel.parent == Path('src') and rel.suffix == '.h'):
                (dest / rel).write_bytes(tar.extractfile(member).read())
                wanted.discard(str(rel))
    if wanted:
        raise ValueError(f'missing Ninja sources {wanted}')
    subprocess.run(['patch', '--batch', '--fuzz=0', '-s', '-p1',
                    '-i', HERE / 'srvros.patch'], cwd=dest, check=True)
    for name in ('smoke.sh', 'build.ninja', 'hello.c'):
        shutil.copyfile(HERE / name, dest / name)
    recipe(dest)


if __name__ == '__main__':
    stage(Path(sys.argv[1]).resolve())
