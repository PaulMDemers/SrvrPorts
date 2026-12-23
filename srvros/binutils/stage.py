"""Prepare an x86-64 ELF GNU Binutils source tree for the SrvrOS devkit."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from fetch import CACHE, VERSION, verify

HERE = Path(__file__).resolve().parent
SOURCES = (HERE / "sources").read_text().split()
PROGRAMS = {"addr2line": "binutils/addr2line", "c++filt": "binutils/cxxfilt"}
FILES = {name + ".c" for name in SOURCES + list(PROGRAMS.values())} | {
    "COPYING", "COPYING3", "COPYING.LIB", "COPYING3.LIB", "gas/config/tc-i386-intel.c",
    "gas/config/tc-i386.h", "gas/config/te-generic.h", "gas/config/obj-elf.h",
    "opcodes/i386-init.h", "opcodes/i386-opc.h", "opcodes/i386-tbl.h",
    "ld/ldlex.c", "ld/genscripts.sh", "ld/genscrba.sh", "ld/emultempl/astring.sed",
    "ld/emultempl/elf32.em", "ld/emultempl/elf-generic.em", "ld/emulparams/elf_x86_64.sh",
    "ld/emulparams/plt_unwind.sh", "ld/scripttempl/elf.sc", "ld/scripttempl/DWARF.sc",
}
HEADERS = {"bfd", "binutils", "gas", "ld", "libiberty", "include", "include/aout",
           "include/coff", "include/elf", "include/opcode"}
FLAGS = "-DHAVE_CONFIG_H -I. -Is -Is/include -Is/bfd -Is/gas -Is/gas/config"


def extract(src, archive):
    verify(archive)
    missing = FILES.copy()
    with tarfile.open(archive, "r:bz2") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            path = Path(entry.name).relative_to(VERSION)
            if ".." in path.parts:
                raise ValueError(path)
            if str(path) not in FILES and not (
                    path.suffix in (".h", ".def") and str(path.parent) in HEADERS):
                continue
            out = src / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(tar.extractfile(entry).read())
            missing.discard(str(path))
    if missing:
        raise ValueError(f"Missing release files {sorted(missing)}")


def configure(dest):
    src = dest / "s"
    shutil.copyfile(HERE / "config.h", dest / "config.h")
    bfd = (src / "bfd/bfd-in2.h").read_text()
    for key, value in {
            "supports_plugins": "0", "wordsize": "64", "bfd_default_target_size": "64",
            "BFD_HOST_64BIT_LONG": "1", "BFD_HOST_64BIT_LONG_LONG": "0",
            "BFD_HOST_64_BIT_DEFINED": "1", "BFD_HOST_64_BIT": "long",
            "BFD_HOST_U_64_BIT": "unsigned long", "BFD_HOSTPTR_T": "unsigned long",
            "bfd_file_ptr": "BFD_HOST_64_BIT"}.items():
        bfd = bfd.replace("@" + key + "@", value)
    (dest / "bfd.h").write_text(bfd)
    version = (src / "bfd/version.h").read_text()
    for key, value in {"bfd_version": "224000000", "bfd_version_string": '"2.24"',
                       "bfd_version_package": '"(GNU Binutils) "', "report_bugs_to": '""'}.items():
        version = version.replace("@" + key + "@", value)
    (dest / "bfdver.h").write_text(version)
    for bits in ["32", "64"]:
        text = (src / "bfd/elfxx-target.h").read_text()
        (dest / f"elf{bits}-target.h").write_text(text.replace("NN", bits))
    (dest / "targmatch.h").write_text("")
    (dest / "bfd_stdint.h").write_text("#include <stdint.h>\n")
    (dest / "alloca.h").write_text("#ifdef __GNUC__\n#define alloca __builtin_alloca\n#endif\n")
    for header, target in {"targ-cpu": "tc-i386", "targ-env": "te-generic",
                           "obj-format": "obj-elf"}.items():
        (dest / (header + ".h")).write_text(f'#include "config/{target}.h"\n')

    # SrvrOS has strftime and localtime but lacks ctime.
    path = src / "binutils/bucomm.c"
    text = path.read_text()
    for old, new in {
            "const char *ctime_result = (const char *) ctime (&when);":
                "struct tm *date = localtime (&when);",
            'sprintf (timebuf, "%.12s %.4s", ctime_result + 4, ctime_result + 20);':
                'if (!date || !strftime (timebuf, sizeof timebuf, "%b %d %H:%M %Y", date))\n'
                '            strcpy (timebuf, "?");'}.items():
        if text.count(old) != 1:
            raise ValueError(f"Unexpected bucomm.c context {old}")
        text = text.replace(old, new)
    path.write_text(text)

    # Avoid buffering a second copy of the large initializer token stream
    # on the guest heap. Both lengths include every entry from this release.
    path = src / "opcodes/i386-tbl.h"
    text = path.read_text()
    for array, count in (("i386_optab", 3751), ("i386_regtab", 281)):
        key = array + "[] ="
        if text.count(key) != 1 or text.split(key)[1].split("\n};")[0].count("\n  { ") != count:
            raise ValueError(f"Unexpected table size for {array}")
        text = text.replace(key, f"{array}[{count}] =")
    path.write_text(text)


def linker(dest):
    # Follow ld/Makefile.am's elf_x86_64 emulation rule. The scripts are
    # compiled into the linker. Keep only the generated C file and header.
    (dest / "ldemul-list.h").write_text(
        "extern ld_emulation_xfer_type ld_elf_x86_64_emulation;\n"
        "#define EMULATION_LIST &ld_elf_x86_64_emulation, 0\n")
    ld = dest / "s/ld"
    with tempfile.TemporaryDirectory(dir=ld) as name:
        work = Path(name)
        shutil.copyfile(ld / "emultempl/astring.sed", work / "stringify.sed")
        subprocess.run(["sh", "-e", "../genscripts.sh", "..", "/devkit/sdk/lib",
                        "/devkit/sdk", "/devkit/sdk", "x86_64-unknown-elf", "x86_64-unknown-elf",
                        "x86_64-elf", "elf_x86_64", "", "no", "yes", "elf_x86_64", "x86_64-elf"],
                       cwd=work, check=True, env={"LIB_PATH": "/devkit/sdk/lib",
                                                 "PATH": os.environ["PATH"], "LC_ALL": "C"})
        (work / "eelf_x86_64.c").replace(ld / "eelf_x86_64.c")


def build(dest):
    lines = ["set -e", "cc=/devkit/sdk/bin/cc"]
    groups = {"common": [], "binutils": [], "gas": [], "ld": []}
    for i, source in enumerate(SOURCES + ["ld/eelf_x86_64"]):
        group = source.split("/")[0]
        if group == "opcodes":
            group = "gas"
        obj = f"o{i}.o"
        flags = FLAGS + (" -DSRVROS_GLD -Is/ld" if group == "ld" else "")
        lines.append(f"$cc {flags} -c -o {obj} s/{source}.c")
        groups.get(group, groups["common"]).append(obj)
    # Partial links keep each invocation within the guest shell's argument limit.
    for group, objects in groups.items():
        parts = []
        for i in range(0, len(objects), 10):
            part = f"{group}{i}.o"
            lines.append(f"$cc -r -o {part} " + " ".join(objects[i:i + 10]))
            parts.append(part)
        lines.append(f"$cc -r -o {group}.o " + " ".join(parts))
    for cmd, src in PROGRAMS.items():
        lines.append(f"$cc {FLAGS} -o {cmd} s/{src}.c binutils.o common.o")
    lines.append("$cc -o gas gas.o common.o")
    lines.append("$cc -o gld ld.o common.o")
    for line in lines:
        if len(line) >= 255 or len(line.split()) >= 16:
            raise ValueError(f"SrvrOS shell limits exceeded {line}")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


def stage(dest, archive=CACHE):
    extract(dest / "s", archive)
    configure(dest)
    linker(dest)
    build(dest)
    for name in ("smoke.sh", "probe.s"):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--archive", type=Path, default=CACHE)
    args = parser.parse_args()
    stage(args.dest, args.archive)
