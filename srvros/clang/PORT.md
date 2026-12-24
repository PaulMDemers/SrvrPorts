# Clang for native Node-API builds

From the matching SrvrOS checkout on x86-64 Linux, run
`make -j2 build/clang/clang++`. The guest binary is a single-translation-unit
Clang frontend with the LLVM x86 backend. Use `make -j2 node-cxx-image`
for a disk with the matching headers. The executable expects this layout.

```text
run /fat/bin/clang++ -o /fat/example.o -I/fat/include /fat/example.cc
```

Use `node-gyp rebuild` to drive both compilation and linking from a
package. [TinyCC](../tcc/PORT.md) links the resulting objects. See
[Node](../node/PORT.md#guest-c-addons-m9) for the integration test,
revisions, supported GYP expressions and runtime constraints.

## Inputs and replay

In addition to the Node and SDK build tools, install GNU g++-15 with its
static libstdc++, libgcc and libgcc_eh, GNU objcopy, curl, sha256sum and
dpkg-deb. The [recipe](build.mk) extracts four packages from the
[Debian LLVM 14 pool](https://deb.debian.org/debian/pool/main/l/llvm-toolchain-14/)
into `build/clang` without installing them on the host. The
[archive list](archives) pins filenames and SHA-256 sums for
libclang-14-dev, llvm-14-dev, libclang-common-14-dev and libc++-14-dev
at 14.0.6-12. To build offline, place those files in `build/clang` first.
Remove only that build directory to replay the compiler build from scratch.
Changing `CLANG_GXX` or archive versions requires rechecking the private
symbol list and ABI adapter.

The compiler and headers retain their upstream licenses. See the Debian
copyright files under `build/clang/usr/share/doc`, also staged in
`/fat/apps/sdk.app`, and the GCC runtime library notices in the host
toolchain. The Node-API headers come from the pinned Node tree.

## Implementation limits

* The host builds [a small C++ driver](main.cc) with the same GNU ABI as
  the static compiler archives. A partial link selects referenced sections.
  [Local symbols](private.symbols) avoid collisions with the SDK. The
  [symbol map](abi.map) directs ABI differences to a [private adapter](abi.c).
  The final link uses SrvrOS startup, zlib, the SDK and its linker script.
  The guest needs no Linux dynamic loader or compiler service.
* This process has one thread and runs one frontend action at a time.
  It uses the C locale, private lock counters and small allocation pools.
  Thread creation is disabled. Terminal capabilities, alternate signal
  stacks, dynamic unwinding and Polly optimizations are unavailable.
* The driver emits x86-64 PIC objects with C++17, -O1, hidden visibility,
  RTTI off and exceptions off by default. It accepts cc1 options between
  the output and source paths. It has no general driver, linker or
  cross-target support. The driver sends the completed object to the
  SDK as one unbuffered write to avoid repeated 1 KiB flushes on exFAT.
  The SDK directory contains libc++ 14 headers,
  selected compiler builtins, SrvrOS headers and public Node-API headers.
  [Math declarations](math.hpp) let libc++ parse its overload sets.
  They do not provide additional runtime functions. Use header-defined
  algorithms and containers whose generated imports the Node loader supports.

## Bootstrap compiler profiles

The [GCC 14 build](../gcc14/PORT.md) needs both C and C++17 and a separate
SDK. Run `clang++ -o output.o --profile flags.args source.cc` with one
complete cc1 argument per line, including a final newline. A profile
replaces the Node defaults and must include the target, language,
header paths and `-emit-obj`. Additional arguments follow the profile.
Use trusted profiles only.

For small groups of source files, `clang++ --batch jobs.list` reads one
`output.o flags.args source.cc` record per line. Use single spaces and paths
without whitespace. Every translation unit gets a new compiler instance.
A failed job stops the batch. Earlier objects remain on disk. The GCC port
uses groups of up to ten to amortize the cost of loading Clang from exFAT.
The SDK heap normally ends below the stack. If the break cannot grow,
a private sbrk wrapper uses a 1 GiB anonymous mapping for subsequent
compiler allocations. Large inputs need a kernel with growable page tracking.
