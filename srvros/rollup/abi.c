/* The pinned Rust standard library uses the x86-64 GNU C ABI. Translate
 * records and selectors that differ from those in the SrvrOS SDK. */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdarg.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <unistd.h>

_Static_assert(sizeof(pthread_attr_t) <= 56 && _Alignof(pthread_attr_t) <= 8,
               "pthread attribute storage");
_Static_assert(sizeof(pthread_t) == 8 && sizeof(pthread_key_t) == 4, "thread ABI");

struct rust_stat {
    uint64_t dev, ino, nlink;
    uint32_t mode, uid, gid, pad;
    uint64_t rdev, size, blksize, blocks;
    struct timespec atim, mtim, ctim;
    long unused[3];
};

static void convert(struct rust_stat *out, const struct stat *st) {
    *out = (struct rust_stat){ st->st_dev, st->st_ino, st->st_nlink, st->st_mode,
        st->st_uid, st->st_gid, 0, st->st_rdev, st->st_size, st->st_blksize,
        st->st_blocks, st->st_atim, st->st_mtim, st->st_ctim, {0} };
}

int __wrap_fstat64(int fd, struct rust_stat *out) {
    struct stat st;
    if (fstat(fd, &st)) return -1;
    convert(out, &st);
    return 0;
}

int __wrap_stat64(const char *path, struct rust_stat *out) {
    struct stat st;
    if (stat(path, &st)) return -1;
    convert(out, &st);
    return 0;
}

int __wrap_open64(const char *path, int flags, ...) {
    int mode = 0;
    if (flags & O_CREAT) {
        va_list args;
        va_start(args, flags);
        mode = va_arg(args, int);
        va_end(args);
    }
    return open(path, flags & ~0x8000, mode); /* O_LARGEFILE */
}

off_t __wrap_lseek64(int fd, off_t offset, int whence) {
    return lseek(fd, offset, whence);
}

void *__wrap_mmap64(void *p, size_t n, int prot, int flags, int fd, off_t offset) {
    return mmap(p, n, prot, flags & ~0x20000, fd, offset); /* MAP_STACK */
}

long __wrap_sysconf(int key) {
    switch (key) {
    case 30: return sysconf(_SC_PAGESIZE);
    case 83: return sysconf(_SC_NPROCESSORS_CONF);
    case 84: return sysconf(_SC_NPROCESSORS_ONLN);
    default: errno = EINVAL; return -1;
    }
}

int __xpg_strerror_r(int error, char *buf, size_t len) {
    return strerror_r(error, buf, len);
}
