"""Verify and stage GNU Bison, its release scanners and C parser skeletons."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1] / "upstream/bison"
PACKAGE = "bison-3.0.5"
SHA256 = "cd399d2bee33afa712bac4b1f4434e20379e9b4099bce47189e09a7675a2d566"
CC = "/build/sdk/bootstrap/workcc"
LIB_C = """
abitset argmatch basename-lgpl bitset bitset_stats bitsetv-print bitsetv
c-ctype c-strcasecmp c-strncasecmp concat-filename dirname-lgpl ebitset
error exitfail get-errno getopt getopt1 hash lbitset obstack progname
quotearg strverscmp timevar vbitset xalloc-die xconcat-filename xmalloc
xmemdup0 xstrndup
""".split()
LIB_H = """
abitset alignof argmatch bbitset bitrotate bitset bitset_stats bitsetv-print bitsetv
c-ctype c-strcase c-strcaseeq closeout concat-filename dirname dosname ebitset
error exitfail filename get-errno getopt-cdefs.in getopt-core getopt-ext
getopt-pfx-core getopt-pfx-ext getopt.in getopt_int getprogname gettext hash
lbitset libiberty localcharset mbswidth minmax obstack progname quote quotearg
stdio-safer timevar unlocked-io vbitset verify xalloc-oversized xalloc xmemdup0
xstrndup
""".split()
DATA = """
bison.m4 c-like.m4 c-skel.m4 c.m4 glr.c yacc.c
m4sugar/m4sugar.m4 m4sugar/foreach.m4
""".split()


def stage(dest: Path):
    archive = UPSTREAM / f"{PACKAGE}.tar.gz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected GNU Bison 3.0.5 source digest")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        src = sorted(s[len(PACKAGE) + 1:] for s in tar.getnames()
                     if s.startswith(PACKAGE + "/src/") and s.endswith((".c", ".h")))
        lib = [f"lib/{n}.c" for n in LIB_C] + [f"lib/{n}.h" for n in LIB_H]
        files = src + lib + ["lib/timevar.def"] + [f"data/{n}" for n in DATA]
        for name in sorted(files, key=lambda item: tar.getmember(f"{PACKAGE}/{item}").offset):
            out = dest / name.replace(".in.h", ".h")
            out.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(f"{PACKAGE}/{name}") as f:
                content = f.read()
            if name.endswith(".in.h"):
                for key, value in ((b"GUARD_PREFIX", b"BISON"), (b"HAVE_GETOPT_H", b"0"),
                                   (b"HAVE_SYS_CDEFS_H", b"0"), (b"PRAGMA_SYSTEM_HEADER", b""),
                                   (b"PRAGMA_COLUMNS", b"")):
                    content = content.replace(b"@" + key + b"@", value)
            out.write_bytes(content)
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    (dest / "configmake.h").write_text('#include "config.h"\n')
    shutil.copyfile(UPSTREAM / "COPYING", dest / "COPYING")
    for name in ("config.h", "srvros.c", "smoke.y", "calc.l", "calc.y"):
        shutil.copyfile(HERE / name, dest / name)
    # The -c.c wrapper units already include their corresponding scanner.
    scanners = {"src/scan-code.c", "src/scan-skel.c", "src/scan-gram.c"}
    sources = [f for f in lib + src if f.endswith(".c") and f not in scanners]
    sources.append("srvros.c")
    lines = ["set -e"]
    objects = []
    for i in range(0, len(sources), 6):
        obj = f"b{len(objects)}.o"
        objects.append(obj)
        files = " ".join(sources[i:i+6])
        lines.append(f"{CC} -I. -Ilib -Isrc -DHAVE_CONFIG_H -r -o {obj} {files}")
    lines.append(f"{CC} -o bison {' '.join(objects)}")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
