"""Build the native esbuild services against the SrvrOS SDK on Linux/amd64."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path.cwd()
port = Path(__file__).resolve().parent
out = root / 'build/esbuild'
toolchain = 'go1.24.6.linux-amd64.tar.gz'
digest = 'bbca37cc395c974ffa4893ee35819ad23ebb27426df87af92e93a9ec66ef8712'
packages = {
    '0.28.1': 'h1:ds+yuRyUaZGx++GR56CrCeuXh8PVhVM4xq8v7PNELFc=',
    '0.25.12': 'h1:7kIg7aG2++vhheW5YCzut1q1AjehYVQU752NcMuGVsw=',
    '0.21.5': 'h1:oShm8TT5QUhf6vM7teg0nmd14eHu64dPmVluC2f4DMg=',
}


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def prepare(out, toolchain, digest):
    out.mkdir(parents=True, exist_ok=True)
    archive = out / toolchain
    if not archive.exists():
        run('curl', '--fail', '--location', '--retry', '3', 'https://dl.google.com/go/' + toolchain,
            '-o', out / 'go.tmp')
        (out / 'go.tmp').replace(archive)
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise SystemExit(f'incorrect digest for {archive}')
    if not (out / 'go/bin/go').is_file():
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            run('tar', '-xf', archive, '-C', tmp)
            (Path(tmp) / 'go').rename(out / 'go')
    os.environ.update(GOPATH=str(out / 'gopath'), GOROOT=str(out / 'go'),
                      GOOS='linux', GOARCH='amd64', GOAMD64='v1', GOENV='off', GOWORK='off',
                      GOTOOLCHAIN='local', CGO_ENABLED='1', GOMAXPROCS='2',
                      SRV_OUT=str(out), SRV_ROOT=str(root))
    go = out / 'go/bin/go'
    run(sys.executable, port / 'overlay.py', out / 'overlay')
    for src in ('sdk.c', 'call.S'):
        run('build/tooling/zig/zig', 'cc', '-target', 'x86_64-freestanding-none',
            '-std=gnu11', '-ffreestanding', '-fno-stack-protector', '-fno-stack-check',
            '-fno-lto', '-fno-PIC', '-mno-red-zone', '-O2', '-Wall', '-Werror',
            '-isystem', 'build/sysroot/srvros/include', '-c', port / src, '-o', out / (src.split('.')[0] + '.o'))
    shutil.copyfile(out / 'go/LICENSE', out / 'LICENSE-go')
    return go


def compile_command(go, out, src, command, binary):
    # Go doesn't track the external driver's SDK and adapter objects.
    # Always link a fresh output while reusing cached Go packages.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        linked = Path(tmp) / binary.name
        run(go, 'build', '-overlay', out / 'overlay/overlay.json', '-trimpath',
            '-buildvcs=false', '-tags', 'netgo,osusergo', '-mod=readonly',
            '-ldflags', f'-s -w -linkmode=external -extld={port}/link',
            '-o', linked, './cmd/' + command, cwd=src)
        run('strip', linked)
        linked.replace(binary)


def build():
    go = prepare(out, toolchain, digest)
    for version, checksum in packages.items():
        module = 'github.com/evanw/esbuild@v' + version
        meta = json.loads(subprocess.check_output([go, 'mod', 'download', '-json', module]))
        if meta['Sum'] != checksum or meta['GoModSum'] != 'h1:D2vIQZqV/vIf/VRHtViaUtViZmG7o+kKmlBfVQuRi48=':
            raise SystemExit('unexpected Go module ' + module)
        binary = out / ('esbuild-' + version)
        compile_command(go, out, meta['Dir'], 'esbuild', binary)
        shutil.copyfile(Path(meta['Dir']) / 'LICENSE.md', out / ('LICENSE-' + version))
        print(binary)
    sys_module = out / 'gopath/pkg/mod/golang.org/x/sys@v0.0.0-20220715151400-c0bba94af5f8'
    shutil.copyfile(sys_module / 'LICENSE', out / 'LICENSE-x-sys')


if __name__ == '__main__':
    build()
