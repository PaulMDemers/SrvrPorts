"""Run the GNU tools on Linux and optionally cross-link SrvrOS executables."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from stage import CACHE, stage

TOOLS = ["gas", "gld", "addr2line", "c++filt"]


def run(work, *args, failure=False):
    process = subprocess.run(args, cwd=work, capture_output=True, text=True, timeout=120)
    if (process.returncode != 0) != failure or process.returncode < 0:
        raise RuntimeError(f"{args} returned {process.returncode}\n{process.stdout}{process.stderr}")
    return process.stdout


def check_elf(path, kind):
    data = path.read_bytes()
    if data[:7] != b"\x7fELF\x02\x01\x01" or data[16:20] != bytes([kind, 0, 62, 0]):
        raise RuntimeError(f"Unexpected x86-64 ELF type for {path}")


def build(work, *compiler):
    for line in (work / "build.sh").read_text().splitlines():
        if line.startswith("$cc "):
            run(work, *compiler, *line.split()[1:])
    for name in TOOLS:
        check_elf(work / name, 2)


def host(work):
    build(work, "gcc", "-std=gnu99", "-D_GNU_SOURCE", "-fcommon", "-no-pie")
    for name in TOOLS:
        if "2.24" not in run(work, "./" + name, "--version"):
            raise RuntimeError(f"Wrong version of {name}")
    report = run(work, "sh", "smoke.sh")
    if report.splitlines() != ["srvr_square(int)", "srvr_square", "probe.s:5", "GNU_BINUTILS_OK"]:
        raise RuntimeError(report)
    print(report, end="")
    check_elf(work / "combined.o", 1)
    run(work, "./gld", "-static", "-e", "srvr_square", "-o", "probe", "combined.o")
    check_elf(work / "probe", 2)
    run(work, "./addr2line", "-e", "probe.s", "0", failure=True)
    (work / "bad.s").write_text("not_an_instruction\n")
    run(work, "./gas", "-o", "bad.o", "bad.s", failure=True)
    (work / "missing.s").write_text(".text\ncall missing_symbol\n")
    run(work, "./gas", "-o", "missing.o", "missing.s")
    run(work, "./gld", "-static", "-o", "bad", "missing.o", failure=True)


def sdk_link(work, cc):
    # Use the host-built GNU linker before replacing it with the guest copy.
    script = Path(__file__).resolve().parents[3] / "userspace/app.ld"
    (work / "main.c").write_text("extern int srvr_square(int);\n"
                                 "int main(void) { return srvr_square(6) != 36; }\n")
    run(work, cc, "-c", "-o", "main.o", "main.c")
    run(work, "./gld", "-static", "-z", "max-page-size=4096", "-T", script,
        "-o", "app", "main.o", "combined.o", cc.parent / "sdk/runtime.o")
    check_elf(work / "app", 2)
    data = (work / "app").read_bytes()
    entry, offset = struct.unpack_from("<QQ", data, 24)
    stride, count = struct.unpack_from("<HH", data, 54)
    segments = [struct.unpack_from("<IIQQQQQQ", data, offset + i * stride) for i in range(count)]
    if ([s[:2] for s in segments] != [(1, 5), (1, 4), (1, 6), (7, 4)]
            or not segments[0][3] <= entry < segments[0][3] + segments[0][5]
            or any(s[7] != 4096 for s in segments[:3])
            or segments[3][5] or not 0 < segments[3][6] <= 4096):
        raise RuntimeError("Unexpected SrvrOS app segments")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=CACHE)
    parser.add_argument("--cc", type=Path, help="optional SrvrOS TinyCC host driver")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        stage(work, args.archive)
        host(work)
        if args.cc:
            # The OS make target builds this relative SDK path into host-cc.
            cc = args.cc.resolve()
            sdk = work / "build/ports/tinycc/sdk"
            sdk.parent.mkdir(parents=True)
            sdk.symlink_to(cc.parent / "sdk", target_is_directory=True)
            sdk_link(work, cc)
            build(work, cc)
            print("SrvrOS cross-links passed")


if __name__ == "__main__":
    main()
