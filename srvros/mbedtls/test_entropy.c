/* SPDX-License-Identifier: Apache-2.0
 * Test only the OS interface. None of these mocks enter the guest build. */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/random.h>
#include <time.h>
#include "mbedtls/entropy.h"
#include "entropy_poll.h"

static int calls, waits;
enum test { PARTIAL, INTERRUPTED, STARVED, EMPTY, FAILURE };
static enum test scenario;

ssize_t __wrap_getrandom(void *buf, size_t size, unsigned flags)
{
    assert(flags == GRND_RANDOM);
    ++calls;
    if (scenario == STARVED || (scenario == PARTIAL && calls == 1)) {
        errno = EAGAIN;
        return -1;
    }
    if (scenario == INTERRUPTED && calls == 1) {
        errno = EINTR;
        return -1;
    }
    if (scenario == EMPTY) return 0;
    if (scenario == FAILURE && calls == 2) {
        errno = EIO;
        return -1;
    }
    if (size > 3) size = 3;
    memset(buf, 0x42, size);
    return (ssize_t)size;
}

int __wrap_nanosleep(const struct timespec *delay, struct timespec *left)
{
    (void)left;
    assert(delay->tv_sec == 0 && delay->tv_nsec > 0);
    ++waits;
    return 0;
}

int main(void)
{
    unsigned char buf[17];
    for (scenario = PARTIAL; scenario <= FAILURE; ++scenario) {
        size_t n = 99;
        memset(buf, 0, sizeof buf);
        calls = waits = 0;
        int rc = mbedtls_hardware_poll(NULL, buf, sizeof buf, &n);
        if (scenario == PARTIAL || scenario == INTERRUPTED) {
            assert(!rc && n == sizeof buf && calls == 7);
            assert(waits == (scenario == PARTIAL));
            for (size_t i = 0; i < n; ++i) assert(buf[i] == 0x42);
        } else {
            assert(rc == MBEDTLS_ERR_ENTROPY_SOURCE_FAILED && n == 0);
            assert(calls == (scenario == STARVED ? 101 : scenario == EMPTY ? 1 : 2));
            for (size_t i = 0; i < sizeof buf; ++i) assert(!buf[i]);
        }
    }
    puts("Entropy checks passed");
    return 0;
}
