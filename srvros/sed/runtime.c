#include "profile.h"

#include <errno.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <srvros/sys.h>

#define HEAP_LIMIT (16u * 1024u * 1024u)
#define OUTPUT_LIMIT (1024u * 1024u)
#define PAGE_SIZE 4096u

extern int __posix_signal_dispatch_pending(void);
long __real_srv_sbrk(int64_t increment, uint64_t *previous_out);

static volatile sig_atomic_t pending_signal;
#ifdef SRV_GSED_DIAGNOSTIC
static uint64_t heap_limit = HEAP_LIMIT;
static uint64_t high_water;
static int pause_substitution;
static int report_heap;
#endif

static void record_signal(int sig) {
    if (!pending_signal) pending_signal = sig;
}

void gsed_runtime_init(void) {
#ifdef SRV_GSED_DIAGNOSTIC
    const char *limit = getenv("SRV_GSED_MAX_HEAP");
    const char *pause = getenv("SRV_GSED_PAUSE");
    const char *report = getenv("SRV_GSED_HEAP");
    if (limit && !strcmp(limit, "0")) heap_limit = 0;
    pause_substitution = pause && !strcmp(pause, "1");
    report_heap = report && !strcmp(report, "1");
#endif
    struct sigaction action = {0};
    action.sa_handler = record_signal;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGINT, &action, NULL) || sigaction(SIGTERM, &action, NULL)) {
        fprintf(stderr, "gsed: signal setup: %s\n", strerror(errno));
        exit(4);
    }
}

void gsed_poll(void) {
    int saved = errno;
    (void)__posix_signal_dispatch_pending();
    errno = saved;
    if (pending_signal) _exit(128 + pending_signal);
}

void gsed_checkpoint(void) {
    static unsigned steps;
    if (++steps == 1024) {
        steps = 0;
        gsed_poll();
    }
}

void gsed_substitution_progress(void) {
#ifdef SRV_GSED_DIAGNOSTIC
    if (pause_substitution) {
        static const char ready[] = "GSED_SUBSTITUTING\n";
        (void)write(STDERR_FILENO, ready, sizeof ready - 1);
        for (;;) {
            gsed_poll();
            usleep(1000);
        }
    }
#endif
    gsed_checkpoint();
}

long __wrap_srv_sbrk(int64_t increment, uint64_t *previous_out) {
    static uint64_t base;
    uint64_t current;
    if (increment <= 0) return __real_srv_sbrk(increment, previous_out);
    long status = __real_srv_sbrk(0, &current);
    if (status < 0) return status;
    if (!base) base = current;
    uint64_t limit = HEAP_LIMIT;
#ifdef SRV_GSED_DIAGNOSTIC
    limit = heap_limit;
#endif
    /* The initial break is page aligned. Keep the original base on shrink. */
    if (current < base || current - base > limit ||
        (uint64_t)increment > limit - (current - base)) {
#ifdef SRV_GSED_DIAGNOSTIC
        static const char refused[] = "GSED_HEAP_LIMIT\n";
        (void)write(STDERR_FILENO, refused, sizeof refused - 1);
#endif
        return SRV_ERR_NOMEM;
    }
    status = __real_srv_sbrk(increment, previous_out);
#ifdef SRV_GSED_DIAGNOSTIC
    if (status >= 0) {
        uint64_t mapped = current - base + (uint64_t)increment;
        mapped = (mapped + PAGE_SIZE - 1) / PAGE_SIZE * PAGE_SIZE;
        if (mapped > high_water) high_water = mapped;
    }
#endif
    return status;
}

void gsed_heap_report(void) {
#ifdef SRV_GSED_DIAGNOSTIC
    if (report_heap)
        fprintf(stderr, "GSED_HEAP=%llu\n", (unsigned long long)high_water);
#endif
}

void gsed_write_stdout(const void *buffer, size_t length) {
    static size_t total;
    const unsigned char *bytes = buffer;
    if (length > OUTPUT_LIMIT - total) {
        fputs("gsed: output exceeds 1048576 bytes\n", stderr);
        exit(4);
    }
    while (length) {
        ssize_t written = write(STDOUT_FILENO, bytes, length);
        gsed_poll();
        if (written < 0 && errno == EINTR) continue;
        if (written <= 0) {
            fprintf(stderr, "gsed: standard output: %s\n",
                    strerror(written < 0 ? errno : EIO));
            exit(4);
        }
        total += (size_t)written;
        bytes += written;
        length -= (size_t)written;
    }
}
