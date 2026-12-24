// File-only driver for the static SrvrOS SDK. All inputs must be trusted.
#include <errno.h>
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

static int same_file(const char *output, const struct stat *dest, const char *name) {
    struct stat src;
    return !strcmp(output, name) ||
           (dest && dest->st_ino && !stat(name, &src) &&
            dest->st_dev == src.st_dev && dest->st_ino == src.st_ino);
}

// Keep library searches inside the explicit paths and the matched SDK.
// libtcc's configured fallback paths can refer to the host when cross-testing.
static int add_input(TCCState *s, const char *name, const char *output,
                     const struct stat *dest) {
    if (same_file(output, dest, name)) {
        fputs("cc: output would overwrite an input file\n", stderr);
        return 1;
    }
    if (tcc_add_file(s, name)) return 1;
    tcc_set_options(s, "-x none");
    return 0;
}

// Quote make prerequisites and -MQ targets. -MT takes literal make syntax.
static int make_word(FILE *f, const char *word) {
    for (; *word; ++word) {
        if (strchr("\r\n:\\", *word)) return 1;
        if (strchr(" \t#", *word)) fputc('\\', f);
        if (*word == '$') fputc('$', f);
        fputc(*word, f);
    }
    return ferror(f);
}

/* Both SDK builders stage this driver as a standalone source. Keep the old
 * rule until the object rename commits. SrvrOS can report an I/O error
 * after publishing a rename, in which case the source name is gone. */
static int publish_pair(const char *object, const char *out, int new_output,
                        const char *rule, const char *dep) {
    struct stat st;
    char backup[512];
    int old = !stat(dep, &st);
    if (old) {
        int n = snprintf(backup, sizeof backup, "%s.XXXXXX", dep);
        if (n < 0 || n >= (int)sizeof backup) return 1;
        int fd = mkstemp(backup);
        if (fd < 0) return 1;
        if (close(fd) || rename(dep, backup)) {
            if (stat(dep, &st) && errno == ENOENT) goto restore;
            unlink(backup);
            return 1;
        }
    } else if (errno != ENOENT) return 1;

    if (rename(rule, dep)) goto restore;
    /* Two spellings of a new file have no inode to compare until now. */
    if (new_output && !stat(out, &st)) goto restore;
    int failed = rename(object, out);
    if (failed && (!stat(object, &st) || errno != ENOENT)) goto restore;
    if (old) unlink(backup);
    return failed != 0;

restore:
    if (!old) unlink(dep);
    else if (rename(backup, dep))
        fprintf(stderr, "cannot restore %s from %s\n", dep, backup);
    return 1;
}

static int write_deps(TCCState *s, const char *object, const char *output, const struct stat *dest,
                      int user_only, const char *path, const char *target, int quote) {
    struct stat st;
    const struct stat *old = stat(path, &st) ? NULL : &st;
    if (same_file(output, dest, path) || (dest && !S_ISREG(dest->st_mode)) ||
        (old && !S_ISREG(old->st_mode))) return 1;
    char temp[512];
    if (snprintf(temp, sizeof temp, "%s.XXXXXX", path) >= (int)sizeof temp) return 1;
    int fd = mkstemp(temp);
    if (fd < 0) return 1;
    FILE *f = fdopen(fd, "w");
    if (!f) {
        close(fd);
        unlink(temp);
        return 1;
    }
    int failed = quote ? make_word(f, target) : fputs(target, f) < 0;
    fputc(':', f);
    for (int i = 0; !failed; ++i) {
        const char *name = tcc_get_dependency(s, i);
        if (!name) break;
        if (same_file(path, old, name) || same_file(output, dest, name)) {
            failed = 1;
            break;
        }
        // The matched SDK has exactly one system include directory.
        if (i && user_only && !strncmp(name, SDK "/include/", sizeof(SDK "/include/") - 1))
            continue;
        int j;
        for (j = 0; j < i; ++j)
            if (!strcmp(name, tcc_get_dependency(s, j))) break;
        if (j != i) continue;
        fputc(' ', f);
        failed = make_word(f, name);
    }
    fputc('\n', f);
    failed |= ferror(f);
    if (fclose(f) || failed || chmod(temp, 0644) ||
        publish_pair(object, output, !dest, temp, path)) {
        unlink(temp);
        return 1;
    }
    return 0;
}

