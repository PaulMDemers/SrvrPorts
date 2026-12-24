# CMake 2.8.12.2 bootstrap for SrvrOS

The [Kitware source archive](https://cmake.org/files/v2.8/cmake-2.8.12.2.tar.gz)
in `upstream/cmake/` is unmodified. Its SHA-256 is
`8c6574e9afabcb9fc66f463bb1f2f051958d86c85c37fccf067eb1a44a120e5e`.
See Copyright.txt and Source/kwsys/Copyright.txt for the BSD-style
licenses. This release's C++98 bootstrap includes the Unix Makefiles
generator and can compile against the narrow-stream uClibc++ port.

From the SrvrOS root run

```sh
python3 ports/srvros/cmake/stage.py build/ports/cmake
python3 ports/srvros/cmake/probe.py ports/upstream/cmake/cmake-2.8.12.2.tar.gz build/ports/cmake-probe
```

The stage verifies the release and reads the Unix source lists from its
bootstrap script. It extracts the 85 translation units, included command
implementations, transitive headers and Modules, then renders KWSys
templates with the SDK settings. `cmConfigure.h` selects bootstrap mode,
sets the module search path and supplies constants for this SDK.
`srvros.patch` uses sys/select.h, gives imported C declarations C linkage
and omits the unavailable SA_NOCLDSTOP flag. KWSys installs its ordinary
SIGCHLD handler to notify the parent process via a pipe. SrvrOS accepts
SA_SIGINFO only for SIGUSR1. Generated Unix makefiles
set `SHELL = /fat/bin/sh` because their SHELL assignment overrides GNU
Make's compiled default. This applies to compiler checks and the final
project makefiles. Regenerate any trees configured with the earlier
`/bin/sh` assignment.

The compiler identification module passes `-c -o CompilerId.o` when
probing `/devkit/sdk/bin/cc`. The SDK requires an explicit output path.
CMake reads the compiler identifier from the resulting object, then
performs its normal test of compiling and linking a small C program.
The platform template tests __srvros__ before inherited Linux macros.
The TinyCC module uses the SDK linker's `.o` suffix in place of
Generic's default `.obj`. The smoke script passes a typed cache entry
`-DCMAKE_C_COMPILER:FILEPATH=/devkit/sdk/bin/cc` so that CMake knows
the path's type before the first compiler check.

The optional probe extracts
the upstream C++ stream test and the 13 relevant headers as small test
cases. Run its `check.sh` through `/fat/bin/sh` after compiling uClibc++.

## Guest build and test

Use the development disk's GCC 4.2.4 port, TinyCC assembler with the
scalar SSE and movaps changes, and a freshly built uClibc++ archive
including addressable string and stream constants and the
`istream::get()` end-of-file fix needed by `file(STRINGS)`. Rebuild
all objects after updating the uClibc++ map and set headers. Their new
key accessors avoid copying targets while looking up build rules.
Reserve approximately 32 MiB for the staged tree, intermediate objects
and executable.

```sh
cd /devkit/sdk/uclibcxx
/fat/bin/sh build.sh
/fat/bin/sh smoke.sh
cd /devkit/sdk/cmake
/fat/bin/sh build.sh
/fat/bin/sh smoke.sh
```

Expect `CMAKE_SCRIPT_OK 2.8.12.2` from script mode, followed by
`CMAKE_SMOKE_OK` from a C executable configured for the Generic platform
and built by `/fat/bin/gmake`. Keep Modules beside the executable or
set CMAKE_ROOT to the directory containing it. Use a fresh output
directory for a clean compiler check.

The bootstrap program omits features of a full second-stage build,
including `--build`, built-in documentation, CTest and CPack. Use gmake
directly on generated makefiles. This is a single-threaded static build
without C++ exceptions, RTTI or thread-safe local static initialization.
The intended scope is simple C projects compatible with CMake 2.8 syntax
and the SDK's compiler flags. Use trusted local sources.

## Live source package

Run `srvrports install cmake` after the live package bootstrap, with
space in a fresh `/build` for Python, GCC and [uClibc++](../uclibcxx/PORT.md#live-source-package).
The guest runs `stage.py --live` with the dependency interpreter.
It renders KWSys headers from upstream templates, reads the release's
bootstrap lists, and writes the native build commands. The recipe
links with the development heap object and releases partial objects
after linking. Expect `CMAKE_SCRIPT_OK 2.8.12.2`, `CMAKE_SMOKE_OK` and
`CMAKE_LIVE_OK` before installation.

The installed program finds modules under `/out/local/share/cmake-2.8`.
Only the empty Visual Studio Fortran fixture is omitted from Modules.
Use the live TinyCC path when configuring a C project. From a new build
directory beside the source directory `demo`, run

```sh
/out/local/bin/cmake -DCMAKE_SYSTEM_NAME=Generic -DCMAKE_C_COMPILER:FILEPATH=/fat/bin/cc -DCMAKE_MAKE_PROGRAM=/fat/bin/gmake ../demo
/fat/bin/gmake
```

Use `srvrports check cmake` to check installed files and dependencies.
The uClibc++ guide lists the host manifest and preparation checks.

## Validation

Host probes compiled the bootstrap source lists with a Linux-hosted build
of the adapted GCC 4.2.4 frontend and assembled and linked a 4.4 MiB
SrvrOS ELF using the TinyCC port, uClibc++ and a rebuilt SDK runtime.
Separate preprocessing checks covered all 85 staged translation units.
The baseline was SrvrOS ed685b4dd9d28e80218e28a98715251a8b56b89a and
SrvrPorts d1868d11259b5c72c0c93de617ab3ff37a00906a with local self-hosting
changes.

In a separate UEFI guest diagnostic, the native SDK rebuilt TinyCC and
linked CMake using cross-compiled objects and a uClibc++ archive. Script
mode printed `CMAKE_SCRIPT_OK 2.8.12.2`. The compiler ID and working
compiler checks passed, CMake determined the compiler ABI and generated
Unix Makefiles, and GNU Make built the demo with the guest compiler.
Running the resulting executable printed `CMAKE_SMOKE_OK`. The guest
returned status zero and reported zero filesystem errors and leaks.
This diagnostic covered the runtime only.

On December 22 a separate source-only volume passed the complete
in-guest bootstrap. In a single offline UEFI session SrvrOS built GCC,
G++, uClibc++ and Ninja, compiled all 85 CMake translation units and
linked a 3,465,320-byte `cmake`. It printed `CMAKE_SCRIPT_OK 2.8.12.2`,
identified TinyCC, detected the compiler ABI and generated Unix Makefiles.
GNU Make built the executable, which printed `CMAKE_SMOKE_OK`.
The installed CMake repeated the script test after reboot. The guest
reported zero filesystem errors and leaks on both boots.

From the matching SrvrOS checkout, use a fresh evidence directory and an
archive-capable self-hosting image to repeat the test.

```sh
tools/host-env.sh make smoke-devkit SELFHOST_KVM=1 \
  SELFHOST_USB_IMG=build/review/phase-stable/srvros.img \
  DEVKIT_TOOLS="ninja cmake" DEVKIT_EVIDENCE=build/review/cmake-repeat
```
