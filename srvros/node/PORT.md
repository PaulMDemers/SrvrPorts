# Node.js Port Manifest

## Linux CLI bootstrap

From the matched SrvrOS root on x86-64 Linux, run `make -j2 test-node-cli`.
Use the normal Linux SDK and QEMU prerequisites plus GNU patch, binutils,
tar, Python 3 and a host C++ compiler. A single job reduces peak RAM.

- `make node-cli` links the static SDK executable at `build/node-cli/node`.
- `make node-cli-image` strips it and stages `build/node-cli/node.exfat`.
- `make test-node-cli` builds the OS ISO and exercises the version flags and
  rejection of JavaScript in disposable QEMU guests.

[build.mk](build.mk) exports the pinned Git tree into `build/node-cli/src`,
applies the configure patch and [CLI patch](linux/cli.patch), then runs Node
configure. It uses explicit SDK compile rules for this subset. The runtime
uses a separate cross-build graph.
Remove only `build/node-cli` to repeat preparation from scratch.

The guest runs upstream `node_main.cc`, `node::Start`, the Node options parser
and the pre-V8 version branch in `node.cc`. The CLI profile skips platform
setup, built-in registration, environment/config parsing, V8 and JS execution.
It uses the SrvrOS uv adapter for the limited startup calls, the shared
[threaded C++ SDK](../libcxx/PORT.md) and [two link helpers](cli-bootstrap.cc).
This does not establish general libuv layout or C++ threading compatibility.
Do not use this binary for application tests.

The October recovery restored clean upstream sources. The older runtime
milestones below are historical. The Linux build needs no private Git history.

## Linux V8 cross build

Run `make -j2 check-node-v8` in the matching OS root. In addition to the
CLI prerequisites install `ninja-build clang-21 lld-21 g++` and the
static Linux runtime development libraries. Executables in
`build/v8/host/usr/bin` also work with their matching distro libraries.
For a clean source replay remove `build/v8/src` and `build/v8/.prepared`.
Keep the upstream gitlink clean.

[The recipe](v8/build.mk) extracts a separate copy of the pinned Node
tree, applies the common configure probe and [V8 port patch](v8/platform.patch),
and runs the bundled GYP. [The graph adapter](v8/graph.py) derives
`v8.ninja` from that output. It preserves Node's source lists, generator
actions and dependency tracking. Only use this graph for the V8 targets.

* Linux x86-64 tools use Clang 21, the host C++ runtime, libatomic and LLD. Torque
  and the bytecode generator produce separate host and target trees.
  The target snapshot action runs the Linux `mksnapshot` with
  `--target_os=srvros --target_arch=x64`.
* Target C++ uses Clang 21 with the SDK's `cxx.rsp`, libc++ and SrvrOS
  headers. C and assembly use the same freestanding target and SDK C
  headers. Clang supplies its own intrinsic headers. A separate copy of
  bundled Abseil receives the [target patch](v8/abseil.patch) for mmap,
  pthread IDs, signal capabilities, UTC and C++ time parsing.
  The build keeps separate precompiled headers for the two
  toolsets. The target archives are self-contained regular archives.
* This is an unoptimized bring-up profile. M28 enables full ICU and
  WebAssembly. The host builds the POSIX trap handlers for mksnapshot.
  SrvrOS uses explicit WebAssembly bounds checks. Maglev, object printing
  and Node's application snapshot remain disabled.
* [The platform adapter](v8/platform-srvros.cc) uses V8's POSIX paths,
  UTC, static linking and the SDK's x86-64 signal context. No loader map,
  perf notifications, live native stack unwinding or in-process crash
  dumps are available. The SDK's execinfo backtrace returns no frames.

The [audit](v8/check.py) checks the generators, snapshot sources,
platform selection, archive structure, SDK header dependencies and a
second Ninja dry run. The [link check](v8/link.cc) compiles against
V8's public headers with Zig and links the resulting object against the
target archives and SDK. The probe alone sets `--no-freeze-flags-after-init`
since the current kernel cannot protect ELF data with `mprotect`. The
matched kernel must support anonymous fixed `PROT_NONE` replacement
inside an existing reservation for V8 decommit.

## Standalone JavaScript probe

`make -j2 node-v8-image` stages `build/v8/probe.exfat`. In the SrvrOS
monitor run `run /fat/bin/v8probe` for the two-isolate self-test or
`run /fat/bin/v8probe -e "6 * 7"` to print a script result. The embedder
uses V8's linked startup snapshot, a 32 MiB heap budget per isolate and
one worker. The self-test covers context creation, exception recovery,
promise microtasks, typed arrays across GC and clean shutdown.

`make -j2 test-node-v8` runs these checks and verifies script errors
and successful evaluation on Q35. This is V8 alone. The pre-V8 `node`
binary, Node module loading and libuv integration are separate.

## Linux Node runtime (M4)

From the OS root, run `make -j2 test-node-runtime` with the same prerequisites
as the V8 build. The [runtime recipe](linux/runtime/build.mk) shares the V8
build directory and has its own output directory at `build/node-linux`.
The Linux `node_js2c` embeds the built-in JavaScript and configuration.
[Target preparation](linux/runtime/prepare.py) applies the
[runtime patch](linux/runtime/runtime.patch) to private copies. Host tools
continue using the original libuv. The [graph adapter](linux/runtime/graph.py)
derives the link inputs from GYP, includes all of libnode for its binding
registrations and uses the SrvrOS SDK linker response file.

The executable enters upstream `node::Start` with Node's own V8 platform,
isolate, environment, built-ins and event loop. The pre-V8 CLI patch and
its standalone compatibility library are excluded. The static build
disables Node snapshots, code cache, single-executable applications
and Amaro. M43 enables the V8 and Node inspectors in the full runtime.
The SDK build uses the pinned GYP inspector generators, V8 inspector
sources and CRDTP library. The runtime smoke test connects an in-process
`node:inspector` session and requests the isolate ID without opening a port.
The OS editor suite uses `--inspect-brk=127.0.0.1:0` for guest-local
debugging. M11 enabled the bundled SQLite engine.
The runtime retains V8's startup snapshot and uses the full ICU data
bundled at the Node pin.

Bundled libuv 1.52.1 uses the [SrvrOS event backend](linux/runtime/events.c)
and the POSIX monotonic clock.
[SrvrOS hooks](linux/runtime/platform.c) supply the executable path and
private mapped memory. The SDK provides sysinfo, getrandom and statvfs.
M62.1 requires the matching SrvrOS SDK and kernel with `SYS_CPU_STATS`
and `SYS_PROCESS_PRIORITY`. Bundled libuv uses `srv_cpu_stats` for the online
CPU model, nominal MHz and cumulative user, nice, system and idle milliseconds.
The scheduler runs on CPU0. IRQ time is included in the interrupted context.
`getloadavg` supplies runnable-thread averages. The Unix priority path uses
the SDK process nice implementation. The larger listener table and socket
descriptor range require no Node-specific changes. From the parent checkout
run `make -j1 audit-node NODE_APP_FLAGS="--kvm --suite scheduling --timeout 240"`
and repeat with `--suite parallel` and `--cat build/userspace/cat.elf` after
building the guest cat utility. The upstream tests and source pin are unchanged.

M62.2 enables the bundled libuv Unix `lutime` implementation in the
[target patch](linux/runtime/runtime.patch). It requires a matched kernel
and SDK with `SRV_PATH_LUTIME` for `utimensat(AT_SYMLINK_NOFOLLOW)` and
`SRV_NET_TTL_LISTEN_NEW` for independent POSIX listeners. The SDK retains
wildcard bind addresses when reporting unconnected IPv4 endpoints.
Run `make -j1 audit-node NODE_APP_FLAGS="--kvm --suite platform --timeout 240"`
from SrvrOS to check link timestamps and IPv4 bind behavior. The M62.2
guest skipped the non-root access test and lacked IPv6.

M62.3 uses the matched SrvrOS IPv6 SDK and kernel. The bundled libuv
[platform adapter](linux/runtime/platform.c) reports IPv4 and IPv6 on
`eth0` and `lo`, using `SYS_NET_IPV6` to retrieve the link-local and
loopback addresses. The port uses the SDK socket paths for TCP and UDP.
M62.4 extends this profile with one advertised prefix and default router,
recursive DNS server discovery, AAAA lookup and multicast socket options.
The adapter exposes the configured address on eth0 while its prefix is
valid and duplicate address detection has completed.

M62.5 restores upstream libuv's IPv4 and IPv6 source membership handlers.
Use a matched SDK and kernel with `ip_mreq_source`, `group_source_req` and
the source membership operations on `SYS_NET_IPV6`. The SDK supports
IPv4 groups and link-local IPv6 groups on the default Ethernet interface.
Each UDP socket holds eight group or group/source entries. While address
detection is pending or after a duplicate, libuv omits the affected
Ethernet address and continues to report loopback. The OS handles router
solicitation, address conflict detection and IGMP/MLD reports.

M62.6 exposes a second active IPv6 link as `eth1` (index 3) when the
guest uses e1000 and virtio-net together. The SDK honors IPv6 scope
IDs and multicast interface selection. For example, use `::%eth1` as
the interface argument for a UDP6 membership or `setMulticastInterface`.
To check the two private
links, run `python3 tools/node_interfaces.py --kvm --iso build/node-linux/audit.iso`
from SrvrOS. Ordinary boots leave multicast forwarding disabled.

M62.7 adds the configured IPv4 address and mask for eth1 to libuv.
Use the matched SDK and kernel for IPv4 binding, interface selection
and scoped name resolution. Set `DNS_INTERFACE=eth1` before launching
Node to use eth1's advertised IPv6 resolver or connected IPv4 resolver
for `dns.lookup`. The default is eth0. Explicit c-ares servers still use
the separate Node resolver API. From SrvrOS run
`python3 tools/node_qemu_iso.py build/node-linux/dynamic.iso --clean --dynamic`
and `python3 tools/node_mroute.py --kvm --iso build/node-linux/dynamic.iso`
to exercise two private links with listener-driven forwarding.

