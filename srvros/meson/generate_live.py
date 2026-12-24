"""Check or update Meson's live file selection and installation paths."""
import argparse
from pathlib import Path
import tempfile

from stage import HERE, stage


def manifests(root):
    names = sorted(str(p.relative_to(root)) for p in root.rglob("*.py") if p.is_file())
    products = [("meson", "bin/meson"), ("COPYING", "licenses/meson")]
    products.extend((name, "share/meson/" + name) for name in names)
    return {
        "live.files": "COPYING\n" + "".join(name + "\n" for name in names),
        "live.install": "".join(f'{{"{src}", "{dest}"}},\n' for src, dest in products),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        stage(Path(tmp))
        for name, contents in manifests(Path(tmp)).items():
            if args.write:
                (HERE / name).write_text(contents)
            elif (HERE / name).read_text() != contents:
                raise SystemExit("stale Meson recipe input: " + name)
    print("Meson live inputs match the staged source selection")
