#include <config.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <unistd.h>
#include <errno.h>
#include <string.h>
#include <spawn.h>
#include <sys/wait.h>
#include <error.h>
#include <progname.h>
#include <obstack.h>
#include <mbswidth.h>

extern char **environ;

const char *getprogname(void) { return program_name; }
const char *locale_charset(void) { return "UTF-8"; }

void close_stdout(void)
{
    if (ferror(stdout) || fclose(stdout))
        _exit(EXIT_FAILURE);
}

/* Diagnostic caret positioning on a terminal with fixed-width characters. */
int mbsnwidth(const char *s, size_t len, int flags)
{
    int cols = 0;
    (void)flags;
    for (size_t i = 0; i < len; i++)
        if (((unsigned char)s[i] & 0xc0) != 0x80) cols++;
    return cols;
}

int obstack_printf(struct obstack *obs, const char *fmt, ...)
{
    va_list args;
    char *p;
    va_start(args, fmt);
    int len = vasprintf(&p, fmt, args);
    va_end(args);
    if (len < 0) error(EXIT_FAILURE, errno, "formatting failed");
    obstack_grow(obs, p, len);
    free(p);
    return len;
}

/* Bison writes macro definitions to the child's stdin and reads the
   generated skeleton from stdout. Keep stderr attached for diagnostics. */
pid_t spawn_m4(const char *m4, char **argv, int fd[2])
{
    int input[2], output[2], rc;
    pid_t child;
    posix_spawn_file_actions_t actions;
    if (pipe(input) || pipe(output))
        error(EXIT_FAILURE, errno, "pipe");
    if ((rc = posix_spawn_file_actions_init(&actions)) ||
        (rc = posix_spawn_file_actions_adddup2(&actions, input[0], 0)) ||
        (rc = posix_spawn_file_actions_adddup2(&actions, output[1], 1)) ||
        (rc = posix_spawn_file_actions_addclose(&actions, input[0])) ||
        (rc = posix_spawn_file_actions_addclose(&actions, input[1])) ||
        (rc = posix_spawn_file_actions_addclose(&actions, output[0])) ||
        (rc = posix_spawn_file_actions_addclose(&actions, output[1])) ||
        (rc = posix_spawnp(&child, m4, &actions, NULL, argv, environ)))
        error(EXIT_FAILURE, rc, "starting %s", m4);
    posix_spawn_file_actions_destroy(&actions);
    close(input[0]);
    close(output[1]);
    fd[0] = output[0];
    fd[1] = input[1];
    return child;
}

void wait_m4(pid_t pid)
{
    int status;
    while (waitpid(pid, &status, 0) < 0)
        if (errno != EINTR) error(EXIT_FAILURE, errno, "waiting for M4");
    if (status) error(EXIT_FAILURE, 0, "M4 failed");
}
