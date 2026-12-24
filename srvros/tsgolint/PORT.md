# Oxlint type-aware engine for SrvrOS x86-64

Run `make -j1 node-tsgolint` from the matched SrvrOS checkout on
x86-64 Linux. Use the [TypeScript prerequisites](../typescript/PORT.md)
and GNU patch. This builds the compiler and
`build/oxlint-tsgolint/tsgolint`, sharing the pinned Go 1.27.5
toolchain, SDK adapter, module cache and memory limits.

## Source and build

[build.py](build.py) verifies the MIT-licensed
[tsgolint v7.1.2000 archive](https://github.com/oxc-project/tsgolint/tree/v7.1.2000)
by SHA-256 `c5fe00007430d8d0b1dac01ee2cbe5ff2e8f9676389abe68fbc579738c2eb246`.
The module graph specifies the same TypeScript commit
`715a8bf8d11b6ffac48be74167ea8caefa09e7a7` as the standalone compiler.
The recipe follows the native part of upstream's init task on a private
copy of the compiler sources, applies the seven bundled patches in order
and copies the collections helpers. It uses the upstream Go workspace
and read-only module graph for the shims and external dependencies.
Go, TypeScript, tsgolint and third-party notices accompany the binary.

## Integration

The [npm image](../node/linux/runtime/npm/stage.py) provides the
private `@oxlint-tsgolint/srvros-x64` executable inside a verified
`oxlint-tsgolint@7.1.2000` installation. The installed JS launcher resolves the SDK executable.
For this exact archive, npm links the command directly to the binary to
keep an extra Node process out of the protocol pipes. The [Oxlint binding](../oxlint/PORT.md)
discovers the project's `.bin/tsgolint`, sends a headless request
and reads diagnostics on a worker thread. This is a helper for Oxlint.

Use `make -j1 test-node-incremental NODE_APP_FLAGS=--kvm` to exercise
the provider in [QEMU](../../../docs/node-port.md#incremental-development-m35).

## M35 verification

The [Q35/KVM checks](../../../docs/node-port.md#m35-verification) used
SrvrOS `42e501994b15447a98afe096f400e0883d17956f` and SrvrPorts
`5c1466a6e3891fe7dafbb2075920bab943b11bf8` plus M35 changes.
The helper SHA-256 was
`4ea0ecbffdd94d27eadbdf3c02f4915894049d184568f1c2ac04f011e8ecc2a9`.
The guest ran the helper through the npm-installed executable link
with no path override. It identified an unhandled Promise and accepted
the same call with a numeric return type.
