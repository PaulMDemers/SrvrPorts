# zlib 1.3.2 static library

Use the matched [upstream zlib](../../upstream/zlib) submodule and its
LICENSE. The [package catalog](../portkit/catalog.h) lists SHA-256
digests for every input copied into the live build. The source is
unmodified. The recipe enables unistd.h, compiles three groups of
objects with TinyCC and runs the release's example program. The
installed headers are `zconf.h` and `zlib.h` under `/out/local/include`.
Link with `/out/local/lib/libz.a` after the consuming objects.
The example test does not exercise every configuration or extension.
