"""Embed target-specific Node builtins, keeping host lib/ pristine."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

tool, output, *inputs = sys.argv[1:]
with tempfile.TemporaryDirectory(dir=Path(output).parent) as directory:
    stage = Path(directory)
    shutil.copytree("lib", stage / "lib")
    for name in ("config.gypi", "deps"):
        (stage / name).symlink_to(Path(name).resolve())
    for name in ("fs.js", "internal/fs/promises.js"):
        path = stage / "lib" / name
        source = path.read_text()
        guard = "options.recursive && !isMacOS && !isWindows"
        if source.count(guard) != 1:
            raise SystemExit(f"{name}: review recursive fs.watch selection")
        path.write_text(source.replace(guard, guard + " && process.platform !== 'srvros'"))
    # The kernel can replace a single-threaded image, but Node starts
    # worker threads before executing JS. Use Node's catchable platform
    # error instead of calling the binding, which aborts on exec failure.
    path = stage / "lib/internal/process/per_thread.js"
    source = path.read_text()
    guard = "process.platform === 'win32' || process.platform === 'os400'"
    if source.count(guard) != 1:
        raise SystemExit("review process.execve platform checks")
    path.write_text(source.replace(guard, guard + " || process.platform === 'srvros'"))
    subprocess.run([Path(tool).resolve(), Path(output).resolve(), *inputs],
                   cwd=stage, check=True)
