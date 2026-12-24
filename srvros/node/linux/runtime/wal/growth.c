/* Grow past 16 MiB in a child while the parent retains a shared prefix. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdint.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#define CHECK(expr) do { if (!(expr)) { \
    printf("file growth failure line %d errno %d\n", __LINE__, errno); return 1; \
} } while (0)

int main(void) {
    const char *path = "/fat/apps/archive.app/probe";
    enum { page = 4096, end = 17 * 1024 * 1024, rw = PROT_READ | PROT_WRITE };
    int fd = open(path, O_RDWR | O_CREAT | O_EXCL, 0600);
    CHECK(fd >= 0 && ftruncate(fd, page) == 0);
    char *first = mmap(NULL, page, rw, MAP_SHARED, fd, 0);
    CHECK(first != MAP_FAILED);
    first[0] = 'A';
    pid_t child = fork();
    CHECK(child >= 0);
    if (!child) {
        CHECK(ftruncate(fd, end + page) == 0 && first[0] == 'A');
        char *last = mmap(NULL, page, rw, MAP_SHARED, fd, end);
        CHECK(last != MAP_FAILED && last[0] == 0);
        last[0] = 'B';
        CHECK(pwrite(fd, "C", 1, end + 2 * page - 1) == 1);
        CHECK(last[0] == 'B');
        first[1] = 'D';
        return 0;
    }
    int status;
    CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status));
    CHECK(first[0] == 'A' && first[1] == 'D');
    char *tail = mmap(NULL, 2 * page, rw, MAP_SHARED, fd, end);
    CHECK(tail != MAP_FAILED && tail[0] == 'B' && tail[2 * page - 1] == 'C');
    CHECK(ftruncate(fd, INT64_MAX) < 0 && ftruncate(fd, page) < 0);
    struct stat st;
    CHECK(fstat(fd, &st) == 0 && st.st_size == end + 2 * page);
    CHECK(lseek(fd, 0, SEEK_END) == st.st_size && write(fd, "E", 1) == 1);
    CHECK(close(fd) == 0);
    tail[page] = 'F';
    CHECK(msync(first, page, MS_SYNC) == 0 && munmap(first, page) == 0);
    CHECK(munmap(tail, 2 * page) == 0);
    fd = open(path, O_RDONLY);
    char bytes[2];
    CHECK(fd >= 0 && pread(fd, bytes, 2, 0) == 2 && bytes[0] == 'A' && bytes[1] == 'D');
    CHECK(pread(fd, bytes, 2, end - 1) == 2 && !bytes[0] && bytes[1] == 'B');
    CHECK(pread(fd, bytes, 1, end + page) == 1 && bytes[0] == 'F');
    CHECK(pread(fd, bytes, 2, end + 2 * page - 1) == 2 && bytes[0] == 'C' && bytes[1] == 'E');
    CHECK(close(fd) == 0 && unlink(path) == 0);
    puts("17 MiB shared growth, fork, range failure, writeback and reopen passed");
    return 0;
}
