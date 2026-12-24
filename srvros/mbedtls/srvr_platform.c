/* SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <sys/random.h>
#include <time.h>
#include "mbedtls/entropy.h"
#include "mbedtls/platform_util.h"
#include "entropy_poll.h"

/* On SrvrOS only GRND_RANDOM requires hardware or virtio entropy.
 * Never fall back to a best-effort read. */
int mbedtls_hardware_poll(void *data, unsigned char *out, size_t len, size_t *olen)
{
    size_t got = 0;
    unsigned retries = 0;
    const struct timespec delay = { 0, 10000000 };
    (void) data;
    *olen = 0;
    while (got < len) {
        ssize_t n = getrandom(out + got, len - got, GRND_RANDOM);
        if (n > 0) {
            got += (size_t) n;
        } else if (n < 0 && (errno == EAGAIN || errno == EINTR) && retries < 100) {
            ++retries;
            if (errno == EAGAIN) nanosleep(&delay, NULL);
        } else {
            mbedtls_platform_zeroize(out, got);
            return MBEDTLS_ERR_ENTROPY_SOURCE_FAILED;
        }
    }
    *olen = got;
    return 0;
}

mbedtls_ms_time_t mbedtls_ms_time(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) return -1;
    return (mbedtls_ms_time_t) now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

struct tm *mbedtls_platform_gmtime_r(const mbedtls_time_t *when, struct tm *out)
{
    if (*when == (mbedtls_time_t) -1) return NULL;
    return gmtime_r(when, out);
}
