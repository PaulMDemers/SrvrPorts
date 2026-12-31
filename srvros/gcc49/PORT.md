# GCC 4.9.4 bootstrap compiler for x86-64 SrvrOS

The [GCC 4.2.4 port](../gcc/PORT.md) builds with TinyCC and provides
C++98. GCC 14 needs C++11. This intermediate compiler takes C++98 as
input for its own build and supports C++11 in the next build.

The guest fetches the [GNU release](https://gcc.gnu.org/pub/gcc/releases/gcc-4.9.4/)
as `gcc-4.9.4.tar.bz2` (90,097,606 bytes) and verifies it against the
[GNU SHA-512](https://gcc.gnu.org/pub/gcc/releases/gcc-4.9.4/sha512.sum)
pinned in [stage.py](stage.py) before extracting the [selection](live.files).
The selection includes the upstream licenses. No precompiled front ends,
target tables or installed C++ header tree are needed.

## Native build

Use the matching SrvrOS checkout and its `tools/selfhost/native/gcc-bootstrap.sh`
on a plain self-hosted UEFI image with a fresh exFAT workspace mounted at
`/out`. The OS script runs these steps in order.

1. Build the C-based GNU toolchain, including GCC 4.2.4, with TinyCC.
   [start.sh](start.sh) relinks the newly compiled front ends with a
   private demand-paged allocator for large generated inputs. The package
   installation and receipts stay intact.
2. [build.sh](build.sh) runs the native Python recipe and compiles the
   generators, backend, cc1 and cc1plus. [target.conf](target.conf) describes
   a single x86-64 ELF target derived from the GNU release Makefiles with
   SrvrOS headers, static linking, native TLS and one pipeline model.
   The compiler includes both C and C++ front ends. GNU as and ld come
   from the native Binutils 2.24 package.
3. [headers.py](headers.py) installs build-only GNU C++11 headers. GCC 4.9
   compiles the SDK runtime and the first [GCC 14.4](../gcc14/PORT.md).
   The guest removes transient object trees to leave space for the final
   bootstrap. Use the GCC 14 hosted SDK for applications.

The intermediate build is private to the bootstrap. It has no installed
driver, exception-enabled C++ library, cross targets or plugin support.
The final driver and hosted runtime are built separately by GCC 14.

## Checks

From the OS repository, use a host build of the SrvrOS unpacker and the
original GNU archive.

```sh
python3 -B ports/srvros/gcc49/test_host.py path/to/gcc-4.9.4.tar.bz2 path/to/unpack
tools/host-env.sh python3 -Bu tools/gcc_bootstrap_smoke.py --kvm path/to/srvros.img .local/from-c
```

The host test checks the archive, extraction list, option ordering, headers,
command profiles and link inputs. The VM test requires published revisions
and a new output directory. Look for `GCC42_BOOTSTRAP_READY`,
`GCC49_GENERATORS_OK`, `GCC49_BOOTSTRAP_READY` and `GCC_BOOTSTRAP_READY`
before the system build.
