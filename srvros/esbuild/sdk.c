/* Native Go/amd64 service profile. Translate the syscall ABI used by the
 * pinned Go sources to the SrvrOS SDK. Unsupported operations fail ENOSYS. */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <poll.h>
#include <spawn.h>
#include <sys/wait.h>
#include <sys/inotify.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/eventfd.h>
#include <sys/mman.h>
#include <sys/random.h>
#include <sys/stat.h>
#include <sys/uio.h>
#include <time.h>
#include <unistd.h>
#include <srvros/exec_limits.h>
#include <srvros/path_limits.h>
#include <srvros/sys.h>

_Thread_local uintptr_t sdk_stack;
static _Alignas(16) unsigned char initial_stack[128 * 1024];
extern int __real_main(int, char **);

int __wrap_main(int argc, char **argv, char **envp) {
    /* Go walks a contiguous argv/NULL/envp/NULL vector. */
    static char *args[SRV_EXEC_ARGS_MAX + SRV_EXEC_ENV_MAX + 2];
    if (argc < 0 || argc > SRV_EXEC_ARGS_MAX) return 2;
    memcpy(args, argv, argc * sizeof(char *));
    for (int i = 0; envp && envp[i]; i++) {
        if (i >= SRV_EXEC_ENV_MAX) return 2;
        args[argc + 1 + i] = envp[i];
    }
    sdk_stack = (uintptr_t)(initial_stack + sizeof(initial_stack));
    return __real_main(argc, args);
}

struct start {
    long m, g, fn, stack;
    void (*entry)(struct start *);
};

static void *worker(void *arg) {
    struct start start = *(struct start *)arg;
    free(arg);
    /* Retain this pthread's guarded SDK stack while Go uses g0. */
    uintptr_t sp;
    __asm__ volatile("mov %%rsp,%0" : "=r"(sp));
    sdk_stack = (sp - 256) & ~15ul;
    start.entry(&start);
    return NULL;
}

static long new_thread(long stack, long m, long g, long fn, long entry) {
    struct start *s = malloc(sizeof(*s));
    if (!s) return -ENOMEM;
    *s = (struct start){m, g, fn, stack, (void (*)(struct start *))entry};
    pthread_t t;
    int e = pthread_create(&t, NULL, worker, s);
    if (e) { free(s); return -e; }
    pthread_detach(t);
    return (long)t;
}

struct go_stat {
    uint64_t dev, ino, nlink;
    uint32_t mode, uid, gid, pad;
    uint64_t rdev, size, blksize, blocks;
    struct timespec atim, mtim, ctim;
    long unused[3];
};

static long metadata(int fd, const char *path, struct go_stat *out, int flags) {
    struct stat st;
    if ((path ? fstatat(fd, path, &st, flags) : fstat(fd, &st)) < 0) return -errno;
    *out = (struct go_stat){st.st_dev,st.st_ino,st.st_nlink,st.st_mode,st.st_uid,st.st_gid,0,
        st.st_rdev,st.st_size,st.st_blksize,st.st_blocks,st.st_atim,st.st_mtim,st.st_ctim,{0}};
    return 0;
}

static long entries(int fd, char *out, size_t size) {
    struct srv_dirent item;
    size_t used = 0;
    while (size - used >= 280) {
        long r = srv_directory(SRV_DIRECTORY_READ, fd, &item, sizeof(item));
        if (r <= 0) return used ? (long)used : r;
        uint16_t n = (19 + strlen(item.name) + 1 + 7) & ~7;
        if (n > 280) return -ENAMETOOLONG;
        char *p = out + used;
        memset(p, 0, n);
        memcpy(p, &item.inode, 8);
        memcpy(p + 16, &n, 2);
        p[18] = item.type == 1 ? DT_DIR : item.type == 2 ? DT_LNK : DT_REG;
        strcpy(p + 19, item.name);
        used += n;
    }
    return used ? (long)used : -EINVAL;
}

static long result(long r) { return r < 0 ? -errno : r; }

/* Go's os.Executable reads this procfs link. Preserve readlink's
 * truncation and lack of a trailing NUL when using the native query. */
static long go_readlink(int fd, const char *path, char *out, size_t size) {
    if (strcmp(path, "/proc/self/exe") != 0) return result(readlinkat(fd,path,out,size));
    if (!size) return -EINVAL;
    char exe[SRV_PATH_MAX];
    long r = srv_exepath(exe, sizeof(exe));
    if (r < 0) return r;
    size_t n = strlen(exe);
    if (n > size) n = size;
    memcpy(out, exe, n);
    return (long)n;
}

/* Private call from syscall/exec_unix.go. The pipe ends Go passes are
 * close-on-exec. Install only the requested standard streams in the child. */
