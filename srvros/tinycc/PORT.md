# TinyCC 0.9.27 for SrvrOS

The optional developer disk includes a native static C compiler at
`/fat/bin/cc`. Use it with trusted sources and objects. TinyCC does not
isolate builds or validate hostile object files.

## Source and changes

The unmodified [release archive](https://download.savannah.gnu.org/releases/tinycc/tcc-0.9.27.tar.bz2)
is vendored in `upstream/tinycc`. SHA-256 at import was
`de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c`.
This checks byte identity on preparation. No detached signature was verified.
See the bundled LGPL-2.1 COPYING and the individual source notices.
The build needs Python with tarfile data filtering and host patch.

`prepare.py` extracts a verified copy into `build/ports/tinycc`.
`srvros.patch` disables the in-process runner, handles object short reads
and stream failures, and adjusts ELF image base, alignment, static calls,
global data references and local-exec TLS for SrvrOS. In particular, resolve
PLT32 calls directly and fill GOT entries before discarding relocation tables.
The linker supports the matched runtime's single zero-initialized TLS block.
The host partial link rejects initialized TLS. TinyCC supplies stddef,
stdbool, stdarg and va_list helpers. A local LP64 stdint header also maps
the SDK layout assertions to compile-time array bounds.

The file-only driver accepts `cc [-c|-r|-shared] [-nostdlib] [-mno-sse] [-Idir] [-Ldir] [-Dname[=value]] -o output input.c [more.c file.S file.o file.a -lname ...]`.
Use separate `-c` calls for each source or compile and link directly. The SDK
contains an already combined startup, libc, desktop runtime and widget object.
Every executable carries this code, including unused portions. Rebuild the disk
when changing the OS ABI. C++, dynamically linked executables, arbitrary host objects,
and full C standard conformance are outside this profile.

## Native shared libraries

`cc -shared -o add.so add.c` emits an x86-64 ET_DYN library with no
startup object, interpreter or implicit SDK libraries. The static
executable driver remains the default. Inspect the result
with `readelf -l -d -r` and use only modules compatible with the installed
runtime. The driver rejects combinations with `-c`, `-r` or `-static`.
The patch handles modules with an empty GOT relocation table and sets
the ELF entry and dynamic symbol header for library use.

With `-shared`, use explicit `.so` inputs after the sources to record
direct `DT_NEEDED` entries. For example, `cc -shared -o client.so client.c add.so`
lets the matched SrvrOS loader resolve function and data imports from
`add.so` in the same directory. Use a simple basename for the provider
or its ELF SONAME. The linker reads the provider's own symbol table
and leaves transitive dependencies to the runtime. This avoids implicit
host library searches. `-l` continues to select static archives.

An unbound import can still link. The loader requires a definition
in the dependency graph or an explicitly opened `RTLD_GLOBAL` library.
Use trusted inputs only. Dynamic TLS and host executable imports are
outside the module profile. The SrvrOS `docs/native-modules.md` guide
has the full restrictions and guest commands. Run `make test-native-modules`
for Linux x86-64 cross-link checks and `make smoke-portkit` with a fresh
guest-built SDK image to exercise both binding modes across a reboot.

## Header dependencies

Use `cc -c -MMD -MF hello.o.d -MQ hello.o -o hello.o hello.c` to emit a
make rule for a single object. Without `-MF`, the output suffix changes to
`.d`. Without a target option, the driver quotes the object name for make.
`-MQ` quotes a different target and `-MT` accepts a literal make target.
Use a single file and target per invocation. Output to stdout and dependency
options on a link command are unsupported.

The port exposes TinyCC's list of opened files through `tcc_get_dependency`.
It includes active, nested and macro-selected headers. `-MD` records all
of them. `-MMD` omits header paths beginning with the matched SDK's
`include/` directory. Names containing spaces, tabs, dollar signs and
hash signs are escaped. Avoid colons, backslashes and line breaks in paths.
The driver writes the dependency file through a temporary file before
publishing the object. If the object rename fails before taking effect,
the driver restores the previous dependency file or removes the new rule.
An I/O error reported after the rename leaves the new pair together.

## Live system and developer volume

The self-hosting system and its separate developer volume use archive
linking. `crt.o` supplies startup code and the linker extracts needed
members of indexed `libsrvrui.a` and `libc.a`. The developer compiler
uses a larger address range for compiler buffers. Its assembler includes
scalar x86-64 floating-point operations emitted by GCC, including mandatory
prefixes before REX. On Linux x86-64, `test_host.py` compares the instruction
bytes from `test_sse.s` against GNU as with objcopy.

## Guest bootstrap

`bootstrap/stage.py` copies the patched compiler and matched userspace sources
into the developer disk's `/fat/sdk/bootstrap` directory. It generates a
Makefile sized for SrvrOS sh and make. The bootstrap tree starts without
binaries or object files. The host-built compiler and headers seed the build.
The ordinary SDK runtime is for the seed's app builds only.

* `make runtime` assembles crt0, setjmp, the signal trampoline and `abi.S`.
  It compiles the C library, desktop support, SrvrUI and the TinyCC helpers.
  The driver's `-r` option combines short batches into relocatable objects,
  then links them into `runtime.o`. The C++ runtime is excluded.
* `make` builds the runtime and driver. It compiles libtcc as separate
  translation units to fit the guest heap, then links the
  new `cc` with `-nostdlib` and the explicit guest-built runtime. The
  rebuilt driver defaults to `/fat/sdk/bootstrap/runtime.o`.
* `export CC_PREFIX=/fat/sdk/bootstrap/` selects the rebuilt compiler in
  the Sketch project. To repeat the bootstrap, first copy the compiler to
  a separate directory, then set `CC_PREFIX` to that directory with a
  trailing slash. See the matched OS guide in `docs/native-cc.md`.

The staged source adaptations are specific to TinyCC 0.9.27 and x86-64.
They replace unsupported thread-local declarations with fields in one
zeroed page below the thread pointer. The assembler recognizes the
`.tbss` template in `abi.S`. The loader supplies the page per thread.
`compat.h` and `abi.S` also implement the used subset of compiler builtins,
atomics, wide multiplication and syscall register conventions. These are
internal library adaptations. They do not add general C11 TLS or atomic
support to TinyCC. Staging also counts the bytes in each generated font
table and declares its array length explicitly. This keeps TinyCC from
buffering a second copy of the initializer tokens on the limited guest
heap. The staging step rejects missing or ambiguous substitutions when a
library changes.

## Verification from the matched OS root

```sh
tools/host-env.sh make -j3 all dev-image test-native-cc
tools/host-env.sh make smoke-native-cc
tools/host-env.sh make smoke-native-bootstrap
```

The host check uses the same driver and headers for a cross-link and checks
ELF layout, dependency generation, file aliases and rejected inputs.
The Q35 test uses a disposable exFAT copy,
checks errno and compile/link failures, builds the Hello example with guest
make, validates the bundle, reads a resource, checks filesystem consistency
and inspects the desktop frame. See `build/review/native-cc` for guest logs.
The bootstrap check builds two compiler and runtime generations, compares
them and exercises the second through the Sketch build and desktop test.
See `build/review/native-bootstrap` for the disposable disk and outputs.

The kernel developer disk also uses `-mno-sse` on each freestanding
translation unit. This exposes TinyCC's existing x86-64 switch to suppress
SSE argument saves before the kernel enables the FPU. See the matched
SrvrOS guide in `docs/native-kernel.md` for the Q35-specific linker, source
adaptations and `make smoke-native-kernel` boot test.

For guest-built TinyCC, the ELF writer now places section buffers of
64 KiB and larger in anonymous mappings. Geometric growth otherwise
exhausts the contiguous heap when compiling the kernel's xHCI source.
The buffers are copied on growth and unmapped on replacement or compiler
cleanup. This path is selected by the guest driver's `__srvros__` define.


## Static archives in the self-hosting image

The compiler supports direct .a inputs and searches explicit -L directories
in order, followed by the SDK lib directory, for libNAME.a. Place -lNAME
after its users. The linker resolves undefined symbols using the GNU archive
index. It follows short reads, rejects truncated indexes and checks that
selected members actually define the requested symbol. Use trusted inputs.

After the seed bootstrap, the guest builds individual members of libc.a
and libsrvrui.a, indexes them with the native ar and ranlib, and links a
new workcc. The live cc uses /fat/sdk/lib and the build copy uses
/build/sdk/lib. The as and ld names select TinyCC's x86-64 assembler and
freestanding static linker. Use explicit -o paths. An ld invocation must
supply the startup object and libraries. General linker scripts,
dynamic executable linking and full GNU as/ld compatibility are outside this profile.

The optional development disk compiles libtcc with SRVROS_BIG_HEAP. This
keeps large compiler buffers in anonymous mappings, leaving the bounded
program break available for smaller objects. Its driver places executables
at 16 MiB, selecting the loader's existing high-stack layout.
