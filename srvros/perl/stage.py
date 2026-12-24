"""Prepare native miniperl and static Perl sources for the SrvrOS developer volume."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
VERSION = 'perl-5.38.5'
ARCHIVE = HERE.parents[1] / 'upstream/perl' / (VERSION + '.tar.xz')
DIGEST = '293efd3c7d100c470624a56a18f85fd656207bf124460e76709d94b8bae14422'
MODULES = '''cpan/ExtUtils-Constant cpan/File-Path cpan/File-Temp cpan/Getopt-Long cpan/Scalar-List-Utils
cpan/Text-ParseWords cpan/Text-Tabs cpan/parent cpan/version dist/Carp dist/Exporter
dist/ExtUtils-ParseXS dist/FindBin dist/IO dist/PathTools ext/File-Find dist/base dist/constant'''.split()
EXTRA = {
    'cpan/Scalar-List-Utils/ListUtil.xs': 'ListUtil.xs',
    'cpan/Scalar-List-Utils/multicall.h': 'multicall.h',
    'dist/ExtUtils-ParseXS/lib/ExtUtils/xsubpp': 'xsubpp',
    'dist/PathTools/Cwd.pm': 'lib/Cwd.pm',
    'dist/Data-Dumper/Dumper.pm': 'lib/Data/Dumper.pm',
    'dist/IO/IO.pm': 'lib/IO.pm',
    'dist/IO/IO.xs': 'IO.xs',
    'ext/File-Glob/Glob.xs': 'Glob.xs',
    'ext/File-Glob/Glob.pm': 'lib/File/Glob.pm',
    'ext/File-Glob/bsd_glob.c': 'bsd_glob.c',
    'ext/File-Glob/bsd_glob.h': 'bsd_glob.h',
    'ext/File-Glob/Makefile.PL': 'Glob.PL',
    'ext/Errno/Errno_pm.PL': 'Errno.PL',
    'ext/Fcntl/Fcntl.xs': 'Fcntl.xs',
    'ext/Fcntl/Fcntl.pm': 'lib/Fcntl.pm',
    'ext/Fcntl/Makefile.PL': 'Fcntl.PL',
    'ext/re/re.pm': 'lib/re.pm',
    'lib/ExtUtils/typemap': 'lib/ExtUtils/typemap',
}


def output_name(name):
    if name in EXTRA:
        return EXTRA[name]
    if '/' not in name and (name.endswith(('.c', '.h', '.inc')) or name in (
            'Artistic', 'Copying', 'README', 'config_h.SH', 'uconfig64.sh', 'configpm',
            'myconfig.SH', 'perly.tab', 'perly.act')):
        return name
    if name.endswith('.pm'):
        if name.startswith('lib/') and ('/' not in name[4:] or
                name.split('/')[1] in ('Class', 'File', 'Tie', 'warnings', 'overload')):
            return name
        for prefix in MODULES:
            if name.startswith(prefix + '/lib/'):
                return name[len(prefix) + 1:]
    return None


def configuration(dest):
    # Use the release's 64-bit micro configuration as a cross-compilation
    # baseline. Keep assignments quoted for Config.pm's own parser.
    values = {}
    for line in (HERE / 'sdk.sh').read_text().splitlines():
        key, value = line.split('=', 1)
        values[key] = value.strip("'")
    lines = (dest / 'uconfig64.sh').read_text().splitlines()
    lines = [s for s in lines if s.partition('=')[0] not in values]
    lines += [f"{k}='{v}'" for k, v in values.items()]
    (dest / 'config.sh').write_text('\n'.join(lines) + '\n')
    subprocess.run(['sh', 'config_h.SH'], cwd=dest, check=True,
                   env={'PATH': os.environ['PATH'], 'LC_ALL': 'C'})
    (dest / 'lib/Config_git.pl').write_text("package Config; our $Git_Data = ''; 1;\n")


def patch(dest, filename, old, new):
    path = dest / filename
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f'{filename}: expected one occurrence of {old!r}')
    path.write_text(text.replace(old, new))


def errno_module(dest):
    # Errno_pm.PL normally runs a host C preprocessor. The SDK exports only
    # simple numeric definitions and aliases. Preserve the release's constant
    # installation and tied %! implementation.
    header = HERE.parents[2] / 'userspace/lib/include/errno.h'
    values = {}
    for name, value in re.findall(r'^#define (E\w+) (\w+)$', header.read_text(), re.M):
        values[name] = int(value) if value.isdecimal() else values[value]
    source = (dest / 'Errno.PL').read_text()
    begin = source.index('    );\n    # Generate proxy')
    end = source.index('our %EXPORT_TAGS', begin)
    content = source[source.index('package Errno;'):source.index('\nEDQ', source.index('package Errno;'))]
    content += '\n' + re.search(r'^our \$VERSION = .*?;', source, re.M)[0]
    content += '\nmy %err;\nBEGIN {\n    %err = (\n'
    content += ''.join(f'        {k} => {v},\n' for k, v in values.items())
    content += source[begin:end] + 'our %EXPORT_TAGS = (POSIX => [@EXPORT_OK]);\n'
    content += source[source.index('sub TIEHASH'):source.index('__END__')] + '\n1;\n'
    (dest / 'lib/Errno.pm').write_text(content)


def stage(dest):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected Perl source digest')
    dest.mkdir(parents=True, exist_ok=True)
    sources = []
    with tarfile.open(ARCHIVE) as tar:
        for member in tar:
            if not member.isfile() or not member.name.startswith(VERSION + '/'):
                continue
            name = output_name(member.name[len(VERSION) + 1:])
            if not name:
                continue
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(tar.extractfile(member).read())
            if name.endswith('.c') and name not in (
                    'bsd_glob.c', 'malloc.c', 'vutil.c', 'generate_uudmap.c', 'miniperlmain.c'):
                sources.append(name)
    configuration(dest)
    errno_module(dest)
    # All four modules can use simple XS argument lists. Move the sole
    # inline type into the documented following-line declaration form.
    patch(dest, 'ListUtil.xs', 'openhandle(SV *sv)', 'openhandle(sv)\n    SV *sv')
    patch(dest, 'IO.xs', '#include "ppport.h"', '')
    patch(dest, 'dquote.c', 'char format[] = PERL_DIAG_WARN_SYNTAX',
          'const char *format = PERL_DIAG_WARN_SYNTAX')
    # After a break, TinyCC 0.9.27 gives zero-size slots to locals
    # declared before the next case. Move that label to the opening
    # brace so S_regmatch's ret and re_sv get independent storage.
    gosub = '        case GOSUB: /*    /(...(?1))/   /(...(?&foo))/   */\n'
    patch(dest, 'regexec.c', gosub, '')
    start = '        {\n            SV *ret;\n            REGEXP *re_sv;'
    patch(dest, 'regexec.c', start, gosub + start)
    # Keep upstream miniperl's built-in getcwd. Use the installed source
    # library directly, instead of appending the current directory to @INC.
    patch(dest, 'perl.c', 'S_incpush(aTHX_ STR_WITH_LEN("."), 0);',
          'S_incpush(aTHX_ STR_WITH_LEN(PRIVLIB_EXP), 0);')
    # Preserve the constant-generation sections of both Makefile.PL
    # files. The guest runs these before calling ExtUtils::ParseXS.
    fcntl = dest / 'Fcntl.PL'
    text = fcntl.read_text()
    fcntl.write_text("use ExtUtils::Constant 0.23 'WriteConstants';\n" + text[text.index('my @names'):])
    glob = dest / 'Glob.PL'
    text = glob.read_text()
    glob.write_text("use ExtUtils::Constant 0.23 'WriteConstants';\n" +
                    "WriteConstants(C_FILE => 'glob-c.inc', XS_FILE => 'glob-xs.inc',\n" +
                    text.split('WriteConstants(', 1)[1])
    patch(dest, 'Glob.xs', 'const-c.inc', 'glob-c.inc')
    patch(dest, 'Glob.xs', 'const-xs.inc', 'glob-xs.inc')
    main = (dest / 'miniperlmain.c').read_text()
    marker = '    dXSUB_SYS;'
    if main.count(marker) != 1:
        raise SystemExit('unexpected miniperlmain entry point')
    (dest / 'perlmain.c').write_text(main.replace(marker, marker + '''
    EXTERN_C void boot_List__Util(pTHX_ CV *);
    EXTERN_C void boot_File__Glob(pTHX_ CV *);
    EXTERN_C void boot_IO(pTHX_ CV *);
    EXTERN_C void boot_Fcntl(pTHX_ CV *);
    newXS("List::Util::bootstrap", boot_List__Util, __FILE__);
    newXS("File::Glob::bootstrap", boot_File__Glob, __FILE__);
    newXS("IO::bootstrap", boot_IO, __FILE__);
    newXS("Fcntl::bootstrap", boot_Fcntl, __FILE__);'''))
    shutil.copyfile(HERE / 'XSLoader.pm', dest / 'lib/XSLoader.pm')
    shutil.copyfile(HERE / 'POSIX.pm', dest / 'lib/POSIX.pm')
    # Keep version-matched C source only as a reference. The actual
    # build compiles the regenerated files produced by miniperl.
    generated = HERE / 'generated'
    for line in (generated / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split()
        data = (generated / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'unexpected generated XS source digest: {name}')
        (dest / name).write_bytes(data)
    for name in ('smoke.sh', 'smoke.pl', 'generate-xs.pl', 'regenerate-xs.sh',
                 'xs-probe.pl', 'xs-probe.sh'):
        shutil.copyfile(HERE / name, dest / name)

    sources.sort()
    lines = ['set -e', 'cc=/build/sdk/bootstrap/workcc', '$cc -o generate generate_uudmap.c',
             './generate uudmap.h bitcount.h mg_data.h']
    flags = '-DPERL_CORE -DPERL_IS_MINIPERL -DNO_MATHOMS -I.'
    objects = []
    for src in sources:
        obj = src[:-2] + '.o'
        lines.append(f'$cc {flags} -c -o {obj} {src}')
        objects.append(obj)
    groups = []
    for i in range(0, len(objects), 9):
        group = 'core%d.o' % (i // 9)
        lines.append(f'$cc -r -o {group} ' + ' '.join(objects[i:i + 9]))
        groups.append(group)
    core = ' '.join(groups)
    lines += [f'$cc {flags} -o miniperl miniperlmain.c {core}', 'echo MINIPERL_BUILT',
              './miniperl -Ilib -I. configpm --no-glossary',
              './miniperl -Ilib Fcntl.PL',
              './miniperl -Ilib Glob.PL',
              'sh regenerate-xs.sh',
              '$cc -I. -DNO_MATHOMS -r -o extensions.o regenerated/Fcntl.c regenerated/ListUtil.c regenerated/IO.c regenerated/Glob.c bsd_glob.c',
              f'$cc {flags} -c -o perlmain.o perlmain.c',
              f'$cc -o perl perlmain.o extensions.o {core}', 'echo PERL_BUILT']
    if any(len(line) >= 256 or len(line.split()) >= 16 for line in lines):
        raise SystemExit('oversize shell command')
    (dest / 'build.sh').write_text('\n'.join(lines) + '\n')
    (dest / 'sources').write_text('\n'.join(sources) + '\n')


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
