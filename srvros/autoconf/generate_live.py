"""Keep the Autoconf and Automake guest recipes in sync with their SDK adaptations."""
import argparse
import difflib
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


def manifests(recipe, tree):
    package = recipe.name
    subprocess.run([sys.executable, recipe / "stage.py", tree, "/out/local"], check=True)
    if package == "autoconf":
        programs = ["autoconf", "autom4te", "autoheader"]
        names = {"lib/autom4te.cfg": "lib/autom4te.in", "lib/version.m4": "lib/version.in"}
    else:
        programs = ["aclocal", "automake"]
        names = {"share/automake-1.17/Automake/Config.pm": "lib/Automake/Config.in"}
    names.update({"scripts/" + name: "bin/" + name + ".in" for name in programs})
    files = []
    products = [(name, "bin/" + name) for name in programs]
    if package == "autoconf":
        frozen = "lib/autoconf/autoconf.m4f"
        products.append((frozen, "share/autoconf/" + frozen))
    diffs = []
    source, = (recipe.parents[1] / "upstream" / package).glob("*.tar.*")
    with tarfile.open(source) as archive:
        root = archive.next().name.split("/")[0]
        for path in sorted(tree.rglob("*")):
            if not path.is_file():
                continue
            name = path.relative_to(tree).as_posix()
            if name.startswith("COPYING"):
                dest = "licenses/" + package + name[len("COPYING"):]
            elif name.startswith("scripts/") or name.startswith("lib/"):
                dest = "share/" + package + "/" + name
            elif name.startswith("share/"):
                dest = name
            else:
                continue
            member = names.get(name, name)
            member = member.replace("share/automake-1.17/", "lib/")
            member = member.replace("share/aclocal-1.17/", "m4/")
            member = member.replace("share/aclocal/", "m4/acdir/")
            files.append(member)
            products.append((member, dest))
            if name in names:
                old = archive.extractfile(root + "/" + member).read().decode()
                new = path.read_text()
                for tool in ["perl", "m4", "autoconf", "autom4te", "autoheader"]:
                    folder = "autoconf" if tool in ("autoconf", "autom4te", "autoheader") else tool
                    new = new.replace("/out/local/" + folder + "/" + tool, "/out/local/bin/" + tool)
                new = new.replace("/out/local/automake/share", "/out/local/share")
                new = new.replace("/out/local/autoconf/lib", "/out/local/share/autoconf/lib")
                diffs.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                                  "a/" + member, "b/" + member, n=0))
    return {
        "live.files": "".join(name + "\n" for name in sorted(files)),
        "live.install": "".join(f'{{"{src}", "{dest}"}},\n' for src, dest in products),
        "live.patch": "".join(diffs),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for package in ("autoconf", "automake"):
        recipe = Path(__file__).resolve().parent.parent / package
        with tempfile.TemporaryDirectory() as tmp:
            for name, contents in manifests(recipe, Path(tmp)).items():
                if args.write:
                    (recipe / name).write_text(contents)
                elif (recipe / name).read_text() != contents:
                    raise SystemExit(f"stale {package} input: {name}")
        print(package, "live inputs match the SDK adaptation")
