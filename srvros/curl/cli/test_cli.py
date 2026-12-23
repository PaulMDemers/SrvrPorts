"""Replay the native curl command build and test against loopback HTTPS."""

import argparse
import http.server
from pathlib import Path
import shlex
import ssl
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
PORTS = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from test_host import build, certificates, Handler


class DownloadHandler(Handler):
    def handle(self):
        # A peer may close the TLS connection before sending an HTTP request.
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path not in ("/redirect", "/downgrade"):
            return super().do_GET()
        self.server.received.append((self.command, self.path))
        self.send_response(302)
        target = "/demo" if self.path == "/redirect" else "http://localhost/demo"
        self.send_header("Location", target)
        self.send_header("Content-Length", "0")
        self.end_headers()


def build_cli(work, mbed, unpack):
    system = work / "sdk/system"
    system.mkdir(parents=True)
    (system / "mbedtls").symlink_to(mbed, target_is_directory=True)
    # Build the same libcurl profile and verify the release digest before unpack.
    build(system / "curl", mbed, cli=True)
    script = (system / "curl/cli.sh").read_text()
    assert script == (HERE / "build.sh").read_text()
    assert not (system / "curl/src/tool_hugehelp.c").exists()
    for line in script.splitlines():
        expanded = line.replace("$cc", "/build/sdk/net/cc")
        expanded = expanded.replace("$library", "../../sdk/system/curl")
        expanded = expanded.replace("$tls", "../../sdk/system/mbedtls")
        expanded = expanded.replace("$adapter", "/out/ports/srvros/curl/cli/main.c")
        assert len(expanded.replace("$command", "/build/curl")) <= 255
        assert len(line.split()) <= 16
    script = script.replace("cc=/build/sdk/net/cc", "cc=cc")
    script = script.replace("$cc ", "$cc -std=gnu11 ")
    (work / "unpack").symlink_to(unpack)
    script = script.replace("/build/", shlex.quote(str(work)) + "/")
    script = script.replace("/out/ports/", shlex.quote(str(PORTS)) + "/")
    result = subprocess.run(["sh"], cwd=work, input=script, text=True,
                            stdout=subprocess.PIPE, check=True)
    assert "curl 8.24.0 (x86_64-srvros) libcurl/8.24.0 mbedTLS/3.6.8" in result.stdout
    assert "Protocols: http https" in result.stdout
    print(result.stdout, end="")
    assert list((work / "curl-src").iterdir()) == [work / "curl-src/src"]
    # The image rebuild must run offline using only the staged sources.
    (work / "unpack").unlink()
    onboard = subprocess.run(["sh", "-s", "onboard"], cwd=work, input=script, text=True,
                             stdout=subprocess.PIPE, check=True)
    assert onboard.stdout.strip() == result.stdout[result.stdout.index("curl 8.24.0"):].strip()
    assert b"/etc/ssl/certs/ca-certificates.crt" in (system / "curl/curl").read_bytes()


def exercise(work, program, version):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = context.maximum_version = version
    context.load_cert_chain(work / "server.pem", work / "server.key")
    with http.server.HTTPServer(("127.0.0.1", 0), DownloadHandler) as server:
        server.received = []
        server.socket = context.wrap_socket(server.socket, server_side=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def fetch(code, *options, path="/demo", host="localhost", env=None):
            url = f"https://{host}:{server.server_port}{path}"
            result = subprocess.run([work / program, "-q", "-fsSL", "--proto", "=https",
                                     *options, url], env=env or {}, cwd=work, timeout=15,
                                    capture_output=True)
            assert result.returncode == code, result
            return result.stdout

        try:
            assert fetch(0, "--cacert", "ca.pem") == b"reply\0"
            assert fetch(0, env={"SSL_CERT_FILE": "ca.pem"}) == b"reply\0"
            assert fetch(0, "-o", "download", env={"CURL_CA_BUNDLE": "ca.pem"}) == b""
            assert (work / "download").read_bytes() == b"reply\0"
            (work / "download").unlink()
            assert fetch(0, "--cacert", "ca.pem", path="/redirect") == b"reply\0"
            fetch(1, "--cacert", "ca.pem", path="/downgrade")
            fetch(22, "--cacert", "ca.pem", path="/missing")
            fetch(60, "--cacert", "untrusted.pem", "-o", "download")
            fetch(60, "--cacert", "ca.pem", host="127.0.0.1")
            assert not (work / "download").exists()
            assert [r[:2] for r in server.received] == [("GET", "/demo")] * 3 + [
                ("GET", "/redirect"), ("GET", "/demo"), ("GET", "/downgrade"),
                ("GET", "/missing")]
        finally:
            server.shutdown()
            worker.join()
    print(f"{program} {version.name} download, HTTP status and certificate checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mbedtls", type=Path, help="host Mbed TLS headers and three static libraries")
    parser.add_argument("unpack", type=Path, help="host build of the SrvrOS unpack command")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        build_cli(work, args.mbedtls.resolve(), args.unpack.resolve())
        certificates(work)
        for program in ("curl", "sdk/system/curl/curl"):
            for version in (ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3):
                exercise(work, program, version)
