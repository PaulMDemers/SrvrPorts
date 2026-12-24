"""Stage a source-only GMP build for the native SrvrOS compiler and ar."""
import argparse
from pathlib import Path
import re
import shutil
import tarfile

from fetch import CACHE, VERSION, verify

HERE = Path(__file__).resolve().parent
GROUPS = ("MPF", "MPZ", "MPQ", "MPN", "PRINTF", "SCANF", "RANDOM")
TABLES = (
    ("fac", "64 0", "fac_table.h"),
    ("sieve", "64", "sieve_table.h"),
    ("fib", "header 64 0", "fib_table.h"),
    ("fib", "table 64 0", "mpn/fib_table.c"),
    ("bases", "header 64 0", "mp_bases.h"),
    ("bases", "table 64 0", "mpn/mp_bases.c"),
    ("trialdivtab", "64 8000", "trialdivtab.h"),
    ("jacobitab", "", "mpn/jacobitab.h"),
    ("psqr", "64 0", "mpn/perfsqr.h"),
)
# Generic mpn templates supply several operations via -DOPERATION_name.
TEMPLATES = {
    "logops_n": "and_n andn_n nand_n ior_n iorn_n nior_n xor_n xnor_n",
    "popham": "popcount hamdist",
    "sec_aors_1": "sec_add_1 sec_sub_1",
    "sec_div": "sec_div_qr sec_div_r",
    "sec_pi1_div": "sec_pi1_div_qr sec_pi1_div_r",
}


def sources(read):
    # Follow the pinned top-level archive lists and generic configure branch.
    makefile = read("Makefile.am").replace("\\\n", " ")
    core = re.search(r"^libgmp_la_SOURCES = (.*)$", makefile, re.M)[1]
    for src in core.split() + ["tal-reent.c"]:
        if src.endswith(".c"):
            yield src, ""
    for group in GROUPS:
        objects = re.search("^" + group + r"_OBJECTS =[ \t]*(.*)$", makefile, re.M)[1]
        for obj in objects.split():
            src = obj.removesuffix("$U.lo") + ".c"
            yield src, Path(src).stem if group == "MPN" else ""
    configure = read("configure.ac").replace("\\\n", " ")
    functions = re.search(r'gmp_mpn_functions="\$extra_functions(.*?)\$gmp_mpn_functions_optional"',
                          configure)[1].split()
    mapping = {op: src for src, ops in TEMPLATES.items() for op in ops.split()}
    for op in functions + ["add_n_sub_n"]:
        yield "mpn/generic/" + mapping.get(op, op) + ".c", op


def extract(dest, archive):
    verify(archive)
    data = {}
    with tarfile.open(archive, "r|xz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            path = Path(entry.name).relative_to(VERSION)
            if ".." in path.parts:
                raise ValueError(path)
            if path.suffix in (".c", ".h") or path.name.startswith("COPYING") or str(path) in (
                    "Makefile.am", "configure.ac", "gmp-h.in"):
                data[str(path)] = tar.extractfile(entry).read()

    def read(name):
        return data[name].decode()

    units = list(sources(read))
    generated = {target for _, _, target in TABLES}
    files = {src for src, _ in units} - generated
    files.update("gen-" + name + ".c" for name, _, _ in TABLES)
    files.update({"bootstrap.c", "mini-gmp/mini-gmp.c", "mini-gmp/mini-gmp.h",
                  "COPYING", "COPYING.LESSERv3", "COPYINGv2", "COPYINGv3"})
    directories = {Path(name).parent for name in files}
    for path in map(Path, data):
        if path.suffix == ".h" and path.parent in directories:
            files.add(str(path))
    for name in sorted(files):
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data[name])
    header = read("gmp-h.in")
    for key, value in {"GMP_LIMB_BITS": "64", "GMP_NAIL_BITS": "0",
                       "HAVE_HOST_CPU_FAMILY_power": "0", "HAVE_HOST_CPU_FAMILY_powerpc": "0",
                       "DEFN_LONG_LONG_LIMB": "", "LIBGMP_DLL": "0",
                       "CC": "cc", "CFLAGS": ""}.items():
        header = header.replace("@" + key + "@", value)
    if re.search(r"@\w+@", header):
        raise ValueError("Unresolved GMP header substitution")
    (dest / "gmp.h").write_text(header)
    shutil.copyfile(dest / "mpn/generic/gmp-mparam.h", dest / "gmp-mparam.h")
    return units


def adapt(dest):
    def replace(name, old, new):
        path = dest / name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f"Unexpected GMP source context in {name}")
        path.write_text(text.replace(old, new))

    # TinyCC declares alloca in stddef.h. GMP uses the reentrant heap allocator.
    (dest / "alloca.h").write_text("#include <stddef.h>\n")
    replace("gmp.h", "#if defined (FILE)", "#if defined (SRVROS_POSIX_STDIO_H) || defined (FILE)")
    replace("printf/doprnt.c", "isascii (fchar)", "((unsigned int) fchar < 128)")
    # The SDK provides vsnprintf. gmp_sprintf's caller still owns the buffer size.
    replace("printf/sprintffuns.c", "vsprintf (buf, fmt, ap);\n  ret = strlen (buf);",
            "ret = vsnprintf (buf, INT_MAX, fmt, ap);\n  if (ret < 0) return ret;")


def build(dest, units):
    lines = ["set -e", "cc=/devkit/sdk/bin/cc", "ar=/fat/bin/ar"]
    for name in dict.fromkeys(name for name, _, _ in TABLES):
        lines.append(f"$cc -I. -o gen-{name} gen-{name}.c")
    for name, args, output in TABLES:
        lines.append(f"./gen-{name} {args}".rstrip() + f" > {output}")
    objects = []
    for i, (src, op) in enumerate(units):
        obj = f"g{i}.o"
        flags = "-DHAVE_CONFIG_H -D__GMP_WITHIN_GMP -I. -Impn"
        if op:
            flags += " -DOPERATION_" + op
        lines.append(f"$cc {flags} -c -o {obj} {src}")
        objects.append(obj)
    for i in range(0, len(objects), 10):
        lines.append("$ar rcS libgmp.a " + " ".join(objects[i:i + 10]))
    lines.append("$ar s libgmp.a")
    for line in lines:
        if len(line) >= 255 or len(line.split()) >= 16:
            raise ValueError(f"Guest shell limit exceeded {line}")
    (dest / "build.sh").write_text("\n".join(lines) + "\n")


def stage(dest, archive=CACHE):
    units = extract(dest, archive)
    adapt(dest)
    for name in ("config.h", "probe.c", "smoke.sh", "install.sh"):
        shutil.copyfile(HERE / name, dest / name)
    build(dest, units)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--archive", type=Path, default=CACHE)
    args = parser.parse_args()
    stage(args.dest, args.archive)
