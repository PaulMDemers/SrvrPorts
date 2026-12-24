/* Configure the pinned x86-64 GDB 7.6.2 tree in SrvrOS. The host fixture
   checks every generated file against the developer-volume generator. */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void fail(const char *what)
{
    fprintf(stderr, "gdb: cannot prepare %s\n", what);
    exit(1);
}

static FILE *open_file(const char *path, const char *mode)
{
    FILE *f = fopen(path, mode);
    if (!f) fail(path);
    return f;
}

static void finish(FILE *f)
{
    if (ferror(f) || fclose(f)) fail("input or output");
}

/* Bound the pinned source and template sizes. The largest file scanned
   for initialization hooks is gdb/dwarf2read.c (about 613 KiB). */
static char source[1024 * 1024];
static void load(const char *path)
{
    FILE *in = open_file(path, "rb");
    size_t len = fread(source, 1, sizeof source, in);
    if (len == sizeof source || !feof(in) || memchr(source, 0, len)) fail(path);
    finish(in);
    source[len] = 0;
}

static void write_file(const char *path, const char *text)
{
    FILE *out = open_file(path, "w");
    fputs(text, out);
    finish(out);
}

static void replace(char *text, size_t size, const char *key, const char *value)
{
    size_t a = strlen(key), b = strlen(value);
    char *p = text;
    while ((p = strstr(p, key)) != NULL) {
        if (strlen(text) - a + b >= size) fail(key);
        memmove(p + b, p + a, strlen(p + a) + 1);
        memcpy(p, value, b);
        p += b;
    }
}

static void headers(void)
{
    static const char *bfd[][2] = {
        {"@supports_plugins@", "0"}, {"@wordsize@", "64"},
        {"@bfd_default_target_size@", "64"}, {"@BFD_HOST_64BIT_LONG@", "1"},
        {"@BFD_HOST_64BIT_LONG_LONG@", "0"}, {"@BFD_HOST_64_BIT_DEFINED@", "1"},
        {"@BFD_HOST_64_BIT@", "long"}, {"@BFD_HOST_U_64_BIT@", "unsigned long"},
        {"@BFD_HOSTPTR_T@", "unsigned long"}, {"@bfd_file_ptr@", "BFD_HOST_64_BIT"}
    };
    load("bfd/bfd-in2.h");
    for (size_t i = 0; i < sizeof bfd / sizeof bfd[0]; i++)
        replace(source, sizeof source, bfd[i][0], bfd[i][1]);
    write_file("bfd.h", source);
    write_file("bfdver.h", "#define BFD_VERSION_DATE 20130312\n#define BFD_VERSION 223520000\n"
               "#define BFD_VERSION_STRING \"(GNU Binutils) 2.23.52.20130312\"\n");
    load("bfd/elfxx-target.h");
    replace(source, sizeof source, "NN", "32");
    write_file("elf32-target.h", source);
    load("bfd/elfxx-target.h");
    replace(source, sizeof source, "NN", "64");
    write_file("elf64-target.h", source);
    load("gdb/jit-reader.in");
    replace(source, sizeof source, "@TARGET_PTR@", "unsigned long");
    write_file("jit-reader.h", source);
    write_file("dconfig.h", "");
    write_file("build-gnulib/config.h", "");
    write_file("targmatch.h", "");
    write_file("bfd_stdint.h", "#include <stdint.h>\n");
    write_file("gstdint.h", "#include <stdint.h>\n");
    write_file("alloca.h", "#include <stddef.h>\n");
}

/* Read the upstream observer.sh here-documents without running the
   shell, sed or a configure script. Each template is from this release. */
static char *templates[11];

static void emit(FILE *out, int index, const char *event, const char *formal,
                 const char *actual, const char *fields, const char *assign)
{
    char text[2048];
    if (strlen(templates[index]) >= sizeof text) fail("observer template");
    strcpy(text, templates[index]);
    replace(text, sizeof text, "${event}", event);
    replace(text, sizeof text, "${formal}", formal);
    replace(text, sizeof text, "${notify_args}", actual);
    if (index == 4 || index == 8) {
        char *start = strchr(text, '`'), *end = strrchr(text, '`');
        if (!start || start == end) fail("observer expression");
        *start = 0;
        fputs(text, out);
        fputs(index == 4 ? fields : assign, out);
        fputs(end + 1, out);
    } else {
        fputs(text, out);
    }
}

static void append(char *dst, size_t cap, const char *text)
{
    if (strlen(dst) + strlen(text) >= cap) fail("observer parameter");
    strcat(dst, text);
}

