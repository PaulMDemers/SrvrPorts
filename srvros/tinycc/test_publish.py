"""Check both Linux-hosted SDK drivers with failures at each output rename."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

# Fail one rename in the driver, either before the name changes or after
# publication, matching the two possible outcomes of a guest I/O error.
WRAPPER = r"""
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int __real_rename(const char *, const char *);
int __wrap_rename(const char *src, const char *dst) {
    static int seen;
    const char *path = getenv("TEST_RENAME_PATH");
    if (!path || seen || strcmp(path, getenv("TEST_BACKUP") ? src : dst)) return __real_rename(src, dst);
    seen = 1;
    if (getenv("TEST_AFTER") && __real_rename(src, dst)) abort();
    errno = EIO;
    return -1;
}
"""

with tempfile.TemporaryDirectory() as folder:
    work = Path(folder)
    cc = work / 'gcc'
    subprocess.run(['cc', '-Wl,--wrap=rename', *sys.argv[1:], '-x', 'c', '-', '-o', cc],
                   input=WRAPPER, text=True, check=True)
    source, obj, rule = [work / ('pair.' + suffix) for suffix in 'cod']
    source.write_text('int value = 42;\n')
    args = [cc, '-c', '-MMD', '-o', obj, source]
    subprocess.run(args, check=True)
    expected = obj.read_bytes(), rule.read_bytes()
    for existing in (True, False):
        for step in ('object', 'rule', 'backup') if existing else ('object', 'rule'):
            for after in (False, True):
                obj.write_bytes(b'previous object')
                if existing:
                    rule.write_bytes(b'previous dependencies')
                else:
                    rule.unlink(missing_ok=True)
                env = dict(os.environ, TEST_RENAME_PATH=str(obj if step == 'object' else rule))
                if step == 'backup':
                    env['TEST_BACKUP'] = '1'
                if after:
                    env['TEST_AFTER'] = '1'
                proc = subprocess.run(args, env=env, capture_output=True)
                assert proc.returncode == 1, proc
                if after and step == 'object':
                    assert (obj.read_bytes(), rule.read_bytes()) == expected
                else:
                    assert obj.read_bytes() == b'previous object'
                    if existing:
                        assert rule.read_bytes() == b'previous dependencies'
                    else:
                        assert not rule.exists()
                assert not list(work.glob('pair.?.*'))
    rule.write_bytes(b'previous dependencies')
    subprocess.run(args, check=True)
    assert (obj.read_bytes(), rule.read_bytes()) == expected
    assert not list(work.glob('pair.?.*'))
