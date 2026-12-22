/* SPDX-License-Identifier: MIT
 * SrvrOS static toolchain utilities for little-endian x86-64 ELF files.
 * Tables can be unaligned, particularly in ar members and TinyCC executables.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include "elf64.h"
#ifdef HAVE_NDISASM
#include "disasm.h"
#endif

#define LIMIT (64u * 1024 * 1024)

enum tool { NM, SIZE, READELF, OBJDUMP, STRIP, OBJCOPY };
static const char *commands[] = {"nm", "size", "readelf", "objdump", "strip", "objcopy"};
static enum tool action;
static const char *input, *output, *only;
static int header, segments, sections, symbols, relocs, contents, decode;
static int global, undefined, defined, numeric, nosort, lengths, prefix, dynamic;
static int binary, strip_all;

struct image {
    unsigned char *data;
    size_t length;
    Elf64_Ehdr eh;
    Elf64_Shdr *sh;
    Elf64_Phdr *ph;
};

static void fail(const char *what) {
    fprintf(stderr, "%s: %s: %s\n", commands[action], input, what);
    exit(1);
}

static void *allocate(size_t n) {
    void *p = malloc(n ? n : 1);
    if (!p) fail("out of memory");
    return p;
}

static unsigned char *at(struct image *f, size_t pos, size_t n) {
    if (pos > f->length || n > f->length - pos) fail("truncated ELF data");
    return f->data + pos;
}

static Elf64_Shdr *section(struct image *f, unsigned idx) {
    if (idx >= f->eh.e_shnum) fail("bad section index");
    return &f->sh[idx];
}

static const char *string_at(struct image *f, unsigned table, unsigned name) {
    Elf64_Shdr *s = section(f, table);
    if (s->sh_type != SHT_STRTAB || name >= s->sh_size) fail("bad string index");
    unsigned char *str = at(f, s->sh_offset, s->sh_size);
    if (str[s->sh_size - 1]) fail("unterminated string table");
    return (const char *)str + name;
}

static const char *name_of(struct image *f, Elf64_Shdr *s) {
    if (f->eh.e_shstrndx == SHN_UNDEF && !s->sh_name) return "";
    return string_at(f, f->eh.e_shstrndx, s->sh_name);
}

static void parse(struct image *f, unsigned char *data, size_t length) {
    f->data = data;
    f->length = length;
    Elf64_Ehdr *h = &f->eh;
    memcpy(h, at(f, 0, sizeof *h), sizeof *h);
    if (memcmp(h->e_ident, "\177ELF\2\1\1", 7) || h->e_machine != EM_X86_64 ||
        h->e_version != EV_CURRENT || h->e_ehsize != sizeof *h ||
        (h->e_type != ET_REL && h->e_type != ET_EXEC && h->e_type != ET_DYN))
        fail("expected a little-endian x86-64 ELF object, executable or shared object");
    if (h->e_phnum == PN_XNUM || (h->e_phnum && (!h->e_phoff || h->e_phentsize != sizeof *f->ph)) ||
        (!h->e_shnum && (h->e_shoff || h->e_shstrndx)) ||
        (h->e_shnum && (!h->e_shoff || h->e_shentsize != sizeof *f->sh ||
                        h->e_shstrndx >= h->e_shnum)))
        fail("invalid or extended ELF table layout");
    size_t n = h->e_phnum * sizeof *f->ph;
    f->ph = allocate(n);
    memcpy(f->ph, at(f, h->e_phoff, n), n);
    for (unsigned i = 0; i < h->e_phnum; ++i) {
        Elf64_Phdr *p = &f->ph[i];
        if (p->p_filesz) at(f, p->p_offset, p->p_filesz);
        if (p->p_type == PT_LOAD && p->p_filesz > p->p_memsz) fail("invalid load segment");
    }
    n = h->e_shnum * sizeof *f->sh;
    f->sh = allocate(n);
    memcpy(f->sh, at(f, h->e_shoff, n), n);
    for (unsigned i = 0; i < h->e_shnum; ++i) {
        Elf64_Shdr *s = &f->sh[i];
        if (s->sh_type != SHT_NOBITS) at(f, s->sh_offset, s->sh_size);
        name_of(f, s);
    }
}

static const char *section_type(unsigned type) {
    switch (type) {
    case SHT_NULL: return "NULL";
    case SHT_PROGBITS: return "PROGBITS";
    case SHT_SYMTAB: return "SYMTAB";
    case SHT_DYNSYM: return "DYNSYM";
    case SHT_STRTAB: return "STRTAB";
    case SHT_RELA: return "RELA";
    case SHT_REL: return "REL";
    case SHT_NOBITS: return "NOBITS";
    case SHT_INIT_ARRAY: return "INIT_ARRAY";
    case SHT_FINI_ARRAY: return "FINI_ARRAY";
    case SHT_NOTE: return "NOTE";
    case SHT_DYNAMIC: return "DYNAMIC";
    default: return "OTHER";
    }
}

static const char *segment_type(unsigned type) {
    switch (type) {
    case PT_LOAD: return "LOAD";
    case PT_TLS: return "TLS";
    case PT_NOTE: return "NOTE";
    case PT_DYNAMIC: return "DYNAMIC";
    case PT_INTERP: return "INTERP";
    case PT_PHDR: return "PHDR";
    case PT_GNU_STACK: return "GNU_STACK";
    case PT_GNU_RELRO: return "GNU_RELRO";
    default: return "OTHER";
    }
}

static void show_headers(struct image *f) {
    Elf64_Ehdr *h = &f->eh;
    if (header) {
        puts("ELF Header:\n  Class: ELF64\n  Data: little endian");
        printf("  Type: %s\n  Machine: x86-64\n  Entry point address: 0x%lx\n",
            h->e_type == ET_EXEC ? "EXEC" : h->e_type == ET_REL ? "REL" : "DYN", h->e_entry);
        printf("  Program headers: %u at 0x%lx\n  Section headers: %u at 0x%lx\n",
            h->e_phnum, h->e_phoff, h->e_shnum, h->e_shoff);
    }
    if (segments) {
        puts("Program Headers:\n  Type        Offset   VirtAddr         PhysAddr         FileSiz  MemSiz   Flg Align");
        for (unsigned i = 0; i < h->e_phnum; ++i) {
            Elf64_Phdr *p = &f->ph[i];
            printf("  %-11s %08lx %016lx %016lx %08lx %08lx %c%c%c %lx\n",
                segment_type(p->p_type), p->p_offset, p->p_vaddr, p->p_paddr,
                p->p_filesz, p->p_memsz, p->p_flags & PF_R ? 'R' : '-',
                p->p_flags & PF_W ? 'W' : '-', p->p_flags & PF_X ? 'E' : '-', p->p_align);
        }
    }
    if (sections) {
        puts("Section Headers:\n  [Nr] Name              Type         Address          Offset   Size     Flgs Lk Inf Al");
        for (unsigned i = 0; i < h->e_shnum; ++i) {
            Elf64_Shdr *s = &f->sh[i];
            printf("  [%2u] %-17s %-12s %016lx %08lx %08lx %c%c%c%c %u %u %lu\n",
                i, name_of(f, s), section_type(s->sh_type), s->sh_addr, s->sh_offset, s->sh_size,
                s->sh_flags & SHF_WRITE ? 'W' : '-', s->sh_flags & SHF_ALLOC ? 'A' : '-',
                s->sh_flags & SHF_EXECINSTR ? 'X' : '-', s->sh_flags & SHF_TLS ? 'T' : '-',
                s->sh_link, s->sh_info, s->sh_addralign);
        }
    }
}

static void show_size(struct image *f, const char *member) {
    size_t code = 0, data = 0, bss = 0, sum = 0;
    if (sections) printf("%s\nsection\tsize\taddr\n", member ? member : input);
    for (unsigned i = 1; i < f->eh.e_shnum; ++i) {
        Elf64_Shdr *s = &f->sh[i];
        if (sections) printf("%s\t%lu\t%lu\n", name_of(f, s), s->sh_size, s->sh_addr);
        if (!sections && !(s->sh_flags & SHF_ALLOC)) continue;
        if (s->sh_size > SIZE_MAX - sum) fail("size overflow");
        sum += s->sh_size;
        if (s->sh_type == SHT_NOBITS) bss += s->sh_size;
        else if (s->sh_flags & SHF_WRITE) data += s->sh_size;
        else code += s->sh_size;
    }
    if (sections) printf("Total\t%lu\n", sum);
    else {
        printf("%lu\t%lu\t%lu\t%lu\t%lx\t%s", code, data, bss, sum, sum, member ? member : input);
        if (member) printf(" (ex %s)", input);
        putchar('\n');
    }
}

struct entry {
    const char *name;
    size_t value, size;
    char kind;
};

static int compare_names(const void *ap, const void *bp) {
    const struct entry *a = ap, *b = bp;
    if (numeric) {
        int ua = a->kind == 'U' || a->kind == 'w' || a->kind == 'v';
        int ub = b->kind == 'U' || b->kind == 'w' || b->kind == 'v';
        if (ua != ub) return ub - ua;
        if (a->value != b->value) return a->value < b->value ? -1 : 1;
    }
    return strcmp(a->name, b->name);
}

static char kind(struct image *f, Elf64_Sym *sym) {
    unsigned bind = ELF64_ST_BIND(sym->st_info);
    unsigned idx = sym->st_shndx;
    char c;
    if (bind == STB_WEAK) {
        c = ELF64_ST_TYPE(sym->st_info) == STT_OBJECT ? 'V' : 'W';
        if (idx == SHN_UNDEF) c += 'a' - 'A';
        return c;
    }
    if (idx == SHN_UNDEF) return 'U';
    if (idx == SHN_ABS) c = 'A';
    else if (idx == SHN_COMMON) c = 'C';
    else {
        Elf64_Shdr *s = section(f, idx);
        if (s->sh_flags & SHF_EXECINSTR) c = 'T';
        else if (s->sh_type == SHT_NOBITS) c = 'B';
        else if (!(s->sh_flags & SHF_ALLOC)) c = 'N';
        else if (s->sh_flags & SHF_WRITE) c = 'D';
        else c = 'R';
    }
    return bind == STB_LOCAL ? c + ('a' - 'A') : c;
}

static size_t count_entries(Elf64_Shdr *s, size_t stride) {
    if (s->sh_entsize != stride || s->sh_size % stride) fail("bad ELF table stride");
    return s->sh_size / stride;
}

static const char *get_symbol(struct image *f, Elf64_Shdr *s, size_t i, Elf64_Sym *sym) {
    if ((s->sh_type != SHT_SYMTAB && s->sh_type != SHT_DYNSYM) ||
        i >= count_entries(s, sizeof *sym)) fail("bad symbol reference");
    memcpy(sym, f->data + s->sh_offset + i * sizeof *sym, sizeof *sym);
    if (sym->st_shndx < SHN_LORESERVE && sym->st_shndx >= f->eh.e_shnum)
        fail("invalid symbol section");
    if (ELF64_ST_TYPE(sym->st_info) == STT_SECTION && !sym->st_name)
        return name_of(f, section(f, sym->st_shndx));
    return string_at(f, s->sh_link, sym->st_name);
}

static void show_symbols(struct image *f, Elf64_Shdr *s, const char *member) {
    static const char *types[] = {"NOTYPE", "OBJECT", "FUNC", "SECTION", "FILE", "COMMON", "TLS"};
    static const char *bindings[] = {"LOCAL", "GLOBAL", "WEAK"};
    size_t n = count_entries(s, sizeof(Elf64_Sym)), used = 0;
    struct entry *list = NULL;
    if (action == NM) list = allocate(n * sizeof *list);
    else printf("Symbol table '%s' contains %lu entries:\n   Num: Value             Size Type    Bind   Ndx Name\n",
                name_of(f, s), n);
    for (size_t i = 0; i < n; ++i) {
        Elf64_Sym sym;
        const char *name = get_symbol(f, s, i, &sym);
        unsigned bind = ELF64_ST_BIND(sym.st_info), type = ELF64_ST_TYPE(sym.st_info);
        if (action != NM) {
            printf("%6lu: %016lx %5lu %-7s %-6s ", i, sym.st_value, sym.st_size,
                type <= STT_TLS ? types[type] : "OTHER", bind <= STB_WEAK ? bindings[bind] : "OTHER");
            if (sym.st_shndx == SHN_UNDEF) printf("UND");
            else if (sym.st_shndx == SHN_ABS) printf("ABS");
            else if (sym.st_shndx == SHN_COMMON) printf("COM");
            else printf("%3u", sym.st_shndx);
            printf(" %s\n", name);
            continue;
        }
        if (!*name || type == STT_SECTION || type == STT_FILE || (global && bind == STB_LOCAL) ||
            (defined && sym.st_shndx == SHN_UNDEF) || (undefined && sym.st_shndx != SHN_UNDEF))
            continue;
        struct entry *e = &list[used++];
        e->name = name;
        e->kind = kind(f, &sym);
        e->value = sym.st_shndx == SHN_COMMON ? sym.st_size : sym.st_value;
        e->size = sym.st_size;
    }
    if (action != NM) return;
    if (!nosort) qsort(list, used, sizeof *list, compare_names);
    for (size_t i = 0; i < used; ++i) {
        struct entry *e = &list[i];
        if (prefix) {
            printf("%s:", input);
            if (member) printf("%s:", member);
        }
        if (e->kind == 'U' || e->kind == 'w' || e->kind == 'v') printf("                ");
        else printf("%016lx", e->value);
        if (lengths && e->size) printf(" %016lx", e->size);
        printf(" %c %s\n", e->kind, e->name);
    }
    free(list);
}

static const char *relocation(unsigned type) {
    switch (type) {
    case R_X86_64_NONE: return "R_X86_64_NONE";
    case R_X86_64_64: return "R_X86_64_64";
    case R_X86_64_32: return "R_X86_64_32";
    case R_X86_64_32S: return "R_X86_64_32S";
    case R_X86_64_PC32: return "R_X86_64_PC32";
    case R_X86_64_PLT32: return "R_X86_64_PLT32";
    case R_X86_64_GOTPCREL: return "R_X86_64_GOTPCREL";
    case R_X86_64_TPOFF32: return "R_X86_64_TPOFF32";
    case R_X86_64_RELATIVE: return "R_X86_64_RELATIVE";
    default: return "OTHER";
    }
}

static void show_relocations(struct image *f, Elf64_Shdr *s) {
    size_t stride = s->sh_type == SHT_RELA ? sizeof(Elf64_Rela) : sizeof(Elf64_Rel);
    size_t n = count_entries(s, stride);
    printf("Relocation section '%s' contains %lu entries:\n", name_of(f, s), n);
    for (size_t i = 0; i < n; ++i) {
        Elf64_Rela r;
        Elf64_Sym sym;
        memcpy(&r, f->data + s->sh_offset + i * stride, stride);
        size_t index = ELF64_R_SYM(r.r_info);
        const char *name = index ? get_symbol(f, section(f, s->sh_link), index, &sym) : "";
        printf("%016lx %016lx %-18s %s", r.r_offset, r.r_info, relocation(ELF64_R_TYPE(r.r_info)), name);
        if (s->sh_type == SHT_RELA) printf(" %+ld", r.r_addend);
        putchar('\n');
    }
}

static void dump_hex(struct image *f, Elf64_Shdr *s) {
    if (!s->sh_size || s->sh_type == SHT_NOBITS) return;
    printf("Contents of section %s:\n", name_of(f, s));
    for (size_t i = 0; i < s->sh_size; ++i) {
        if (i % 16 == 0) printf(" %08lx", s->sh_addr + i);
        if (i % 4 == 0) putchar(' ');
        printf("%02x", f->data[s->sh_offset + i]);
        if (i % 16 == 15 || i + 1 == s->sh_size) putchar('\n');
    }
}

#ifdef HAVE_NDISASM
static void disassemble(struct image *f, Elf64_Shdr *s) {
    if (!s->sh_size || s->sh_type == SHT_NOBITS) return;
    printf("Disassembly of section %s:\n", name_of(f, s));
    for (size_t i = 0; i < s->sh_size;) {
        /* The decoder expects a full instruction window and reads ahead.
         * Limit prefix runs and reject instructions spanning the section end. */
        unsigned char bytes[2 * INSN_MAX];
        char text[1024];
        size_t window = s->sh_size - i;
        if (window > 15) window = 15;
        memset(bytes, 0, sizeof bytes);
        memcpy(bytes, f->data + s->sh_offset + i, window);
        int n = disasm(bytes, text, sizeof text, 64, (int32_t)(s->sh_addr + i), 0, 0);
        if (n <= 0 || (size_t)n > window) {
            snprintf(text, sizeof text, "db 0x%02x", bytes[0]);
            n = 1;
        }
        printf(" %016lx:", s->sh_addr + i);
        for (int j = 0; j < n; ++j) printf(" %02x", bytes[j]);
        printf("\t%s\n", text);
        i += n;
    }
}
#endif

