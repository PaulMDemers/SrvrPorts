"""Audit the two V8 toolsets and their build products after a cross build."""
from pathlib import Path
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check(out, libs):
    ninja = ["ninja", "-C", out, "-f", "v8.ninja"]
    dry = subprocess.check_output([*ninja, "-n", *libs], text=True)
    require("no work to do" in dry, f"Unexpected rebuild:\n{dry[:500]}")
    for tool in ("torque", "bytecode_builtins_list_generator", "mksnapshot"):
        require((out / tool).stat().st_size > 0, f"Missing host tool {tool}")
    obj = out / "obj/tools/v8_gypfiles"
    for generated in ("gen/torque-generated/instance-types.h",
                      "gen/generate-bytecode-output-root/builtins-generated/bytecodes-builtins-list.h",
                      "obj/tools/v8_gypfiles/v8_snapshot.gen/snapshot.cc",
                      "obj/tools/v8_gypfiles/v8_snapshot.gen/embedded.S"):
        require((out / generated).stat().st_size > 0, f"Empty {generated}")
    for name in libs:
        directory = obj.parent / "icu" if name.startswith("icu") else obj
        archive = directory / f"lib{name}.a"
        with archive.open("rb") as stream:
            require(stream.read(8) == b"!<arch>\n", f"Expected a regular archive: {archive}")
        members = subprocess.check_output(["ar", "t", archive], text=True).splitlines()
        require(members, f"Empty {archive}")
        if name == "v8_libbase":
            require("v8_libbase.platform-srvros.o" in members and
                    "v8_libbase.platform-linux.o" not in members, "Wrong V8 platform")
        if name == "v8_snapshot":
            require("v8_snapshot.embedded.o" in members and "v8_snapshot.snapshot.o" in members,
                    "Incomplete V8 snapshot")
        print(f"{archive.name}: {len(members)} objects")
    # Check actual compiler inputs recorded by Ninja, including Clang's PCH.
    deps = subprocess.Popen([*ninja, "-t", "deps"], stdout=subprocess.PIPE, text=True)
    target = False
    sdk = False
    for line in deps.stdout:
        if line and not line.startswith(" "):
            target = line.startswith("obj/")
        elif target:
            require(not line.strip().startswith(("/usr/include/", "/usr/lib/gcc/")),
                    f"Host header in target dependencies: {line.strip()}")
            sdk |= "build/tooling/zig/lib/libcxx/include/" in line
    require(deps.wait() == 0, "Could not read Ninja dependencies")
    require(sdk, "No target libc++ dependencies recorded")
    print("V8 host generators, SrvrOS archives and incremental build verified")


if __name__ == "__main__":
    check(Path(sys.argv[1]), sys.argv[2:])
