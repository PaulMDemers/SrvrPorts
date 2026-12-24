# Berkeley Yacc guest build

The vendored public-domain Berkeley Yacc snapshot (20260126) is the same
one used by the host OS build. The staged sources retain LICENSE and
VERSION. The OS's `tools/prepare_byacc_port.py` checks main.c and adapts
output-error handling. The remaining C sources and defs.h are copied from
the vendor tree. Staging prepends the existing byacc_config.h to each C
file to give TinyCC the same configuration as the regular OS build.

From the OS root stage with `python3 ports/srvros/byacc/guest.py DEST`.
In the resulting guest directory run `sh build.sh`, then `./byacc -V`.
The recipe uses one partial link to fit the guest shell's argument limit.
The developer volume builder replaces `/build/sdk/bootstrap/workcc` with
`/devkit/sdk/bin/cc` and adds a `test.sh`. Byacc needs writable working
and temporary directories.

In SrvrOS under QEMU, `/devkit/sdk/byacc/test.sh` built and installed
Byacc. The guest reported `./byacc - 2.0 20260126` and `DEVKIT_BYACC_OK`.
The subsequent Awk build successfully generated the parser from
`awkgram.y`. Use the developer compiler's libc for this grammar. An
earlier build with the base allocator hit its 8192-block traversal limit
and failed during parser generation even though `byacc -V` succeeded.

To check the staged sources on a Linux host use the host CC and Awk test in
`sh ports/srvros/awk/test-guest-stage.sh`. Generated parsers require a
separate compilation step.

## Live source package

Run `srvrports install byacc` after bootstrapping the live package
manager. The [catalog](../portkit/PORT.md) checks the vendored files.
The build applies the same output-error changes as the offline recipe
and links the developer heap from the matched SrvrOS checkout. It
generates and runs a parser from `smoke.y` before installing
`/out/local/bin/byacc` and its license. Expect `BYACC_LIVE_OK`.
The [Awk recipe](../awk/PORT.md) also exercises a large grammar.