static void inspect(unsigned char *data, size_t length, const char *member) {
    struct image f;
    parse(&f, data, length);
    if (member && action != SIZE && !prefix) printf("\n%s:\n", member);
    if (action == READELF || action == OBJDUMP) show_headers(&f);
    if (action == SIZE) show_size(&f, member);
    int found = 0;
    for (unsigned i = 1; i < f.eh.e_shnum; ++i) {
        Elf64_Shdr *s = &f.sh[i];
        if ((action == NM && s->sh_type == (dynamic ? SHT_DYNSYM : SHT_SYMTAB)) ||
            (symbols && (s->sh_type == SHT_SYMTAB || s->sh_type == SHT_DYNSYM)))
            show_symbols(&f, s, member);
        if (relocs && (s->sh_type == SHT_RELA || s->sh_type == SHT_REL))
            show_relocations(&f, s);
#ifdef HAVE_NDISASM
        if (decode && (s->sh_flags & SHF_EXECINSTR) && (!only || !strcmp(name_of(&f, s), only))) {
            disassemble(&f, s);
            found = 1;
        }
#endif
        if (contents && (!only || !strcmp(name_of(&f, s), only))) {
            dump_hex(&f, s);
            found = 1;
        }
    }
    if (only && !found) fail("section not found");
    free(f.ph);
    free(f.sh);
}

