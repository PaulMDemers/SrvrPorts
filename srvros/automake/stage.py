"""Prepare GNU Automake and aclocal scripts and supporting files."""
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / 'upstream/automake/automake-1.17.tar.xz'
DIGEST = '8920c1fc411e13b90bf704ef9db6f29d540e76d232cb3b2c9f4dc4cc599bd990'
COMMANDS = ['aclocal', 'automake']


def stage(dest, prefix='/devkit/sdk'):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected Automake source digest')
    dest.mkdir(parents=True, exist_ok=True)
    bindir = prefix + '/automake'
    share = bindir + '/share'
    values = {
        'VERSION': '1.17', 'APIVERSION': '1.17', 'PACKAGE': 'automake',
        'PACKAGE_BUGREPORT': 'bug-automake@gnu.org', 'RELEASE_YEAR': '2024',
        'PACKAGE_URL': 'https://www.gnu.org/software/automake/',
        'PERL': prefix + '/perl/perl', 'SHELL': prefix + '/bin/dash',
        'datadir': share, 'configure_input': 'SrvrOS static SDK',
        'am_AUTOM4TE': prefix + '/autoconf/autom4te',
        'am_AUTOCONF': prefix + '/autoconf/autoconf',
    }

    def install(name, data):
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    with tarfile.open(ARCHIVE) as src:
        templates = {f'bin/{n}.in': f'scripts/{n}' for n in COMMANDS}
        templates['lib/Automake/Config.in'] = 'share/automake-1.17/Automake/Config.pm'
        for member in src:
            if not member.isfile():
                continue
            name = member.name.removeprefix('automake-1.17/')
            if name in templates:
                data = src.extractfile(member).read()
                for key, value in values.items():
                    data = data.replace(f'@{key}@'.encode(), value.encode())
                install(templates[name], data)
            elif name == 'COPYING':
                install(name, src.extractfile(member).read())
            elif name.startswith('lib/') and not name.endswith(('.mk', '.in', '.tex')):
                install('share/automake-1.17/' + name[4:], src.extractfile(member).read())
            elif name.startswith('m4/') and name.endswith('.m4'):
                install('share/aclocal-1.17/' + name[3:], src.extractfile(member).read())
            elif name == 'm4/acdir/README':
                install('share/aclocal/README', src.extractfile(member).read())
    lines = ['set -e', 'cc=/build/sdk/bootstrap/workcc']
    for name in COMMANDS:
        header = f'#define PERL_PATH "{values["PERL"]}"\n#define SCRIPT_PATH "{bindir}/scripts/{name}"\n'
        (dest / f'{name}.c').write_text(header + (HERE.parent / 'autoconf/launcher.c').read_text())
        lines.append(f'$cc -o {name} {name}.c')
    lines.append('./automake --version')
    (dest / 'build.sh').write_text('\n'.join(lines) + '\n')
    for name in ('smoke.sh', 'configure.ac', 'Makefile.am', 'hello.c'):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == '__main__':
    stage(Path(sys.argv[1]), *sys.argv[2:])
