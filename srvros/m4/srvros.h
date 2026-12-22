#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdarg.h>
#include "obstack.h"
void *xmalloc(size_t n);
void *xrealloc(void *p, size_t n);
char *xstrdup(const char *s);
char *xasprintf(const char *fmt, ...);
void error(int status, int err, const char *fmt, ...);
void verror_at_line(int status, int err, const char *path, int line, const char *fmt, va_list args);
int set_cloexec_flag(int fd, bool on);
int close_stream(FILE *stream);
