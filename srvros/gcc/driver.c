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
          "               [-fuse-ld=bfd [-g] [-fPIC] [-shared]] [-MD|-MMD [-MP] [-MF file] [-MT target|-MQ target]]\n"
          "               source [more.c file.o file.a -Ldir -lname ...]\n", stderr);
    return 2;
}

enum mode { LINK, COMPILE, ASSEMBLY, PREPROCESS };
enum kind { C_SOURCE, CPP_SOURCE, ASM_SOURCE, ASM_CPP, LINK_INPUT };

static int same_file(const char *out, const char *source) {
    struct stat src, dst;
    return !strcmp(source, out) || (!stat(out, &dst) && dst.st_ino && !stat(source, &src) &&
                                   src.st_dev == dst.st_dev && src.st_ino == dst.st_ino);
}

#ifdef SRVROS_GCC14
#define MAX_INPUTS 512
#else
#define MAX_INPUTS 64
#endif
#define PATH_BYTES 1024
/* The live package keeps tools on the writable volume and the platform
 * SDK on the boot volume. Host checks mount both under a private root. */
#ifndef SRVROS_FS_ROOT
#define SRVROS_FS_ROOT ""
#endif
#define SYSTEM_SDK SRVROS_FS_ROOT "/fat/sdk"
#ifdef SRVROS_GCC14
#define GNU_ROOT SRVROS_FS_ROOT "/out/sdk/sdk"
#define GCC14_LIB SRVROS_FS_ROOT "/out/sdk/work"
#ifdef SRVROS_GNU_CXX
#define GCC_ROOT SRVROS_FS_ROOT "/out/sdk/stage2"
#define SDK_HEADERS GNU_ROOT "/include"
#else
#define GCC_ROOT GCC14_LIB
#define SDK_HEADERS SYSTEM_SDK "/include"
#endif
#elif defined(SRVRPORTS)
#define GNU_ROOT SRVROS_FS_ROOT "/out/local"
#define GCC_ROOT GNU_ROOT "/lib/gcc"
#define SDK_HEADERS SYSTEM_SDK "/include"
#else
#define GNU_ROOT "/devkit/sdk"
#define GCC_ROOT GNU_ROOT "/gcc"
#define SDK_HEADERS GNU_ROOT "/include"
#endif

static char temp[MAX_INPUTS][PATH_BYTES];
static char *front_flags[MAX_INPUTS];
static int flags, stdinc = 1, stdcpp = 1;
#ifdef SRVROS_SYSTEM
static int network;
#endif
static int gnu, debug, phony, pic, partial, no_crt, no_libs;
static char *link_script;
static const char *root, *sdk, *gnu_sdk;
static char *deps, *target, *target_option = "-MQ";
static char dep_temp[PATH_BYTES];

