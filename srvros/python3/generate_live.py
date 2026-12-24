"""Check the live release selection against the development disk, or regenerate it."""
import argparse
import difflib
from pathlib import Path
import tarfile
import tempfile

from stage import HERE, SOURCE, VERSION, stage


def manifests(root):
    # The guest applies source edits with patch and compiles the selected
    # upstream files. Keep the same names as the archive until installation.
    products = [("python3", "bin/python3"), ("LICENSE", "licenses/python3"),
                ("static.txt", "lib/python3.10/lib-dynload/README")]
    inputs = {"LICENSE": "LICENSE"}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(root)
        part = name.parts[0]
        if part == "lib" and name.suffix == ".py":
            key = str(Path("Lib", *name.parts[2:]))
            inputs[key] = str(name)
            products.append((key, str(name)))
        if part in {"Include", "Modules", "Parser", "Programs", "Python", "Objects"}:
            inputs["Modules/config.c.in" if str(name) == "Modules/config.c" else str(name)] = str(name)

    edits = []
    found = set()
    with tarfile.open(SOURCE) as archive:
        for member in archive:
            key = str(Path(member.name).relative_to(VERSION))
            if key not in inputs:
                continue
            found.add(key)
            old = archive.extractfile(member).read()
            new = (root / inputs[key]).read_bytes()
            if old != new:
                # Anchor insertions to a real line for older patch commands
                # that put zero-length ranges one line early.
                before = old.decode().splitlines(True)
                after = new.decode().splitlines(True)
                diff = list(difflib.unified_diff(before, after, "a/" + key, "b/" + key, n=0))
                if key == "Modules/mathmodule.c":
                    i = before.index('#include "_math.h"\n')
                    pos = diff.index(f"@@ -{i+1},0 +{i+2} @@\n")
                    diff[pos:pos+1] = [f"@@ -{i+1} +{i+1},2 @@\n", " " + before[i]]
                edits.extend(diff)
    if found != set(inputs):
        raise ValueError(sorted(set(inputs) - found))
    return {
        "live.files": "".join(name + "\n" for name in sorted(inputs)),
        "live.install": "".join(f'{{"{src}", "{dest}"}},\n' for src, dest in products),
        "live.patch": "".join(edits),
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
                raise SystemExit("stale Python recipe input: " + name)
    print("Python live inputs match the staged source selection")
