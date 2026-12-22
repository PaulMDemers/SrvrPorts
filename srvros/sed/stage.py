"""Stage the standalone GNU sed developer-volume profile. Leave gsed untouched."""
import hashlib
from pathlib import Path
import shutil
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
            if name == 'lib/regex.c':
                # Always use the bundled regex engine, even with SDK paths first.
                data = data.replace(b'#include <regex.h>', b'#include "regex.h"')
            elif name == 'lib/regex_internal.c':
                # Empty DFA node sets still require storage. GNU regex
                # diagnoses SrvrOS malloc(0) returning NULL as exhaustion.
                data = data.replace(b'  set->alloc = size;',
                                    b'  if (size == 0) size = 1;\n  set->alloc = size;')
            elif name in ('lib/getopt.c', 'sed/fmt.c'):
                data = b'#include <string.h>\n' + data
            elif name == 'lib/utils.c':
                data = b'#include <unistd.h>\n' + data
            elif name == 'sed/compile.c':
                # SrvrOS stdio uses the standard default text mode.
                data = data.replace(b'ck_fopen(cmdfile, "rt", true)',
                                    b'ck_fopen(cmdfile, "r", true)')
            elif name == 'sed/sed.c':
                # Accept both modern -E and this release's -r for extended REs.
                data = data.replace(b'SHORTOPTS "snr', b'SHORTOPTS "snEr')
                data = data.replace(b"case 'r':", b"case 'E':\n\tcase 'r':")
            output = Path(name).name.replace('regex_.h', 'regex.h')
            (dest / output).write_bytes(data)
    for path in (HERE / 'devkit').iterdir():
        if path.is_file():
            shutil.copyfile(path, dest / path.name)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
