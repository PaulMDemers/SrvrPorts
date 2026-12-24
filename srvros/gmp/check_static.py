"""Check dependent C libraries against retained SrvrOS GMP builds on Linux."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def run(work, *args):
    subprocess.run(args, check=True, cwd=work, timeout=180)


def build(work, stage, archive, library, deps, cc):
    stage(work, archive)
    includes = ["-Isrc", *["-I" + str(path.parent) for path in deps]]
    # MPFR installs both public headers from its src directory.
    if len(deps) > 1:
        includes.append("-I" + str(deps[0].parent / "src"))
    compiler = cc or "gcc"
    helper = []
    if cc:
        sdk = work / "build/ports/tinycc/sdk"
        sdk.parent.mkdir(parents=True)
        sdk.symlink_to(cc.parent / "sdk", target_is_directory=True)
        runtime = cc.parent / "tcc-0.9.27/lib"
        run(work, cc, "-c", "-o", "libtcc1.o", runtime / "libtcc1.c")
        helper = ["libtcc1.o", runtime / "va_list.c"]
    for line in (work / "build.sh").read_text().splitlines():
        if line.startswith("$cc "):
            run(work, compiler, *line.split()[1:], *includes)
        elif line.startswith("$ar "):
            run(work, "ar", *line.split()[1:])
    archives = ["lib" + library + ".a", *deps]
    if cc:
        run(work, cc, *includes, "-o", "probe", "probe.c", *archives, "libtcc1.o")
        run(work, "ld", "-r", "-o", "all.o", "--whole-archive", *archives)
        run(work, cc, *includes, "-o", "whole", "probe.c", "all.o", "libtcc1.o")
    # Use a separate Linux link to exercise the arithmetic in either archive.
    run(work, "gcc", "-no-pie", *includes, "-o", "probe-host", "probe.c", *archives, *helper)
    result = subprocess.check_output(["./probe-host"], cwd=work, text=True, timeout=30)
    if result != library.upper() + "_SMOKE_OK\n":
        raise RuntimeError(result)
    print(result, end="")


def check(stage, archive, library, dependencies):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=archive)
    parser.add_argument("--cc", type=Path, help="matched SrvrOS host-cc")
    parser.add_argument("--work", type=Path, help="retain libraries in a new directory")
    for name in dependencies:
        parser.add_argument("--" + name, type=Path, required=True, help=name + " test_host.py --work directory")
    args = parser.parse_args()

    def verify(root):
        for profile in (["host", "tiny"] if args.cc else ["host"]):
            deps = [getattr(args, name).resolve() / profile / ("lib" + name + ".a")
                    for name in dependencies]
            for path in deps:
                if not path.is_file():
                    raise FileNotFoundError(path)
            cc = args.cc.resolve() if profile == "tiny" else None
            build(root / profile, stage, args.archive, library, deps, cc)
        if args.cc:
            print("TinyCC archive and whole-library cross-links passed")

    if args.work:
        args.work.mkdir(parents=True)
        verify(args.work)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            verify(Path(tmp))
