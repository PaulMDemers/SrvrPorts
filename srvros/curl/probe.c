/* Minimal HTTPS diagnostic, using libcurl's easy API. */
#include <stdio.h>
#include <string.h>
#include <curl/curl.h>

static size_t receive(char *data, size_t size, size_t count, void *stream)
{
    return fwrite(data, 1, size * count, (FILE *)stream);
}

static CURLcode request(CURL *handle, char **args, struct curl_slist **headers)
{
    CURLcode rc;
    long status = 0;
    char *type = NULL;
#define CHECK(call) do { rc = (call); if (rc != CURLE_OK) return rc; } while (0)
#define SET(name, value) CHECK(curl_easy_setopt(handle, CURLOPT_ ## name, value))
    SET(URL, args[1]);
    SET(PROTOCOLS_STR, "https");
    SET(PROXY, "");
    SET(NOSIGNAL, 1L);
    SET(FOLLOWLOCATION, 0L);
    SET(CONNECTTIMEOUT, 20L);
    SET(TIMEOUT, 60L);
    SET(CAINFO, args[2]);
    SET(SSL_VERIFYPEER, 1L);
    SET(SSL_VERIFYHOST, 2L);
    SET(WRITEFUNCTION, receive);
    SET(WRITEDATA, stdout);
    *headers = curl_slist_append(NULL, "Accept: application/octet-stream");
    if (!*headers) return CURLE_OUT_OF_MEMORY;
    if (args[3]) {
        struct curl_slist *list = curl_slist_append(*headers,
            "Content-Type: application/octet-stream");
        if (!list) return CURLE_OUT_OF_MEMORY;
        *headers = list;
        SET(POSTFIELDSIZE, (long)strlen(args[3]));
        SET(POSTFIELDS, args[3]);
    }
    SET(HTTPHEADER, *headers);
    CHECK(curl_easy_perform(handle));
    CHECK(curl_easy_getinfo(handle, CURLINFO_RESPONSE_CODE, &status));
    CHECK(curl_easy_getinfo(handle, CURLINFO_CONTENT_TYPE, &type));
    printf("\nHTTP %ld %s\n", status, type ? type : "");
    return status >= 200 && status < 300 ? CURLE_OK : CURLE_HTTP_RETURNED_ERROR;
}

int main(int argc, char **argv)
{
    if (argc != 3 && argc != 4) {
        fputs("usage: probe HTTPS_URL CA.pem [DATA]\n", stderr);
        return 2;
    }
    CURLcode rc = curl_global_init(CURL_GLOBAL_DEFAULT);
    if (rc == CURLE_OK) {
        struct curl_slist *headers = NULL;
        CURL *handle = curl_easy_init();
        rc = handle ? request(handle, argv, &headers) : CURLE_FAILED_INIT;
        curl_easy_cleanup(handle);
        curl_slist_free_all(headers);
        curl_global_cleanup();
    }
    if (rc != CURLE_OK)
        fprintf(stderr, "CURL_ERROR %d %s\n", (int)rc, curl_easy_strerror(rc));
    return (int)rc;
}
