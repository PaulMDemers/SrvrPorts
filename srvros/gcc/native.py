"""Fixed x86-64 SrvrOS configuration and GCC 4.2.4 build-machine tools.

Follow the build/* and s-* rules in gcc/Makefile.in. All generator
executables are transient, compiled by the native bootstrap compiler.
"""
import re

import guest


PROFILE = guest.HERE / 'native.conf'
SIMPLE = 'attr codes config flags attrtab automata emit extract opinit output peep recog'.split()
MD = 'config/i386/i386.md'
SUPPORT = 'rtl read-rtl ggc-none vec min-insn-modes gensupport print-rtl'.split()
GENERATORS = SIMPLE + 'check genrtl modes gtype gtype-lex gtype-yacc constants conditions preds'.split()


def profile():
    result = {}
    for line in PROFILE.read_text().splitlines():
        if line.startswith('['):
            section = line[1:-1]
            result[section] = []
        elif line and not line.startswith('#'):
            result[section].append(line)
    return result


def groups():
    config = profile()
    return guest.targets({'gcc/' + group + '.objects':
                          ' '.join(s + '.o' for s in ' '.join(config[group]).split()).encode()
                          for group in ('backend', 'c', 'cp')})


def inputs():
    yield from (name + '/config.in' for name in ('gcc', 'libcpp', 'libiberty', 'libdecnumber'))
    for name in GENERATORS:
        yield 'gcc/gen' + name + '.c'
    for name in SUPPORT + ['errors', 'gcov-iov']:
        if name != 'min-insn-modes':
            yield 'gcc/' + name + '.c'
    for name in ('BASE-VER common.opt c.opt treelang/lang.opt treelang/treelang.h '
                 'treelang/tree1.c treelang/treetree.c config/linux.opt config/i386/i386.opt '
                 'config/i386/i386-modes.def opt-gather.awk opt-functions.awk '
                 'opth-gen.awk optc-gen.awk').split():
        yield 'gcc/' + name
    for stem in 'i386 athlon constraints k6 mmx pentium ppro predicates sse sync'.split():
        yield 'gcc/config/i386/' + stem + '.md'


def configure(src):
    cfg = profile()
    gcc = src / 'gcc'
    if (gcc / 'BASE-VER').read_text().strip() != '4.2.4':
        raise ValueError('unexpected GCC version')
    # The SDK supplies the bounded variant. Reject truncation so a bad
    # attribute cannot silently change the generated scheduling tables.
    source = gcc / 'genattrtab.c'
    text = source.read_text()
    call = 'vsprintf (str, fmt, p);'
    if text.count(call) != 1:
        raise ValueError('unexpected attribute formatter')
    source.write_text(text.replace(call,
        'if ((unsigned) vsnprintf (str, sizeof str, fmt, p) >= sizeof str) abort ();'))
    for name in ('gcc', 'libcpp', 'libiberty', 'libdecnumber'):
        macros = {line.split()[0]: line for line in cfg[name]}

        def define(match):
            key = match.group(1)
            return '#define ' + macros.pop(key) if key in macros else ''

        text = re.sub(r'^#undef (\w+)$', define, (src / name / 'config.in').read_text(), flags=re.M)
        if macros:
            raise ValueError('unknown configuration macros ' + str(macros))
        (src / name / ('auto-host.h' if name == 'gcc' else 'config.h')).write_text(text)
    (src / 'libcpp/localedir.h').write_text('#define LOCALEDIR "/fat/share/locale"\n')
    (src / 'libdecnumber/gstdint.h').write_text('#include <stdint.h>\n')
    for name in ['config', 'bconfig']:
        guard = 'GCC_' + name.upper() + '_H'
        (gcc / (name + '.h')).write_text(
            '#ifndef ' + guard + '\n#define ' + guard + '\n#include "auto-host.h"\n'
            '#ifdef IN_GCC\n#include "ansidecl.h"\n#endif\n#endif\n')
    (gcc / 'configargs.h').write_text(
        'static const char configuration_arguments[] = "SrvrOS x86-64 --enable-languages=c,c++";\n'
        'static const char thread_model[] = "single";\n'
        'static const struct { const char *name, *value; } configure_default_options[] = '
        '{ { "cpu", "generic" } };\n')
    (gcc / 'gencheck.h').write_text('#include "cp/cp-tree.def"\n')
    common = ' '.join(cfg['gc-common']).split()
    target = common[common.index('options.h'):common.index('defaults.h')+1]
    (gcc / 'tm.h').write_text(
        '#ifndef GCC_TM_H\n#define GCC_TM_H\n#define UCLIBC_DEFAULT 0\n#ifdef IN_GCC\n' +
        ''.join('#include "' + path + '"\n' for path in target) +
        '#endif\n#if defined IN_GCC && !defined GENERATOR_FILE && !defined USED_FOR_TARGET\n'
        '#include "insn-constants.h"\n#include "insn-flags.h"\n#endif\n#endif\n')
    (gcc / 'tm_p.h').write_text(
        '#ifndef GCC_TM_P_H\n#define GCC_TM_P_H\n#ifdef IN_GCC\n'
        '#include "config/i386/i386-protos.h"\n#include "tm-preds.h"\n#endif\n#endif\n')

    def array(name, items):
        return ('static const char *const ' + name + '[] = {\n' +
                ''.join('"' + item + '",\n' for item in items) + 'NULL};\n')

    langs, files = [], []
    for lang in ['cp', 'treelang', 'c']:
        paths = ' '.join(cfg['gc-' + lang]).split()
        files.extend('./' + path for path in paths)
        langs.extend([lang] * len(paths))
    paths = [path if path in ('options.h', 'auto-host.h') else './' + path for path in common]
    (gcc / 'gtyp-gen.h').write_text(
        'static const char *const srcdir = ".";\n' + array('lang_files', files) +
        array('langs_for_lang_files', langs) + array('all_files', paths + files) +
        array('lang_dir_names', ['c', 'cp', 'treelang']))


