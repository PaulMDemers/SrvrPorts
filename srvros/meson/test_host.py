"""Exercise the staged Meson C backend and incremental builds on the host."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
samu = Path(sys.argv[1]).resolve()

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    env = dict(os.environ, CC=str(root / "sdkcc"), AR="ar", NINJA=str(samu),
               CFLAGS="", CPPFLAGS="", LDFLAGS="")

    def run(*args, capture=False):
        return subprocess.run(args, cwd=root, env=env, text=True, timeout=90,
                              capture_output=capture, check=True).stdout

    run(sys.executable, HERE / "stage.py", root)
    cc = Path(env["CC"])
    cc.write_text("""#!/bin/sh
if [ "$1" = --version ]; then
    echo 'SrvrOS cc (TinyCC 0.9.27) x86_64-srvros'
    exit 0
fi
for arg in "$@"; do
    case "$arg" in
        -o|-c|-I*|-D*|-L*|-l*|-MMD|-MQ|-MF) ;;
        -*) echo "Unsupported cc flag $arg" >&2; exit 2 ;;
    esac
done
exec cc "$@"
""")
    cc.chmod(0o755)
    run(sys.executable, "-B", "-S", "meson.py", "setup", "demo", "out")
    run(samu, "-C", "out")
    assert run("./out/hello", capture=True) == "MESON_SMOKE_OK\n"
    main = root / "out/hello@exe/main.c.o"
    stamp = main.stat().st_mtime_ns
    obj = root / "out/hello@exe/message.c.o"
    original = obj.stat().st_mtime_ns
    run(samu, "-C", "out")
    assert (main.stat().st_mtime_ns, obj.stat().st_mtime_ns) == (stamp, original)
    header = root / "demo/message.h"
    header.write_text(header.read_text().replace("SMOKE", "HEADER"))
    run(samu, "-C", "out")
    assert main.stat().st_mtime_ns == stamp
    assert run("./out/hello", capture=True) == "MESON_HEADER_OK\n"
    message = root / "demo/message.c"
    message.write_text(message.read_text().replace("MESSAGE", '"MESON_REBUILD_OK"'))
    run(samu, "-C", "out")
    assert main.stat().st_mtime_ns == stamp
    assert run("./out/hello", capture=True) == "MESON_REBUILD_OK\n"
print("Meson + Samurai host test passed")
