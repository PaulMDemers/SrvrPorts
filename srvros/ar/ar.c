/* SrvrOS adaptation of TinyCC's tiny_libmaker, LGPL-2.0-or-later.
 * stage.py supplies the upstream declarations and notice above this file.
 * Target: little-endian x86-64, regular GNU archives with 32-bit indexes. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#define MAGIC "!<arch>\n"
#define MAX_BYTES (64u * 1024 * 1024)

typedef struct {
    const char *name;
    const char *data;
    size_t size;
    char field[17];
    int selected;
} Member;

typedef struct {
    char *data;
    size_t size, capacity;
} Buffer;

static Member *members;
static size_t count, mapped;
static Buffer offsets, symbols, names;
static int verbose;
static char temp[512];

static void fail(const char *reason, const char *file)
{
    fprintf(stderr, "ar: %s: %s\n", file, reason);
    exit(1);
}

static void *resize(void *ptr, size_t size)
{
    if (size > MAX_BYTES) fail("too large", "archive");
    ptr = realloc(ptr, size);
    if (!ptr) fail("out of memory", "archive");
    return ptr;
}

static void append(Buffer *b, const void *bytes, size_t size)
{
    if (b->size + size > b->capacity) {
        if (!b->capacity) b->capacity = 256;
        while (b->capacity < b->size + size) b->capacity *= 2;
        b->data = resize(b->data, b->capacity);
    }
    memcpy(b->data + b->size, bytes, size);
    b->size += size;
}

static const char *basename_of(const char *path)
{
    const char *slash = strrchr(path, '/');
    return slash ? slash + 1 : path;
}

/* Validate every member before allowing any extraction. */
static void check_name(const char *name)
{
    if (!*name || strlen(name) > 255 || !strcmp(name, ".") || !strcmp(name, "..") ||
        strpbrk(name, "/\\\r\n"))
        fail("invalid member name", name);
}

static Member *add_member(const char *name)
{
    if (!(count % 64))
        members = resize(members, (count + 64) * sizeof(Member));
    Member *m = &members[count++];
    memset(m, 0, sizeof(*m));
    m->name = name;
    return m;
}

/* Keep the input mappings alive for this invocation. Rewrites go to a
 * separate inode so existing member data remains valid until rename. */
static const char *load(const char *path, size_t *size, int optional)
{
    int fd = open(path, O_RDONLY);
    if (fd < 0) {
        if (optional && errno == ENOENT) return NULL;
        fail("cannot open", path);
    }
    struct stat st;
    if (fstat(fd, &st) || !S_ISREG(st.st_mode) ||
        st.st_size < 0 || (size_t)st.st_size > MAX_BYTES - mapped)
        fail("expected regular file within size limit", path);
    *size = st.st_size;
    mapped += *size;
    const char *data = *size ? mmap(NULL, *size, PROT_READ, MAP_PRIVATE, fd, 0) : "";
    if (data == MAP_FAILED || close(fd)) fail("cannot map file", path);
    return data;
}

static size_t decimal(const char *field, size_t width)
{
    size_t n = 0, i = 0;
    while (i < width && field[i] >= '0' && field[i] <= '9') {
        n = n * 10 + field[i++] - '0';
        if (n > MAX_BYTES) fail("oversized field", "archive");
    }
    if (!i) fail("missing number", "archive");
    while (i < width)
        if (field[i++] != ' ') fail("malformed number", "archive");
    return n;
}

static void read_archive(const char *path, int create)
{
    size_t size, name_size = 0;
    const char *data = load(path, &size, create);
    const char *table = NULL;
    if (!data) return;
    if (size < 8 || memcmp(data, MAGIC, 8)) fail("bad archive magic", path);
    for (size_t pos = 8; pos < size;) {
        ArHdr h;
        if (size - pos < sizeof(h)) fail("short archive header", path);
        memcpy(&h, data + pos, sizeof(h));
        pos += sizeof(h);
        size_t len = decimal(h.ar_size, sizeof(h.ar_size));
        if (memcmp(h.ar_fmag, ARFMAG, 2) || len + (len & 1) > size - pos)
            fail("bad archive member", path);
        const char *payload = data + pos;
        pos += len + (len & 1);

        const char *name = h.ar_name;
        size_t n = sizeof(h.ar_name);
        while (n && name[n - 1] == ' ') --n;
        if (n == 1 && name[0] == '/') continue;  /* regenerate the index */
        if (n == 2 && !memcmp(name, "//", 2)) {
            table = payload;
            name_size = len;
            continue;
        }
        if (n && name[0] == '/') {
            size_t off = decimal(name + 1, n - 1);
            if (off >= name_size || (off && table[off - 1] != '\n'))
                fail("bad long name offset", path);
            name = table + off;
            const char *end = memchr(name, '\n', name_size - off);
            if (!end) fail("unterminated member name", path);
            n = end - name;
        }
        if (!n || name[n - 1] != '/' || n > 256 || memchr(name, 0, n))
            fail("unsupported member name", path);
        char *copy = strndup(name, n - 1);
        if (!copy) fail("out of memory", path);
        check_name(copy);
        Member *m = add_member(copy);
        m->data = payload;
        m->size = len;
    }
}

