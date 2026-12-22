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
if "-o" in sys.argv:
    Path(sys.argv[sys.argv.index("-o") + 1]).write_text(tool)
'''


def check(root, cwd):
    tools = root / 'bin'
    tools.mkdir()
    for tool in ['cc1', 'cc1plus', 'bin/cc']:
        path = root / tool
        path.write_text(RECORDER)
        path.chmod(0o755)
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-o', tools / 'gcc',
                    HERE / 'driver.c'], check=True)
    (tools / 'g++').hardlink_to(tools / 'gcc')
    env = dict(os.environ, SRVROS_GCC_ROOT=str(root), SRVROS_INCLUDE=str(root / 'sdk'),
               SRVROS_CC=str(tools / 'cc'))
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
    assert not list(cwd.glob('combined.*'))
    assert (cwd / 'combined').read_text() == 'cc'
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
        check_marker(root)
    print('GCC driver and tree marker checks passed')
