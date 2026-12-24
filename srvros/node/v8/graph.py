"""Adapt Node's generated Ninja graph, keeping its host/target source lists."""
from pathlib import Path
import re
import shlex
import subprocess

PORT = Path(__file__).resolve().parent
ROOT = Path.cwd()
SDK = ROOT / "build/sysroot/srvros"
OUT = ROOT / "build/v8/src/out/out/Release"
CORE = {"v8_base_without_compiler", "v8_compiler", "v8_initializers"}


def write(path, text):
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def with_pch(text, path):
    # Each toolset has its own Torque output and standard library. Use Node's
    # existing V8 PCH only for translation units with the same feature flags.
    pch = path.parts[0] + "/v8.pch"
    text = re.sub(r"\$\n +", "", text)
    if path.stem == "v8_base_without_compiler":
        text += (f"\nbuild {pch}: v8_pch ../../../tools/msvs/pch/v8_pch.h || "
                 f"{path.with_suffix('.compile_depends.stamp')}\n")
    return re.sub(r"^(build .*?: cxx \S+\.cc) \|\| (.*)$",
                  rf"\1 | {pch} || \2\n  cflags_pch_cc = -include-pch {pch}",
                  text, flags=re.M)


def subgraph(match):
    path = Path(match[1])
    host = path.parts[0] == "obj.host"
    text = (OUT / path).read_text()
    # GYP exports this Node/OpenSSL-only setting even to the V8 generators.
    text = text.replace("-DOPENSSL_NO_ASM ", "")
    if host and path.stem == "mksnapshot":
        text = re.sub(r"^libs = (.*)$", r"libs = \1 -latomic", text, flags=re.M)
    if not host and path.parts[2] == "icu" and path.stem == "icudata":
        # configure.py expands the pinned LE full data file. Embed it directly:
        # parsing a 32 MiB C initializer exhausts memory on small build hosts.
        data, = (ROOT / "build/v8/src/deps/icu-tmp").glob("icudt*l.dat")
        source = "../../../deps/icu-tmp/" + data.name
        symbol = data.stem[:-1] + "_dat"
        write(OUT / "icudata.S", f""".section .rodata
.balign 16
.globl {symbol}
.type {symbol}, @object
{symbol}:
.incbin "{source}"
.size {symbol}, .-{symbol}
.section .note.GNU-stack,"",@progbits
""")
        text = f"""build obj/tools/icu/icudata.o: cc icudata.S | {source}
build obj/tools/icu/libicudata.a: alink obj/tools/icu/icudata.o
build obj/tools/icu/icudata.actions_rules_copies.stamp: stamp obj/tools/icu/icudata.o
"""
    if not host:
        text = "dep_mode = -MD\n" + (text.replace("-D_GLIBCXX_USE_CXX11_ABI=1 ", "")
                .replace("-pthread ", "").replace("-O3", "-O0")
                .replace(": alink_thin ", ": alink "))
        text = text.replace("../../../deps/v8/third_party/abseil-cpp",
                            "../../../deps/v8/third_party/abseil-srvros")
        if path.parts[2] == "icu":
            text = text.replace("defines = ", "defines = -DU_HAVE_NL_LANGINFO_CODESET=0 "
                                "-DU_HAVE_TZNAME=0 -DU_HAVE_TIMEZONE=0 -DU_WCHAR_IS_UTF32=1 ")
        if path.stem == "v8_snapshot":
            text = text.replace("--concurrent-turbofan-max-threads=0",
                                "--concurrent-turbofan-max-threads=2")
    if path.stem in CORE:
        text = with_pch(text, path)
    dest = path.with_suffix(".srvros.ninja")
    write(OUT / dest, text)
    return f"subninja {dest}"


def generate():
    platform = PORT / "platform-srvros.cc"
    write(ROOT / "build/v8/src/deps/v8/src/base/platform" / platform.name, platform.read_text())
    # Paths in the SDK response file are relative to the OS checkout.
    flags = shlex.split((SDK / "cxx.rsp").read_text())
    # Keep Node, V8 and their target dependencies on the same flags as
    # their precompiled headers. Exceptions stop at the Node-API boundary.
    flags[flags.index("-fexceptions")] = "-fno-exceptions"
    flags.remove("-funwind-tables")
    cxx = [re.sub(r"^(-I)?(build/|ports/)", rf"\1{ROOT}/\2", f) for f in flags]
    # Intrinsics are compiler builtins and must match the Clang frontend.
    resource = subprocess.check_output(["clang-21", "-print-resource-dir"], text=True).strip()
    intrinsics = f"-I{resource}/include"
    cxx[cxx.index(f"-I{ROOT}/build/tooling/zig/lib/include")] = intrinsics
    cc = ["-target", "x86_64-freestanding-none", "-nostdinc", "-ffreestanding",
          "-D__SRVROS__=1", "-mno-red-zone", "-fno-stack-protector", "-fno-PIC",
          intrinsics, "-isystem", str(SDK / "include")]
    warnings = " -Wno-unknown-warning-option -Wno-nullability-completeness"
    host = f"sh {PORT}/host "
    variables = {
        "cc_host": host + "cc", "cxx_host": host + "cxx",
        "ld_host": host + "link", "ldxx_host": host + "link",
        "cc": "clang-21 " + shlex.join(cc) + warnings,
        "cxx": "clang++-21 " + shlex.join(cxx) + warnings,
    }
    graph = (OUT / "build.ninja").read_text()
    for name, value in variables.items():
        graph = re.sub(f"^{name} = .*$", lambda _: f"{name} = {value}", graph, flags=re.M)
    graph = "dep_mode = -MMD\n" + graph.replace("-MMD -MF", "$dep_mode -MF")
    graph = graph.replace("rule cxx\n", """rule v8_pch
  command = $cxx -MD -MF $out.d $defines $includes $cflags $cflags_cc -fpch-instantiate-templates -x c++-header $in -o $out
  description = PCH $out
  depfile = $out.d
  deps = gcc
rule cxx
""")
    graph = re.sub(r"^subninja (obj(?:\.host)?/tools/(?:v8_gypfiles|icu)/\S+\.ninja)$",
                   subgraph, graph, flags=re.M)
    write(OUT / "v8.ninja", graph)


if __name__ == "__main__":
    generate()
