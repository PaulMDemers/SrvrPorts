/* SPDX-License-Identifier: MIT
 * Stage GNU Binutils 2.24 directly from the pinned release. This helper
 * implements the one x86-64 configuration supported on the live system. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LINE 512
#define BLOCK 16384
#define EM "ld/emultempl/"

static void fail(const char *name)
{
    fprintf(stderr, "binutils: cannot prepare %s\n", name);
    exit(1);
}

static FILE *open_file(const char *name, const char *mode)
{
    FILE *f = fopen(name, mode);
    if (!f) fail(name);
    return f;
}

static void finish(FILE *f)
{
    if (ferror(f) || fclose(f)) fail("input or output file");
}

/* Each nested linker template needs its own unread bytes. Read blocks to
 * avoid the guest stdio lock and owner lookup on every getc in fgets. */
struct input {
    FILE *file;
    size_t pos, end;
    char bytes[BLOCK];
};

static void open_input(struct input *in, const char *name)
{
    in->file = open_file(name, "r");
    in->pos = in->end = 0;
}

static int next(struct input *in, char *line)
{
    size_t used = 0;
    for (;;) {
        if (in->pos == in->end) {
            in->pos = 0;
            in->end = fread(in->bytes, 1, sizeof in->bytes, in->file);
            if (!in->end) {
                if (used || ferror(in->file)) fail("template line");
                return 0;
            }
        }
        char c = in->bytes[in->pos++];
        if (!c || used == LINE - 1) fail("template line");
        line[used++] = c;
        if (c == '\n') {
            line[used] = 0;
            return 1;
        }
    }
}

static void write_file(const char *name, const char *contents)
{
    FILE *out = open_file(name, "w");
    fputs(contents, out);
    finish(out);
}

static void replace(char *line, const char *key, const char *value)
{
    size_t n = strlen(key), m = strlen(value);
    char *p = line;
    while ((p = strstr(p, key))) {
        if (strlen(line) - n + m >= LINE) fail(key);
        memmove(p + m, p + n, strlen(p + n) + 1);
        memcpy(p, value, m);
        p += m;
    }
}

struct change { const char *key, *value; };

/* Transform the large headers in bounded space. Batch writes too, since the
 * opcode table alone has over 60,000 lines in the pinned release. */
static void header(const char *src, const char *dest, const struct change *changes)
{
    struct input in;
    char line[LINE], block[BLOCK];
    size_t used = 0;
    open_input(&in, src);
    FILE *out = open_file(dest, "w");
    while (next(&in, line)) {
        for (const struct change *p = changes; p->key; ++p)
            replace(line, p->key, p->value);
        size_t len = strlen(line);
        if (used + len > sizeof block) {
            if (fwrite(block, 1, used, out) != used) fail(dest);
            used = 0;
        }
        memcpy(block + used, line, len);
        used += len;
    }
    if (used && fwrite(block, 1, used, out) != used) fail(dest);
    finish(in.file);
    finish(out);
}