def script(dest):
    lines = ['set -e', 'cd src/gcc', 'echo GCC_GEN_OPTIONS',
             '$GCC_AWK -f opt-gather.awk common.opt c.opt treelang/lang.opt config/linux.opt config/i386/i386.opt > optionlist',
             '$GCC_AWK -f opt-functions.awk -f opth-gen.awk < optionlist > options.h',
             '$GCC_AWK -f opt-functions.awk -f optc-gen.awk -v "header_name=config.h system.h coretypes.h tm.h" < optionlist > options.c']
    common = 'cc -DHAVE_CONFIG_H -I../include '
    flags = common + '-DIN_GCC -DGENERATOR_FILE -I. -I../libcpp/include -I../libdecnumber '
    for name in 'xmalloc xstrdup xexit xmemdup xstrerror hashtab obstack safe-ctype hex lbasename concat fopen_unlocked getruntime alloca'.split():
        lines.append(common + f'-I../libiberty -c -o {name}.o ../libiberty/{name}.c')
    lines.extend(['cc -r -o genlib.o xmalloc.o xstrdup.o xexit.o xmemdup.o xstrerror.o hashtab.o obstack.o safe-ctype.o hex.o lbasename.o',
                  'cc -r -o genextra.o concat.o fopen_unlocked.o getruntime.o alloca.o',
                  flags + '-c -o errors.o errors.c'])

    def generator(name, *outputs, link=''):
        lines.append('echo GCC_GEN_' + name)
        lines.append(flags + '-c -o gen.o gen' + name + '.c')
        lines.append('cc -o gen gen.o errors.o genlib.o genextra.o ' + link + '$GCC_HEAP $GCC_STDIO')
        for args, path in outputs:
            lines.append('./gen' + (' ' + args if args else '') + (' > ' + path if path else ''))

    lines.extend(['cc -o gcov-iov gcov-iov.c', './gcov-iov 4.2.4 "*" > gcov-iov.h'])
    generator('modes', ('-h', 'insn-modes.h'), ('-m', 'min-insn-modes.c'), ('', 'insn-modes.c'))
    generator('genrtl', ('-h', 'genrtl.h'), ('', 'genrtl.c'))
    generator('check', ('', 'tree-check.h'))
    for stem in ['gengtype-lex', 'gengtype-yacc']:
        lines.append(flags + f'-c -o {stem}.o {stem}.c')
    generator('gtype', ('', ''), link='gengtype-lex.o gengtype-yacc.o ')
    for stem in SUPPORT:
        lines.append(flags + f'-c -o {stem}.o {stem}.c')
    lines.append('cc -r -o genmd.o ' + ' '.join(stem + '.o' for stem in SUPPORT))
    generator('constants', (MD, 'insn-constants.h'), link='genmd.o ')
    generator('preds', (MD, 'insn-preds.c'), ('-h ' + MD, 'tm-preds.h'),
              ('-c ' + MD, 'tm-constrs.h'), link='genmd.o ')
    generator('conditions', (MD, 'gencondmd.c'), link='genmd.o ')
    generator('condmd', ('', 'insn-conditions.md'))
    for name in SIMPLE:
        suffix = '.h' if name in ('attr', 'codes', 'config', 'flags') else '.c'
        generator(name, (MD + ' insn-conditions.md', 'insn-' + name + suffix), link='genmd.o ')
    lines.append('echo GCC_GENERATORS_OK')
    (dest / 'generate.sh').write_text('\n'.join(lines) + '\n')
