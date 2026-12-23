"""Run the live Muon recipe on Linux and optionally replay its commands with the SDK."""
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
DIGEST = "967a99ade648a850807d5637c80d55043ded34556e9dcbfec8736d6de52f96c5"


def run(work, *args, env=None):
    return subprocess.run(args, cwd=work, check=True, env=env, timeout=120,
                          text=True, stdout=subprocess.PIPE).stdout


def extract(archive, dest):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit("unexpected Muon 0.7.1 release digest")
    files = (HERE / "live.files").read_text().splitlines()
    assert len(set(f.casefold() for f in files)) == len(files)
    with tarfile.open(archive) as src:
        for name in files:
            member = src.getmember("muon-0.7.1/" + name)
            assert member.isfile()
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(src.extractfile(member).read())


def hosted(work, samu):
    run(work, sys.executable, HERE.parent / "samurai/stage.py", samu.parent)
    units = sorted(p for p in samu.parent.glob("*.c") if p.name != "hello.c")
    run(samu.parent, "cc", "-std=c99", '-DSAMU_SHELL="/bin/sh"', "-o", samu, *units)
    # Exercise the same compiler detection path as the guest.
    wrapper = work.parent / "cc"
    wrapper.write_text("""#!/bin/sh
if [ "$1" = --version ]; then
    echo 'SrvrOS cc (TinyCC 0.9.27) x86_64-srvros'
    exit 0
fi
exec "$HOST_CC" -std=gnu11 "$@"
""")
    wrapper.chmod(0o755)
    env = dict(os.environ, HOST_CC=shutil.which("cc"), PATH=f"{work.parent}:{os.environ['PATH']}",
               CFLAGS="", CPPFLAGS="", LDFLAGS="")
    log = run(work, "sh", HERE / "live.sh", HERE, env=env)
    assert "c compiler: srvros 0.9.27" in log and "MUON_SMOKE_OK" in log, log
    assert log.count("compiling c hello.p/main.c.o") == 1, log
    assert log.count("compiling c hello.p/message.c.o") == 2, log
    out = work / "demo/out"
    assert b"message.h" in (out / ".ninja_deps").read_bytes()
    assert "-MMD" in (out / "compile_commands.json").read_text()
    print("MUON_HOST_OK")

    # Leave headroom below the guest's roughly 6 MiB heap. Apply the cap
    # only to Muon and its probes so the Linux compiler can still build.
    limited = ["sh", "-ec", 'ulimit -S -d 4096; exec "$@"', "sh", work / "muon"]
    assert "muon 0.7.1-srvros" in run(work, *limited, "version", env=env)
    demo = work / "demo"
    run(demo, *limited, "setup", "limited", env=dict(env, CC="cc", NINJA=str(samu)))
    run(demo, samu, "-C", "limited", "-j", "1", env=env)
    assert "MUON_HEADER_OK" in run(demo, "./limited/hello", "MUON_HEADER_OK")
    print("MUON_HEAP_OK")


def cross_link(work, samu, compiler):
    out = work / "demo/out"
    for directory in (work, out):
        sdk = directory / "build/ports/tinycc/sdk"
        sdk.parent.mkdir(parents=True)
        sdk.symlink_to(compiler.parent / "sdk", target_is_directory=True)
    for command in (HERE / "live.sh").read_text().splitlines():
        if command.startswith("cc "):
            run(work, compiler, *shlex.split(command)[1:])
    # Compile the actual graph emitted by Muon. Never run guest binaries here.
    for command in run(out, samu, "-t", "commands", "hello").splitlines():
        cc, *args = shlex.split(command)
        assert Path(cc) == work.parent / "cc"
        run(out, compiler, *args)
    assert "message.h" in (out / "hello.p/message.c.o.d").read_text()
    for product in (work / "embedder", work / "muon", out / "hello"):
        headers = run(work, "readelf", "-h", "-l", product)
        assert "X86-64" in headers and "EXEC " in headers and "INTERP" not in headers
    print("MUON_CROSS_LINK_OK")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit("usage: test_host.py ARCHIVE [HOST_CC]")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "muon"
        samu = Path(tmp) / "samurai/samu"
        extract(Path(sys.argv[1]), work)
        hosted(work, samu)
        if len(sys.argv) == 3:
            cross_link(work, samu, Path(sys.argv[2]).resolve())
