# Rolldown and Lightning CSS on SrvrOS x86-64

Vite 8 uses Rolldown for JavaScript bundling and Lightning CSS for
production CSS minification. These bindings use Node-API. From the
matched SrvrOS checkout on x86-64 Linux, run

```sh
make -j2 node-rolldown
make -j2 node-frontend-registry-image
make -j2 test-node-rolldown NODE_APP_FLAGS=--kvm
```

Each target includes the preceding one. Use the [Rollup host prerequisites](../rollup/PORT.md)
plus Git access to the pinned parking_lot fork. The first Cargo build
requires the Rust distribution, GitHub and crates.io. Allow several
GiB of Linux build space and 2048 MiB of guest RAM. The [Node guide](../../../docs/node-port.md#vite-8-with-native-rolldown-m33)
covers the workspace, browser and public registry tests.

## Sources

The [recipe](build.py) verifies GitHub source archives with SHA-256.

- [Rolldown 1.6.0](https://github.com/rolldown/rolldown/tree/v1.6.0),
  MIT, `b10c9ce1f093a2f17b72b383db11253bf486f2920cba4b074ce941949599702b`.
  Its Cargo.lock selects [parking_lot_core](https://github.com/napi-rs/parking_lot/tree/eb33ab62f79d27d1c7880b60e06187be1cbd21f4)
  at `eb33ab62f79d27d1c7880b60e06187be1cbd21f4`.
- [Lightning CSS 1.33.0](https://github.com/parcel-bundler/lightningcss/tree/v1.33.0),
  MPL-2.0, `3197aa5188b66d0d1e5026cbc8b65c4c0c53fdc949f9ed497fe75df2d13f722a`.

The recipes share the verified rustup installer and private toolchain
cache with [Rollup](../rollup/build.py). Both libraries build with Rust
1.100.1, matching Rolldown's toolchain. Cargo uses the upstream lockfiles
and the SDK allocator. The build copy changes the binding crate output to
a static archive. The final link uses Zig LLD, position-independent
objects, dynamic TLS and a version script exposing only the Node-API
entry point. The build checks ELF relocations and dynamic dependencies.
Source licenses, Rust and crate notices accompany the SDK binaries.

## Runtime

The Rust compiler uses the x86-64 GNU data ABI. The [adapter](abi.c)
translates incompatible C records at the SDK boundary. Rustix uses its
libc backend. The [SDK loader](../../../userspace/lib/src/posix_dlfcn.c)
supplies filesystem, thread and event services. Node supplies Node-API.
This is a limited port for these locked crates. It uses abort on Rust
panic. Guarded thread stacks use the SDK. The adapter reports a disabled
alternate signal stack on query and rejects attempts to enable one with
`ENOTSUP`. Upgrading either binding requires a new ABI and import audit.

The [npm adapter](../node/linux/runtime/npm/native.cjs) selects a private
platform package under each verified client in the registry image.
Public metadata, cache bytes and lockfile integrity remain unchanged.
The installed Rolldown module resolves `@rolldown/binding-srvros-x64`
in that directory. Lightning CSS resolves `lightningcss-srvros-x64`.
Neither requires a global binary override. New release pins must also
update [the client digests](../node/linux/runtime/npm/providers.json).

## Verification

The [M33 run](../../../docs/node-port.md#m33-verification) used SrvrOS
`339c52974f24f7a5deb68fd7c7647090a823f0e2` and SrvrPorts
`b6d3c3a93e31067ebdb9b6bbc9d7e3d4ef812bca` with local M33 changes.
Both ELF libraries exported just `napi_register_module_v1`. The Linux
audit accounted for all required imports. In Q35/KVM, the installed
public clients loaded both SDK binaries. Native TypeScript transformation,
asynchronous parsing, plugin callbacks, JS bundle generation and CSS
minification passed. Both Vite 8.4.6 projects passed the server, build,
preview and browser checks. The generated lockfile and all 15 production
files matched across two fresh installs.
