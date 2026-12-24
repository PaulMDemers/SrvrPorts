# curl 8.24.0 command for SrvrOS

The command uses the unmodified `src/` tree from the release pinned in
[the libcurl manifest](../PORT.md). The same release supplies the curl
headers, configuration and static library in the network SDK. The curlx
helper functions come from that library. See `upstream/curl/COPYING` for
the license. The CLI build follows `src/Makefile.inc` and omits the
optional embedded manual. `main.c` selects the system CA bundle before
calling the upstream entry point.

## Self-hosted image

The image includes `/fat/bin/curl`. Set `URL` to the HTTPS release URL
and use a fresh output path.

```sh
/fat/bin/curl -q --version
/fat/bin/curl -q -fsSL --proto =https -o /build/release.tar.xz "$URL"
```

The image build runs `sh cli.sh onboard` in `/build/sdk/system/curl`
after building libcurl. It uses the staged sources and prints
`SELFHOST_CURL_HTTPS` after the version check. Running the installed
command requires no SDK build or source checkout.

## Standalone native build

After the native network SDK build, ensure `/build/unpack` supports
`--subtree` and that `/build/curl-src` is free. The recipe reads the
pinned release in `/out/ports/upstream/curl`, extracts the command sources,
and builds with `/build/sdk/net/cc`. It links `libcurl.a` from
`/build/sdk/system/curl` and the three Mbed TLS archives from
`/build/sdk/system/mbedtls`. Use the SrvrOS shell.

```sh
sh /out/ports/srvros/curl/cli/build.sh
/build/curl -q --version
/build/curl -q -fsSL --proto =https -o /build/release.tar.xz "$URL"
```

## Download behavior

Both download commands ignore user curl configuration, follow HTTPS
redirects, reject HTTP error statuses and write the response to the
named file. Check exit
status and the expected release digest before use. Interrupted downloads
can leave partial output. Without `--proto =https`, the upstream command
also supports plain HTTP.

The default trust file is `/etc/ssl/certs/ca-certificates.crt`. Explicit
`--cacert` and curl's normal environment overrides take precedence. TLS
requires a valid clock and entropy. The supported download profile uses
IPv4 and HTTP/1.1. Options for features omitted by the underlying libcurl
profile may still appear in upstream help.

## Validation

Run the host test from the matched SrvrOS checkout. Provide Linux Mbed TLS
headers and archives as in the [library test](../PORT.md#validation), and
the host build of `unpack`. The example assumes local dependencies in
`build/native-prep` and `build/ports/mbedtls-linux`.

```sh
python3 tools/portkit/unpack/test_unpack.py --output build/foundation/unpack/unpack
python3 -B ports/srvros/curl/cli/test_cli.py build/ports/mbedtls-linux build/foundation/unpack/unpack
```

The test rebuilds the pinned library and both variants of the command,
then runs a loopback HTTPS server with temporary certificates for TLS 1.2
and 1.3. It checks stdout, file contents, HTTPS redirects, refusal of a
redirect to HTTP, HTTP 404 with `-f` (exit 22), wrong CA and wrong hostname
(exit 60). The two certificate failures must send no HTTP requests.

For a separate guest check, run the native build, confirm the version
reports curl and libcurl 8.24.0 with Mbed TLS 3.6.8, then exercise the
download command against a known fixture and compare file contents.
Repeat with `--cacert` pointing at an unrelated CA and check exit 60.
