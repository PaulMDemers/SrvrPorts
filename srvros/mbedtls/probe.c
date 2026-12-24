/* SPDX-License-Identifier: Apache-2.0
 * With no arguments, generate a ClientHello and stop before receiving data.
 * For the host integration test, use the supplied root and socket on stdin/stdout. */
#include <stdio.h>
#include <time.h>
#include <unistd.h>
#include "mbedtls/ctr_drbg.h"
#include "mbedtls/entropy.h"
#include "mbedtls/error.h"
#include "mbedtls/ssl.h"
#include "psa/crypto.h"

static size_t hello_bytes;
static int send_bytes(void *live, const unsigned char *buf, size_t len)
{
    if (live) return (int)write(1, buf, len);
    hello_bytes += len;
    return (int)len;
}

static int receive_bytes(void *live, unsigned char *buf, size_t len)
{
    return live ? (int)read(0, buf, len) : MBEDTLS_ERR_SSL_WANT_READ;
}

#define CHECK(call) do { rc = (call); if (rc != 0) goto done; } while (0)

int main(int argc, char **argv)
{
    mbedtls_entropy_context entropy;
    mbedtls_ctr_drbg_context rng;
    mbedtls_ssl_context ssl;
    mbedtls_ssl_config conf;
    mbedtls_x509_crt ca;
    char error[192];
    int rc;
    if (argc != 1 && argc != 3) return 2;
    if (time(NULL) == (time_t)-1) {
        fputs("Mbed TLS requires a working real-time clock\n", stderr);
        return 1;
    }
    mbedtls_entropy_init(&entropy);
    mbedtls_ctr_drbg_init(&rng);
    mbedtls_ssl_init(&ssl);
    mbedtls_ssl_config_init(&conf);
    mbedtls_x509_crt_init(&ca);
    CHECK(psa_crypto_init());
    CHECK(mbedtls_ctr_drbg_seed(&rng, mbedtls_entropy_func, &entropy, NULL, 0));
    CHECK(mbedtls_ssl_config_defaults(&conf, MBEDTLS_SSL_IS_CLIENT,
                                      MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT));
    mbedtls_ssl_conf_rng(&conf, mbedtls_ctr_drbg_random, &rng);
    mbedtls_ssl_conf_authmode(&conf, MBEDTLS_SSL_VERIFY_REQUIRED);
    if (argc == 3) CHECK(mbedtls_x509_crt_parse_file(&ca, argv[1]));
    mbedtls_ssl_conf_ca_chain(&conf, &ca, NULL);
    CHECK(mbedtls_ssl_setup(&ssl, &conf));
    CHECK(mbedtls_ssl_set_hostname(&ssl, argc == 3 ? argv[2] : "localhost"));
    mbedtls_ssl_set_bio(&ssl, argc == 3 ? &ssl : NULL, send_bytes, receive_bytes, NULL);
    rc = mbedtls_ssl_handshake(&ssl);
    if (argc == 1) {
        if (rc == MBEDTLS_ERR_SSL_WANT_READ && hello_bytes) {
            puts("MBEDTLS_CLIENT_HELLO_OK");
            rc = 0;
        } else if (rc == 0) rc = -1;
    } else if (rc == 0 && mbedtls_ssl_get_verify_result(&ssl) == 0) {
        fprintf(stderr, "verified %s\n", mbedtls_ssl_get_version(&ssl));
        (void)mbedtls_ssl_close_notify(&ssl);
    } else {
        fprintf(stderr, "verify flags %u\n", (unsigned)mbedtls_ssl_get_verify_result(&ssl));
        if (rc == 0) rc = -1;
    }
done:
    if (rc) {
        mbedtls_strerror(rc, error, sizeof(error));
        fprintf(stderr, "Mbed TLS %d: %s\n", rc, error);
    }
    mbedtls_ssl_free(&ssl);
    mbedtls_ssl_config_free(&conf);
    mbedtls_x509_crt_free(&ca);
    mbedtls_ctr_drbg_free(&rng);
    mbedtls_entropy_free(&entropy);
    mbedtls_psa_crypto_free();
    return rc ? 1 : 0;
}
