/* Native replacements for the small gnulib interface used by GNU M4. */
#include "m4.h"
#include <fcntl.h>

void verror_at_line(int status, int err, const char *path, int line,
                    const char *fmt, va_list args)
{
    fprintf(stderr, "%s:", program_name);
    if (path) fprintf(stderr, "%s:%d:", path, line);
    fputc(' ', stderr);
    vfprintf(stderr, fmt, args);
    if (err) fprintf(stderr, ": %s", strerror(err));
    fputc('\n', stderr);
    if (status) exit(status);
}

void error(int status, int err, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    verror_at_line(status, err, NULL, 0, fmt, ap);
    va_end(ap);
}

void *xrealloc(void *p, size_t n)
{
    void *result = realloc(p, n ? n : 1);
    if (!result) error(EXIT_FAILURE, errno, "allocation failed");
    return result;
}

void *xmalloc(size_t n) { return xrealloc(NULL, n); }

char *xstrdup(const char *s)
{
    char *result = strdup(s);
    if (!result) error(EXIT_FAILURE, errno, "allocation failed");
    return result;
}

char *xasprintf(const char *fmt, ...)
{
    va_list ap;
    char *result;
    va_start(ap, fmt);
    int n = vasprintf(&result, fmt, ap);
    va_end(ap);
    if (n < 0) error(EXIT_FAILURE, errno, "formatting failed");
    return result;
}

int close_stream(FILE *stream)
{
    int failed = ferror(stream);
    return fclose(stream) || failed ? -1 : 0;
}

int set_cloexec_flag(int fd, bool on)
{
    int flags = fcntl(fd, F_GETFD);
    if (flags < 0) return -1;
    return fcntl(fd, F_SETFD, on ? flags | FD_CLOEXEC : flags & ~FD_CLOEXEC);
}
