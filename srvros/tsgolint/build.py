"""Build Oxlint's native type-aware engine with the TypeScript SDK."""
import os
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile

port = Path(__file__).resolve().parent
sys.path.insert(0, str(port.parent))
from typescript import build as ts

out = Path.cwd() / 'build/oxlint-tsgolint'
version = '7.1.2000'


def prepare(compiler):
    archive = ts.fetch('tsgolint.tar.gz',
                       'https://codeload.github.com/oxc-project/tsgolint/tar.gz/refs/tags/v' + version,
                       'c5fe00007430d8d0b1dac01ee2cbe5ff2e8f9676389abe68fbc579738c2eb246', out)
    # Follow the upstream init recipe on a private copy of the pinned
    # submodule. Keep its patches out of the standalone compiler and LSP.
    with tempfile.TemporaryDirectory(dir=out) as tmp, tarfile.open(archive) as tar:
        tar.extractall(tmp, filter='data')
        src = Path(tmp) / ('tsgolint-' + version)
        if '-' + ts.revision[:12] + ' ' not in (src / 'go.mod').read_text():
            raise ValueError('unexpected TypeScript revision')
        copy = src / 'typescript/tsc'
        copy.mkdir(parents=True)
        for name in ('cmd', 'internal'):
            shutil.copytree(compiler / name, copy / name)
        for name in ('go.mod', 'go.sum'):
            shutil.copyfile(compiler / name, copy / name)
        for patch in sorted((src / 'patches').glob('*.patch')):
            ts.sdk.run('patch', '-s', '--batch', '--fuzz=0', '-p1', '-i', patch, cwd=copy.parent)
        collections = src / 'internal/collections'
        collections.mkdir(exist_ok=True)
        for file in (copy / 'internal/collections').rglob('*'):
            if file.is_file() and not file.name.endswith('_test.go'):
                shutil.copyfile(file, collections / file.name)
        tree = out / src.name
        if tree.exists():
            tree.rename(Path(tmp) / 'previous')
        src.rename(tree)
    return tree


def build():
    out.mkdir(parents=True, exist_ok=True)
    go, compiler = ts.prepare()
    src = prepare(compiler)
    os.environ['GOWORK'] = str(src / 'go.work')
    ts.sdk.compile_command(go, ts.out, src, 'tsgolint', out / 'tsgolint')
    for name in ('LICENSE', 'THIRD-PARTY-LICENSE'):
        shutil.copyfile(src / name, out / ('LICENSE-tsgolint-' + name))
    for notice in ts.out.glob('LICENSE-*'):
        if notice.name != 'LICENSE-modules':
            shutil.copyfile(notice, out / notice.name)
    ts.module_notices(go, src, 'tsgolint', out)
    print(out / 'tsgolint')


if __name__ == '__main__':
    build()
