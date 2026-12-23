# GNU M4 1.4.6 for SrvrOS

The [GNU distribution](https://ftp.gnu.org/gnu/m4/m4-1.4.6.tar.gz) is stored
unmodified under `upstream/m4/` with its GPLv2 license text. `stage.py`
checks SHA-256
`130402a5751721771a3f3d5a71189ae744df9deb3f9988e15087c8b16a135310`
before selecting the macro processor and bundled GNU regex, getopt and
obstack. This release keeps the required gnulib subset small.

The port namespaces getopt and regex symbols and supplies SDK diagnostics,
allocation, formatted output and descriptor helpers in `srvros.c`.
`srvros.patch` adds the explicit `--gnu` switch used by Bison and retains
the source location of deferred `m4wrap` input for Autoconf tracing.
The port targets byte-oriented input in the C locale. It has no message
catalogs. Temporary regex allocations can persist until process exit.
Use trusted macro sources since they can run shell commands.

From the SrvrOS root run

```sh
python3 ports/srvros/m4/stage.py build/ports/m4
python3 ports/srvros/bison/test_host.py build/kboot/cc
```

The shared host test covers expansion, regular expressions, missing files,
the Autoconf wrapup trace and use by flex and Bison. It also links guest
ELFs with TinyCC. The native build uses the bootstrap workcc, or the
development disk's substituted `/devkit/sdk/bin/cc`. In the staged
guest directory run

```sh
/fat/bin/sh build.sh
./m4 --gnu smoke.m4
```

Expect `M4_SMOKE_OK` and `ab-cd` on separate lines. The other generator
ports expect the binary in `/devkit/sdk/m4/m4`.

## Live source build

Extract the verified release into an empty `m4` directory, stripping the
archive's top-level directory. From that release root on the live system run

```sh
/fat/bin/sh /out/ports/srvros/m4/live.sh /out/ports/srvros/m4
```

The script copies the selected library sources into `src`, applies the
same patch as host staging, and passes `/fat/bin/cc` to the shared
`build.sh`. It compares the complete macro processor output with the
expected two lines and leaves the executable at `src/m4`. The upstream
`m4/` subdirectory holds macros. Keep the release tree beside the flex
release while building its scanner.

The GNU regex adaptation gives an empty DFA node set capacity for one
element. The SDK returns NULL from malloc(0), which otherwise causes a
false memory exhaustion diagnostic. The Bison path extraction pattern
in smoke.m4 reproduced the failure with a wrapped host allocator and
passed after the fix. The SrvrOS development disk run `gen2/test2`
printed `M4_SMOKE_OK`, `ab-cd` and `DEVKIT_M4_OK`. Bison generated and
compiled its smoke parser in the same guest without regex diagnostics.
