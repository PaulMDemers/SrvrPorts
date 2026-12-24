"""Exercise uClibc++ without the host C++ standard headers or library."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def run(*args):
    result = subprocess.run(args, cwd=work, check=True, text=True,
                            stdout=subprocess.PIPE, timeout=180)
    return result.stdout


with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    run(sys.executable, HERE / "stage.py", work)
    # Use the C driver for linking, so no host libstdc++ gets pulled in.
    flags = ["-std=c++98", "-nostdinc++", "-Iinclude", "-fno-exceptions",
             "-fno-rtti", "-fno-threadsafe-statics", "-fno-use-cxa-atexit"]
    sources = sorted((work / "src").rglob("*.cpp"))
    run("cc", *flags, "-c", *sources)
    run("ar", "rcs", "libuclibcxx.a", *(src.stem + ".o" for src in sources))
    run("cc", *flags, "-o", "smoke", "smoke.cpp", "libuclibcxx.a")
    assert run("./smoke") == "UCLIBCXX_SMOKE_42\n"
    if len(sys.argv) > 1:
        run(sys.executable, HERE.parent / "cmake/probe.py",
            Path(sys.argv[1]).resolve(), "probe")
        run("cc", *flags, "-DTEST1", "-o", "bootstrap", "probe/bootstrap.cpp",
            "libuclibcxx.a")
        assert run("./bootstrap") == "1\n"
        headers = [p for p in (work / "probe").glob("*.cpp") if p.name != "bootstrap.cpp"]
        run("cc", *flags, "-fsyntax-only", *headers)
print("uClibc++ host checks passed")