static size_t decimal(const char *s, size_t n) {
    size_t i = 0, value = 0;
    while (i < n && s[i] >= '0' && s[i] <= '9') {
        value = value * 10 + (s[i++] - '0');
        if (value > LIMIT) fail("archive field too large");
    }
    if (!i) fail("invalid archive number");
    while (i < n) if (s[i++] != ' ') fail("invalid archive field");
    return value;
}

static void archive(const unsigned char *bytes, size_t length) {
    const char *names = NULL;
    size_t strings = 0;
    for (size_t pos = 8; pos < length;) {
        const char *h = (const char *)bytes + pos;
        if (length - pos < 60 || memcmp(h + 58, "\140\n", 2)) fail("invalid archive header");
        size_t size = decimal(h + 48, 10);
        pos += 60;
        if (size + (size & 1) > length - pos) fail("truncated archive");
        unsigned char *body = (unsigned char *)bytes + pos;
        pos += size + (size & 1);
        if (!memcmp(h, "/ ", 2) || !memcmp(h, "/SYM64/ ", 8)) continue;
        if (!memcmp(h, "// ", 3)) {
            names = (const char *)body;
            strings = size;
            continue;
        }
        const char *start = h, *end;
        if (*h == '/') {
            size_t index = decimal(h + 1, 15);
            if (index >= strings) fail("bad archive name index");
            start = names + index;
            end = memchr(start, '\n', strings - index);
            if (!end || end <= start || *--end != '/') fail("unterminated archive name");
        } else {
            end = memchr(h, '/', 16);
            if (!end) fail("expected GNU archive member");
        }
        char member[512];
        size_t n = end - start;
        if (!n || n >= sizeof member) fail("unsupported archive member name");
        memcpy(member, start, n);
        member[n] = 0;
        inspect(body, size, member);
    }
}

