"""Build the x64 SrvrOS Rollup Node-API addon from pinned Rust sources."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import tomllib

root = Path.cwd()
port = Path(__file__).resolve().parent
out = root / 'build/rollup'
version = '4.40.2'
toolchain = '1.88.0'
target = 'x86_64-unknown-linux-gnu'


def run(*args, **opts):
    subprocess.run(args, check=True, **opts)


def fetch(name, url, digest, directory=out):
    path = directory / name
    if not path.exists():
        tmp = path.with_suffix('.part')
        run('curl', '-fsSL', '--retry', '3', '-o', tmp, url)
        tmp.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'bad checksum for {path}')
    return path


def tools(version=toolchain):
    out.mkdir(exist_ok=True, parents=True)
    # Keep the host compiler and its module cache private to this build.
    cargo = out / 'cargo'
    os.environ.update(CARGO_HOME=str(cargo), RUSTUP_HOME=str(out / 'rustup'),
                      PATH=str(cargo / 'bin') + os.pathsep + os.environ['PATH'],
                      RUSTUP_TOOLCHAIN=version, CARGO_BUILD_JOBS='2')
    init = fetch('rustup-init',
                 f'https://static.rust-lang.org/rustup/archive/1.28.2/{target}/rustup-init',
                 '20a06e644b0d9bd2fbdbfd52d42540bdde820ea7df86e92e533c073da0cdd43c')
    if not (cargo / 'bin/rustup').is_file():
        init.chmod(0o755)
        run(init, '-y', '--profile', 'minimal', '--no-modify-path', '--default-toolchain', version)
    elif not (out / 'rustup/toolchains' / f'{version}-{target}/bin/rustc').exists():
        run('rustup', 'toolchain', 'install', version, '--profile', 'minimal', '--no-self-update')


def prepare():
    tar = fetch('rollup.tar.gz',
                f'https://codeload.github.com/rollup/rollup/tar.gz/refs/tags/v{version}',
                '136573b9f4a0eff5412673012d446f2a45dba785bdee4f46668f474afa90f730')
    dest = out / f'rollup-{version}'
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        with tarfile.open(tar) as archive:
            archive.extractall(tmp, filter='data')
        src = Path(tmp) / dest.name
        # Use the process allocator. The SDK linker owns the final DSO.
        manifest = src / 'rust/bindings_napi/Cargo.toml'
        text = manifest.read_text().replace('"cdylib"', '"staticlib"')
        manifest.write_text(text[:text.index('[target.')] + text[text.index('[build-dependencies]'):])
        lib = manifest.parent / 'src/lib.rs'
        text = lib.read_text()
        lib.write_text(text[:text.index('#[cfg(all(')] + text[text.index('pub struct ParseTask'):])
        lock = src / 'rust/Cargo.lock'
        parts = lock.read_text().replace(' "mimalloc-rust",\n', '').split('[[package]]')
        lock.write_text('[[package]]'.join(p for p in parts if not re.match(
            r'\s*name = "(cty|mimalloc-rust|mimalloc-rust-sys)"', p)))
        for file in (src / 'rust').rglob('*'):
            if file.is_file():
                path = dest / file.relative_to(src)
                if not path.exists() or path.read_bytes() != file.read_bytes():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(file, path)
        shutil.copyfile(src / 'LICENSE.md', out / 'LICENSE-rollup')
        shutil.copyfile(src / 'LICENSE-CORE.md', out / 'LICENSE-core')
    return dest / 'rust'


def notices(src, directory=out, version=toolchain):
    docs = out / 'rustup/toolchains' / f'{version}-{target}/share/doc/rust'
    shutil.copyfile(docs / 'COPYRIGHT-library.html', directory / 'LICENSE-rust.html')
    # Include the registry crates present from this locked build. Only
    # host/target-selected crates are necessarily downloaded.
    registry = out / 'cargo/registry/src'
    with (directory / 'LICENSE-crates').open('wb') as bundle:
        for entry in tomllib.loads((src / 'Cargo.lock').read_text())['package']:
            if 'source' not in entry:
                continue
            name = entry['name'] + '-' + entry['version']
            for path in registry.glob('*/' + name):
                pkg = tomllib.loads((path / 'Cargo.toml').read_text())['package']
                line = f"{name}  {pkg.get('license', '')}  {pkg.get('repository', '')}"
                bundle.write(('\n' + line + '\n').encode())
                for file in sorted(path.iterdir()):
                    if file.is_file() and file.name.lower().startswith(('license', 'notice', 'copying')):
                        bundle.write(file.read_bytes() + b'\n')


def build():
    out.mkdir(exist_ok=True, parents=True)
    tools()
    src = prepare()
    os.environ.update(CARGO_PROFILE_RELEASE_LTO='false', CARGO_PROFILE_RELEASE_OPT_LEVEL='1',
                      CARGO_PROFILE_RELEASE_PANIC='abort', CARGO_PROFILE_RELEASE_STRIP='false',
                      CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS='-C relocation-model=pic -C no-redzone=yes')
    run('cargo', 'build', '--locked', '--target', target, '--release', '-p', 'bindings_napi', cwd=src)
    notices(src)
    zig = root / 'build/tooling/zig/zig'
    run(zig, 'cc', '-target', 'x86_64-freestanding-none', '-ffreestanding', '-fPIC',
        '-mno-red-zone', '-O2', '-Wall', '-Werror', '-fno-stack-protector', '-fno-stack-check',
        '-isystem', root / 'build/sysroot/srvros/include', '-c', port / 'abi.c', '-o', out / 'abi.o')
    exports = out / 'export.map'
    exports.write_text('{ global: napi_register_module_v1; local: *; };\n')
    binary = out / 'rollup.srvros-x64.node'
    run(zig, 'ld.lld', '-m', 'elf_x86_64', '-shared', '--gc-sections', '-z', 'now', '-z', 'relro',
        '-z', 'max-page-size=4096', '--hash-style=both', '--eh-frame-hdr', '--strip-all',
        '--version-script=' + str(exports), '-o', binary,
        *('--wrap=' + n for n in ('fstat64', 'stat64', 'open64', 'lseek64', 'mmap64', 'sysconf')),
        out / 'abi.o', '--whole-archive', src / 'target' / target / 'release/libbindings_napi.a')
    dynamic = subprocess.check_output(['readelf', '-dW', binary], text=True)
    relocs = subprocess.check_output(['readelf', '-rW', binary], text=True)
    unsupported = set(re.findall(r'R_X86_64_(\w+)', relocs)) - {
        '64', 'RELATIVE', 'GLOB_DAT', 'JUMP_SLOT', 'DTPMOD64', 'DTPOFF64'}
    if 'NEEDED' in dynamic or unsupported:
        raise RuntimeError(f'incompatible ELF dependencies or relocations: {unsupported}')
    print(binary)


if __name__ == '__main__':
    build()
