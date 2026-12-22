"""Stage a local-file GNU GDB build for the SrvrOS developer volume."""
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
VERSION = 'gdb-7.6.2'
ARCHIVE = HERE.parents[1] / 'upstream/gdb' / (VERSION + '.tar.bz2')
DIGEST = '2f6a0e2ce1c66c9dedeb7f58a8d1298ad602ddcdaf15d23104e1f7832b96d0e8'
SOURCES = [name + '.c' for name in (HERE / 'sources').read_text().splitlines()]
EXTRA = {
    'COPYING', 'COPYING3', 'COPYING.LIB', 'COPYING3.LIB',
    'gdb/observer.sh', 'gdb/doc/observer.texi', 'gdb/jit-reader.in',
    'gdb/ada-lex.c', 'readline/emacs_keymap.c', 'readline/vi_keymap.c',
}
HEADERS = {str(Path(name).parent) for name in SOURCES} | {
    'include', 'include/aout', 'include/coff', 'include/elf', 'include/gdb',
    'include/opcode', 'include/partition', 'gdb/config', 'gdb/nat',
}
FLAGS = '-DHAVE_CONFIG_H -I. -Is/gdb -Is/gdb/common -Is/include -Is/bfd -Is -Is/libdecnumber -Is/libdecnumber/dpd'


def extract(dest):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError(f'Unexpected archive digest for {ARCHIVE}')
    selected = set(SOURCES) | EXTRA
    with tarfile.open(ARCHIVE, 'r|bz2') as archive:
        for member in archive:
            if not member.isfile() or not member.name.startswith(VERSION + '/'):
                continue
            name = member.name[len(VERSION) + 1:]
            if name == 'gdb/remote.c':
                remote = archive.extractfile(member).read().decode()
            if not (name in selected or name.startswith('gdb/features/i386/')
                    and name.endswith('.c') or name.endswith(('.h', '.def'))
                    and str(Path(name).parent) in HEADERS):
                continue
            output = dest / name
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(archive.extractfile(member).read())
    return remote


def configure(dest):
    src = dest / 's'
    shutil.copyfile(HERE / 'config.h', dest / 'config.h')
    bfd = (src / 'bfd/bfd-in2.h').read_text()
    for key, value in {
            'supports_plugins': '0', 'wordsize': '64', 'bfd_default_target_size': '64',
            'BFD_HOST_64BIT_LONG': '1', 'BFD_HOST_64BIT_LONG_LONG': '0',
            'BFD_HOST_64_BIT_DEFINED': '1', 'BFD_HOST_64_BIT': 'long',
            'BFD_HOST_U_64_BIT': 'unsigned long', 'BFD_HOSTPTR_T': 'unsigned long',
            'bfd_file_ptr': 'BFD_HOST_64_BIT'}.items():
        bfd = bfd.replace('@' + key + '@', value)
    (dest / 'bfd.h').write_text(bfd)
    (dest / 'bfdver.h').write_text(
        '#define BFD_VERSION_DATE 20130312\n#define BFD_VERSION 223520000\n'
        '#define BFD_VERSION_STRING "(GNU Binutils) 2.23.52.20130312"\n')
    for bits in ['32', '64']:
        text = (src / 'bfd/elfxx-target.h').read_text()
        (dest / f'elf{bits}-target.h').write_text(text.replace('NN', bits))
    (dest / 'build-gnulib').mkdir(exist_ok=True)
    for filename in ('dconfig.h', 'build-gnulib/config.h', 'targmatch.h'):
        (dest / filename).write_text('')
    for filename in ('bfd_stdint.h', 'gstdint.h'):
        (dest / filename).write_text('#include <stdint.h>\n')
    (dest / 'alloca.h').write_text('#include <stddef.h>\n')
    jit = (src / 'gdb/jit-reader.in').read_text()
    (dest / 'jit-reader.h').write_text(jit.replace('@TARGET_PTR@', 'unsigned long'))
    for ext in ('h', 'inc'):
        subprocess.run(['sh', '-e', 's/gdb/observer.sh', ext, 's/gdb/doc/observer.texi',
                        'observer.' + ext], check=True, cwd=dest)