/* Write to a sibling first so a failed write cannot truncate the executable. */
static void save(const unsigned char *data, size_t length, mode_t mode) {
    char tmp[512];
    int n = snprintf(tmp, sizeof tmp, "%s.XXXXXX", output);
    if (n < 0 || n >= (int)sizeof tmp) fail("output path too long");
    int fd = mkstemp(tmp);
    if (fd < 0) fail("cannot create temporary output");
    size_t pos = 0;
    while (pos < length) {
        size_t chunk = length - pos;
        ssize_t count = write(fd, data + pos, chunk < 65536 ? chunk : 65536);
        if (count <= 0) break;
        pos += count;
    }
    if (close(fd) || pos != length || chmod(tmp, mode & 0777) || rename(tmp, output)) {
        unlink(tmp);
        fail("cannot install output");
    }
}

/* Static executables need the ELF and program headers, the loadable segments
 * and any extra segment data (e.g. TLS). Preserve all offsets and alignment. */
static void strip_image(struct image *f, mode_t mode) {
    Elf64_Ehdr *h = &f->eh;
    if (h->e_type != ET_EXEC || !h->e_phnum || h->e_phoff < sizeof *h)
        fail("strip requires a static executable");
    size_t end = h->e_phoff + h->e_phnum * sizeof *f->ph;
    int load = 0;
    for (unsigned i = 0; i < h->e_phnum; ++i) {
        Elf64_Phdr *p = &f->ph[i];
        if (p->p_type == PT_DYNAMIC || p->p_type == PT_INTERP)
            fail("cannot strip a dynamic executable");
        if (p->p_type == PT_LOAD) load = 1;
        if (p->p_filesz && p->p_offset + p->p_filesz > end)
            end = p->p_offset + p->p_filesz;
    }
    if (!load) fail("missing load segment");
    h->e_shoff = 0;
    h->e_shnum = h->e_shstrndx = h->e_shentsize = 0;
    memcpy(f->data, h, sizeof *h);
    save(f->data, end, mode);
}

