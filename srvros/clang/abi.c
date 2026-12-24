// Private x86-64 ABI adapter for the Debian LLVM and GNU C++ archives.
#include <ctype.h>
#include <errno.h>
#include <math.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/random.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <wchar.h>

struct cc_stat {
    uint64_t dev, ino, links;
    unsigned mode, uid, gid, pad;
    uint64_t rdev, size, blksize, blocks;
    struct timespec atim, mtim, ctim;
    long reserved[3];
};
static int status(int fd, const char* path, struct cc_stat *out) {
    struct stat s;
    if ((path ? stat(path, &s) : fstat(fd, &s)) < 0) return -1;
    *out = (struct cc_stat){s.st_dev, s.st_ino, s.st_nlink, s.st_mode, s.st_uid, s.st_gid, 0,
        s.st_rdev, s.st_size, s.st_blksize, s.st_blocks, s.st_atim, s.st_mtim, s.st_ctim, {0}};
    return 0;
}
int cc_fstat(int fd, struct cc_stat *out) { return status(fd, NULL, out); }
int cc_stat(const char* path, struct cc_stat *out) { return status(-1, path, out); }
int cc_lstat(const char* path, struct cc_stat *out) { return cc_stat(path, out); }
long cc_sysconf(int key) {
    if (key == 30) return 4096;
    if (key == 83 || key == 84) return 1;
    if (key == 2) return sysconf(_SC_CLK_TCK);
    errno = EINVAL;
    return -1;
}

// C locale tables for the GNU character classification ABI.
static unsigned short masks[384];
static int lower[384], upper[384];
static const unsigned short *maskp = masks + 128;
static const int *lowp = lower + 128, *upp = upper + 128;
static struct {
    void *categories[13];
    const unsigned short *mask;
    const int *lo, *up;
    const char *names[13];
} classic;

__attribute__((constructor(101))) static void init_locale(void) {
    for (int i = -128; i <= 255; i++) {
        int c = i == -1 ? -1 : (unsigned char)i;
        lower[i+128] = tolower(c);
        upper[i+128] = toupper(c);
        unsigned m = !!isupper(c) | (!!islower(c)<<1) | (!!isalpha(c)<<2) |
            (!!isdigit(c)<<3) | (!!isxdigit(c)<<4) | (!!isspace(c)<<5) |
            (!!isprint(c)<<6) | (!!isgraph(c)<<7) | ((c == ' ' || c == '\t')<<8) |
            (!!iscntrl(c)<<9) | (!!ispunct(c)<<10) | (!!isalnum(c)<<11);
        masks[i+128] = __builtin_bswap16(m);
    }
    classic.mask = maskp;
    classic.lo = lowp;
    classic.up = upp;
    for (int i = 0; i < 13; i++) classic.names[i] = "C";
}
const unsigned short **__ctype_b_loc(void) { return &maskp; }
const int **__ctype_tolower_loc(void) { return &lowp; }
const int **__ctype_toupper_loc(void) { return &upp; }
size_t __ctype_get_mb_cur_max(void) { return 1; }
void *__newlocale(int mask, const char *name, void *base) {
    if (name && (!*name || !strcmp(name,"C") || !strcmp(name,"POSIX"))) return &classic;
    errno = ENOENT;
    return NULL;
}
void *__duplocale(void *v) { return &classic; }
void __freelocale(void *v) {}
void *__uselocale(void *v) { return &classic; }
const char *__nl_langinfo_l(int item, void *v) {
    if (item == 14) return "ANSI_X3.4-1968";
    if (item == 0x10000) return ".";
    if (item == 0x10003) return (const char *)(uintptr_t)'.';
    if (item == 0x10004) return NULL;
    return "";
}
const char *gettext(const char *s) { return s; }
const char *dgettext(const char *domain, const char *s) { return s; }
const char *bind_textdomain_codeset(const char *domain, const char *s) { return s; }
void *iconv_open(const char *a, const char *b) { errno=EINVAL; return (void *)-1; }
size_t iconv(void *cd, char **in, size_t *n, char **out, size_t *len) { errno=EBADF; return (size_t)-1; }
int iconv_close(void *cd) { errno=EBADF; return -1; }
int __sprintf_chk(char *buf, int flags, size_t size, const char *fmt, ...) {
    va_list args;
    va_start(args,fmt);
    int n = vsnprintf(buf,size,fmt,args);
    va_end(args);
    if (n >= 0 && (size_t)n >= size) abort();
    return n;
}
wchar_t *__wmemset_chk(wchar_t *p, wchar_t c, size_t n, size_t cap) {
    if (n > cap) abort();
    return wmemset(p,c,n);
}
size_t __mbsrtowcs_chk(wchar_t *out, const char **in, size_t n, mbstate_t *st, size_t cap) {
    if (out && n > cap) abort();
    return mbsrtowcs(out,in,n,st);
}
int getentropy(void *dst, size_t n) {
    if (n > 256) { errno=EIO; return -1; }
    return getrandom(dst,n,0) == (ssize_t)n ? 0 : -1;
}
uint32_t arc4random(void) {
    uint32_t result;
    if (getentropy(&result,sizeof(result))) abort();
    return result;
}
char *asctime(const struct tm *t) {
    static char buf[32];
    return strftime(buf,sizeof(buf),"%a %b %e %T %Y\n",t) ? buf : NULL;
}
double rint(double x) { return nearbyint(x); }
double cosh(double x) { return (exp(x)+exp(-x))/2; }
double sinh(double x) { return (exp(x)-exp(-x))/2; }
double tanh(double x) { if (fabs(x) > 20) return x < 0 ? -1 : 1; return sinh(x)/cosh(x); }
int feclearexcept(int flags) {
    unsigned csr;
    __asm__ volatile("stmxcsr %0" : "=m"(csr));
    csr &= ~(flags & 63);
    __asm__ volatile("ldmxcsr %0" :: "m"(csr));
    return 0;
}
int fetestexcept(int flags) {
    unsigned csr;
    __asm__ volatile("stmxcsr %0" : "=m"(csr));
    return csr & flags & 63;
}

