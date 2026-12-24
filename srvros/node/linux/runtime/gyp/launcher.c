/* npm bin links on the link-free guest. Copies of this executable in
 * .bin carry a relative JS path followed by its little-endian length. */
#include <srvros/exec_limits.h>
#include <srvros/path_limits.h>
#include <srvros/sys.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int bin_script(char *path) {
    FILE *file = fopen(path, "rb");
    if (!file) return -1;
    uint32_t length;
    char *name = strrchr(path, '/');
    int result = -1;
    if (name && !fseek(file, -(long)sizeof(length), SEEK_END) &&
        fread(&length, sizeof(length), 1, file) == 1 &&
        length && length < SRV_PATH_MAX - (name + 1 - path) &&
        !fseek(file, -(long)(length + sizeof(length)), SEEK_END) &&
        fread(name + 1, 1, length, file) == length) {
        name[1 + length] = 0;
        result = 0;
    }
    fclose(file);
    return result;
}

int main(int argc, char **argv) {
    char path[SRV_PATH_MAX];
    long n = srv_exepath(path, sizeof(path));
    if (n <= 0 || n >= SRV_PATH_MAX || argc < 1 || argc >= SRV_EXEC_ARGS_MAX) return 2;
    path[n] = 0;
    char *args[SRV_EXEC_ARGS_MAX + 1] = {"/fat/bin/node", path};
    if (!strcmp(path, "/fat/bin/node-gyp")) {
        args[1] = "/fat/apps/npm.app/node_modules/node-gyp/bin/node-gyp.js";
    } else if (bin_script(path)) {
        fprintf(stderr, "npm: invalid bin launcher\n");
        return 1;
    }
    for (int i = 1; i < argc; i++) args[i + 1] = argv[i];
    // Package CLIs such as node-gyp-build must build for SrvrOS. Do not
    // pass this legacy package setting to the npm CLI itself.
    if (setenv("npm_config_build_from_source", "true", 0)) return 1;
    if (setenv("HOME", "/fat/home", 0) || setenv("PATH", "/fat/bin", 0) ||
        setenv("TMPDIR", "/fat/tmp", 0)) return 1;
    execv(args[0], args);
    perror("node exec");
    return 1;
}
