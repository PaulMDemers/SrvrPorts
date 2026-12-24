"""Exercise the staged libcurl against a disposable loopback HTTPS server."""
import argparse
import http.server
from pathlib import Path
import ssl
import subprocess
import tempfile
import threading

from stage import FLAGS, UNITS, stage


def build(work, mbed, *, cli=False):
    stage(work, cli=cli)
    flags = [arg.replace("../mbedtls/include", str(mbed / "include"))
             for arg in FLAGS.split()]
    objects = []
    for index, source in enumerate(UNITS):
        name = f"unit{index}.o"
        subprocess.run(["cc", "-std=gnu11", *flags, "-c", "-o", name, source],
                       cwd=work, check=True)
        objects.append(name)
    subprocess.run(["ar", "rcs", "libcurl.a", *objects], cwd=work, check=True)
    tls = [mbed / f"lib{name}.a" for name in ("mbedtls", "mbedx509", "mbedcrypto")]
    subprocess.run(["cc", "-Iinclude", "probe.c", "libcurl.a", *tls, "-o", "probe"],
                   cwd=work, check=True)
    return work / "probe"


def certificates(work):
    def openssl(*args):
        subprocess.run(["openssl", *args], cwd=work, check=True, capture_output=True)
    for name in ("ca", "untrusted"):
        openssl("req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", name + ".key", "-subj", "/CN=" + name, "-days", "2",
                "-addext", "basicConstraints=critical,CA:TRUE", "-out", name + ".pem")
    openssl("req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "server.key",
            "-out", "server.csr", "-subj", "/CN=localhost")
    (work / "extensions").write_text(
        "subjectAltName=DNS:localhost\nextendedKeyUsage=serverAuth\n")
    openssl("x509", "-req", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
            "-CAcreateserial", "-extfile", "extensions", "-days", "2", "-out", "server.pem")


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.received.append((self.command, self.path, self.headers.get("Accept"),
                                     self.headers.get("Content-Type"), body))
        response = b"reply\0" + body
        self.send_response(200 if self.path == "/demo" else 404)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    do_POST = do_GET


def exercise(work, probe, version):
    def request(code, *data, host="localhost", ca="ca.pem", path="/demo"):
        url = f"https://{host}:{server.server_port}{path}"
        result = subprocess.run([probe, url, ca, *data], timeout=15, cwd=work, capture_output=True)
        if result.returncode != code:
            raise RuntimeError(f"{url}, {ca}: expected {code}, got {result!r}")
        if code:
            assert f"CURL_ERROR {code} ".encode() in result.stderr
        else:
            assert result.stdout == (b"reply\0" + (data[0].encode() if data else b"")
                                     + b"\nHTTP 200 application/octet-stream\n")

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = context.maximum_version = version
    context.load_cert_chain(work / "server.pem", work / "server.key")
    with http.server.HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.received = []
        server.socket = context.wrap_socket(server.socket, server_side=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            request(0)
            request(0, "payload")
            request(22, path="/missing")
            request(60, host="127.0.0.1")
            request(60, ca="untrusted.pem")
            mime = "application/octet-stream"
            assert server.received == [("GET", "/demo", mime, None, b""),
                                       ("POST", "/demo", mime, mime, b"payload"),
                                       ("GET", "/missing", mime, None, b"")]
        finally:
            server.shutdown()
            worker.join()
    print(f"libcurl {version.name} GET POST HTTP errors CA and host checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mbedtls", type=Path, help="Linux Mbed TLS include/ and three .a files")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        binary = build(work, args.mbedtls.resolve())
        certificates(work)
        for version in (ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3):
            exercise(work, binary, version)
