set -e
/devkit/sdk/bin/cc -Iinclude -o tls-probe probe.c libmbedtls.a libmbedx509.a libmbedcrypto.a
./tls-probe