static long go_spawn(const char *path, char **args, char **env, const char *dir, long *fds) {
    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    if (error) return -error;
    if (*dir) error = posix_spawn_file_actions_addchdir(&actions, dir);
    for (int i = 0; i < 3 && !error; i++) {
        if (fds[i] == i) continue;
        if (fds[i] < 3) error = ENOTSUP; /* no descriptor permutations */
        else error = posix_spawn_file_actions_adddup2(&actions, fds[i], i);
    }
    pid_t pid;
    if (!error) error = posix_spawn(&pid, path, &actions, NULL, args, env);
    posix_spawn_file_actions_destroy(&actions);
    return error ? -error : pid;
}

long srvdispatch(long *v) {
    long a=v[1], b=v[2], c=v[3], d=v[4], e=v[5], f=v[6];
    switch ((int)v[0]) {
    case 0: return result(read(a,(void *)b,c));
    case 1: return result(write(a,(void *)b,c));
    case 3: return result(close(a));
    case 4: case 6: return metadata(AT_FDCWD,(void *)a,(void *)b,v[0]==6 ? AT_SYMLINK_NOFOLLOW : 0);
    case 5: return metadata(a,NULL,(void *)b,0);
    case 7: return result(poll((struct pollfd *)a,b,c));
    case 8: return result(lseek(a,b,c));
    case 9: {
        /* Go commits/recycles anonymous reservations with MAP_FIXED. */
        if ((d & (MAP_FIXED | MAP_ANONYMOUS)) == (MAP_FIXED | MAP_ANONYMOUS)) {
            if (madvise((void *)a,b,MADV_DONTNEED) || mprotect((void *)a,b,c)) return -errno;
            return a;
        }
        void *p=mmap((void *)a,b,c,d,e,f);
        return p==MAP_FAILED ? -errno : (long)p;
    }
    case 10: return result(mprotect((void *)a,b,c));
    case 11: return result(munmap((void *)a,b));
    case 12: return (long)sbrk(0);
    case 14: if (c) *(uint64_t *)c=0; return 0;
    case 16: return -ENOTTY;
    case 17: return result(pread(a,(void *)b,c,d));
    case 20: return result(writev(a,(void *)b,c));
    case 24: srv_yield(); return 0;
    case 28: return result(madvise((void *)a,b,c));
    case 35: return result(nanosleep((void *)a,(void *)b));
    case 39: return getpid();
    case 56: return new_thread(b,c,d,e,f);
    case 60: pthread_exit((void *)a);
    case 0x535201: return go_spawn((void *)a,(void *)b,(void *)c,(void *)d,(void *)e);
    case 61: return result(waitpid((int)a,(int *)b,(int)c));
    case 62: return result(kill((int)a,(int)b));
    case 72: return result(fcntl(a,b,(int)c));
    case 79: return getcwd((void *)a,b) ? (long)strlen((void *)a)+1 : -errno;
    case 80: return result(chdir((void *)a));
    case 89: return go_readlink(AT_FDCWD,(void *)a,(void *)b,c);
    case 102: return getuid();
    case 104: return getgid();
    case 107: return geteuid();
    case 108: return getegid();
    case 131: if (b) { memset((void *)b,0,24); ((int *)b)[2]=2; } return 0;
    case 186: return srv_thread_self();
    case 202: {
        if ((b & 127)==1) return srv_futex_wake((void *)a,(uint32_t)c);
        if ((b & 127)!=0) return -ENOSYS;
        struct timespec *t=(void *)d;
        uint64_t ticks=t ? t->tv_sec*100+(t->tv_nsec+9999999)/10000000 : 0;
        if (t && !ticks) return -ETIMEDOUT;
        return srv_futex_wait((void *)a,c,ticks);
    }
    case 217: return entries(a,(void *)b,c);
    case 228: return result(clock_gettime(a,(void *)b));
    case 231: _exit(a);
    case 233: return result(epoll_ctl(a,b,c,(void *)d));
    /* O_LARGEFILE and O_NOCTTY have no effect on the SDK filesystem. */
    case 257: return result(openat(a,(void *)b,c & ~(0x8000 | 0x100),d));
    case 258: return result(mkdirat(a,(void *)b,c));
    case 262: return metadata(a,(void *)b,(void *)c,d);
    case 263: return result(unlinkat(a,(void *)b,c));
    case 267: return go_readlink(a,(void *)b,(void *)c,d);
    case 269: return (int)a==AT_FDCWD ? result(access((void *)b,c)) : -ENOSYS;
    case 253: return result(inotify_init());
    case 254: return result(inotify_add_watch(a,(const char *)b,c));
    case 255: return result(inotify_rm_watch(a,b));
    case 271: /* ppoll, as used by Go's Unix file watchers */
        if (d && e != sizeof(sigset_t)) return -EINVAL;
        return result(ppoll((struct pollfd *)a,b,(void *)c,(void *)d));
    case 281: return result(epoll_wait(a,(void *)b,c,d));
    case 290: return result(eventfd(a,b));
    case 291: return result(epoll_create1(a));
    case 293: return result(pipe2((int *)a,b));
    case 294: return result(inotify_init1(a));
    case 318: return result(getrandom((void *)a,b,c));
    default: return -ENOSYS;
    }
}
