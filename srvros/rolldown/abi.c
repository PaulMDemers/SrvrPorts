#include "../rollup/abi.c"
#include <dirent.h>
#include <stddef.h>

/* Rust std uses the GNU large-file entry points and x86-64 record layouts.
 * Reuse the SDK directory cursor. Rust copies each entry before advancing. */
struct rust_dirent {
    uint64_t ino;
    int64_t offset;
    uint16_t length;
    uint8_t type;
    char name[256];
};
_Static_assert(offsetof(struct rust_dirent, name) == 19, "dirent64 layout");

struct rust_dirent *__wrap_readdir64(DIR *dir) {
    static _Thread_local struct rust_dirent out;
    struct dirent *entry = readdir(dir);
    if (!entry) return NULL;
    size_t size = strlen(entry->d_name) + 1;
    out.ino = entry->d_ino;
    out.offset = telldir(dir);
    out.length = (offsetof(struct rust_dirent, name) + size + 7) & ~7u;
    out.type = entry->d_type;
    memcpy(out.name, entry->d_name, size);
    return &out;
}

int __wrap_lstat64(const char *path, struct rust_stat *out) {
    struct stat st;
    if (lstat(path, &st)) return -1;
    convert(out, &st);
    return 0;
}

int __wrap_fstatat64(int fd, const char *path, struct rust_stat *out, int flags) {
    struct stat st;
    if (fstatat(fd, path, &st, flags)) return -1;
    convert(out, &st);
    return 0;
}

int __wrap_openat64(int fd, const char *path, int flags, ...) {
    int mode = 0;
    if (flags & O_CREAT) {
        va_list args;
        va_start(args, flags);
        mode = va_arg(args, int);
        va_end(args);
    }
    return openat(fd, path, flags & ~0x8000, mode);
}

/* Rust's Unix stack-overflow support can query the alternate signal stack.
 * The SDK provides guard pages but has no alternate signal stack facility. */
#include <signal.h>
int sigaltstack(const stack_t *set, stack_t *old) {
    enum { DISABLED = 2 };
    if (set && set->ss_flags != DISABLED) {
        errno = ENOTSUP;
        return -1;
    }
    if (old) *old = (stack_t){ .ss_flags = DISABLED };
    return 0;
}
