/* Exercise a real child under the same kind of PTY used by deskterm. */
#include <srvros/sys.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <poll.h>

extern char **environ;

int main(void)
{
    int pair[2];
    char program[1024];
    struct winsize size = { .ws_row = 24, .ws_col = 80 };
    if (!getcwd(program, sizeof(program) - 5) || srv_pty_create(pair) ||
        ioctl(pair[0], TIOCSWINSZ, &size)) {
        perror("nano PTY setup");
        return 1;
    }
    strcat(program, "/nano");
    char path[] = "nano-test.XXXXXX";
    int fd = mkstemp(path);
    if (fd < 0) {
        perror("mkstemp");
        return 1;
    }
    close(fd);

    char *argv[] = { program, "-t", path, NULL };
    struct srv_exec_request req = {
        .path = program, .argv = argv, .envp = environ,
        .flags = SRV_EXEC_BACKGROUND, .process_group = UINT64_MAX, .foreground = 1,
        .stdin_fd = pair[1], .stdout_fd = pair[1], .stderr_fd = pair[1]
    };
    long pid = srv_exec(&req);
    close(pair[1]);
    int sent = 0, status = -1, ok = 0, exited = 0;
    char output[16384];
    size_t length = 0;
    if (pid > 0) {
        for (int i = 0; i < 1000; ++i) {
            pid_t result = waitpid(pid, &status, WNOHANG);
            if (result == pid) {
                exited = 1;
                break;
            }
            if (result < 0 && errno != EINTR) break;
            struct pollfd p = { pair[0], POLLIN, 0 };
            if (poll(&p, 1, 20) <= 0) continue;
            if (!(p.revents & POLLIN)) {
                usleep(10000);
                continue;
            }
            ssize_t n = read(pair[0], output + length, sizeof(output) - length - 1);
            if (n <= 0) { usleep(10000); continue; }
            length += n;
            output[length] = 0;
            /* Cursor becomes visible only once nano is waiting for input. */
            if (!sent && strstr(output, "\033[?25h")) {
                if (write(pair[0], "abc\030", 4) != 4) break;
                sent = 1;
            }
            if (length + 1 == sizeof(output)) break;
        }
        if (!exited) {
            kill(pid, SIGKILL);
            waitpid(pid, NULL, 0);
        }
    }
    close(pair[0]);
    FILE *fp = fopen(path, "r");
    if (fp) {
        char text[8];
        ok = sent && exited && !status && fread(text, 1, sizeof(text), fp) == 4 &&
             !memcmp(text, "abc\n", 4);
        fclose(fp);
    }
    unlink(path);
    if (!ok) {
        fprintf(stderr, "nano PTY failed pid=%ld sent=%d status=%d output=%zu\n",
                pid, sent, status, length);
        return 1;
    }
    puts("NANO_PTY_OK");
    return 0;
}
