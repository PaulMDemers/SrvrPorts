# uClibc++ 0.2.5 for SrvrOS

The [upstream tarball](https://cxx.uclibc.org/src/uClibc++-0.2.5.tar.xz)
is stored unmodified under `upstream/uclibcxx/`. The stage checks SHA-256
`596fb9ed7295564ce4c70ae6076a18f92e72f70310d70c98520bbca85c77895a`.
See the license notices in each file. Most are LGPL 2.1 or later.
Some files specify LGPL 2.1 only, and others use GPLv2 or later,
including istream and abi/abi.cpp. Some headers carry additional exceptions.
GPL-2 and LGPL-2.1 texts are copied from Debian's common-licenses.

From the SrvrOS root run
`python3 ports/srvros/uclibcxx/stage.py build/ports/uclibcxx`.
The narrow-character static configuration instantiates templates from
headers. The selected source units provide allocation operators, stream
initialization, char traits, error handling and the pure virtual handler.
`srvros.patch` follows the SDK's C declarations in cstdio, ctime and cmath
and allows vector range insertion for elements without default constructors.
The map and set key accessors take and return const references. This avoids
copying stored values during lookup, which tripped a CMake assertion when
searching for a target after its link information was populated. Rebuild
all C++ translation units together when updating these headers, since
the accessor function pointer type has changed.

After building GCC on the development disk, run these commands from
`/devkit/sdk/uclibcxx`

```sh
/fat/bin/sh build.sh
/fat/bin/sh smoke.sh
```

The test uses string, vector, list, deque, map, set, sort, string streams,
file input and standard output. Expect `UCLIBCXX_SMOKE_42`.
To compile another program with the static archive use

```sh
/devkit/sdk/bin/g++ -nostdinc++ -nostdlib++ -I/devkit/sdk/uclibcxx/include -fno-threadsafe-statics -o app app.cpp /devkit/sdk/uclibcxx/libuclibcxx.a
```

Keep this library separate from the GCC port's default C++ support object
and headers. Use single-threaded C++98 without exceptions or RTTI. The
current configuration omits wchar streams, complex and valarray, doesn't
provide all C library imports, and does not implement a complete libstdc++
ABI. The static archive is specific to the SrvrOS toolchain.

## Live source package

After the SrvrOS `tools/portkit/build.sh` bootstrap, use
`srvrports install uclibcxx` in a fresh live session. GCC brings in
Python, which generates the same compile commands as the development
disk. The recipe uses this build's compiler and the onboard archiver.
It compiles and runs the stream and container test before reporting
`UCLIBCXX_LIVE_OK`. The package installs the archive, 56 headers and
both license texts. To build a C++98 program using that installation
with `/out/local/bin` on PATH, run

```sh
g++ -nostdinc++ -nostdlib++ -I/out/local/include/uclibcxx -fno-threadsafe-statics -o app app.cpp /out/local/lib/libuclibcxx.a
```

On the host, `python3 ports/srvros/uclibcxx/generate_live.py` verifies
the release lists and product manifests for uClibc++, Ninja and CMake.
Use `--write` to regenerate them after changing the development selection.
Run `python3 ports/srvros/uclibcxx/test_live.py PATH_TO_UNPACK` with a
Linux build of the SrvrOS unpacker to compare live extraction, patching,
headers and build commands against the development stages. The optional
`--patch PATH` selects a Linux-hosted SrvrOS patch program.

## Development disk checks

Host checks used the adapted GCC 4.2.4 frontend and TinyCC assembler, with
a host-linked run and separate links against a rebuilt SrvrOS runtime.
The CMake 2.8.12.2 bootstrap stream probe and its 13 standard header
checks also compiled. In the SrvrOS development disk run `cpp2/test1`,
the native GCC toolchain built the library and smoke program. The guest
printed `UCLIBCXX_SMOKE_42` and `DEVKIT_UCLIBCXX_OK`. This check covered
the counted-string, exact-capacity and vector insertion cases too.

The library also defines storage for string::npos and ios_base open
modes so that taking their addresses works with GCC's -fno-weak profile.

From the SrvrOS root repeat the Linux host check with
`python3 ports/srvros/uclibcxx/test_host.py ports/upstream/cmake/cmake-2.8.12.2.tar.gz`.
It uses a C driver with C++ support and avoids linking host libstdc++.
The host regressions check that `map::find()` copies no mapped objects and
that `istream::get()` sets both `eofbit` and `failbit` when it extracts no
character at end of file. CMake's
`file(STRINGS)` uses stream truth to terminate its compiler ID scan.
Recompile consumers that instantiate the affected header.
The counted-string tests cover embedded NUL and high bytes. Additional
checks cover assignment from a string's own `c_str()` and a subrange of
it. Resizing first had overwritten CMake cache values on reassignment.
The SDK
retains a terminator for data() and c_str() on exact-capacity strings.
The guest's GCC 4.2.4 uses -fno-weak. Leave this flag off when running
the host test with current GCC, which otherwise emits references to
exception symbols absent from the no-exceptions profile.

On December 22, a fresh source-only developer volume built the archive
with the guest's newly compiled GCC 4.2.4 and passed `UCLIBCXX_SMOKE_42`.
The same session used this archive to build Ninja and run its clean and
incremental build checks. It also built CMake and passed the compiler
identification, configuration, generation and demo project tests.
