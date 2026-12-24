"""Test the GCC launcher and iterative marker on Linux.

The stand-in programs record command lines. Use the guest smoke scripts to
exercise real code generation, assembly, linking and execution.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from guest import iterative_tree_marker

HERE = Path(__file__).resolve().parent
RECORDER = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
tool = Path(sys.argv[0]).name
with open("trace", "a") as f:
    print(json.dumps(sys.argv), file=f)
if os.getenv("FAIL") == tool:
    sys.exit(23)
for option in ("-MD", "-MMD"):
    if option in sys.argv:
        Path(sys.argv[sys.argv.index(option) + 1]).write_text(option)
if "-o" in sys.argv:
    Path(sys.argv[sys.argv.index("-o") + 1]).write_text(tool)
'''

# SrvrOS restarts its mkstemp sequence for each call. Once a base name
# is unlinked it is eligible again, even while a suffixed file survives.
TEMP_FILES = r'''
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
pid_t getpid(void) { return 42; }
int __real_open(const char *, int, mode_t);
int __wrap_open(const char *path, int flags, mode_t mode) {
    static int injected;
    const char *fail = getenv("FAIL_OPEN");
    if (fail && !injected && !strcmp(path, fail)) {
        injected = 1;
        errno = EIO;
        return -1;
    }
    return __real_open(path, flags, mode);
}
int mkstemp(char *path) {
    char *suffix = path + strlen(path) - 6;
    for (int i = 0; i < 10000; ++i) {
        sprintf(suffix, "%06d", i);
        int fd = open(path, O_RDWR | O_CREAT | O_EXCL, 0600);
        if (fd >= 0 || errno != EEXIST) return fd;
    }
    return -1;
}
int __real_close(int);
int __real_unlink(const char *);
int __wrap_close(int fd) {
    int rc = __real_close(fd);
    if (getenv("FAIL_CLOSE")) { errno = EIO; return -1; }
    return rc;
}
int __wrap_unlink(const char *path) {
    int rc = __real_unlink(path);
    if (!rc) errno = ENOSPC;
    return rc;
}
'''


def check(root, cwd):
    tools = root / 'bin'
    tools.mkdir()
    for tool in ['cc1', 'cc1plus', 'bin/cc', 'bin/gas', 'bin/gld']:
        path = root / tool
        path.write_text(RECORDER)
        path.chmod(0o755)
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-o', tools / 'gcc',
                    HERE / 'driver.c', '-Wl,--wrap=open,--wrap=close,--wrap=unlink', '-x', 'c', '-'],
                   input=TEMP_FILES, text=True, check=True)
    (tools / 'g++').hardlink_to(tools / 'gcc')
    env = dict(os.environ, SRVROS_GCC_ROOT=str(root), SRVROS_INCLUDE=str(root / 'sdk'),
               SRVROS_CC=str(tools / 'cc'), SRVROS_GNU_SDK=str(root))
    if sys.platform.startswith("linux"):
        subprocess.run([sys.executable, HERE.parent / 'tinycc/test_publish.py', HERE / 'driver.c'],
                       cwd=cwd, env=env, check=True)
    trace = cwd / 'trace'

    def run(*argv, status=0, fail=''):
        trace.write_text('')
        process = subprocess.run([tools / argv[0], *argv[1:]], cwd=cwd, text=True,
                                 env=dict(env, FAIL=fail), capture_output=True)
        assert process.returncode == status, (argv, process)
        return process.stdout.strip(), [json.loads(line) for line in trace.read_text().splitlines()]

    assert run('gcc', '-dumpmachine') == ('x86_64-srvros', [])
    assert run('g++', '-dumpversion') == ('4.2.4', [])
    assert 'GCC 4.2.4' in run('gcc', '--version')[0]

    for path in ('one.c', 'two.cpp', 'other.o', 'extra.a'):
        (cwd / path).write_text('preserve')
    _, calls = run('gcc', '-O2', '-I', 'src', '-DTEST', 'one.c', 'two.cpp',
                   'other.o', 'extra.a', '-L.', '-lfoo', '-o', 'combined')
    first, second, link = calls
    assert first[0] == str(root / 'cc1') and first[-1] == 'one.c'
    assert second[0] == str(root / 'cc1plus') and second[-1] == 'two.cpp'
    assert '-I' + str(root / 'cxx') in second and '-I' + str(root / 'cxx') not in first
    assert first[2:6] == ['-O2', '-I', 'src', '-DTEST']
    for kind in ('loops', 'functions', 'labels', 'jumps'):
        option = f'-falign-{kind}=1'
        assert option in first and option in second
    assert link == [str(tools / 'cc'), '-o', 'combined', first[-2], second[-2],
                    'other.o', 'extra.a', '-L.', '-lfoo']
    assert first[-2] != second[-2]
    assert not list(cwd.glob('combined.*'))
    assert (cwd / 'combined').read_text() == 'cc'
    # Repeat with an intermediate left behind by another invocation.
    stale = cwd / first[-2]
    stale.write_text('preserve')
    run('gcc', '-o', 'combined', 'one.c', 'two.cpp')
    assert list(cwd.glob('combined.*')) == [stale] and stale.read_text() == 'preserve'
    stale.unlink()
    for options in ([], ['-fuse-ld=bfd']):
        proc = subprocess.run([tools / 'gcc', *options, '-o', 'broken', 'one.c'], cwd=cwd,
                              env=dict(env, FAIL_CLOSE='1', LC_ALL='C'), capture_output=True)
        assert proc.returncode == 1 and b'Input/output error' in proc.stderr, proc
        expected = b'output broken.000000' if options else b'assembly broken.005376.s'
        assert b'close temporary ' + expected in proc.stderr and b'errno=5' in proc.stderr, proc
        assert not list(cwd.glob('broken*'))
    # Inject one EIO only. A retry would succeed and mask the failure.
    for options, op, kind, filename in (
        ([], 'open', 'assembly', 'broken.005376.s'),
        (['-fuse-ld=bfd'], 'mkstemp', 'output', 'broken.000000'),
        (['-fuse-ld=bfd'], 'open', 'object', 'broken.005377.o'),
        (['-c', '-MD'], 'mkstemp', 'dependencies', 'broken.d.000000'),
    ):
        proc = subprocess.run([tools / 'gcc', *options, '-o', 'broken', 'one.c'], cwd=cwd,
                              env=dict(env, FAIL_OPEN=filename, LC_ALL='C'), text=True,
                              capture_output=True)
        assert proc.returncode == 1 and 'errno=5' in proc.stderr, proc
        assert f'{op} temporary {kind} {filename}: Input/output error' in proc.stderr, proc
        assert not list(cwd.glob('broken*'))
    _, calls = run('g++', 'other.o')
    assert calls[0][-1] == str(root / 'support.o')
    _, calls = run('g++', '-nostdinc++', '-nostdlib++', 'two.cpp')
    assert '-I' + str(root / 'cxx') not in calls[0]
    assert str(root / 'support.o') not in calls[1]
    _, calls = run('gcc', '-c', 'one.c')
    assert calls[1][1:4] == ['-c', '-o', 'one.o']
    run('gcc', '-S', 'one.c')
    assert (cwd / 'one.s').read_text() == 'cc1'
    _, calls = run('gcc', '-E', 'one.c')
    assert '-E' in calls[0] and '-o' not in calls[0]
    run('gcc', '-o', './one.c', 'one.c', status=1)
    assert (cwd / 'one.c').read_text() == 'preserve'
    run('gcc', '-c', 'one.c', 'two.cpp', status=2)
    for tool in ['cc1', 'cc1plus', 'cc']:
        run('gcc', '-o', 'broken', 'one.c', 'two.cpp', status=23, fail=tool)
        assert not list(cwd.glob('broken*'))

    bfd = '-fuse-ld=bfd'
    _, (front, assemble) = run('gcc', '-c', '-MMD', '-Iproject', 'one.c')
    assert front[front.index('-MQ') + 1] == 'one.o'
    assert front.index('-Iproject') < front.index('-isystem')
    assert assemble[0] == str(tools / 'cc')
    assert (cwd / 'one.d').read_text() == '-MMD'
    _, (front, assemble) = run('g++', bfd, '-g', '-c', '-MD', '-MP', '-MFtwo.dep',
                               '-MT', 'target', 'two.cpp')
    assert front[front.index('-MT') + 1] == 'target'
    assert '-gdwarf-2' in front and '-MP' in front and str(root / 'cxx') in front
    assert assemble[:3] == [str(tools / 'gas'), '--64', '-o']
    assert assemble[4] == front[-2]
    assert (cwd / 'two.dep').read_text() == '-MD'
    assert (cwd / 'two.o').read_text() == 'gas'
    _, (front, first, second, link) = run('g++', bfd, '-g', '-static', 'one.S',
                                         'other.o', 'raw.s', '-L.', '-lfoo', 'extra.a')
    assert '-lang-asm' in front and '-E' in front and '-gdwarf-2' not in front
    assert first[4:] == [front[-2], '--gdwarf-2'] and second[4:] == ['raw.s', '--gdwarf-2']
    assert first[3] != second[3]
    assert link[:7] == [str(tools / 'gld'), '-static', '-z', 'max-page-size=4096',
                        '-T', str(root / 'app.ld'), '-o']
    assert link[8:] == [str(root / 'lib/crt.o'), first[3], 'other.o', second[3],
                        '-L.', '-lfoo', 'extra.a', str(root / 'support.o'),
                        '-L' + str(root / 'lib'), '--start-group',
                        str(root / 'lib/libsrvrui.a'), str(root / 'lib/libc.a'), '--end-group']
    assert (cwd / 'a.out').read_text() == 'gld' and not list(cwd.glob('a.out.*'))
    _, (link,) = run('g++', bfd, '-nostdlib', 'other.o')
    assert link[8:] == ['other.o', '-L' + str(root / 'lib')]
    _, (front, gas, shared) = run('g++', bfd, '-shared', '-o', './consumer.so', 'two.cpp', 'lib.so')
    assert '-fPIC' in front and gas[0] == str(tools / 'gas')
    assert shared[shared.index('-soname') + 1] == 'consumer.so'
    assert shared[-2:] == [gas[3], 'lib.so']
    assert '-shared' in shared and '--hash-style=sysv' in shared
    assert '-static' not in shared and '-T' not in shared and '--start-group' not in shared
    assert not any(x.endswith('crt.o') or x.endswith('support.o') for x in shared)
    for options in [('-shared',), ('-fPIC',), (bfd, 'lib.so'), (bfd, '-shared', '-o', 'x.so', '-c'),
                    (bfd, '-shared', '-o', 'x.so', '-static'), (bfd, '-shared'),
                    (bfd, '-shared', '-o', 'invalid name.so'),
                    ('-MMD',), ('-MP', '-c'), ('-MF', 'bad', '-c'),
                    ('-g', '-c'), ('-MMD', '-c', '-MTa', '-MQb')]:
        assert not run('gcc', *options, 'one.c', status=2)[1]
    for path in ('one.c', './one.o', '.'):
        run('gcc', '-c', '-MD', '-MF', path, 'one.c', status=1)
    run('gcc', bfd, '-c', '-MD', '-MF', './alias.o', '-o', 'alias.o', 'one.c', status=1)
    assert not list(cwd.glob('alias.o*'))
    for tool in ['cc1', 'gas', 'cc']:
        options = [] if tool == 'cc' else [bfd]
        run('gcc', *options, '-c', '-MD', '-MQone.o', 'one.c', fail=tool, status=23)
        assert (cwd / 'one.o').read_text() == 'cc' and (cwd / 'one.d').read_text() == '-MMD'
        assert not list(cwd.glob('one.[od].*'))
    run('gcc', bfd, 'one.c', '-o', 'combined', fail='gld', status=23)
    assert (cwd / 'combined').read_text() == 'cc' and not list(cwd.glob('combined.*'))
    assert (cwd / 'one.c').read_text() == 'preserve'


def check_live(root, cwd):
    # Install recorder tools under the live paths. No compiler environment
    # variables or developer SDK are required for either link mode.
    prefix = root / 'out/local'
    gcc = prefix / 'lib/gcc'
    helpers = prefix / 'libexec/gcc'
    sdk = root / 'fat/sdk'
    cc = root / 'fat/bin/cc'
    tools = prefix / 'bin'
    for path in (helpers / 'cc1', helpers / 'cc1plus', tools / 'gas', tools / 'gld', cc):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(RECORDER)
        path.chmod(0o755)
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-DSRVRPORTS',
                    f'-DSRVROS_FS_ROOT="{root}"', '-o', tools / 'gcc', HERE / 'driver.c'],
                   check=True)
    (tools / 'g++').hardlink_to(tools / 'gcc')
    assert b'/devkit/' not in (tools / 'gcc').read_bytes()
    env = {k: v for k, v in os.environ.items() if not k.startswith('SRVROS_')}
    trace = cwd / 'trace'

    def run(*args, **overrides):
        trace.write_text('')
        subprocess.run([tools / args[0], *args[1:]], cwd=cwd, env=dict(env, **overrides),
                       check=True)
        return [json.loads(line) for line in trace.read_text().splitlines()]

    front, second, link = run('gcc', 'one.c', 'two.cpp', '-o', 'live')
    assert front[0] == str(helpers / 'cc1') and second[0] == str(helpers / 'cc1plus')
    assert front.count('-I' + str(sdk / 'include')) == 1
    assert '-I' + str(gcc / 'cxx') in second and '-I' + str(gcc / 'include') in front
    assert link == [str(cc), '-o', 'live', front[-2], second[-2]]
    front, assemble, link = run('g++', '-fuse-ld=bfd', 'two.cpp', '-o', 'live')
    assert assemble[0] == str(tools / 'gas') and link[0] == str(tools / 'gld')
    assert link[5] == str(gcc / 'app.ld')
    assert link[8:] == [str(sdk / 'lib/crt.o'), assemble[3], str(gcc / 'support.o'),
                        '-L' + str(sdk / 'lib'), '--start-group',
                        str(sdk / 'lib/libsrvrui.a'), str(sdk / 'lib/libc.a'), '--end-group']
    # Test before installation, with the front ends in a build directory.
    staged = root / 'stage'
    helpers.rename(staged)
    front, link = run('g++', 'two.cpp', '-o', 'live', SRVROS_GCC_ROOT=str(staged))
    assert front[0] == str(staged / 'cc1plus') and '-I' + str(staged / 'cxx') in front
    assert link[-1] == str(staged / 'support.o')
    front, _ = run('gcc', '-c', '-MMD', 'one.c', SRVROS_GCC_ROOT=str(staged))
    assert front.count(str(sdk / 'include')) == 1
    assert not list(cwd.glob('live.*'))


def check_marker(root):
    # Exercise the actual transformation with a small model of GCC's tree:
    # chains, nested edges, repeated references, cycles and multiple GC runs.
    source = root / 'marker.c'
    source.write_text('''#include <assert.h>
#include <stdlib.h>
#define XRESIZEVEC(T, p, n) ((T *) realloc(p, (n) * sizeof(T)))
union lang_tree_node {
  struct {
    int marked, visited;
    union lang_tree_node *chain, *left, *right;
  } t;
};
static int ggc_test_and_set_mark (union lang_tree_node *x) {
  if (!x || x->t.marked) return 0;
  return x->t.marked = 1;
}
void
gt_ggc_mx_lang_tree_node (void *x_p)
{
  union lang_tree_node *x = x_p, *xlimit = x;
  while (ggc_test_and_set_mark (xlimit))
    xlimit = xlimit->t.chain;
  while (x != xlimit)
    {
      assert (!x->t.visited++);
      gt_ggc_mx_lang_tree_node (x->t.left);
      gt_ggc_mx_lang_tree_node (x->t.right);
      x = x->t.chain;
    }
}
int main (void) {
  enum { N = 8192 };
  static union lang_tree_node nodes[N][3];
  for (int i = 0; i < N; ++i) {
    nodes[i][0].t.chain = &nodes[i][1];
    nodes[i][1].t.left = &nodes[i][2];
    nodes[i][1].t.right = &nodes[(i+1)%N][0];
    nodes[i][2].t.left = &nodes[i][1];
  }
  for (int pass = 0; pass < 2; ++pass) {
    gt_ggc_mx_lang_tree_node (&nodes[0][0]);
    gt_ggc_mx_lang_tree_node (&nodes[N/2][1]);
    for (int i = 0; i < N; ++i)
      for (int j = 0; j < 3; ++j) {
        assert (nodes[i][j].t.marked && nodes[i][j].t.visited);
        nodes[i][j].t.marked = nodes[i][j].t.visited = 0;
      }
  }
}
''')
    iterative_tree_marker(source)
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-o', root / 'marker', source],
                   check=True)
    subprocess.run([root / 'marker'], check=True)


def check_page_groups(stage):
    # Inspect the preprocessed release to catch configure headers silently
    # re-enabling the mmap implementation after the staging adaptation.
    macros = subprocess.check_output(
        ['cc', '-E', '-dM', '-DHAVE_CONFIG_H', '-DIN_GCC', '-Isrc/gcc',
         '-Isrc/include', '-Isrc/libcpp/include', '-Isrc/libdecnumber',
         'src/gcc/ggc-page.c'], cwd=stage, text=True)
    definitions = {line.split()[1] for line in macros.splitlines()
                   if line.startswith('#define ')}
    assert 'USING_MALLOC_PAGE_GROUPS' in definitions and 'USING_MMAP' not in definitions


if __name__ == '__main__':
    if len(sys.argv) > 2:
        raise SystemExit('usage: test_host.py [staged-gcc-directory]')
    if len(sys.argv) == 2:
        check_page_groups(Path(sys.argv[1]))
        print('GCC staged page group check passed')
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        cwd = root / 'project'
        cwd.mkdir()
        check(root, cwd)
        check_live(root, cwd)
        check_marker(root)
    print('GCC driver and tree marker checks passed')
