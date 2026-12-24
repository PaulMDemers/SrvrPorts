"""Stage the static HTTP/HTTPS profile of curl for the SrvrOS SDK."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
PACKAGE = "curl-8.24.0"
ARCHIVE = HERE.parents[1] / "upstream/curl" / (PACKAGE + ".tar.xz")
SHA256 = "fc2186817a3966cc99567da5d7284bcd5ed0538d654a634f666ebeeeebe4b174"
UNITS = ["lib/" + name for name in (HERE / "units.txt").read_text().split()]
FLAGS = "-DHAVE_CONFIG_H -DBUILDING_LIBCURL -DCURL_STATICLIB -Iinclude -Ilib -I../mbedtls/include"


def recipe():
    lines = ["set -e"]
    objects = []
    # TinyCC can combine several translation units without a separate ld.
    # Bound argv and peak memory on the guest.
    for start in range(0, len(UNITS), 6):
        obj = f"curl{start}.o"
        objects.append(obj)
        sources = " ".join(UNITS[start:start + 6])
        lines.append(f"/devkit/sdk/bin/cc {FLAGS} -r -o {obj} {sources}")
    for start in range(0, len(objects), 12):
        lines.append("/fat/bin/ar rcs libcurl.a " + " ".join(objects[start:start + 12]))
    lines.append("echo LIBCURL_OK")
    if any(len(line) > 255 or len(line.split()) > 16 for line in lines):
        raise ValueError("curl recipe exceeds SrvrOS command limits")
    return "\n".join(lines) + "\n"


def stage(dest: Path, *, cli=False):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        raise ValueError("unexpected curl release digest")
    selected = set(UNITS) | {"COPYING"}
    with tarfile.open(ARCHIVE, "r:xz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            name = Path(entry.name).relative_to(PACKAGE)
            if ".." in name.parts:
                raise ValueError(name)
            rel = str(name)
            library_header = name.suffix == ".h" and rel.startswith(("include/curl/", "lib/"))
            command_input = (cli and rel.startswith("src/") and name.suffix in (".c", ".h")
                             and rel not in ("src/curlinfo.c", "src/tool_hugehelp.c"))
            if rel not in selected and not library_header and not command_input:
                continue
            out = dest / name
            out.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(entry) as src:
                out.write_bytes(src.read())
            selected.discard(rel)
    if selected:
        raise ValueError(f"missing curl files: {sorted(selected)}")
    subprocess.run(["patch", "-s", "-p1", "-i", HERE / "srvros.patch"],
                   cwd=dest, check=True)
    shutil.copyfile(HERE / "curl_config.h", dest / "lib/curl_config.h")
    shutil.copyfile(HERE / "probe.c", dest / "probe.c")
    if cli:
        shutil.copyfile(HERE / "cli/main.c", dest / "main.c")
        shutil.copyfile(HERE / "cli/build.sh", dest / "cli.sh")
    (dest / "build.sh").write_text(recipe())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--cli", action="store_true", help="include the self-hosted curl command")
    args = parser.parse_args()
    stage(args.dest, cli=args.cli)
