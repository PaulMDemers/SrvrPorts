"""Check ar/ranlib against GNU binutils and cross-compile with the SrvrOS SDK."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def run(*argv, fail=False, cwd=None):
    result = subprocess.run(argv, cwd=cwd or root, capture_output=True)
    if (fail and result.returncode != 1) or (not fail and result.returncode):
        raise SystemExit(f'{argv} returned {result.returncode}: {result.stderr!r}')
    return result.stdout


def check(condition, message):
    if not condition:
        raise SystemExit(message)


cc = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    run(sys.executable, HERE / 'stage.py', root)
    run('cc', '-Wall', '-Wextra', '-Werror', '-O2', '-o', 'ar', 'ar.c')
    shutil.copy2(root / 'ar', root / 'ranlib')
    # Target binaries are never run on the host.
    run(cc, '-o', root / 'guest-ar', root / 'ar.c', cwd=Path.cwd())
    run(cc, '-DRANLIB', '-o', root / 'guest-ranlib', root / 'ar.c', cwd=Path.cwd())

    obj = 'a_long_object_name.o'
    (root / 'one.c').write_text('int answer(void) { return 42; }')
    run(cc, '-c', '-o', root / obj, root / 'one.c', cwd=Path.cwd())
    (root / 'two.c').write_text(
        'static int local = 1; extern int answer(void); int n = 2;'
        'int __attribute__((weak)) total(void) { return answer() + n + local; }')
    run('cc', '-c', '-o', 'two.o', 'two.c')
    (root / 'odd').write_bytes(b'abc')
    (root / 'empty').touch()
    lib = root / 'libdemo.a'
    # A non-ELF payload tests padding between objects. A long name forces
    # the GNU // string table to contribute to both index offsets.
    files = (obj, 'odd', 'empty', 'two.o')
    run('./ar', '-rcs', lib, *files)
    run('ar', 'rcs', 'gnu.a', *files)
    check(run('ar', 't', lib).decode().splitlines() == list(files), 'GNU listing')
    check(run('./ar', 't', 'gnu.a').decode().splitlines() == list(files), 'port listing')
    check(run('./ar', 't', lib, obj).decode().splitlines() == [obj], 'selected listing')
    original = lib.read_bytes()
    check(original == (root / 'gnu.a').read_bytes(), 'GNU deterministic archive mismatch')
    index = run('nm', '-s', lib).split(b'\n\n')[0]
    for item in (b'answer in a_long_object_name.o', b'n in two.o', b'total in two.o'):
        check(item in index, f'missing index entry {item}')
    check(b'local in' not in index and b'answer in two.o' not in index,
          'indexed a local or undefined symbol')
    (root / 'main.c').write_text('extern int total(void); int main(void) {return total() != 45;}')
    run('cc', '-no-pie', '-o', 'probe', 'main.c', lib)
    run('./probe')

    run('ar', 'rcS', 'plain.a', *files)
    run('./ranlib', 'plain.a')
    check((root / 'plain.a').read_bytes() == original, 'reindex GNU archive')
    run('./ar', 'rcS', 'raw.a', *files)
    check((root / 'raw.a').read_bytes() != original, 'index suppression')
    run('./ar', 's', 'raw.a')
    check((root / 'raw.a').read_bytes() == original, 'reindex port archive')

    out = root / 'out'
    out.mkdir()
    run('../ar', 'x', '../gnu.a', obj, cwd=out)
    check(list(out.iterdir()) == [out / obj], 'selective extraction')
    run('../ar', 'x', '../gnu.a', cwd=out)
    for name in files:
        check((out / name).read_bytes() == (root / name).read_bytes(), f'extract {name}')
    run('./ar', 'd', lib, 'empty', 'odd')
    run('./ar', 'q', lib, 'odd')
    (out / 'odd').write_bytes(b'new!')
    run('./ar', 'r', lib, 'out/odd')
    check(run('ar', 't', lib).decode().splitlines() == [obj, 'two.o', 'odd'], 'update order')
    check(run('ar', 'p', lib, 'odd') == b'new!', 'replacement')

    old = lib.read_bytes()
    (root / 'bad.o').write_bytes(b'\x7fELF')
    for bad in ('bad.o', 'missing.o'):
        run('./ar', 'r', lib, bad, fail=True)
        check(lib.read_bytes() == old, 'bad update changed archive')
    run('./ar', 'x', lib, 'missing.o', fail=True)
    bad = root / 'bad.a'
    for content in (b'', b'!<arch>\nshort', original[:-1], original.replace(b'odd/', b'../x')):
        bad.write_bytes(content)
        run('./ranlib', bad, fail=True)
        check(bad.read_bytes() == content, 'failed reindex changed archive')
    bad.write_bytes(original.replace(obj.encode(), b'../' + obj.encode()[3:]))
    run('../ar', 'x', '../bad.a', cwd=out, fail=True)
    check(not (root / obj[3:]).exists(), 'path traversal')
    print('SrvrOS ar and ranlib host checks passed')
