/* Static link for the trusted BIOS objects from TinyCC and NASM only.
 * The layout follows Limine's common/linker_bios.ld.in. Stage 2 loads
 * the rest of the flat file at stage3_addr, then checks the paired ID. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <elf.h>
#include <srvros/sha256.h>

#define BASE 0xf000
#define LIMIT 0x80000
static unsigned char image[LIMIT];
static unsigned cursor = BASE;

struct object {
    unsigned char *file;
    unsigned len, sections;
    Elf32_Shdr *sh;
    const char *names;
    int early;
};
static struct object objects[96];
static unsigned count;
static struct { const char *name; unsigned addr; } globals[2048];
static unsigned nglobal;

static void fail(const char *why) {
    fprintf(stderr, "ld32: %s\n", why);
    exit(1);
}

static void define(const char *name, unsigned addr) {
    for (unsigned i = 0; i < nglobal; i++)
        if (!strcmp(name, globals[i].name)) fail(name);
    if (nglobal == 2048) fail("symbol limit");
    globals[nglobal].name = name;
    globals[nglobal++].addr = addr;
}

static unsigned lookup(const char *name) {
    for (unsigned i = 0; i < nglobal; i++)
        if (!strcmp(name, globals[i].name)) return globals[i].addr;
    fail(name);
    return 0;
}

static void *bytes(struct object *o, unsigned offset, unsigned size) {
    if (offset > o->len || size > o->len - offset) fail("short ELF");
    return o->file + offset;
}

static Elf32_Shdr *section(struct object *o, unsigned index) {
    if (index >= o->sections) fail("bad section index");
    return &o->sh[index];
}

static void *data(struct object *o, Elf32_Shdr *s) {
    return bytes(o, s->sh_offset, s->sh_size);
}

static void load(const char *path) {
    if (count == 96) fail("object limit");
    struct object *o = &objects[count++];
    FILE *f = fopen(path, "rb");
    if (!f || fseek(f, 0, SEEK_END)) fail(path);
    long n = ftell(f);
    if (n <= 0 || n > 1024*1024 || fseek(f, 0, SEEK_SET)) fail(path);
    o->len = n;
    o->file = malloc(n);
    if (!o->file || fread(o->file, 1, n, f) != n || fclose(f)) fail(path);
    Elf32_Ehdr *eh = bytes(o, 0, sizeof(*eh));
    if (memcmp(eh->e_ident, "\177ELF\1\1", 6) || eh->e_machine != EM_386 ||
        eh->e_type != ET_REL || eh->e_shentsize != sizeof(Elf32_Shdr)) fail(path);
    o->sections = eh->e_shnum;
    o->sh = bytes(o, eh->e_shoff, o->sections * sizeof(Elf32_Shdr));
    o->names = data(o, section(o, eh->e_shstrndx));
    o->early = strstr(path, ".s2.o") != NULL;
}

enum part { ENTRY, REAL, EARLY, LATE, ZERO };

static void place(enum part which) {
    for (unsigned i = 0; i < count; i++) {
        struct object *o = &objects[i];
        for (unsigned j = 1; j < o->sections; j++) {
            Elf32_Shdr *s = section(o, j);
            if (!(s->sh_flags & SHF_ALLOC)) continue;
            const char *name = o->names + s->sh_name;
            enum part p = s->sh_type == SHT_NOBITS ? ZERO :
                !strcmp(name, ".entry") ? ENTRY : !strcmp(name, ".realmode") ? REAL :
                o->early ? EARLY : LATE;
            if (p != which) continue;
            unsigned a = s->sh_addralign;
            if (a > 4096 || (a & (a-1))) fail(name);
            if (a) cursor = (cursor+a-1) & ~(a-1);
            if (cursor > LIMIT || s->sh_size > LIMIT-cursor) fail("BIOS image too large");
            s->sh_addr = cursor;
            if (p != ZERO) {
                if (s->sh_type != SHT_PROGBITS) fail(name);
                memcpy(image+cursor, data(o, s), s->sh_size);
            }
            cursor += s->sh_size;
        }
    }
}

static unsigned address(struct object *o, Elf32_Sym *sym, const char *name) {
    if (!sym->st_shndx) return lookup(name);
    if (sym->st_shndx == SHN_ABS) return sym->st_value;
    Elf32_Shdr *s = section(o, sym->st_shndx);
    if (!(s->sh_flags & SHF_ALLOC) || sym->st_value > s->sh_size) fail(name);
    return s->sh_addr + sym->st_value;
}

static void symbols(struct object *o) {
    for (unsigned j = 1; j < o->sections; j++) {
        Elf32_Shdr *table = section(o, j);
        if (table->sh_type != SHT_SYMTAB) continue;
        Elf32_Sym *syms = data(o, table);
        const char *names = data(o, section(o, table->sh_link));
        for (unsigned k = 1; k < table->sh_size/sizeof(*syms); k++) {
            Elf32_Sym *s = &syms[k];
            if (s->st_shndx && ELF32_ST_BIND(s->st_info) == STB_GLOBAL) {
                const char *name = names + s->st_name;
                define(name, address(o, s, name));
            }
        }
    }
}

static void relocate(struct object *o) {
    for (unsigned j = 1; j < o->sections; j++) {
        Elf32_Shdr *r = section(o, j);
        if (r->sh_type == SHT_RELA) fail("unexpected RELA");
        if (r->sh_type != SHT_REL) continue;
        Elf32_Shdr *dst = section(o, r->sh_info);
        if (!(dst->sh_flags & SHF_ALLOC)) continue;
        Elf32_Shdr *table = section(o, r->sh_link);
        Elf32_Sym *syms = data(o, table);
        const char *names = data(o, section(o, table->sh_link));
        Elf32_Rel *rels = data(o, r);
        for (unsigned k = 0; k < r->sh_size/sizeof(*rels); k++) {
            unsigned type = ELF32_R_TYPE(rels[k].r_info);
            unsigned index = ELF32_R_SYM(rels[k].r_info);
            unsigned off = rels[k].r_offset, width = type == R_386_16 ? 2 : 4;
            if (type != R_386_16 && type != R_386_32 && type != R_386_PC32)
                fail("unknown relocation");
            if (index >= table->sh_size/sizeof(*syms) || off > dst->sh_size ||
                width > dst->sh_size-off) fail("invalid relocation");
            unsigned loc = dst->sh_addr + off;
            uint32_t value = 0;
            memcpy(&value, image+loc, width);
            value += address(o, &syms[index], names+syms[index].st_name);
            if (type == R_386_PC32) value -= loc;
            if (width == 2 && value >= 65536) fail("real mode overflow");
            memcpy(image+loc, &value, width);
        }
    }
}

static unsigned build_id(const char *name) {
    unsigned pos = cursor;
    if (pos > LIMIT-36) fail(name);
    define(name, pos);
    cursor += 36;
    return pos+16;
}

static void save(const char *path, unsigned size) {
    FILE *f = fopen(path, "wb");
    if (!f || fwrite(image+BASE, 1, size, f) != size || fclose(f)) fail(path);
}

int main(void) {
    FILE *f = fopen("objects", "r");
    char path[128];
    if (!f) fail("objects");
    while (fgets(path, sizeof(path), f)) {
        path[strcspn(path, "\n")] = 0;
        load(path);
    }
    if (ferror(f) || fclose(f)) fail("objects");
    place(ENTRY);
    place(REAL);
    if (cursor > 65536) fail("real-mode code above 64K");
    place(EARLY);
    unsigned id2 = build_id("build_id_s2");
    unsigned prefix = cursor-BASE;
    define("stage3_addr", cursor);
    place(LATE);
    unsigned id3 = build_id("build_id_s3");
    unsigned size = cursor-BASE;
    define("limine_bios_sys_size", size);
    define("bss_begin", cursor);
    place(ZERO);
    define("bss_end", cursor);
    for (unsigned i = 0; i < count; i++) symbols(&objects[i]);
    if (lookup("_start") != BASE) fail("wrong entry point");
    for (unsigned i = 0; i < count; i++) relocate(&objects[i]);

    unsigned char digest[32];
    sha256_digest(image+BASE, size, digest);
    memcpy(image+id2, digest, 20);
    memcpy(image+id3, digest, 20);
    save("../system/limine-bios.sys", size);
    save("stage2.bin", prefix);
    printf("Limine linked %u objects, stage2 %u total %u\n", count, prefix, size);
    return 0;
}
