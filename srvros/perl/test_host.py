"""Run the staged Perl profile with host libc and optionally test GNU generators."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def run(*args, cwd=None):
    result = subprocess.run(args, env=env, cwd=cwd or work, capture_output=True)
    if result.returncode:
        sys.stderr.buffer.write(result.stdout + result.stderr)
        result.check_returncode()
    return result.stdout


def replace(path, original, replacement):
    text = path.read_text()
    if original not in text:
        raise SystemExit(f'missing {original} in {path}')
    path.write_text(text.replace(original, replacement))


with tempfile.TemporaryDirectory() as tmp:
    sdk = Path(tmp)
    env = {'HOME': tmp, 'PATH': os.environ['PATH'], 'LC_ALL': 'C', 'TZ': 'UTC'}
    work = sdk / 'perl'
    run(sys.executable, HERE / 'stage.py', work, cwd=sdk)
    replace(work / 'config.h', '/devkit/sdk/bin/dash', '/bin/sh')
    core = (work / 'sources').read_text().splitlines()
    flags = ['-std=gnu99', '-I.', '-DNO_MATHOMS', '-Wno-attributes']
    run('cc', '-o', 'generate', 'generate_uudmap.c')
    run('./generate', 'uudmap.h', 'bitcount.h', 'mg_data.h')
    run('cc', *flags, '-DPERL_CORE', '-DPERL_IS_MINIPERL', '-c',
        *core, 'miniperlmain.c', 'perlmain.c')
    objects = [name[:-2] + '.o' for name in core]
    run('cc', '-o', 'miniperl', *objects, 'miniperlmain.o', '-lm')
    for line in (work / 'build.sh').read_text().splitlines():
        if line.startswith('./miniperl '):
            run('sh', '-ec', line)
    print(run('sh', 'regenerate-xs.sh').decode(), end='')
    run('cc', *flags, '-o', 'perl', 'perlmain.o', *objects,
        'regenerated/Fcntl.c', 'regenerated/ListUtil.c', 'regenerated/IO.c',
        'regenerated/Glob.c', 'bsd_glob.c', '-lm')
    print(run('sh', 'smoke.sh').decode(), end='')
    if len(sys.argv) == 1:
        sys.exit(0)

    # Mirror the guest search order. Generated configure may re-exec
    # itself through CONFIG_SHELL and search PATH for a bare script name.
    env.update(PERL5LIB=str(work / 'lib'), CONFIG_SHELL='/bin/sh', SHELL='/bin/sh',
               PATH=f"{sdk}/autoconf:{sdk}/automake:{env['PATH']}")
    (sdk / 'm4').mkdir()
    shutil.copy2(sys.argv[1], sdk / 'm4/m4')
    for name in ('autoconf', 'automake'):
        work = sdk / name
        run(sys.executable, HERE.parent / name / 'stage.py', work, sdk, cwd=sdk)
        replace(work / 'build.sh', '/build/sdk/bootstrap/workcc', 'cc')
        # Linux supplies these core commands. Their SrvrOS sources need
        # the guest SDK and get separate command-level tests.
        if name == 'autoconf':
            for helper in ('chmod', 'ls', 'tr'):
                replace(work / 'build.sh', f'$cc -o {helper} {helper}.c', ':')
        run('sh', 'build.sh')
        if name == 'autoconf':
            run('./autoconf', '-o', 'configure', 'configure.ac')
            print(run('sh', './configure').decode(), end='')
        else:
            replace(work / 'Makefile.am', '/devkit/sdk/bin/cc', 'cc')
            run('./aclocal')
            run('./automake', '--add-missing', '--copy')
            run(sdk / 'autoconf/autoconf')
            run('sh', './configure')
            print(run('make', 'check-local').decode(), end='')
