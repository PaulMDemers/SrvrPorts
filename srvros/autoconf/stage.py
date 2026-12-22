"""Install the Perl front ends and source M4 libraries of GNU Autoconf."""
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / 'upstream/autoconf/autoconf-2.72.tar.gz'
DIGEST = 'afb181a76e1ee72832f6581c0eddf8df032b83e2e0239ef79ebedc4467d92d6e'
COMMANDS = ['autoconf', 'autom4te', 'autoheader']


def stage(dest, prefix='/devkit/sdk'):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected Autoconf source digest')
    dest.mkdir(parents=True, exist_ok=True)
    bindir = prefix + '/autoconf'
    values = {
        'VERSION': '2.72', 'PACKAGE_VERSION': '2.72', 'PACKAGE_NAME': 'GNU Autoconf',
        'PACKAGE_STRING': 'GNU Autoconf 2.72', 'PACKAGE_TARNAME': 'autoconf',
        'PACKAGE_BUGREPORT': 'bug-autoconf@gnu.org', 'RELEASE_YEAR': '2023',
        'PACKAGE_URL': 'https://www.gnu.org/software/autoconf/',
        'M4': prefix + '/m4/m4', 'M4_GNU': '--gnu', 'M4_DEBUGFILE': '--error-output',
        'PERL': prefix + '/perl/perl', 'PERL_FLOCK': 'no', 'SHELL': prefix + '/bin/dash',
        'bindir': bindir, 'pkgdatadir': bindir + '/lib', 'configure_input': 'SrvrOS static SDK',
        **{n + '-name': n for n in COMMANDS},
    }

    def install(name, data):
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    with tarfile.open(ARCHIVE) as src:
        templates = {f'bin/{n}.in': f'scripts/{n}' for n in COMMANDS}
        templates.update({'lib/autom4te.in': 'lib/autom4te.cfg', 'lib/version.in': 'lib/version.m4'})
        for member in src:
            if not member.isfile():
                continue
            name = member.name.removeprefix('autoconf-2.72/')
            if name in templates:
                data = src.extractfile(member).read()
                for key, value in values.items():
                    data = data.replace(f'@{key}@'.encode(), value.encode())
                install(templates[name], data)
            elif (name in ('COPYING', 'COPYINGv3', 'COPYING.EXCEPTION')
                  or (name.startswith('lib/') and name.endswith(('.pm', '.m4')))):
                install(name, src.extractfile(member).read())
    lines = ['set -e', 'cc=/build/sdk/bootstrap/workcc']
    # Keep the generator usable when the boot volume predates the
    # userspace flag support needed by configure.
    for helper in ('chmod', 'ls', 'tr'):
        shutil.copyfile(HERE.parents[2] / f'userspace/{helper}/{helper}.c', dest / f'{helper}.c')
        lines.append(f'$cc -o {helper} {helper}.c')
    for name in COMMANDS:
        header = f'#define PERL_PATH "{values["PERL"]}"\n#define SCRIPT_PATH "{bindir}/scripts/{name}"\n'
        (dest / f'{name}.c').write_text(header + (HERE / 'launcher.c').read_text())
        lines.append(f'$cc -o {name} {name}.c')
    # The release's autom4te.cfg automatically selects this frozen
    # state. Build it once with the guest M4 from the staged text sources.
    lines += ['./autoconf --version',
              f'{values["M4"]} --gnu --fatal-warning --nesting-limit=1024 --include=lib '
              '--freeze-state=lib/autoconf/new.m4f lib/m4sugar/m4sugar.m4 '
              'lib/m4sugar/m4sh.m4 lib/autoconf/autoconf.m4',
              'mv lib/autoconf/new.m4f lib/autoconf/autoconf.m4f',
              'echo AUTOCONF_FROZEN']
    (dest / 'build.sh').write_text('\n'.join(lines) + '\n')
    shutil.copyfile(HERE / 'smoke.sh', dest / 'smoke.sh')
    shutil.copyfile(HERE / 'configure.ac', dest / 'configure.ac')


if __name__ == '__main__':
    stage(Path(sys.argv[1]), *sys.argv[2:])