M62.8 enumerates active IPv4 leases and masks independently on eth0 and
eth1. An unassigned primary address no longer hides the other link or
loopback. The matching SDK and kernel expose both masks via
`SYS_NET_IPV6` address queries. For DHCP, route selection, PIM-SSM
and querier election tests, stage an ISO with
`python3 tools/node_qemu_iso.py build/node-linux/routing.iso --clean --routing`
and run `python3 tools/node_routing.py --kvm --iso build/node-linux/routing.iso`.
The routing ISO uses simulated DHCP servers on private QEMU links.

From SrvrOS, run `make -j1 audit-node NODE_APP_FLAGS="--kvm --suite all --timeout 240"`
and `python3 tools/node_ipv6.py --kvm`. The audit ISO requests clean exFAT
admission for a disposable disk. A guest launcher drops to UID and GID
1001 before executing Node for the identity probe and upstream access
test. With M62.4, the IPv6 and network groups and the independent Ethernet
test also run as UID 1001. Isolated processes can use TCP and UDP above
the privileged port range. Interface administration stays restricted.
Use `--suite network` for the 48-file network group. The separate Ethernet
test checks source filtering and report packets with a private QEMU peer.

The port uses the upstream four-thread libuv pool. SrvrOS permits sixteen
auxiliary threads per process. The [worker test](linux/runtime/apps/workers.js)
keeps four JavaScript workers alive together while using asynchronous
filesystem and zlib calls.
Increasing pool sizes can exhaust the process thread limit. Process titles
update argv only. WASI rejects unsupported
synchronous descriptor flags.

## Filesystem and networking (M5)

Run `make -j2 test-node-apps` in SrvrOS. For an x86-64 Linux host with
access to KVM, append `NODE_APP_FLAGS=--kvm`. The build stages both apps
on the dedicated Node disk. The test uses a temporary writable copy.

* [Mirror](linux/runtime/apps/mirror.js) looks up localhost through the
  SDK, queries a specified IPv4 DNS server through c-ares, fetches an INI
  manifest over TCP, and streams a catalog from the same origin over HTTP.
  It uses the unmodified npm `ini` 6.0.0 module from the Node pin at
  `deps/npm/node_modules/ini/lib/ini.js`. The recipe includes its ISC
  license as `ini-license.txt`. No host npm installation is required.
* [Journal](linux/runtime/apps/journal.js) serves the catalog, accepts
  single-line UTF-8 entries and reads back the journal. The optional first
  argument limits the number of requests before shutdown. The second
  chooses a listening port, defaulting to 8080. Pass zero to have the
  matched kernel allocate a free port at listen time.
* The c-ares port uses `/fat/etc/resolv.conf` and `/fat/etc/hosts`. The libuv
  adapter reports the active SDK IPv4 interface with its MAC address
  and the kernel's fixed /24 link mask. Only IPv4 was exercised.
