# TypeScript 7 for SrvrOS x86-64

From a matched SrvrOS checkout on x86-64 Linux, use the
[esbuild prerequisites](../esbuild/PORT.md) and run

```sh
make node-typescript
make -j1 node-frontend-registry-image
make -j1 test-node-typescript NODE_APP_FLAGS=--kvm
```

The first target builds `build/typescript/tsc`. The image also needs the
[Rust toolchain](../rolldown/PORT.md). The test covers both tools on
fresh [Vite workspaces](../../../docs/node-port.md#native-typescript-7-and-oxlint-m34).

## Sources and adaptation

[build.py](build.py) verifies the following downloads by SHA-256.

- [TypeScript 7.1.2](https://github.com/microsoft/TypeScript/tree/715a8bf8d11b6ffac48be74167ea8caefa09e7a7/tsc)
  from the public client's gitHead, Apache-2.0.
  Archive `b99296e570919e70675a3bfbf3379fa0a69399c99ff89841e58342eeda6de5e4`.
- [Go 1.27.5](https://go.dev/dl/#go1.27.5), linux-amd64, BSD-3-Clause.
  Archive `174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91`.

The recipe uses a single Go compiler worker, a 950 MiB soft heap
limit and disk-backed temporary archives under `build/typescript`.
The build omits the upstream profile-guided optimization data.

Go builds the upstream `tsc/cmd/tsc` package with its bundled standard
declarations and read-only module graph. The module checksums come from
`tsc/go.sum`. The recipe stages Go, TypeScript and linked module notices.
It reuses the [Go overlay](../esbuild/overlay.py), [SDK adapter](../esbuild/sdk.c)
and external linker. The executable path comes from `srv_exepath` so the
compiler can probe filesystem case sensitivity. The command overlay
leaves SIGINT and SIGTERM to the OS. Go's Linux signal trampolines and
graceful cancellation through those handlers are unavailable.

The [npm adapter](../node/linux/runtime/npm/native.cjs) installs
`@typescript/typescript-srvros-x64` inside the matching verified client.
The client's own `tsc` launcher checks file ownership and resolves the
native command. Run `node_modules/.bin/tsc --version` from the installed
workspace. For watch mode run `tsc --watch --noEmit` in a project.
Configure an LSP client to launch the installed `tsc` with
`--lsp --stdio`. The [M35 test](../../../docs/node-port.md#incremental-development-m35)
uses the SDK's inotify and poll interfaces, checks versioned editor
changes over stdio and exercises project references. The SDK implements
signal zero for the server's parent process check.

## Editor processes

For [M36](../../../docs/node-port.md#editor-extensions-m36), launch
the installed CLI with `--lsp --stdio`. Include the SDK npm launcher
in `PATH` and use a writable `HOME` or `XDG_CACHE_HOME`. The server
uses the upstream typings installer and passes its npm arguments
through [a queue](npm.go.in) to the SDK process adapter. One server
shares simultaneous identical requests and serializes npm cache
updates. Separate server processes have independent queues.

TypeScript 7 uses content mappers for project-specific file formats.
Only enable `runExternalCode` in trusted workspaces. Set the
`nodeExecutablePath` initialization option to the guest Node executable.
The command overlay allows up to 60 seconds for cold mapper startup.
Legacy JavaScript language service plugins use a separate npm-installed
TypeScript 5.9.3 tsserver in the M36 test.

## Verification

The [M34 results](../../../docs/node-port.md#m34-verification) used
SrvrOS `339c52974f24f7a5deb68fd7c7647090a823f0e2` and SrvrPorts
`b6d3c3a93e31067ebdb9b6bbc9d7e3d4ef812bca` with local M33 and M34
changes. The Linux repeat link was byte-identical. Q35/KVM ran the
installed CLI from public npm and checked its version and exit codes.
The compiler rejected a bad assignment with TS2322, checked the vanilla,
React and Vite configurations and generated both React project build
records. The verified compiler SHA-256 was
`ad9503e54a16f3ae73b252775f708d1c431ed96e22add4e188a7e45ef93ed0af`.

### M35 verification

The [Q35/KVM checks](../../../docs/node-port.md#m35-verification) used
SrvrOS `42e501994b15447a98afe096f400e0883d17956f` and SrvrPorts
`5c1466a6e3891fe7dafbb2075920bab943b11bf8` plus M35 changes.
The M35 CLI SHA-256 was
`1652fb99f7f92e9a765bf29b492355a59846ac65869c07fb1debce17dd3a870d`.
Watch mode, incremental references and stdio requests including
shutdown passed. The command overlay preserves the normal EOF cause
when the language server cancels its dispatch queue on exit.

### M36 verification

The [Q35/KVM suite](../../../docs/node-port.md#m36-verification) used
the compiler with SHA-256
`5cecff30785d6b5536b09f3267653116d8ff5bc90977f85cab320c5c95ae1148`.
The installed server launched a Node content mapper and acquired
`@types/lodash` 4.17.28 through the SDK npm launcher from an empty
typings cache. Hover, mapped and acquired diagnostics, corrections
and shutdown passed.
