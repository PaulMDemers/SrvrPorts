"""Test the staged shell on Linux, optionally cross-link the same sources for SrvrOS."""
from hashlib import sha256
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
import stage


def run(cwd, *args, status=0, **env):
    child = subprocess.run(args, cwd=cwd, timeout=120, text=True, capture_output=True,
                          env=dict(PATH=os.defpath, HOME=str(cwd), TMPDIR=str(cwd),
                                   LC_ALL="C", **env))
    if child.returncode != status:
        raise RuntimeError(f"{args} returned {child.returncode}\n{child.stdout}\n{child.stderr}")
    return child.stdout


def configure(work, shell):
    # Exercise a complete upstream-generated configure and its config.status.
    source = stage.HERE.parents[1] / "upstream/dash/dash-0.5.12.tar.gz"
    if sha256(source.read_bytes()).hexdigest() != "6a474ac46e8b0b32916c4c60df694c82058d3297d8b385b74508030ca4a8f28a":
        raise ValueError("unexpected Dash source digest")
    with tarfile.open(source) as tar:
        tar.extractall(work, filter="data")
    dash = work / "dash-0.5.12"
    run(dash, shell, "./configure", "--without-libedit", SHELL=str(shell), CONFIG_SHELL=str(shell))
    assert (dash / "config.status").read_text().splitlines()[0].endswith(str(shell))
    assert "#define SIZEOF_LONG_LONG_INT 8" in (dash / "config.h").read_text()
    assert (dash / "Makefile").is_file() and (dash / "src/Makefile").is_file()


def cross_link(dest, live, compiler):
    # The standard host driver looks up its SDK relative to the working directory.
    sdk = compiler.parent / "sdk"
    local = dest / "build/ports/tinycc/sdk"
    local.parent.mkdir(parents=True)
    local.symlink_to(sdk, target_is_directory=True)
    (live / "build").symlink_to(dest / "build", target_is_directory=True)
    for line in (stage.HERE / "live-generators.sh").read_text().splitlines():
        if line.startswith("cc "):
            args = [s.replace("$1", str(stage.HERE)) for s in shlex.split(line)[1:]]
            run(live, compiler, *args)
    # This small helper uses only the System V calling convention. Exercise
    # both TinyCC objects with the Linux startup code, never a guest binary.
    run(live, compiler, "-c", "-o", "stack.o", "alloca.S")
    run(live, compiler, "-c", "-o", "check.o", stage.HERE / "test_alloca.c")
    run(live, "cc", "-no-pie", "-o", "host-stack", "check.o", "stack.o")
    run(live, "./host-stack")
    for line in (dest / "build.sh").read_text().splitlines()[2:]:
        command, *args = shlex.split(line)
        assert command == "$cc" and len(args) <= 16
        run(dest, compiler, *args)
    headers = run(dest, "readelf", "-h", "-l", "bash")
    assert "X86-64" in headers and "EXEC " in headers and "INTERP" not in headers
    print("BASH_CROSS_LINK_OK")


def generators(dest, live, manifest):
    assert (stage.HERE / "live.files").read_text().splitlines() == manifest
    assert (stage.HERE / "live.sh").read_text() == stage.recipe(live=True)
    run(live, "sh", stage.HERE / "live-generators.sh", stage.HERE)
    # Compare the outputs of running both release generators with the
    # developer-volume preparation, including the ordered builtin table.
    for name in stage.sources() + ["builtins/builtext.h", "builtins/pipesize.h",
                                   "buildconf.h", "signames.h", "pathnames.h", "srvros.c"]:
        assert (dest / name).read_bytes() == (live / name).read_bytes(), name
    version = [s for s in (dest / "version.h").read_text().splitlines() if s.startswith("#define")]
    assert (live / "version.h").read_text().splitlines() == version
    print("BASH_LIVE_GENERATORS_OK")


def main():
    if len(sys.argv) not in (1, 2):
        raise SystemExit("usage: test_host.py [HOST_CC]")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        dest = work / "bash"
        live = work / "live"
        generators(dest, live, stage.stage(dest, live))
        names = [str(p).casefold() for p in dest.rglob("*")]
        assert len(names) == len(set(names))
        assert all(p.read_bytes()[:4] != b"\x7fELF" for p in dest.rglob("*") if p.is_file())
        shell = dest / "host"
        run(dest, "cc", "-std=gnu11", "-DSHELL", "-DHAVE_CONFIG_H", "-I.", "-Iinclude",
            "-Ilib", "-Ibuiltins", "-o", shell, *stage.sources(), "srvros.c")
        assert run(dest, shell, "smoke.sh") == "BASH_SMOKE_OK\n"
        run(dest, shell, "-c", "false | true")
        run(dest, shell, "-c", "true | false", status=1)
        run(dest, shell, "-c", "set -o pipefail", status=2)
        run(dest, shell, "-c", "set -e; false; exit 0", status=1)
        run(dest, shell, "-c", "./missing-command", status=127)
        configure(work, shell)
        print("BASH_HOST_CONFIGURE_OK")
        if len(sys.argv) == 2:
            cross_link(dest, live, Path(sys.argv[1]).resolve())


if __name__ == "__main__":
    main()
