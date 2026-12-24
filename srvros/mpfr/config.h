/* SrvrOS LP64. Use the public GMP interface, process-local state and
   heap allocation for temporaries. */
#define HAVE_DOUBLE_IEEE_LITTLE_ENDIAN 1
#define HAVE_LDOUBLE_IEEE_EXT_LITTLE 1
#define HAVE_FLOAT_H 1
#define HAVE_INTTYPES_H 1
#define HAVE_LONG_LONG 1
#define HAVE_STDINT_H 1
#define HAVE_STDLIB_H 1
#define HAVE_STRING_H 1
#define HAVE_SYS_TYPES_H 1
#define HAVE_UNISTD_H 1
#define HAVE_WCHAR_H 1
#define HAVE_VSNPRINTF 1
#define HAVE_STDARG 1
#define NPRINTF_J 1
#define MPFR_ALLOCA_MAX 0
#ifdef __TINYC__
#include <stdint.h>
#ifndef INTMAX_MAX
#define INTMAX_MAX INT64_MAX
#define INTMAX_MIN INT64_MIN
#define UINTMAX_MAX UINT64_MAX
#endif
#endif
#define HAVE_LITTLE_ENDIAN 1
#define HAVE_VA_COPY 1
