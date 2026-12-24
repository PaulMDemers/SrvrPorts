#ifndef SRVROS_JQ_CONFIG_H
#define SRVROS_JQ_CONFIG_H
#include <stddef.h>
#define USE_DECNUM 1
#define IEEE_8087 1
#define HAVE_GETENTROPY 1
#define HAVE_ISATTY 1
/* Omit upstream test-suite pthread stress; CLI profile is single-threaded. */
#define HAVE_PTHREAD_KEY_CREATE 1
#define HAVE_PTHREAD_ONCE 1
#define HAVE_ATEXIT 1
#define getentropy srv_jq_getentropy
#define tzname srv_jq_tzname
extern char *srv_jq_tzname[2];
int getentropy(void *, size_t);
#ifdef __TINYC__
#ifndef __builtin_nanf
#define __builtin_nanf(x) ((union { unsigned bits; float value; }){0x7fc00000U}).value
#endif
#ifndef __builtin_huge_valf
#define __builtin_huge_valf() ((union { unsigned bits; float value; }){0x7f800000U}).value
#endif
#include <stdint.h>
#ifndef INTMAX_MIN
#define INTMAX_MIN INT64_MIN
#define INTMAX_MAX INT64_MAX
#endif
#ifndef __PTRDIFF_MAX__
#define __PTRDIFF_MAX__ INT64_MAX
#endif
#include <math.h>
#include <float.h>
#undef isnormal
#define isnormal(n) (isfinite(n) && ((n)>=DBL_MIN || (n)<=-DBL_MIN))
#endif
#endif
