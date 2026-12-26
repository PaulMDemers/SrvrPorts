/* SDK declarations needed by the hosted C++ wrappers. */
#ifndef GCC14_HOSTED_H
#define GCC14_HOSTED_H
#include <errno.h>
#include <limits.h>
#ifndef MB_LEN_MAX
#define MB_LEN_MAX 4
#endif
#include <sched.h>
#include <wchar.h>
#ifndef EADDRNOTAVAIL
#define EADDRNOTAVAIL 99
#define EDESTADDRREQ 89
#define EHOSTUNREACH 113
#define ENETDOWN 100
#define ENETRESET 102
#define ENETUNREACH 101
#define ENOBUFS 105
#define ENOMSG 42
#define ENOTSOCK 88
#endif

#ifdef __cplusplus
extern "C" {
#endif
#undef putc
double cosh(double);
double sinh(double);
double tanh(double);
int putc(int, FILE *);
int rename(const char *, const char *);
void _Exit(int) __attribute__((noreturn));
char *asctime(const struct tm *);
char *ctime(const time_t *);
int vsprintf(char *, const char *, va_list);
int mblen(const char *, size_t);
int wctomb(char *, wchar_t);
int mbsinit(const mbstate_t *);
int iswalnum(wint_t);
int iswgraph(wint_t);
typedef unsigned int wctrans_t;
wctrans_t wctrans(const char *);
wint_t towctrans(wint_t, wctrans_t);
size_t wcscspn(const wchar_t *, const wchar_t *);
size_t wcsspn(const wchar_t *, const wchar_t *);
wint_t fgetwc(FILE *);
wint_t getwchar(void);
wint_t putwc(wchar_t, FILE *);
wint_t putwchar(wchar_t);
wchar_t *fgetws(wchar_t *, int, FILE *);
int fputws(const wchar_t *, FILE *);
#ifdef __cplusplus
}
#endif
#endif