* The [file watcher](linux/runtime/watch.c) now uses the
  [M22 native queue](#native-filesystem-notifications-m22) for files,
  directories and recursive subscriptions.

See the SrvrOS `docs/node-port.md` M5 section for the host fixtures,
manual commands and verification results.

## OpenSSL, HTTPS and npm packages (M6)

The Linux runtime links Node's bundled OpenSSL 3.5.6 and ncrypto against
the SrvrOS SDK. The V8 recipe separates source extraction from GYP
configuration so changes to Node options can reuse unchanged V8 objects.
GYP's OpenSSL assembly switch has no effect on the standalone V8 targets.

* The target uses the bundled x86-64 no-assembly configuration headers
  ahead of the generic dispatchers, which default to 32-bit linux-elf.
  The compiler target and system headers remain SrvrOS. The runtime
  retains OpenSSL's built-in providers and Node's root certificates.
  There is no shared module loader, FIPS installation, OpenSSL command
  line tool or syslog BIO. The socket BIO uses getaddrinfo and getnameinfo
  without legacy hostent fallbacks. Node uses libuv sockets for TLS.
* The OpenSSL Unix seed provider and libuv request `GRND_RANDOM` from the
  SDK. On SrvrOS this requests actual kernel entropy from virtio-rng or
  RDRAND. Node reports an initialization error if OpenSSL cannot seed
  its generator. The version-only command exits before this step.
* `make -j2 test-node-tls` uses the pinned Node tree's `deps/npm` as a
  disposable application bundle. Its CLI, package sources, manifests and
  licenses remain together. The normal Node disk omits the npm CLI.
  [The downloader](linux/runtime/apps/fetch-package.js) resolves semver
  7.7.4, ssri 13.0.1 with minipass 7.1.3, and tar 7.5.13 through Node's
  module loader. [The server](linux/runtime/apps/package-server.js)
  provides the verified archive to a second HTTPS client.

With the Node disk, `build/node-linux/virtio.iso` and a modern virtio RNG
attached, these commands work from the SrvrOS monitor.

```text
run /fat/bin/node -p "process.versions.openssl"
run /fat/bin/node -p "require('node:crypto').randomBytes(32).length"
```

The M6 QEMU run used local changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` with the Node pin below.
The two applications and npm 11.13.0's offline `pkg get version`
command exited 0. Node refused startup without kernel entropy. M6
covered offline CLI use only.
See the SrvrOS `docs/node-port.md` M6 section for the full procedure.

## Registry and addons (M7)

From the SrvrOS root, `make -j2 node-npm-image` stages the upstream
npm tree and licenses, shell, npm launcher and lane report application.
`make -j2 test-node-npm NODE_APP_FLAGS=--kvm` adds an online QEMU run.
The guest uses the default public registry and normal TLS trust. See
SrvrOS `docs/node-port.md` for guest commands and expected disk contents.

* `linux/runtime/npm/main.c` execs the pinned CLI through /fat/bin/node,
  passing arguments and preserving caller environment overrides.
* `spawn.c` connects libuv to POSIX spawn, including the SDK's ordered
  chdir action, inherited descriptors and child pipes. A coalesced exit
  notification wakes the loop to reap children with WNOHANG.
  With the M62.12 SDK and kernel, detached children start in a new
  session and process group via POSIX_SPAWN_SETSID. Explicit effective
  UID and GID values are accepted when unchanged. Changing either
  identity is rejected with EPERM. A detached process still inherits
  explicit descriptors and its parent must unref it to leave early.
  Rebuild libuv and relink Node against the matching SDK. From SrvrOS,
  run `make -j1 audit-node NODE_APP_FLAGS="--kvm --suite process --timeout 240 --cat build/userspace/cat.elf"`
  for child-process tests, PTY job control, pipe reuse and session IDs.
  Use `--suite jobs` for just the PTY and non-root session probes.
* `make node-addon` builds the sample from `npm/totals.c`. Override
  `NODE_ADDON_SOURCE` and `NODE_ADDON_OUTPUT` for a different C module.
  The SrvrOS SDK compiles position-independent code against the pinned
  `node_api.h`. LLD links a self-contained x86-64 ET_DYN file with
  4 KiB page alignment, immediate binding and RELRO.
* Use `NAPI_MODULE_INIT()` and retain dynamic symbols and relocations.
  The [SDK loader](#sdk-dynamic-linking-m18) handles library dependencies,
  initializers, segment protections and lifetime. Only load trusted
  SrvrOS modules. The M7 disk requires Linux
  cross-builds. The M8 disk adds a guest compiler.

The M7 online QEMU run passed on local changes to the same OS and ports
revisions as M6 with the Node pin below. npm installed `is-odd@3.0.1`
and `is-number@6.0.0` from registry.npmjs.org plus the private local
`lane-totals@1.0.0` tarball. The report program loaded this installed
addon through `require('lane-totals')`. The dependency install script,
root preinstall and postinstall scripts, and disk readback all passed.

## Guest node-gyp (M8)

`make -j2 node-gyp-image` builds the developer disk from the matching
SrvrOS root. See [TinyCC](../tcc/PORT.md) for the compiler pin.
`make -j2 test-node-gyp NODE_APP_FLAGS=--kvm` boots a disposable disk.
This test uses 1,280 MiB and the public registry. See the OS guide
`docs/node-port.md` for guest commands and the expected report.

The image keeps npm's pinned node-gyp 12.3.0 CLI, option handling,
clean and rebuild commands, config.gypi writer and command queue.
The image builder installs SrvrOS configure and build handlers in a
private copy. They write `build/srvros.json` and launch `/fat/bin/tcc`
with an argument vector. A build compiles and links the C sources
for each selected target in one invocation. The development headers
match the running Node. No compiler is invoked on the Linux host by
guest package scripts.

* Use `node-gyp configure`, `node-gyp build`, `node-gyp clean` or
  `node-gyp rebuild`. Use `-C` to select a project. `--debug` at
  configure or rebuild time selects Debug and defines DEBUG. Release
  defines NDEBUG. The module format and Node-API limits from M7 apply.
  The loader also resolves selected SDK string, numeric conversion,
  formatting and assertion functions.
* The backend accepts literal dictionaries and lists, single or double
  quotes, hash comments and trailing commas. It handles C sources,
  header entries, target defaults, defines, include directories, basic
  cflags, simple variable references and equality or inequality tests
  such as `OS=="srvros"`. It rejects unsupported active keys and command
  expansions. It does not run Python GYP or make, download alternate
  Node headers, or support external libraries, actions or custom generators.
  C++ requires the M9 image below. Optional parser checks use `node linux/runtime/gyp/test.js`
  from this directory.
* Local npm bins with a Node shebang get an executable launcher with a
  relative script path on exFAT. The shell honors inherited PATH entries
  and the launcher passes the real script path to Node. It defaults
  `npm_config_build_from_source` to true for package CLIs. This keeps
  resolution inside the installed package. Global links and general
  symlinks are unsupported on this exFAT volume. See M25 for kernel
  interpreter support and standard npm bin links on ext2.

The M8 KVM run used local changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` with the Node pin below.
The public npm install compiled bufferutil 4.0.9 via node-gyp-build
4.8.4. The ws 8.18.3 frame test used both native functions. The
standalone Debug build, feed report and disk checks passed.

## Guest C++ addons (M9)

Build `make -j2 node-cxx-image` from SrvrOS. Run
`make -j2 test-node-cxx NODE_APP_FLAGS=--kvm` separately from other
VM suites. The [Clang port](../clang/PORT.md) lists host requirements
and archive pins. The guest uses the M8 npm and node-gyp setup plus
`/fat/bin/clang++` and headers under `/fat/apps/sdk.app`.

* The [backend](linux/runtime/gyp/srvros.js) compiles each `.cc`,
  `.cpp`, `.cxx` or `.C` source to a numbered PIC object, then runs
  TinyCC once per target with the objects and any `.c` sources.
  Header entries are skipped. Use `cflags_c` for C options and
  `cflags_cc` for C++ options. The latter supports standard selection
  (C++11 through C++20), basic warnings, defines and optimization
  flags. PIC, hidden visibility, no RTTI and no exceptions are fixed.
  The backend also handles literal `cflags!` and `cflags_cc!` removals.
* See [the sample](linux/runtime/cxx/transit/binding.gyp) for the
  node-addon-api include expression. The backend recognizes
  `require('node-addon-api').include` and `.include_dir` in conventional
  `node -p` substitutions, plus `.gyp` or `.targets` with the
  `:node_addon_api` suffix for the latter in dependencies. It locates
  the installed package relative to the project without executing the
  substitution or package JavaScript. Other GYP dependencies and
  arbitrary commands remain unsupported.
* Use Node-API and the exception-free node-addon-api wrappers. The loader
  additionally resolves scalar and array new/delete, including sized
  delete, against Node's linked C++ runtime. The C++ header library
  and the Node binary communicate through Node-API and these allocation
  functions. Keep C++ objects inside the addon. Out-of-line standard
  library calls requiring other symbols, static finalizers, TLS,
  exceptions, RTTI, NAN, direct V8 APIs and Linux binaries remain outside
  this profile. Only install trusted code.

The M9 KVM run used local changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` with the Node pin below.
On QEMU 10.2.1 with 1,536 MiB, npm installed node-addon-api 8.5.0,
node-gyp-build 4.8.4 and csv-parse 5.6.0 from the public registry.
Its default rebuild compiled the local transit package from source.
The CSV and HTTP applications and host disk checks passed.

## Public C++ addons (M10)

Run `make -j2 test-node-registry NODE_APP_FLAGS=--kvm` from SrvrOS
with the M9 compiler prerequisites and guest registry access. The
[application](linux/runtime/registry/events.app) uses a version 3
lockfile and `npm ci --omit=optional --foreground-scripts`. Both native
packages are required dependencies. The guest downloads the original
npm tarballs, including any bundled licenses. Neither tarball needs a
source patch. The fixture contains no native modules or package cache.

| Public package | Purpose |
| --- | --- |
| [microtime 4.0.1](https://registry.npmjs.org/microtime/4.0.1) | Compiles src/microtime.cc with node-addon-api 8.9.2 via node-gyp-build 4.8.4 |
| [msgpackr-extract 3.0.7](https://registry.npmjs.org/msgpackr-extract/3.0.7) | Compiles src/extract.cpp via node-gyp-build-optional-packages 5.2.2, which depends on detect-libc 2.1.2 |
| [msgpackr 1.11.5](https://registry.npmjs.org/msgpackr/1.11.5) | Encodes events and calls the native extractor when reading them |

SrvrOS appends `maxsockets=2` to the staged npm builtin configuration
to bound concurrent connections on registry installs. This applies to
all npm images and leaves user, project and CLI overrides available.
The upstream npm tree stays untouched.

The node-gyp backend now handles root conditions and scalar GYP
variables with the `%` default suffix. It supplies `enable_v8=false`
because the guest addon SDK exposes Node-API. An overridden default
is skipped before processing its value. This selects the upstream
portable implementation of msgpackr-extract without executing its
shell probe. Active arbitrary command substitutions still fail. C++-only
targets can put language flags in `cflags` without passing them to the
TinyCC linker. The Clang driver already sets inline visibility to hidden.
The Node loader exports the SDK's `gettimeofday`, `__errno_location`
and `strerror` for clock access and error reporting.

The M9 restrictions still apply. The tested extractor uses its fallback
for compilers without the GNU compatibility macro and has no ELF TLS
segment. Use it with one Node execution thread. Worker isolation for
this addon is unverified. The tests do not cover third-party binaries
for other operating systems or the direct V8 implementation.

To refresh package pins, review dependency changes and lifecycle scripts
in a scratch copy of the application. Generate metadata with the pinned
Node tree's npm 11.13.0 CLI using `install --package-lock-only
--ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org`.
Check tarball integrity against the new lockfile and refresh the source
and binding.gyp SHA-256 values in SrvrOS `tools/node_registry.py`.
Run the host parser checks and repeat the guest test with a fresh disk.

The M10 KVM run passed on QEMU 10.2.1 with 1,792 MiB and local changes
on SrvrOS `833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` at the Node pin below.
All seven registry transfers, both guest builds, native module identity
checks, recording and decoding six events, four HTTP requests and
post-shutdown disk checks passed. The GYP parser tests passed as well.

## Native SQLite and static addon libraries (M11)

From the matched SrvrOS checkout, `make -j2 node-sqlite-image`
builds the ledger disk. `make -j2 test-node-sqlite NODE_APP_FLAGS=--kvm`
runs the database workflow described in SrvrOS `docs/node-port.md`.
It uses three QEMU processes and one disposable writable disk. No
registry access is needed for the application.

* Node's standard GYP configuration enables the native `node:sqlite`
  binding. The upstream Node pin below includes SQLite 3.53.0.
  [Target preparation](linux/runtime/prepare.py) stages a separate
  copy of the amalgamation. [The adapter](linux/runtime/graph.py)
  links the [SrvrOS VFS](../sqlite/README.md) with the bundled engine,
  using pthread mutexes, memory temporary storage and rollback journals.
  The Node runtime and the standalone CLI use separate engine builds.
  The CLI's policy for shell file access and SQL settings does not
  apply to arbitrary JavaScript. Keep the main file and journal under
  SQLite's exclusive control while open.
* The original M11 profile used DELETE journals with a single persistent
  handle. See [M14](#concurrent-connections-and-wal-m13-and-m14) for current
  connection and recovery support. Shared cache, dynamic extension
  loading, RBU and the optional SQL math functions remain disabled.
* The [node-gyp backend](linux/runtime/gyp/srvros.js) accepts local
  `static_library` targets and dependencies by target name in the same
  GYP file. It walks the dependency graph before building, rejects cycles
  and builds the prerequisites of named targets. TinyCC compiles C
  sources and archives numbered objects with `-ar`. Clang handles C++.
  Links place archives after their consumers. Generated response files
  keep object lists out of the guest process argument vector. The
  per-source compiler flags still need to fit the exec limits. External
  GYP files, generated actions, system libraries and general Python
  evaluation are unsupported.
* The [example project](linux/runtime/sqlite/ledger.app/binding.gyp)
  builds a compression library from the checked-in zlib 1.3.2 sources
  under `ports/upstream/zlib` with their LICENSE. Its C++17 module wraps
  compression and decompression for bounded byte arrays. The JS workload
  stores compressed receipts as BLOBs alongside relational data.

The M11 run used local changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` with the Node pin below.
The native SQL, guest library build, import, rollback, HTTP transfer,
read-only reopen and independent database checks passed under QEMU
10.2.1 with KVM and 1,536 MiB. The stock ledger test uses the builtin
binding. It does not exercise the npm sqlite3 or better-sqlite3 drivers.

## Registry better-sqlite3 (M12)

Build the developer disk with `make -j2 node-better-sqlite3-image` in
SrvrOS. Run `make -j2 test-node-better-sqlite3 NODE_APP_FLAGS=--kvm`
with outbound DNS and HTTPS, the M9 toolchain and the M11 host SQLite
requirements. Guest installation and compilation are separate steps
because the published package disables npm's implicit GYP build.

```text
run /fat/bin/npm -C /fat/apps/orders.app/ ci --ignore-scripts --maxsockets=1 --no-audit --loglevel=http
run /fat/bin/node-gyp -C /fat/apps/orders.app/node_modules/better-sqlite3 rebuild
run /fat/bin/node /fat/apps/orders.app/check.js
run /fat/bin/node /fat/apps/orders.app/import.js
```

* [The lockfile](linux/runtime/better/orders.app/package-lock.json)
  pins the public npm releases of better-sqlite3 13.2.0 and node-addon-api
  8.9.2 by tarball URL and SHA-512 integrity. Both are MIT-licensed.
  Their sources and notices are installed by npm in the guest.
* The [version-specific overlay](linux/runtime/gyp/better-sqlite3.js)
  checks the package identity and SHA-256 hashes of the GYP file and
  four adapted source files. Changes go under the package's `build/srvros`
  directory. Rebuilding recreates them. The remaining implementation
  and public JS API come directly from the installed package. To update,
  review the upstream target, source changes and SQLite API use before
  renewing these hashes and the lockfile. Repeat both the host parser
  checks and the guest install on a fresh disk.
* The overlay selects the source branch and uses Node-API 10, C++20,
  hidden visibility and disabled exceptions. It skips host prebuild
  discovery, LTO, the test extension and the package's separate SQLite
  library. The descriptor VFS and extension loader reject requests.
  The shared engine owns URI policy and supplies per-load random type
  tags through `sqlite3_randomness`.
* The GYP subset adds integer and empty-string comparisons, compound
  conditions using `and` and `or`, and `libraries: ['-lsqlite3']`.
  C and C++ SDKs carry the Node engine's header. The loader resolves
  [selected SQLite APIs](linux/runtime/sqlite/exports.inc) directly
  against the engine in Node. The [export hook](linux/runtime/addon.c)
  also provides libc++ prime growth and integer formatting, `ceilf` and
  `remove`. The SDK runs the ELF initialization array after relocation
  and segment protection. See M18 for dependency and lifetime support.
* Follow the M14 storage restrictions below. For replay, boot
  the same disk again to run `/fat/apps/orders.app/server.js`, then
  boot once more for `/fat/apps/orders.app/audit.js`. See the HTTP
  workflow in SrvrOS `docs/node-port.md`.

The full M12 KVM test passed on QEMU 10.2.1 with local changes on
SrvrOS `833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` at the Node pin below.
Both downloads returned HTTP 200. The guest built the addon, imported
200 purchases, rolled back a nested duplicate, served four HTTP requests
and audited 201 receipts across three boots. The host checked the
guest object and module, database and receipts after each boot.
The GYP parser checks and 16 image, ELF and monitor tests passed.

## Concurrent connections and WAL (M13 and M14)

From the matched Linux checkout run each test separately.

```sh
make -j2 test-node-wal-host
make -j2 test-node-wal NODE_APP_FLAGS=--kvm
make -j2 test-node-better-sqlite3 NODE_APP_FLAGS=--kvm
```

The [Node graph](linux/runtime/graph.py) enables WAL and selects the
[threaded VFS](../sqlite/README.md#nodejs-embedding) for SQLite 3.53.0.
Multiple Node processes can share the same database. The VFS aggregates
local connection locks and coordinates processes using POSIX byte ranges
and a file-backed WAL index. Use a single spelling of the file path,
leave raw file operations to SQLite, and bound the size of the WAL by
releasing snapshots and checkpointing. The CLI retains its own
restricted build.

The offline [ticket service](linux/runtime/wal/tickets.app/server.js)
runs from `/fat/apps/tickets.app` on the disk produced by
`make -j2 node-wal-image`. The harness checks shared mappings across fork,
drives two Node HTTP processes through conflicting writes, snapshot
reads, blocked checkpoints and separate sales, then synchronizes
uncommitted WAL and rollback-journal changes, and kills the VM with
both transactions still open. Subsequent boots run `recover.js` and
`audit.js` in that directory. See SrvrOS `docs/node-port.md` for
the disk checks and limits of this crash test. The M12 order service
also checks a concurrent report through the built-in SQLite binding
while the guest-built npm driver writes.

The M14 Linux test passed with six writer threads and a separate
two-process abrupt-exit case. The three-boot KVM test passed on the
same revisions listed below with local changes. Each server committed
one sale before the forced stop. Recovery preserved both sales and
discarded both uncommitted batches. The final read-only boot left the
checkpointed files byte-identical.

The M13 Linux host stress test and offline three-boot QEMU 10.2.1 KVM run
passed with local changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` at the Node pin below.
The online three-boot test also passed after an in-guest rebuild from
the public registry. The built-in report retained 200 rows through a
commit from better-sqlite3 and then read 201 in a new snapshot.

## Growing shared files and large WAL workloads (M15)

Use the matched SrvrOS kernel with growable shared file backing.
The SQLite VFS maps each new WAL index region as needed. M15 used
resident memory for the WAL index. Checkpoint frequently and
bound snapshot lifetimes. The standalone shell retains its existing
profile.

Run `make -j2 test-node-wal-host` for the nine-region index test and
`make -j2 test-node-large-wal NODE_APP_FLAGS=--kvm` for the offline
[archive services](linux/runtime/wal/archive.app/archive.js).
The latter runs two Node processes, verifies a pinned reader and a
second writer, then checks cold recovery after a synchronized VM stop.
It uses a 256 MiB disposable exFAT image and up to 2 GiB of guest RAM.

The host stress test and both QEMU 10.2.1 KVM boots passed with local
changes on the SrvrOS, SrvrPorts and Node revisions listed for M13.
The database reached 18,923,520 bytes. The 18,997,352-byte WAL used
4,611 frames and two shared index regions. The guest recovered both
commits and reopened the archive read-only. Host SQLite verified every
one of the 4,608 payloads after checkpointing.

## Bounded file I/O and page caching (M16)

Run `make -j2 test-node-cached-wal NODE_APP_FLAGS=--kvm` from the
matched SrvrOS root. The [warehouse services](linux/runtime/wal/warehouse.app/warehouse.js)
use ordinary `node:sqlite` descriptor I/O on block-backed exFAT.
Both the database and WAL must exceed the 1 GiB guest RAM size.
Both boots use a disposable 3 GiB VirtIO disk. The host needs about
7 GiB free and Python with SQLite 3.37 or newer.

Use `NODE_RUNTIME_RELINK=1` only to relink existing matching Node and V8
archives after SDK implementation changes that leave all build inputs
for those archives unchanged. Omit it on clean builds and after header,
ABI, source, compiler or port changes affecting those objects.

Verified the local changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` with the Node pin below,
`NODE_RUNTIME_RELINK=1` and QEMU 10.2.1 with KVM. Two Node services
produced a 1,141,243,904-byte database and a 1,141,465,192-byte WAL.
After sync and a forced stop, the second boot recovered both commits
and checkpointed the database. Linux SQLite verified all 17,408 objects
before and after recovery. The final WAL was empty and exFAT checked clean.

## Demand-paged shared file mappings (M17)

The bundled SQLite engine now supports mapped reads through the
[threaded VFS](../sqlite/README.md#mapped-reads-in-node). Mappings are
opt-in per connection. The SrvrOS kernel shares cache frames between
descriptor I/O and eligible exFAT `MAP_SHARED` views, including WAL
index regions. A large mapping still needs contiguous virtual space.

Run `make -j2 test-node-mapped-wal NODE_APP_FLAGS=--kvm` from SrvrOS.
Use the M16 host prerequisites and rebuild SQLite and its VFS before
relinking an existing runtime. The test checks actual mapped database
fetches by both warehouse services and the read-only audit. The
[SDK probe](linux/runtime/wal/demand.c) independently maps the cold
WAL before recovery. This covers a synchronized stop and restart.

Verified the local changes on the M16 revisions above with QEMU 10.2.1,
KVM and 1 GiB per boot. The test used a rebuilt SQLite library and VFS
linked with the existing Node and V8 archives. Both Node processes mapped
the 1,141,243,904-byte database. The probe scanned all 17,411 frames in
the 1,141,465,192-byte WAL. The recovery audit reported 52,251 mapped
fetches. Linux SQLite verified all 17,408 objects after checkpoint and
`fsck.exfat -n` found a clean filesystem.

## SDK dynamic linking (M18)

Use `make -j2 test-node-dynamic NODE_APP_FLAGS=--kvm` from the OS root.
The runtime keeps upstream Node's POSIX DLib implementation. Node's
[executable export hook](linux/runtime/addon.c) supplies Node-API 10
symbols, selected C++ runtime functions and the embedded SQLite API.
The SDK supplies libc exports and the entire ELF loader. Rebuild
`node_binding.cc` when migrating an M17 build. A relink alone retains
the obsolete private loader calls.

The [invoice addon](linux/runtime/dynamic/invoice.c) has a DT_NEEDED
dependency on `libprices.so`, which depends on `libscale.so`. Both use
the SDK's SrvrOS x86-64 PIC ABI. The test uses the existing totals
addon as well, rejects a missing symbol, commits invoices through
`node:sqlite`, then reboots for a read-only audit. The OS contains the
[build and runtime contract](../../../docs/dynamic-linking.md) and
[verification record](../../../docs/node-port.md#sdk-dynamic-linking-m18).
The existing GYP subset still controls guest builds. Linux prebuilds
remain incompatible.

## C++ exceptions and dynamic TLS (M19)

From the matched OS tree run `make -j2 test-node-exceptions NODE_APP_FLAGS=--kvm`.
The [build](linux/runtime/build.mk) cross-compiles
[quotes.node](linux/runtime/exceptions/quotes.cc) against the
[C++ SDK](../libcxx/PORT.md) and `libquote.so`. The library throws typed
exceptions and exposes a thread-local counter. The addon catches exceptions
before returning to Node-API. The SDK supplies unwind tables, type information,
allocation functions and library teardown. The application tests run
[worker jobs](linux/runtime/exceptions/batch.js) and a
[transactional HTTP service](linux/runtime/exceptions/server.js) across
two QEMU boots. See the [results](../../../docs/node-port.md#c-exceptions-and-dynamic-tls-m19).

Use the SDK's Linux-hosted Zig/LLD toolchain for exception-enabled addons.
The guest node-gyp Clang/TinyCC path still lacks the required linker
support and rejects exception flags. Node and V8 retain their original
exception settings. Rebuild the SDK and relink Node before loading the new
addons.

## Private memory and guarded stacks (M20)

The matched OS supplies demand-zero anonymous mappings, heap page discard
and guarded pthread stacks. The bundled libuv pool still requests four
8 MiB stacks per process. Build the OS kernel and SDK together and relink
Node. No changes to upstream Node or V8 are required.

Run `make -j2 test-node-memory NODE_APP_FLAGS=--kvm` from the OS tree.
The [sales report](linux/runtime/memory/report.js) uses two Node processes,
SQLite WAL, async filesystem calls and gzip. The Linux harness verifies
persisted rows and the report. Add `--late-pool` to the flags to start
libuv after opening SQLite. See [M20 measurements and replay](../../../docs/node-port.md#private-memory-and-guarded-stacks-m20)
for the paired M19 comparison and RSS accounting limits.

## Event delivery and asynchronous I/O (M21)

Rebuild the target libuv archive and SDK together. The Linux generators
keep their original backend. The target keeps the POSIX loop layout and
registers changed native descriptors with the SrvrOS kernel. The SDK
translates socket handles and resolves pending connects. The existing
libuv pool delivers filesystem and compression completions through its
async pipe. Only the Node build uses this backend.

Run `make -j2 test-node-events NODE_APP_FLAGS=--kvm` from SrvrOS.
The [catalog server](linux/runtime/events/catalog.js) keeps HTTP sessions
open and serves gzip responses from one shared file using positional reads.
See the [paired QEMU test](../../../docs/node-port.md#event-delivery-and-asynchronous-io-m21).

## Native filesystem notifications (M22)

Rebuild the kernel, SDK, target libuv and embedded builtins together.
[Target js2c staging](linux/runtime/js2c.py) selects native recursion
for callback and promise APIs in a temporary copy of Node's library.
Host generators and upstream files stay unchanged. The [watcher](linux/runtime/watch.c)
uses the loop's existing event queue and requires no timer, per-watch
descriptor or stat request. `fs.watchFile` retains explicit stat polling.

Run `make -j2 test-node-watch NODE_APP_FLAGS=--kvm` from SrvrOS.
The [compatibility checks](linux/runtime/watch/changes.js) exercise both
APIs. The [order importer](linux/runtime/watch/inbox.js) watches a new
subdirectory across processes and writes a report for host verification.
See the [SDK limits](../../../docs/posix-supported-profile.md#filesystem-notifications)
and [QEMU results](../../../docs/node-port.md#native-filesystem-notifications-m22).

## Linux inotify and large trees (M23)

Rebuild the target libuv archive, SDK and kernel together. The
[watch backend](linux/runtime/watch.c) uses an ID index for dispatch
and keeps native recursion for Node. The SDK loader exports Linux
inotify operations to native extensions. See the
[descriptor contract](../../../docs/posix-supported-profile.md#linux-inotify).

Run `make -j2 test-node-inotify NODE_APP_FLAGS=--kvm` from SrvrOS.
The [inventory application](linux/runtime/watch/inventory.js) uses
unmodified Chokidar 4.0.3 and readdirp 4.1.2 plus a cross-built
[Node-API addon](linux/runtime/watch/inotify.c). The
[harness](../../../tools/node_inotify.py) verifies public npm tarballs
against pinned SHA-512 digests and stages them with their licenses.
The first run requires registry access. Later runs reuse verified
archives in `build/node-linux/watch-packages`.
See the [QEMU results](../../../docs/node-port.md#linux-inotify-and-large-directory-trees-m23).

## Filesystem links and npm workspaces (M24)

Build the kernel and SDK together. The existing libuv filesystem calls
use the SDK's link and realpath operations. Run
`make -j2 test-node-workspaces NODE_APP_FLAGS=--kvm` from SrvrOS with
e2fsprogs installed. The [fixture](linux/runtime/links/repo) uses the
bundled npm CLI and two local, scoped packages. The guest creates the
workspace links, bin link and lockfile on ext2. The original M24 script
passed the generated bin link to Node explicitly. Node, npm and the shell stay on
exFAT. See the [test details and scope](../../../docs/node-port.md#filesystem-links-and-npm-workspaces-m24).

## Shebangs and npm lifecycle scripts (M25)

Run `make -j2 test-node-shebang NODE_APP_FLAGS=--kvm` from SrvrOS.
This extends the M24 target. Include the updated kernel, shell and
`env` on guest media. The loader passes the invoked script name to
the interpreter. PATH lookup follows workspace and package bin links.
The [workspace](linux/runtime/links/repo) runs hooks through `/bin/sh`,
`/usr/bin/env node` and `/usr/bin/env -S node --no-warnings`. npm installs
semver 7.7.4 offline from its pinned distribution. The shell and Node
both run the resulting CLI by name. A failing pre-hook also checks
exit propagation and suppression of subsequent scripts. No
package-specific launcher is needed on ext2. See the [QEMU checks and limits](../../../docs/node-port.md#shebangs-and-npm-lifecycle-scripts-m25).

## npm exec, npx and global packages (M26)

Use `make -j2 node-npm-exec-image` or
`make -j2 test-node-npm-exec NODE_APP_FLAGS=--kvm` from SrvrOS. The
[shared launcher](linux/runtime/npm/main.c) selects the upstream CLI by
its invoked name. The [target patch](linux/runtime/runtime.patch) enables
libuv timestamp updates for npm's cache locks. SrvrOS shell command
lookup decodes quotes around package bin names. Use the matching
SrvrOS VFS so recursive removal can enumerate directories while other
workers unlink files elsewhere.

The dedicated disk pair places the global prefix and cache on ext2.
The [release planner](linux/runtime/npm/cli/release/plan.js) runs JSON5
and semver from a disconnected guest after the initial registry boot.
See [setup and verification](../../../docs/node-port.md#npm-exec-npx-and-global-packages-m26)
for the guest profile, disk order and remaining filesystem limits.

The two-boot M26 test passed with local changes on SrvrOS
`833cdd65224c33bfea90968fca85448f8ed33cca` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` at the unchanged Node
pin below. Linux verified the SHA-512 digests of both downloaded
archives and the offline release selection after removal of the global
package.

## Interactive project creation (M27)

From SrvrOS run `make -j2 test-node-scaffold NODE_APP_FLAGS=--kvm`
with e2fsprogs and registry access. Use a kernel with console event
delivery, nonblocking raw reads and termios-controlled Return handling.
M27 ran without ICU and provided `LANG=C` for npm and npx. M28
removes this default from the [launcher](linux/runtime/npm/main.c).
create-vue can now obtain a valid locale from JavaScript `Intl`.
npm and npx use the existing CLI disk layout and upstream prompt code.

The [terminal probe](linux/runtime/npm/scaffold/prompt.js) waits for a
timer during readline input. The [project test](linux/runtime/npm/scaffold/project/verify.mjs)
runs through the script entered during npm init. It checks the Vue and
Vite templates after remounting ext2 and exercises Vite's generated
JavaScript module. See [M27](../../../docs/node-port.md#interactive-project-creation-m27)
for the guest commands and validation scope.

On the matching M26 base revisions above, the Q35/KVM run passed with
create-vite 6.5.0 and create-vue 3.12.0. Linux verified the tarballs and
all three manifests. In that build create-vue logged a caught error from
`Intl.getCanonicalLocales` and continued with English messages.

## Internationalization and frontend development (M28)

Run `make -j2 check-node-v8` and
`make -j2 test-node-frontend NODE_APP_FLAGS=--kvm` from SrvrOS on Linux.
The latter requires e2fsprogs and public npm registry access.
[Build and test instructions](../../../docs/node-port.md#internationalization-and-frontend-development-m28)
include how to retain the projects and start the servers manually.

The [V8 build](v8/build.mk) enables WebAssembly and full ICU from
the pinned Node checkout. [graph.py](v8/graph.py) selects the SDK's
UTF-32 wchar_t and disables assumptions about nl_langinfo, tzname
and timezone globals in target ICU. The target links icui18n, icuucx
and the aligned little-endian data archive. No system ICU installation
or separate guest data directory is required.

The [frontend workspace](linux/runtime/npm/frontend/package.json)
pins the two generated projects' framework versions. npm installs from
the public registry inside SrvrOS using the checked-in lockfile. The
[server launcher](linux/runtime/npm/frontend/serve.mjs) uses Vite's
Node API, Rollup's WebAssembly package and Vue's browser ESM file.
The M28 disk omits native esbuild. This JavaScript profile disables
esbuild transforms and dependency optimization and runs npm ci with
optional packages and scripts disabled. Start both servers with
`node --max-old-space-size=56 --max-semi-space-size=1 serve.mjs`
in the corresponding project directory. M28 left about 111 MiB of the process's
256 MiB private mapping budget for the Vue transform and other data.

Q35/KVM on the M27 base revisions with local M28 changes verified
ICU 78.3, JavaScript Intl and WebAssembly. After installing dependencies
and rebooting, the guest served the generated Vanilla and Vue projects
on Vite 6.3.5 and 5.4.21 respectively. Both watchers observed edits
and both servers returned the changed modules over HTTP. Headless
Chromium verified the counter, Vanilla reload and Vue hot update.

## Native esbuild and Vite workflows (M29)

Run `make -j2 test-node-vite NODE_APP_FLAGS=--kvm` from SrvrOS on Linux.
The [M29 guide](../../../docs/node-port.md#native-esbuild-and-vite-workflows-m29)
covers guest installation, both server commands, browser testing and
workspace reuse. This profile uses [native esbuild](../esbuild/PORT.md)
0.25.12 and 0.21.5 alongside Rollup's official WebAssembly package.
The installers select matching services using ESBUILD_BINARY_PATH.
Vite uses its default optimizer and the generated projects' scripts.
The runtime sizes V8 from available memory and closes write-only
child pipes after draining. Use the matched kernel and libc with
growable mapping storage and large anonymous allocations.

[Q35/KVM verification](../../../docs/node-port.md#m29-verification)
on the M27 base revisions with local M29 changes reached 349 MiB
resident in one Node process. Both projects passed development, build
and preview checks including Chromium rendering.

## Native Rollup, React and TypeScript (M30)

Run `make -j2 test-node-react NODE_APP_FLAGS=--kvm` from SrvrOS on
Linux. The [M30 guide](../../../docs/node-port.md#native-rollup-react-and-typescript-m30)
covers installation, the development servers, browser checks and
production builds. The [native Rollup port](../rollup/PORT.md) and
esbuild are installed as private optional SrvrOS x64 packages.
[Staging npm](linux/runtime/npm/stage.py) adds SrvrOS libc detection
and bounds concurrent tar extraction. Use the matched SDK loader and
kernel with the larger ext2 tree limit. The [workspace](linux/runtime/npm/react/package.json)
pins Vite 6.3.5, React 19.1.0 and TypeScript 5.8.3.

[M30 verification](../../../docs/node-port.md#m30-verification) used
SrvrOS `4a2054fe0c05e4dbb89b72c2be725a12c57c1c88` and SrvrPorts
`0f969841aa8f91b3e1f9424e9af6fce0bb72d27b` with local M30 changes.
Q35/KVM installed 189 packages, rebooted, ran both generated projects'
dev, build and preview scripts, and passed the HTTP and Chromium checks.

## Direct public npm installs (M31)

Use `make -j2 node-frontend-registry-image` to package the Linux-built native
providers alongside npm. Run `make -j2 test-node-frontend-registry NODE_APP_FLAGS=--kvm`
from SrvrOS for the [cold install and application checks](../../../docs/node-port.md#direct-npm-installs-for-frontend-projects-m31).
The workspace uses the unmodified public lockfile. npm downloads
the complete dependency tree from the public registry in QEMU.

The [adapter](linux/runtime/npm/native.cjs) pairs official Rollup 4.40.2
and esbuild 0.25.12 or 0.21.5 clients with SDK binaries. It checks the
pinned archive URL and integrity and installs a private platform package
inside the matching client before lifecycle scripts run. This changes
the installed client files only. Other origins and versions pass through.
Keep the SDK binary versions, source locks and selector tests in sync
when updating dependencies. The plain CLI and M30 offline images retain
their previous installation behavior.

The [Q35/KVM run](../../../docs/node-port.md#m31-verification)
used SrvrOS `d8bddd954b9842a6c5407bd38cb22e4df8c9cce3` and SrvrPorts
`5958c5913dea64fcc36f711cd6de6cea6cd64a4c` with local M31 changes.
The guest downloaded 183 distinct archives and installed 187 packages.
Both projects passed type checks, development, production build,
preview and Chromium interaction checks with the registry clients.

## Fresh frontend dependency resolution (M32)

Use `make -j2 test-node-fresh NODE_APP_FLAGS=--kvm` from SrvrOS.
The [M32 guide](../../../docs/node-port.md#fresh-frontend-dependency-resolution-m32)
describes the fresh disk, public registry and browser checks. The two
generated projects keep their dependency ranges. The root manifest
groups them into a workspace with no overrides or input lockfile.

The registry image uses abbreviated installation metadata, a bounded
prefetch queue and the [native provider list](linux/runtime/npm/providers.json).
For ranges the npm picker prefers an available SrvrOS build only when
the version satisfies the range and the public tarball URL and digest
match. Normal tag and exact version selection are preserved. Other
registries and unrecognized clients receive no binary substitution.
The [alias fixture](linux/runtime/npm/aliases/package.json) requests
Rollup 4 and esbuild 0.21.5 and 0.28.x under local package names.
Each service stays with its client. The tests check the selected version,
platform binaries, parser and TypeScript transforms.

The [Q35/KVM test](../../../docs/node-port.md#m32-verification)
used SrvrOS `d8bddd954b9842a6c5407bd38cb22e4df8c9cce3` and SrvrPorts
`5958c5913dea64fcc36f711cd6de6cea6cd64a4c` with local M31 and M32
changes. npm added 174 packages including the two workspace links.
React 19.3.1, TypeScript 5.8.3 and Vite 6.4.6 passed development,
production builds, preview and Chromium interaction checks.

## Native Rolldown and Vite 8 (M33)

Use `make -j2 test-node-rolldown NODE_APP_FLAGS=--kvm` on x86-64 Linux.
The [native libraries](../rolldown/PORT.md) supply Rolldown 1.6.0 and
Lightning CSS 1.33.0 to the public packages through the registry image.
Their selectors use the same version, URL and integrity checks as M32.
The [M33 test](../../../docs/node-port.md#vite-8-with-native-rolldown-m33)
generates both TypeScript projects from create-vite 9.2.1, which accepts
Vite 8.4 and uses the JavaScript TypeScript 6 compiler. For the native
compiler and Oxlint, use [M34](#native-typescript-7-and-oxlint-m34).

The [M33 Q35/KVM check](../../../docs/node-port.md#m33-verification)
used SrvrOS `339c52974f24f7a5deb68fd7c7647090a823f0e2` and SrvrPorts
`b6d3c3a93e31067ebdb9b6bbc9d7e3d4ef812bca` with local M33 changes.
The final kernel supports 32 workers and 2,048 mapping regions per
process. With 2048 MiB RAM and the default worker pools, Vite 8.4.6,
React 19.3.1 and TypeScript 6.0.3 passed development, type checks,
production builds, previews and Chromium interaction.

## Native TypeScript 7 and Oxlint (M34)

The registry image includes [tsc](../typescript/PORT.md) and the
[Oxlint binding](../oxlint/PORT.md). npm selects a private provider
for each matching public client. It checks URL, version and SHA-512
before adapting the installed selector. The TypeScript launcher retains
its ownership checks. The new [guest suite](../../../docs/node-port.md#native-typescript-7-and-oxlint-m34)
uses create-vite 9.4.2 and both tools from the generated workspace.
Run `make -j1 test-node-typescript NODE_APP_FLAGS=--kvm` from SrvrOS.

SrvrOS rejects process replacement while Node has active workers.
The [target builtins](linux/runtime/js2c.py) provide a catchable
platform error for `process.execve`, allowing TypeScript's upstream
launcher to use its own synchronous child-process fallback. Its
experimental API warning may appear even on a successful run.
The [M34 QEMU results](../../../docs/node-port.md#m34-verification)
cover the installed commands and generated project scripts.

## Incremental development (M35)

Run `make -j1 test-node-incremental NODE_APP_FLAGS="--kvm --chromium /path/to/chrome"`
on Linux for [M35](../../../docs/node-port.md#incremental-development-m35).
The new [type-aware helper](../tsgolint/PORT.md) uses the same pinned
TypeScript sources and SDK as the compiler. The registry image pairs
it with the verified public npm launcher. The workspaces exercise
watch mode, language server requests, type-aware lint, production
builds and Vite updates. Omit Chromium for guest and HTTP checks only.

## Editor extensions (M36)

Run `make -j1 test-node-editor NODE_APP_FLAGS=--kvm` on Linux for
[M36](../../../docs/node-port.md#editor-extensions-m36). This uses
the public registry, the native TypeScript 7 and Oxlint servers and
an isolated JavaScript tsserver for legacy language service plugins.
The client sends real stdio requests in the guest. No GUI is required.

## Upstream

- Project: Node.js
- Version: `v24.16.0` LTS "Krypton"
- Commit: `c7d10158bc31036de6783d66beaaaf551e3167aa`
- Source: `ports/upstream/node`

For bounded local source history in a fresh standalone SrvrPorts clone, do not
recursively initialize every upstream repository. Initialize only Node with an
explicit depth limit:

```sh
git clone https://github.com/PaulMDemers/SrvrPorts.git
cd SrvrPorts
git submodule update --init --depth 1 -- upstream/node
```

The `.gitmodules` shallow hint also helps recursive clones. It may still fetch
substantial history when the pinned commit is behind Node's default branch tip;
the explicit `--depth 1` command is the bounded standalone setup. Existing full
submodule clones retain their already-fetched history. SrvrOS builds continue to
use the normal recursive submodule setup in the OS development guide.

For historical in-place probes only, replay the configure patch with
`./srvros/node/apply-patches.sh` from the standalone SrvrPorts root, or
`ports/srvros/node/apply-patches.sh` from the SrvrOS root. The script checks that
the checkout matches the recorded pin before applying the current patch. Add
adaptations as reviewable patch files and update the script to apply them in a
deliberate order. Start from a clean checkout of the recorded pin when
validating a changed patch.

If Node is uninitialized, the script prints the explicit depth-limited init
command. Run it from the SrvrPorts root before applying patches.

## Historical probe status

This is an exploratory source staging point. Node has not been built for srvros
yet, but the local patch queue now gets upstream configure past OS selection,
generates a Ninja graph, separates V8 host/target generated files, builds
target and host libuv focused archives, and produces V8's host `mksnapshot`
generator plus a reduced static `node` executable under WSL-native probing.

The first configure probe found that upstream Node does not accept
`--dest-os=srvros`. A reduced `--dest-os=linux` cross-configure completes, so
the first real task is to register srvros as a build-system OS and then drive
the failures down into compile/link/runtime compatibility gaps.

`patches/0001-add-srvros-gyp-configure-probe.patch` is the current local probe
patch. Apply it with:

```sh
ports/srvros/node/apply-patches.sh
```

Then run the host-side probe with:

```sh
ports/srvros/node/probe.sh
```

The probe expects MSYS2 packages `python`, `ninja`, `nasm`, and `gcc`. It uses
MSYS GCC intentionally; UCRT/MinGW GCC leaks Windows platform defines into V8
and hides the POSIX-ish surface we actually want to inspect.

For the next serious upstream compile failure, prefer:

```sh
ports/srvros/node/probe-linux.sh
```

from Linux or WSL after applying the patch queue. That path avoids the current
Abseil/Cygwin host rejection.

On this Windows workspace the WSL helper downloads a pinned local Ninja under
`build/wsl-tools` when Ubuntu does not already have `ninja` installed:

```powershell
ports\srvros\node\probe-wsl.ps1
```

For the full V8 compile, prefer the WSL-native helper. It mirrors the workspace
to `~/srvros-node-probe`, skips generated build output, reuses the same patch
queue, and avoids the `/mnt/c` filesystem bridge:

```powershell
ports\srvros\node\probe-wsl-native.ps1
```

The Linux probe defaults to `NINJA_FLAGS=-j2` to keep long V8 compiles from
overwhelming the host. Override it only when the machine has enough spare CPU
and memory for a full Node build.

For narrower iteration, `probe-linux.sh` also accepts `NODE_PROBE_TARGET`.
Useful aliases are `libuv`, `libuv-host`, `v8-base`, `mksnapshot`, and `node`.
The convenience wrappers `probe-libuv-linux.sh` and
`probe-mksnapshot-linux.sh` exercise the two most useful smaller milestones.
The PowerShell WSL helpers expose the same choice as `-ProbeTarget`.

For the first srvros-native link check, run:

```powershell
ports\srvros\node\probe-srvros-toolchain.ps1
```

This exports `build/sysroot/srvros`, then builds a tiny freestanding C/C++
program against `crt0.o`, `app.ld`, and `libsrvros.a`. It does not compile Node
itself yet; it verifies the local ABI package that the Node cross-link will use.

To replay the generated Node final link against that sysroot, run:

```powershell
ports\srvros\node\probe-srvros-link.ps1
```

This expects the WSL-native `node` probe to have already generated and built the
Node object graph. It writes the raw link output and a deduplicated unresolved
symbol list under `build/node-srvros-link-probe`.

To compile real Node translation units with the srvros sysroot, run:

```powershell
ports\srvros\node\probe-srvros-compile.ps1
```

This uses Zig's freestanding C++ frontend, the exported srvros sysroot, and
Zig's bundled libc++ headers. It now enables the minimal
C-locale/filesystem/regex profile needed for libc++ declarations and compiles a
default batch of 147 objects into srvros objects under
`build/node-srvros-compile-probe`. The batch includes the two entry objects,
the first option/error/platform objects, debug/report/process/buffer providers,
environment and startup objects, permissions, filesystem-facing helpers,
stream/TCP/UDP/pipe wrappers, workers, module binding pieces, URL/task/report
helpers, tracing utilities, WASI/SEA/messaging providers, the first V8 API and
cppgc objects, all V8 libplatform objects, V8 heap/object/profiler/builtin
provider slices, merve's CommonJS lexer provider, and dependency replacement
objects from `deps/ada`.

The compile probe accepts `-Objects` for ad hoc comma/space separated object
lists and `-ObjectList` for file-backed batches. Successful replacements are
recorded in `replacements.tsv`.

To build the first focused srvros libc++ implementation archive, run:

```powershell
ports\srvros\node\probe-srvros-libcxx.ps1
```

The archive is written to `build/node-srvros-libcxx-probe` and is consumed by
`probe-srvros-link.ps1` when present. Today it successfully builds 38 libc++
implementation objects: string, algorithm, memory, stdexcept, verbose abort,
hash, new/new-handler/new-helpers, ios, ios-instantiations, ostream, locale,
typeinfo, exception, call-once, system-error, chrono, functional, iostream,
fstream, error-category, random-shuffle, vector, variant, optional, any,
memory-resource, print, strstream, valarray, regex, and the first filesystem
path/directory/operations slice. It is still a probe archive, not a final C++
runtime, but it now covers the stream/filebuf, filesystem, regex, allocator,
polymorphic-memory-resource, and common utility pieces pulled in by Node
reports, module/path logic, debug output, and the task runner. The deliberate
no-threads profile keeps thread/mutex/condition-variable sources out for now,
and `charconv.cpp` is blocked by Zig's packaged libc++ tree missing the
`shared/fp_bits.h` helper.

`probe-srvros-link.ps1` reads that manifest, prefers direct srvros-compiled
entry objects, rebuilds filtered non-thin archives when archive members have
srvros replacements, adds the libc++ probe archive when present, and maps the
freestanding C++ `main(int, char**)` symbol back to the C `crt0.o` entry
contract. The filter now handles `libnode.a`, V8 dependency archives, and
archive members whose paths only match by suffix. The link frontier has moved
on from basic C/POSIX availability to C++ runtime consistency,
libc++/libstdc++ implementation symbols, the remaining host-built V8/Abseil
objects, and the next object-provider batches that must be compiled with the
srvros C++ profile. The current link replay produces
`build/node-srvros-link-probe/node-srvros.elf` with 514 srvros object
replacements, including 512 archive-member replacements across libnode, V8
libplatform, V8 API/heap/object/profiler/builtin/provider slices, generated
Torque objects, merve, ADA, V8 compiler/Maglev/cppgc, and Abseil objects, plus
the 38-object libc++ probe archive. `make node-unresolved-audit` now reports 0
host libstdc++, 0 runtime-shim, 0 libc++, 0 V8-provider, and 0 other unresolved
symbols. The runtime-shim bucket is empty after adding safe srvros definitions
for `std::__throw_*`, `std::thread::hardware_concurrency`, and
`std::_Hash_bytes`; libc++ exposes `std::chrono::steady_clock` through srvros
`clock_gettime(CLOCK_MONOTONIC)`; the compile probe includes no-thread
`std::thread`/condition-variable shims for Abseil probes; Abseil sees srvros as
an mmap-capable POSIX-like platform; and the sysroot now has Linux compatibility
coverage for `dev_t`, `sys/sysmacros.h`, `MREMAP_*`, `MAP_NORESERVE`,
`useconds_t`, and V8 sampler-facing `ucontext.h`/`SA_ONSTACK`. The user linker
script emits `PT_TLS` with `.tdata`/`.tbss`, and the kernel loader now maps a
TLS block for the main thread, allocates per-user-thread TLS copies, restores
the x86_64 `FS.base` MSR during scheduler switches, and chooses a higher user
stack for large static executables that outgrow the original compact stack
window. `make node-runtime-image` now packages the stripped ELF as
`/fat/bin/node` in a small exFAT image, and `tools/node_runtime_smoke.py` boots
QEMU and verifies that `node --version` prints `v24.16.0` and exits with status
0. Process startup is now real enough for Node's C++ constructors, TLS,
stdio metadata, and startup signal/FD probes. The smoke harness can now run
alternate `--program`, `--eval`, script-text, raw argument, and expected-output
probes; script-text probes are injected into a temporary exFAT image before
boot so larger JavaScript tests do not depend on monitor paste length. It also runs
`/fat/bin/cxxprobe`, a standalone C++ user program that verifies global
constructors, heap `new`, and local RAII-style ownership. The image now also
includes `/fat/bin/cxxstlprobe`, which validates 16-byte heap alignment plus
libc++ `std::set`, `std::map`, and `std::vector` operations. Node now runs
small scripts: `node -e "console.log(1+1)"`, pure JS array/string work,
CommonJS `require('node:path')`, script files from `/fat/bin`, synchronous
`node:fs` read/write/stat/readdir, `Dirent` file entries, and requiring a user
module written to `/fat` all complete with status 0. `node -e
"console.log(1+1)"` originally exposed the first upstream Linux libuv loop blockers
after adding pseudo-`epoll_create1`, pseudo-`eventfd`, and best-effort `pipe2`
flag handling. It also gets past the first tracing-agent assertion after a
srvros-only padding guard was added after `node::tracing::Agent::tracing_loop_`;
that guard compensates for the current bridge mixing Linux-built libuv objects
with Node C++ replacements compiled against the smaller srvros/freestanding
`uv_loop_t` view. The current captured boundary has moved into
`V8::Initialize()`: V8 platform workers start, cppgc initializes, and no-access
virtual reservations work, then heap alignment, V8 `RegionAllocator`
construction, and early local logging bridge checks pass. The latest runtime
fixes were pseudo-epoll infinite-wait compatibility, conventional abort status
134, advisory `MAP_NORESERVE` handling, kernel lazy `PROT_NONE` mmap
reservations with `mprotect` commit, libc++ verbose-abort support, a true
16-byte `malloc()` payload alignment contract, bypassing Linux `statx`, and a
srvros-specific synchronous `readdir` path backed by `srv_list()`.
The current captured boundary has moved from V8 startup to event-loop fidelity:
callback-scope draining, loop liveness, and process teardown still use
bring-up shims and need to be hardened before long-lived timers, TCP servers,
and a Node-hosted HTTP demo are reliable. The smoke harness now limits
expected-output matching to the runtime section after `run: entering`; with
regenerated builtin JavaScript, strict QEMU probes now pass for
`process.nextTick()`, Promise microtasks, and `queueMicrotask()`. Preserve that
generated-source step with:

```powershell
ports\srvros\node\regenerate-node-builtins.ps1
```

Timers now use the real Node/libuv path by default. The earlier srvros
JavaScript fallback remains available only when explicitly enabled with
`SRVROS_NODE_TIMER_FALLBACK=1`, which keeps long timeouts from collapsing into
`process.nextTick()` during networking tests. The srvros checkpoint now calls
Node's stored timer callback after libuv marks the timer due, and enters that
callback under `AllowJavascriptExecutionScope`, matching the guard already
needed by TCP callbacks. Strict QEMU smokes now pass for `process.nextTick()`,
Promise microtasks, `queueMicrotask()`, `setTimeout()`,
`setInterval()`/`clearInterval()`, and `setImmediate()`.

The runtime smoke runner now has networking mode for Node probes:
`tools/node_runtime_smoke.py --net` adds the supported QEMU e1000 device, and
`--hostfwd` can forward a host port into the guest while keeping the QEMU
window hidden. With that path, `require('net')` loads, TCP `server.listen()`
binds successfully, and the srvros embed loop now treats referenced non-timer
libuv handles as live work, so a listening Node server no longer exits
immediately. The host-forwarded TCP probe now connects through QEMU, enters the
JavaScript `connection` handler, and verifies response bytes from Node. The key
fixes were a poll-backed epoll shim that preserves libuv's watched fd/data
state and an srvros `AllowJavascriptExecutionScope` around later TCP accept
callbacks so V8 does not silently skip JavaScript during libuv phases.
`tools/node_runtime_smoke.py` also has `--serve-tcp-port` for outbound-client
tests against a one-shot host server. That path now confirms connect requests
keep the srvros Node process alive, and a numeric IPv4 client now reaches the
JavaScript `connect` callback against `172.66.147.243:80`. Hostname clients now
also cross the first line: `dns.lookup('example.com')` returns an IPv4 result
inside JavaScript, and `net.createConnection({ host: 'example.com', port: 80 })`
reaches the JavaScript `connect` callback. Stream read/write callbacks now use
the srvros V8 execution guard as well, so an explicit `socket.write()` outbound
HTTP request receives response bytes from `example.com`, and a host-forwarded
`net.createServer()` can accept a request and reply with `socket.end('node-ok')`.
The current srvros resolver bridge uses synchronous `uv_getaddrinfo()` and
`uv_getnameinfo()` completions plus a request-counter ordering shim for
immediate callbacks; `dns.lookup()` and numeric `dns.lookupService()` now return
through JavaScript. Replacing that with a real async libuv/threadpool path is
still the durability target. A scoped experiment that performed the DNS lookup
synchronously but queued completion through libuv's `wq_async` work-done path
linked and booted, but the JavaScript callback did not fire under Node;
resolver hardening should therefore start by making libuv async/eventfd
work-done dispatch reliable.

The first Node-hosted static-site demo is now packaged as
`/fat/bin/node-http-demo.js`. It uses Node's built-in `http` and `fs` modules to
serve the existing `/fat/www` tree, including `/`, `/hello.html`, and
`/status.txt`, through QEMU host forwarding. The smoke keeps one server process
alive and repeats those routes; the milestone closeout verified 4 rounds across
12 route responses with no retries when using the default retry policy. The
`http.ServerResponse` path required one more V8
bring-up guard: under srvros, `Factory::NewStringFromUtf8` now tolerates
null/low byte pointers and suspiciously large external UTF-8 vectors by
returning the empty string, and `NonAsciiStart` avoids zero-length null vector
scanning. The smoke launches the static demo with Node `--jitless` by default
while srvros compiler-tier support matures.
Use `python tools\node_http_demo_smoke.py --skip-build --rounds 4` after
building the runtime image to rerun the repeated three-route demo. The
Express/JWT/SQLite API smoke also accepts `--rounds`; the closeout pass used
`python tools\node_express_demo_smoke.py --skip-build --skip-app-build --rounds 4`
to repeat health, token, user-create/list, and secure-token validation against
one guest server.

`/fat/bin/tcpprobe` is the native TCP companion for the outbound boundary. It
uses nonblocking `connect()`, `poll(POLLOUT)`, `getsockopt(SO_ERROR)`, `send`,
and `recv`, and it prints srvros TCP state while it waits. The probe reaches
`ESTABLISHED` and receives HTTP response bytes from `172.66.147.243:80`
(`example.com`), so kernel TCP, e1000 polling, and the libc socket wrappers are
good enough for outbound HTTP at the native POSIX layer. Node numeric outbound
TCP and DNS-backed hostname outbound TCP now receive libuv/Node connect
completion, and explicit outbound `socket.write()` plus inbound server
`socket.end()` are verified. The remaining outbound work is shutdown/end
ordering polish and async resolver hardening.

For that investigation, the srvros libc shims now expose environment-gated
traces: `SRVROS_EPOLL_TRACE=1`, `SRVROS_POLL_TRACE=1`, and
`SRVROS_SOCKET_TRACE=1`. These traces are intentionally runtime-only so the
same linked Node image can be used for normal smokes and for fd/readiness
diagnostics.

`node:sqlite` has a verified transitional srvros path. The default runtime
keeps `HAVE_SQLITE=0`, but `pre_execution.js` allows the builtin on srvros and
`lib/sqlite.js` routes to `internal/srvros_sqlite`, a narrow JSON-backed
`DatabaseSync`/`StatementSync` shim. That public require path now passes the
QEMU smoke for create/insert/update/select/close and the Express/JWT demo smoke
asserts that `/health` reports the `node:sqlite` backend. The shim supports
simple positional and named bindings, `WHERE column = value`, `ORDER BY`,
`LIMIT`, `COUNT(*) AS alias`, delete filtering, persistence, and
`lastInsertRowid`. General projected-column aliases such as
`SELECT id AS ident` are intentionally rejected until the runtime-side alias
fault is understood; the count alias path is the supported exception.
`tools/node_sqlite_shim_smoke.py` verifies that a writer process and a later
reader process see the same `/fat` database on one mounted image.
`tools/node_app_suite_smoke.py` adds a broader app-compatibility check for the
stable core surface: synchronous `fs`, timers, `path`, `url`, `querystring`,
`events`, the srvros `crypto` HMAC shim, the srvros `fs/promises` shim, and the
SQLite update/limit path. `fs/promises` is currently routed through
`internal/srvros_fs_promises`, which wraps synchronous `fs` operations in real
Promises and covers common package-facing file I/O: read/write/append,
mkdir/readdir/stat, rm/rmdir, rename/unlink, copy, and a compact `FileHandle`.
`fs.createReadStream()`, `fs.createWriteStream()`, and `FileHandle` read/write
streams are routed through `internal/srvros_fs_streams`, a synchronous-fd-backed
shim layered under Node's generic stream classes. The native FSReqPromise/libuv
request path is still unsafe, but file streams, `Readable.from()`, and
`pipeline()` now have QEMU app-suite coverage. Directory iteration is routed
through `internal/srvros_fs_dir`; `fs.opendir`, `fs.opendirSync`,
`fs.promises.opendir`, `require('fs/promises').opendir`, async iteration, and
`readdirSync({ withFileTypes: true })` Dirent checks now have QEMU app-suite
coverage. Recursive `mkdir()`/`mkdirSync()` use a srvros JS parent-creation
fallback, and polling-backed `fs.watchFile`, `fs.unwatchFile`, `fs.watch`, and
`fs.promises.watch` route through `internal/srvros_fs_watch`. The app suite also
bundles real `accepts`, `cookie`, `mime-types`, and `qs` packages and verifies
them under QEMU.
The native
binding remains at the compile/link bridge stage:
`probe-srvros-compile.ps1` has manual source mappings for
`obj/src/libnode.node_sqlite.o`,
`obj/src/libnode.node_webstorage.o`, and
`obj/deps/sqlite/sqlite.sqlite3.o`, and includes Node's bundled `deps/sqlite`
headers when compiling selected objects. With `HAVE_SQLITE=1` and the bundled
SQLite feature defines, those objects compile against the srvros sysroot and
the static Node link can complete, but enabling the native dispatch/config
profile still page-faults in V8's `v8::Object::DefineOwnProperty` path during
early module setup.

Timer tracing remains available with
`process.env.SRVROS_NODE_TIMER_TRACE = '1'`, and the old fallback can be
enabled with `SRVROS_NODE_TIMER_FALLBACK=1` when comparing callback paths. The
debug pass confirmed that public `setTimeout()` inserted into the expected
timer queue and that libuv fired the native timer; the missing piece was
explicitly allowing JavaScript execution when entering the stored timer
callback from the srvros loop checkpoint.

The compile bridge can now opt into Linux-shaped upstream libuv replacement
objects with `probe-srvros-compile.ps1 -LinuxLibuvLayout`, and the srvros libc
headers have enough Linux/POSIX declarations for the first timer/core/loop
backend objects to compile. Keep those experiments in separate build
directories, then link from a manifest that merges the Linux-layout uv-facing
overrides with the known-good replacement manifest. Replacing only libuv is not
safe because libuv and Node disagree on `uv_loop_t`; replacing libuv plus the
uv-facing Node wrappers now links and boots as an experimental image, but the
runtime boundary has moved past first callback dispatch through the srvros
JavaScript fallback. The next pass should focus on true Node timer binding
state and libuv phase dispatch rather than broad C/POSIX symbol availability.
The audit tool still ranks referrer objects and writes
priority-preserving compile lists for future frontier regressions.

The srvros image also includes `/fat/bin/nodeprobe`, a small local readiness
probe for the libc/POSIX/libuv surface Node needs before the full V8 build is
worth iterating on, including resource/accounting calls such as `getrlimit` and
`getrusage`, Linux-ish discovery calls such as `getauxval`, `sysinfo`, `prctl`,
`madvise`, and scheduler affinity stubs. `/fat/bin/tlsprobe` verifies static
ELF TLS initialization through `PT_TLS`. `/fat/bin/libcprobe` and
`tools/libc_smoke.py` are the faster companion path for the narrower C/POSIX
slice: string helpers, `getline`/`getdelim`, unlocked stdio, formatted output,
`sscanf`, numeric conversion, C-locale helpers, temp files, environment
variables, time formatting, and wide-character classification. `make
libc-audit` verifies that declared libc functions are exported by
`libsrvros.a`. `make node-unresolved-audit` summarizes the latest Node link
frontier without opening the full linker log.

The Windows workspace can enter Ubuntu/WSL at `/mnt/c/Users/Paul/Desktop/srvros`.
The mounted-workspace WSL probe reached late V8/Node compilation. It is slow on
the Windows filesystem, so the WSL-native helper is now the preferred path. The
last concrete build blockers fixed were:

- Ninja duplicate outputs from host and target V8 generated files.
- libuv's Linux/GNU feature branch not being selected for the srvros probe.
- Target and host libuv focused probes now build successfully.
- V8 `v8_libbase` omitting POSIX/Linux platform and stack-trace sources for the
  srvros OS flavor; `mksnapshot` now links and answers `--help`.
- c-ares not selecting a generated config header for srvros.
- QUIC metadata version includes not respecting the no-OpenSSL/no-QUIC reduced
  profile.
- The reduced static `node` WSL-host probe now links and reports platform
  `srvros` and arch `x64`.

## First Target

Build a static CLI-only Node executable without npm, corepack, inspector,
ICU, SQLite, snapshots, or the code cache. That keeps the first milestone aimed
at the runtime core: V8 startup, libuv event loop, filesystem, stdio, timers,
and TCP/UDP.

## Known Gaps

- Node/GYP/V8 OS flavor for `srvros`.
- Remaining C++ runtime and exception/unwind expectations once the binary
  starts executing.
- V8 executable memory support through `mmap`/`mprotect`.
- Fuller pthread stack/signal behavior.
- Real upstream libuv backend or a compatibility bridge broad enough for Node.
- Diagnostic stubs for backtrace/debug paths.
- M18 replaced the historical static-first addon policy with SDK dynamic linking.
- More targeted srvros libuv backend work instead of the temporary
  Linux-like probe mapping.
- Real srvros cross-linking instead of the current WSL-host static probe.
- Replacing glibc-only static-link dependencies such as passwd/group/service
  lookup and dynamic-loader paths with srvros libc/POSIX behavior.
- Wiring the linked `node-srvros.elf` into a runnable image/startup test.
- The first real srvros-compiled Node entry objects plus the broad
  libnode/V8/cppgc/Torque/Abseil provider batch now build and link against the
  sysroot. The next object-level work is keeping that replacement set
  reproducible while runtime startup exposes the next semantic gaps.
- Abseil/V8 host-probe behavior: MSYS/Cygwin is useful for discovery but
  Abseil rejects it, so the next serious compile probe should use a Linux host
  or the eventual srvros cross compiler rather than treating MSYS as the final
  build environment.