static size_t load_address(struct image *f, Elf64_Shdr *s) {
    for (unsigned i = 0; i < f->eh.e_phnum; ++i) {
        Elf64_Phdr *p = &f->ph[i];
        if (p->p_type != PT_LOAD || s->sh_offset < p->p_offset) continue;
        size_t off = s->sh_offset - p->p_offset;
        if (off <= p->p_filesz && s->sh_size <= p->p_filesz - off) {
            if (p->p_paddr > SIZE_MAX - off) fail("load address overflow");
            return p->p_paddr + off;
        }
    }
    return s->sh_addr;
}

struct piece {
    size_t start, length;
    unsigned char *bytes;
};

static int compare_pieces(const void *ap, const void *bp) {
    const struct piece *a = ap, *b = bp;
    return a->start == b->start ? 0 : a->start < b->start ? -1 : 1;
}

static void raw_image(struct image *f) {
    struct piece *pieces = allocate(f->eh.e_shnum * sizeof *pieces);
    size_t used = 0;
    for (unsigned i = 1; i < f->eh.e_shnum; ++i) {
        Elf64_Shdr *s = &f->sh[i];
        if (only && strcmp(only, name_of(f, s))) continue;
        if (s->sh_type == SHT_NOBITS || (!only && (!(s->sh_flags & SHF_ALLOC) || !s->sh_size)))
            continue;
        struct piece *p = &pieces[used++];
        p->start = load_address(f, s);
        p->length = s->sh_size;
        p->bytes = f->data + s->sh_offset;
    }
    if (!used) fail("no matching file-backed section");
    qsort(pieces, used, sizeof *pieces, compare_pieces);
    size_t base = pieces[0].start, length = 0;
    for (size_t i = 0; i < used; ++i) {
        struct piece *p = &pieces[i];
        if (p->start - base < length) fail("overlapping sections, select one with -j");
        if (p->start - base > LIMIT - p->length) fail("binary exceeds size limit");
        length = p->start - base + p->length;
    }
    unsigned char *data = allocate(length);
    memset(data, 0, length);
    for (size_t i = 0; i < used; ++i)
        memcpy(data + (pieces[i].start - base), pieces[i].bytes, pieces[i].length);
    save(data, length, 0644);
    free(data);
    free(pieces);
}

