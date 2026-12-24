# Ninja 1.7.2 for SrvrOS

This port builds the upstream Ninja C++ executable, including its manifest
parser, dependency log and POSIX subprocess backend. Version 1.7.2 supports
the C++98 front end in the SrvrOS GCC 4.2.4 toolchain. The SDK also offers
Samurai as the separate `samu` command.

## Source and build

The [v1.7.2 release archive](https://codeload.github.com/ninja-build/ninja/tar.gz/refs/tags/v1.7.2)
is stored unmodified in `ports/upstream/ninja`. The staging script checks
SHA-256 `2edda0a5421ace3cf428309211270772dd35a91af60c96f93f90df6bc41b16d9`
and extracts the Unix source units from the release's configure.py list.
The archive supplies the generated lexer and depfile parser. Neither Python
nor re2c is needed during guest compilation. The staged directory includes
COPYING and the original source notices. Ninja is Apache-2.0 licensed.
The bundled getopt files carry Gregory Pietsch's public-domain notice.

Run `python3 ports/srvros/ninja/stage.py DEST` from the SrvrOS checkout for
standalone source staging. This applies `srvros.patch` and writes a
`build.sh` that compiles each translation unit and uses three partial links
to stay within shell command limits. Changes are confined to the staged
copy and identified in the affected files.

For a developer volume include `--tools ninja`. After building the
developer `cc`, GCC and uClibc++, run in the guest

```sh
cd /devkit/sdk/ninja
/fat/bin/sh build.sh
/fat/bin/sh smoke.sh
```

The volume's `test.sh` also installs `/devkit/sdk/bin/ninja`. The smoke
test lists targets, compiles and links a two-step C project with the
developer compiler, reruns it, cleans the outputs and rebuilds. Look for
`1.7.2`, `NINJA_HELLO_OK` and `NINJA_BUILD_OK`.

## Live source package

Run `srvrports install ninja` after the live package bootstrap. Start
with a fresh `/build` volume so there is space for Python, GCC and
[uClibc++](../uclibcxx/PORT.md#live-source-package). The live recipe
uses those fresh builds and the onboard `/fat/bin/cc`. It runs the
same clean and incremental project test before printing `NINJA_LIVE_OK`.
The resulting executable is `/out/local/bin/ninja`. Check the installed
files with `srvrports check ninja`. The uClibc++ guide also covers the
host source and build command comparison for these recipes.

## Adaptations and limits

* The SDK build uses uClibc++ with exceptions and RTTI disabled. The patch
  uses an ordered string map, reports map size in metrics, and obtains a
  stable string pointer before retaining a borrowed path. It uses supported
  string append overloads and adds the missing ctype declaration.
* Ninja uses its bundled long-option parser under private names. C linkage
  is specified for SDK poll, spawn, ioctl and wait interfaces. Commands
  run via `/fat/bin/sh -c` and the launcher uses `ppoll`. The default is
  one job to conserve guest process slots. `-j` overrides it. Load-average
  throttling has no effect because the SDK has no getloadavg. The Python
  browser tool is disabled.
* This release compares **whole-second file timestamps**. Editing an input
  within the output's timestamp interval can go undetected. After such
  changes use `./ninja -t clean` before rebuilding. Use simple shell
  commands within the guest shell's command and argument limits.
* Successful stat calls on files with unknown modification time return a
  timestamp of 1 to Ninja. Zero means absent to this version of Ninja.
  Jobs outside the console pool receive an EOF pipe for standard input.
  This keeps the port compatible with older kernels that lack /dev/null.

Run `python3 ports/srvros/ninja/test_host.py` on Linux for a serial build
with system C/C++ compilers and the host standard library. It exercises the
manifest, no-op build, clean, timestamp-based rebuild and propagation of a
compiler error. It does not run target binaries. The separate guest smoke
test uses the target SDK, static uClibc++ archive and native process APIs.

In an offline UEFI VM, guest GCC compiled the 21 C++ units and getopt.c.
The first smoke test found a zero timestamp on the 116-byte hello.c.
After recompiling disk_interface.cc and subprocess-posix.cc and
relinking with the existing guest objects, Ninja built and ran hello,
reported no work on the next run, cleaned two files and rebuilt hello.
The command sequence ended with DEVKIT_NINJA_OK and a clean guest fsck.

On December 22 a fresh developer volume passed the same sequence
in one offline boot. The guest built GCC and uClibc++ first, compiled
Ninja from source, and printed `NINJA_HELLO_OK` both before and after
cleaning. The intervening unchanged build reported `ninja: no work to do.`.
