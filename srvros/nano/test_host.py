"""Compile nano and exercise editing through an isolated pseudoterminal."""
import fcntl
import os
from pathlib import Path
import select
import shlex
import struct
import subprocess
import sys
import tempfile
import termios
import time

from stage import stage


def exercise(name, events):
    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
    before = termios.tcgetattr(slave)
    proc = subprocess.Popen(["./host", "-t", name], cwd=root,
                            stdin=slave, stdout=slave, stderr=slave)
    try:
        for event in events:
            deadline = time.monotonic() + 5
            data = b""
            while b"\033[?25h" not in data:
                if time.monotonic() > deadline or proc.poll() is not None:
                    raise RuntimeError(f"nano did not accept input: {data[-256:]!r}")
                if select.select([master], [], [], 0.1)[0]:
                    data += os.read(master, 8192)
            os.write(master, event)
        assert proc.wait(5) == 0
        assert termios.tcgetattr(slave) == before
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    stage(root)
    if len(sys.argv) > 1:
        cc = Path(sys.argv[1]).resolve()
        for command in (root / "build.sh").read_text().splitlines()[1:]:
            subprocess.run([cc, *shlex.split(command)[1:]], cwd=root, check=True)
        subprocess.run([cc, "-o", "ptycheck", "ptycheck.c"], cwd=root, check=True)
    src = sorted(p.name for p in root.glob("*.c") if p.name != "ptycheck.c")
    subprocess.run(["cc", "-std=gnu11", "-DHAVE_CONFIG_H", "-I.", "-o", "host",
                    *src], cwd=root, check=True)
    assert b"GNU nano, version 8.4" in subprocess.check_output(["./host", "--version"], cwd=root)
    result = subprocess.run(["./host", "example"], cwd=root, capture_output=True,
                            stdin=subprocess.DEVNULL)
    assert result.returncode != 0 and b"interactive terminal" in result.stderr
    exercise("sample", (b"abcd", b"\033[D", b"X", b"\030"))
    assert (root / "sample").read_bytes() == b"abcXd\n"
    exercise("sample", (b"y", b"\030"))
    assert (root / "sample").read_bytes() == b"yabcXd\n"
print("GNU nano PTY checks passed")
