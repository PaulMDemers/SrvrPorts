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
level zero. The [CLI patch](cli.patch) rejects type-aware mode before starting
the optional oxlint-tsgolint program. Its Linux process launch
code would otherwise require a separate glibc process ABI.

The public CLI runs under Node.js and loads the native Rust linter through
`@oxlint/binding-srvros-x64`. The [npm adapter](../node/linux/runtime/npm/native.cjs)
adds that platform selector to the installed client after verifying
its exact archive identity. From the installed workspace run
`node_modules/.bin/oxlint --version`. The test covers CLI linting and
the React template's JSON configuration. Type-aware linting via the
separate oxlint-tsgolint package, external plugins and the language
server are outside this profile.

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