static void configure(void)
{
    static const struct change config[] = {
        {"/devkit/sdk/binutils", "/out/local/lib"},
        {"/devkit/sdk/bin", "/out/local/bin"},
        {NULL, NULL}
    };
    static const struct change bfd[] = {
        {"@supports_plugins@", "0"},
        {"@wordsize@", "64"},
        {"@bfd_default_target_size@", "64"},
        {"@BFD_HOST_64BIT_LONG@", "1"},
        {"@BFD_HOST_64BIT_LONG_LONG@", "0"},
        {"@BFD_HOST_64_BIT_DEFINED@", "1"},
        {"@BFD_HOST_64_BIT@", "long"},
        {"@BFD_HOST_U_64_BIT@", "unsigned long"},
        {"@BFD_HOSTPTR_T@", "unsigned long"},
        {"@bfd_file_ptr@", "BFD_HOST_64_BIT"},
        {NULL, NULL}
    };
    /* Explicit array sizes let TinyCC compile the initializers in one pass. */
    static const struct change opcodes[] = {
        {"i386_optab[] =", "i386_optab[3751] ="},
        {"i386_regtab[] =", "i386_regtab[281] ="},
        {NULL, NULL}
    };
    static const struct change elf32[] = {{"NN", "32"}, {NULL, NULL}};
    static const struct change elf64[] = {{"NN", "64"}, {NULL, NULL}};
    header("config.in", "config.h", config);
    header("bfd/bfd-in2.h", "bfd.h", bfd);
    header("opcodes/i386-tbl.in", "opcodes/i386-tbl.h", opcodes);
    header("bfd/elfxx-target.h", "elf32-target.h", elf32);
    header("bfd/elfxx-target.h", "elf64-target.h", elf64);
    write_file("alloca.h", "#ifdef __GNUC__\n#define alloca __builtin_alloca\n#endif\n");
    write_file("bfd_stdint.h", "#include <stdint.h>\n");
    write_file("targmatch.h", "");
    write_file("targ-cpu.h", "#include \"config/tc-i386.h\"\n");
    write_file("targ-env.h", "#include \"config/te-generic.h\"\n");
    write_file("obj-format.h", "#include \"config/obj-elf.h\"\n");
    write_file("ldemul-list.h", "extern ld_emulation_xfer_type ld_elf_x86_64_emulation;\n"
               "#define EMULATION_LIST &ld_elf_x86_64_emulation, 0\n");
}

/* Expand the four x86-64 PLT option fragments, preserving C backslashes. */
static void plt(FILE *out, char *line, char *key)
{
    char option[LINE];
    strcpy(option, key + 1);
    option[strlen(option) - 1] = 0;
    strcat(option, "='\n");
    *key = 0;
    fprintf(out, "%s\n", line);
    struct input in;
    open_input(&in, "ld/emulparams/plt_unwind.sh");
    while (next(&in, line) && strcmp(line, option)) {}
    if (strcmp(line, option)) fail(option);
    while (next(&in, line) && strcmp(line, "'\n")) {
        replace(line, "'\\''", "'");
        fputs(line, out);
    }
    if (strcmp(line, "'\n")) fail(option);
    fputc('\n', out);
    finish(in.file);
}

static void expand(FILE *out, char *line)
{
    char *p = strstr(line, "$PARSE_AND_LIST_");
    if (p) {
        plt(out, line, p);
        return;
    }
    replace(line, "${EMULATION_NAME}", "elf_x86_64");
    replace(line, "${ELFSIZE}", "64");
    replace(line, "${OUTPUT_FORMAT}", "elf64-x86-64");
    replace(line, "${OUTPUT_ARCH}", "i386:x86-64");
    replace(line, "${DYNAMIC_LINK-TRUE}", "TRUE");
    replace(line, "${ELF_INTERPRETER_SET_DEFAULT}", "");
    replace(line, "${PARSE_AND_LIST_SHORTOPTS}", "");
    replace(line, "`echo ${ARCH} | sed -e 's/:.*//'`", "i386");
    replace(line, "`if test -n \"$GENERATE_SHLIB_SCRIPT\" ; then echo TRUE ; else echo FALSE ; fi`", "TRUE");
    replace(line, "`if test \"x${SEPARATE_CODE}\" = xyes ; then echo TRUE ; else echo FALSE ; fi`", "FALSE");
    /* No additional emulation callbacks on this target. */
    if ((p = strstr(line, "${LDEMUL_"))) {
        char *start = strchr(p, '-'), *end = strchr(p, '}');
        if (!start || !end || end <= start) fail("emulation callback");
        memmove(end, end + 1, strlen(end));
        memmove(p, start + 1, strlen(start + 1) + 1);
    }
    if (strstr(line, "${")) fail(line);
    replace(line, "\\$", "$");
    replace(line, "\\`", "`");
    replace(line, "\\\n", "");
    fputs(line, out);
}

