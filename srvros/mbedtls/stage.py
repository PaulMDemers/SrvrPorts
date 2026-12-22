"""Stage the Mbed TLS 3.6 LTS release for the native SrvrOS compiler."""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import sys
import tarfile

HERE = Path(__file__).resolve().parent
NAME = "mbedtls-3.6.8"
ARCHIVE = HERE.parents[1] / "upstream/mbedtls" / (NAME + ".tar.bz2")
SHA256 = "bc54b818e87f49c0b3281dd85d24adaede0e63b4e822e3fbd49c005a38b9595b"
OMIT = set("""aesni aesce padlock ecjpake lmots lms nist_kw timing
    memory_buffer_alloc psa_its_file psa_crypto_storage x509_create
    x509_csr x509write x509write_crt x509write_csr ssl_tls12_server
    ssl_tls13_server net_sockets ssl_cache ssl_cookie ssl_ticket""".split())


def recipes(makefile):
    cc = "/devkit/sdk/bin/cc"
    lines = ["set -e"]
    index = 0
    for section, name in (("CRYPTO", "crypto"), ("X509", "x509"), ("TLS", "tls")):
        lines.append(f"echo MBEDTLS_BUILD_{section}")
        objects = makefile.split(f"OBJS_{section}=", 1)[1].split("#", 1)[0]
        units = re.findall(r"([a-z0-9_]+)\.o\b", objects)
        if not units:
            raise SystemExit("missing release object list for " + section)
        if section == "CRYPTO":
            units.append("srvr_platform")
        files = []
        for unit in units:
            if unit in OMIT:
                continue
            obj = f"m{index}.o"
            lines.append(f"{cc} -Iinclude -Ilibrary -c -o {obj} library/{unit}.c")
            files.append(obj)
            index += 1
        for i in range(0, len(files), 12):
            lines.append(f"/fat/bin/ar rcs libmbed{name}.a " + " ".join(files[i:i+12]))
    lines.append("echo MBEDTLS_LIBS_OK")
    if any(len(s) >= 256 or len(s.split()) > 16 for s in lines):
        raise SystemExit("Mbed TLS recipe exceeds guest shell limits")
    return "\n".join(lines) + "\n"


def stage(dest):
    if sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        raise SystemExit("Mbed TLS release digest mismatch")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE) as archive:
        for member in archive:
            if not member.isfile():
                continue
            path = Path(member.name).relative_to(NAME)
            if ".." in path.parts:
                raise SystemExit("unexpected Mbed TLS path")
            if str(path) == "library/Makefile":
                (dest / "build.sh").write_text(recipes(archive.extractfile(member).read().decode()))
            elif str(path) == "LICENSE" or (path.parts[0] in ("include", "library")
                                           and path.suffix in (".c", ".h")):
                target = dest / path
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(archive.extractfile(member).read())
    with (dest / "include/mbedtls/mbedtls_config.h").open("a") as out:
        out.write("\n" + (HERE / "profile.h").read_text())
    shutil.copyfile(HERE / "srvr_platform.c", dest / "library/srvr_platform.c")
    for name in ("smoke.sh", "probe.c"):
        shutil.copyfile(HERE / name, dest / name)


if __name__ == "__main__":
    stage(Path(sys.argv[1]).resolve())