static void process(void) {
    struct stat src, dst;
    int fd = open(input, O_RDONLY);
    if (fd < 0 || fstat(fd, &src) || src.st_size < 0 || src.st_size > LIMIT)
        fail("cannot read file or exceeds size limit");
    size_t len = src.st_size;
    unsigned char *data = allocate(len);
    for (size_t pos = 0; pos < len;) {
        size_t chunk = len - pos;
        ssize_t count = read(fd, data + pos, chunk < 65536 ? chunk : 65536);
        if (count <= 0) fail("short read");
        pos += count;
    }
    close(fd);
    if (action == OBJCOPY || action == STRIP) {
        if (binary && (!strcmp(input, output) ||
            (!stat(output, &dst) && src.st_ino && src.st_ino == dst.st_ino && src.st_dev == dst.st_dev)))
            fail("binary output must differ from input");
        struct image f;
        parse(&f, data, len);
        if (binary) raw_image(&f);
        else if (strip_all || action == STRIP) strip_image(&f, src.st_mode);
        else save(data, len, src.st_mode);
        free(f.ph);
        free(f.sh);
    } else if (len >= 8 && !memcmp(data, "!<arch>\n", 8)) {
        archive(data, len);
    } else {
        inspect(data, len, NULL);
    }
    free(data);
}

