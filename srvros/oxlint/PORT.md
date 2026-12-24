# Oxlint for SrvrOS x86-64

Use the [Rolldown prerequisites](../rolldown/PORT.md) in a matched SrvrOS
checkout on x86-64 Linux with GNU patch installed. Run

```sh
make -j2 node-oxlint
make -j1 node-frontend-registry-image
make -j1 test-node-typescript NODE_APP_FLAGS=--kvm
```

The image also builds [TypeScript](../typescript/PORT.md). The test uses
both tools in [fresh Vite projects](../../../docs/node-port.md#native-typescript-7-and-oxlint-m34).

## Sources and adaptation

[build.py](build.py) verifies the MIT-licensed
[Oxc oxlint_v1.99.0 archive](https://github.com/oxc-project/oxc/tree/oxlint_v1.99.0)
with SHA-256 `7068c91a6a0129511005908828db5bb0616019b078d7d74d3ed2c37a51885286`.
The recipe uses Rust 1.100.1, the upstream Cargo.lock, the default
Node-API feature and the SDK allocator. It changes the generated binding
crate to a static archive and reuses the [Rolldown SDK link](../rolldown/build.py).
It stages Oxc, third-party, Rust and crate notices with the result.
To limit peak compiler memory on small hosts, Cargo uses one job and
builds the rule crate with 256 code generation units at optimization
level zero. The [CLI patch](cli.patch) uses the [Rust adapter](child.rs)
and [SDK bridge](abi.c) for the optional [tsgolint](../tsgolint/PORT.md)
process. The SDK owns the spawn actions, process ID, close-on-exec
pipes, termination and wait status. Oxlint retains executable discovery,
headless protocol framing, its reader thread and diagnostic processing.

The public CLI runs under Node.js and loads the native Rust linter through
`@oxlint/binding-srvros-x64`. The [npm adapter](../node/linux/runtime/npm/native.cjs)
adds that platform selector to the installed client after verifying
its exact archive identity. From the installed workspace run
`node_modules/.bin/oxlint --version`. The test covers CLI linting and
the React template's JSON configuration. With `oxlint-tsgolint@7.1.2000`
installed, run `node_modules/.bin/oxlint --type-aware`. The
[M35 suite](../../../docs/node-port.md#incremental-development-m35)
checks type-dependent findings. For editor diagnostics run
`node_modules/.bin/oxlint --lsp` in the project. The
[M36 client](../node/linux/runtime/npm/react/oxserver.mjs)
uses the existing stdio support in the native binding. It exercises
pull diagnostics, document changes and quick fixes with the React
configuration. External Oxlint plugins remain untested.

## Verification

The [M34 results](../../../docs/node-port.md#m34-verification) used
SrvrOS `339c52974f24f7a5deb68fd7c7647090a823f0e2` and SrvrPorts
`b6d3c3a93e31067ebdb9b6bbc9d7e3d4ef812bca` with local M33 and M34
changes. The Linux repeat link was byte-identical. Q35/KVM ran the
installed CLI from public npm and checked its version and exit codes.
Oxlint flagged a debugger statement with exit 1. The vanilla and React
projects passed with 96 and 116 rules respectively. The verified binding
SHA-256 was
`0ec0c609979f00d2ce8bf01df1ab13d92adf6b9cd20d7b9b24988120bf0cb6e3`.

### M35 verification

The [Q35/KVM checks](../../../docs/node-port.md#m35-verification) used
SrvrOS `42e501994b15447a98afe096f400e0883d17956f` and SrvrPorts
`5c1466a6e3891fe7dafbb2075920bab943b11bf8` plus M35 changes.
The M35 binding SHA-256 was
`ade05985b34068f57b8a0e2f605cec1b7d202737e6300e194d7586506298da44`.
The type-dependent failure and correction passed, followed by a clean
React lint with 131 rules.

### M36 verification

The [editor suite](../../../docs/node-port.md#m36-verification) reused
the M35 binding in Q35/KVM. The installed `oxlint --lsp` reported a
React Hooks error, returned an applicable debugger quick fix, refreshed
diagnostics for unsaved edits and shut down with status zero.
