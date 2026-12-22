/* GNU Make 4.4.1, native x86_64 SrvrOS SDK. Host tests override GMAKE_SHELL. */
#include "mkconfig.h"
#define VERSION PACKAGE_VERSION
#define POSIX 1
#define STDC_HEADERS 1
#define MAKE_HOST "x86_64-srvros"
#define MAKE_CXX "c++"
#define PATH_SEPARATOR_CHAR ':'
#define STACK_DIRECTION (-1)
#define FILE_TIMESTAMP_HI_RES 1
#define ST_MTIM_NSEC st_mtim.tv_nsec
#define NO_ARCHIVES 1
#define USE_POSIX_SPAWN 1
#define NO_OUTPUT_SYNC 1
#define HAVE_ALLOCA 1
#define HAVE_ALLOCA_H 1
#define HAVE_ATEXIT 1
#define HAVE_CLOCK_GETTIME 1
#define HAVE_DIRENT_H 1
#define HAVE_DUP 1
#define HAVE_DUP2 1
#define HAVE_FCNTL_H 1
#define HAVE_FDOPEN 1
#define HAVE_GETCWD 1
#define HAVE_GETGROUPS 1
#define HAVE_GETHOSTNAME 1
#define HAVE_GETTIMEOFDAY 1
#define HAVE_INTMAX_T 1
#define HAVE_INTTYPES_H 1
#define HAVE_ISATTY 1
#define HAVE_LIMITS_H 1
#define HAVE_LOCALE_H 1
#define HAVE_LONG_LONG_INT 1
#define HAVE_LSTAT 1
#define HAVE_MEMPCPY 1
#define HAVE_MEMRCHR 1
#define HAVE_MKSTEMP 1
#define HAVE_POSIX_SPAWNATTR_SETSIGMASK 1
#define HAVE_READLINK 1
#define HAVE_REALPATH 1
#define HAVE_SA_RESTART 1
#define HAVE_SETVBUF 1
#define HAVE_SIGACTION 1
#define HAVE_SIG_ATOMIC_T 1
#define HAVE_SPAWN_H 1
#define HAVE_STDBOOL_H 1
#define HAVE_STDINT_H 1
#define HAVE_STDIO_H 1
#define HAVE_STDLIB_H 1
#define HAVE_STPCPY 1
#define HAVE_STRCASECMP 1
#define HAVE_STRCOLL 1
#define HAVE_STRDUP 1
#define HAVE_STRERROR 1
#define HAVE_STRINGS_H 1
#define HAVE_STRING_H 1
#define HAVE_STRNCASECMP 1
#define HAVE_STRNDUP 1
#define HAVE_STRTOLL 1
#define HAVE_STRUCT_DIRENT_D_TYPE 1
#define HAVE_SYS_PARAM_H 1
#define HAVE_SYS_SELECT_H 1
#define HAVE_SYS_STAT_H 1
#define HAVE_SYS_TIME_H 1
#define HAVE_SYS_TYPES_H 1
#define HAVE_SYS_WAIT_H 1
#define HAVE_UINTMAX_T 1
#define HAVE_UMASK 1
#define HAVE_UNISTD_H 1
#define HAVE_UNSIGNED_LONG_LONG_INT 1
#define HAVE_WAITPID 1
#include "mkcustom.h"
#include <stdbool.h>
/* The gnulib prototypes use allocation attributes unavailable in TinyCC. */
#define _GL_ATTRIBUTE_MALLOC
#define _GL_ATTRIBUTE_DEALLOC_FREE
#define _GL_ATTRIBUTE_RETURNS_NONNULL
#define SCCS_GET "get"
#define LOCALEDIR "/usr/share/locale"
#define LIBDIR "/fat/lib"
#define INCLUDEDIR "/fat/sdk/include"

#ifndef GMAKE_SHELL
#define GMAKE_SHELL "/fat/bin/sh"
#endif
#ifdef __srvros__
/* Use GNU getopt_long and keep its state private from libc getopt. */
#define getopt gmake_getopt
#define opterr gmake_opterr
#define optind gmake_optind
#define optopt gmake_optopt
#define optarg gmake_optarg
#define ctime gmake_ctime
#include <time.h>
const char *gmake_ctime(const time_t *when);
#else
#define HAVE_STRSIGNAL 1
#endif
#define eaccess access
