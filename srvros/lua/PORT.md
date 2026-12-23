# Lua native build

## Live package

The live package uses the bundled Lua 5.4.8 source at
`6e22fedb74cf0c9b6656e9fce8b7331db847c605`. Initialize `upstream/lua` in
the ports checkout before building. The package catalog checks SHA-256
for each input. From a bootstrapped SrvrOS shell run

```sh
srvrports verify lua
srvrports install lua
srvrports check lua
/out/local/bin/lua -E -e 'print(6*7)'
cc -I/out/local/include -o /build/test-lua /out/ports/srvros/lua/embed.c -L/out/local/lib -llua
/build/test-lua
```

The first install builds upstream `onelua.c` as `liblua.a`, links the
upstream CLI and exercises a pure Lua module, protected errors, tables
and the C embedding API. Expect `LUA_SCRIPT_OK`, `LUA_EMBED_OK` and
`LUA_LIVE_OK`. The last two programs above print `42` and `LUA_EMBED_OK`.
The install includes the four public C headers and the MIT license
from `lua.h` under `/out/local/licenses/lua`.

The CLI uses standard input without a line editor. Pure Lua modules
are searched under `/out/local/share/lua/5.4`, `/fat`,
`/fat/lib/lua/5.4` and the current directory. Only run trusted scripts
and use trusted module directories. Native shared modules are disabled.
Temporary names use `/build`.

On Linux run `sh ports/srvros/lua/test-live.sh build/ports/tinycc/host-cc`
from the OS checkout. Omit the compiler argument for the host test only.
Expect `LUA_LIVE_HOST_OK` and, with the SDK, `LUA_LIVE_CROSS_LINK_OK`.

## Developer volume

`guest.py` uses the matched OS Lua core preparation script and shell
driver with Lua 5.4.8 at `6e22fedb74cf0c9b6656e9fce8b7331db847c605`.
See the MIT license in lua.h. SrvrOS provides its own linenoise.c adapter
and uses the header and license from linenoise at
`dc83cc373ac2058030eb3cf5e404959a26fef112`. The staged configuration
includes the existing POSIX settings plus a TinyCC fallback for
HUGE_VAL. The driver loads pure Lua modules from the configured /fat
paths, with no native shared modules.

From the OS root, stage with `python3 ports/srvros/lua/guest.py DEST`.
Inside the guest change to DEST and run `sh build.sh` then
`./lua -e 'print(_VERSION,6*7)'`. The script groups compilation into
six-source partial links using `/build/sdk/bootstrap/workcc` and emits
`./lua`. The check should print Lua 5.4 and 42.

The developer volume recipe uses `/devkit/sdk/bin/cc`. In SrvrOS under
QEMU, `/devkit/sdk/lua/test.sh` compiled and installed Lua and invoked
`./lua -e 'print(6*7)'`. This printed `42` followed by `DEVKIT_LUA_OK`.
That check exercises the command-line interpreter only.

Run `sh ports/srvros/lua/test-guest-stage.sh` on a Linux host for a
focused interpreter test. This uses upstream linenoise on Linux. It does
not exercise the SrvrOS terminal adapter or the full Lua test suite.
