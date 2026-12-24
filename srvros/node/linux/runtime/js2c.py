"""Embed target builtins with native recursive watches, keeping host lib/ pristine."""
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
    subprocess.run([Path(tool).resolve(), Path(output).resolve(), *inputs],
                   cwd=stage, check=True)