/* Member payloads are only two-byte aligned. Copy ELF records before
 * accessing fields, including those of the referenced string table. */
static void section(Member *m, Elf64_Ehdr *eh, size_t index, Elf64_Shdr *sh)
{
    if (index >= eh->e_shnum) fail("bad section index", m->name);
    memcpy(sh, m->data + eh->e_shoff + index * sizeof(*sh), sizeof(*sh));
    if (sh->sh_type != SHT_NOBITS &&
        (sh->sh_offset > m->size || sh->sh_size > m->size - sh->sh_offset))
        fail("truncated section", m->name);
}

static void index_member(Member *m, uint32_t offset)
{
    Elf64_Ehdr eh;
    if (m->size < SELFMAG || memcmp(m->data, ELFMAG, SELFMAG)) return;
    if (m->size < sizeof(eh)) fail("truncated ELF", m->name);
    memcpy(&eh, m->data, sizeof(eh));
    if (eh.e_ident[EI_CLASS] != ELFCLASS64 || eh.e_ident[EI_DATA] != ELFDATA2LSB ||
        eh.e_machine != EM_X86_64 || eh.e_type != ET_REL || !eh.e_shnum ||
        eh.e_shentsize != sizeof(Elf64_Shdr) || eh.e_shoff > m->size ||
        eh.e_shnum > (m->size - eh.e_shoff) / sizeof(Elf64_Shdr))
        fail("expected x86-64 ELF relocatable object", m->name);

    for (size_t i = 1; i < eh.e_shnum; ++i) {
        Elf64_Shdr sh, str;
        section(m, &eh, i, &sh);
        if (sh.sh_type != SHT_SYMTAB) continue;
        section(m, &eh, sh.sh_link, &str);
        if (str.sh_type != SHT_STRTAB || sh.sh_entsize != sizeof(Elf64_Sym) ||
            sh.sh_size % sizeof(Elf64_Sym))
            fail("bad symbol table", m->name);
        for (size_t pos = 0; pos < sh.sh_size; pos += sizeof(Elf64_Sym)) {
            Elf64_Sym sym;
            memcpy(&sym, m->data + sh.sh_offset + pos, sizeof(sym));
            int bind = ELF64_ST_BIND(sym.st_info);
            if (sym.st_shndx == SHN_UNDEF || (bind != STB_GLOBAL && bind != STB_WEAK))
                continue;
            if (sym.st_name >= str.sh_size) fail("bad symbol offset", m->name);
            const char *name = m->data + str.sh_offset + sym.st_name;
            const char *end = memchr(name, 0, str.sh_size - sym.st_name);
            if (!end) fail("unterminated symbol", m->name);
            if (end == name) continue;
            append(&symbols, name, end - name + 1);
            append(&offsets, &offset, sizeof(offset));
        }
    }
}

static int output;
static const char *destination;

static void begin_output(const char *path)
{
    destination = path;
    int n = snprintf(temp, sizeof(temp), "%s.XXXXXX", path);
    if (n < 0 || (size_t)n >= sizeof(temp) || (output = mkstemp(temp)) < 0)
        fail("cannot create temporary file", path);
}

static void emit(const void *data, size_t size)
{
    const char *p = data;
    while (size) {
        ssize_t n = write(output, p, size);
        if (n <= 0) {
            close(output);
            unlink(temp);
            fail("write failed", destination);
        }
        p += n;
        size -= n;
    }
}

static void finish_output(void)
{
    if (close(output) || chmod(temp, 0644) || rename(temp, destination)) {
        unlink(temp);
        fail("cannot install output", destination);
    }
}

static void header(const char *field, size_t size)
{
    ArHdr h;
    memset(&h, ' ', sizeof(h));
    memcpy(h.ar_name, field, strlen(field));
    if (strcmp(field, "//")) {
        h.ar_date[0] = h.ar_uid[0] = h.ar_gid[0] = '0';
        if (!strcmp(field, "/")) h.ar_mode[0] = '0';
        else memcpy(h.ar_mode, "644", 3);
    }
    char number[16];
    snprintf(number, sizeof(number), "%u", (unsigned)size);
    memcpy(h.ar_size, number, strlen(number));
    memcpy(h.ar_fmag, ARFMAG, 2);
    emit(&h, sizeof(h));
}