static void usage(int status) {
    FILE *stream = status ? stderr : stdout;
    fputs("usage: [elftools] nm [-AgnpuSD] [--defined-only] FILE...\n"
          "       [elftools] size [-A|-B] FILE...\n"
          "       [elftools] readelf [-ahlSsrW] FILE...\n"
#ifdef HAVE_NDISASM
          "       [elftools] objdump [-dfphtrs] [-j SECTION] FILE...\n"
#else
          "       [elftools] objdump [-fphtrs] [-j SECTION] FILE...\n"
#endif
          "       [elftools] strip [-s] [-o OUTPUT] EXECUTABLE\n"
          "       [elftools] objcopy [-S | -O binary [-j SECTION]] INPUT OUTPUT\n"
          "       [elftools] objcopy --dump-section NAME=OUTPUT INPUT\n", stream);
    exit(status);
}

static void flag(char c) {
    if (action == NM) {
        if (c == 'g') global = 1;
        else if (c == 'u') undefined = 1;
        else if (c == 'n') numeric = 1;
        else if (c == 'p') nosort = 1;
        else if (c == 'A') prefix = 1;
        else if (c == 'S') lengths = 1;
        else if (c == 'D') dynamic = 1;
        else usage(2);
    } else if (action == SIZE && (c == 'A' || c == 'B')) sections = c == 'A';
    else if (action == READELF) {
        if (c == 'a') header = segments = sections = symbols = relocs = 1;
        else if (c == 'h') header = 1;
        else if (c == 'l') segments = 1;
        else if (c == 'S') sections = 1;
        else if (c == 's') symbols = 1;
        else if (c == 'r') relocs = 1;
        else if (c != 'W') usage(2);
    } else if (action == OBJDUMP) {
        if (c == 'f') header = 1;
#ifdef HAVE_NDISASM
        else if (c == 'd') decode = 1;
#endif
        else if (c == 'p') segments = 1;
        else if (c == 'h') sections = 1;
        else if (c == 't') symbols = 1;
        else if (c == 'r') relocs = 1;
        else if (c == 's') contents = 1;
        else usage(2);
    } else if ((action == STRIP && c == 's') || (action == OBJCOPY && c == 'S'))
        strip_all = 1;
    else usage(2);
}

