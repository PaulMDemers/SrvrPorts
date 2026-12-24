"""Check the live manifests against stage.py, or update with --write."""
import argparse
import difflib
from io import StringIO
from pathlib import Path
import tarfile
import tempfile

from stage import ARCHIVE, HERE, VERSION, output_name, stage


def patch(name, original, edited):
    # SrvrOS patch handles insertions at line zero. Give all other
    # insertions an adjacent original line for the unified diff offset.
    a, b = (StringIO(x.decode()).readlines() for x in (original, edited))
    lines = [f"--- a/{name}\n+++ b/{name}\n"]
    for tag, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if i == j:
            i -= 1
            k -= 1
        lines.append(f"@@ -{i+1},{j-i} +{k+1 if k!=m else k},{m-k} @@\n")
        lines.extend("-" + s for s in a[i:j])
        lines.extend("+" + s for s in b[k:m])
    return "".join(lines)


def manifests(root):
    inputs, copies, changes = set(), {}, {}
    with tarfile.open(ARCHIVE, "r|xz") as src:
        for entry in src:
            if not entry.isfile():
                continue
            member = str(Path(entry.name).relative_to(VERSION))
            name = output_name(member)
            if not name:
                continue
            inputs.add(member)
            if member != name:
                copies[name] = member
            if name in {"Glob.PL", "Fcntl.PL"}:
                # The guest selects the constant generation sections.
                continue
            original = src.extractfile(entry).read()
            edited = (root / name).read_bytes()
            if original != edited:
                changes[name] = patch(name, original, edited)
            if name == "miniperlmain.c":
                changes["perlmain.c"] = patch("perlmain.c", original, (root / "perlmain.c").read_bytes())
    assert len(inputs) == len({n.casefold() for n in inputs})
    lines = ["set -e"]
    for directory in sorted({str(Path(name).parent) for name in copies} - {"."}):
        lines.append("mkdir -p " + directory)
    for name, member in sorted(copies.items()):
        lines.append(f"cp {member} {name}")
    lines.append("cp miniperlmain.c perlmain.c")
    products = [("perl", "bin/perl"), ("Artistic", "licenses/perl.Artistic"),
                ("Copying", "licenses/perl.Copying"), ("README", "licenses/perl.README")]
    modules = {str(p.relative_to(root)) for p in (root / "lib").rglob("*") if p.is_file()}
    modules.update(("lib/Config.pm", "lib/Config_heavy.pl"))
    products.extend((m, "lib/perl5/" + m[4:]) for m in sorted(modules))
    assert len(products) == len({path.casefold() for _, path in products})
    build = []
    for line in (root / "build.sh").read_text().splitlines():
        if line.startswith("cc="):
            build.append("export PATH=$PATH")
            line = "cc=cc"
        if " -o miniperl " in line or " -o perl " in line:
            line += " /build/devkit-alloc.o"
        # A separate globals.o for the temporary interpreter routes shell
        # commands to the sibling Dash built in this same invocation.
        if " -o globals.o " in line:
            build.append(line.replace("globals.o", "workglobals.o").replace("globals.c", "workglobals.c"))
        if line.startswith("$cc -r ") and " globals.o " in line:
            workgroup = line.split()[3]
            build.append(line.replace(workgroup, "workglobals-group.o").replace("globals.o", "workglobals.o"))
        if " -o miniperl " in line:
            line = line.replace(workgroup, "workglobals-group.o")
        if " -o perl " in line:
            build.append(line.replace(" -o perl ", " -o workperl ").replace(workgroup, "workglobals-group.o"))
        build.append(line)
        if line == "echo MINIPERL_BUILT":
            build.append("./miniperl -Ilib bootstrap.pl")
    assert all(len(line) < 256 for line in lines + build)
    return {
        "live.files": "".join(s + "\n" for s in sorted(inputs)),
        "live.copy": "\n".join(lines) + "\n",
        "live.patch": "".join(changes[name] for name in sorted(changes)),
        "live.install": "".join(f'{{"{src}", "{dest}"}},\n' for src, dest in products),
        "live.build": "\n".join(build) + "\n",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        stage(root)
        for name, content in manifests(root).items():
            if args.write:
                (HERE / name).write_text(content)
            elif (HERE / name).read_text() != content:
                raise ValueError(f"stale Perl recipe {name}")
