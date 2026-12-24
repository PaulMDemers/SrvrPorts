"""Stage Kitware's CMake 2.8.12.2 Unix bootstrap sources for SrvrOS."""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
PACKAGE = "cmake-2.8.12.2"
ARCHIVE = HERE.parents[1] / "upstream/cmake" / f"{PACKAGE}.tar.gz"
DIGEST = "8c6574e9afabcb9fc66f463bb1f2f051958d86c85c37fccf067eb1a44a120e5e"
KWSYS_YES = """
CXX_HAS_ARGUMENT_DEPENDENT_LOOKUP CXX_HAS_CSTDDEF CXX_HAS_FULL_SPECIALIZATION
CXX_HAS_MEMBER_TEMPLATES CXX_HAS_NULL_TEMPLATE_ARGS IOS_HAVE_BINARY
IOS_HAVE_STD IOS_USE_ANSI IOS_USE_SSTREAM STAT_HAS_ST_MTIM
STL_HAS_ALLOCATOR_OBJECTS STL_HAS_ALLOCATOR_REBIND STL_HAS_ALLOCATOR_TEMPLATE
STL_HAS_ITERATOR_TRAITS STL_HAVE_STD STL_STRING_HAVE_ISTREAM
STL_STRING_HAVE_NEQ_CHAR STL_STRING_HAVE_OSTREAM
""".split()
KWSYS_NO = """
BUILD_SHARED IOS_USE_STRSTREAM_H IOS_USE_STRSTREA_H LFS_AVAILABLE
LFS_REQUESTED NAME_IS_KWSYS STL_HAS_ALLOCATOR_MAX_SIZE_ARGUMENT
STL_HAS_ALLOCATOR_NONTEMPLATE STL_HAS_ITERATOR_CATEGORY
STL_HAS___ITERATOR_CATEGORY
""".split()


def configure(read, dest):
    # Use the release's bootstrap file lists and template expansions.
    bootstrap = read("bootstrap")

    def group(name):
        # The final KWSYS_C_SOURCES assignment selects ProcessUNIX.
        # Exclude the MinGW-only extension of CMAKE_CXX_SOURCES.
        values = re.findall(r'^ *' + name + r'="([^"$]*)"', bootstrap, re.M)
        return values[-1].replace(chr(92), "").split()

    settings = {key: "1" for key in KWSYS_YES}
    settings.update({key: "0" for key in KWSYS_NO})
    settings.update(NAMESPACE="cmsys", STL_HEADER_EXTRA="")

    def template(name, target, **extra):
        src = read(f"Source/kwsys/{name}.in")
        values = {**settings, **extra}
        text = re.sub(r"@KWSYS_([A-Z0-9_]+)@", lambda m: values[m[1]], src)
        out = dest / "cmsys" / target
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)

    for name in group("KWSYS_FILES") + ["Configure.h", "Configure.hxx"]:
        template(name, name)
    for name in group("KWSYS_IOS_FILES"):
        template(f"kwsys_ios_{name}.h", f"ios/{name}")
    for name in ("string", "vector", "set", "map", "algorithm"):
        template("kwsys_stl.hxx", f"stl/{name}", STL_HEADER=name)

    units = []
    for key, prefix in (("CMAKE", "Source/"), ("KWSYS", "Source/kwsys/")):
        for lang, ext in (("CXX", ".cxx"), ("C", ".c")):
            units += [prefix + name + ext for name in group(f"{key}_{lang}_SOURCES")]
    return units


