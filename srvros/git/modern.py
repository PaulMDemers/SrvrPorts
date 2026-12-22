"""Stage the Git 2.x network profile separately from the offline bootstrap."""
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
VERSION = '2.56.1'
DIGEST = 'f0b0bf89264b9bd2e1c640363e7529643989da76281600473c50745cd34a607f'


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f'{path}: unexpected source for {old!r}')
    path.write_text(text.replace(old, new))


def adapt_pack_io(dest):
    pack = dest / 'builtin/pack-objects.c'
    replace(pack, '#include "builtin.h"', '#include "builtin.h"\n#include "srvr-https.h"')
    index = dest / 'builtin/index-pack.c'
    replace(index, '#include "builtin.h"', '#include "builtin.h"\n#include "srvr-https.h"')
    # curl has already synced the complete pack. Keep index-pack's stdin
    # naming and finalization, but use normal file reads and delta preads.
    text = index.read_text()
    start = text.index('if (from_stdin) {', text.index('static const char *open_pack_file('))
    end = text.index('git_hash_init(&input_ctx', start)
    text = text[:start] + '''if (!from_stdin || pack_name || !srvr_pack_path)
        die("expected a downloaded HTTPS pack");
    /* index-pack frees curr_pack. The HTTP cleanup owns the original. */
    pack_name = xstrdup(srvr_pack_path);
    input_fd = xopen(pack_name, O_RDONLY);
    output_fd = -1;
    nothread_data.pack_fd = input_fd;
    ''' + text[end:]
    start = text.index('if (!from_stdin) {', text.index('static void final('))
    end = text.index('if (keep_msg)', start)
    text = text[:start] + 'if (close(input_fd)) die_errno("closing HTTPS pack");\n\t' + text[end:]
    start = text.index('/* If input_fd is a file,')
    end = text.index('for (i = 0;', start)
    index.write_text(text[:start] +
        'if (input_len || consumed_bytes != srvr_pack_size) die("trailing HTTPS pack data");\n\n\t' +
        text[end:])
    replace(index, 'nr_objects = get_be32(hdr);',
            'nr_objects = get_be32(hdr);\n'
            '\tif (nr_objects > srvr_pack_size - 32) die("impossible HTTPS object count");')
    for statement, message in [
        ('parse_pack_objects(pack_hash);', 'Checking pack'),
        ('resolve_deltas(&opts);', 'Resolving deltas'),
        ('ALLOC_ARRAY(idx_objects, nr_objects);', 'Writing index'),
    ]:
        replace(index, statement,
                'fprintf(stderr, "' + message + ': %u objects\\n", nr_objects);\n\t' + statement)
    # Avoid mapping a whole pack in the guest. Large blobs can use Git's
    # incremental inflater. Converted (non-streamable) files still need an
    # append stream once the converted buffer is ready.
    replace(dest/'repo-settings.h', '.packed_git_window_size = DEFAULT_PACKED_GIT_WINDOW_SIZE,',
            '.packed_git_window_size = 8 * 1024 * 1024,')
    replace(dest/'repo-settings.h', '.packed_git_limit = DEFAULT_PACKED_GIT_LIMIT,',
            '.packed_git_limit = 32 * 1024 * 1024,')
    replace(dest/'repo-settings.c', '&repo->settings.big_file_threshold, 512 * 1024 * 1024);',
            '&repo->settings.big_file_threshold, 8 * 1024 * 1024);')
    entry = dest/'entry.c'
    replace(entry, '#include "entry.h"', '#include "entry.h"\n#include "srvr-https.h"')
    replace(entry, 'int result = 0;\n\tint fd;\n\n\tfd = open_output_fd(path, ce, to_tempfile);',
            '''int result = 0;
    int fd;
#ifdef __srvros__
    size_t size;
    if (!to_tempfile &&
        odb_read_object_info(the_repository->objects, &ce->oid, &size) == OBJ_BLOB &&
        size >= (8u << 20)) {
        struct odb_stream *st = odb_stream_from_object(the_repository->objects, &ce->oid, filter);
        if (!st) {
            free_stream_filter(filter);
            return -1;
        }
        return srvr_checkout(path, ce->ce_mode, st, NULL, 0);
    }
#endif
    fd = open_output_fd(path, ce, to_tempfile);''')
    replace(entry, 'write_file_entry:\n\t\tfd = open_output_fd(path, ce, to_tempfile);',
            '''write_file_entry:
#ifdef __srvros__
        if (!to_tempfile && size >= (8u << 20)) {
            ret = srvr_checkout(path, ce->ce_mode, NULL, new_blob, size);
            free(new_blob);
            if (ret) return error("cannot stream file %s", path);
            break;
        }
#endif
        fd = open_output_fd(path, ce, to_tempfile);''')
    replace(pack, 'hashfd_ext(the_repository->hash_algo, 1,',
            'hashfd_ext(the_repository->hash_algo, srvr_pack_fd,')
    replace(pack, 'while (fgets(line, sizeof(line), stdin) != NULL)',
            'while (srvr_pack_revision(line, sizeof(line)))')