static void write_archive(const char *path, int indexed)
{
    /* tiny_libmaker records offsets relative to the first member. Once
     * both tables are sized, adjust all entries to absolute positions. */
    size_t pos = 0;
    for (size_t i = 0; i < count; ++i) {
        Member *m = &members[i];
        if (indexed) index_member(m, pos);
        size_t n = strlen(m->name);
        if (n < 16 && !strchr(m->name, ' ')) {
            snprintf(m->field, sizeof(m->field), "%s/", m->name);
        } else {
            snprintf(m->field, sizeof(m->field), "/%u", (unsigned)names.size);
            append(&names, m->name, n);
            append(&names, "/\n", 2);
        }
        pos += sizeof(ArHdr) + m->size + (m->size & 1);
    }
    if (symbols.size & 1) append(&symbols, "", 1);
    if (names.size & 1) append(&names, "\n", 1);
    size_t index_size = 4 + offsets.size + symbols.size;
    size_t base = 8;
    if (indexed) base += sizeof(ArHdr) + index_size;
    if (names.size) base += sizeof(ArHdr) + names.size;
    if (base + pos > MAX_BYTES) fail("archive too large", path);

    begin_output(path);
    emit(MAGIC, 8);
    if (indexed) {
        uint32_t *entries = (uint32_t *)offsets.data;
        uint32_t n = le2belong(offsets.size / 4);
        for (size_t i = 0; i < offsets.size / 4; ++i)
            entries[i] = le2belong(base + entries[i]);
        header("/", index_size);
        emit(&n, 4);
        emit(entries, offsets.size);
        emit(symbols.data, symbols.size);
    }
    if (names.size) {
        header("//", names.size);
        emit(names.data, names.size);
    }
    for (size_t i = 0; i < count; ++i) {
        Member *m = &members[i];
        header(m->field, m->size);
        emit(m->data, m->size);
        if (m->size & 1) emit("\n", 1);
    }
    finish_output();
}

static void insert(const char *path, int replace)
{
    const char *name = basename_of(path);
    check_name(name);
    Member *m = NULL;
    if (replace) {
        for (size_t i = 0; i < count; ++i)
            if (!strcmp(name, members[i].name)) {
                m = &members[i];
                break;
            }
    }
    if (verbose) printf("%c - %s\n", m ? 'r' : 'a', name);
    if (!m) m = add_member(name);
    m->data = load(path, &m->size, 0);
}

static void select_members(char **args)
{
    for (; *args; ++args) {
        int found = 0;
        for (size_t i = 0; i < count; ++i)
            if (!strcmp(basename_of(*args), members[i].name))
                found = members[i].selected = 1;
        if (!found) fail("member missing", *args);
    }
}

static void extract(Member *m, const char *archive)
{
    struct stat src, dst;
    if (stat(archive, &src) ||
        (!stat(m->name, &dst) && src.st_dev == dst.st_dev && src.st_ino == dst.st_ino))
        fail("extraction would overwrite archive", m->name);
    if (verbose) printf("x - %s\n", m->name);
    begin_output(m->name);
    emit(m->data, m->size);
    finish_output();
}

static int usage(void)
{
    fputs("usage: ar [-]{r|q|d|t|x|s}[cDsSv] archive [member ...]\n"
          "       ranlib archive\n", stderr);
    return 2;
}

int main(int argc, char **argv)
{
#ifdef RANLIB
    int ranlib = 1;
#else
    int ranlib = !strcmp(basename_of(argv[0]), "ranlib");
#endif
    if (argc == 2 && !strcmp(argv[1], "--version")) {
        puts("SrvrOS ar/ranlib (TinyCC 0.9.27)");
        return 0;
    }
    int op = 0, indexed = 1, want_index = 0, create = 0;
    if (ranlib) {
        if (argc != 2) return usage();
        op = 's';
    } else {
        if (argc < 3) return usage();
        const char *p = argv[1];
        if (*p == '-') ++p;
        for (; *p; ++p) {
            if (strchr("rqdtx", *p) && !op) op = *p;
            else if (*p == 's') want_index = 1;
            else if (*p == 'S') indexed = 0;
            else if (*p == 'c') create = 1;
            else if (*p == 'v') verbose = 1;
            else if (*p != 'D') return usage();
        }
        if (!op && want_index) op = 's';
        if (!op || (want_index && !indexed) ||
            (create && op != 'r' && op != 'q') ||
            ((op == 't' || op == 'x') && (want_index || !indexed)))
            return usage();
        ++argv;
    }
    const char *path = argv[1];
    char **args = argv + 2;
    if ((op == 's' && *args) || (op == 'd' && !*args)) return usage();
    read_archive(path, op == 'r' || op == 'q');
    if (op == 'r' || op == 'q') {
        for (; *args; ++args) insert(*args, op == 'r');
    } else if (op != 's') {
        select_members(args);
        size_t kept = 0;
        for (size_t i = 0; i < count; ++i) {
            Member *m = &members[i];
            if (*args && !m->selected) {
                if (op == 'd') members[kept++] = *m;
                continue;
            }
            if (op == 't') puts(m->name);
            if (op == 'x') extract(m, path);
            if (op == 'd' && verbose) printf("d - %s\n", m->name);
        }
        if (op != 'd') return 0;
        count = kept;
    }
    write_archive(path, indexed);
    return 0;
}
