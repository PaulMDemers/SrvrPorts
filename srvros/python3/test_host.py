"""Build the staged interpreter on x86-64 Linux and check archive interoperability."""
import gzip
from pathlib import Path
import subprocess
import tempfile
import zipfile

from stage import stage


def check(work):
    stage(work)
    commands = subprocess.check_output(["make", "-nr"], cwd=work, text=True)
    for line in commands.splitlines():
        assert len(line) <= 255 and len(line.split()) <= 16, line

    # Keep the guest module table, static compression sources and standard
    # library. Only the Linux compiler and final system libraries differ.
    makefile = (work / "Makefile").read_text()
    makefile = makefile.replace("$(CC) -o $@ $^", "$(CC) -o $@ $^ -lm -pthread")
    subprocess.run(["make", "-sr", "-f", "-", "CC=cc -std=gnu11 -D_GNU_SOURCE -DHAVE_TIMEGM"],
                   input=makefile, text=True, cwd=work, check=True)

    def run(*args):
        result = subprocess.run(["./python3", "-B", "-S", *args], cwd=work,
                                env={"PYTHONHOME": str(work)}, text=True,
                                stdout=subprocess.PIPE, check=True, timeout=30)
        print(result.stdout, end="")
        return result.stdout

    assert "CPYTHON_ZLIB_OK\nCPYTHON_SMOKE_OK\n" in run("smoke.py")
    expected = bytes(range(256)) * 256
    assert gzip.decompress((work / "payload.gz").read_bytes()) == expected
    with zipfile.ZipFile(work / "package.zip") as package:
        assert package.getinfo("pkg/data.bin").compress_type == zipfile.ZIP_DEFLATED
        assert package.read("pkg/data.bin") == expected
        assert package.testzip() is None
    for mode in ("write", "read"):
        output = run("sqlite_smoke.py", mode, "sources.db")
        assert output.strip() == "CPYTHON_SQLITE_" + mode.upper() + "_OK"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
