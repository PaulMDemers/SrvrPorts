# minigzip 1.3.2

This small compression example comes from the matched zlib
[submodule](../../upstream/zlib/test/minigzip.c) under the zlib license.
The [catalog](../portkit/catalog.h) pins the source and license digests.
Use `srvrports install minigzip` to build the [static zlib library](../zlib/PORT.md)
and compile the example with the live C compiler. Its smoke test checks
a round trip on standard input and output. Use explicit redirection for
file conversion. The example can remove an input file in filename mode.
