"""Build the port on Linux and test both TLS versions over private socket pairs."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

sys.dont_write_bytecode = True
import stage

HERE = Path(__file__).resolve().parent
PEM = serialization.Encoding.PEM
NAME = "build.example.test"


def generate(directory):
    now = datetime.now(timezone.utc)

    def issue(name, issuer=None, kind="ca", start=-1, end=1):
        key = (rsa.generate_private_key(public_exponent=65537, key_size=2048)
               if kind == "rsa" else ec.generate_private_key(ec.SECP256R1()))
        dn = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
        cert = (x509.CertificateBuilder().subject_name(dn)
                .issuer_name(issuer[1].subject if issuer else dn)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now + timedelta(days=start))
                .not_valid_after(now + timedelta(days=end))
                .add_extension(x509.BasicConstraints(ca=kind == "ca", path_length=None),
                               critical=True))
        if kind != "ca":
            cert = (cert.add_extension(x509.SubjectAlternativeName([x509.DNSName(NAME)]),
                                       critical=False)
                    .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
                                   critical=False))
        return key, cert.sign(issuer[0] if issuer else key, hashes.SHA256())

    root = issue("Test Root")
    intermediate = issue("Test Issuer", root)
    (directory / "ca.pem").write_bytes(root[1].public_bytes(PEM))
    (directory / "other.pem").write_bytes(issue("Other Root")[1].public_bytes(PEM))
    for name, kind, dates in (("rsa", "rsa", (-1, 1)), ("ec", "ec", (-1, 1)),
                              ("expired", "ec", (-3, -2)), ("future", "ec", (2, 3))):
        key, leaf = issue(NAME, intermediate, kind, *dates)
        (directory / (name + ".pem")).write_bytes(
            leaf.public_bytes(PEM) + intermediate[1].public_bytes(PEM))
        (directory / (name + ".key")).write_bytes(
            key.private_bytes(PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))


def handshake(probe, directory, version, leaf, root="ca.pem", hostname=NAME, flags=0):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ctx.maximum_version = version
    ctx.num_tickets = 0
    ctx.load_cert_chain(directory / (leaf + ".pem"), directory / (leaf + ".key"))
    server, client = socket.socketpair()
    server.settimeout(10)
    with server, client, subprocess.Popen([probe, directory / root, hostname], stdin=client,
                                           stdout=client, stderr=subprocess.PIPE) as child:
        client.close()
        try:
            with ctx.wrap_socket(server, server_side=True) as stream:
                assert not flags
                assert stream.version() == ("TLSv1.2" if version == ssl.TLSVersion.TLSv1_2
                                            else "TLSv1.3")
                assert stream.recv(1) == b""
        except ssl.SSLError:
            if not flags:
                raise
        finally:
            server.close()
            diagnostics = child.communicate(timeout=10)[1].decode()
        if flags:
            assert child.returncode == 1 and f"verify flags {flags}\n" in diagnostics, diagnostics
        else:
            assert child.returncode == 0 and "verified TLSv1." in diagnostics, diagnostics


def verify(probe, directory):
    subprocess.run([probe], check=True, timeout=10)
    for version in (ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3):
        handshake(probe, directory, version, "ec")
        handshake(probe, directory, version, "rsa")
        handshake(probe, directory, version, "ec", hostname="other.example.test", flags=4)
        handshake(probe, directory, version, "ec", root="other.pem", flags=8)
        handshake(probe, directory, version, "expired", flags=1)
        handshake(probe, directory, version, "future", flags=512)
    print("Verified TLS 1.2/1.3 chains and rejected wrong names, untrusted, expired and future certificates")


def build(dest):
    stage.stage(dest)
    script = (dest / "build.sh").read_text().replace("/devkit/sdk/bin/cc", "cc")
    subprocess.run(["sh"], input=script.replace("/fat/bin/ar", "ar"), text=True, cwd=dest,
                   check=True)
    subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-Iinclude", "-o", "tls-probe",
                    "probe.c", "libmbedtls.a", "libmbedx509.a", "libmbedcrypto.a"],
                   cwd=dest, check=True)
    subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-Iinclude", "-Ilibrary",
                    "-o", "test-entropy", HERE / "test_entropy.c", "libmbedcrypto.a",
                    "-Wl,--wrap=getrandom,--wrap=nanosleep"], cwd=dest, check=True)
    subprocess.run([dest / "test-entropy"], check=True, timeout=5)
    return dest / "tls-probe"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        probes = [Path(p).resolve() for p in sys.argv[1:]] or [build(directory)]
        generate(directory)
        for executable in probes:
            verify(executable, directory)
