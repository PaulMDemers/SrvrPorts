#define SQLITE_OS_OTHER 1
#define SQLITE_THREADSAFE 0
#define SQLITE_OMIT_WAL 1
#define SQLITE_OMIT_LOAD_EXTENSION 1
#define SQLITE_OMIT_POPEN 1
#define SQLITE_NOHAVE_SYSTEM 1
#define HAVE_READLINE 0
#define HAVE_EDITLINE 0
#define HAVE_LINENOISE 0
#define SQLITE_OMIT_DESERIALIZE 1
#define SQLITE_DEFAULT_MEMSTATUS 0
#define SQLITE_OMIT_SHARED_CACHE 1
#define SQLITE_OMIT_LOCALTIME 1
#ifdef __TINYC__
#ifndef __builtin_nanf
#define __builtin_nanf(x) ((union { unsigned bits; float value; }){0x7fc00000U}).value
#endif
#ifndef __builtin_huge_valf
#define __builtin_huge_valf() ((union { unsigned bits; float value; }){0x7f800000U}).value
#endif
#endif
