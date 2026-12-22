"""Exercise first build and incremental rebuild with SrvrOS zero-size allocation."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    subprocess.run([sys.executable, HERE / 'stage.py', work], check=True)
    (work / 'zero.c').write_text('''
#include <stddef.h>
#include <stdlib.h>

void *__real_malloc(size_t);
void *__real_realloc(void *, size_t);

void *__wrap_malloc(size_t n)
{
    return n ? __real_malloc(n) : NULL;
}

void *__wrap_realloc(void *p, size_t n)
{
    if (n) return __real_realloc(p, n);
    free(p);
    return NULL;
}
''')
    manifest = work / 'build.ninja'
    manifest.write_text(manifest.read_text().replace('/build/sdk/bootstrap/workcc', 'cc'))
    sources = [p.name for p in sorted(work.glob('*.c')) if p.name != 'hello.c']
    subprocess.run(['cc', '-std=c99', '-DSAMU_SHELL="/bin/sh"', '-o', 'samu',
                    *sources, '-Wl,--wrap=malloc,--wrap=realloc'], cwd=work, check=True)
    output = subprocess.check_output(['sh', 'smoke.sh'], cwd=work, stderr=subprocess.STDOUT)
    if not all(s in output for s in (b'SAMU_HELLO_OK', b'nothing to do', b'SAMU_BUILD_OK')):
        raise RuntimeError(output)
    (work / 'stdin.ninja').write_text('rule read_eof\n  command = cat > $out\n'
                                      'build stdin.out: read_eof\n')
    subprocess.run(['./samu', '-f', 'stdin.ninja'], cwd=work, input=b'parent input\n',
                   check=True, capture_output=True, timeout=10)
    if (work / 'stdin.out').read_bytes():
        raise RuntimeError('non-console job inherited parent input')
    sys.stdout.buffer.write(output)