static int compile(char *source, char *path, enum kind kind, enum mode mode) {
    int cpp = kind == CPP_SOURCE;
    char program[PATH_BYTES], includedir[PATH_BYTES], cxxdir[PATH_BYTES], sdkdir[PATH_BYTES];
    const char *frontends = root;
#ifdef SRVROS_GNU_CXX
    const char *headers = GCC14_LIB;
#else
    const char *headers = root;
#endif
#if defined(SRVRPORTS) && !defined(SRVROS_GCC14)
    if (!strcmp(root, GCC_ROOT)) frontends = GNU_ROOT "/libexec/gcc";
#endif
    snprintf(program, sizeof program, "%s/%s", frontends, cpp ? "cc1plus" : "cc1");
    snprintf(includedir, sizeof includedir, "-I%s/include", headers);
    snprintf(cxxdir, sizeof cxxdir, "-I%s/cxx", headers);
    snprintf(sdkdir, sizeof sdkdir, "-I%s", sdk);
    char *args[MAX_INPUTS + 40];
    int n = 0;
    args[n++] = program;
    args[n++] = "-quiet";
#ifdef SRVROS_GCC14
    args[n++] = "-D__SRVROS__";
    args[n++] = "-D__srvros__";
    /* The SrvrOS fork ABI returns a 64-bit pid_t. */
    args[n++] = "-fno-builtin-fork";
#endif
#ifdef SRVROS_GNU_CXX
    /* Account for the per-process mapping limit on large inputs. */
    args[n++] = "--param=ggc-min-expand=15";
    args[n++] = "--param=ggc-min-heapsize=8192";
    args[n++] = "-funwind-tables";
    if (cpp) {
        args[n++] = "-fexceptions";
        args[n++] = "-frtti";
        args[n++] = "-fno-use-cxa-atexit";
        args[n++] = "-fno-gnu-unique";
    }
#endif
#ifdef SRVROS_SYSTEM
    args[n++] = "-Os";
    args[n++] = "-ffreestanding";
    args[n++] = "-fno-stack-protector";
    args[n++] = "-fno-asynchronous-unwind-tables";
    args[n++] = "-fno-unwind-tables";
    args[n++] = "-ffunction-sections";
    args[n++] = "-fdata-sections";
    args[n++] = "-fno-strict-aliasing";
#endif
    if (pic) args[n++] = "-fPIC";
    for (int i = 0; i < flags; ++i) args[n++] = front_flags[i];
    args[n++] = "-nostdinc";
    if (stdinc && deps) {
        /* The SDK and compiler headers are system dependencies. Keep
         * explicit -I paths ahead of them for both -MD and -MMD. */
        if (cpp && stdcpp) {
            args[n++] = "-isystem";
            args[n++] = cxxdir + 2;
        }
        args[n++] = "-isystem";
        args[n++] = includedir + 2;
        args[n++] = "-isystem";
        args[n++] = sdkdir + 2;
        if (strcmp(sdk, SYSTEM_SDK "/include")) {
            args[n++] = "-isystem";
            args[n++] = SYSTEM_SDK "/include";
        }
    } else if (stdinc) {
        if (cpp && stdcpp) args[n++] = cxxdir;
        args[n++] = includedir;
        args[n++] = sdkdir;
        if (strcmp(sdk, SYSTEM_SDK "/include")) args[n++] = "-I" SYSTEM_SDK "/include";
    }
    if (deps) {
        /* GCC 4.2 cc1 takes the output filename directly after -M[D]. */
        args[n++] = deps;
        args[n++] = dep_temp;
        args[n++] = target_option;
        args[n++] = target;
        if (phony) args[n++] = "-MP";
    }
    if (mode == PREPROCESS || kind == ASM_CPP) args[n++] = "-E";
    if (kind == ASM_CPP) args[n++] = "-lang-asm";
    else if (debug) args[n++] = "-gdwarf-2";
#ifndef SRVROS_GNU_CXX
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
#endif
    if (path) {
        args[n++] = "-o";
        args[n++] = path;
    }
    args[n++] = source;
    args[n] = NULL;
    return run(args);
}

static int temporary_error(const char *op, const char *kind, const char *path, int error) {
    fprintf(stderr, "gcc: %s temporary %s %s: %s (errno=%d)\n",
            op, kind, path, strerror(error), error);
    errno = error;
    return 1;
}

/* TinyCC selects assembly by suffix. Reserve the exact name with O_EXCL:
 * SrvrOS mkstemp can reuse an unlinked base while its .s or .o is still
 * needed for the link. Skip leftovers and concurrent reservations. */
