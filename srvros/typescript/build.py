"""Build the TypeScript 7 command with embedded declarations for SrvrOS/amd64."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

port = Path(__file__).resolve().parent
sys.path.insert(0, str(port.parent))
from esbuild import build as sdk
from rollup.build import fetch

out = Path.cwd() / 'build/typescript'
revision = '715a8bf8d11b6ffac48be74167ea8caefa09e7a7'


def notices(go, src):
    for name in ('LICENSE', 'NOTICE'):
        shutil.copyfile(src.parent / (name + '.txt'), out / ('LICENSE-typescript-' + name))
    shutil.copyfile(src / 'LICENSE', out / 'LICENSE-tsc')
    module_notices(go, src, 'tsc', out)


def module_notices(go, src, command, dest):
    modules = subprocess.check_output([
        go, 'list', '-deps', '-mod=readonly', '-tags', 'netgo,osusergo', '-f',
        '{{if and .Module (not .Module.Main) (not .Module.Replace)}}{{.Module.Path}}@{{.Module.Version}} {{.Module.Dir}}{{end}}',
        './cmd/' + command], cwd=src, text=True)
    with (dest / 'LICENSE-modules').open('wb') as bundle:
        for entry in sorted(set(modules.splitlines())):
            name, path = entry.split(' ', 1)
            licenses = sorted(Path(path).glob('LICENSE*'))
            if not licenses:
                raise ValueError('missing license for ' + name)
            bundle.write((name + '\n').encode())
            for file in licenses:
                bundle.write(file.read_bytes() + b'\n')


def adapt_command(src):
    # Go's Linux signal trampolines cannot be installed on SrvrOS. Keep
    # the SDK's default interrupt/termination actions for this command.
    platform = src / 'cmd/tsc/platform.go'
    text = platform.read_text()
    begin = text.index('func getNpmInstall(')
    end = text.index('\n}', begin) + 2
    text = text[:begin] + (port / 'npm.go.in').read_text() + text[end:]
    text = text.replace('"os/signal"', '"strings"\n\n\t"golang.org/x/sync/singleflight"')
    begin = text.index('func notifySignals(')
    end = text.index('\n}', begin)
    adapted = out / 'overlay/platform.go'
    adapted.write_text(text[:text.index('{', begin)] +
                       '{\n\treturn func() {}' + text[end:])
    overlay = out / 'overlay/overlay.json'
    config = json.loads(overlay.read_text())
    config['Replace'][str(platform)] = str(adapted)
    # handleExit returns io.EOF. Preserve that cause through dispatch
    # cancellation so Server.Run recognizes a clean stdio exit. Other
    # cancellations, including the parent watchdog, remain failures.
    server = src / 'internal/lsp/server.go'
    text = server.read_text()
    exit_case = 'else if errors.Is(err, io.EOF) {\n\t\t\t\tlspExit(nil)'
    receive = 'req, err := s.requestQueue.Get(ctx)\n\t\tif err != nil {'
    if text.count(exit_case) != 1 or text.count(receive) != 1:
        raise ValueError('unexpected TypeScript LSP dispatch loop')
    text = text.replace(exit_case, exit_case.replace('lspExit(nil)', 'lspExit(err)'))
    text = text.replace(receive, receive +
                        '\n\t\t\tif errors.Is(context.Cause(ctx), io.EOF) { return io.EOF }')
    adapted = out / 'overlay/server.go'
    adapted.write_text(text)
    config['Replace'][str(server)] = str(adapted)
    # A cold Node process on the guest filesystem can take longer than
    # five seconds. Keep a finite deadline for an unresponsive mapper.
    mapper = src / 'internal/contentmapper/hostimpl.go'
    text = mapper.read_text()
    timeout = 'const initializeTimeoutSeconds = 5'
    if text.count(timeout) != 1:
        raise ValueError('unexpected content mapper initialization timeout')
    adapted = out / 'overlay/hostimpl.go'
    adapted.write_text(text.replace(timeout, 'const initializeTimeoutSeconds = 60'))
    config['Replace'][str(mapper)] = str(adapted)
    overlay.write_text(json.dumps(config, indent=2))


def prepare():
    go = sdk.prepare(out, 'go1.27.5.linux-amd64.tar.gz',
                     '174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91')
    archive = fetch('typescript-7.1.2.tar.gz',
                    'https://codeload.github.com/microsoft/TypeScript/tar.gz/' + revision,
                    'b99296e570919e70675a3bfbf3379fa0a69399c99ff89841e58342eeda6de5e4', out)
    tree = out / ('TypeScript-' + revision)
    if not tree.exists():
        with tempfile.TemporaryDirectory(dir=out) as tmp, tarfile.open(archive) as tar:
            tar.extractall(tmp, filter='data')
            (Path(tmp) / tree.name).rename(tree)
    src = tree / 'tsc'
    adapt_command(src)
    # Limit host compiler memory for the generated AST and checker packages.
    # The upstream PGO profile targets a different runtime.
    # Keep temporary package archives off the host's RAM-backed /tmp.
    os.environ.update(GOMAXPROCS='1', GOMEMLIMIT='950MiB', GOFLAGS='-pgo=off',
                      GOTMPDIR=str(out))
    return go, src


def build():
    go, src = prepare()
    binary = out / 'tsc'
    sdk.compile_command(go, out, src, 'tsc', binary)
    notices(go, src)
    print(binary)


if __name__ == '__main__':
    build()