// No terminal database, alternate signal stack, dynamic unwind registry,
// or Polly passes in the freestanding compiler.
int setupterm(char *name, int fd, int *err) { if (err) *err = -1; return -1; }
void *set_curterm(void *term) { return NULL; }
int del_curterm(void *term) { return -1; }
int tigetnum(const char *cap) { return -1; }
int statfs(const char *file, void *buf) { errno=ENOSYS; return -1; }
int sigaltstack(const void *s, void *old) { errno=ENOSYS; return -1; }
unsigned alarm(unsigned n) { errno=ENOSYS; return 0; }
char *strsignal(int n) { return "signal"; }
int _dl_find_object(void *addr, void *obj) { return -1; }
struct mem_stats { size_t fields[10]; };
struct mem_stats mallinfo2(void) { return (struct mem_stats){0}; }
static void no_passes(void *builder) {}
struct plugin { unsigned api; const char *name, *version; void (*callback)(void*); };
struct plugin _Z18getPollyPluginInfov(void) {
    return (struct plugin){1,"SrvrOS","1",no_passes};
}

// The archive's recursive mutex layout is not the SDK layout. This
// compiler has one thread, including code generation. Refuse thread
// creation and use compiler-local nesting counts for the GNU locks.
int cc_thread_create(void *thread, const void *attrs, void *fn, void *arg) { return ENOTSUP; }
int cc_mutex_lock(unsigned *m) { ++*m; return 0; }
int cc_mutex_unlock(unsigned *m) { if (!*m) abort(); --*m; return 0; }
int cc_rwlock_rdlock(unsigned *m) { return cc_mutex_lock(m); }
int cc_rwlock_wrlock(unsigned *m) { return cc_mutex_lock(m); }
int cc_rwlock_unlock(unsigned *m) { return cc_mutex_unlock(m); }

// The SDK allocates large objects with mmap, but the many smaller
// allocations in a single generated GCC unit can exhaust the break.
// Extend only this single-threaded compiler's allocator on demand.
extern void *__real_sbrk(intptr_t);
void *__wrap_sbrk(intptr_t increment) {
    const size_t limit = 1024u * 1024 * 1024;
    static unsigned char *arena;
    static size_t used;
    if (!arena) {
        void *p = __real_sbrk(increment);
        if (p != (void *)-1 || increment <= 0) return p;
        p = mmap(NULL, limit, PROT_READ | PROT_WRITE,
                 MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (p == MAP_FAILED) return (void *)-1;
        arena = p;
    }
    if (increment < 0 || (size_t)increment > limit - used) {
        errno = ENOMEM;
        return (void *)-1;
    }
    void *p = arena + used;
    used += increment;
    return p;
}

// A single compilation creates tens of thousands of small, long-lived
// objects. Reuse size classes inside 1 MiB slabs to avoid a full SDK heap
// walk on every allocation. The OS releases all slabs on process exit.
// Pointers returned by SDK routines such as strdup stay on the SDK heap.
enum { SLAB_BYTES = 1 << 20, CLASSES = 13 };
struct slab {
    struct slab *next;
    size_t used;
    unsigned char data[SLAB_BYTES];
};
struct block {
    size_t capacity;
    struct block *next;
};
static struct slab *slabs;
static struct block *available[CLASSES];

static int in_pool(void *p) {
    for (struct slab *s = slabs; s; s = s->next)
        if ((uintptr_t)p - (uintptr_t)s->data < s->used) return 1;
    return 0;
}

void *cc_malloc(size_t n) {
    size_t size = 16;
    int index = 0;
    if (n > (16u << (CLASSES - 1))) return malloc(n);
    while (size < n) { size *= 2; index++; }
    struct block *b = available[index];
    if (b) {
        available[index] = b->next;
    } else {
        if (!slabs || SLAB_BYTES - slabs->used < size + sizeof(*b)) {
            struct slab *s = malloc(sizeof(*s));
            if (!s) return NULL;
            s->next = slabs;
            s->used = 0;
            slabs = s;
        }
        b = (void *)(slabs->data + slabs->used);
        slabs->used += size + sizeof(*b);
        b->capacity = size;
    }
    return b + 1;
}
void cc_free(void *p) {
    if (!p) return;
    if (!in_pool(p)) { free(p); return; }
    struct block *b = (struct block *)p - 1;
    int index = __builtin_ctzl(b->capacity) - 4;
    b->next = available[index];
    available[index] = b;
}
void *cc_calloc(size_t count, size_t size) {
    size_t n;
    if (__builtin_mul_overflow(count, size, &n)) { errno = ENOMEM; return NULL; }
    void *p = cc_malloc(n);
    return p ? memset(p, 0, n) : NULL;
}
void *cc_realloc(void *p, size_t size) {
    if (!p) return cc_malloc(size);
    if (!in_pool(p)) return realloc(p, size);
    if (!size) { cc_free(p); return NULL; }
    struct block *b = (struct block *)p - 1;
    if (size <= b->capacity) return p;
    void *result = cc_malloc(size);
    if (result) { memcpy(result, p, b->capacity); cc_free(p); }
    return result;
}
