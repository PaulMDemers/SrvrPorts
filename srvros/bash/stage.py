"""Prepare Bash 5.3 C sources for a native developer-volume TinyCC build."""
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
PACKAGE = "bash-5.3"
URL = f"https://ftp.gnu.org/gnu/bash/{PACKAGE}.tar.gz"
SHA256 = "0d5cd86965f869a26cf64f4b71be7b96f90a3ba8b3d74e27e8e9d9d5550f31ba"
SIZE = 11355854
CORE = """shell eval y.tab general make_cmd print_cmd dispose_cmd execute_cmd variables
copy_cmd error expr flags nojobs subst hashcmd hashlib mailcheck trap input unwind_prot
pathexp sig test version alias array arrayfunc assoc braces bracecomp bashhist bashline
siglist list stringlib locale findcmd redir pcomplete pcomplib syntax xmalloc support/signames"""
BUILTINS = """alias bind break builtin caller cd colon command declare echo enable eval
getopts exec exit fc fg_bg hash help history jobs kill let read return set setattr shift
source suspend test times trap type ulimit umask wait reserved pushd shopt printf complete mapfile"""
SH = """clktck clock oslib itos zread zwrite shtty shmatch eaccess netconn mbschr reallocarray
timeval makepath pathcanon pathphys tmpfile stringlist stringvec spell shquote strtrans
mailstat fmtulong fmtullong fmtumax zcatfd zmapfd winsize zgetline mbscmp mbsncmp
uconvert ufuncs casemod input_avail mbscasecmp fnxform unicode shmbchar strvis strscpy
anonfile compat utf8 random timers wcsnwidth"""
GLOB = "glob strmatch smatch xmbsrtowcs gmisc"


def sources():
    files = CORE.split()
    files += ["builtins/" + f for f in BUILTINS.split() if f not in ("reserved", "complete")]
    files += ["builtins/" + f for f in "builtins common evalstring evalfile getopt bashgetopt".split()]
    files += ["lib/sh/" + f for f in SH.split()]
    files += ["lib/glob/" + f for f in GLOB.split()]
    files += ["lib/tilde/tilde"]
    return [f + ".c" for f in files]


def archive():
    override = os.getenv("SRVROS_BASH_ARCHIVE")
    if override:
        data = Path(override).read_bytes()
    else:
        with urlopen(URL, timeout=60) as response:
            data = response.read(SIZE + 1)
    if len(data) != SIZE or sha256(data).hexdigest() != SHA256:
        raise ValueError("unexpected Bash 5.3 source digest")
    return data


def live_inputs(src):
    # The release omits generated builtin C and syntax.c. It includes the
    # .def inputs, both generators and a ready-to-compile parser.
    files = {"COPYING", "mksyntax.c", "builtins/mkbuiltins.c", "buildconf.h.in",
             "pathnames.h.in", "lib/glob/glob_loop.c", "lib/glob/gm_loop.c",
             "lib/glob/sm_loop.c"}
    files.update("builtins/" + name + ".def" for name in BUILTINS.split())
    files.update(name for name in sources() if (src/name).is_file())
    for folder in (".", "include", "builtins", "lib/sh", "lib/glob", "lib/tilde"):
        files.update(str(f.relative_to(src)) for f in (src/folder).glob("*.h"))
    return sorted(files)


def stage(dest, live=None):
    dest = dest.resolve()
    data = archive()
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work)
        source = temp / "source.tar.gz"
        source.write_bytes(data)
        with tarfile.open(source) as tar:
            tar.extractall(temp, filter="data")
        src = temp / PACKAGE
        manifest = live_inputs(src)
        if live is not None:
            for name in manifest:
                (live/name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src/name, live/name)

        def run(*args, cwd=src):
            subprocess.run(args, cwd=cwd, check=True)

        # Use Bash's build-host C generators, independent of the target libc.
        config = (src / "buildconf.h.in").read_text()
        (src / "buildconf.h").write_text(config.replace("#undef EXTENDED_GLOB", "#define EXTENDED_GLOB 1"))
        for tool in ("mksyntax", "builtins/mkbuiltins"):
            run("cc", "-std=gnu11", "-DCROSS_COMPILING", "-I.", "-Iinclude",
                "-o", tool, tool+".c")
        run("./mksyntax", "-o", "syntax.c")
        run("sh", "support/mkversion.sh", "-b", "-d", "5.3", "-o", "version.h")
        definitions = [f + ".def" for f in BUILTINS.split()]
        run("./mkbuiltins", "-externfile", "builtext.h", "-structfile", "builtins.c",
            *definitions, cwd=src / "builtins")

        files = set(sources() + ["COPYING", "lib/glob/glob_loop.c", "lib/glob/gm_loop.c",
                                 "lib/glob/sm_loop.c"])
        for folder in (".", "include", "builtins", "lib/sh", "lib/glob", "lib/tilde"):
            files.update(str(f.relative_to(src)) for f in (src/folder).glob("*.h"))
        for name in sorted(files):
            (dest/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src/name, dest/name)
        pathnames = (src / "pathnames.h.in").read_text().replace("@DEBUGGER_START_FILE@", "")
        (dest / "pathnames.h").write_text(pathnames)

    tcc = HERE.parents[1] / "upstream/tinycc/tcc-0.9.27.tar.bz2"
    if sha256(tcc.read_bytes()).hexdigest() != "de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c":
        raise ValueError("unexpected TinyCC 0.9.27 source digest")
    with tarfile.open(tcc) as tar:
        (dest/"alloca.S").write_bytes(tar.extractfile("tcc-0.9.27/lib/alloca86_64.S").read())
        (dest/"COPYING.tcc").write_bytes(tar.extractfile("tcc-0.9.27/COPYING").read())
    shutil.copyfile(dest/"include/stdckdint.in.h", dest/"include/stdckdint.h")
    (dest/"signames.h").write_text("extern char *signal_names[];\nextern void initialize_signames(void);\n")
    (dest/"builtins/pipesize.h").write_text("#define PIPESIZE 4096\n")
    for name in ("config.h", "smoke.sh", "srvros.c"):
        shutil.copyfile(HERE/name, dest/name)
    subprocess.run(["patch", "-s", "-p1", "-i", HERE/"srvros.patch"], cwd=dest, check=True)
    (dest/"build.sh").write_text(recipe())
    return manifest


def recipe(live=False):
    lines = ["set -e"]
    if live:
        lines += ['sh "$1/live-generators.sh" "$1"', "cc=cc"]
    else:
        lines.append("cc=/build/sdk/bootstrap/workcc")
    objects = []
    files = sources() + ["srvros.c"]
    for i in range(0, len(files), 6):
        obj = f"b{i}.o"
        objects.append(obj)
        lines.append(f"$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o {obj} " + " ".join(files[i:i+6]))
    # The December 22 shell accepts 16 arguments after the command.
    groups = []
    for i in range(0, len(objects), 12):
        group = f"part{i}.o"
        groups.append(group)
        lines.append(f"$cc -r -o {group} " + " ".join(objects[i:i+12]))
    lines.append("$cc -o bash alloca.S " + " ".join(groups))
    if live:
        lines.append('./bash "$1/smoke.sh"')
    if any(len(line) >= 255 or len(line.split()) > 17 for line in lines):
        raise ValueError("Bash build command exceeds guest shell limits")
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["--refresh-live"]:
        with tempfile.TemporaryDirectory() as work:
            files = stage(Path(work))
        (HERE/"live.files").write_text("\n".join(files) + "\n")
        (HERE/"live.sh").write_text(recipe(live=True))
    else:
        stage(Path(sys.argv[1]))
