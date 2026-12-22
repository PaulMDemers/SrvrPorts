"""Prepare the Samurai Ninja-file runner for native SrvrOS cc."""
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / 'upstream/samurai/samurai-1.3.tar.gz'
DIGEST = '1bc020a9e133432df51911ac71cc34322f828934d9a2282ba2916d88c15976af'


def stage(dest):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected Samurai source digest')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE) as src:
        for member in src:
            name = member.name.removeprefix('samurai-1.3/')
            if member.isfile() and '/' not in name and (
                    name.endswith(('.c', '.h')) or name in ('LICENSE', 'samu.1')):
                (dest / name).write_bytes(src.extractfile(member).read())
    for name in ('deps.c', 'log.c'):
        path = dest / name
        path.write_text(path.read_text().replace('#include <stdio.h>', '#include <stdio.h>\n#include <unistd.h>'))
    # A new .ninja_deps log copies zero previous entries. SrvrOS permits
    # malloc(0) to return NULL, which Samurai treats as an allocation error.
    # Keep the upstream multiplication overflow check for nonempty arrays.
    path = dest / 'util.c'
    text = path.read_text().replace('p = malloc(n);', 'p = malloc(n ? n : 1);')
    path.write_text(text.replace('return realloc(p, n * m);',
                                 'return realloc(p, n && m ? n * m : 1);'))
    path = dest / 'build.c'
    text = path.read_text().replace('"/bin/sh"', 'SAMU_SHELL')
    text = text.replace('"received signal: %s", strsignal(sig)', '"received signal: %d", sig')
    # No /dev/null on the bootstrap image. Supply exactly EOF on stdin
    # to non-console jobs via a pipe whose writer is already closed.
    text = text.replace('\tint fd[2];', '\tint fd[2], input[2] = {-1, -1};')
    start = text.index('\t\tif ((errno = posix_spawn_file_actions_addopen(')
    end = text.index('\t\tif ((errno = posix_spawn_file_actions_adddup2(', start)
    text = text[:start] + (HERE / 'stdin.inc').read_text() + text[end:]
    cleanup = 'posix_spawn_file_actions_destroy(&actions);'
    if text.count(cleanup) != 2:
        raise ValueError('unexpected Samurai job cleanup')
    text = text.replace(cleanup, cleanup + '\n\tif (input[0] >= 0) close(input[0]);')
    path.write_text('#ifndef SAMU_SHELL\n#define SAMU_SHELL "/fat/bin/sh"\n#endif\n' + text)
    # A single default job conserves guest process and memory slots. -j still works.
    path = dest / 'samu.c'
    text = path.read_text()
    start = text.index('\tif (!buildopts.maxjobs) {')
    end = text.index('\tbuildopts.statusfmt', start)
    path.write_text(text[:start] + '\tif (!buildopts.maxjobs)\n\t\tbuildopts.maxjobs = 1;\n\n' + text[end:])
    for name in ('build.sh', 'smoke.sh', 'build.ninja', 'hello.c'):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
