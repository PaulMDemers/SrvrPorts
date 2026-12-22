"""Run the developer sed on Linux with SrvrOS zero-size allocation behavior."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    subprocess.run([sys.executable, HERE / 'stage.py', work], check=True)
    (work / 'memory.c').write_text('''
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <errno.h>

FILE *__real_fopen(const char *, const char *);
FILE *__wrap_fopen(const char *name, const char *mode)
{
    if (strchr(mode, 't')) { errno = EINVAL; return NULL; }
    return __real_fopen(name, mode);
}

void *__real_malloc(size_t);
void *__real_realloc(void *, size_t);

void *__wrap_malloc(size_t n) { return n ? __real_malloc(n) : NULL; }

void *__wrap_realloc(void *p, size_t n)
{
    if (n) return __real_realloc(p, n);
    free(p);
    return NULL;
}
''')
    for line in (work / 'build.sh').read_text().splitlines():
        if not line.startswith('$cc '):
            continue
        args = line.split()[1:]
        if args[:2] == ['-o', 'sed']:
            args.extend(['memory.c', '-Wl,--wrap=malloc,--wrap=realloc,--wrap=fopen'])
        subprocess.run(['cc', '-std=gnu99', *args], cwd=work, check=True)
    result = subprocess.check_output(['sh', 'smoke.sh'], cwd=work)
    if result != b'SED_AUTOTOOLS_OK\n':
        raise RuntimeError(result)
    output = subprocess.check_output(['./sed', '-nE', 's/^([A-Z]+)_$/[\\1]/p', 'smoke.in'], cwd=work)
    if output != b'[SED]\n':
        raise RuntimeError(output)
    sys.stdout.buffer.write(result)
