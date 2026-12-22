"""Run GNU Make on a host fixture, and optionally cross-link it with SrvrOS cc."""
from pathlib import Path
import os
import shlex
import subprocess
import sys
import tempfile

from stage import CC, stage


def run(*args, status=0):
    proc = subprocess.run(args, cwd=dest, env=env, capture_output=True, text=True,
                          timeout=60)
    if proc.returncode != status:
        raise SystemExit(f"{args}: expected {status}, got {proc.returncode}\n"
                         f"{proc.stdout}\n{proc.stderr}")
    return proc.stdout


env = {k: v for k, v in os.environ.items() if k not in
       ("MAKEFLAGS", "MAKELEVEL", "MAKEFILES", "GNUMAKEFLAGS", "MFLAGS")}
with tempfile.TemporaryDirectory() as tmp:
    dest = Path(tmp)
    stage(dest)
    if len(sys.argv) > 1:
        cc = Path(sys.argv[1]).resolve()
        for line in (dest / "build.sh").read_text().splitlines()[1:]:
            tool, *args = shlex.split(line)
            assert tool == CC
            if "-r" not in args:
                if len(sys.argv) > 2:
                    args.extend(["-nostdlib", Path(sys.argv[2]).resolve()])
                else:
                    # The host seed runtime omits the guest compiler-rt helpers.
                    args.append(Path("build/ports/tinycc/sdk/bootstrap/tinycc/libtcc1.c").resolve())
            run(cc, *args)
        assert (dest / "gmake").read_bytes().startswith(b"\x7fELF")
    sources = sorted(f.name for f in dest.glob("*.c") if f.name != "probe.c")
    run("cc", "-std=gnu11", "-DHAVE_CONFIG_H", '-DGMAKE_SHELL="/bin/sh"',
        "-I.", "-o", "host", *sources)
    assert "GNU Make 4.4.1" in run("./host", "--version")
    cmd = ("./host", "-f", "smoke.mk", "CC=cc")
    assert "probe.c" in run(*cmd, "-n", "probe")
    assert not (dest / "probe.o").exists()
    run(*cmd, "-q", "probe", status=1)
    assert "GMAKE_PROBE_OK\nGMAKE_SMOKE_OK" in run(*cmd, "smoke")
    run(*cmd, "-q", "probe")
    assert "probe.c" not in run(*cmd, "smoke")
    assert "probe.c" in run(*cmd, "-B", "smoke")
    assert "GMAKE_UNREACHABLE" not in run(*cmd, "fail", status=2)
    (dest / "defs.mk").write_text("MSG := $(shell echo child)\n")
    (dest / "Makefile").write_text(
        'include defs.mk\nall:\n\t@$(MAKE) --no-print-directory child\n'
        'child:\n\t@echo $(MSG)-$(MAKELEVEL)\n')
    assert run("./host").strip() == "child-1"
print("GNU Make port checks passed")
