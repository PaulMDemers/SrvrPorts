"""Use the SDK toolchain from the V8 graph for Node and its bundled dependencies."""
from pathlib import Path
import re

out = Path("build/v8/src/out/out/Release")
port = Path(__file__).resolve().parent


def write(path, data):
    if not path.exists() or path.read_text() != data:
        path.write_text(data)


def adapt(match):
    path = Path(match[1])
    text = (out / path).read_text()
    text = re.sub(r"\$\n +", "", text)
    text = text.replace("-D_GLIBCXX_USE_CXX11_ABI=1 ", "").replace("-pthread ", "")
    text = text.replace("-O3", "-O0").replace("-g ", "").replace(": alink_thin ", ": alink ")
    text = text.replace("../../../deps/v8/third_party/abseil-cpp", "../../../deps/v8/third_party/abseil-srvros")
    for name in ("deps/ncrypto", "deps/openssl", "deps/uv", "deps/cares", "deps/sqlite", "src"):
        text = re.sub(r"\.\./\.\./\.\./" + name + r"(?=[/ ])", "../../../" + name + "-srvros", text)
    if path.stem == "uvwasi":
        text = text.replace("../../../deps/uvwasi/src/", "../../../deps/uvwasi-srvros/src/")
    if path.stem in ("libnode", "node"):
        # The separate target CLI is only needed for a FIPS install.
        text = text.replace(" openssl-cli", "")
    if "deps/openssl-srvros/openssl/include" in text:
        # The platform dispatch headers otherwise default to 32-bit linux-elf.
        arch = "../../../deps/openssl-srvros/config/archs/linux-x86_64/no-asm/include"
        text = text.replace("includes = ", f"includes = -I{arch} ")
    if path.stem == "openssl":
        text = text.replace("cflags_c = ", "cflags_c = -fhosted -DNO_SYSLOG ")
    if path.stem == "sqlite":
        # Use the bundled engine and the checkout's threaded VFS.
        flags = ("-DSQLITE_OS_OTHER=1 -DSQLITE_THREADSAFE=1 -DSRVROS_SQLITE_MULTI=1 "
                 "-DSQLITE_MAX_MMAP_SIZE=0x7fff0000 -DSQLITE_TEMP_STORE=3 -DSQLITE_OMIT_SHARED_CACHE -DSQLITE_OMIT_LOAD_EXTENSION")
        text = text.replace("cflags_c = ", f"cflags_c = {flags} ")
        # RBU needs concurrent files. The SDK lacks the full SQL math API.
        for feature in ("MATH_FUNCTIONS", "RBU"):
            text = text.replace(f"-DSQLITE_ENABLE_{feature} ", "")
        archive = "build obj/deps/sqlite/libsqlite.a: alink"
        vfs = port.parents[2] / "sqlite/vfs.c"
        obj = "obj/deps/sqlite/sqlite.vfs.o"
        text = text.replace(archive, f"build {obj}: cc {vfs}\n{archive} {obj}")
    if path.stem == "libnode":
        wrapper = port / "js2c.py"
        command = "command = cd ../../../; out/out/Release/node_js2c "
        inputs = " node_js2c ../../../lib/"
        if text.count(command) != 1 or text.count(inputs) != 1:
            raise SystemExit("Review target node_js2c rule")
        text = text.replace(command, f"command = cd ../../../; python3 {wrapper} out/out/Release/node_js2c ")
        text = text.replace(inputs, f" node_js2c {wrapper} ../../../lib/")
    if path.stem == "libuv":
        text = text.replace("cflags_c = ", "cflags_c = -fhosted ")
        text = text.replace("libuv.linux.o", "libuv.events.o")
        text = text.replace("../../../deps/uv-srvros/src/unix/linux.c", str(port / "events.c"))
        for old, new in (("procfs-exepath", "posix-hrtime"),
                         ("random-sysctl-linux", "sysinfo-memory")):
            text = text.replace("libuv." + old + ".o", "libuv." + new + ".o")
            text = text.replace("/unix/" + old + ".c", "/unix/" + new + ".c")
        # Compile the target hooks with libuv's own include paths and flags.
        for stem, source in (("watch", port / "watch.c"),
                             ("spawn", port / "spawn.c"),
                             ("srvros", port / "platform.c")):
            obj = f"obj/deps/uv/src/unix/libuv.{stem}.o"
            archive = "build obj/deps/uv/libuv.a: alink"
            text = text.replace(archive, f"build {obj}: cc {source}\n{archive} {obj}")
    if path.stem == "node":
        # Preserve GYP's target dependency list, but link from the OS root
        # so that the SDK link response file resolves its relative paths.
        inputs = re.search(r"^build node: link (.+?) \|", text, re.M)[1].split()
        text = text.split("ldflags =")[0] + "build node_inputs: phony " + " ".join(inputs) + "\n"
        args = []
        for item in inputs:
            if item == "obj/libnode.a":
                args.extend(("--whole-archive", str(out / item), "--no-whole-archive"))
            else:
                args.append(str(out / item))
        write(out / "node.rsp", "\n".join(args) + "\n")
    if path.stem in ("node", "libnode"):
        text = text.replace("defines = ", "defines = -DDISABLE_SINGLE_EXECUTABLE_APPLICATION ")
    dest = path.with_suffix(".runtime.ninja")
    write(out / dest, "dep_mode = -MD\n" + text)
    return f"subninja {dest}"


graph = (out / "v8.ninja").read_text()
graph = re.sub(r"^subninja (obj/(?:libnode|node|deps/[^ ]+?)\.ninja)$", adapt, graph, flags=re.M)
write(out / "runtime.ninja", graph)
