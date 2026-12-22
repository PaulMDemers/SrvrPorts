# CPython 3.10.19 for the SrvrOS development disk

The [unmodified source release](https://www.python.org/ftp/python/3.10.19/Python-3.10.19.tar.xz)
is in `upstream/python3` with its LICENSE. The staging script checks SHA-256
`c8f4a596572201d81dd7df91f70e177e19a70f1d489968b54b5fbbf29a97c076`
recorded at download. No detached signature was verified.

The static build uses the shipped parser, generated headers and frozen
importlib tables. It builds the interpreter and a subset of builtin
modules with TinyCC. The port substitutes an x86-64 configuration for
configure, derives the compilation list from Makefile.pre.in and Modules/Setup
and generates the static module table from Modules/config.c.in. It omits
ttyname_r, which requires a sysconf key outside the SDK profile.
The interpreter calls the SDK's getrandom for hash initialization. Static
modules include math, select, fcntl, _posixsubprocess, _sha512 and _random.
The private hyperbolic functions use the existing exponential helpers.

Prepare with `python3 ports/srvros/python3/stage.py DEST`. The integrated
developer disk sets the compiler in the generated Makefile, stages the
updated libc, and provides the import prefix `/devkit/sdk/python3`.
From that directory in SrvrOS run the following commands.

```sh
/fat/bin/sh build.sh
./python3 -B -S smoke.py
```

The smoke script checks Python 3.10 semantics and writes and rereads a JSON
manifest. Cross-linking on the host exercises compilation only. Use trusted
scripts. The staged subset covers basic local scripting. Extension loading,
pip, complete standard-library coverage, native threading and non-ASCII
filenames remain outside this profile. Python source files for some optional
modules are present even if their dependencies are unavailable.

An offline UEFI guest built the interpreter with GNU Make and the development
compiler and printed `Python 3.10.19` and `CPYTHON_SMOKE_OK`. The same
interpreter configured the Meson C demo, launched compiler checks and
produced the Ninja manifest. The development disk remounted writable.
