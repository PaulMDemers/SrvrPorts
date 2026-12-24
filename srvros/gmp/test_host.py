"""Run a GCC build and optionally replay the native build with the SDK cross-driver."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from stage import CACHE, TABLES, stage


def run(cwd, *args, stdout=None):
    subprocess.run(args, cwd=cwd, check=True, stdout=stdout, timeout=180)


def verify_probe(work, program):
    out = subprocess.check_output([program], cwd=work, timeout=30)
    if out != b"GMP_SMOKE_OK\n":
        raise RuntimeError(out)
    print(out.decode(), end="")


def host(work):
    recipe = (work / "build.sh").read_text()
    recipe = recipe.replace("/devkit/sdk/bin/cc", "gcc")
    recipe = recipe.replace("/fat/bin/ar", "ar")
    run(work, "sh", "-ec", recipe)
    run(work, "gcc", "-I.", "-o", "probe", "probe.c", "-L.", "-lgmp")
    verify_probe(work, "./probe")


def cross(work, reference, cc):
    # The native crt already contains libtcc1. The monolithic host test SDK
    # needs this extra object for unsigned integer and double conversions.
    sdk = work / "build/ports/tinycc/sdk"
    sdk.parent.mkdir(parents=True)
    sdk.symlink_to(cc.parent / "sdk", target_is_directory=True)
    lib = cc.parent / "tcc-0.9.27/lib"
    run(work, cc, "-c", "-o", "libtcc1.o", lib / "libtcc1.c")
    for line in (work / "build.sh").read_text().splitlines():
        args = line.split()
        if line.startswith("$cc -I. -o gen-"):
            name = args[3]
            run(work, cc, *args[1:], "libtcc1.o")
            # Execute a separate Linux link of the same generator object.
            run(work, cc, "-I.", "-c", "-o", name + ".o", name + ".c")
            run(work, "gcc", "-no-pie", "-o", name + "-host", name + ".o", "libtcc1.o")
        elif line.startswith("./gen-"):
            with (work / args[-1]).open("wb") as out:
                run(work, args[0] + "-host", *args[1:-2], stdout=out)
            if (work / args[-1]).read_bytes() != (reference / args[-1]).read_bytes():
                raise RuntimeError(f"Generated table mismatch in {args[-1]}")
        elif line.startswith("$cc "):
            run(work, cc, *args[1:])
        elif line.startswith("$ar "):
            run(work, "ar", *args[1:])
    run(work, cc, "-I.", "-o", "probe", "probe.c", "-L.", "-lgmp", "libtcc1.o")
    # Force the driver to resolve every library member against the SDK.
    run(work, "ld", "-r", "-o", "all.o", "--whole-archive", "libgmp.a")
    run(work, cc, "-I.", "-o", "whole", "probe.c", "all.o", "libtcc1.o")
    run(work, "gcc", "-I.", "-no-pie", "-o", "probe-host", "probe.c", "libgmp.a", "libtcc1.o")
    verify_probe(work, "./probe-host")
    print(f"TinyCC cross-links and {len(TABLES)} table comparisons passed")


def verify(root, archive, cc):
    stage(root / "host", archive)
    host(root / "host")
    if cc:
        stage(root / "tiny", archive)
        cross(root / "tiny", root / "host", cc.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=CACHE)
    parser.add_argument("--cc", type=Path, help="matched SrvrOS host-cc")
    parser.add_argument("--work", type=Path, help="retain both libraries in a new directory")
    args = parser.parse_args()
    if args.work:
        args.work.mkdir(parents=True)
        verify(args.work, args.archive, args.cc)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            verify(Path(tmp), args.archive, args.cc)
