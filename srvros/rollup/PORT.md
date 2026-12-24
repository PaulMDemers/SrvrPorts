# Native Rollup on SrvrOS x86-64

From the matched SrvrOS checkout on x86-64 Linux, use

```sh
make -j2 node-rollup
make -j2 test-node-react NODE_APP_FLAGS=--kvm
```

The first command creates `build/rollup/rollup.srvros-x64.node`. The
second uses it with Node 24.16.0, npm 11.13.0 and Vite 6.3.5.
The [test instructions](../../../docs/node-port.md#native-rollup-react-and-typescript-m30)
cover project creation, offline installation, QEMU and browser checks.
Install the normal SDK dependencies plus Python 3.11+ with tarfile data
filters, curl, a host C compiler, binutils and e2fsprogs. The initial
build downloads Rust, Rollup, crates.io sources and npm tarballs.

## Source and build

[build.py](build.py) downloads the [Rollup 4.40.2 source tag](https://github.com/rollup/rollup/tree/v4.40.2)
with archive SHA-256
`136573b9f4a0eff5412673012d446f2a45dba785bdee4f46668f474afa90f730`.
It stages the original Rust workspace under build/rollup, selects static
archive output for bindings_napi and removes the mimalloc selection and
its three unused lockfile entries. Cargo builds the upstream napi-rs
bindings, SWC parser, AST converter and xxhash implementation with
`--locked`. Crate versions and source digests come from the tag.
Rollup is MIT licensed. The package includes Rollup and dependency
notices alongside the binary.

The recipe uses rustup-init 1.28.2 (SHA-256
`20a06e644b0d9bd2fbdbfd52d42540bdde820ea7df86e92e533c073da0cdd43c`)
to install Rust 1.88.0 with the minimal profile under build/rollup.
The Rust objects use the x86_64-unknown-linux-gnu data ABI. The
[adapter](abi.c) translates stat records, large-file calls and sysconf
selectors to SDK equivalents. Zig compiles this code against the
freestanding SDK and LLD links the archive into an SrvrOS DSO. Only
`napi_register_module_v1` is exported. The build rejects dynamic
dependencies and unsupported relocation types. The SDK loader provides
dynamic TLS, unwind, libc and pthread bindings. The Node executable
provides Node-API and log2.

This profile is specific to the locked dependency set. It uses abort
on Rust panic. Ordinary JavaScript parse errors use Rollup's error
records. A different Rust toolchain or dependency set needs another
ABI and import audit. No general Rust SDK or Linux binary loader is
installed in the guest.

## npm integration

The [packaging tool](../../../tools/node_platform.py) prepares a local
`@rollup/rollup-srvros-x64` optional package and adds the SrvrOS x64
entry to the registry client's platform table. The source lockfile
pins the unmodified registry tarballs. The generated workspace lockfile
records local paths and SHA-512 integrity for the adapted archives.
The analogous esbuild package uses the same platform selectors.
Neither package is published to npm. The M29 test retains the WebAssembly
Rollup profile for comparison.

The [M31 registry image](../../../docs/node-port.md#direct-npm-installs-for-frontend-projects-m31)
downloads the client in the guest using npm. For the pinned public
archive the extraction hook installs the SDK addon and notices under
`rollup/srvros` and adds that directory to the installed client's
platform lookup. The project requires no local archive references.

For [fresh installs](../../../docs/node-port.md#fresh-frontend-dependency-resolution-m32)
npm can prefer 4.40.2 when a dependency range allows it. For example,
Vite 6.4.6 accepts `^4.34.9`. Newer exact versions still need their
own compatible SDK build. npm aliases use the original package identity.

## Verification

The [matched M30 test](../../../docs/node-port.md#m30-verification)
loaded this addon through the installed Rollup client on SrvrOS.
Synchronous and asynchronous parsing, eight concurrent jobs, JSX,
Unicode, syntax errors and three hash encodings passed. Vite transformed
seven modules for the TypeScript template and 32 for React. The guest
served both projects in development and from their production output.

In the [M32 test](../../../docs/node-port.md#m32-verification), npm
resolved the public Rollup client from Vite's range without an existing
lockfile. Both builds and a separate aliased client passed on Q35/KVM.
The aliased client parsed JavaScript asynchronously with the same addon.
