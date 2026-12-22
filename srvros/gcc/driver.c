/* SPDX-License-Identifier: MIT
 * Bootstrap GCC front-end driver for the SrvrOS SDK. */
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
        fprintf(stderr, "gcc: %s terminated abnormally\n", args[0]);
        return 1;
    }
    return WEXITSTATUS(status);
}

static int usage(void) {
    fputs("usage: gcc|g++ [-S|-c|-E] [-O2] [-std=...] [-Ipath] [-Dname] [-o output]\n"
          "               source [more.c file.o file.a -Ldir -lname ...]\n", stderr);
    return 2;
}

enum mode { LINK, COMPILE, ASSEMBLY, PREPROCESS };
enum kind { C_SOURCE, CPP_SOURCE, ASM_SOURCE, LINK_INPUT };

static int same_file(const char *out, const char *source) {
    struct stat src, dst;
    return !strcmp(source, out) || (!stat(out, &dst) && dst.st_ino && !stat(source, &src) &&
                                   src.st_dev == dst.st_dev && src.st_ino == dst.st_ino);
}

#define MAX_INPUTS 64
#define PATH_BYTES 1024
static char temp[MAX_INPUTS][PATH_BYTES];
static char *front_flags[MAX_INPUTS];
static int flags, stdinc = 1, stdcpp = 1;
static const char *root, *sdk;

static int compile(char *source, char *path, int cpp, enum mode mode) {
    char program[PATH_BYTES], includedir[PATH_BYTES], cxxdir[PATH_BYTES], sdkdir[PATH_BYTES];
    snprintf(program, sizeof program, "%s/%s", root, cpp ? "cc1plus" : "cc1");
    snprintf(includedir, sizeof includedir, "-I%s/include", root);
    snprintf(cxxdir, sizeof cxxdir, "-I%s/cxx", root);
    snprintf(sdkdir, sizeof sdkdir, "-I%s", sdk);
    char *args[MAX_INPUTS + 32];
    int n = 0;
    args[n++] = program;
    args[n++] = "-quiet";
    for (int i = 0; i < flags; ++i) args[n++] = front_flags[i];
    args[n++] = "-nostdinc";
    if (stdinc) {
        if (cpp && stdcpp) args[n++] = cxxdir;
        args[n++] = includedir;
        args[n++] = sdkdir;
        args[n++] = "-I/fat/sdk/include";
    }
    if (mode == PREPROCESS) args[n++] = "-E";
    /* Avoid unwind directives, mergeable section flags and optional skip
     * operands to .p2align unsupported by the bootstrap assembler. */
    args[n++] = "-fno-asynchronous-unwind-tables";
    args[n++] = "-fno-unwind-tables";
    args[n++] = "-fno-merge-constants";
    args[n++] = "-fno-reorder-functions";
    /* GCC 4.2's x86 backend treats zero (including -fno-align-loops)
     * as "use processor defaults". Request byte alignment explicitly. */
    args[n++] = "-falign-functions=1";
    args[n++] = "-falign-loops=1";
    args[n++] = "-falign-jumps=1";
    args[n++] = "-falign-labels=1";
    args[n++] = "-fno-common";
    if (cpp) {
        args[n++] = "-fno-exceptions";
        args[n++] = "-fno-rtti";
        args[n++] = "-fno-weak";
        args[n++] = "-fno-use-cxa-atexit";
    }
    if (path) {
        args[n++] = "-o";
        args[n++] = path;
    }
    args[n++] = source;
    args[n] = NULL;
    return run(args);
}

/* Reserve the complete assembly path exclusively. Avoid truncating a previous
 * output if the front end or the assembler exits unsuccessfully. */
static int temporary(const char *out, char *path) {
    char base[PATH_BYTES - 2];
    int n = snprintf(base, sizeof base, "%s.XXXXXX", out);
    if (n < 0 || n >= (int)sizeof base) return 1;
    int fd = mkstemp(base);
    if (fd < 0) return 1;
    close(fd);
    snprintf(path, PATH_BYTES, "%s.s", base);
    fd = open(path, O_CREAT | O_EXCL | O_WRONLY, 0644);
    unlink(base);
    if (fd < 0) return 1;
    close(fd);
    return 0;
}

