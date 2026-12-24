"""Run Meson and CPython's live recipes against the matched SrvrOS package driver on Linux."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def test(work, unpack):
    ports = work / "ports"
    prefix = work / "local"
    recipes = ports / "srvros"
    (work / "unpack").symlink_to(unpack)
    ports.mkdir()
    (ports / "upstream").symlink_to(ROOT / "ports/upstream")
    for name in ("sqlite", "zlib", "python3", "samurai", "meson"):
        shutil.copytree(HERE.parent / name, recipes / name)

    def run(*argv, stdin="", fail=False):
        p = subprocess.run(argv, cwd=work, env={"PATH": "/usr/bin:/bin", "HOME": str(work), "AR": "/usr/bin/ar"},
                           text=True, input=stdin, timeout=600,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if (p.returncode != 0) != fail or p.returncode < 0:
            raise RuntimeError(f"{argv} exited {p.returncode}\n{p.stdout[-3000:]}")
        return p.stdout

    def edit(name, old, new):
        p = recipes / name
        data = p.read_text()
        assert old in data, (name, old)
        p.write_text(data.replace(old, new))

    # Keep the source selection, runtime, graph, receipts and guest checks.
    # Change the compiler banner, installation prefix and Linux link inputs.
    driver = work / "srvrports"
    sdkcc = work / "sdkcc"
    sdkcc.write_text('#!/bin/sh\nif [ "$1" = --version ]; then\n'
                     "    echo 'SrvrOS cc (TinyCC 0.9.27) x86_64-srvros'\n"
                     '    exit 0\nfi\nexec cc "$@"\n')
    sdkcc.chmod(0o755)
    edit("sqlite/live.sh", "cli.o libsqlite3.a", "cli.o libsqlite3.a -lm")
    edit("samurai/build.sh", "/fat/bin/cc", "/usr/bin/cc")
    edit("samurai/build-live.ninja", "/fat/bin/cc", "/usr/bin/cc")
    edit("samurai/srvros.patch", "/fat/bin/sh", "/bin/sh")
    edit("python3/live.mk", "CC = cc", "CC = cc -std=gnu11 -D_GNU_SOURCE -DHAVE_TIMEGM")
    edit("python3/live.mk", "HEAP = /build/devkit-alloc.o", "HEAP =\nLDLIBS = -lm -pthread")
    edit("python3/live.sh", "/out/local", str(prefix))
    edit("meson/live.sh", "/fat/bin/cc", str(sdkcc))
    edit("meson/live.sh", "/fat/bin/ar", "/usr/bin/ar")
    edit("meson/live.sh", "cc -DSRVRPORTS", f"cc -I{ROOT}/shared/include -DSRVRPORTS")
    edit("meson/launcher.c", "/out/local", str(prefix))
    edit("meson/launcher.c", "/fat/bin/cc", str(sdkcc))
    paths = {"PORTS": ports, "PREFIX": prefix, "WORK": work,
             "SHELL": "/bin/sh", "TOOLPATH": "/usr/bin:/bin"}
    run("cc", "-std=c11", "-Wall", "-Wextra", "-Werror", f"-I{ROOT}/kernel/include",
        f"-I{HERE.parent}/portkit", *[f'-D{key}="{path}"' for key, path in paths.items()],
        ROOT / "tools/portkit/srvrports.c", ROOT / "kernel/src/sha256.c", "-o", driver)
    output = run(driver, "install", "meson")
    for marker in ("CPYTHON_ZLIB_OK", "CPYTHON_SQLITE_READ_OK", "PYTHON_LIVE_OK",
                   "SAMU_BUILD_OK", "MESON_SMOKE_OK", "MESON_LIVE_OK"):
        assert marker in output, (marker, output[-1200:])
    run(driver, "check", "meson")
    for name in ("python3", "meson"):
        files = (prefix / "receipts" / name).read_text().splitlines()[1:]
        assert len(files) == len((recipes / name / "live.install").read_text().splitlines())
        for line in files:
            digest, path = line.split("  ")
            assert hashlib.sha256((prefix / path).read_bytes()).hexdigest() == digest
        print(name, len(files), "products verified")
    python = prefix / "bin/python3"
    result = run(python, "-B", "-S", "-m", "pdb", recipes / "python3/smoke.py",
                 stdin="tbreak 9\ncontinue\nnext\np numbers[6] + 6\nquit\n")
    assert "Breakpoint 1" in result and "-> assert sum(numbers)" in result and "(Pdb) 42" in result, result
    run(prefix / "bin/meson", "setup", HERE / "demo", "out")
    run(prefix / "bin/samu", "-C", "out")
    assert run("./out/hello") == "MESON_SMOKE_OK\n"
    marker = prefix / "share/meson/mesonbuild/__init__.py"
    assert marker.read_bytes() == b""
    marker.write_text("# edited\n")
    assert "invalid install receipt" in run(driver, "check", "meson", fail=True)
    print("Live Python, pdb and Meson installation checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unpack", type=Path, help="host build of tools/portkit/unpack")
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp), parser.parse_args().unpack.resolve(strict=True))
