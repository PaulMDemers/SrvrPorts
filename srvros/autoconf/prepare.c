/* Exercise both tools before publication. Recreate the installed data layout
 * privately from each recipe's own manifest. Only the private copies of
 * patched text templates are redirected to this command's build tree. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#define PREFIX "/out/local"
static const struct product { const char *src, *dst; } products[] = {
#ifdef AUTOMAKE
#include "../automake/live.install"
#define PACKAGE "automake"
#else
#include "live.install"
#define PACKAGE "autoconf"
#endif
    {NULL, NULL}
};

static int launcher(const char *name, const char *prefix, const char *variant) {
    char path[64];
    int n = snprintf(path, sizeof(path), "%s%s.c", variant, name);
    if (n < 0 || n >= (int)sizeof(path)) return 1;
    FILE *out = fopen(path, "w");
    if (!out) return 1;
    n = fprintf(out, "#define PERL_PATH \"%s/bin/perl\"\n"
                     "#define SCRIPT_PATH \"%s/share/" PACKAGE "/scripts/%s\"\n"
                     "#include \"launcher.c\"\n", prefix, prefix, name);
    return fclose(out) || n < 0;
}

static int stage(const struct product *p, const char *prefix) {
    if (!strncmp(p->dst, "bin/", 4))
        return launcher(p->src, PREFIX, "") || launcher(p->src, prefix, "work-");
    if (strncmp(p->dst, "share/", 6)) return 0;

    char path[PATH_MAX];
    int n = snprintf(path, sizeof(path), "%s/%s", prefix, p->dst);
    if (n < 0 || n >= (int)sizeof(path)) return 1;
    for (char *s = path + strlen(prefix) + 1; *s; s++) {
        if (*s != '/') continue;
        *s = 0;
        if (mkdir(path, 0755) && errno != EEXIST) return 1;
        *s = '/';
    }
    FILE *in = fopen(p->src, "rb");
    if (!in) return 1;
    FILE *out = fopen(path, "wb");
    if (!out) {
        fclose(in);
        return 1;
    }
    int failed = 0;
    size_t len = strlen(p->src);
    if (len >= 3 && !strcmp(p->src + len - 3, ".in")) {
        char *line = NULL;
        size_t size = 0;
        while (!failed && getline(&line, &size, in) >= 0) {
            char *start = line, *hit;
            while ((hit = strstr(start, PREFIX))) {
                *hit = '\0';
                if (fputs(start, out) < 0 || fputs(prefix, out) < 0) {
                    failed = 1;
                    break;
                }
                start = hit + strlen(PREFIX);
            }
            if (!failed && fputs(start, out) < 0) failed = 1;
        }
        free(line);
    } else {
        char buffer[8192];
        size_t count;
        while ((count = fread(buffer, 1, sizeof(buffer), in)))
            if (fwrite(buffer, 1, count, out) != count) {
                failed = 1;
                break;
            }
    }
    if (ferror(in) || !feof(in)) failed = 1;
    if (fclose(in)) failed = 1;
    if (fclose(out)) failed = 1;
    return failed;
}

int main(int argc, char **argv) {
    if (argc != 2 || argv[1][0] != '/') return 2;
    for (const struct product *p = products; p->src; p++) {
        if (stage(p, argv[1])) {
            fprintf(stderr, "cannot stage %s in %s\n", p->src, argv[1]);
            return 1;
        }
    }
    return 0;
}
