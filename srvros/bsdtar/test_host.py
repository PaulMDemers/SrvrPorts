"""Check hosted bsdtar, standard tar interoperability, and optional SDK link."""
from io import BytesIO
from pathlib import Path
import shlex
import subprocess
import sys
import tarfile
import tempfile

import stage


def run(work, *args, data=None, fails=False):
    result = subprocess.run(args, cwd=work, input=data, capture_output=True, timeout=90)
    assert result.returncode == 0 if not fails else result.returncode > 0, result
    return result.stdout


def exercise(work):
    command = "./bsdtar"
    assert b"bsdtar 3.8.12 - libarchive 3.8.12 zlib/1.3.2" in run(work, command, "--version")
    assert run(work, "sh", "smoke.sh").endswith(b"BSDTAR_SMOKE_OK\n")

    # Exceed both the base tar's 100-byte name and 256-child directory limits.
    src = work / "source"
    src.mkdir()
    for n in range(300):
        (src / f"unit{n}.c").write_text(f"int value{n};\n")
    name = ("project" * 12) + "/" + ("component" * 7) + ".bin"
    payload = bytes(range(256)) * 2048
    (src / name).parent.mkdir()
    (src / name).write_bytes(payload)
    packed = run(work, command, "-czf", "-", "--exclude", "unit17.c", "source")
    assert packed.startswith(b"\x1f\x8b") and len(packed) < len(payload)
    with tarfile.open(fileobj=BytesIO(packed), mode="r:gz") as archive:
        assert len([m for m in archive if m.isfile()]) == 300
        assert "source/unit17.c" not in archive.getnames()
        assert archive.extractfile("source/" + name).read() == payload
    assert ("source/" + name).encode() in run(work, command, "-tf", "-", data=packed)

    for fmt in (tarfile.GNU_FORMAT, tarfile.PAX_FORMAT, tarfile.USTAR_FORMAT):
        destination = work / f"extract{fmt}"
        destination.mkdir()
        with tarfile.open(work / "fixture.tar", "w", format=fmt) as archive:
            archive.add(src / name, arcname="src/" + name)
        run(work, command, "-xf", "fixture.tar", "--strip-components=1", "-C", destination)
        assert (destination / name).read_bytes() == payload

    run(work, command, "-tf", "-", data=b"invalid header" * 100, fails=True)
    run(work, command, "-cf", "missing.tar", "does-not-exist", fails=True)
    run(work, command, "-cJf", "wrong.tar.xz", "demo", fails=True)
    run(work, command, "-cf", "wrong.zip", "--format=zip", "demo", fails=True)
    run(work, command, "-cf", "external.tar", "--use-compress-program=cat", "demo", fails=True)
    print("BSDTAR_HOST_OK")


def build(work, compiler):
    # The host TinyCC driver locates its SDK relative to its working directory.
    if compiler:
        sdk = work / "build/ports/tinycc/sdk"
        sdk.parent.mkdir(parents=True)
        sdk.symlink_to(compiler.parent / "sdk", target_is_directory=True)
    for line in (work / "build.sh").read_text().splitlines()[2:]:
        cc, *args = shlex.split(line)
        assert cc == "$cc"
        if compiler:
            run(work, compiler, *args)
        else:
            run(work, "cc", "-std=gnu11", *args)
    if compiler:
        headers = run(work, "readelf", "-h", "-l", "bsdtar")
        assert b"X86-64" in headers and b"EXEC " in headers and b"INTERP" not in headers
        print("BSDTAR_CROSS_LINK_OK")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("usage: test_host.py [HOST_CC]")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        stage.stage(work)
        assert (stage.HERE / "live.files").read_text() == stage.live_files(work)
        assert (stage.HERE / "live.sh").read_text() == stage.recipe(live=True)
        names = [str(p).casefold() for p in work.rglob("*")]
        assert len(names) == len(set(names))
        build(work, None)
        exercise(work)
        if len(sys.argv) == 2:
            build(work, Path(sys.argv[1]).resolve())
