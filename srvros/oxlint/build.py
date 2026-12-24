"""Build the Oxlint Node-API binding with the SrvrOS SDK."""
import os
from pathlib import Path
import shutil
import sys

port = Path(__file__).resolve().parent
sys.path.insert(0, str(port.parent))
from rolldown import build as napi

out = Path.cwd() / 'build/oxlint'


def adapt(tree):
    # Use the SDK's spawn ABI for the optional type-aware engine.
    shutil.copyfile(port / 'child.rs', tree / 'crates/oxc_linter/src/srvros_child.rs')
    napi.run('patch', '--batch', '-p1', '-i', port / 'cli.patch', cwd=tree)


def build():
    out.mkdir(exist_ok=True, parents=True)
    napi.configure()
    os.environ['TMPDIR'] = str(out)
    src = napi.prepare('oxlint', 'oxc-project/oxc', '1.99.0',
                       '7068c91a6a0129511005908828db5bb0616019b078d7d74d3ed2c37a51885286',
                       'apps/oxlint', directory=out, prefix='oxlint_v', adapt=adapt)
    # Avoid overlapping the two largest crates on small Linux builders.
    # Split the rule implementations into smaller LLVM modules.
    napi.run('cargo', 'build', '--locked', '--release', '-j1', '--target', napi.target,
             '--config', 'profile.release.package.oxc_linter.codegen-units=256',
             '--config', 'profile.release.package.oxc_linter.opt-level=0',
             '-p', 'oxlint', '--lib', cwd=src)
    napi.rust.notices(src, out, napi.version)
    shutil.copyfile(src / 'LICENSE', out / 'LICENSE-oxlint')
    shutil.copyfile(src / 'THIRD-PARTY-LICENSE', out / 'LICENSE-third-party')
    napi.link('oxlint', src / 'target' / napi.target / 'release/liboxlint.a', out, adapter=port / 'abi.c')


if __name__ == '__main__':
    build()
