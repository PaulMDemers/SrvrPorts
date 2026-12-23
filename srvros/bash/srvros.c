/* Bash only calls fpurge on stdout/stderr around fork and redirects.
 * Keep both unbuffered from shell initialization and after fd changes, so
 * a child cannot inherit pending output destined for the parent's stream. */
#include <stdio.h>
#include <errno.h>

int sh_setlinebuf(FILE *stream) {
    return setvbuf(stream, NULL, _IONBF, 0);
}

int fpurge(FILE *stream) {
    if (stream == stdout || stream == stderr) return 0;
    errno = ENOTSUP;
    return -1;
}

#ifdef __srvros__
/* Noninteractive reads use select. There is no SIGALRM timer or /dev/tty
 * on the target for the optional interactive prompt checks. */
unsigned int bash_alarm(unsigned int seconds) {
    if (seconds == 0) return 0;
    errno = ENOSYS;
    return (unsigned int)-1;
}

char *bash_ttyname(int fd) {
    (void)fd;
    errno = ENOTTY;
    return NULL;
}
#endif
