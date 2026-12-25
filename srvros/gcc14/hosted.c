/* SrvrOS C locale adapters for the hosted GNU C++ headers. */
#include "hosted.h"
#include <math.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
#include "calendar.h"

/* Register the static program's unwind descriptors before user constructors.
   The SDK CRT supplies .init_array, without the GNU crtbegin objects. */
extern unsigned char __eh_frame_start[];
extern void __register_frame(const void *);
void *__dso_handle = &__dso_handle;
static void flush_all(void) { fflush(NULL); }

__attribute__((constructor(101))) static void init_unwind(void) {
    __register_frame(__eh_frame_start);
    if (atexit(flush_all)) abort();
}

int putc(int ch, FILE *stream) { return fputc(ch, stream); }
wint_t putwc(wchar_t ch, FILE *stream) { return fputwc(ch, stream); }
wint_t getwchar(void) { return getwc(stdin); }
wint_t putwchar(wchar_t ch) { return fputwc(ch, stdout); }
wint_t fgetwc(FILE *stream) { return getwc(stream); }
void _Exit(int code) { _exit(code); }
int vsprintf(char *s, const char *format, va_list args) {
    return vsnprintf(s, INT_MAX, format, args);
}

int mblen(const char *s, size_t n) { return mbtowc(NULL, s, n); }
int wctomb(char *s, wchar_t c) { return s ? (int)wcrtomb(s, c, NULL) : 0; }
int mbsinit(const mbstate_t *state) {
    return !state || (!state->__opaque[0] && !state->__opaque[1]);
}
int iswalnum(wint_t c) { return iswalpha(c) || iswdigit(c); }
int iswgraph(wint_t c) { return iswprint(c) && !iswspace(c); }
wctrans_t wctrans(const char *s) {
    return !strcmp(s, "toupper") ? 1 : !strcmp(s, "tolower") ? 2 : 0;
}
wint_t towctrans(wint_t c, wctrans_t how) {
    return how == 1 ? towupper(c) : how == 2 ? towlower(c) : c;
}

size_t wcsspn(const wchar_t *s, const wchar_t *set) {
    size_t n = 0;
    while (s[n] && wcschr(set, s[n])) ++n;
    return n;
}
size_t wcscspn(const wchar_t *s, const wchar_t *set) {
    size_t n = 0;
    while (s[n] && !wcschr(set, s[n])) ++n;
    return n;
}

wchar_t *fgetws(wchar_t *s, int count, FILE *f) {
    if (count < 1) return NULL;
    int i = 0;
    while (i + 1 < count) {
        wint_t c = getwc(f);
        if (c == WEOF) {
            if (!i || ferror(f)) return NULL;
            break;
        }
        s[i++] = c;
        if (c == L'\n') break;
    }
    s[i] = 0;
    return s;
}

int fputws(const wchar_t *s, FILE *f) {
    while (*s) if (fputwc(*s++, f) == WEOF) return -1;
    return 0;
}

/* Delay overflow for sinh and cosh by splitting the exponential. */
double cosh(double x) {
    double a = fabs(x);
    if (a > 22) {
        double t = exp(a * 0.5);
        return (0.5 * t) * t;
    }
    double t = exp(a);
    return 0.5 * (t + 1 / t);
}
double sinh(double x) {
    double a = fabs(x);
    if (a < 0.01) {
        double z = x * x;
        return x + x * z * (1.0/6 + z * (1.0/120 + z * (1.0/5040 + z/362880)));
    }
    if (a > 22) return x < 0 ? -cosh(a) : cosh(a);
    double t = exp(a);
    return (x < 0 ? -0.5 : 0.5) * (t - 1 / t);
}
double tanh(double x) {
    if (fabs(x) > 20) return x < 0 ? -1 : 1;
    return sinh(x) / cosh(x);
}
