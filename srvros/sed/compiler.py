"""Drive Zig's C frontend and link genuine SrvrOS configure probes."""
import os
from pathlib import Path
import sys


zig, sdk, *arguments = sys.argv[1:]
sdk = Path(sdk)
zig_headers = Path(zig).parent / "lib" / "include"
command = [
    zig, "cc", "-target", "x86_64-freestanding-none",
    "-ffreestanding", "-fno-stack-protector", "-fno-stack-check",
    "-fno-sanitize=undefined", "-fno-PIC", "-mno-red-zone",
    "-nostdinc", "-isystem", str(sdk / "include"),
    "-isystem", str(zig_headers),
]
compile_only = any(
    flag in ("-c", "-E", "-S", "-M", "-MM", "--version", "-v",
             "-dumpversion", "-dumpmachine", "-fsyntax-only")
    for flag in arguments
)
if not compile_only:
    command.extend([
        "-nostdlib", "-static", "-fuse-ld=lld",
        "-Wl,--gc-sections,-z,max-page-size=0x1000",
        "-Xlinker", "-T", "-Xlinker", str(sdk / "lib" / "app.ld"),
        str(sdk / "lib" / "crt0.o"),
    ])
command.extend(arguments)
if not compile_only:
    command.append(str(sdk / "lib" / "libsrvros.a"))
os.execv(zig, command)
