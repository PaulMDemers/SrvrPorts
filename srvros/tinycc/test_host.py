"""Cross-compile with the same driver and SDK. Never execute target ELF on the host."""
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def check_elf(path):
    data = path.read_bytes()
    ident, kind, machine, _, pc, phoff, _, _, _, stride, count = struct.unpack_from('<16sHHIQQQIHHH', data)
    check(ident[:7] == b'\x7fELF\x02\x01\x01' and (kind, machine) == (2, 62), 'expected x86-64 ELF')
    check((stride, count) == (56, 3), 'unexpected program headers')
    text, data_seg, tls = [struct.unpack_from('<IIQQQQQQ', data, phoff + i * stride) for i in range(count)]
    check(text[:2] == (1, 5) and data_seg[:2] == (1, 6), 'expected RX + RW segments')
    check(text[3] <= pc < text[3] + text[5], 'entry outside text')
    for _, _, offset, va, _, size, memory, align in (text, data_seg):
        check(offset + size <= len(data) and size <= memory, 'truncated load')
        check(align == 4096 and (va - offset) % align == 0, 'bad alignment')
    check(tls[0] == 7 and tls[5] == 0 and 0 < tls[6] <= 4096, 'bad TLS')


def check_module(cc, tmp):
    source = tmp / 'add.c'
    source.write_text('int srvr_add(int a, int b) { return a+b; }')
    module = tmp / 'add.so'
    args = [cc, '-shared', '-o', module, source]
    subprocess.run(args, check=True)
    data = module.read_bytes()
    _, kind, machine, _, pc, phoff, _, _, _, stride, count = struct.unpack_from('<16sHHIQQQIHHH', data)
    check((kind, machine, pc, stride, count) == (3, 62, 0, 56, 3), 'expected x86-64 ET_DYN')
    text, rw, dyn = [struct.unpack_from('<IIQQQQQQ', data, phoff + i*stride) for i in range(count)]
    check(text[:2] == (1, 5) and rw[:2] == (1, 6) and dyn[0] == 2, 'module permissions')
    check((text[3]+text[6]+4095)//4096 <= rw[3]//4096, 'module load overlap')
    check(b'srvr_add\0' in data and b'libc.so' not in data, 'expected standalone module')
    for flag in ('-c', '-static', '-r', '-MD'):
        check(subprocess.run([*args, flag], capture_output=True).returncode == 2,
              'accepted incompatible module option ' + flag)
        check(module.read_bytes() == data, 'bad arguments changed module')

    def needed(path):
        elf = path.read_bytes()
        _, _, _, _, _, off, _, _, _, step, n = struct.unpack_from('<16sHHIQQQIHHH', elf)
        programs = [struct.unpack_from('<IIQQQQQQ', elf, off+i*step) for i in range(n)]
        dynamic = next(p for p in programs if p[0] == 2)
        tags = [struct.unpack_from('<QQ', elf, pos)
                for pos in range(dynamic[2], dynamic[2]+dynamic[5], 16)]
        strings = dict(tags)[5]
        base = next(p[2]+strings-p[3] for p in programs
                    if p[0] == 1 and p[3] <= strings < p[3]+p[5])
        return [elf[base+offset:].split(b'\0', 1)[0] for tag, offset in tags if tag == 1]

    source.write_text('extern int srvr_add(int,int); int sum(int a) {return srvr_add(a,2);}')
    client = tmp / 'client.so'
    subprocess.run([cc, '-shared', '-o', client, source, module], check=True)
    check(needed(client) == [b'add.so'], 'direct dependency should be a basename')
    source.write_text('extern int sum(int); int run(void) {return sum(40);}')
    parent = tmp / 'parent.so'
    subprocess.run([cc, '-shared', '-o', parent, source, client], check=True)
    check(needed(parent) == [b'client.so'], 'unexpected transitive library search')
    check(subprocess.run([cc, '-o', parent, source, client], capture_output=True).returncode == 2,
          'accepted shared library as input to static link')
    check(subprocess.run([cc, '-shared', '-o', module, source, module],
                         capture_output=True).returncode == 1, 'overwriting input module')
    check(module.read_bytes() == data, 'module alias changed input')


def check_dependencies(cc, tmp):
    include = tmp / 'include'
    include.mkdir(parents=True)
    header = include / 'chosen.h'
    leaf = include / 'nested.h'
    leaf.write_text('#define VALUE 42\n')
    header.write_text('#include "nested.h"\n#include "nested.h"\n')
    source = tmp / 'choose.c'
    source.write_text('#include <stddef.h>\n#define WHICH <chosen.h>\n'
                      '#ifdef USE_HEADER\n#include WHICH\n#else\n#include "missing.h"\n#endif\n'
                      'int value = VALUE;\n')
    obj = tmp / 'choose.c.o'
    deps = obj.with_suffix('.d')
    args = [cc, '-I', include, '-DUSE_HEADER', '-c', source, '-o', obj]
    subprocess.run([*args, '-MMD'], check=True)
    check(deps.read_text() == f'{obj}: {source} {header} {leaf}\n', 'preprocessor dependencies')
    other = tmp / 'result.d'
    subprocess.run([*args, '-MD', '-MF', other, '-MT', 'build/x.o'], check=True)
    rule = other.read_text()
    check(rule.startswith(f'build/x.o: {source} ') and '/include/stddef.h' in rule
          and rule.endswith(f' {header} {leaf}\n'), 'SDK dependencies')
    special = tmp / 'a b#$.c'
    special.write_text('int example;\n')
    subprocess.run([cc, '-c', '-MMD', '-MF' + str(other), '-MQa b#$.o', '-o', obj, special],
                   check=True)
    check(other.read_text() == f'a\\ b\\#$$.o: {tmp}/a\\ b\\#$$.c\n', 'make quoting')
    alias = tmp / 'alias.d'
    alias.hardlink_to(leaf)
    before = {f: f.read_bytes() for f in tmp.rglob('*') if f.is_file()}
    for flags in (['-MF', other], ['-MD', '-MF'], ['-MD', '-MF', tmp / 'no-dir/x.d'],
                  ['-MD', '-MF', obj], ['-MMD', '-MF', source], ['-MMD', '-MF', alias]):
        check(subprocess.run([*args, *flags], capture_output=True).returncode != 0,
              f'accepted invalid dependencies {flags}')
    check(subprocess.run([cc, '-c', '-MMD', '-MF', other, '-o', obj, source],
                         capture_output=True).returncode == 1, 'expected compile failure')
    check(before == {f: f.read_bytes() for f in tmp.rglob('*') if f.is_file()},
          'failed dependency generation changed files')


with tempfile.TemporaryDirectory() as directory:
    tmp = Path(directory)
    cc = sys.argv[1]
    obj = tmp / 'hello.o'
    app = tmp / 'hello'
    subprocess.run([cc, '-c', '-o', obj, 'examples/hello-bundle/hello.c'], check=True)
    subprocess.run([cc, '-o', app, obj], check=True)
    check_elf(app)
    subprocess.run([cc, '-o', app, 'examples/hello-bundle/hello.c'], check=True)
    check_elf(app)
    original = app.read_bytes()
    alias = tmp / 'alias.o'
    alias.hardlink_to(obj)
    check(subprocess.run([cc, '-o', alias, obj], capture_output=True).returncode == 1, 'input alias')
    alias.unlink()
    for source in ('int main({', 'extern int missing(void); int main(void) {return missing();}'):
        bad = tmp / 'bad.c'
        bad.write_text(source)
        result = subprocess.run([cc, '-o', app, bad], capture_output=True)
        check(result.returncode == 1 and app.read_bytes() == original, 'failure handling')
    check(set(tmp.iterdir()) == {obj, app, bad}, 'temporary output left behind')
    check_dependencies(cc, tmp / 'deps')
    check_module(cc, tmp)
    # Exercise the assembly-to-C language switch and explicit runtime link.
    asm = tmp / 'answer.S'
    asm.write_text('.text\n.global answer\nanswer:\n mov $42,%eax\n ret\n')
    source = tmp / 'probe.c'
    source.write_text('extern int answer(void); int main(void) { return answer() != 42; }')
    combined = tmp / 'combined.o'
    subprocess.run([cc, '-r', '-o', combined, asm, source], check=True)
    check(combined.read_bytes()[16:20] == b'\x01\0\x3e\0', 'expected relocatable object')
    check(subprocess.run([cc, '-nostdlib', '-o', app, combined], capture_output=True).returncode != 0,
          'implicit runtime in freestanding link')
    check(app.read_bytes() == original, 'failed explicit link replaced output')
    runtime = Path(cc).parent / 'sdk/runtime.o'
    subprocess.run([cc, '-nostdlib', '-o', app, combined, runtime], check=True)
    check_elf(app)
    # An indexed library pulls only referenced members. Including poison.o
    # would cause an unresolved reference even though answer() is available.
    implementation = tmp / 'long-name-for-archive-member.o'
    poison = tmp / 'poison.o'
    archive = tmp / 'libanswer.a'
    subprocess.run([cc, '-c', '-o', implementation, asm], check=True)
    bad.write_text('extern int missing(void); int unused(void) { return missing(); }')
    subprocess.run([cc, '-c', '-o', poison, bad], check=True)
    subprocess.run(['ar', 'rcs', archive, poison, implementation], check=True)
    for flags in ([archive], ['-L', tmp, '-lanswer'], ['-lanswer', '-L' + str(tmp)]):
        subprocess.run([cc, '-o', app, source, *flags], check=True)
        check_elf(app)
    original = app.read_bytes()
    for flags in ([source, '-lmissing'], [archive, source], [source, '-L', tmp, '-lanswer', '-o', archive]):
        result = subprocess.run([cc, '-o', app, *flags], capture_output=True)
        check(result.returncode and app.read_bytes() == original, 'failed archive link replaced output')
    result = subprocess.run([cc, '-o', archive, source, '-L', tmp, '-lanswer'], capture_output=True)
    check(result.returncode == 1 and archive.read_bytes().startswith(b'!<arch>'), 'library alias')
    # A member selected late in the table needs one already passed.
    caller = tmp / 'caller.c'
    caller.write_text('extern int answer(void); int call(void) {return answer();}')
    subprocess.run([cc, '-c', '-o', tmp/'caller.o', caller], check=True)
    subprocess.run(['ar', 'rcs', archive, tmp/'caller.o'], check=True)
    source.write_text('extern int call(void); int main(void) {return call() != 42;}')
    subprocess.run([cc, '-o', app, source, archive], check=True)
    check_elf(app)
    original = app.read_bytes()
    archive.write_bytes(archive.read_bytes()[:69])
    result = subprocess.run([cc, '-o', app, source, archive], capture_output=True)
    check(result.returncode == 1 and app.read_bytes() == original, 'truncated index')
    if sys.platform.startswith("linux") and platform.machine() == "x86_64":
        here = Path(__file__).resolve().parent
        src = Path(cc).parent / "tcc-0.9.27"
        subprocess.run([sys.executable, here / "test_publish.py", "-I", src, here / "cc.c",
                        src / "libtcc.c", "-lm"], check=True)
        fixture = here / "test_sse.s"
        encodings = []
        for assembler in (["as", "--64"], [cc, "-c"]):
            subprocess.run([*assembler, "-o", obj, fixture], check=True)
            binary = tmp / "sse.bin"
            subprocess.run(["objcopy", "-O", "binary", "-j", ".text", obj, binary], check=True)
            encodings.append(binary.read_bytes())
        check(encodings[0] and encodings[0] == encodings[1], "SSE and REX encodings")
        fixture = Path(__file__).with_name("test_align.s")
        subprocess.run([cc, "-c", "-o", obj, fixture], check=True)
        for section, expected in [
            (".text", bytes.fromhex("31c0") + bytes([0x90])*30 + bytes([0xc3]) +
                      bytes([0xcc])*7 + bytes(3)),
            (".data", bytes([42]) + bytes(7) + bytes([43])),
        ]:
            subprocess.run(["objcopy", "-O", "binary", "-j", section, obj, binary], check=True)
            check(binary.read_bytes() == expected, "assembler alignment in " + section)
    print('Native cc host checks passed')
