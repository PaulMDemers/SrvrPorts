"""Stage Git and zlib, optionally with the small HTTPS transport."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import tarfile

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1] / 'upstream'
VERSION = 'git-1.8.2.3'
DIGEST = '14bae5103524e10407307c18d4702762de46538c03cd8682edeb5b5ffb5265bd'
COMMANDS = '''add apply blame branch cat-file checkout commit config diff diff-files
diff-index diff-tree fmt-merge-msg grep hash-object init log ls-files ls-tree
merge merge-base merge-file merge-recursive mv notes stripspace read-tree reset rev-list rev-parse
rm shortlog show show-ref status tag update-index update-ref version write-tree'''.split()
SKIP = set('''archive archive-tar archive-zip compat/terminal bundle connect connected
credential fetch-pack fsck prompt send-pack server-info sideband
transport transport-helper walker'''.split())
ZLIB = 'adler32 crc32 deflate inffast inflate inftrees trees zutil compress uncompr'.split()


def stage(dest, https=False):
    if https:
        from modern import stage_https
        sources = stage_https(dest, UPSTREAM, COMMANDS)
    else:
        sources = offline(dest)
    zsrc = UPSTREAM / 'zlib'
    zout = dest / 'zlib'
    zout.mkdir(exist_ok=True)
    for path in [*zsrc.glob('*.h'), zsrc / 'LICENSE', *(zsrc / (n + '.c') for n in ZLIB)]:
        shutil.copyfile(path, zout / path.name)
    sources += ['zlib/' + name for name in ZLIB]
    build_script(dest, sources, https)


def offline(dest):
    archive = UPSTREAM / 'git' / (VERSION + '.tar.xz')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected Git digest')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        def read(name):
            return tar.extractfile(VERSION + '/' + name).read().decode()
        makefile = read('Makefile')
        libs = re.findall(r'^(?:LIB|XDIFF)_OBJS \+= ([\w/-]+)\.o$', makefile, re.M)
        sources = ['git'] + ['builtin/' + name for name in COMMANDS
                             if name not in ('status', 'show', 'version', 'init')]
        sources += ['builtin/init-db', 'block-sha1/sha1', 'compat/basename', 'compat/strlcpy']
        sources += [name for name in libs if name not in SKIP]
        wanted = {name + '.c' for name in sources}
        for member in tar:
            name = member.name.removeprefix(VERSION + '/')
            if not member.isfile() or not (name in wanted or name == 'COPYING' or
                    (name.endswith('.h') and name.partition('/')[0] in ('compat', 'xdiff', 'block-sha1')) or
                    (name.endswith('.h') and '/' not in name)):
                continue
            path = dest / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(tar.extractfile(member).read())
            wanted.discard(name)
        if wanted:
            raise SystemExit(f'missing sources {wanted}')
    commands = COMMANDS
    compat = dest / 'git-compat-util.h'
    text = compat.read_text().replace('#include <syslog.h>', '')
    text = text.replace('struct timeval it_value;\n}', 'struct timeval it_value;\n};')
    ident = dest / 'ident.c'
    text_id = ident.read_text().replace('\tstruct hostent *he;\n', '')
    start = text_id.index('\telse if ((he = gethostbyname')
    ident.write_text(text_id[:start] + text_id[text_id.index('\telse\n', start):])
    compat.write_text((HERE / 'config.h').read_text() + text)
    git = dest / 'git.c'
    text = git.read_text()
    start = text.index('\n', text.index('static struct cmd_struct commands[]'))
    end = text.index('\n\t};', start)
    lines = re.findall(r'\{ "([^"]+)",([^}]+)\},', text[start:end])
    entries = dict(lines)
    table = ''.join('\n\t\t{ "' + n + '",' + entries[n] + '},' for n in commands)
    text = text[:start] + table + text[end:]
    # Keep command lookup entirely local. Avoid probing PATH for git-* executables.
    start = text.index('static void execv_dashed_external')
    end = text.index('int main(', start)
    text = text[:start] + text[end:]
    start = text.index('\tcmd = argv[0];', text.index('int main('))
    git.write_text(text[:start] + r'''	if (!strcmp(argv[0], "help")) {
        list_common_cmds_help();
        return 0;
    }
    handle_internal_command(argc, argv);
    die("unsupported SrvrOS command: %s", argv[0]);
}
''')
    init = dest / 'builtin/init-db.c'
    init.write_text(init.read_text().replace('system_path(DEFAULT_GIT_TEMPLATE_DIR)', '""'))
    merge = dest / 'builtin/merge.c'
    text = merge.read_text()
    start = text.index('const char *argv_gc_auto')
    end = text.index('update_ref(', start)
    text = text[:start] + text[end:]
    start = text.index('\n\t\t\t/*', start)
    end = text.index('RUN_GIT_CMD);', start) + len('RUN_GIT_CMD);')
    merge.write_text(text[:start] + text[end:])
    (dest / 'common-cmds.h').write_text(
        'static const struct { const char *name, *help; } common_cmds[] = {\n' +
        ''.join('{"' + n + '", ""},\n' for n in commands) + '};\n')
    return sources


def build_script(dest, sources, https):
    lines = ['set -e', 'cc=/build/sdk/bootstrap/workcc', 'ar=/build/sdk/ar/ar']
    objects = []
    for i in range(0, len(sources) - len(ZLIB), 5):
        batch = sources[:-len(ZLIB)][i:i+5]
        obj = 'git%d.o' % (i // 5)
        objects.append(obj)
        extra = ' -I../curl/include' if 'srvr-https' in batch else ''
        lines.append('$cc -I. -Izlib' + extra + ' -r -o ' + obj + ' ' +
                     ' '.join(n + '.c' for n in batch))
    zobjects = []
    for n in ZLIB:
        lines.append('$cc -Izlib -c -o zlib/' + n + '.o zlib/' + n + '.c')
        zobjects.append('zlib/' + n + '.o')
    lines.append('$ar rcs libz.a ' + ' '.join(zobjects))
    groups = []
    for i in range(0, len(objects), 9):
        group = 'group%d.o' % (i // 9)
        groups.append(group)
        lines.append('$cc -r -o ' + group + ' ' + ' '.join(objects[i:i+9]))
    if len(groups) > 7:
        combined = []
        for i in range(0, len(groups), 7):
            name = 'combined%d.o' % (i // 7)
            lines.append('$cc -r -o ' + name + ' ' + ' '.join(groups[i:i+7]))
            combined.append(name)
        groups = combined
    libraries = 'libz.a'
    if https:
        libraries = ('../curl/libcurl.a ../mbedtls/libmbedtls.a ../mbedtls/libmbedx509.a '
                     '../mbedtls/libmbedcrypto.a libz.a')
    lines.append('$cc -o git ' + ' '.join(groups) + ' ' + libraries)
    lines.append('./git --version')
    if any(len(line) > 225 or len(line.split()) >= 16 for line in lines):
        raise SystemExit('guest shell command too long')
    shutil.copyfile(HERE / 'smoke.sh', dest / 'smoke.sh')
    (dest / 'build.sh').write_text('\n'.join(lines) + '\n')
    (dest / 'sources').write_text('\n'.join(sources) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--https', action='store_true')
    args = parser.parse_args()
    stage(args.dest, args.https)
