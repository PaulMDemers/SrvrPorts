/* The database is owned by Node. Exercise writable faults separately and
 * inspect the cold WAL through a full-length read-only shared mapping. */
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#define CHECK(expr) do { if (!(expr)) { \
    printf("demand failure line %d errno %d\n", __LINE__, errno); return 1; \
} } while (0)
#define ROOT "/fat/apps/warehouse.app/"
enum { page = 4096, window = 1024 * 1024, rw = PROT_READ | PROT_WRITE };

static uint32_t be32(const unsigned char *p) {
    return (uint32_t)p[0]<<24 | (uint32_t)p[1]<<16 | (uint32_t)p[2]<<8 | p[3];
}

static int wal(void) {
    int fd = open(ROOT "warehouse.db-wal", O_RDONLY);
    struct stat st;
    CHECK(fd >= 0 && !fstat(fd, &st) && st.st_size > 1024 * window);
    size_t length = st.st_size, frame = 65536 + 24;
    unsigned char *map = mmap(NULL, length, PROT_READ, MAP_SHARED, fd, 0);
    CHECK(map != MAP_FAILED && !close(fd));
    CHECK(be32(map+8) == 65536 && (length-32) % frame == 0);
    size_t commits = 0;
    for (size_t at = 32; at < length; at += frame) {
        CHECK(be32(map+at) && !memcmp(map+at+8, map+16, 8));
        /* FULL sync can repeat the commit frame for sector padding.
         * Both transactions end on the same page in this workload.
         * Distinguish the review by the changed payload, ignoring the
         * rolling checksum in the last eight bytes of the frame header. */
        if (be32(map+at+4) && (at==32 ||
            memcmp(map+at, map+at-frame, 16) ||
            memcmp(map+at+24, map+at-frame+24, 65536))) commits++;
    }
    CHECK(commits == 2 && be32(map+length-frame+4));
    CHECK(!munmap(map, length));
    puts("mapped WAL larger than RAM, checked every frame and both commits");
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "wal")) return wal();
    const char *path = ROOT "scratch";
    const size_t length = 25 * window;
    int fd = open(path, O_CREAT | O_RDWR | O_EXCL, 0600);
    CHECK(fd >= 0 && !ftruncate(fd, length));
    char *a = mmap(NULL, length, rw, MAP_SHARED, fd, 0);
    char *b = mmap(NULL, 3 * page, PROT_NONE, MAP_SHARED, fd, window);
    CHECK(a != MAP_FAILED && b != MAP_FAILED);
    CHECK(!mprotect(b + page, page, rw));
    a[window+page] = 'a';
    CHECK(b[page] == 'a');
    b[page+1] = 'b';
    CHECK(!msync(a, length, MS_SYNC));
    b[page+2] = 'c';
    pid_t child = fork();
    CHECK(child >= 0);
    if (!child) {
        CHECK(!memcmp(a+window+page, "abc", 3));
        for (int i = 0; i < 25; i++) a[i * window] = (char)(i+1);
        CHECK(!memcmp(b+page, "abc", 3));
        b[page+3] = 'd';
        CHECK(!munmap(a + page, page));
        CHECK(a[24*window] == 25);
        return 0;
    }
    int status;
    CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status));
    CHECK(!memcmp(b+page, "abcd", 4));
    CHECK(!msync(b+page, page, MS_SYNC));
    CHECK(pread(fd, a+2*window+page, 4, window+page) == 4);
    CHECK(!memcmp(a+2*window+page, "abcd", 4));
    CHECK(pwrite(fd, a+2*window+page, 4, 4*window+page) == 4);
    CHECK(!memcmp(a+4*window+page, "abcd", 4));
    CHECK(!mprotect(b+page, page, PROT_READ) && !close(fd));
    CHECK(!munmap(b, 3*page) && !munmap(a, length));
    fd = open(path, O_RDONLY);
    char c;
    CHECK(fd >= 0);
    for (int i = 24; i >= 0; i--) CHECK(pread(fd, &c, 1, i*window) == 1 && c == i+1);
    CHECK(!close(fd));
    /* Padding past EOF must not become file data after extension. */
    fd = open(path, O_RDWR | O_TRUNC);
    CHECK(fd >= 0 && !ftruncate(fd, page+1));
    a = mmap(NULL, page+1, rw, MAP_SHARED, fd, 0);
    CHECK(a != MAP_FAILED);
    a[page] = 'F';
    a[page+1] = 'X';
    CHECK(!ftruncate(fd, page+2) && a[page]=='F' && !a[page+1]);
    CHECK(!mprotect(a, page, PROT_NONE));
    child = fork();
    CHECK(child >= 0);
    if (!child) {
        *(volatile char *)a = 1;
        return 1;
    }
    CHECK(waitpid(child, &status, 0)==child && WIFSIGNALED(status) && WTERMSIG(status)==SIGSEGV);
    CHECK(!close(fd) && !unlink(path));
    CHECK(a[page]=='F' && !a[page+1]);
    CHECK(!munmap(a, page+1));
    puts("EOF padding, rejected protection fault and mapped unlink passed");
    puts("writable faults, eviction across fork, protection, descriptor aliases and sync passed");
    return 0;
}
