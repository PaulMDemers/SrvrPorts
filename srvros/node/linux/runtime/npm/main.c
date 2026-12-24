/* Preserve argv, the caller's environment and cwd across the npm launcher. */
#include <srvros/exec_limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char** argv) {
    if (argc < 1 || argc >= SRV_EXEC_ARGS_MAX) return 2;
    /* Install this binary under both names. Let the bundled npx CLI
     * translate its own options and preserve the caller's argument vector. */
    const char* base = strrchr(argv[0], '/');
    const char* command = base ? base + 1 : argv[0];
    char* args[SRV_EXEC_ARGS_MAX + 1] = {
        "/fat/bin/node",
        strcmp(command, "npx") == 0 ? "/fat/apps/npm.app/bin/npx-cli.js"
                                    : "/fat/apps/npm.app/bin/npm-cli.js"
    };
    for (int i = 1; i < argc; i++) args[i + 1] = argv[i];
    // npm enables Node's optional module compile cache on startup. Avoid
    // hundreds of small exFAT writes on shutdown. Keep npm's own cache.
    if (setenv("NODE_DISABLE_COMPILE_CACHE", "1", 0) ||
        setenv("PATH", "/fat/bin", 0) ||
        setenv("HOME", "/fat/home", 0) ||
        setenv("TMPDIR", "/fat/tmp", 0) ||
        setenv("npm_config_script_shell", "/fat/bin/sh", 0) ||
        setenv("npm_config_update_notifier", "false", 0)) {
        perror("npm environment");
        return 1;
    }
    execv(args[0], args);
    perror(command);
    return 1;
}