static int temporary(const char *out, char *path, const char *suffix, const char *kind) {
    static unsigned serial;
    unsigned start = (unsigned)getpid() * (2 * MAX_INPUTS);
    for (int attempt = 0; attempt < 10000; ++attempt) {
        int n = suffix ? snprintf(path, PATH_BYTES, "%s.%06u%s", out,
                                  (start + serial++) % 1000000, suffix)
                       : snprintf(path, PATH_BYTES, "%s.XXXXXX", out);
        if (n < 0 || n >= PATH_BYTES)
            return temporary_error("name", kind, out, n < 0 ? errno : ENAMETOOLONG);
        int fd = suffix ? open(path, O_CREAT | O_EXCL | O_WRONLY, 0644) : mkstemp(path);
        if (fd < 0) {
            if (suffix && errno == EEXIST) continue;
            return temporary_error(suffix ? "open" : "mkstemp", kind, path, errno);
        }
        if (!close(fd)) return 0;
        int saved = errno;
        unlink(path);
        return temporary_error("close", kind, path, saved);
    }
    return temporary_error("open", kind, path, EEXIST);
}

/* Both SDK builders stage this driver as a standalone source. Keep the old
 * rule until the object rename commits. SrvrOS can report an I/O error
 * after publishing a rename, in which case the source name is gone. */
