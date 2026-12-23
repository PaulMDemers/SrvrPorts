# libcurl 8.24.0 for SrvrOS

The unmodified [curl source release](https://curl.se/download/curl-8.24.0.tar.xz)
in `upstream/curl` has SHA-256
`fc2186817a3966cc99567da5d7284bcd5ed0538d654a634f666ebeeeebe4b174`.
The [release signature](https://curl.se/download/curl-8.24.0.tar.xz.asc)
verified against [Daniel Stenberg's public key](https://daniel.haxx.se/mykey.asc)
with fingerprint `27EDEAF22F3ABCEB50DB9A125CC908FDB71E12C2`.
See COPYING in the archive, upstream directory and staged tree for the curl license.

## Profile

This static HTTP/1.1 library uses Mbed TLS 3.6, the SDK socket API and
synchronous IPv4 DNS via `getaddrinfo`. The public header patch imports
`sys/select.h` for the SrvrOS `fd_set`. The configuration in
`curl_config.h` and source list in `units.txt` select the enabled code.
TinyCC combines up to six source files per relocatable object to stay
within the guest shell limits. Use a fresh staging directory when the
source list changes.

The tested scope is the easy API for GET and in-memory POST, response
callbacks, HTTP status and content type, and caller-supplied headers.
Use an explicit CA file. No CA bundle ships with this port. The diagnostic
requires HTTPS, validates both the certificate chain and hostname, and
disables proxies and redirects. The library also supports plain HTTP.
The configuration omits IPv6, asynchronous DNS, HTTP/2, HTTP/3, compression
libraries, cookies, multipart MIME and non-HTTP protocols.
Use single-threaded callers. A synchronous resolver can outlast libcurl
timeouts when `CURLOPT_NOSIGNAL` is enabled.

The self-hosted image also builds the [curl command](cli/PORT.md) with
this library and uses the system CA bundle by default. Its staging step
adds `--cli` to include the command sources and adapter.

## Build

From the SrvrOS root, stage the sibling trees for the development disk.

```sh
python3 ports/srvros/mbedtls/stage.py build/ports/mbedtls
python3 ports/srvros/curl/stage.py build/ports/curl
```

Inside SrvrOS after staging the SDK compiler, run

```sh
cd /devkit/sdk/mbedtls
/fat/bin/sh build.sh
cd /devkit/sdk/curl
/fat/bin/sh build.sh
/devkit/sdk/bin/cc -Iinclude -o probe probe.c libcurl.a ../mbedtls/libmbedtls.a ../mbedtls/libmbedx509.a ../mbedtls/libmbedcrypto.a
```

Link applications against these four static archives in the same order.
Run `./probe HTTPS_URL CA.pem` for GET or append a data argument for POST.
The probe requests `application/octet-stream` and uses that content type
when sending data. It prints the response body, HTTP status and content
type. A 2xx response returns zero. Other HTTP statuses return 22.
Transport failures print `CURL_ERROR` and the libcurl error number.
Use a valid clock for certificate checks.

## Validation

For the Linux test supply a directory containing `include/mbedtls`,
`include/psa` and the three host-built Mbed TLS archives from this profile.

```sh
python3 -B ports/srvros/curl/test_host.py build/ports/mbedtls-linux
```

The test uses the host C compiler, ar and OpenSSL CLI. It builds the staged
sources, creates temporary certificates and runs only against a loopback
server. TLS 1.2 and TLS 1.3 each passed GET, POST, binary response content,
request headers and a 404 check. A different CA and an incorrect hostname
each returned 60 without sending an HTTP request.

The mapped SDK TinyCC and the SrvrOS ar port produced libcurl.a and linked
the probe as a static SrvrOS x86-64 ELF. Baselines were SrvrOS
`ed685b4dd9d28e80218e28a98715251a8b56b89a` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` with local development
changes. These checks cover cross-compilation and Linux behavior.

The December 22 Q35 UEFI guest also built libcurl with its own TinyCC and
archiver. The probe rejected an unrelated trust root and a wrong host
with status 60 and completed a verified HTTPS GET. Git used the library
for discovery, upload-pack and receive-pack. The matched OS checkout
has the fixture and guest checks in `tools/git_https_smoke.py`.

The Git 2.56.1 profile also exercised Basic authentication with
`CURLOPT_USERNAME` and `CURLOPT_PASSWORD` over verified HTTPS. Discovery
and pack transfers passed on a private GitHub repository in the UEFI
guest. See the [Git profile](../git/PORT.md#optional-smart-https-client).
