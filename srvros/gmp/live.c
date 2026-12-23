/* SPDX-License-Identifier: MIT
 * Emit short commands for the SrvrOS shell. The ordered library sources
 * precede COPYING in each live.files. Included C fragments follow it.
 * For generated sources the list names the original generator input. */
#include <stdio.h>
#include <string.h>

static const struct library {
    const char *name, *flags, *prefix;
    unsigned count;
} libraries[] = {
    {"gmp", "-DHAVE_CONFIG_H -D__GMP_WITHIN_GMP -I. -Impn", "g", 516},
    {"mpfr", "-DHAVE_CONFIG_H -I. -Isrc -I../gmp", "m", 257},
    {"mpc", "-I. -Isrc -I../mpfr/src -I../gmp", "c", 86}
};

/* GMP's generic templates each implement several translation units. */
static const struct {
    const char *base, *operations[9];
} templates[] = {
    {"logops_n", {"and_n", "andn_n", "nand_n", "ior_n", "iorn_n", "nior_n", "xor_n", "xnor_n"}},
    {"popham", {"popcount", "hamdist"}},
    {"sec_aors_1", {"sec_add_1", "sec_sub_1"}},
    {"sec_div", {"sec_div_qr", "sec_div_r"}},
    {"sec_pi1_div", {"sec_pi1_div_qr", "sec_pi1_div_r"}}
};

static unsigned units;
static const struct library *lib;

static void compile(const char *source, const char *operation)
{
    printf("cc %s", lib->flags);
    if (operation) printf(" -DOPERATION_%s", operation);
    printf(" -c -o %s%u.o %s\n", lib->prefix, units++, source);
}

static int source(const char *name)
{
    char base[96];
    if (!strcmp(name, "gen-fib.c")) name = "mpn/fib_table.c";
    if (!strcmp(name, "gen-bases.c")) name = "mpn/mp_bases.c";
    if (!strcmp(name, "tools/get_patches.sh")) name = "src/get_patches.c";
    const char *suffix = strrchr(name, '.');
    if (!suffix || strcmp(suffix, ".c") || name[0] == '-' ||
        strspn(name, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./") != strlen(name))
        return 1;
    if (strncmp(name, "mpn/", 4)) {
        compile(name, NULL);
        return 0;
    }
    strcpy(base, strrchr(name, '/') + 1);
    *strrchr(base, '.') = 0;
    for (unsigned i = 0; i < sizeof templates / sizeof templates[0]; ++i) {
        if (strcmp(base, templates[i].base)) continue;
        for (unsigned j = 0; templates[i].operations[j]; ++j)
            compile(name, templates[i].operations[j]);
        return 0;
    }
    compile(name, base);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 3) return 2;
    for (unsigned i = 0; i < sizeof libraries / sizeof libraries[0]; ++i)
        if (!strcmp(libraries[i].name, argv[1])) lib = &libraries[i];
    if (!lib) return 2;
    FILE *in = fopen(argv[2], "r");
    if (!in) return 1;
    char line[96];
    puts("set -e");
    while (fgets(line, sizeof line, in)) {
        char *end = strchr(line, '\n');
        if (!end) return 1;
        *end = 0;
        if (!strncmp(line, "COPYING", 7)) break;
        if (source(line)) return 1;
    }
    if (ferror(in) || fclose(in) || units != lib->count) {
        fprintf(stderr, "unexpected %s source list\n", lib->name);
        return 1;
    }
    for (unsigned i = 0; i < units; i += 10) {
        printf("ar rcS lib%s.a", lib->name);
        for (unsigned j = i; j < i + 10 && j < units; ++j)
            printf(" %s%u.o", lib->prefix, j);
        putchar('\n');
    }
    printf("ar s lib%s.a\n", lib->name);
    return fflush(stdout) || ferror(stdout);
}