def stage_https(dest, upstream, commands):
    archive = upstream / 'git' / f'git-{VERSION}.tar.xz'
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('unexpected Git digest')
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(archive) as tar:
            tar.extractall(tmp, filter='data')
        src = Path(tmp) / f'git-{VERSION}'
        for name in ('cmd', 'hook', 'config'):
            header = ('command' if name == 'cmd' else name) + '-list.h'
            args = ['config.d'] if name == 'config' else []
            subprocess.run(['sh', f'tools/generate-{name}list.sh', '.', header, *args],
                           cwd=src, check=True)
        libs = re.findall(r'^LIB_OBJS \+= ([\w/-]+)\.o$', (src/'Makefile').read_text(), re.M)
        sources = ['git', 'common-main'] + ['builtin/' + n for n in commands
                    if n not in ('status', 'show', 'version', 'init')]
        sources += ['builtin/init-db', 'builtin/pack-objects', 'builtin/index-pack',
                    'compat/basename', 'compat/strlcpy', 'compat/qsort_s', 'compat/strcasestr', 'compat/regex/regex',
                    'sha1dc_git', 'sha1dc/sha1', 'sha1dc/ubc_check', 'sha256/block/sha256']
        sources += libs + ['compat/stub/procinfo']
        files = [n + '.c' for n in sources] + [
            'COPYING', 'sha1dc/LICENSE.txt', 'compat/regex/regcomp.c',
            'compat/regex/regex_internal.c', 'compat/regex/regexec.c']
        folders = {Path(name).parts[0] for name in sources if '/' in name}
        for file in src.rglob('*.h'):
            rel = file.relative_to(src)
            if len(rel.parts) == 1 or rel.parts[0] in folders:
                files.append(rel)
        for name in files:
            (dest/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src/name, dest/name)
        version = VERSION + '.srvros'
        (dest/'version-def.h').write_text((src/'version-def.h.in').read_text()
            .replace('@GIT_VERSION@', version).replace('@GIT_USER_AGENT@', 'git/'+version)
            .replace('@GIT_BUILT_FROM_COMMIT@', ''))
    for name in ('srvr-https.c', 'srvr-https.h'):
        shutil.copyfile(HERE/name, dest/name)
    sources.append('srvr-https')
    adapt_pack_io(dest)
    posix = dest/'compat/posix.h'
    replace(posix, '#include <syslog.h>', '')
    replace(posix, 'struct timeval it_value;\n}', 'struct timeval it_value;\n};')
    shutil.copyfile(HERE/'modern.h', dest/'srvr-config.h')
    for name in ['git-compat-util.h', 'compat/posix.h', 'sha1dc/sha1.c', 'sha1dc/ubc_check.c']:
        path = dest/name
        path.write_text('#include "srvr-config.h"\n' + path.read_text())
    replace(posix, '#include <regex.h>', '#include "regex/regex.h"')
    regex = dest/'compat/regex/regex.c'
    replace(regex, '#include <regex.h>', '#include "regex.h"')
    regex.write_text('#define NO_MBSUPPORT 1\n#include <stdbool.h>\n'
                     '#ifndef MAX\n#define MAX(a,b) ((a)>(b)?(a):(b))\n#endif\n' + regex.read_text())
    ident = dest/'ident.c'
    text = ident.read_text()
    start = text.index('{', text.index('static int canonical_name('))
    ident.write_text(text[:start] + '{\n\treturn -1;' + text[text.index('\n}', start):])
    replace(dest/'progress.c', 'getpgid(0)', 'getpgrp()')
    replace(dest/'upload-pack.c', 'alarm(timeout);', '(void)timeout;')
    replace(dest/'setup.c', 'system_path(DEFAULT_GIT_TEMPLATE_DIR)', '""')
    maintenance = dest/'run-command.c'
    text = maintenance.read_text()
    start = text.index('{', text.index('int run_auto_maintenance('))
    maintenance.write_text(text[:start] + '{\n\treturn 0;' + text[text.index('\n}', start):])
    git = dest/'git.c'
    text = git.read_text()
    start = text.index('\n', text.index('static struct cmd_struct commands[]'))
    end = text.index('\n};', start)
    entries = dict(re.findall(r'\{ "([^"]+)",([^}]+)\},', text[start:end]))
    table = ''.join('\n\t{ "' + n + '",' + entries[n] + '},'
                    for n in commands + ['clone', 'fetch', 'pull', 'push'])
    table += '\n\t{ "submodule", srvr_submodule, RUN_SETUP | NEED_WORK_TREE },'
    text = text[:start] + table + text[end:]
    text = text[:text.index('static void execv_dashed_external')] + text[text.index('int cmd_main('):]
    text = text.replace('#include "builtin.h"', '#include "builtin.h"\n#include "srvr-https.h"')
    git.write_text(text[:text.index('\n\twhile (1) {', text.index('int cmd_main('))] +
                   '\n\thandle_builtin(&args);\n\tdie("unsupported SrvrOS command: %s", cmd);\n}\n')
    return sources