int main(int argc, char **argv) {
    const char *name = strrchr(argv[0], '/');
    int cpp = !strcmp(name ? name + 1 : argv[0], "g++");
    if (argc == 2) {
        if (!strcmp(argv[1], "-dumpversion") || !strcmp(argv[1], "-dumpfullversion")) {
            puts("4.2.4");
            return 0;
        }
        if (!strcmp(argv[1], "-dumpmachine")) {
            puts("x86_64-srvros");
            return 0;
        }
        if (!strcmp(argv[1], "--version") || !strcmp(argv[1], "-v")) {
            printf("SrvrOS %s (GCC 4.2.4, TinyCC assembler and linker)\n", cpp ? "g++" : "gcc");
            return 0;
        }
    }
    if (argc > MAX_INPUTS) return usage();
    root = getenv("SRVROS_GCC_ROOT");
    if (!root || !*root) root = "/devkit/sdk/gcc";
    sdk = getenv("SRVROS_INCLUDE");
    if (!sdk || !*sdk) sdk = "/devkit/sdk/include";
    if (strlen(root) > PATH_BYTES - 24 || strlen(sdk) > PATH_BYTES - 3) return usage();
    char *cc = getenv("SRVROS_CC");
    if (!cc || !*cc) cc = access("/devkit/sdk/bin/cc", X_OK) ? "cc" : "/devkit/sdk/bin/cc";

    char *input[MAX_INPUTS], *out = NULL, implicit[PATH_BYTES];
    enum kind types[MAX_INPUTS];
    int count = 0, files = 0, support = cpp;
    enum mode mode = LINK;
    for (int i = 1; i < argc; ++i) {
        char *a = argv[i];
        if (!strcmp(a, "-o") && !out && i + 1 < argc) out = argv[++i];
        else if (!strcmp(a, "-c") && mode == LINK) mode = COMPILE;
        else if (!strcmp(a, "-S") && mode == LINK) mode = ASSEMBLY;
        else if (!strcmp(a, "-E") && mode == LINK) mode = PREPROCESS;
        else if (!strcmp(a, "-nostdinc")) stdinc = 0;
        else if (!strcmp(a, "-nostdinc++")) stdcpp = 0;
        else if (!strcmp(a, "-nostdlib++")) support = 0;
        else if (!strcmp(a, "-static") || !strcmp(a, "-nostdlib") ||
                 ((!strncmp(a, "-L", 2) || !strncmp(a, "-l", 2)) && a[2])) {
            if (!strcmp(a, "-nostdlib")) support = 0;
            types[count] = LINK_INPUT;
            input[count++] = a;
        } else if (!strncmp(a, "-O", 2) || !strncmp(a, "-std=", 5) ||
                   !strncmp(a, "-W", 2) || !strcmp(a, "-pedantic") ||
                   !strcmp(a, "-fno-exceptions") || !strcmp(a, "-fno-rtti") ||
                   !strcmp(a, "-fno-builtin") || !strcmp(a, "-fno-threadsafe-statics") ||
                   !strcmp(a, "-ffreestanding") || !strcmp(a, "-fno-stack-protector") ||
                   !strcmp(a, "-fno-strict-aliasing") || !strcmp(a, "-fno-weak"))
            front_flags[flags++] = a;
        else if (!strncmp(a, "-I", 2) || !strncmp(a, "-D", 2) || !strncmp(a, "-U", 2)) {
            front_flags[flags++] = a;
            if (!a[2]) {
                if (++i >= argc) return usage();
                front_flags[flags++] = argv[i];
            }
        } else {
            const char *ext = strrchr(a, '.');
            if (*a == '-' || !ext) return usage();
            if (!strcmp(ext, ".c")) types[count] = cpp ? CPP_SOURCE : C_SOURCE;
            else if (!strcmp(ext, ".cpp") || !strcmp(ext, ".cc") || !strcmp(ext, ".cxx") ||
                     !strcmp(ext, ".C")) types[count] = CPP_SOURCE;
            else if (!strcmp(ext, ".s") || !strcmp(ext, ".S")) types[count] = ASM_SOURCE;
            else if (!strcmp(ext, ".o") || !strcmp(ext, ".a")) types[count] = LINK_INPUT;
            else return usage();
            input[count++] = a;
            ++files;
        }
    }
    if (!files || (out && !*out)) return usage();
    if (mode != LINK && (count != 1 || types[0] == LINK_INPUT ||
                         (types[0] == ASM_SOURCE && mode != COMPILE))) return usage();
    if (!out && mode == PREPROCESS)
        return compile(input[0], NULL, types[0] == CPP_SOURCE, mode);
    if (!out && mode == LINK) out = "a.out";
    if (!out) {
        const char *base = strrchr(input[0], '/');
        base = base ? base + 1 : input[0];
        if (strlen(base) + 3 >= sizeof implicit) return usage();
        strcpy(implicit, base);
        strcpy(strrchr(implicit, '.'), mode == COMPILE ? ".o" : ".s");
        out = implicit;
    }
    for (int i = 0; i < count; ++i) {
        if (input[i][0] != '-' && same_file(out, input[i])) {
            fputs("gcc: refusing to overwrite input\n", stderr);
            return 1;
        }
    }
    char *args[MAX_INPUTS + 8], runtime[PATH_BYTES];
    int n = 0, made = 0, result = 0;
    args[n++] = cc;
    if (mode == COMPILE) args[n++] = "-c";
    args[n++] = "-o";
    args[n++] = out;
    for (int i = 0; i < count; ++i) {
        if (types[i] == LINK_INPUT || types[i] == ASM_SOURCE) {
            args[n++] = input[i];
            continue;
        }
        char *path = temp[made];
        if (temporary(out, path)) {
            perror("gcc: temporary assembly");
            result = 1;
            break;
        }
        ++made;
        result = compile(input[i], path, types[i] == CPP_SOURCE, mode);
        if (result) break;
        if (mode == ASSEMBLY || mode == PREPROCESS) {
            if (!rename(path, out)) return 0;
            perror("gcc: cannot install output");
            result = 1;
            break;
        }
        args[n++] = path;
    }
    if (!result) {
        if (mode == LINK && support) {
            snprintf(runtime, sizeof runtime, "%s/support.o", root);
            args[n++] = runtime;
        }
        args[n] = NULL;
        result = run(args);
    }
    while (made) unlink(temp[--made]);
    return result;
}
