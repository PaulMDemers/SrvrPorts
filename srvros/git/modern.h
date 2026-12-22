#pragma once
/* Git 2.56.1 on the static LP64 SrvrOS SDK. */
#define NO_OPENSSL 1
#define NO_CURL 1
#define NO_EXPAT 1
#define NO_GETTEXT 1
#define NO_ICONV 1
#define NO_PTHREADS 1
#define NO_LIBGEN_H 1
#define NO_TRUSTABLE_FILEMODE 1
#define NO_SYMLINK_HEAD 1
#define NO_STRLCPY 1
#define NO_SETITIMER 1
#define NO_SYSLOG 1
#define NO_HSTRERROR 1
#define NO_UNIX_SOCKETS 1
#define HAVE_STRINGS_H 1
#define GIT_EXEC_PATH "/bin"
#define BINDIR "bin"
#define PREFIX "/"
#define GIT_HTML_PATH "/share/doc/git"
#define GIT_MAN_PATH "/share/man"
#define GIT_INFO_PATH "/share/info"
#define ETC_GITCONFIG "/etc/gitconfig"
#define ETC_GITATTRIBUTES "/etc/gitattributes"
#define SHELL_PATH "/bin/sh"
#define DEFAULT_PAGER ""
#define DEFAULT_GIT_TEMPLATE_DIR ""
#ifdef __srvros__
#define S_ISGID 02000
#define _LITTLE_ENDIAN 1
#define NO_STRUCT_ITIMERVAL 1
#define INTMAX_MAX INT64_MAX
#define UINTMAX_MAX UINT64_MAX
#endif
#define OBJECT_CREATION_MODE OBJECT_CREATION_USES_RENAMES
#define HAVE_GETRANDOM 1
#define SHA1_DC 1
#define SHA1DC_NO_STANDARD_INCLUDES 1
#define SHA1DC_INIT_SAFE_HASH_DEFAULT 0
#define SHA1DC_CUSTOM_INCLUDE_SHA1_C "git-compat-util.h"
#define SHA1DC_CUSTOM_INCLUDE_UBC_CHECK_C "git-compat-util.h"
#define SHA256_BLK 1
#define GIT_LOCALE_PATH "/share/locale"
#define FALLBACK_RUNTIME_PREFIX "/"
#define GIT_BUILT_FROM_COMMIT ""
#define GIT_HOST_CPU "x86_64"
#define PAGER_ENV ""
#define HAVE_DEV_TTY 1
#define NO_STRCASESTR 1
#ifdef __srvros__
#define PRIoMAX "llo"
#define SIGTTIN 21
#define ITIMER_REAL 0
#define NSIG 65
#define PTRDIFF_MAX INT64_MAX
#endif
/* The bootstrap libc uses insertion sort. Pack indexes need O(n log n). */
#define INTERNAL_QSORT 1
