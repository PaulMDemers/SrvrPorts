#ifndef BISON_CONFIG_H
#define BISON_CONFIG_H
#define _GNU_SOURCE 1
#define _GL_INLINE_HEADER_BEGIN
#define _GL_INLINE_HEADER_END
#define _GL_INLINE static inline
#define _GL_EXTERN_INLINE static inline
#define _GL_ATTRIBUTE_MALLOC
#define _GL_ATTRIBUTE_PURE
#define _GL_ATTRIBUTE_CONST
#define _GL_ATTRIBUTE_DEPRECATED
#define _GL_ATTRIBUTE_RETURNS_NONNULL
#define _GL_ATTRIBUTE_FORMAT_PRINTF(a,b)
#define _GL_ATTRIBUTE_FALLTHROUGH
#define _GL_ARG_NONNULL(spec)
#define _GL_UNUSED
#define _GL_UNUSED_PARAMETER
#define _GL_UNUSED_LABEL
#define _Noreturn __attribute__((noreturn))
#define __GETOPT_PREFIX bison_
#define HAVE_DECL_STRERROR_R 1
#define HAVE_UNISTD_H 1
#define HAVE_STDLIB_H 1
#define HAVE_STDINT_H 1
#define HAVE_INTTYPES_H 1
#define HAVE_STDBOOL_H 1
#define HAVE_STRING_H 1
#define HAVE_LIMITS_H 1
#define HAVE_ISASCII 0
#define HAVE_SYS_TIME_H 1
#define STDC_HEADERS 1
#define PACKAGE "bison"
#define PACKAGE_NAME "GNU Bison"
#define VERSION "3.0.5"
#define PACKAGE_VERSION VERSION
#define PACKAGE_STRING "GNU Bison 3.0.5"
#define PACKAGE_BUGREPORT "bug-bison@gnu.org"
#define PACKAGE_URL "https://www.gnu.org/software/bison/"
#ifdef SRVRPORTS
#define M4 "/out/local/bin/m4"
#define PKGDATADIR "/out/local/share/bison"
#else
#define M4 "/devkit/sdk/m4/m4"
#define PKGDATADIR "/devkit/sdk/bison/data"
#endif
#define M4_GNU_OPTION "--gnu"
#define LOCALEDIR "/fat/share/locale"
#define HAVE_CLOCK_T 1
#define PACKAGE_COPYRIGHT_YEAR 2018
#define fopen_safer fopen
#ifdef __srvros__
#define accept bison_accept
int strverscmp(const char *, const char *);
#define PTRDIFF_MAX INT64_MAX
#define int_fast8_t int8_t
#define int_fast16_t int16_t
#define uint_fast8_t uint8_t
#define uint_fast16_t uint16_t
/* The SDK decodes one byte per mbrtowc call without shift state. */
#define mbsinit(state) 1
#endif
struct obstack;
int obstack_printf(struct obstack *obs, const char *fmt, ...);
#endif
