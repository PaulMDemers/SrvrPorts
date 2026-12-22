"""Exercise the three native parser-generator ports using the same release C."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

PORTS = Path(__file__).resolve().parent.parent
cc = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
runtime = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
helpers = Path("build/ports/tinycc/sdk/bootstrap/tinycc/libtcc1.c").resolve()


def run(cwd, *args, stdin="", fail=False):
    p = subprocess.run(args, cwd=cwd, env=env, input=stdin, text=True,
                       capture_output=True, timeout=100)
    if (p.returncode != 0) != fail or p.returncode < 0:
        raise RuntimeError(f"{args} exited {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p.stdout


def build(name):
    wd = root / name
    run(root, sys.executable, PORTS / name / "stage.py", wd)
    sources = []
    for line in (wd / "build.sh").read_text().splitlines()[1:]:
        args = shlex.split(line)[1:]
        sources += [s for s in args if s.endswith(".c")]
        if cc:
            if "-r" not in args:
                args += ["-nostdlib", runtime] if runtime else [helpers]
            run(wd, cc, *args)
    run(wd, "cc", "-std=gnu11", "-I.", "-Ilib", "-Isrc", "-DHAVE_CONFIG_H",
        "-o", "host", *sources, "-lm")
    return wd / "host"


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    env = dict(os.environ, LC_ALL="C")
    m4 = build("m4")
    env["M4"] = str(m4)
    assert run(m4.parent, m4, "--gnu", "smoke.m4") == "M4_SMOKE_OK\nab-cd\n"
    run(root, m4, "does-not-exist", fail=True)
    run(root, m4, "--trace=T", "--debug=aflq", "--error-output=trace",
        stdin="changequote(<,>)define(<T>,<>)dnl\n"
              "define(<F>,<T(<traced>)>)dnl\nm4wrap(<F>)dnl\n")
    assert (root / "trace").read_text() == "m4trace:stdin:3: -1- T(<traced>)\n"
    flex = build("flex")
    bison = build("bison")
    wd = bison.parent
    env["BISON_PKGDATADIR"] = str(wd / "data")
    run(wd, flex, "-o", "scan.c", flex.parent / "smoke.l")
    run(wd, bison, "-o", "parse.c", "smoke.y")
    run(wd, bison, "-d", "-o", "calc.c", "calc.y")
    run(wd, flex, "-o", "lex.c", "calc.l")
    for name, src in (("scan", ["scan.c"]), ("parse", ["parse.c"]),
                      ("calc", ["calc.c", "lex.c"])):
        run(wd, "cc", "-o", name, *src)
        if cc:
            run(wd, cc, "-o", name + "-guest", *src)
    assert run(wd, "./scan") == "FLEX_SMOKE_42\n"
    assert run(wd, "./parse") == "BISON_SMOKE_OK\n"
    assert run(wd, "./calc", stdin="6 * 7\n") == "PRODUCT=42\n"
    run(wd, "./calc", stdin="6 + 7\n", fail=True)
print("GNU M4, flex and Bison checks passed")
