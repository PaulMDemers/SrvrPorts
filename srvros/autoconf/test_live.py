"""Exercise private and installed copies of the two Autotools packages on Linux."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


RECIPES = Path(__file__).resolve().parent.parent


def test(root, unpack, perl):
    installed = root / "installed"
    recipes = root / "recipes"
    bindir = installed / "bin"
    bindir.mkdir(parents=True)
    for program, relative in (("perl", "perl/workperl"), ("m4", "m4/src/m4"),
                              ("dash", "dash/src/dash"), ("sed", "sed/sed/sed"), ("awk", "awk/awk")):
        target = root / relative
        target.parent.mkdir(parents=True)
        path = perl / "workperl" if program == "perl" and perl else shutil.which(program)
        shutil.copy2(path, target)
        shutil.copy2(path, bindir / program)
    if perl:
        (root / "perl/lib").symlink_to((perl / "lib").resolve(strict=True))
    env = {"HOME": str(root), "PATH": "/usr/bin:/bin"}

    def run(cwd, *args):
        p = subprocess.run(args, cwd=cwd, env=env, text=True, timeout=180,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if p.returncode:
            raise RuntimeError(f"{args} exited {p.returncode}\n{p.stdout[-2500:]}")
        return p.stdout

    for name in ("autoconf", "automake"):
        work = root / name
        recipe = recipes / name
        shutil.copytree(RECIPES / name, recipe)
        source, = (RECIPES.parent / "upstream" / name).glob("*.tar.*")
        digest = re.search(r"DIGEST = '([a-f0-9]+)'", (recipe / "stage.py").read_text())[1]
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
        run(root, unpack, "--strip-components=1", "--files-from=" + str(recipe / "live.files"), source, work)
        # Resolve target locations only in this disposable copy.
        for path in recipe.iterdir():
            if path.name in {"live.patch", "prepare.c", "live.sh"}:
                data = path.read_text().replace("/out/local", str(installed))
                path.write_text(data.replace("/fat/bin", "/usr/bin"))
        output = run(work, "sh", recipe / "live.sh", recipe)
        assert name.upper() + "_LIVE_OK" in output
        assert ("SRVR_CONFIGURE_OK" if name == "autoconf" else "AUTOMAKE_HELLO_OK") in output
        products = (recipe / "live.install").read_text().splitlines()
        for line in products:
            src, dst = re.fullmatch(r'\{"([^"]+)", "([^"]+)"\},', line).groups()
            target = installed / dst
            target.parent.mkdir(parents=True, exist_ok=True)
            assert not target.exists() and (work / src).stat().st_size
            shutil.copyfile(work / src, target)
            target.chmod(0o755 if dst.startswith("bin/") else 0o644)
        print(name, len(products), "products installed")
    # Discard both build trees before testing the installed generators.
    for name in ("autoconf", "automake"):
        shutil.rmtree(root / name)
    project = root / "project"
    project.mkdir()
    for name in ("configure.ac", "Makefile.am", "hello.c"):
        source = RECIPES / "automake" / name
        (project / name).write_text(source.read_text().replace("/devkit/sdk/bin/cc", "cc"))
    env.update(PATH=str(bindir) + ":/usr/bin:/bin", CONFIG_SHELL=str(bindir / "dash"),
               SHELL=str(bindir / "dash"), MAKE="gmake", PERL5LIB=str(root / "perl/lib"))
    run(project, bindir / "aclocal")
    run(project, bindir / "automake", "--add-missing", "--copy")
    run(project, bindir / "autoconf")
    run(project, bindir / "dash", "./configure")
    assert "AUTOMAKE_HELLO_OK" in run(project, "gmake", "check-local")
    print("Autotools installed generators passed without their build trees")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unpack", type=Path, help="host build of tools/portkit/unpack")
    parser.add_argument("--perl", type=Path, help="optional host build with workperl and lib/")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp), args.unpack.resolve(strict=True), args.perl)
