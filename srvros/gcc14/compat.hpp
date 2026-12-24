// SrvrOS provides the C forms. Avoid conflicting C++ overloads in libc++ 14.
#define __CORRECT_ISO_CPP_STRING_H_PROTO
#define _WCHAR_H_CPLUSPLUS_98_CONFORMANCE_
#include <__config>
#include <stdio.h>
#include <time.h>
#undef putc
static inline int putc(int c, FILE *file) { return fputc(c, file); }

extern "C" {
#include <sys/ioctl.h>
char *ctime(const time_t *);
char *asctime(const struct tm *);
}
