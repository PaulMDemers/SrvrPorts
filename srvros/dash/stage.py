"""Stage dash's non-interactive shell and generated C tables."""
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import tarfile

HERE = Path(__file__).resolve().parent
UP = HERE.parents[1]/"upstream"
FILES = """alias.c arith_yacc.c arith_yylex.c cd.c error.c eval.c exec.c expand.c
histedit.c input.c jobs.c mail.c main.c memalloc.c miscbltin.c
mystring.c options.c parser.c redir.c show.c trap.c output.c
bltin/printf.c system.c bltin/test.c bltin/times.c var.c
builtins.c init.c nodes.c signames.c syntax.c""".split()


def checked(source, digest):
    if sha256(source.read_bytes()).hexdigest() != digest:
        raise ValueError("unexpected source " + str(source))
    return tarfile.open(source)


def stage(dest):
    (dest/"bltin").mkdir(parents=True, exist_ok=True)
    with checked(UP/"dash/dash-0.5.12.tar.gz",
                 "6a474ac46e8b0b32916c4c60df694c82058d3297d8b385b74508030ca4a8f28a") as src:
        for entry in src:
            name = entry.name.removeprefix("dash-0.5.12/src/")
            if entry.isfile() and (name in FILES or name.endswith(".h")):
                (dest/name).write_bytes(src.extractfile(entry).read())
    with checked(UP/"tinycc/tcc-0.9.27.tar.bz2",
                 "de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c") as src:
        (dest/"alloca.S").write_bytes(src.extractfile("tcc-0.9.27/lib/alloca86_64.S").read())
        (dest/"COPYING.tcc").write_bytes(src.extractfile("tcc-0.9.27/COPYING").read())
    shutil.copyfile(UP/"dash/COPYING", dest/"COPYING")
    shutil.copytree(HERE/"generated", dest, dirs_exist_ok=True)
    for file in ("smoke.sh", "config.h"):
        shutil.copyfile(HERE/file, dest/file)
    changes = {
        "system.c": [("\tif ((unsigned)sig < NSIG && sys_siglist[sig])\n\t\treturn (char *)sys_siglist[sig];\n", "")],
        "jobs.c": [("wait3(status, flags, NULL)", "waitpid(-1, status, flags)")],
        "histedit.c": [("#include <getopt.h>", "")],
        "var.c": [("PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                   "PATH=/devkit/sdk/bin:/fat/bin:/")],
    }
    for name in FILES:
        source = dest/name
        text = source.read_text()
        for old, new in changes.get(name, []):
            if text.count(old) != 1:
                raise ValueError("unexpected dash source " + name)
            text = text.replace(old, new)
        source.write_text('#include "config.h"\n' + text)
    commands = ["set -e", "cc=/build/sdk/bootstrap/workcc"]
    objects = []
    for i in range(0, len(FILES), 6):
        obj = f"dash{i}.o"
        objects.append(obj)
        commands.append(f"$cc -I. -r -o {obj} " + " ".join(FILES[i:i+6]))
    commands.append("$cc -o dash alloca.S " + " ".join(objects))
    (dest/"build.sh").write_text("\n".join(commands)+"\n")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
