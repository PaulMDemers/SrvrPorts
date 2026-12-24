"""Run parser generator and filter recipes via the real SrvrOS package driver."""
import argparse
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RECIPES = HERE.parent
VENDOR = RECIPES.parent / "upstream"


def run(cwd, *argv, stdin="", failure=""):
    p = subprocess.run(argv, cwd=cwd, text=True, input=stdin,
                       env=dict(os.environ, LC_ALL="C"), timeout=120,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if (p.returncode != 0) != bool(failure) or failure not in p.stdout or p.returncode < 0:
        raise RuntimeError(f"{argv} exited {p.returncode}\n{p.stdout[-3000:]}")
    return p.stdout


def test(work, unpack, compiler):
    ports = work / "ports"
    prefix = work / "local"
    recipes = ports / "srvros"
    (work / "unpack").symlink_to(unpack)
    (ports / "upstream").mkdir(parents=True)
    for name in ("byacc", "awk", "jq", "bison", "m4"):
        (ports / "upstream" / name).symlink_to(VENDOR / name)
        recipe = recipes / name
        shutil.copytree(RECIPES / name, recipe)
        # Select host commands, glibc and libm in a private recipe copy.
        script = recipe / "live.sh"
        text = script.read_text().replace("/fat/bin/", "/usr/bin/").replace(" /build/devkit-alloc.o", "")
        text = text.replace("cc -I.", "cc -std=gnu11 -I.")
        if name == "jq":
            text = text.replace("cc -std=gnu11", "cc -std=gnu11 -D_DEFAULT_SOURCE")
        for line in text.splitlines():
            if line.startswith("cc ") and ("-o jq " in line or "-o awk " in line):
                text = text.replace(line, line + " -lm")
        script.write_text(text)
    shutil.copyfile(RECIPES / "byacc_config.h", recipes / "byacc_config.h")
    m4 = recipes / "m4/build.sh"
    m4.write_text(m4.read_text().replace("$cc ", "$cc -std=gnu11 "))
    cfg = recipes / "bison/config.h"
    cfg.write_text(cfg.read_text().replace("/out/local", str(prefix)))
    driver = work / "srvrports"
    paths = {"PORTS": ports, "PREFIX": prefix, "WORK": work,
             "SHELL": "/bin/sh", "TOOLPATH": "/usr/bin:/bin"}
    run(ROOT, "cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-Ikernel/include",
        f"-I{HERE}", *[f'-D{key}="{path}"' for key, path in paths.items()],
        "tools/portkit/srvrports.c", "kernel/src/sha256.c", "-o", driver)

    builds = {}
    for name in ("awk", "jq", "bison"):
        result = run(work, driver, "install", name)
        for line in result.splitlines():
            if line.startswith("built "):
                _, package, _, path = line.split(maxsplit=3)
                builds[package] = Path(path)
        run(work, driver, "check", name)
    assert set(builds) == {"byacc", "awk", "jq", "m4", "bison"}
    for name in builds:
        lines = (prefix / "receipts" / name).read_text().splitlines()
        assert lines[0].startswith(name + " ") and len(lines) > 1
        for line in lines[1:]:
            digest, path = line.split("  ")
            assert hashlib.sha256((prefix / path).read_bytes()).hexdigest() == digest
    assert run(work, prefix / "bin/awk", "BEGIN {print 6*7}") == "42\n"
    assert run(work, prefix / "bin/jq", "-M", "-n", "6*7") == "42\n"
    run(work, prefix / "bin/jq", "--run-tests", RECIPES / "jq/tests/upstream-selected.test")
    run(work, prefix / "bin/bison", "-o", "parse.c", RECIPES / "bison/smoke.y")
    run(work, "cc", "-o", "parse", "parse.c")
    assert run(work, "./parse") == "BISON_SMOKE_OK\n"
    # Exercise nested product verification with an otherwise intact installation.
    (prefix / "share/bison/m4sugar/foreach.m4").write_text("edited")
    run(work, driver, "check", "bison", failure="invalid install receipt")
    print("PARSER_FILTER_HOST_OK")

    if compiler:
        for src, dst in (("heap.inc", "devkit_heap.inc"), ("lock.h", "devkit_lock.h")):
            shutil.copyfile(ROOT / "tools/devkit" / src, work / dst)
        heap = work / "devkit-alloc.o"
        (work / "live-alloc.c").write_text('#include "compat.h"\n' +
                                           (ROOT / "userspace/lib/src/posix_alloc.c").read_text())
        run(work, compiler, "-I.", f"-I{RECIPES / 'tinycc/bootstrap'}",
            "-DSRVROS_DEVKIT_HEAP", "-c", "-o", heap, "live-alloc.c")
        for name in ("byacc", "awk", "jq", "bison"):
            tree = builds[name]
            if name == "bison":
                shutil.copyfile(RECIPES / "bison/config.h", tree / "config.h")
                original = (tree / "config.h").read_text()
                (tree / "config.h").write_text("#define SRVRPORTS 1\n" + original)
            for line in (RECIPES / name / "live.sh").read_text().splitlines():
                if line.startswith("cc "):
                    assert len(line) < 256
                    args = shlex.split(line.replace("$1", str(RECIPES / name)))
                    args = [heap if arg == "/build/devkit-alloc.o" else arg for arg in args]
                    run(tree, compiler, *args[1:])
            assert (tree / name).read_bytes().startswith(b"\x7fELF")
        print("PARSER_FILTER_CROSS_OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unpack", type=Path, help="Linux build of the portkit unpacker")
    parser.add_argument("cc", type=Path, nargs="?", help="SrvrOS TinyCC cross driver with SDK archives")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        test(Path(temp), args.unpack.resolve(), args.cc.resolve() if args.cc else None)
