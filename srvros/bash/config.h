/* GNU Bash 5.3, single-byte, noninteractive SrvrOS developer profile. */
#ifndef _CONFIG_H_
#define _CONFIG_H_
#define PACKAGE "bash"
#include <stdbool.h>
#define LOCALEDIR "/devkit/sdk/share/locale"
#define HAVE_BCOPY 1
#define HAVE_BZERO 1
extern int locale_utf8locale;
#define PROGRAM "bash"
#define CONF_HOSTTYPE "x86_64"
#define CONF_OSTYPE "srvros"
#define CONF_MACHTYPE "x86_64-pc-srvros"
#define CONF_VENDOR "pc"
#define DEFAULT_PATH_VALUE "/devkit/sdk/bin:/fat/bin:/"
#define STANDARD_UTILS_PATH DEFAULT_PATH_VALUE
#define ALIAS 1
#define PUSHD_AND_POPD 1
#define BRACE_EXPANSION 1
#define HELP_BUILTIN 1
#define PROMPT_STRING_DECODE 1
#define SELECT_COMMAND 1
#define ARRAY_VARS 1
#define DPAREN_ARITHMETIC 1
#define EXTENDED_GLOB 1
#define EXTGLOB_DEFAULT 0
#define COND_COMMAND 1
#define ARITH_FOR_COMMAND 1
#define NO_MULTIBYTE_SUPPORT 1
#define CASEMOD_ATTRS 1
#define CASEMOD_EXPANSIONS 1
#define GLOBASCII_DEFAULT 1
#define BASH_SOURCE_FULLPATH_DEFAULT 0
#include "config-top.h"
#undef USE_MKTEMP
#define HAVE_STRINGIZE 1
#define HAVE_LONG_LONG_INT 1
#define HAVE_UNSIGNED_LONG_LONG_INT 1
#define SIZEOF_INT 4
#define SIZEOF_LONG 8
#define SIZEOF_CHAR_P 8
#define SIZEOF_SIZE_T 8
#define SIZEOF_DOUBLE 8
#define SIZEOF_INTMAX_T 8
#define SIZEOF_LONG_LONG 8
#define SIZEOF_WCHAR_T 4
#define HAVE_C_BOOL 1
#define bits16_t short
#define u_bits16_t unsigned short
#define bits32_t int
#define u_bits32_t unsigned int
#define bits64_t char *
#define RLIMTYPE rlim_t
#define GETGROUPS_T gid_t
#define HAVE_DECL_SYS_SIGLIST 0
#define HAVE_STRUCT_DIRENT_D_INO 1
#define HAVE_STRUCT_DIRENT_D_TYPE 1
#define FIONREAD_IN_SYS_IOCTL 1
#define GWINSZ_IN_SYS_IOCTL 1
#define STRUCT_WINSIZE_IN_SYS_IOCTL 1
#define HAVE_STRUCT_STAT_ST_BLOCKS 1
#define HAVE_TIMEVAL 1
#define WEXITSTATUS_OFFSET 8
#define HAVE_STRUCT_TIMESPEC 1
#define TIME_H_DEFINES_STRUCT_TIMESPEC 1
#define HAVE_STRUCT_STAT_ST_ATIM_TV_NSEC 1
#define TYPEOF_STRUCT_STAT_ST_ATIM_IS_STRUCT_TIMESPEC 1
#define HAVE_GETPW_DECLS 1
#define HAVE_DECL_BRK 1
#define HAVE_DECL_PRINTF 1
#define HAVE_DECL_SBRK 1
#define HAVE_DECL_STRCPY 1
#define HAVE_DECL_STRTOLD 1
#define HAVE_DECL_STRTOIMAX 1
#define HAVE_DECL_STRTOL 1
#define HAVE_DECL_STRTOLL 1
#define HAVE_DECL_STRTOUL 1
#define HAVE_DECL_STRTOULL 1
#define HAVE_DECL_STRTOUMAX 1
#define GETPGRP_VOID 1
#define HAVE_STD_PUTENV 1
#define HAVE_STD_UNSETENV 1
#define HAVE_POSIX_SIGNALS 1
#define HAVE_ASPRINTF 1
#define HAVE_CHOWN 1
#define HAVE_CLOCK_GETTIME 1
#define HAVE_DPRINTF 1
#define HAVE_DUP2 1
#define HAVE_FACCESSAT 1
#define HAVE_FCNTL 1
#define HAVE_GETCWD 1
#define HAVE_GETGROUPS 1
#define HAVE_GETHOSTNAME 1
#define HAVE_GETPAGESIZE 1
#define HAVE_GETPWNAM 1
#define HAVE_GETPWUID 1
#define HAVE_GETRLIMIT 1
#define HAVE_GETRUSAGE 1
#define HAVE_GETTIMEOFDAY 1
#define HAVE_ISBLANK 1
#define HAVE_ISGRAPH 1
#define HAVE_ISPRINT 1
#define HAVE_ISSPACE 1
#define HAVE_ISXDIGIT 1
#define HAVE_KILL 1
#define HAVE_LSTAT 1
#define HAVE_MEMMOVE 1
#define HAVE_MEMSET 1
#define HAVE_MKDTEMP 1
#define HAVE_MKSTEMP 1
#define HAVE_PATHCONF 1
#define HAVE_PUTENV 1
#define HAVE_RAISE 1
#define HAVE_READLINK 1
#define HAVE_RENAME 1
#define HAVE_SBRK 1
#define HAVE_SELECT 1
#define HAVE_SETENV 1
#define HAVE_SETLINEBUF 1
#define HAVE_SETLOCALE 1
#define HAVE_SETVBUF 1
#define HAVE_SNPRINTF 1
#define HAVE_STRCASECMP 1
#define HAVE_STRCHR 1
#define HAVE_STRCOLL 1
#define HAVE_STRERROR 1
#define HAVE_STRFTIME 1
#define HAVE_STRNLEN 1
#define HAVE_STRPBRK 1
#define HAVE_STRSTR 1
#define HAVE_STRTOD 1
#define HAVE_STRTOIMAX 1
#define HAVE_STRTOL 1
#define HAVE_STRTOLL 1
#define HAVE_STRTOUL 1
#define HAVE_STRTOULL 1
#define HAVE_STRTOUMAX 1
#define HAVE_SYSCONF 1
#define HAVE_TCGETATTR 1
#define HAVE_TCGETPGRP 1
#define HAVE_TIMES 1
#define HAVE_UNAME 1
#define HAVE_UNSETENV 1
#define HAVE_VASPRINTF 1
#define HAVE_VPRINTF 1
#define HAVE_VSNPRINTF 1
#define HAVE_WAITPID 1
#define HAVE_DIRENT_H 1
#define HAVE_GRP_H 1
#define HAVE_INTTYPES_H 1
#define HAVE_LIMITS_H 1
#define HAVE_LOCALE_H 1
#define HAVE_PWD_H 1
#define HAVE_STDLIB_H 1
#define HAVE_STRING_H 1
#define HAVE_STRINGS_H 1
#define HAVE_STDBOOL_H 1
#define HAVE_STDDEF_H 1
#define HAVE_STDINT_H 1
#define HAVE_SYS_IOCTL_H 1
#define HAVE_SYS_PARAM_H 1
#define HAVE_SYS_RESOURCE_H 1
#define HAVE_SYS_SELECT_H 1
#define HAVE_SYS_STAT_H 1
#define HAVE_SYS_TIME_H 1
#define HAVE_SYS_TIMES_H 1
#define HAVE_SYS_TYPES_H 1
#define HAVE_SYS_WAIT_H 1
#define HAVE_TERMIOS_H 1
#define HAVE_UNISTD_H 1
#define HAVE_STRDUP 1
#define HAVE_STPCPY 1
#define HAVE_MEMPCPY 1
#define HAVE_STRCSPN 1
#define HAVE_NANOSLEEP 1
#define HAVE_POSIX_PRINTF 1
#define HAVE_GETUID 1
#define HAVE_GETEUID 1
#define HAVE_GETGID 1
#define HAVE_GETEGID 1
#ifndef __srvros__
/* Linux build of the same parser, builtins and no-jobs code for host tests. */
#include <sys/types.h>
#include <wchar.h>
#define HAVE_SIGINTERRUPT 1
#endif
#ifdef __srvros__
#define alarm bash_alarm
#define ttyname bash_ttyname
unsigned int bash_alarm(unsigned int);
char *bash_ttyname(int);
#include <limits.h>
#include <stdint.h>
#define INTMAX_MIN INT64_MIN
#define INTMAX_MAX INT64_MAX
#define UINTMAX_MAX UINT64_MAX
typedef int8_t int_least8_t;
typedef int16_t int_least16_t;
typedef uint8_t uint_least8_t;
typedef uint16_t uint_least16_t;
#define UINT_LEAST8_MAX UINT8_MAX
#define UINT_LEAST16_MAX UINT16_MAX
#define INLCR 0
#define ECHOK 0
#define ECHONL 0
#define ISTRIP 0
#define CS8 0
#define PARENB 0
#define NSIG 65
#define SIGTTIN 21
#define WUNTRACED 0
#define S_ISUID 04000
#define S_ISGID 02000
#define _POSIX_VERSION 200809L
#define HAVE_ALLOCA 1
void *alloca(unsigned long);
#endif
#include "config-bot.h"
#endif
