/* Relocatable PE32+ application from the matched C and NASM ELF objects.
 * RVAs and file offsets coincide. Resolve PC-relative references once,
 * and keep all absolute pointer locations for firmware relocation. */
#define PREFERRED 0x400000u
#define BASE (PREFERRED + PAGE)
#define ABSOLUTE_SITE(off) record_site(off)
static void record_site(unsigned off);
#include "elf64link.h"

static unsigned sites[8192], nsites;

static void record_site(unsigned off) {
    if (nsites >= sizeof(sites)/sizeof(*sites)) die("too many relocations", "");
    /* Keep each page's DIR64 entries together. Most sites are in the GOT
     * and already in ascending order. */
    unsigned i = nsites++;
    while (i && sites[i-1] > off) {
        sites[i] = sites[i-1];
        i--;
    }
    sites[i] = off;
}

static void put16(unsigned off, uint16_t v) { memcpy(image+off, &v, 2); }
static void put32(unsigned off, uint32_t v) { memcpy(image+off, &v, 4); }

static void define(const char *name, unsigned rva) {
    struct definition *s = lookup(name);
    if (s->name) die("duplicate", name);
    s->name = name;
    s->value = PREFERRED + rva;
}

static void pe_section(unsigned i, const char *name, unsigned from,
                       unsigned to, uint32_t flags) {
    unsigned p = 0x80 + 24 + 240 + 40*i;
    memcpy(image+p, name, strlen(name));
    put32(p+8, to-from);
    put32(p+12, from);
    put32(p+16, to-from);
    put32(p+20, from);
    put32(p+36, flags);
}

static void write_headers(unsigned data, unsigned reloc) {
    unsigned used = cursor-reloc;
    cursor = align_up(cursor, PAGE);
    if (!used || cursor > MAX_IMAGE) die("invalid image size", "");
    memcpy(image, "MZ", 2);
    put32(0x3c, 0x80);
    memcpy(image+0x80, "PE", 2);
    put16(0x84, 0x8664);
    put16(0x86, 3);
    put16(0x94, 240);
    put16(0x96, 0x22); /* executable, large address aware */
    unsigned opt = 0x98;
    put16(opt, 0x20b);
    put32(opt+4, data-PAGE);
    put32(opt+8, cursor-data);
    unsigned entry = lookup("_start")->value - PREFERRED;
    if (entry < PAGE || entry >= data) die("bad EFI entry", "");
    put32(opt+16, entry);
    put32(opt+20, PAGE);
    put32(opt+24, PREFERRED);
    put32(opt+32, PAGE);
    put32(opt+36, PAGE);
    put16(opt+48, 2);
    put32(opt+56, cursor);
    put32(opt+60, PAGE);
    put16(opt+68, 10); /* EFI application */
    put16(opt+70, 0x140); /* dynamic base, NX-compatible */
    put32(opt+108, 16);
    put32(opt+112+5*8, reloc);
    put32(opt+116+5*8, used);
    pe_section(0, ".text", PAGE, data, 0x60000020);
    pe_section(1, ".data", data, reloc, 0xc0000040);
    pe_section(2, ".reloc", reloc, cursor, 0x42000040);
}

static void fixups(void) {
    for (unsigned i = 0; i < nsites;) {
        unsigned block = cursor, base = sites[i] & ~(PAGE-1);
        if (block > MAX_IMAGE-12) die("relocation overflow", "");
        put32(cursor, base);
        cursor += 8;
        while (i < nsites && sites[i]-base < PAGE) {
            if (cursor > MAX_IMAGE-4) die("relocation overflow", "");
            put16(cursor, 0xa000 | (sites[i++]-base));
            cursor += 2;
        }
        cursor = align_up(cursor, 4);
        put32(block+4, cursor-block);
    }
}

int main(int argc, char **argv) {
    int selector = argc == 2 && !strcmp(argv[1], "--selector");
    if (argc != 1 && !selector) return 2;
    current = "objects";
    FILE *f = fopen(current, "r");
    if (!f) die("open", current);
    char line[64];
    while (fgets(line, sizeof(line), f)) {
        char *end = strchr(line, '\n');
        if (count == MAX_OBJECTS || !end) die("bad manifest", line);
        *end = 0;
        struct object *o = &files[count++];
        strcpy(o->source, line);
        strcpy(o->path, selector && !strcmp(line, "boot.o") ? "selector.o" : line);
        read_object(o);
    }
    if (ferror(f) || fclose(f) || !count) die("read", "objects");
    image = allocate(MAX_IMAGE);
    cursor = PAGE;
    layout(".text", 16);
    unsigned data = cursor = align_up(cursor, PAGE);
    layout(".rodata", 16);
    layout(".data", 16);
    layout(".no_unwind", 16);
    layout(".bss", PAGE);
    cursor = align_up(cursor, 8);
    if (cursor >= MAX_IMAGE) die("EFI data overflow", "");
    for (int i = 0; i < count; i++) collect(&files[i]);
    define("__slide", 0);
    define("__image_base", 0);
    /* The firmware-only relocation directory follows the resident
     * loader. Limine reserves its text and data, including all GOT slots. */
    size_t got = cursor, slots = got_slots();
    if (slots > (MAX_IMAGE-got)/8) die("GOT overflow", "");
    unsigned reloc = align_up(got + slots*8, PAGE);
    define("__image_end", reloc);
    for (int i = 0; i < count; i++) relocate(&files[i]);
    if (cursor != got+slots*8) die("wrong GOT size", "");
    cursor = reloc;
    fixups();
    write_headers(data, reloc);
    const char *path = selector ? "../system/selector.efi" : "../system/BOOTX64.EFI";
    f = fopen(path,"wb");
    if (!f || fwrite(image,1,cursor,f) != cursor || fclose(f)) die("write", path);
    printf("PE %s (%d objects, %u fixups, %lu bytes)\n",
           selector ? "selector.efi" : "BOOTX64.EFI", count, nsites, (unsigned long)cursor);
    return 0;
}
