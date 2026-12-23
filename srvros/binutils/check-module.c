/* SPDX-License-Identifier: MIT */
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(void)
{
    char path[512];
    if (!getcwd(path, sizeof path) || strlen(path) + sizeof "/square.so" > sizeof path) return 1;
    strcat(path, "/square.so");
    void *module = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!module) {
        fprintf(stderr, "dlopen: %s\n", dlerror());
        return 1;
    }
    int (*square)(int) = (int (*)(int))dlsym(module, "srvr_square");
    if (!square || square(-7) != 49 || square(6) != 36 || dlclose(module)) return 1;
    puts("GNU_MODULE_OK");
    return 0;
}
