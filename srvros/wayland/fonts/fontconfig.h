/* SrvrOS x86_64 static build. Clients provide application fonts explicitly. */
#define _GNU_SOURCE 1
#define FC_NO_MT 1
#define FC_DEFAULT_FONTS ""
#define FC_CACHEDIR "/fat/tmp/fontconfig"
#define FONTCONFIG_PATH "/etc/fonts"
#define FC_GPERF_SIZE_T size_t
#define SIZEOF_VOID_P 8
#define ALIGNOF_DOUBLE 8
#define FLEXIBLE_ARRAY_MEMBER
#define HAVE_UNISTD_H 1
#define HAVE_SYS_TYPES_H 1
#define HAVE_SYS_STAT_H 1
#define HAVE_FCNTL_H 1
#define HAVE_DIRENT_H 1
#define HAVE_MKOSTEMP 1
#define HAVE_RAND 1
#define HAVE_READLINK 1
#define HAVE_FT_GET_X11_FONT_FORMAT 1
#define HAVE_FT_DONE_MM_VAR 1
#define CONFIGDIR FONTCONFIG_PATH "/conf.d"
#define FC_TEMPLATEDIR FONTCONFIG_PATH "/conf.avail"
#define ALIGNOF_VOID_P 8

#include <sys/time.h>
#ifndef timercmp
#define timercmp(a,b,op) (((a)->tv_sec == (b)->tv_sec) ? \
    ((a)->tv_usec op (b)->tv_usec) : ((a)->tv_sec op (b)->tv_sec))
#endif
