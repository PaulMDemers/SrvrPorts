"""Build Vite 8's Node-API libraries with the SrvrOS SDK on x86-64 Linux."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

port = Path(__file__).resolve().parent
sys.path.insert(0, str(port.parent))
from rollup import build as rust

root = Path.cwd()
out = root / 'build/rolldown'
version = '1.100.1'
target = rust.target
run = rust.run

# public name, GitHub repository, tag, SHA-256, binding directory, Cargo package
packages = [
    ('rolldown', 'rolldown/rolldown', '1.6.0',
     'b10c9ce1f093a2f17b72b383db11253bf486f2920cba4b074ce941949599702b',
     'crates/rolldown_binding', 'rolldown_binding'),
    ('lightningcss', 'parcel-bundler/lightningcss', '1.33.0',
     '3197aa5188b66d0d1e5026cbc8b65c4c0c53fdc949f9ed497fe75df2d13f722a',
     'node', 'lightningcss_node'),
]


def prepare(name, repo, tag, digest, binding, *, directory=out, prefix='v', adapt=None):
    archive = rust.fetch(f'{name}-{tag}.tar.gz',
                         f'https://codeload.github.com/{repo}/tar.gz/refs/tags/{prefix}{tag}', digest, directory)
    src = directory / (repo.split('/')[-1] + '-' + (prefix + tag).removeprefix('v'))
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        with tarfile.open(archive) as tar:
            tar.extractall(tmp, filter='data')
        tree = Path(tmp) / src.name
        manifest = tree / binding / 'Cargo.toml'
        text, count = re.subn(r'crate-type = \[(?:"lib", )?"cdylib"(?:, "lib")?\]',
                              'crate-type = ["staticlib"]', manifest.read_text())
        if count != 1:
            raise ValueError(f'unexpected crate type in {manifest}')
        manifest.write_text(text)
        if adapt:
            adapt(tree)
        # Keep Cargo's incremental inputs stable across runs.
        for file in tree.rglob('*'):
            path = src / file.relative_to(tree)
            if file.is_file() and (not path.is_file() or path.read_bytes() != file.read_bytes()):
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, path)
    return src


def link(name, archive, dest, *, adapter=port / "abi.c"):
    zig = root / 'build/tooling/zig/zig'
    obj = dest / 'abi.o'
    run(zig, 'cc', '-target', 'x86_64-freestanding-none', '-ffreestanding', '-fPIC',
        '-mno-red-zone', '-O2', '-Wall', '-Werror', '-fno-stack-protector', '-fno-stack-check',
        '-isystem', root / 'build/sysroot/srvros/include', '-c', adapter, '-o', obj)
    exports = dest / 'export.map'
    exports.write_text('{ global: napi_register_module_v1; local: *; };\n')
    binary = dest / f'{name}.srvros-x64.node'
    wrappers = ['fstat64', 'stat64', 'open64', 'lseek64', 'mmap64', 'sysconf',
                'readdir64', 'lstat64', 'fstatat64', 'openat64']
    run(zig, 'ld.lld', '-m', 'elf_x86_64', '-shared', '--gc-sections', '-z', 'now', '-z', 'relro',
        '-z', 'max-page-size=4096', '--hash-style=both', '--eh-frame-hdr', '--strip-all',
        '--version-script=' + str(exports), '-o', binary,
        *('--wrap=' + n for n in wrappers), obj, '--whole-archive', archive)
    dynamic = subprocess.check_output(['readelf', '-dW', binary], text=True)
    relocs = subprocess.check_output(['readelf', '-rW', binary], text=True)
    unsupported = set(re.findall(r'R_X86_64_(\w+)', relocs)) - {
        '64', 'RELATIVE', 'GLOB_DAT', 'JUMP_SLOT', 'DTPMOD64', 'DTPOFF64'}
    if 'NEEDED' in dynamic or unsupported:
        raise RuntimeError(f'incompatible ELF dependencies or relocations: {unsupported}')
    print(binary, flush=True)


def configure():
    rust.tools(version)
    os.environ.update(CARGO_PROFILE_RELEASE_LTO='false', CARGO_PROFILE_RELEASE_OPT_LEVEL='1',
                      CARGO_PROFILE_RELEASE_CODEGEN_UNITS='64', CARGO_PROFILE_RELEASE_PANIC='abort',
                      CARGO_PROFILE_RELEASE_STRIP='false',
                      CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS=
                      '-C relocation-model=pic -C no-redzone=yes --cfg=rustix_use_libc')


def build():
    out.mkdir(exist_ok=True, parents=True)
    configure()
    for name, repo, tag, digest, binding, package in packages:
        src = prepare(name, repo, tag, digest, binding)
        dest = root / 'build' / name
        dest.mkdir(exist_ok=True)
        run('cargo', 'build', '--locked', '--release', '--target', target,
            '--no-default-features', '-p', package, cwd=src)
        rust.notices(src, dest, version)
        shutil.copyfile(src / 'LICENSE', dest / ('LICENSE-' + name))
        if name == 'rolldown':
            shutil.copyfile(src / 'THIRD-PARTY-LICENSE', dest / 'LICENSE-third-party')
            # Cargo.lock references a pinned git revision of parking_lot_core.
            cache = rust.out / 'cargo/git/checkouts'
            checkout, = cache.glob('parking_lot-*/eb33ab6*')
            for filename in ('LICENSE-APACHE', 'LICENSE-MIT'):
                shutil.copyfile(checkout / filename, dest / (filename + '-parking_lot'))
        link(name, src / 'target' / target / f'release/lib{package}.a', dest)


if __name__ == '__main__':
    build()
