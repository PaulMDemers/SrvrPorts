/* Guest SDK check before starting the two independent Node processes. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#define CHECK(expr) do { if (!(expr)) { \
    printf("shared file failure line %d errno %d\n", __LINE__, errno); return 1; \
} } while (0)

int main(void) {
    const char *path = "/fat/apps/tickets.app/views";
    enum { page = 4096, rw = PROT_READ | PROT_WRITE };
    int fd = open(path, O_CREAT | O_EXCL | O_RDWR, 0600);
    CHECK(fd >= 0 && ftruncate(fd, 3 * page) == 0);
    char *view = mmap(NULL, 3 * page, rw, MAP_SHARED, fd, 0);
    CHECK(view != MAP_FAILED);
    view[0] = 'a';
    view[2 * page] = 'b';
    CHECK(ftruncate(fd, page) < 0);
    CHECK(close(fd) == 0);
    fd = open(path, O_RDONLY);
    CHECK(fd >= 0);
    CHECK(mmap(NULL, page, rw, MAP_SHARED, fd, 0) == MAP_FAILED && errno == EACCES);
    char *ro = mmap(NULL, page, PROT_NONE, MAP_SHARED, fd, 2 * page);
    CHECK(ro != MAP_FAILED && mprotect(ro, page, rw) < 0 && errno == EACCES);
    CHECK(mprotect(ro, page, PROT_READ) == 0 && ro[0] == 'b');
    char *copy = mmap(NULL, page, rw, MAP_PRIVATE, fd, 0);
    CHECK(copy != MAP_FAILED && copy[0] == 'a');
    copy[0] = 'x';
    CHECK(close(fd) == 0 && view[0] == 'a');
    CHECK(munmap(view + page, page) == 0);
    pid_t pid = fork();
    CHECK(pid >= 0);
    if (!pid) {
        view[0] = 'c';
        fd = open(path, O_RDWR);
        CHECK(fd >= 0 && pwrite(fd, "d", 1, 2 * page) == 1);
        CHECK(ro[0] == 'd');
        return 0;
    }
    int status;
    CHECK(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    CHECK(view[0] == 'c' && copy[0] == 'x' && ro[0] == 'd');
    CHECK(msync(view, page, MS_SYNC) == 0);
    view[2 * page] = 'e';
    CHECK(munmap(copy, page) == 0 && munmap(ro, page) == 0);
    CHECK(munmap(view, page) == 0 && munmap(view + 2 * page, page) == 0);
    fd = open(path, O_RDONLY);
    char c;
    CHECK(fd >= 0 && pread(fd, &c, 1, 0) == 1 && c == 'c');
    CHECK(pread(fd, &c, 1, 2 * page) == 1 && c == 'e');
    CHECK(close(fd) == 0 && unlink(path) == 0);
    puts("shared file permissions, private copy, fork, split, sync and reopen passed");
    return 0;
}
