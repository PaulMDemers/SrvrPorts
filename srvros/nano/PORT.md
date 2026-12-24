# GNU nano 8.4 for SrvrOS

The [GNU release archive](https://ftp.gnu.org/gnu/nano/nano-8.4.tar.xz)
in `upstream/nano/` is unmodified. `stage.py` verifies SHA-256
`5ad29222bbd55624d87ea677928b3106a743114d6c6f9b41f36c97be2a8e628d`
before extracting the tiny configuration and copying COPYING (GPLv3+).

The port uses the upstream buffers, commands, prompts, search, raw escape
decoder and file handling. `terminal.c` implements nano's subset of curses
with an ANSI alternate screen, styled cell updates, polling and raw termios.
`srvros.patch` enables that input path, refreshes the editing cursor and
uses `mkstemp`. `srvros.c` handles long options, directory names, string
searches and line-relative regex offsets on this SDK.

Use an interactive SrvrOS Terminal. Run `nano hello.c`, type text, use
Ctrl-O then Enter to save, and Ctrl-X to leave. `nano -t hello.c` saves
on exit. This is a single-buffer, byte-oriented build for ASCII sources,
without UTF-8 cursor handling, syntax highlighting, mouse, full help, undo
or live resize. Restart nano after changing terminal size. Terminal flags
for software flow control and extended input are absent on this SDK.

## Live package

Use the matching self-hosted image with `srvrports` on PATH. The package
uses the checked-in release archive and requires no network connection.

```sh
srvrports verify nano
srvrports install nano
srvrports check nano
/out/local/bin/nano --version
```

The live recipe runs the tiny build with the system compiler and tests
the resulting editor in a PTY before installation. Expect `NANO_PTY_OK`
and `NANO_LIVE_OK`. It installs `/out/local/bin/nano` and the GPL text at
`/out/local/licenses/nano`. The build accepts either the full release or
the 15 files listed in `live.files`.

To repeat the PTY test after reboot, remount the writable volume at
`/out` and run the following in the guest shell. The test starts
`./nano`, so the current directory must contain the installed program.
It creates and removes a temporary file in that directory.

```sh
cc -o /build/nano-pty /out/ports/srvros/nano/ptycheck.c
cd /out/local/bin
/build/nano-pty
cd /build
```

Expect `NANO_PTY_OK`. For the Linux live check, provide a host build
of the matched OS `unpack` and optionally a mapped SrvrOS cross compiler
with an absolute SDK path.

```sh
python3 -B ports/srvros/nano/test_live.py build/foundation/unpack/unpack build/kboot/cc
```

The test compares the patched sources with the developer profile, then
saves and reopens a file with a copy of the editor in a separate bin
directory. Expect `NANO_LIVE_HOST_OK` and, when cross-linking the editor
and guest PTY probe, `NANO_LIVE_CROSS_OK`.

## Checks

From the OS root after building the SDK, run

```sh
python3 ports/srvros/nano/test_host.py build/kboot/cc
python3 ports/srvros/nano/stage.py build/ports/nano
```

The fixture checks the guest ELF links and exercises a host build through
a PTY, including cursor movement, saving, reopening, terminal restoration
and refusal without a terminal. The development baseline is SrvrOS
ed685b4dd9d28e80218e28a98715251a8b56b89a and SrvrPorts
d1868d11259b5c72c0c93de617ab3ff37a00906a with self-hosting changes.

From the staged guest directory, run

```sh
/fat/bin/sh build.sh
./nano --version
/build/sdk/bootstrap/workcc -o ptycheck ptycheck.c
./ptycheck
```

Expect GNU nano 8.4 and NANO_PTY_OK. The test launches nano under a new
SrvrOS PTY, sends three characters followed by Ctrl-X, and verifies the
temporary file before unlinking it. This is separate from a desktop or
physical keyboard trial.

The integrated SrvrOS guest passed the PTY smoke test. The native
`ptycheck` reported `NANO_PTY_OK` after verifying the saved file contents.