static int compile(int argc, char **argv, TCCState *s) {
    const char *output = NULL;
    const char *depfile = NULL, *target = NULL;
    int deps = 0, quote = 1, shared = 0, force_static = 0, has_dso = 0;
    const char *dirs[32];
    int ndirs = 0;
    int object = 0, count = 0, partial = 0, nostdlib = 0;
    const char *tool = strrchr(argv[0], '/');
    tool = tool ? tool + 1 : argv[0];
    int assembler = !strcmp(tool, "as"), linker = !strcmp(tool, "ld");
    object = assembler;
    nostdlib = linker;
    tcc_set_lib_path(s, SDK);
    tcc_set_options(s, "-nostdlib");
    tcc_define_symbol(s, "__srvros__", "1");
    for (int i = 1; i < argc; ++i) {
        char *arg = argv[i];
        if (assembler && !strcmp(arg, "--64")) {
            continue;
        } else if (linker && !strcmp(arg, "-m") && i+1 < argc && !strcmp(argv[i+1], "elf_x86_64")) {
            ++i;
        } else if (!strcmp(arg, "-static")) {
            force_static = 1;
        } else if (!strcmp(arg, "-shared")) {
            shared = 1;
        } else if (!strcmp(arg, "-c")) {
            object = 1;
        } else if (!strcmp(arg, "-MD") || !strcmp(arg, "-MMD")) {
            deps = arg[2] == 'M' ? 2 : 1;
        } else if (!strncmp(arg, "-MF", 3) || !strncmp(arg, "-MT", 3) ||
                   !strncmp(arg, "-MQ", 3)) {
            const char *value = arg[3] ? arg + 3 : (++i < argc ? argv[i] : NULL);
            if (!value || !*value || strpbrk(value, "\r\n")) return 2;
            if (arg[2] == 'F') {
                if (depfile || !strcmp(value, "-")) return 2;
                depfile = value;
            } else {
                if (target) return 2;
                target = value;
                quote = arg[2] == 'Q';
            }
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
            if (*arg == '-' || !ext) return 2;
            if (!strcmp(ext, ".so")) has_dso = 1;
            else if (strcmp(ext, ".c") && strcmp(ext, ".S") && strcmp(ext, ".s") &&
                     strcmp(ext, ".o") && strcmp(ext, ".a")) return 2;
            argv[1 + count++] = arg;
        }
    }
    if (has_dso && !shared) return 2;
    if (!count || !output || !*output || (object && (count != 1 || partial))) return 2;
    if ((deps && !object) || (!deps && (depfile || target))) return 2;
    char depname[512];
    if (deps && !depfile) {
        const char *base = strrchr(output, '/');
        base = base ? base + 1 : output;
        const char *ext = strrchr(base, '.');
        size_t len = ext && ext != base ? (size_t)(ext - output) : strlen(output);
        if (len + 3 > sizeof depname) return 2;
        memcpy(depname, output, len);
        strcpy(depname + len, ".d");
        depfile = depname;
    }
    if (assembler) {
        const char *ext = strrchr(argv[1], '.');
        if (!ext || (strcmp(ext, ".s") && strcmp(ext, ".S"))) return 2;
    }
    object |= partial;
    if (shared) {
        if (force_static || object) return 2;
        nostdlib = 1;
    } else {
        tcc_set_options(s, "-static");
#ifdef SRVROS_DEVKIT
        // Larger language runtimes need room for both static data and brk.
        // The SrvrOS ELF loader places the stack above an image at 16 MiB.
        tcc_set_options(s, "-Wl,-Ttext=1000000");
#endif
    }
    if (tcc_set_output_type(s, object ? TCC_OUTPUT_OBJ :
                            shared ? TCC_OUTPUT_DLL : TCC_OUTPUT_EXE)) return 1;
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
    if (close(fd) || tcc_output_file(s, temp) || chmod(temp, object || shared ? 0644 : 0755)) {
        fprintf(stderr, "cc: cannot produce %s\n", output);
        unlink(temp);
        return 1;
    }
    if (deps ? write_deps(s, temp, output, dest, deps == 2, depfile, target ? target : output, quote)
             : rename(temp, output)) {
        if (deps) fprintf(stderr, "cc: cannot produce %s and %s\n", output, depfile);
        else fprintf(stderr, "cc: cannot produce %s\n", output);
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
    if (status == 2) fputs("usage: cc [-c [-MD|-MMD [-MF file] [-MT target|-MQ target]]|-r|-shared] [-nostdlib] [-mno-sse] [-Idir] [-Ldir] [-Dname[=value]] -o output input.c [more.c file.S file.o file.a -lname (-shared only: file.so) ...]\n", stderr);
    return status;
}
