"""Check native GDB source preparation, compilation and local ELF inspection."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from stage import ARCHIVE, HERE, stage

ROOT = HERE.parents[2]


def run(cwd, *args, **kwargs):
    p = subprocess.run(args, text=True, cwd=cwd, timeout=600, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, **kwargs)
    if p.returncode:
        raise RuntimeError(f"{args} exited {p.returncode}\n{p.stdout[-4000:]}")
    return p.stdout


def compare(reference, live):
    for file in (reference / "s").rglob("*"):
        if file.is_file():
            name = file.relative_to(reference / "s")
            assert (live / name).read_bytes() == file.read_bytes(), name
    for name in ("observer.h", "observer.inc", "local.c", "build-gnulib/config.h",
                 *(p.name for p in reference.glob("*.h"))):
        expected = (reference / name).read_bytes()
        if name == "config.h":
            expected = expected.replace(b"/devkit/sdk/gdb", b"/out/local/bin")
        assert (live / name).read_bytes() == expected, name
    script = (live / "build.sh").read_text().splitlines()
    commands = (reference / "build.sh").read_text().splitlines()[2:]
    for i, command in enumerate(commands):
        line = command.replace("$cc ", "cc ").replace("-Is/", "-I").replace(" -Is ", " ")
        line = line.replace(" s/", " ").replace(" -o gdb ", " -o bin/gdb ")
        commands[i] = line + (" /build/devkit-alloc.o" if " -o bin/gdb " in line else "")
    assert script == ["set -e", "export PATH=$PATH", *commands]
    assert all(len(line) < 255 and len(line.split()) < 16 for line in script)
    print("GDB_LIVE_PREPARE_OK", flush=True)


def test(root, unpack, cc):
    manifest = HERE / "live.files"
    files = manifest.read_text().splitlines()
    assert len(files) == len({name.casefold() for name in files})
    live = root / "live"
    run(root, unpack, "--strip-components=1", f"--files-from={manifest}", ARCHIVE, live)
    assert set(files) == {str(p.relative_to(live)) for p in live.rglob("*") if p.is_file()}
    reference = root / "reference"
    stage(reference)
    prepare, sep, smoke = (HERE / "live.sh").read_text().partition("sh build.sh\n")
    assert sep
    output = run(live, "sh", "-s", HERE, input=prepare)
    assert "offset" not in output and "fuzz" not in output
    compare(reference, live)
    if cc:
        for name, dest in (("heap.inc", "devkit_heap.inc"), ("lock.h", "devkit_lock.h")):
            shutil.copyfile(ROOT / "tools/devkit" / name, live / dest)
        (live / "alloc.c").write_text('#include "compat.h"\n' +
                                      (ROOT / "userspace/lib/src/posix_alloc.c").read_text())
        run(live, cc, "-I.", f"-I{HERE.parent / 'tinycc/bootstrap'}", "-DSRVROS_DEVKIT_HEAP",
            "-c", "-o", "alloc.o", "alloc.c")
        run(live, cc, "-o", "prepare-guest", HERE / "live.c")
        for line in (live / "build.sh").read_text().splitlines()[1:]:
            args = shlex.split(line.replace("/build/devkit-alloc.o", "alloc.o"))
            run(live, cc, *args[1:])
        assert (live / "bin/gdb").read_bytes().startswith(b"\x7fELF")
        print("GDB_LIVE_CROSS_OK", flush=True)

    compiler = root / "cc"
    compiler.write_text("""#!/bin/sh
if [ "$1" = -o ] && [ "$2" = bin/gdb ]; then set -- "$@" -lm; fi
exec gcc -std=gnu99 -D_GNU_SOURCE -fcommon -Wno-error=implicit-int \\
    -Wno-error=implicit-function-declaration -Wno-error=incompatible-pointer-types \\
    -Wno-error=int-conversion "$@"
""")
    compiler.chmod(0o755)
    env = dict(PATH=str(root) + os.pathsep + os.environ["PATH"], HOME=str(root), LC_ALL="C")
    script = (live / "build.sh").read_text().replace(" /build/devkit-alloc.o", "")
    text = run(live, "sh", "-s", HERE, input=script + smoke, env=env)
    assert "GDB_SCRIPT_OK 42" in text
    run(live, "gcc", "-gdwarf-4", "-c", "-o", "probe.o", HERE / "probe.c")
    output = run(live, "./bin/gdb", "-nx", "-batch", "-ex", "info line srvr_square",
                 "probe.o", env=env)
    assert "Line 2 of" in output and 'probe.c"' in output
    print("GDB_LIVE_HOST_OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unpack", type=Path)
    parser.add_argument("cc", type=Path, nargs="?", help="SrvrOS TinyCC with an archive SDK")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        test(Path(temp), args.unpack.resolve(), args.cc.resolve() if args.cc else None)
