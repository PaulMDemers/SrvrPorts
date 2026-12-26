/* SPDX-License-Identifier: MIT
 * Build-only driver for running stage one GCC and GNU as inside SrvrOS.
 * Read profiles verbatim so string macros survive the shell. */
#include <errno.h>
#include <fcntl.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

extern char **environ;

static int run(char **args) {
    pid_t pid;
    int err = posix_spawnp(&pid, args[0], NULL, NULL, args, environ);
    if (err) {
        fprintf(stderr, "gcc: cannot launch %s (%d)\n", args[0], err);
        return 1;
    }
    int status;
    while (waitpid(pid, &status, 0) < 0) {
        if (errno != EINTR) {
            perror("gcc: wait");
            return 1;
        }
    }
    if (!WIFEXITED(status)) {
        fprintf(stderr, "gcc: %s terminated (wait status %d)\n", args[0], status);
        return 1;
    }
    return WEXITSTATUS(status);
}

int main(int argc, char **argv) {
    static char flags[112][256];
    char *args[128];
    int n = 0;
    if (argc != 4) return 2;
    FILE *file = fopen(argv[1], "r");
    if (!file) {
        perror(argv[1]);
        return 1;
    }
    while (n < 112 && fgets(flags[n], sizeof(flags[n]), file)) {
        size_t len = strlen(flags[n]);
        if (!len || flags[n][len - 1] != '\n') return 2;
        flags[n][len - 1] = 0;
        args[n] = flags[n];
        n++;
    }
    if (n == 112 || n == 0 || ferror(file)) return 2;
    fclose(file);
    args[n++] = "-o";
    args[n++] = "unit.s";
    args[n++] = argv[2];
    args[n] = NULL;
    printf("GCC14_COMPILE %s %s\n", argv[3], argv[2]);
    fflush(stdout);
    if (run(args)) return 1;
    if (strstr(argv[2], "/cxx11-ios_failure.cc")) {
        char *fix[] = {"../sdk/bin/python3", "-B", "-S", "../port/stdcxx.py", "ios", NULL};
        if (run(fix)) return 1;
    }
    char *assemble[] = {"../sdk/bin/gas", "--64", "-o", argv[3], "unit.s", NULL};
    if (run(assemble)) return 1;
    unlink("unit.s");
    return 0;
}
