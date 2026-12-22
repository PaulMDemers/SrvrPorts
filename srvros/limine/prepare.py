"""Create the trusted source kit for an offline SrvrOS BIOS and UEFI build."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

port = Path(__file__).resolve().parent
upstream = port.parents[1] / "upstream"
sdk = Path(sys.argv[1])
tinycc = Path("build/ports/tinycc/tcc-0.9.27")


def verified(path, digest):
    src = upstream / path
    if hashlib.sha256(src.read_bytes()).hexdigest() != digest:
        raise ValueError("wrong source digest for " + path)
    return src


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def recipe(directory, commands):
    # SrvrOS make supports 32 recipes per rule. Chain short rules so
    # every invocation rebuilds the full set in dependency order.
    parts = [commands[i:i+24] for i in range(0, len(commands), 24)]
    lines = ["CC = /build/sdk/bootstrap/workcc", "", f"all: step{len(parts)}"]
    for i, part in enumerate(parts):
        lines.append(f"step{i+1}:" + (f" step{i}" if i else ""))
        lines.extend("\t" + command for command in part)
    (directory / "Makefile").write_text("\n".join(lines) + "\n")


def cross_compiler():
    dest = sdk / "i386"
    sources = "cc32 libtcc tccpp tccgen tccelf tccrun i386-gen i386-link i386-asm tccasm".split()
    for p in (sdk / "bootstrap/tinycc").iterdir():
        if p.suffix in (".h", ".def") or p.stem in sources:
            copy(p, dest / p.name)
    for name in ("i386-gen.c", "i386-link.c"):
        copy(tinycc / name, dest / name)
    copy(port / "cc32.c", dest / "cc32.c")
    cfg = dest / "config.h"
    cfg.write_text(cfg.read_text().replace("TCC_TARGET_X86_64", "TCC_TARGET_I386"))
    commands = [f"$(CC) -c -o {s}.o {s}.c" for s in sources]
    commands.append("$(CC) -o cc32 " + " ".join(s + ".o" for s in sources))
    copy(port / "ld32.c", dest / "ld32.c")
    commands.append("$(CC) -I. -I../kernel -I../kernel/kernel/include -o ld32 ld32.c ../kernel/kernel/src/sha256.c")
    recipe(dest, commands)


def assembler(src):
    dest = sdk / "nasm"
    files = (port / "nasm.files").read_text().split()
    for path in files:
        copy(src / path, dest / path)
    for pattern in ("*.h", "output/*.h"):
        for p in src.glob(pattern):
            copy(p, dest / p.relative_to(src))
    copy(src / "LICENSE", dest / "LICENSE")
    copy(port / "nasm-config.h", dest / "config.h")
    # Limine's .text switches to BITS 64 for the final jump. All fixups
    # remain ELF32, checked independently by ld32.
    driver = dest / "nasm.c"
    driver.write_text(driver.read_text().replace(
        "if (i != maxbits)", 'if (i != maxbits && strcmp(ofmt->shortname, "elf32"))'))
    commands, objects = [], []
    for i in range(0, len(files), 5):
        obj = f"n{i}.o"
        objects.append(obj)
        commands.append(f"$(CC) -DHAVE_CONFIG_H -I. -Ioutput -r -o {obj} " +
                        " ".join(files[i:i+5]))
    commands.append("$(CC) -o nasm " + " ".join(objects))
    recipe(dest, commands)


def loader(src):
    subprocess.run(["patch", "-s", "-p1", "-i", port / "bios.patch"], cwd=src, check=True)
    dest = sdk / "bios"
    shutil.copytree(port / "bios", dest)
    copy(src / "COPYING", sdk / "system/LICENSE")
    copy(src / "tools/limlzpack.c", sdk / "i386/limlzpack.c")
    with (sdk / "i386/Makefile").open("a") as f:
        f.write("\t$(CC) -o limlzpack limlzpack.c\n")
    for path in ("cd/bootsect.asm", "cd/read_2k_sectors.asm", "gdt.asm", "decompressor.asm"):
        copy(src / "stage1" / path, dest / Path(path).name)
    for header in (src / "common").rglob("*.h"):
        copy(header, dest / header.relative_to(src / "common"))
    copy(verified("limine/limine.h", "bf0f2aff9395fe158c7268498dff8841d700c5544ee987a2b80294adae4deeec"),
         dest / "limine.h")
    for name in ("stddef.h", "stdarg.h", "stdbool.h"):
        copy(tinycc / "include" / name, dest / name)
    copy(tinycc / "lib/libtcc1.c", dest / "runtime.s2.c")
    commands, objects = [], []
    for path in (port / "bios.files").read_text().split():
        if not (dest / path).exists():
            copy(src / "common" / path, dest / path)
        obj = Path(path).name.split(".asm")[0].removesuffix(".c") + ".o"
        if obj in objects:
            raise ValueError(obj)
        objects.append(obj)
        if path.endswith(".c"):
            commands.append(f"../i386/cc32 {path} {obj}")
        else:
            commands.append(f"../nasm/nasm -f elf32 -DIA32_TARGET -DBIOS -o {obj} {path}")
    (dest / "objects").write_text("".join(o + "\n" for o in objects))
    commands.extend(["../i386/ld32", "../i386/limlzpack stage2.bin stage2.bin.limlz",
                     "../nasm/nasm -f bin -o decompressor.bin decompressor.asm",
                     "../nasm/nasm -f bin -o ../system/limine-bios-cd.bin bootsect.asm"])
    recipe(dest, commands)


def efi_loader(src, pico):
    # Apply the UEFI overlay to the same adapted Limine sources as BIOS.
    # Keep the two freestanding header sets separate from the hosted SDK.
    dest = sdk / "uefi"
    shutil.copytree(port / "uefi", dest)
    shutil.copytree(pico / "inc", dest / "inc")
    copy(pico / "COPYING", dest / "COPYING")
    for path in (sdk / "bios").rglob("*.h"):
        rel = path.relative_to(sdk / "bios")
        if not (dest / rel).exists():
            copy(path, dest / rel)
    copy(sdk / "kernel/va_list.c", dest / "va_list.c")
    copy(port / "pe64.c", dest / "pe64.c")
    commands = ["$(CC) -I../kernel -o pe64 pe64.c"]
    objects = []
    for path in (port / "uefi.files").read_text().split():
        if not (dest / path).exists():
            source = sdk / "bios" / path
            copy(source if source.exists() else src / "common" / path, dest / path)
        obj = Path(path).name.split(".asm")[0].removesuffix(".c") + ".o"
        if obj in objects:
            raise ValueError(obj)
        objects.append(obj)
        if path.endswith(".c"):
            commands.append("$(CC) -mno-sse -I. -Iinc -Ilibc-compat -DUEFI "
                            f"-DCOM_OUTPUT=1 -DE9_OUTPUT=1 -c -o {obj} {path}")
        else:
            commands.append(f"../nasm/nasm -f elf64 -DX86_64_TARGET -DUEFI -o {obj} {path}")
    subprocess.run(["patch", "-s", "-p1", "-i", port / "uefi.patch"], cwd=dest, check=True)
    (dest / "objects").write_text("".join(o + "\n" for o in objects))
    commands.append("./pe64")
    recipe(dest, commands)


with tempfile.TemporaryDirectory() as tmp:
    for archive, digest in (
        ("limine/limine-11.4.1.tar.gz", "25ce7ed70ad9878e5e68d47f76a314e87ec03498b45d083f24e303a4e7002f16"),
        ("picoefi/picoefi-f8a9b101.tar.gz", "7451be30884811599d8d2b7106c58455c1bc7c0d9c32f52bd36850299f43a35c"),
        ("nasm/nasm-2.10.09.tar.xz", "9ffd9f910c783ee798cf2986cec01ebeeb01ba0ecacef64d2d4bea927c41fbf2"),
    ):
        with tarfile.open(verified(archive, digest)) as tar:
            tar.extractall(tmp, filter="data")
    cross_compiler()
    assembler(Path(tmp) / "nasm-2.10.09")
    loader(Path(tmp) / "Limine-11.4.1")
    efi_loader(Path(tmp) / "Limine-11.4.1",
               Path(tmp) / "PicoEFI-f8a9b101530051eee98c4a6457ccbd91dfb5caa9")
