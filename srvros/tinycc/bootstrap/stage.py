"""Stage source only. All compilation, assembly and linking happen in the guest."""
from pathlib import Path
import re
import shutil
import sys

here = Path(__file__).resolve().parent
out = Path('build/ports/tinycc/sdk/bootstrap')
tcc = Path(sys.argv[1])
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)

# Only rewrite specific constructs outside TinyCC 0.9.27's dialect. Fail
# closed if an upstream edit invalidates a substitution.
changes = {
    'posix_errno.c': [('static _Thread_local int srvros_errno;', '#define srvros_errno (boot_tls()->error)')],
    'posix_socket.c': [('static _Thread_local int resolver_error;', '#define resolver_error (boot_tls()->resolver)')],
    'posix_signal_context.c': [('static _Thread_local volatile sig_atomic_t info_depth;',
                                '#define info_depth (boot_tls()->depth)')],
    'posix_signal.c': [
        ('static _Thread_local volatile sig_atomic_t signal_dispatching;', '#define signal_dispatching (boot_tls()->dispatching)'),
        ('static _Thread_local uintptr_t signal_dispatch_anchor;', '#define signal_dispatch_anchor (boot_tls()->anchor)')],
    'posix_pthread.c': [
        ('static _Thread_local struct pthread_key_value key_values[PTHREAD_KEYS_MAX];',
         '''_Static_assert(sizeof(struct pthread_key_value)*PTHREAD_KEYS_MAX <= sizeof(boot_tls()->keys), "TLS key storage");
#define key_values ((struct pthread_key_value *)boot_tls()->keys)'''),
        ('static _Thread_local struct pthread_start_record *self_start;', '#define self_start (boot_tls()->start)'),
        ('static _Thread_local struct pthread_once_frame *once_frames;', '#define once_frames (boot_tls()->frames)')],
    'gui2.c': [('struct gui2_button buttons[] = {\n        dialog->up, dialog->primary, dialog->cancel\n    };',
                'struct gui2_button buttons[3]; buttons[0]=dialog->up; buttons[1]=dialog->primary; buttons[2]=dialog->cancel;')],
    'posix_math.c': [('''__uint128_t partial = (__uint128_t)two_over_pi[i] * significand + carry;
        product[i] = (uint64_t)partial;
        carry = (uint64_t)(partial >> 64);''',
                      'carry = boot_mul_add(two_over_pi[i], significand, carry, &product[i]);')],
    'sys.c': [('#ifndef SRVROS_SYS_HOST_TEST', '#if 0 /* see abi.S for the syscall entry points */')],
}

# An unsized array makes TinyCC buffer all its initializer tokens for a
# second parse. The 2x font tables exceed the guest compiler's heap that way.
def size_font_table(match):
    name, values = match.groups()
    count = len(values.strip().rstrip(',').split(','))
    return f'static const uint8_t {name}[{count}] = {{{values}}};'


for name in ('compat.h', 'abi.S'):
    shutil.copyfile(here / name, out / name)
shutil.copyfile('userspace/lib/crt0.S', out / 'crt0.S')
for sub, dest in [('lib/src', 'lib'), ('widgets/src', 'widgets'), ('widgets/render', 'render'),
                  ('desktop_runtime', 'desktop')]:
    directory = out / dest
    directory.mkdir()
    for src in sorted((Path('userspace') / sub).iterdir()):
        if src.suffix not in ('.h', '.S', '.c', '.inc') or src.name in ('desk_font.c', 'desk_render.c') and dest == 'lib':
            continue
        text = src.read_text()
        for old, new in changes.pop(src.name, []):
            if text.count(old) != 1:
                raise SystemExit('unexpected bootstrap source: ' + str(src))
            text = text.replace(old, new)
        if src.name in ('desk_font.c', 'desk_font_2x.inc'):
            text, count = re.subn(r'static const uint8_t (alpha_\w+)\[\] = \{([0-9,\s]+)\};',
                                  size_font_table, text)
            if not count or re.search(r'uint8_t alpha_\w+\[\]', text):
                raise SystemExit('unexpected font tables: ' + str(src))
        if src.suffix == '.c':
            text = '#include "compat.h"\n' + text
        (directory / src.name).write_text(text)
if changes:
    raise SystemExit('missing bootstrap sources: ' + str(list(changes)))

(out / 'tinycc').mkdir()
for name in ('COPYING config.h libtcc.c libtcc.h elf.h stab.h stab.def tcc.h tcctok.h tccpp.c tccgen.c '
             'tccelf.c tccrun.c tccasm.c i386-asm.c i386-asm.h i386-tok.h x86_64-asm.h x86_64-gen.c '
             'x86_64-link.c lib/va_list.c lib/libtcc1.c').split():
    shutil.copyfile(tcc / name, out / 'tinycc' / Path(name).name)
shutil.copyfile(here.parent / 'cc.c', out / 'tinycc/cc.c')
# The full amalgamation exceeds the self-built compiler's heap. Use
# upstream's separate translation units in both guest generations.
config = out / 'tinycc/config.h'
config.write_text(config.read_text() + '\n#undef ONE_SOURCE\n#define ONE_SOURCE 0\n')

# SrvrOS sh has a 256-byte line limit. Group short commands into partial
# links so a clean build fits the guest make recipe and argument limits.
def sources(directory):
    return sorted(str(p.relative_to(out)) for p in (out / directory).glob('*.c'))

lines = ['# Generated source lists for SrvrOS make.', 'all: compiler']
libs = []


def compile_command(args):
    command = '$(CC_PREFIX)cc ' + args
    if len(command) > 210:
        raise SystemExit('command too long for guest shell: ' + command)
    lines.append('\t' + command)


for name, files in [
        ('crt', ['crt0.S', 'abi.S', 'lib/setjmp.S', 'lib/signal_info_trampoline.S',
                 'tinycc/va_list.c', 'tinycc/libtcc1.c']),
        ('libc', sources('lib')), ('desktop', sources('desktop')),
        ('render', sources('render')), ('widgets', sources('widgets'))]:
    lines.append('build-' + name + ':')
    parts = []
    for start in range(0, len(files), 7):
        part = f'{name}{len(parts)}.o' if len(files) > 7 else name + '.o'
        parts.append(part)
        compile_command(f'-I. -r -o {part} ' + ' '.join(files[start:start + 7]))
    if len(parts) > 1:
        compile_command(f'-r -o {name}.o ' + ' '.join(parts))
    libs.append(name + '.o')

lines.append('runtime: ' + ' '.join('build-' + lib[:-2] for lib in libs))
compile_command('-r -o runtime.o ' + ' '.join(libs))
lines.append('compiler: runtime')
compile_command('-DSRVROS_BOOTSTRAP -c -o driver.o tinycc/cc.c')
units = 'libtcc tccpp tccgen tccelf tccrun x86_64-gen x86_64-link i386-asm tccasm'.split()
for unit in units:
    compile_command(f'-c -o tinycc/{unit}.o tinycc/{unit}.c')
compile_command('-r -o libtcc.o ' + ' '.join(f'tinycc/{unit}.o' for unit in units))
compile_command('-nostdlib -o cc driver.o libtcc.o runtime.o')
lines.append('\t./cc --version')
(out / 'Makefile').write_text('\n'.join(lines) + '\n')
