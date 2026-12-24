"""Verify live Perl configuration, XS regeneration and archive SDK linking."""
import argparse
from pathlib import Path
import os
import shlex
import shutil
import subprocess
import tempfile

from stage import ARCHIVE, HERE, stage
from generate_live import manifests

ROOT = HERE.parents[2]


def run(cwd, *args, **kwargs):
    p = subprocess.run(args, text=True, cwd=cwd, timeout=600, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, **kwargs)
    if p.returncode:
        raise RuntimeError(f"{args} exited {p.returncode}\n{p.stdout[-3000:]}")
    return p.stdout


def test(root, unpack, compiler):
    work = root / "perl"
    recipe = root / "recipe"
    run(root, unpack, "--strip-components=1", f"--files-from={HERE / 'live.files'}", ARCHIVE, work)
    shutil.copytree(HERE, recipe)
    dash = root / "dash/src/dash"
    dash.parent.mkdir(parents=True)
    dash.symlink_to(shutil.which("dash"))
    sed = root / "sed/sed/sed"
    sed.parent.mkdir(parents=True)
    sed.symlink_to(shutil.which("sed"))
    cc = root / "cc"
    cc.write_text("""#!/bin/sh
for arg in "$@"; do
    case "$arg" in miniperl|perl|workperl) set -- "$@" -lm; break;; esac
done
exec gcc -std=gnu99 -Wno-attributes "$@"
""")
    cc.chmod(0o755)
    script = (recipe / "live.sh").read_text()
    script = script.replace("/fat/sdk/include", str(ROOT / "userspace/lib/include"))
    build = (recipe / "live.build").read_text()
    (recipe / "live.build").write_text(build.replace(" /build/devkit-alloc.o", ""))
    out = run(work, "sh", "-s", recipe, input=script, env=dict(HOME=str(root), PATH=f"{root}:/usr/bin:/bin",
              LC_ALL="C", TZ="UTC"))
    for marker in ("MINIPERL_BUILT", "PERL_XS_MATCH", "PERL_BUILT", "MINIPERL_OK",
                   "PERL_STATIC_OK", "PERL_LIVE_OK"):
        assert marker in out.splitlines()
    assert "offset" not in out and "fuzz" not in out
    print("PERL_LIVE_HOST_OK", flush=True)
    ref = root / "reference"
    stage(ref)
    for name, contents in manifests(ref).items():
        assert (HERE / name).read_text() == contents, name
    for name in ("config.h", "config.sh", "lib/Errno.pm", "Fcntl.PL", "Glob.PL", "perlmain.c",
                 "regexec.c", "IO.xs", "ListUtil.xs", "Glob.xs", "dquote.c", "perl.c"):
        expected = (ref / name).read_text().replace("/devkit/sdk/perl/lib", "/out/local/lib/perl5")
        expected = expected.replace("/devkit/sdk/perl", "/out/local/bin")
        expected = expected.replace("/devkit/sdk/bin/cc", "/fat/bin/cc")
        expected = expected.replace("/devkit/sdk/bin/dash", "/out/local/bin/dash")
        assert (work / name).read_text() == expected, name
    for pair in (recipe / "live.install").read_text().splitlines():
        product = work / pair.split('"')[1]
        assert product.stat().st_size, product
    print("PERL_LIVE_PREPARE_OK", flush=True)
    if compiler:
        for src, dst in (("heap.inc", "devkit_heap.inc"), ("lock.h", "devkit_lock.h")):
            shutil.copyfile(ROOT / "tools/devkit" / src, work / dst)
        (work / "alloc.c").write_text('#include "compat.h"\n' +
                                      (ROOT / "userspace/lib/src/posix_alloc.c").read_text())
        run(work, compiler, "-I.", f"-I{HERE.parent / 'tinycc/bootstrap'}", "-DSRVROS_DEVKIT_HEAP",
            "-c", "-o", "alloc.o", "alloc.c")
        run(work, compiler, "-o", "generate-guest", "generate_uudmap.c")
        for line in build.splitlines():
            if line.startswith("$cc ") and " -o generate " not in line:
                args = shlex.split(line.replace("/build/devkit-alloc.o", "alloc.o"))
                for name in ("perl", "workperl", "miniperl"):
                    if name in args:
                        args[args.index(name)] += "-guest"
                run(work, compiler, *args[1:])
        for name in ("perl", "workperl", "miniperl"):
            assert (work / (name + "-guest")).read_bytes().startswith(b"\x7fELF")
        print("PERL_LIVE_CROSS_OK", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unpack", type=Path)
    parser.add_argument("cc", type=Path, nargs="?", help="SrvrOS TinyCC with an archive SDK")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        test(Path(temp), args.unpack.resolve(), args.cc.resolve() if args.cc else None)
