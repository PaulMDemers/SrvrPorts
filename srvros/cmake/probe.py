"""Extract CMake's first C++ check and measure current SDK header coverage."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tarfile

PACKAGE = "cmake-2.8.12.2"
DIGEST = "8c6574e9afabcb9fc66f463bb1f2f051958d86c85c37fccf067eb1a44a120e5e"


def prepare(archive, dest):
    if sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("unexpected CMake release digest")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        def read(name):
            return tar.extractfile(f"{PACKAGE}/{name}").read().decode()
        bootstrap = read("bootstrap").split("# Check if C++ compiler works", 1)[1]
        source = bootstrap.split("echo '", 1)[1].split("' > \"${TMPFILE}.cxx\"", 1)[0]
        includes = read("Source/cmStandardIncludes.h")
        (dest / "Copyright.txt").write_text(read("Copyright.txt"))
    # Pick the ANSI stream and container headers used by this bootstrap.
    block = includes.split("#ifndef CMAKE_NO_ANSI_STREAM_HEADERS", 1)[1]
    block = block.split("#include <deque>", 1)[0] + "#include <deque>"
    headers = [h for h in re.findall(r'#\s*include <(\w+)>', block) if h != "strstream"]
    (dest / "bootstrap.cpp").write_text(source)
    for header in headers:
        (dest / f"{header}.cpp").write_text(f"#include <{header}>\n")
    cc = ("/devkit/sdk/bin/g++ -std=c++98 -nostdinc++ -nostdlib++ "
          "-I/devkit/sdk/uclibcxx/include")
    (dest / "check.sh").write_text(
        f"set -e\n{cc} -DTEST1 -o bootstrap bootstrap.cpp "
        "/devkit/sdk/uclibcxx/libuclibcxx.a\n./bootstrap\n" + "".join(
            f"{cc} -S -o {h}.s {h}.cpp\n" for h in headers))
    return headers


def frontend_check(args, headers):
    options = [args.frontend, "-quiet", "-std=c++98", "-fno-exceptions", "-fno-rtti",
               "-nostdinc", *["-I" + str(p.resolve()) for p in args.include]]
    def compile_one(name, *flags):
        p = subprocess.run([*options, *flags, "-o", f"{name}.s", f"{name}.cpp"],
                           cwd=args.dest, capture_output=True, text=True)
        (args.dest / (name + ".log")).write_text(p.stderr)
        print(name, *flags, "failed" if p.returncode else "ok")
        return p.returncode == 0
    attempts = [compile_one("bootstrap", "-DTEST" + str(n)) for n in (1, 2, 3)]
    present = [compile_one(name) for name in headers]
    return any(attempts) and all(present)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--frontend", type=lambda x: Path(x).resolve())
    parser.add_argument("-I", dest="include", action="append", type=Path, default=[])
    args = parser.parse_args()
    headers = prepare(args.archive, args.dest)
    if args.frontend and not frontend_check(args, headers):
        raise SystemExit("CMake C++98 prerequisites incomplete")
