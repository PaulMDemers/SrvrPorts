"""Stage the standalone GNU sed developer-volume profile. Leave gsed untouched."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / 'upstream/sed/sed-4.1.5.tar.gz'
DIGEST = 'be955bef7a81d69222e929689e0de0ecf64c13dc5b15b2ee5696d5ef66fdeec0'
FILES = {
    'COPYING', 'basicdefs.h', 'README',
    'lib/getopt.c', 'lib/getopt1.c', 'lib/getopt.h',
    'lib/obstack.c', 'lib/obstack.h', 'lib/strverscmp.c', 'lib/strverscmp.h',
    'lib/regex.c', 'lib/regex_.h', 'lib/regcomp.c', 'lib/regexec.c',
    'lib/regex_internal.c', 'lib/regex_internal.h', 'lib/utils.c', 'lib/utils.h',
    'sed/sed.h', 'sed/sed.c', 'sed/compile.c', 'sed/execute.c',
    'sed/fmt.c', 'sed/mbcs.c', 'sed/regexp.c',
}


def stage(dest):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected GNU sed 4.1.5 digest')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE) as archive:
        for member in archive:
            name = member.name.removeprefix('sed-4.1.5/')
            if not member.isfile() or name not in FILES:
                continue
            data = archive.extractfile(member).read()
            output = Path(name).name.replace('regex_.h', 'regex.h')
            (dest / output).write_bytes(data)
    subprocess.run(['patch', '-s', '-p1', '-i', HERE / 'srvros.patch'], cwd=dest, check=True)
    for path in (HERE / 'devkit').iterdir():
        if path.is_file():
            shutil.copyfile(path, dest / path.name)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
