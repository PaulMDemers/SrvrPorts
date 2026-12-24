# One True Awk for SrvrOS

Upstream: https://github.com/onetrueawk/awk, commit
`5739fd79bcfc75ba7526773d0cf634521f8aca3c`; see upstream `LICENSE`.
This port prepares copies of the source; it does not modify the submodule.

From the OS root, run `python3 ports/srvros/awk/prepare.py ports/upstream/awk build/ports/awk-srvros`.
The script requires host Python 3, Git, Bison and a native C compiler; `BISON`
and `HOSTCC` can select the tools. It checks the upstream pin and tracked inputs,
then runs Bison and the host-built `maketab` in the output directory. Compile
`awkgram.tab.c`, `b.c`, `main.c`, `parse.c`, `proctab.c`, `tran.c`, `lib.c`,
`run.c`, and `lex.c` from that directory together with
`ports/srvros/awk/compat.c`, force-include `ports/srvros/awk/config.h`, and link
the SrvrOS libc (which includes math functions). `ports/srvros/awk/build.mk`
integrates this into the OS build; `make test-awk-port` runs the host checks.
Generated sources are target inputs; the host-built `maketab` is never a target
object. Neither belongs in upstream. `manifest.json` records the upstream commit,
input and prepared text SHA-256 hashes, and tool versions and command arguments.
The binary `maketab` is excluded from reproducibility comparisons.

The intended initial profile is the C locale: case conversion is bytewise ASCII,
not locale-aware Unicode conversion. Upstream's own UTF-8 byte handling remains
in place where applicable; this is not a full UTF-8 locale implementation. The
local deterministic 31-bit generator supports repeatable `srand`/`rand`, but its
sequence is not the upstream platform's `random()` sequence and is not suitable
for security. A local `wctomb` adapter uses `wcrtomb`; the multibyte conversion
path is disabled by the C-locale profile. SrvrOS does not provide SIGFPE delivery,
so upstream's floating-point signal handler is omitted. Other process, filesystem,
and stdio behavior is bounded by the SrvrOS runtime; full POSIX behavior is not claimed.

`sh ports/srvros/awk/test-host.sh` compares two fresh preparation manifests,
checks modified-input refusal in a temporary clone, and runs a native smoke build;
it does not establish target compatibility or full upstream regression coverage.


## Native build

`python3 ports/srvros/awk/guest.py DEST` stages the same pinned source
adaptations as the regular port without invoking a host parser generator
or compiler. Stage byacc in a sibling directory named `byacc` and build it
first. Run `sh build.sh` in the guest Awk directory. The script generates
awkgram.tab.c and awkgram.tab.h using the guest Berkeley Yacc, compiles
maketab, generates proctab.c, then compiles the interpreter.
The grammar produces the same 44 shift/reduce and 85 reduce/reduce
conflicts with Berkeley Yacc and Bison. This profile supplies a TinyCC
signbit fallback for double values and the same C locale as the host port.

Run `sh ports/srvros/awk/test-guest-stage.sh` on Linux to test the staged
parser generation and Awk with the host C compiler, and
`./awk 'BEGIN {print 6*7}'` from the guest build directory to check native execution.
The result should be 42.

The developer volume selection `DEVKIT_TOOLS=awk` includes Berkeley Yacc.
Build the developer compiler first to get the allocator needed by Byacc
for this grammar. In SrvrOS under QEMU, the Byacc and Awk guest tests
ran in order. Parser generation reported the expected conflicts, then
the resulting Awk printed `42` and the script reported `DEVKIT_AWK_OK`.

## Live source package

Run `srvrports install awk` on a live checkout with the pinned
`upstream/awk` submodule present. The [catalog](../portkit/PORT.md)
checks the source and license files and builds Byacc first. The guest
applies the C locale and signal adaptations in `srvros.patch`,
generates the parser and procedure table locally, and tests record
counting, arithmetic and case conversion. The interpreter links the
portkit development allocator so that GCC's option generators can hold
their arrays for all 553 input records. Expect `AWK_LIVE_OK`.
After reboot, `/out/local/bin/awk 'BEGIN {print 6*7}'` should print 42.
