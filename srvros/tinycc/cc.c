// File-only driver for the static SrvrOS SDK. All inputs must be trusted.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "libtcc.h"

#ifndef SDK
#define SDK "/fat/sdk"
#endif

#ifdef SRVROS_BOOTSTRAP
#define RUNTIME SDK "/bootstrap/runtime.o"
#else
#define RUNTIME SDK "/runtime.o"
#endif

// Keep library searches inside the explicit paths and the matched SDK.
// libtcc's configured fallback paths can refer to the host when cross-testing.
static int add_input(TCCState *s, const char *name, const char *output,
                     const struct stat *dest) {
    struct stat src;
    if (!strcmp(output, name) ||
        (dest && dest->st_ino && !stat(name, &src) &&
         dest->st_dev == src.st_dev && dest->st_ino == src.st_ino)) {
        fputs("cc: output would overwrite an input file\n", stderr);
        return 1;
    }
    if (tcc_add_file(s, name)) return 1;
    tcc_set_options(s, "-x none");
    return 0;
}

static int compile(int argc, char **argv, TCCState *s) {
    const char *output = NULL;
    const char *dirs[32];
    int ndirs = 0;
    int object = 0, count = 0, partial = 0, nostdlib = 0;
    const char *tool = strrchr(argv[0], '/');
    tool = tool ? tool + 1 : argv[0];
    int assembler = !strcmp(tool, "as"), linker = !strcmp(tool, "ld");
    object = assembler;
    nostdlib = linker;
    tcc_set_lib_path(s, SDK);
    tcc_set_options(s, "-static -nostdlib");
#ifdef SRVROS_DEVKIT
    // Larger language runtimes need room for both static data and brk.
    // The SrvrOS ELF loader places the stack above an image at 16 MiB.
    tcc_set_options(s, "-Wl,-Ttext=1000000");
#endif
    tcc_define_symbol(s, "__srvros__", "1");
    for (int i = 1; i < argc; ++i) {
        char *arg = argv[i];
        if (assembler && !strcmp(arg, "--64")) {
            continue;
        } else if (linker && !strcmp(arg, "-m") && i+1 < argc && !strcmp(argv[i+1], "elf_x86_64")) {
            ++i;
        } else if (!strcmp(arg, "-static")) {
            continue;
        } else if (!strcmp(arg, "-c")) {
            object = 1;
        } else if (!strcmp(arg, "-r")) {
            partial = 1;
        } else if (!strcmp(arg, "-mno-sse")) {
            tcc_set_options(s, "-mno-sse");
        } else if (!strcmp(arg, "-nostdlib")) {
            nostdlib = 1;
        } else if (!strcmp(arg, "-o") && !output && i + 1 < argc) {
            output = argv[++i];
        } else if (!strncmp(arg, "-L", 2) || !strncmp(arg, "-I", 2)) {
            const char *dir = arg[2] ? arg + 2 : (++i < argc ? argv[i] : NULL);
            if (!dir || !*dir) return 2;
            if (arg[1] == 'L') {
                if (ndirs >= 31) return 2;
                dirs[ndirs++] = dir;
            } else if (tcc_add_include_path(s, dir)) return 1;
        } else if (!strncmp(arg, "-l", 2) && arg[2] && !strchr(arg, '/')) {
            argv[++count] = arg;
        } else if (!strncmp(arg, "-D", 2) && arg[2]) {
            char *value = strchr(arg + 2, '=');
            if (value) *value++ = 0;
            tcc_define_symbol(s, arg + 2, value ? value : "1");
        } else {
            const char *ext = strrchr(arg, '.');
            if (*arg == '-' || !ext || (strcmp(ext, ".c") && strcmp(ext, ".S") && strcmp(ext, ".s") && strcmp(ext, ".o") && strcmp(ext, ".a"))) return 2;
            argv[1 + count++] = arg;
        }
    }
    if (!count || !output || !*output || (object && (count != 1 || partial))) return 2;
    if (assembler) {
        const char *ext = strrchr(argv[1], '.');
        if (!ext || (strcmp(ext, ".s") && strcmp(ext, ".S"))) return 2;
    }
    object |= partial;
    if (tcc_set_output_type(s, object ? TCC_OUTPUT_OBJ : TCC_OUTPUT_EXE)) return 1;
    struct stat st, st_input;
    const struct stat *dest = stat(output, &st) ? NULL : &st;
    dirs[ndirs++] = SDK "/lib";
    for (int i = 1; i <= count; ++i) {
        const char *name = argv[i];
        char path[512];
        if (*name == '-') {
            if (object && !partial) return 2;
            int j;
            for (j = 0; j < ndirs; ++j) {
                int n = snprintf(path, sizeof path, "%s/lib%s.a", dirs[j], name + 2);
                if (n < 0 || n >= (int)sizeof path) return 2;
                if (!stat(path, &st_input)) break;
            }
            if (j == ndirs) {
                fprintf(stderr, "cc: cannot find %s\n", name);
                return 1;
            }
            name = path;
        }
        if (add_input(s, name, output, dest)) return 1;
    }
    if (!object && !nostdlib) {
#ifdef SRVROS_ARCHIVES
        // Resolve desktop calls in both directions across the two libraries.
        const char *libs[] = {SDK "/lib/crt.o", SDK "/lib/libsrvrui.a", SDK "/lib/libc.a",
                              SDK "/lib/libsrvrui.a", SDK "/lib/libc.a"};
        for (unsigned i = 0; i < sizeof libs / sizeof *libs; ++i)
            if (add_input(s, libs[i], output, dest)) return 1;
#else
        if (add_input(s, RUNTIME, output, dest)) return 1;
#endif
    }

    // Keep the previous executable intact on compile, link or write failure.
    char temp[512];
    if (snprintf(temp, sizeof(temp), "%s.XXXXXX", output) >= (int)sizeof(temp)) return 2;
    int fd = mkstemp(temp);
    if (fd < 0) {
        perror(output);
        return 1;
    }
    if (close(fd) || tcc_output_file(s, temp) || chmod(temp, object ? 0644 : 0755) ||
        rename(temp, output)) {
        fprintf(stderr, "cc: cannot produce %s\n", output);
        unlink(temp);
        return 1;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--version")) {
        puts("SrvrOS cc (TinyCC 0.9.27) x86_64-srvros");
        return 0;
    }
    TCCState *s = tcc_new();
    if (!s) return 1;
    int status = compile(argc, argv, s);
    tcc_delete(s);
    if (status == 2) fputs("usage: cc [-c|-r] [-nostdlib] [-mno-sse] [-Idir] [-Ldir] [-Dname[=value]] -o output input.c [more.c file.S file.o file.a -lname ...]\n", stderr);
    return status;
}