/* Select C here-documents in the verified 2.24 templates. Omit target-
 * specific Linux/BSD hooks, the non-shared branch, and the default GNU
 * script generator. Use embedded SrvrOS scripts for -r, -shared and -static.
 * test_live.py compares the remaining C to upstream genscripts.sh. */
static void emulation(FILE *out, int generic)
{
    const char *path = generic ? EM "elf-generic.em" : EM "elf32.em";
    struct input in;
    open_input(&in, path);
    char line[LINE];
    int n = 0;
    while (next(&in, line)) {
        if (strcmp(line + strspn(line, " \t"), "fragment <<EOF\n")) continue;
        ++n;
        int skip = n == 2 || n == 6 || n == 9 || n == 10 || n == 19 || n == 20
                   || (n >= 29 && n <= 37) || n == 41 || n == 66;
        while (next(&in, line) && strcmp(line, "EOF\n"))
            if (!skip) expand(out, line);
        if (strcmp(line, "EOF\n")) fail(path);
        if (n == 1 && !generic) emulation(out, 1);
        if (n == 28) fputs("#include \"scripts.h\"\n", out);
    }
    if (n != (generic ? 1 : 67)) fail(path);
    finish(in.file);
}

#define FLAGS "-DHAVE_CONFIG_H -I. -Iinclude -Ibfd -Igas -Igas/config"

static void build(const char *sources)
{
    const char *groups[] = {"common", "binutils", "gas", "ld"};
    int objects[4][100], counts[4] = {0}, index = 0;
    struct input in;
    open_input(&in, sources);
    FILE *out = open_file("build.sh", "w");
    char line[LINE];
    fputs("set -e\n", out);
    for (;;) {
        int generated = !next(&in, line);
        if (generated) strcpy(line, "ld/eelf_x86_64");
        else *strchr(line, '\n') = 0;
        if (strlen(line) > 48 || line[0] == '-' ||
            strspn(line, "abcdefghijklmnopqrstuvwxyz0123456789_-/") != strlen(line))
            fail(sources);
        int g = !strncmp(line, "ld/", 3) ? 3 :
                !strncmp(line, "gas/", 4) || !strncmp(line, "opcodes/", 8) ? 2 :
                !strncmp(line, "binutils/", 9) ? 1 : 0;
        if (counts[g] == 100) fail(sources);
        objects[g][counts[g]++] = index;
        fprintf(out, "cc " FLAGS "%s -c -o o%d.o %s.c\n",
                g == 3 ? " -DSRVROS_GLD -Ild" : "", index++, line);
        if (generated) break;
    }
    finish(in.file);
    for (int g = 0; g < 4; ++g) {
        for (int i = 0; i < counts[g]; i += 10) {
            fprintf(out, "cc -r -o %s%d.o", groups[g], i);
            for (int j = i; j < i + 10 && j < counts[g]; ++j)
                fprintf(out, " o%d.o", objects[g][j]);
            fputc('\n', out);
        }
        fprintf(out, "cc -r -o %s.o", groups[g]);
        for (int i = 0; i < counts[g]; i += 10)
            fprintf(out, " %s%d.o", groups[g], i);
        fputc('\n', out);
    }
    fputs("cc " FLAGS " -o bin/addr2line binutils/addr2line.c binutils.o common.o\n"
          "cc " FLAGS " -o bin/c++filt binutils/cxxfilt.c binutils.o common.o\n"
          "cc -o bin/gas gas.o common.o $BFD_HEAP\ncc -o bin/gld ld.o common.o $BFD_HEAP\n", out);
    finish(out);
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    configure();
    FILE *out = open_file("ld/eelf_x86_64.c", "w");
    emulation(out, 0);
    finish(out);
    build(argv[1]);
    return 0;
}