static void observers(void)
{
    load("gdb/observer.sh");
    char *cursor = source;
    for (size_t i = 0; i < sizeof templates / sizeof templates[0]; i++) {
        char *block = strstr(cursor, "<<EOF >>${otmp}\n");
        if (!block) fail("observer.sh");
        templates[i] = strchr(block, '\n') + 1;
        cursor = strstr(templates[i], "\nEOF\n");
        if (!cursor) fail("observer.sh");
        cursor[1] = 0;
        cursor += 5;
    }

    FILE *header = open_file("observer.h", "w");
    FILE *inc = open_file("observer.inc", "w");
    fputs(templates[0], header);
    fputs(templates[1], header);
    fputs(templates[0], inc);

    FILE *in = open_file("gdb/doc/observer.texi", "r");
    char line[512];
    int events = 0;
    while (fgets(line, sizeof line, in)) {
        const char prefix[] = "@deftypefun void ";
        if (strncmp(line, prefix, sizeof prefix - 1)) continue;
        char *event = line + sizeof prefix - 1;
        char *params = strstr(event, " (");
        char *tail = strstr(event, ")\n");
        if (!params || !tail || params >= tail) fail("observer.texi");
        *params = *tail = 0;
        params += 2;
        char actual[256] = "", assign[256] = "", fields[512];
        char *var = params;
        while ((var = strstr(var, "@var{")) != NULL) {
            var += 5;
            char *end = strchr(var, '}');
            if (!end) fail("observer parameter");
            *end = 0;
            if (*actual) {
                append(actual, sizeof actual, ", ");
                append(assign, sizeof assign, ", ");
            }
            append(actual, sizeof actual, "args->");
            append(actual, sizeof actual, var);
            append(assign, sizeof assign, "args.");
            append(assign, sizeof assign, var);
            append(assign, sizeof assign, " = ");
            append(assign, sizeof assign, var);
            *end = '}';
            var = end + 1;
        }
        replace(params, sizeof line - (params - line), "@var{", "");
        replace(params, sizeof line - (params - line), "}", "");
        strcpy(fields, params);
        replace(fields, sizeof fields, ",", ";");
        if (!*actual && strcmp(params, "void")) fail("unnamed parameter");
        emit(header, 2, event, params, actual, fields, assign);
        for (int i = 3; i <= 9; i++) {
            if (!*actual && (i == 4 || i == 6)) continue;
            if (!*actual && i == 8) fputs("char *args = NULL;\n", inc);
            else emit(inc, i, event, params, actual, fields, assign);
        }
        events++;
    }
    if (events != 31) fail("observer count");
    fputs(templates[10], header);
    finish(in);
    finish(header);
    finish(inc);
}

/* Keep the local-only profile's seven trace-file helpers. The target
   backend and serial transport are never compiled or initialized. */
static void local_helpers(FILE *out)
{
    static const char *functions[] = {
        "int\nremote_filename_p", "static int\nishex", "char *\nunpack_varlen_hex",
        "static int\nfromhex", "int\nhex2bin", "static int\ntohex", "int\nbin2hex"
    };
    load("gdb/remote.c");
    char *license = strstr(source, "*/");
    if (!license) fail("remote.c notice");
    fprintf(out, "\n%.*s\n", (int)(license + 2 - source), source);
    for (size_t i = 0; i < sizeof functions / sizeof functions[0]; i++) {
        char key[80];
        snprintf(key, sizeof key, "\n%s (", functions[i]);
        char *start = strstr(source, key);
        char *end = start ? strstr(start, "\n}\n") : NULL;
        if (!end) fail(functions[i]);
        fprintf(out, "%.*s\n", (int)(end + 1 - start), start + 1);
    }
}

/* Follow GDB's source order, taking each initializer only once. */
static void initializers(FILE *out, const char *name)
{
    static char seen[192][96];
    static size_t count;
    load(name);
    char *p = source;
    while (p) {
        if (!strncmp(p, "_initialize_", 12)) {
            size_t len = 12, i;
            while (isalnum((unsigned char)p[len]) || p[len] == '_') len++;
            if (len == 12 || len >= sizeof seen[0]) fail(name);
            for (i = 0; i < count; i++)
                if (!strncmp(seen[i], p, len) && !seen[i][len]) break;
            if (i == count) {
                if (count == sizeof seen / sizeof seen[0]) fail(name);
                memcpy(seen[i], p, len);
                fprintf(out, "  extern void %s (void); %s ();\n", seen[i], seen[i]);
                count++;
            }
        }
        p = strchr(p, '\n');
        if (p) p++;
    }
}

static void compile(FILE *out, unsigned number, const char *name)
{
    fprintf(out, "cc -DHAVE_CONFIG_H -I. -Igdb -Igdb/common -Iinclude -Ibfd "
            "-Ilibdecnumber -Ilibdecnumber/dpd -c -o o%u.o %s\n", number, name);
}

static void object(FILE *out, unsigned level, unsigned index)
{
    if (level) fprintf(out, " p%u_%u.o", level - 1, index * 10);
    else fprintf(out, " o%u.o", index);
}

static void build(const char *path)
{
    FILE *in = open_file(path, "r");
    FILE *out = open_file("build.sh", "w");
    FILE *local = open_file("local.c", "a");
    local_helpers(local);
    fputs("void initialize_all_files (void)\n{\n", local);
    fputs("set -e\nexport PATH=$PATH\n", out);
    unsigned count = 0;
    char line[128];
    while (fgets(line, sizeof line, in)) {
        char *end = strchr(line, '\n');
        if (!end || end + 2 >= line + sizeof line) fail("source name");
        strcpy(end, ".c");
        compile(out, count++, line);
        if (!strncmp(line, "gdb/", 4)) initializers(local, line);
    }
    finish(in);
    fputs("}\n", local);
    finish(local);
    compile(out, count++, "local.c");

    unsigned level = 0;
    while (count > 10) {
        unsigned groups = 0;
        for (unsigned i = 0; i < count; i += 10) {
            fprintf(out, "cc -r -o p%u_%u.o", level, i);
            groups++;
            for (unsigned j = i; j < count && j < i + 10; j++) object(out, level, j);
            fputc('\n', out);
        }
        count = groups;
        level++;
    }
    fputs("cc -o bin/gdb", out);
    for (unsigned i = 0; i < count; i++) object(out, level, i);
    fputs(" /build/devkit-alloc.o\n", out);
    finish(out);
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    headers();
    observers();
    build(argv[1]);
    return 0;
}
