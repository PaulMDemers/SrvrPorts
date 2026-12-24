/* SrvrOS does not require executable Python source files. */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <srvros/exec_limits.h>
int main(int argc, char **argv) {
    char *args[SRV_EXEC_ARGS_MAX+1] = {
#ifdef SRVRPORTS
        "/out/local/bin/python3", "-B", "-S", "/out/local/share/meson/meson.py"
#else
        "/devkit/sdk/bin/python3", "-B", "-S", "/devkit/sdk/meson/meson.py"
#endif
    };
#ifdef SRVRPORTS
    if (setenv("CC", "/fat/bin/cc", 0) || setenv("NINJA", "/out/local/bin/samu", 0)) {
        perror("meson environment");
        return 1;
    }
#endif
    if (argc + 3 > SRV_EXEC_ARGS_MAX) return 2;
    for (int i = 1; i < argc; ++i) args[i+3] = argv[i];
    execv(args[0], args);
    perror(args[0]);
    return 1;
}
