"""Replay the live Nano recipe with a host PTY and optional SrvrOS compiler."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time

from stage import HERE, PACKAGE, SHA256, UPSTREAM, stage


def edit(binary, name, text):
    master, slave = os.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        before = termios.tcgetattr(slave)
        proc = subprocess.Popen([binary, "-t", name], stdin=slave, stdout=slave, stderr=slave)
        try:
            output = b""
            deadline = time.monotonic() + 5
            while b"\033[?25h" not in output:
                if time.monotonic() > deadline or proc.poll() is not None:
                    raise RuntimeError(f"nano did not display a cursor: {output[-256:]!r}")
                if select.select([master], [], [], 0.1)[0]:
                    output += os.read(master, 8192)
            os.write(master, text + b"\030")
            assert proc.wait(timeout=5) == 0
            assert termios.tcgetattr(slave) == before
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    finally:
        os.close(master)
        os.close(slave)


def check(work, unpack, compiler):
    archive = UPSTREAM / f"{PACKAGE}.tar.xz"
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == SHA256
    script = (HERE / "live.sh").read_text()
    # Only the guest can run the native PTY probe. Keep its compilation
    # in the cross-link check and exercise the host editor separately.
    build, probe, _ = script.partition('cc -o ptycheck "$1/ptycheck.c"')
    assert probe
    root = work / "release"
    subprocess.run([unpack, "--strip-components=1", f"--files-from={HERE / 'live.files'}",
                    archive, root], check=True)
    src = root / "src"
    subprocess.run(["sh", "-s", HERE], input=build, text=True, check=True, cwd=root)
    reference = work / "reference"
    stage(reference)
    for name in src.iterdir():
        if name.suffix in (".c", ".h"):
            assert name.read_bytes() == (reference / name.name).read_bytes(), name
    assert (root / "COPYING").read_bytes() == (reference / "COPYING").read_bytes()
    binary = work / "bin/nano"
    binary.parent.mkdir()
    shutil.copy2(src / "nano", binary)
    assert b"GNU nano, version 8.4" in subprocess.check_output([binary, "--version"])
    sample = work / "sample"
    edit(binary, sample, b"abc")
    assert sample.read_bytes() == b"abc\n"
    edit(binary, sample, b"xyz")
    assert sample.read_bytes() == b"xyzabc\n"
    print("NANO_LIVE_HOST_OK")

    if compiler:
        # Re-extract with the default vendored-archive path as well.
        cross = work / "cross"
        subprocess.run([unpack, "--strip-components=1", archive, cross], check=True)
        (work / "bin/cc").symlink_to(compiler)
        env = dict(os.environ, PATH=str(work / "bin") + os.pathsep + os.environ["PATH"])
        subprocess.run(["sh", "-s", HERE], input=build + probe, text=True,
                       check=True, env=env, cwd=cross)
        for name in ("nano", "ptycheck"):
            assert (cross / "src" / name).read_bytes().startswith(b"\x7fELF")
        print("NANO_LIVE_CROSS_OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unpack", type=Path)
    parser.add_argument("cc", type=Path, nargs="?", help="mapped SrvrOS cross compiler")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), args.unpack.resolve(), args.cc.resolve() if args.cc else None)
