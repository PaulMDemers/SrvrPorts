/* This libcurl profile has no compiled-in CA path. Set the CLI default
 * without overriding curl's explicit --cacert or environment settings. */
#include <stdio.h>
#include <stdlib.h>

int curl_main(int argc, char **argv);

int main(int argc, char **argv)
{
    if (!getenv("CURL_CA_BUNDLE") && !getenv("SSL_CERT_FILE") && !getenv("SSL_CERT_DIR") &&
        setenv("CURL_CA_BUNDLE", "/etc/ssl/certs/ca-certificates.crt", 0)) {
        fprintf(stderr, "curl: cannot select system CA bundle\n");
        return 2;
    }
    return curl_main(argc, argv);
}
