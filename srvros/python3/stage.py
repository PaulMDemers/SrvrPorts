"""Stage the CPython interpreter, its static modules and a development stdlib."""
from pathlib import Path
from hashlib import sha256
import shutil
import sys
import tarfile

HERE = Path(__file__).resolve().parent
VERSION = "Python-3.10.19"
SOURCE = HERE.parents[1] / "upstream/python3" / (VERSION + ".tar.xz")
DIGEST = "c8f4a596572201d81dd7df91f70e177e19a70f1d489968b54b5fbbf29a97c076"


def select(make, setup):
    modules = {}
    for line in setup.splitlines():
        if line and (line[0].islower() or line[0] == "_"):
            files = [x for x in line.split("#")[0].split() if x.endswith(".c")]
            if files and line.split()[0] not in ("xxsubtype", "_symtable"):
                modules[line.split()[0]] = files
    for name in ("_struct", "binascii", "_json"):
        modules[name] = [name + ".c"]
    modules.update({
        "math": ["mathmodule.c", "_math.c"],
        "select": ["selectmodule.c"],
        "fcntl": ["fcntlmodule.c"],
        "_posixsubprocess": ["_posixsubprocess.c"],
        "_random": ["_randommodule.c"],
        "_sha512": ["sha512module.c"],
    })
    sources = []
    for line in make.replace("\\\n", " ").splitlines():
        if line.split("=")[0].strip() in ("MODULE_OBJS", "PEGEN_OBJS", "POBJS",
                "PARSER_OBJS", "PYTHON_OBJS", "OBJECT_OBJS", "LIBRARY_OBJS_OMIT_FROZEN"):
            sources.extend(x[:-1]+"c" for x in line.split() if x.endswith(".o"))
    sources += ["Python/frozen.c", "Python/dynload_stub.c", "Programs/python.c"]
    sources.extend("Modules/"+f for files in modules.values() for f in files)
    return modules, sources


def stage(dest):
    if sha256(SOURCE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("unexpected CPython archive")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(SOURCE) as archive:
        def read(name):
            return archive.extractfile(VERSION + "/" + name).read().decode()
        modules, sources = select(read("Makefile.pre.in"), read("Modules/Setup"))
        config = read("Modules/config.c.in")
        config = config.replace("/* -- ADDMODULE MARKER 1 -- */", "".join(
            f"extern PyObject *PyInit_{n}(void);\n" for n in modules))
        config = config.replace("/* -- ADDMODULE MARKER 2 -- */", "".join(
            '{"%s", PyInit_%s},\n' % (n, n) for n in modules))
        for entry in archive:
            if not entry.isfile():
                continue
            name = Path(entry.name).relative_to(VERSION)
            if ".." in name.parts:
                raise ValueError(name)
            part = name.parts[0]
            if part == "Lib" and name.suffix == ".py" and (len(name.parts) == 2 or
                    name.parts[1] in {"encodings", "collections", "json", "importlib",
                                      "logging", "re", "urllib", "xml", "concurrent", "pathlib"}):
                name = Path("lib/python3.10") / name.relative_to("Lib")
            elif not (str(name) in sources or str(name) == "LICENSE" or
                      part in {"Include", "Modules", "Objects", "Parser", "Python"} and
                      name.suffix in (".h", ".inc")):
                continue
            path = dest/name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(archive.extractfile(entry).read())
    # getpath uses this directory as the exec_prefix landmark even for a
    # fully static interpreter. Keep it in the staged file manifest.
    dynload = dest/"lib/python3.10/lib-dynload"
    dynload.mkdir(parents=True, exist_ok=True)
    (dynload/"README").write_text("This interpreter links its extension modules statically.\n")
    (dest/"Modules/config.c").write_text(config)
    posix = dest/"Modules/posixmodule.c"
    text = posix.read_text()
    # ttyname_r and its sysconf key are absent from this target.
    posix.write_text("".join(line for line in text.splitlines(True) if "define HAVE_TTYNAME " not in line))
    math = dest/"Modules/mathmodule.c"
    text = math.read_text().replace('#include "_math.h"', '#include "_math.h"\n#include "hyperbolic.h"')
    for fn in ("sinh", "cosh", "tanh"):
        text = text.replace(f"FUNC1({fn}, {fn},", f"FUNC1({fn}, srv_{fn},")
    math.write_text(text)
    for name in ("pyconfig.h", "smoke.py", "hyperbolic.h"):
        shutil.copyfile(HERE/name, dest/name)
    lines = ["CC = /build/sdk/bootstrap/workcc",
             "CFLAGS = -DPy_BUILD_CORE_BUILTIN -I. -IInclude -IInclude/internal -IModules/_io -IParser",
             "all: python3"]
    objects = []
    for i, name in enumerate(sources):
        if not (dest/name).is_file():
            raise ValueError(name)
        obj = f"p{i}.o"
        objects.append(obj)
        lines += [f"{obj}: {name} pyconfig.h", "\t$(CC) $(CFLAGS) -c -o $@ $<"]
    groups = []
    for i in range(0, len(objects), 12):
        part = f"group{i}.o"
        groups.append(part)
        lines += [part + ": " + " ".join(objects[i:i+12]), "\t$(CC) -r -o $@ $^"]
    lines += ["python3: " + " ".join(groups), "\t$(CC) -o $@ $^"]
    (dest/"Makefile").write_text("\n".join(lines)+"\n")
    (dest/"build.sh").write_text("set -e\n/fat/bin/gmake -r\n./python3 -V\n")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
