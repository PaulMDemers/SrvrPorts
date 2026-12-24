/* Local repositories on the static LP64 SrvrOS SDK. */
#define NO_OPENSSL 1
#define NO_CURL 1
#define NO_EXPAT 1
#define NO_GETTEXT 1
#define NO_ICONV 1
#define NO_PTHREADS 1
#define NO_SYS_POLL_H 1
#define NO_LIBGEN_H 1
#define NO_TRUSTABLE_FILEMODE 1
#define NO_SYMLINK_HEAD 1
#define NO_FNMATCH_CASEFOLD 1
#define NO_STRLCPY 1
#define NO_MKSTEMPS 1
#define NO_SETITIMER 1
#define NO_PREAD 1
#define NO_SYSLOG 1
#define NO_HSTRERROR 1
#define NO_IPV6 1
#define NO_UNIX_SOCKETS 1
#define NO_POLL 1
#define HAVE_STRINGS_H 1
#define USE_WILDMATCH 1
#define GIT_VERSION "1.8.2.3.srvros"
#define GIT_USER_AGENT "git/" GIT_VERSION
#define SHA1_HEADER "block-sha1/sha1.h"
#define GIT_EXEC_PATH "/bin"
#define BINDIR "bin"
#define PREFIX "/"
#define GIT_HTML_PATH "/share/doc/git"
#define GIT_MAN_PATH "/share/man"
#define GIT_INFO_PATH "/share/info"
#define ETC_GITCONFIG "/etc/gitconfig"
#define ETC_GITATTRIBUTES "/etc/gitattributes"
#define SHELL_PATH "/bin/sh"
#define DEFAULT_PAGER NULL
#define DEFAULT_GIT_TEMPLATE_DIR ""
#ifdef __srvros__
#define S_ISGID 02000
#define NO_STRUCT_ITIMERVAL 1
#define INTMAX_MAX INT64_MAX
#define UINTMAX_MAX UINT64_MAX
#endif
#define OBJECT_CREATION_MODE OBJECT_CREATION_USES_RENAMES
