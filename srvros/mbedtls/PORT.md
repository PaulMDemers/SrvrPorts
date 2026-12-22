# Mbed TLS 3.6.8 LTS for SrvrOS

This static client build supports TLS 1.2 and 1.3, SNI, ALPN, PEM and DER
certificates, and X.509 validation with RSA and ECDSA. Applications supply
the transport and trusted roots. There is no built-in CA bundle. Server TLS,
DTLS, pre-shared keys, persistent PSA storage, hardware-specific assembly,
the socket helper module and multithreaded use are outside this profile.

## Source and native build

The unmodified [upstream release](https://github.com/Mbed-TLS/mbedtls/releases/tag/mbedtls-3.6.8)
is under `ports/upstream/mbedtls` with its published SHA-256. Upstream
announces 28 March 2027 as the end of the 3.6 branch's support window.
Review newer supported releases before then. The archive includes the
generated C files, the original notices and full license terms under
Apache-2.0 OR GPL-2.0-or-later.

From the SrvrOS checkout run `python3 ports/srvros/mbedtls/stage.py DEST`.
It verifies the archive, copies the library sources, headers and LICENSE,
appends `profile.h` to the staged config, and adds the SrvrOS entropy and
clock callbacks. GCC and TinyCC callers must use the same staged headers.
The generated recipe follows the upstream static library lists, omits
unused modules and batches the archive commands for the SrvrOS shell.

Inside the staged directory in SrvrOS run

```sh
sh build.sh
sh smoke.sh
```

The build uses `/devkit/sdk/bin/cc` and `/fat/bin/ar`. Include `DEST/include`
and link `DEST/libmbedtls.a DEST/libmbedx509.a DEST/libmbedcrypto.a` in
that order. The smoke test initializes PSA and CTR_DRBG and generates a
ClientHello without opening a network connection. Expect `MBEDTLS_LIBS_OK`
and `MBEDTLS_CLIENT_HELLO_OK`. This offline check stops before peer
verification.

## Runtime requirements

Use a working UTC real-time clock and an entropy-capable kernel. The
sole configured entropy callback uses `getrandom(..., GRND_RANDOM)`, which
requests virtio RNG or hardware entropy on SrvrOS. It accepts partial
reads and retries transient failures up to 100 times with 10 ms pauses
on EAGAIN. Empty, failed or exhausted reads stop seeding. There is no
best-effort fallback. The monotonic clock supplies elapsed milliseconds.
The platform UTC conversion rejects an unavailable wall clock.

Initialize PSA before setting up TLS. Supply a trusted CA chain, request
`MBEDTLS_SSL_VERIFY_REQUIRED`, set the expected hostname with
`mbedtls_ssl_set_hostname` and check handshake success and the verification
result before sending application data. See `probe.c` for the API sequence.
The platform profile preserves upstream certificate verification and time
checks. Trust anchor maintenance remains the application's responsibility.

## Validation

On Linux, run `python3 ports/srvros/mbedtls/test_host.py` with Python's
`cryptography` package, TLS 1.3 support, a C compiler and GNU ar. It builds
the staged sources and exercises short entropy reads, interruption, temporary
unavailability, permanent failure and zero-byte reads. An in-process test
server uses local socket pairs and ephemeral certificates. Both TLS versions
must accept valid EC and RSA leafs through an intermediate and reject wrong
hostnames, unrelated trust roots, expired certificates and future validity
dates. Tests use no public network or persistent test keys.

The Linux tests passed. A matched TinyCC cross-build produced all three
archives and linked a static SrvrOS probe. The same TinyCC objects relinked
with Linux ABI adapters passed both TLS versions and the verification
failure cases. That harness exercises compiled library code separately
from the SrvrOS kernel and native networking.

In the December 22 Q35 UEFI guest, the source build passed
`MBEDTLS_LIBS_OK` and `MBEDTLS_CLIENT_HELLO_OK`. Using virtio RNG and
the guest clock, the linked libcurl client rejected an unrelated trust
root and a wrong host, then completed a verified GET. Git exchanged packs
over this same stack. See the matched OS `tools/git_https_smoke.py`.
