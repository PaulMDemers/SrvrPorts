/* Single-threaded build tools. The C locale is used during generation. */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <time.h>

char *asctime(const struct tm *t) {
    static char storage[32];
    static const char days[][4] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"};
    static const char months[][4] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun",
                                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
    if (!t || (unsigned)t->tm_wday >= 7 || (unsigned)t->tm_mon >= 12)
        return NULL;
    int n = snprintf(storage, sizeof storage, "%s %s %2d %02d:%02d:%02d %d\n",
                     days[t->tm_wday], months[t->tm_mon], t->tm_mday, t->tm_hour,
                     t->tm_min, t->tm_sec, t->tm_year + 1900);
    return n > 0 && n < (int)sizeof storage ? storage : NULL;
}

char *ctime(const time_t *t) { return asctime(localtime(t)); }

/* The SDK synchronizes every buffer flush on path-backed streams. Avoid
   rewriting multi-megabyte generator outputs on every 1 KiB fill. */
FILE *__real_fopen(const char *, const char *);
FILE *__wrap_fopen(const char *path, const char *mode) {
    FILE *stream = __real_fopen(path, mode);
    if (stream && mode[0] == 'w') setvbuf(stream, NULL, _IOFBF, 1024 * 1024);
    return stream;
}

/* The SDK runs exit handlers but does not implicitly drain stdio.
   Some upstream generators simply return from main after printf. */
static void drain_output(void) {
    if (fflush(NULL) == EOF) _exit(1);
}

__attribute__((constructor)) static void buffer_output(void) {
    if (atexit(drain_output) != 0) abort();
    setvbuf(stdout, NULL, _IOFBF, 64 * 1024);
}
