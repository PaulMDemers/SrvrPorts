/* Single-threaded build tools. The C locale is used during generation. */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <time.h>

#ifndef GCC14_COMPILER
#include "calendar.h"
#endif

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

#ifdef GCC49_BRIDGE
/* GCC 4.9's C++ headers expect a callable putc and an allocation failure
   hook. The build compiler disables exceptions. Hosted programs instead
   use the full library produced by the new compiler. */
#undef putc
int putc(int ch, FILE *stream) { return fputc(ch, stream); }
void _ZSt17__throw_bad_allocv(void) { abort(); }
#endif
