"""Adapt a private copy of the bundled npm 11 CLI for the SrvrOS SDK."""
import json
import shutil
from pathlib import Path
import sys


def adapt(npm):
    # npm-install-checks normally identifies libc only for Linux. Recognize
    # the SDK's own ABI for optional packages, preserving --libc overrides.
    env = npm / "node_modules/npm-install-checks/lib/current-env.js"
    text = env.read_text()
    anchor = "function libc (osName) {"
    if text.count(anchor) != 1:
        raise ValueError("unexpected npm-install-checks platform detector")
    env.write_text(text.replace(anchor, anchor + "\n  if (osName === 'srvros') return 'srvros'"))
    # Arborist otherwise starts every tar extraction at once. Leave room
    # in the guest file tables for simultaneous readers, writers and logs.
    reify = npm / "node_modules/@npmcli/arborist/lib/arborist/reify.js"
    text = reify.read_text()
    for old, new in (
        ("unpacks.push(this[_reifyNode](node))", "unpacks.push(() => this[_reifyNode](node))"),
        ("promiseAllRejectLate(unpacks)", "promiseCallLimit(unpacks, { limit: 4, rejectLate: true })"),
    ):
        if text.count(old) != 1:
            raise ValueError("unexpected Arborist extraction loop")
        text = text.replace(old, new)
    reify.write_text(text)
    # Several concurrent cold TLS connections can reset during a guest
    # install. Set an npm builtin default so project and user settings win.
    with (npm / "npmrc").open("a") as config:
        config.write("\nmaxsockets=2\n")


def native(npm, build):
    """Add SDK artifacts and selectors, without downloading or staging npm archives."""
    here = Path(__file__).parent
    clients = []
    for name, releases in json.loads((here / 'providers.json').read_bytes()).items():
        for version, integrity in releases.items():
            if name in ('rollup', 'rolldown', 'lightningcss', 'oxlint'):
                package = {'rollup': '@rollup/rollup-srvros-x64',
                           'rolldown': '@rolldown/binding-srvros-x64',
                           'oxlint': '@oxlint/binding-srvros-x64',
                           'lightningcss': 'lightningcss-srvros-x64'}[name]
                main = binary = name + '.srvros-x64.node'
            elif name == 'oxlint-tsgolint':
                package = '@oxlint-tsgolint/srvros-x64'
                main = binary = 'tsgolint'
            elif name == 'typescript':
                package = '@typescript/typescript-srvros-x64'
                main, binary = 'lib/tsc', 'tsc'
            elif name == 'esbuild':
                package = '@esbuild/srvros-x64'
                main, binary = 'bin/esbuild', 'esbuild-' + version
            else:
                raise ValueError(name)
            expected = f'https://registry.npmjs.org/{name}/-/{name}-{version}.tgz'
            directory = f'providers/{name}-{version}'
            dest = npm / directory
            (dest / main).parent.mkdir(parents=True)
            shutil.copyfile(build / name / binary, dest / main)
            meta = dict(name=package, version=version, main=main, os=['srvros'], cpu=['x64'],
                        libc=['srvros'], private=True,
                        license={'typescript': 'Apache-2.0', 'lightningcss': 'MPL-2.0'}.get(name, 'MIT'))
            (dest / 'package.json').write_text(json.dumps(meta) + '\n')
            notices = []
            for path in sorted((build / name).glob('LICENSE-*')):
                shutil.copyfile(path, dest / path.name)
                notices.append(path.name)
            clients.append(dict(client=name, name=package, version=version, resolved=expected,
                                integrity=integrity, directory=directory, notices=notices))
    (npm / 'providers.json').write_text(json.dumps(clients, indent=2) + '\n')
    shutil.copyfile(here / 'native.cjs', npm / 'native.cjs')
    # Use npm's abbreviated install metadata for dependency resolution.
    # Pacote still requests full documents for historical/signature checks.
    arborist = npm / 'node_modules/@npmcli/arborist/lib/arborist'
    tree = arborist / 'build-ideal-tree.js'
    text = tree.read_text()
    if text.count('      fullMetadata: true,') != 1 or text.count('await promiseCallLimit(promises)') != 1:
        raise ValueError('Unexpected Arborist manifest resolution')
    text = text.replace('      fullMetadata: true,',
                        '      fullMetadata: !!this.options.fullMetadata,\n      srvrosNative: true,')
    tree.write_text(text.replace('await promiseCallLimit(promises)',
                                 'await promiseCallLimit(promises, { limit: 4 })'))
    # The helper is itself a CLI. Let npm link directly to its executable
    # without changing the public manifest or the graph saved to the lock.
    rebuild = arborist / 'rebuild.js'
    text = rebuild.read_text()
    if text.count('pkg: node.package,') != 1:
        raise ValueError('Unexpected Arborist binary links')
    rebuild.write_text(text.replace('pkg: node.package,',
        "pkg: require('../../../../../native.cjs').binPackage(node),"))
    picker = npm / 'node_modules/npm-pick-manifest/lib/index.js'
    text = picker.read_text()
    anchor = 'const defaultVer = distTags[defaultTag]'
    if text.count(anchor) != 1:
        raise ValueError('Unexpected npm range selection')
    picker.write_text(text.replace(anchor,
        "const defaultVer = (opts.srvrosNative && require('../../../native.cjs').preferred(packument, range)) || distTags[defaultTag]"))
    reify = arborist / 'reify.js'
    text = reify.read_text()
    start = 'await pacote.extract(res, node.path, {'
    end = "      // store nodes don't use Node class"
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError('Unexpected Arborist extraction site')
    text = text.replace(start, 'const extracted = ' + start)
    reify.write_text(text.replace(end,
        "      await require('../../../../../native.cjs')(node, extracted)\n" + end))


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    adapt(dest)
    if len(sys.argv) == 3:
        native(dest, Path(sys.argv[2]))
