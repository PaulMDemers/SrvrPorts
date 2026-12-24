# esbuild for SrvrOS

This Linux x86-64 recipe builds two static SrvrOS x86-64 executables for
the JavaScript service clients in the [Node workspaces](../node/linux/runtime/npm/frontend/package-lock.json).
Run from a matched SrvrOS checkout with the normal SDK prerequisites,
Python 3.11+, curl, tar and GNU binutils. The first build needs access to
the Go distribution, module proxy and checksum database.

```sh
make -j2 node-esbuild
make -j2 node-vite-image
make -j2 test-node-vite NODE_APP_FLAGS=--kvm
```

The image includes both services in /fat/bin and license notices in the
esbuild.app bundle. Run `/fat/bin/esbuild-0.25.12 --version` in the guest
shell. For a single project, set `ESBUILD_BINARY_PATH` to the executable
matching its npm esbuild client version before running the install script.
The [M29 test](../../../tools/node_vite.py) uses each client's installer
separately because the two clients in the workspace need different versions.

## Sources

[build.py](build.py) verifies Go's distribution SHA-256 and the downloaded
module and go.mod hashes. Generated sources, module downloads, SDK objects,
licenses and binaries are under `build/esbuild`. The upstream modules and
Go installation are read-only inputs to the adaptation.

- [Go 1.24.6](https://go.dev/dl/#go1.24.6), linux-amd64 toolchain and
  runtime sources, BSD 3-Clause. Archive SHA-256
  `bbca37cc395c974ffa4893ee35819ad23ebb27426df87af92e93a9ec66ef8712`.
- [esbuild 0.25.12](https://github.com/evanw/esbuild/tree/v0.25.12)
  for Vite 6.3.5 and [esbuild 0.21.5](https://github.com/evanw/esbuild/tree/v0.21.5)
  for Vite 5.4.21, upstream Go modules, MIT.
- Both pin [golang.org/x/sys](https://github.com/golang/sys/tree/c0bba94af5f8)
  at v0.0.0-20220715151400-c0bba94af5f8, BSD 3-Clause, verified by
  their go.sum files.

## Verification

Linux x86-64 and Q35/KVM with local M29 changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` passed the two npm clients'
version checks, TypeScript transforms and file bundles with Node
`c7d10158bc31036de6783d66beaaaf551e3167aa`. Both Vite projects
passed development, production and preview checks. See the
[verification notes](../../../docs/node-port.md#m29-verification).

## Target profile

[overlay.py](overlay.py) selects Go's Linux amd64 sources and adapts
runtime startup, TLS, thread entry and syscall assembly with Go's build
overlay. [call.S](call.S) switches off the movable Go stack before
calling the [SDK adapter](sdk.c). It preserves registers and floating
point state across the call. The main thread has a dedicated SDK stack.
Go worker threads enter via pthreads and retain their SDK stacks. The
external [link driver](link) uses only the Go object, the adapter, SrvrOS
startup, linker script and libsrvros. No Linux interpreter or libraries
are installed in the guest.

This is a limited Go runtime profile for the command and service. It
supports file and pipe I/O, directory iteration, memory reservations,
clocks, entropy, threads, futexes and the runtime event loop. Go uses
cooperative preemption. Linux signal handlers, alternate signal stacks,
arbitrary cgo calls, socket servers and general Go cross-compilation are
outside the profile. Unsupported syscall numbers return ENOSYS. Recheck
the assembler call sites, TLS layout, syscall structures and version
handshake before changing any pin.