static int publish_pair(const char *object, const char *out, int new_output,
                        const char *rule, const char *dep) {
    struct stat st;
    char backup[PATH_BYTES];
    int old = !stat(dep, &st);
    if (old) {
        if (temporary(dep, backup, NULL, "dependency backup")) return 1;
        if (rename(dep, backup)) {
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

static int assemble(char *source, char *object, int asm_input) {
    char gas[PATH_BYTES];
    snprintf(gas, sizeof gas, "%s/bin/gas", gnu_sdk);
    char *args[9] = {gas, "--64", "-o", object, source};
    int n = 5;
#ifdef SRVROS_GCC14
    /* SrvrOS always maps the process stack NX, including for assembly
     * inputs without an explicit .note.GNU-stack. */
    args[n++] = "--noexecstack";
#endif
#if defined(SRVROS_SYSTEM) && !defined(SRVROS_BINUTILS_224)
    /* GAS 2.24 predates GOTPCRELX. Only newer assemblers need the
     * switch to keep the UEFI relocations consumable by pe64. */
    if (pic) args[n++] = "-mrelax-relocations=no";
#endif
    if (asm_input && debug) args[n++] = "--gdwarf-2";
    args[n] = NULL;
    return run(args);
}

#ifdef SRVROS_GCC14
/* A command from make may be longer than the spawn ABI. Parse bounded,
 * nonrecursive response files, preserving quotes and escaped spaces. */
static char response[65536], *expanded[MAX_INPUTS + 1];
static int expand(int argc, char **argv) {
    size_t used = 0;
    int n = 0;
    for (int i = 0; i < argc; i++) {
        if (!i || argv[i][0] != '@') {
            if (n == MAX_INPUTS) return -1;
            expanded[n++] = argv[i];
            continue;
        }
        FILE *file = fopen(argv[i]+1, "r");
        if (!file) { perror(argv[i]+1); return -1; }
        char *s = response + used;
        size_t len = fread(s, 1, sizeof response - used, file);
        int bad = ferror(file);
        if (fclose(file) || bad || len == sizeof response - used || memchr(s, 0, len)) return -1;
        s[len] = 0;
        used += len + 1;
        while (*s) {
            s += strspn(s, " \t\r\n");
            if (!*s) break;
            if (n == MAX_INPUTS) return -1;
            char *dst = expanded[n++] = s;
            int quote = 0;
            while (*s) {
                char ch = *s++;
                if (!quote && strchr(" \t\r\n", ch)) break;
                if (ch == '\\') {
                    if (!*s) return -1;
                    *dst++ = *s++;
                } else if (quote && ch == quote) quote = 0;
                else if (!quote && (ch == '"' || ch == '\'')) quote = ch;
                else *dst++ = ch;
            }
            *dst = 0;
            if (quote || expanded[n-1][0] == '@') return -1;
        }
    }
    expanded[n] = NULL;
    return n;
}

/* libiberty accepts @file. Keep the ordinary short invocation for small
 * links and quote every argument on long ones, including embedded quotes. */
static int link_command(char **args, int count, const char *out) {
    size_t bytes = 0;
    for (int i = 0; i < count; i++) bytes += strlen(args[i])+1;
    if (count < 110 && bytes < 16384) return run(args);
    char rsp[PATH_BYTES+1] = "@";
    if (temporary(out, rsp+1, ".rsp", "link")) return 1;
    FILE *file = fopen(rsp+1, "w");
    int status = 1;
    if (file) {
        for (int i = 1; i < count; i++) {
            fputc('"', file);
            for (char *p = args[i]; *p; p++) {
                if (*p == '\\' || *p == '"') fputc('\\', file);
                fputc(*p, file);
            }
            fputs("\"\n", file);
        }
        int bad = ferror(file);
        if (!fclose(file) && !bad) {
            char *short_args[] = {args[0], rsp, NULL};
            status = run(short_args);
        }
    }
    unlink(rsp+1);
    return status;
}
#endif

static int gnu_link(char *out, char **inputs, int count, int nostdlib, char *soname, int use_cpp) {
    char ld[PATH_BYTES], script[PATH_BYTES], crt[PATH_BYTES], libpath[PATH_BYTES];
    char libc[PATH_BYTES];
    snprintf(ld, sizeof ld, "%s/bin/gld", gnu_sdk);
#ifdef SRVROS_GNU_CXX
#ifdef SRVROS_SYSTEM
    snprintf(script, sizeof script, "/build/sdk/lib/app.ld");
    snprintf(crt, sizeof crt, "/build/sdk/lib/crt.o");
    snprintf(libpath, sizeof libpath, "-L/build/sdk/lib");
    snprintf(libc, sizeof libc, "/build/sdk/lib/libc.a");
#else
    snprintf(script, sizeof script, "%s/hosted.ld", GCC14_LIB);
    snprintf(crt, sizeof crt, "%s/lib/crt0.o", gnu_sdk);
    snprintf(libpath, sizeof libpath, "-L%s/lib", gnu_sdk);
    snprintf(libc, sizeof libc, "%s/lib/libsrvros.a", gnu_sdk);
#endif
#else
    snprintf(script, sizeof script, "%s/app.ld", root);
#ifdef SRVRPORTS
    const char *runtime = SYSTEM_SDK;
#else
    const char *runtime = gnu_sdk;
#endif
    snprintf(crt, sizeof crt, "%s/lib/crt.o", runtime);
    snprintf(libpath, sizeof libpath, "-L%s/lib", runtime);
    snprintf(libc, sizeof libc, "%s/lib/libc.a", runtime);
    char ui[PATH_BYTES];
    snprintf(ui, sizeof ui, "%s/lib/libsrvrui.a", runtime);
#endif
    char *args[MAX_INPUTS + 40];
    int n = 0;
    args[n++] = ld;
    if (partial) args[n++] = "-r";
    else if (soname) {
        /* The loader resolves sibling sonames and binds all slots before
         * publishing a handle. Do not use the static executable script. */
        args[n++] = "-shared";
        args[n++] = "--hash-style=sysv";
        args[n++] = "-soname";
        args[n++] = soname;
        args[n++] = "-z";
        args[n++] = "now";
        args[n++] = "-z";
        args[n++] = "text";
        args[n++] = "-z";
        args[n++] = "relro";
        args[n++] = "-z";
        args[n++] = "noexecstack";
    } else args[n++] = "-static";
    args[n++] = "-z";
    args[n++] = "max-page-size=4096";
#ifdef SRVROS_GCC14
    if (!soname) {
        args[n++] = "-z";
        args[n++] = "noexecstack";
    }
#endif
    if (link_script || (!soname && !partial)) {
        args[n++] = "-T";
        args[n++] = link_script ? link_script : script;
    }
    args[n++] = "-o";
    args[n++] = out;
    if (!nostdlib && !no_crt) args[n++] = crt;
#ifdef SRVROS_SYSTEM
    if (!nostdlib && network) {
        args[n++] = "/build/sdk/net/alloc.o";
        args[n++] = "/build/sdk/net/stdio.o";
        args[n++] = "/build/sdk/net/file.o";
    }
#endif
    for (int i = 0; i < count; ++i)
        if (strcmp(inputs[i], "-nostdlib") && strcmp(inputs[i], "-static"))
            args[n++] = inputs[i];
    if (!soname && !partial) args[n++] = libpath;
    if (!nostdlib && !no_libs) {
        args[n++] = "--start-group";
#ifdef SRVROS_GNU_CXX
        args[n++] = "--gc-sections";
#ifdef SRVROS_SYSTEM
        args[n++] = "-s";
        args[n++] = "/build/sdk/lib/libsrvrui.a";
#elif defined(SRVROS_DESKTOP)
        /* The hosted SDK contains libc and the desktop client API.
         * Widget and drawing implementations ship with the live system. */
        args[n++] = SYSTEM_SDK "/lib/libsrvrui.a";
#endif
        if (use_cpp) {
            args[n++] = GCC14_LIB "/hosted.o";
            args[n++] = GCC14_LIB "/posix-stdio.o";
            args[n++] = GCC14_LIB "/posix-wchar.o";
            args[n++] = GCC14_LIB "/libstdc++.a";
        }
        args[n++] = GCC14_LIB "/libgcc.a";
#else
        (void)use_cpp;
        args[n++] = ui;
#endif
        args[n++] = libc;
        args[n++] = "--end-group";
    }
    args[n] = NULL;
#ifdef SRVROS_GCC14
    return link_command(args, n, out);
#else
    return run(args);
#endif
}

int main(int argc, char **argv) {
    const char *name = strrchr(argv[0], '/');
    int cpp = !strcmp(name ? name + 1 : argv[0], "g++");
#ifdef SRVROS_GCC14
    argc = expand(argc, argv);
    if (argc < 1) return usage();
    argv = expanded;
    gnu = 1;
    const char *version = "14.4.0";
    const char *tools = "GNU Binutils";
#else
    const char *version = "4.2.4";
    const char *tools = "TinyCC by default, optional GNU Binutils";
#endif
    if (argc == 2) {
        if (!strcmp(argv[1], "-dumpversion") || !strcmp(argv[1], "-dumpfullversion")) {
            puts(version);
            return 0;
        }
        if (!strcmp(argv[1], "-dumpmachine")) {
            puts("x86_64-srvros");
            return 0;
        }
        if (!strcmp(argv[1], "--version") || !strcmp(argv[1], "-v")) {
            printf("SrvrOS %s (GCC %s, %s)\n", cpp ? "g++" : "gcc", version, tools);
            return 0;
        }
    }
    if (argc > MAX_INPUTS) return usage();
    root = getenv("SRVROS_GCC_ROOT");
    if (!root || !*root) root = GCC_ROOT;
    sdk = getenv("SRVROS_INCLUDE");
#ifdef SRVROS_SYSTEM
    sdk = "/build/sdk/include";
    network = !strcmp(argv[0], "/build/sdk/net/cc");
#else
    if (!sdk || !*sdk) sdk = SDK_HEADERS;
#endif
    gnu_sdk = getenv("SRVROS_GNU_SDK");
    if (!gnu_sdk || !*gnu_sdk) gnu_sdk = GNU_ROOT;
    if (strlen(root) > PATH_BYTES - 24 || strlen(sdk) > PATH_BYTES - 3 ||
        strlen(gnu_sdk) > PATH_BYTES - 24) return usage();
    char *cc = getenv("SRVROS_CC");
#ifdef SRVRPORTS
    if (!cc || !*cc) cc = SRVROS_FS_ROOT "/fat/bin/cc";
#else
    if (!cc || !*cc) cc = access("/devkit/sdk/bin/cc", X_OK) ? "cc" : "/devkit/sdk/bin/cc";
#endif

    char *input[MAX_INPUTS], *out = NULL, implicit[PATH_BYTES];
    enum kind types[MAX_INPUTS];
    char *depfile = NULL, depname[PATH_BYTES];
    int count = 0, files = 0, support = cpp, nostdlib = 0;
    int shared = 0, dso_input = 0, force_static = 0;
    enum mode mode = LINK;
    for (int i = 1; i < argc; ++i) {
        char *a = argv[i];
        if (count >= MAX_INPUTS || flags >= 80) return usage();
        if (!strcmp(a, "-o") && !out && i + 1 < argc) out = argv[++i];
        else if (!strcmp(a, "-c") && mode == LINK) mode = COMPILE;
        else if (!strcmp(a, "-S") && mode == LINK) mode = ASSEMBLY;
        else if (!strcmp(a, "-E") && mode == LINK) mode = PREPROCESS;
        else if (!strcmp(a, "-fuse-ld=bfd")) gnu = 1;
#ifdef SRVROS_GCC14
        else if (!strcmp(a, "-r")) partial = 1;
        else if (!strcmp(a, "-nostartfiles")) no_crt = 1;
        else if (!strcmp(a, "-nodefaultlibs")) no_libs = 1;
        else if (!strncmp(a, "-T", 2)) {
            if (link_script || (!a[2] && ++i >= argc)) return usage();
            link_script = a[2] ? a+2 : argv[i];
        } else if (!strncmp(a, "-Wl,", 4) || !strcmp(a, "-Xlinker")) {
            int single = a[1] == 'X';
            if (single && ++i >= argc) return usage();
            char *arg = single ? argv[i] : a+4;
            do {
                char *next = single ? NULL : strchr(arg, ',');
                if (next) *next++ = 0;
                if (!*arg || count >= MAX_INPUTS || !strncmp(arg, "-o", 2) ||
                    !strncmp(arg, "--output", 8) || *arg == '@') return usage();
                if (!strcmp(arg, "-T") && next) {
                    arg = next;
                    next = strchr(arg, ',');
                    if (next) *next++ = 0;
                    if (!*arg || link_script) return usage();
                    link_script = arg;
                } else {
                    types[count] = LINK_INPUT;
                    input[count++] = arg;
                }
                arg = next;
            } while (arg);
        } else if (!strcmp(a, "-pipe") || !strcmp(a, "-no-pie")) continue;
        else if (!strcmp(a, "-isystem") || !strcmp(a, "-include") || !strcmp(a, "-iquote") ||
                 !strcmp(a, "-idirafter") || !strcmp(a, "-imacros")) {
            if (++i >= argc) return usage();
            front_flags[flags++] = a;
            front_flags[flags++] = argv[i];
        } else if (!strcmp(a, "-s") || !strcmp(a, "-L") || !strcmp(a, "-l")) {
            types[count] = LINK_INPUT;
            input[count++] = a;
            if (strcmp(a, "-s")) {
                if (++i >= argc || count == MAX_INPUTS) return usage();
                types[count] = LINK_INPUT;
                input[count++] = argv[i];
            }
        } else if (!strncmp(a, "-m", 2) || !strcmp(a, "-w") || !strcmp(a, "-v") ||
                   !strcmp(a, "-P") || !strcmp(a, "-dM") || !strncmp(a, "-gdwarf-", 8) ||
                   !strncmp(a, "-fno-", 5) || !strncmp(a, "-fvisibility=", 13) ||
                   !strcmp(a, "-ffunction-sections") || !strcmp(a, "-fdata-sections") ||
                   !strcmp(a, "-fcommon") || !strcmp(a, "-fomit-frame-pointer") ||
                   !strcmp(a, "-funwind-tables") || !strcmp(a, "-fasynchronous-unwind-tables") ||
                   !strcmp(a, "-fwrapv") || !strcmp(a, "-fsigned-char") || !strcmp(a, "-funsigned-char"))
            front_flags[flags++] = a;
#endif
        else if (!strcmp(a, "-fPIC") || !strcmp(a, "-fpic")) pic = 1;
        else if (!strcmp(a, "-shared")) shared = 1;
        else if (!strcmp(a, "-g") || !strcmp(a, "-gdwarf-2")) debug = 1;
        else if (!strcmp(a, "-g0")) debug = 0;
        else if (!strcmp(a, "-MP")) phony = 1;
        else if (!strcmp(a, "-MD") || !strcmp(a, "-MMD")) deps = a;
        else if (!strncmp(a, "-MF", 3) || !strncmp(a, "-MT", 3) || !strncmp(a, "-MQ", 3)) {
            char *value = a[3] ? a + 3 : (++i < argc ? argv[i] : NULL);
            if (!value || !*value || strpbrk(value, "\r\n")) return usage();
            if (a[2] == 'F') {
                if (depfile || !strcmp(value, "-")) return usage();
                depfile = value;
            } else {
                if (target) return usage();
                target = value;
                target_option = a[2] == 'T' ? "-MT" : "-MQ";
            }
        } else if (!strcmp(a, "-nostdinc")) stdinc = 0;
        else if (!strcmp(a, "-nostdinc++")) stdcpp = 0;
        else if (!strcmp(a, "-nostdlib++")) support = 0;
        else if (!strcmp(a, "-static") || !strcmp(a, "-nostdlib") ||
                 ((!strncmp(a, "-L", 2) || !strncmp(a, "-l", 2)) && a[2])) {
            if (!strcmp(a, "-static")) force_static = 1;
            if (!strcmp(a, "-nostdlib")) {
                support = 0;
                nostdlib = 1;
            }
            types[count] = LINK_INPUT;
            input[count++] = a;
        }
#ifdef SRVROS_GNU_CXX
        else if (!strcmp(a, "-pthread")) front_flags[flags++] = "-D_REENTRANT";
        else if (!strcmp(a, "-fexceptions") || !strcmp(a, "-frtti"))
            front_flags[flags++] = a;
#endif
        else if (!strncmp(a, "-O", 2) || !strncmp(a, "-std=", 5) ||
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
            else if (!strcmp(ext, ".s")) types[count] = ASM_SOURCE;
            else if (!strcmp(ext, ".S")) types[count] = ASM_CPP;
            else if (!strcmp(ext, ".o") || !strcmp(ext, ".a")) types[count] = LINK_INPUT;
            else if (!strcmp(ext, ".so")) {
                dso_input = 1;
                types[count] = LINK_INPUT;
            } else return usage();
            input[count++] = a;
            ++files;
        }
    }
    if (!files || (out && !*out) || (dso_input && !shared)) return usage();
    if (partial) {
        if (mode != LINK || shared) return usage();
        nostdlib = 1;
        support = 0;
    }
    char *soname = NULL;
    if (shared) {
        if (!gnu || !out || mode != LINK || force_static) return usage();
        soname = strrchr(out, '/');
        soname = soname ? soname + 1 : out;
        if (!*soname || *soname == '.' ||
            soname[strspn(soname, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_+.-")])
            return usage();
        support = 0;
        nostdlib = 1;
        pic = 1;
    }
    if (pic && !gnu && mode != ASSEMBLY) return usage();
    if (mode != LINK && (count != 1 || types[0] == LINK_INPUT ||
                         (types[0] >= ASM_SOURCE && mode != COMPILE))) return usage();
    if (debug && !gnu && mode != ASSEMBLY) return usage();
    if (deps && (mode != COMPILE || types[0] == ASM_SOURCE ||
                 (types[0] == ASM_CPP && !gnu))) return usage();
    if (!deps && (depfile || target || phony)) return usage();
    if (!out && mode == PREPROCESS)
        return compile(input[0], NULL, types[0], mode);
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
    struct stat st;
    int new_output = stat(out, &st);
    if (deps) {
        if (!depfile) {
            const char *slash = strrchr(out, '/'), *dot = strrchr(out, '.');
            size_t len = dot && (!slash || dot > slash) ? (size_t)(dot - out) : strlen(out);
            if (len + 3 > sizeof depname) return usage();
            memcpy(depname, out, len);
            strcpy(depname + len, ".d");
            depfile = depname;
        }
        if ((!new_output && !S_ISREG(st.st_mode)) ||
            (!stat(depfile, &st) && !S_ISREG(st.st_mode)) ||
            same_file(depfile, out) || same_file(depfile, input[0])) {
            fputs("gcc: invalid dependency or object output\n", stderr);
            return 1;
        }
        if (!target) target = out;
    }

    if (mode == ASSEMBLY || mode == PREPROCESS) {
        char path[PATH_BYTES];
        if (temporary(out, path, ".s", "assembly")) return 1;
        int result = compile(input[0], path, types[0], mode);
        if (!result && rename(path, out)) {
            perror("gcc: cannot install output");
            result = 1;
        }
        if (result) unlink(path);
        return result;
    }

    char *args[MAX_INPUTS + 8], runtime[PATH_BYTES], staged[PATH_BYTES];
    int n = 0, made = 0, result = 0;
    /* Keep the last successful object and dependency file through a
     * compiler or assembler failure. gld may remove a failed output. */
    char *output = out;
    if (gnu || deps) {
        if (temporary(out, staged, NULL, "output")) return 1;
        output = staged;
    }
    if (deps && temporary(depfile, dep_temp, NULL, "dependencies")) {
        unlink(output);
        return 1;
    }
    if (!gnu) {
        args[n++] = cc;
        if (mode == COMPILE) args[n++] = "-c";
        args[n++] = "-o";
        args[n++] = output;
    }
    for (int i = 0; i < count; ++i) {
        if (types[i] == LINK_INPUT || (!gnu && types[i] >= ASM_SOURCE)) {
            args[n++] = input[i];
            continue;
        }
        char assembly[PATH_BYTES];
        char *path = input[i];
        if (types[i] != ASM_SOURCE) {
            path = gnu ? assembly : temp[made];
            if (temporary(out, path, ".s", "assembly")) {
                result = 1;
                break;
            }
            if (!gnu) ++made;
            result = compile(input[i], path, types[i], mode);
        }
        if (gnu) {
            char *object = output;
            if (!result && mode == LINK) {
                object = temp[made];
                if (temporary(out, object, ".o", "object")) {
                    result = 1;
                } else {
                    ++made;
                    args[n++] = object;
                }
            }
            if (!result) result = assemble(path, object, types[i] >= ASM_SOURCE);
            if (path == assembly) unlink(path);
        } else {
            args[n++] = path;
        }
        if (result) break;
    }
    if (!result && (!gnu || mode == LINK)) {
#ifndef SRVROS_GNU_CXX
        if (mode == LINK && support) {
            snprintf(runtime, sizeof runtime, "%s/support.o", root);
            args[n++] = runtime;
        }
#else
        (void)runtime;
#endif
        args[n] = NULL;
        result = gnu ? gnu_link(output, args, n, nostdlib, soname, support) : run(args);
    }
    while (made) unlink(temp[--made]);
    if (!result && output == staged && chmod(staged, mode == LINK && !shared && !partial ? 0755 : 0644)) {
        perror("gcc: cannot set output mode");
        result = 1;
    }
    if (deps) {
        if (!result && (stat(dep_temp, &st) || !st.st_size || chmod(dep_temp, 0644) ||
                        publish_pair(staged, out, new_output, dep_temp, depfile))) {
            fprintf(stderr, "gcc: cannot install %s and %s\n", out, depfile);
            result = 1;
        }
        if (result) unlink(dep_temp);
    } else if (output == staged && !result && rename(staged, out)) {
        perror("gcc: cannot install output");
        result = 1;
    }
    if (output == staged && result) unlink(staged);
    return result;
}