def recipe(dest, units, live=False):
    # Guest sh accepts at most 16 arguments on a line under 256 bytes.
    lines = ["set -e"]
    sdk = "../gcc/build" if live else "/devkit/sdk/bin"
    cc = "/fat/bin/cc" if live else sdk + "/cc"
    objects = []
    for i, src in enumerate(units):
        if i % 10 == 0:
            lines.append(f"echo CMAKE_UNIT_{i}")
        if src.endswith(".cxx"):
            tool = "g++ -fno-threadsafe-statics -nostdinc++ -I../uclibcxx/include"
        else:
            tool = "gcc -std=gnu99"
        flags = "-I. -ISource"
        if "kwsys/" in src:
            flags += " -DKWSYS_NAMESPACE=cmsys"
        if src.endswith("/String.c"):
            flags += " -DKWSYS_STRING_C"
        if src.endswith("/SystemTools.cxx"):
            flags += " -DKWSYS_CXX_HAS_SETENV=1 -DKWSYS_CXX_HAS_UNSETENV=1"
        obj = f"u{i}.o"
        objects.append(obj)
        lines.append(f"{sdk}/{tool} {flags} -c -o {obj} {src}")
    groups = []
    for i in range(0, len(objects), 10):
        group = f"g{i}.o"
        groups.append(group)
        members = " ".join(objects[i:i + 10])
        lines.append(f"{cc} -r -o {group} " + members)
        if live:
            lines.append("rm " + members)
    heap = " /build/devkit-alloc.o" if live else ""
    lines.append(f"{cc} -o cmake " + " ".join(groups)
                 + " ../uclibcxx/libuclibcxx.a" + heap)
    if live:
        lines.append("rm " + " ".join(groups))
    if any(len(line) >= 256 or len(line.split()) > 16 for line in lines):
        raise ValueError("guest command size exceeded")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


def stage(dest, archive=ARCHIVE):
    import hashlib
    import shutil
    import subprocess
    import tarfile

    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("unexpected CMake 2.8.12.2 release digest")
    dest.mkdir(parents=True, exist_ok=True)
    files = {}
    with tarfile.open(archive, "r:gz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            rel = Path(entry.name).relative_to(PACKAGE)
            if ".." in rel.parts:
                raise ValueError(rel)
            if rel.parts[0] in ("Modules", "bootstrap", "Copyright.txt") or (
                rel.parts[0] == "Source" and (len(rel.parts) == 2 or rel.parts[1] == "kwsys")
            ):
                with tar.extractfile(entry) as f:
                    files[str(rel)] = f.read()
    templates = set()

    def read(name):
        templates.add(name)
        return files[name].decode()

    units = configure(read, dest)
    selected = set(units) | {"Copyright.txt", "Source/kwsys/Copyright.txt",
                             "Source/kwsys/kwsysPrivate.h"}
    selected.update(k for k in files if k.startswith("Modules/"))
    # The two aggregate units include many other implementation files.
    for name in ("cmBootstrapCommands1", "cmBootstrapCommands2"):
        src = files[f"Source/{name}.cxx"].decode()
        selected.update("Source/" + n for n in re.findall(r'#include "([^"]+\.cxx)"', src))
    # Retain transitive in-tree dependencies only.
    pending = list(selected)
    while pending:
        name = pending.pop()
        for header in re.findall(rb'#\s*include\s*[<"]([\w.-]+\.h)[>"]', files[name]):
            key = "Source/" + header.decode()
            if key in files and key not in selected:
                selected.add(key)
                pending.append(key)
    for name in sorted(selected):
        out = dest / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(files[name])
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    for name in ("cmConfigure.h", "cmVersionConfig.h", "smoke.sh", "smoke.cmake"):
        shutil.copyfile(HERE / name, dest / name)
    shutil.copytree(HERE / "demo", dest / "demo", dirs_exist_ok=True)
    recipe(dest, units)
    return selected | templates


def live(dest):
    # The live unpacker has already verified the selected release files.
    units = configure(lambda name: (dest / name).read_text(), dest)
    recipe(dest, units, live=True)
    config = (HERE / "cmConfigure.h").read_text()
    (dest / "cmConfigure.h").write_text(config.replace("/devkit/sdk/cmake", "/out/local/share/cmake-2.8"))
    for path in ("Modules/CMakeDetermineCompilerId.cmake", "Modules/Compiler/TinyCC-C.cmake"):
        file = dest / path
        text = file.read_text()
        if "/devkit/sdk/bin/cc" not in text:
            raise ValueError("missing compiler adaptation in " + path)
        file.write_text(text.replace("/devkit/sdk/bin/cc", "/fat/bin/cc"))


if __name__ == "__main__":
    if sys.argv[1:] == ["--live"]:
        live(Path.cwd())
        sys.exit(0)
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    stage(args.dest, args.archive)
