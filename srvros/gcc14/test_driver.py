"""Exercise the GCC 14 launcher's GNU-only paths with Linux binutils."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

DRIVER = Path(__file__).resolve().parents[1] / "gcc/driver.c"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sdk = root / "out/sdk"
        prefix = sdk / "sdk/bin"
        compiler = sdk / "stage2"
        for directory in (prefix, compiler, sdk / "work/include"):
            directory.mkdir(parents=True)
        for tool, name in (("cc1", "cc1"), ("as", "gas"), ("ld", "gld")):
            path = subprocess.check_output(["gcc", "-print-prog-name=" + tool], text=True).strip()
            if not Path(path).is_absolute():
                path = shutil.which(path)
            (compiler if tool == "cc1" else prefix).joinpath(name).symlink_to(path)
        gcc = compiler / "gcc"
        subprocess.run(["gcc", "-Wall", "-Wextra", "-Werror", "-DSRVROS_GCC14",
                        "-DSRVROS_GNU_CXX", "-DSRVROS_SYSTEM", f'-DSRVROS_FS_ROOT="{tmp}"',
                        DRIVER, "-o", gcc], check=True)

        def run(*args, bad=False):
            env = {k: v for k, v in os.environ.items() if not k.startswith("SRVROS_")}
            result = subprocess.run([gcc, *args], cwd=root, env=env, capture_output=True, text=True)
            assert bool(result.returncode) == bad, (args, result.stderr)

        (root / "entry.c").write_text("extern int value(void); int entry(void) {return value();}\n")
        (root / "value.c").write_text("int value(void) {return ANSWER;}\n")
        (root / "macros.h").write_text("#define ANSWER 42\n")
        (root / "args").write_text("-r -mno-red-zone -include macros.h -o 'two units.o' entry.c value.c\n")
        run("@args")
        (root / "layout.ld").write_text("ENTRY(entry) SECTIONS { . = 0x500000; .text : { *(.text*) } }\n")
        run("-nostdlib", "-Wl,--gc-sections,-T,layout.ld", "two units.o", "-o", "kernel")
        assert (root / "kernel").read_bytes()[:4] == b"\x7fELF"
        (root / "empty.S").write_text("#ifndef __ASSEMBLER__\n#error expected assembly\n#endif\n.nop 1\n")
        run("-c", "empty.S", "-o", "empty.o")
        (root / "many").write_text(' -r -o linked.o "two units.o" ' + "empty.o " * 260)
        run("@many")
        sections = subprocess.check_output(["readelf", "-SW", root / "linked.o"], text=True)
        stack = next(line for line in sections.splitlines() if ".note.GNU-stack" in line)
        assert "X" not in stack.split("PROGBITS")[1]
        old = (root / "linked.o").read_bytes()
        for contents in ("@many", '"unterminated', "empty.o " * 513, "bad\\"):
            (root / "bad").write_text(contents)
            run("-r", "-o", "linked.o", "@bad", bad=True)
        run("-r", "-o", "linked.o", "absent.o", bad=True)
        assert old == (root / "linked.o").read_bytes()
        assert not list(root.glob("*.rsp"))
        # Record the actual PIC assembler invocation for both GNU profiles.
        (prefix / "gas").rename(prefix / "real-as")
        wrapper = prefix / "gas"
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > as.args\nexec "$(dirname "$0")/real-as" "$@"\n')
        wrapper.chmod(0o755)
        for legacy in (False, True):
            if legacy:
                subprocess.run(["gcc", "-Wall", "-Wextra", "-Werror", "-DSRVROS_GCC14",
                                "-DSRVROS_GNU_CXX", "-DSRVROS_SYSTEM", "-DSRVROS_BINUTILS_224",
                                f'-DSRVROS_FS_ROOT="{tmp}"', DRIVER, "-o", gcc], check=True)
            run("-fPIC", "-c", "entry.c", "-o", "pic.o")
            flags = (root / "as.args").read_text().splitlines()
            assert "--noexecstack" in flags
            assert ("-mrelax-relocations=no" in flags) == (not legacy)
        print("GCC14_DRIVER_OK")


if __name__ == "__main__":
    main()