int main(int argc, char **argv) {
    const char *name = strrchr(argv[0], '/');
    name = name ? name + 1 : argv[0];
    if (!strcmp(name, "elftools")) {
        if (argc < 2) usage(2);
        name = *++argv;
        --argc;
    }
    if (!strcmp(name, "--help")) usage(0);
    for (action = NM; action <= OBJCOPY; ++action)
        if (!strcmp(name, commands[action])) break;
    if (action > OBJCOPY) usage(2);
    int count = 0, options = 1;
    for (int i = 1; i < argc; ++i) {
        char *a = argv[i];
        if (!options || *a != '-' || !a[1]) argv[1 + count++] = a;
        else if (!strcmp(a, "--")) options = 0;
        else if (!strcmp(a, "--help")) usage(0);
        else if (!strcmp(a, "--version")) {
            printf("SrvrOS %s (elftools 1)\n", name);
            return 0;
        } else if (action == NM && !strcmp(a, "--defined-only")) defined = 1;
        else if (action == NM && !strcmp(a, "--undefined-only")) undefined = 1;
        else if (action == STRIP && !strcmp(a, "-o") && i + 1 < argc && !output)
            output = argv[++i];
        else if ((action == STRIP || action == OBJCOPY) && !strcmp(a, "--strip-all"))
            strip_all = 1;
        else if (action == OBJCOPY && !strcmp(a, "-O") && i + 1 < argc && !binary) {
            if (strcmp(argv[++i], "binary")) usage(2);
            binary = 1;
        } else if (action == OBJCOPY && !strcmp(a, "--dump-section") && i + 1 < argc && !binary && !only) {
            char *spec = argv[++i], *eq = strchr(spec, '=');
            if (!eq || eq == spec || !eq[1]) usage(2);
            *eq = 0;
            output = eq + 1;
            only = spec;
            binary = 1;
        } else if ((action == OBJDUMP || action == OBJCOPY) && !strcmp(a, "-j") && i + 1 < argc && !only)
            only = argv[++i];
        else for (++a; *a; ++a) flag(*a);
    }
    if (!count || (defined && undefined) || (numeric && nosort)) usage(2);
    if (action == STRIP) {
        if (count != 1) usage(2);
        if (!output) output = argv[1];
    }
    if (action == OBJCOPY) {
        if (count != (output ? 1 : 2) || (only && !binary) || (binary && strip_all)) usage(2);
        if (!output) output = argv[count--];
    }
    if (action == SIZE && !sections) puts("text\tdata\tbss\tdec\thex\tfilename");
    if (action == READELF && !(header || sections || segments || relocs || symbols)) header = 1;
    if (action == OBJDUMP && (!contents && !decode && (only || !(header || sections || segments || relocs || symbols))))
        usage(2);
    for (int i = 1; i <= count; ++i) {
        input = argv[i];
        if (count > 1 && action != SIZE && !prefix) printf("\n%s:\n", input);
        process();
    }
    return fflush(stdout) || ferror(stdout) ? 1 : 0;
}
