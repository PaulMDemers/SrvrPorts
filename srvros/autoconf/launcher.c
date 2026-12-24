/* SrvrOS exec runs ELF. Delegate the installed script to static Perl while
 * preserving the caller's current project directory and environment. */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(int argc, char **argv) {
    char **args = calloc(argc + 2, sizeof(*args));
    if (!args) return 1;
    args[0] = PERL_PATH;
    args[1] = SCRIPT_PATH;
    for (int i = 1; i < argc; ++i) args[i + 1] = argv[i];
    execv(args[0], args);
    perror(args[0]);
    return 1;
}
