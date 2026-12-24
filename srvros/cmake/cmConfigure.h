#define CMAKE_ROOT_DIR "/devkit/sdk/cmake"
#define CMAKE_DATA_DIR "/share/cmake-2.8"
#define CMAKE_BOOTSTRAP

/* SDK rand() returns the high 15 bits, see userspace/lib/src/posix_alloc.c. */
#ifndef RAND_MAX
#define RAND_MAX 32767
#endif
/* Mode bits parsed by file(COPY). The FAT volume ignores permissions. */
#ifndef S_ISUID
#define S_ISUID 04000
#endif
#ifndef S_ISGID
#define S_ISGID 02000
#endif
