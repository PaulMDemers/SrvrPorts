#include "../rolldown/abi.c"
#include <spawn.h>
#include <sys/wait.h>

/* Rust's Linux posix_spawn_file_actions_t and pid_t do not match the
 * SDK. Keep both on this side of the boundary. The child inherits stderr,
 * cwd and environment. Only the two dup2 targets survive close-on-exec. */
int srv_spawn_linter(char *const argv[], int ends[2], int64_t *pid) {
    int in[2], out[2];
    if (pipe2(in, O_CLOEXEC)) return errno;
    if (pipe2(out, O_CLOEXEC)) {
        int error = errno;
        close(in[0]);
        close(in[1]);
        return error;
    }
    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    if (!error) {
        error = posix_spawn_file_actions_adddup2(&actions, in[0], STDIN_FILENO);
        if (!error) error = posix_spawn_file_actions_adddup2(&actions, out[1], STDOUT_FILENO);
        if (!error) error = posix_spawn(pid, argv[0], &actions, NULL, argv, NULL);
        posix_spawn_file_actions_destroy(&actions);
    }
    close(in[0]);
    close(out[1]);
    if (error) {
        close(in[1]);
        close(out[0]);
    } else {
        ends[0] = in[1];
        ends[1] = out[0];
    }
    return error;
}

int srv_wait_linter(int64_t pid, int *status) {
    while (waitpid(pid, status, 0) < 0) {
        if (errno != EINTR) return errno;
    }
    return 0;
}

int srv_kill_linter(int64_t pid) {
    return kill(pid, SIGKILL) ? errno : 0;
}