def adapt(src):
    def patch(name, old, new):
        path = src / name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f'Unexpected context in {name}: {old}')
        path.write_text(text.replace(old, new))

    # TinyCC needs complete enum types in shared function prototypes.
    text = (src / 'gdb/regcache.h').read_text()
    enum = re.search(r'enum register_status\s*\{.*?\};', text, re.S)[0]
    patch('gdb/regcache.h', enum, '')
    patch('gdb/gdbarch.h', 'typedef enum register_status',
          enum + '\n\ntypedef enum register_status')
    text = (src / 'gdb/breakpoint.h').read_text()
    enum = re.search(r'/\* The possible return values for print_bpstat,.*?'
                     r'enum print_stop_action\s*\{.*?\};', text, re.S)[0]
    patch('gdb/breakpoint.h', enum, '')
    marker = '/* This structure is a collection of function pointers that, if available,'
    patch('gdb/breakpoint.h', marker, enum + '\n\n' + marker)
    patch('gdb/i386-tdep.c', 'set_gdbarch_register_reggroup_p (gdbarch, tdep->register_reggroup_p);',
          'set_gdbarch_register_reggroup_p (gdbarch, (gdbarch_register_reggroup_p_ftype *) tdep->register_reggroup_p);')
    patch('readline/nls.c', '#include "rlprivate.h"', '#include "rlprivate.h"\n#include "xmalloc.h"')
    patch('gdb/cli/cli-cmds.c', 'char usage[] = N_', 'char *usage = N_')
    # SrvrOS lacks password enumeration and a subset of tty operations.
    patch('readline/complete.c', '      setpwent ();',
          '#ifdef HAVE_GETPWENT\n      setpwent ();\n#endif')
    patch('readline/signals.c', '    case SIGTTIN:',
          '#ifdef SIGTTIN\n    case SIGTTIN:\n#endif')
    tty = 'readline/rltty.c'
    text = (src / tty).read_text()
    for line in text.splitlines():
        if line.startswith('  _rl_quit_char = ') and 'VQUIT' in line:
            patch(tty, line, '#ifdef VQUIT\n' + line +
                  '\n#else\n  _rl_quit_char = _rl_tty_chars.t_quit = _POSIX_VDISABLE;\n#endif')
        if line.startswith('  tcflow (fildes, TCO'):
            patch(tty, '\n' + line, '\n#ifdef TCOON\n' + line + '\n#else\n  return -1;\n#endif')
    patch(tty, '#include "rltty.h"', '''#include "rltty.h"
#ifndef IXON
#define IXON 0
#define IXOFF 0
#define INLCR 0
#define ISTRIP 0
#define INPCK 0
#define CSIZE 0
#define CS8 0
#endif''')


def initialize(dest, remote):
    # Follow the upstream init.c rule. gdbtypes must be registered first.
    initializers = {}
    for name in SOURCES:
        if name.startswith('gdb/'):
            text = (dest / 's' / name).read_text(encoding='latin1')
            for fn in re.findall(r'^(_initialize_\w+)', text, re.M):
                initializers[fn] = None
    local = (HERE / 'local.c').read_text()
    # Local trace file parsing uses these shared format helpers. Do not
    # compile or register the remote target or any transport backend.
    local += '\n' + remote.split('*/', 1)[0] + '*/\n'
    for fn in ('remote_filename_p', 'ishex', 'unpack_varlen_hex', 'fromhex',
               'hex2bin', 'tohex', 'bin2hex'):
        local += re.search(r'^(?:static int|int|char \*)\n' + fn + r' \(.*?\n}',
                           remote, re.M | re.S)[0] + '\n'
    local += 'void initialize_all_files (void)\n{\n'
    for fn in initializers:
        local += f'  extern void {fn} (void); {fn} ();\n'
    (dest / 'local.c').write_text(local + '}\n')


def build(dest):
    out = ['set -e', 'cc=/build/sdk/bootstrap/workcc']
    objects = []
    for name in ['s/' + n for n in SOURCES] + ['local.c']:
        obj = f'o{len(objects)}.o'
        out.append(f'$cc {FLAGS} -c -o {obj} {name}')
        objects.append(obj)
    level = 0
    while len(objects) > 10:
        groups = []
        for i in range(0, len(objects), 10):
            obj = f'p{level}_{i}.o'
            out.append(f'$cc -r -o {obj} ' + ' '.join(objects[i:i+10]))
            groups.append(obj)
        objects = groups
        level += 1
    out.append('$cc -o gdb ' + ' '.join(objects))
    for line in out:
        if len(line) >= 255 or len(line.split()) >= 16:
            raise ValueError('SrvrOS shell limits exceeded: ' + line)
    (dest / 'build.sh').write_text('\n'.join(out) + '\n')


def stage(dest):
    src = dest / 's'
    remote = extract(src)
    configure(dest)
    adapt(src)
    initialize(dest, remote)
    build(dest)
    for name in ('probe.c', 'smoke.gdb', 'smoke.sh'):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
