/* SPDX-License-Identifier: MIT
 * Compiled-in defaults for the live x86-64 linker. Users may still
 * provide an explicit -T script, as the SrvrOS GCC driver does. */
{
#define SRV_FORMAT "OUTPUT_FORMAT(elf64-x86-64) OUTPUT_ARCH(i386:x86-64) SEARCH_DIR(/out/local/lib) "
#define SRV_DATA ".data : { *(.data .data.*) } .bss : { *(.bss .bss.*) *(COMMON) } "
#define SRV_DISCARD "/DISCARD/ : { *(.note.GNU-stack) } "
  *isfile = 0;
  if (link_info.relocatable)
    return SRV_FORMAT "SECTIONS { .text 0 : { *(.text) } .data 0 : { *(.data) } .bss 0 : { *(.bss) } }";
  if (link_info.shared)
    return SRV_FORMAT "SECTIONS { . = SIZEOF_HEADERS; "
      ".hash : { *(.hash) } .gnu.hash : { *(.gnu.hash) } "
      ".dynsym : { *(.dynsym) } .dynstr : { *(.dynstr) } "
      ".rela.dyn : { *(.rela.dyn) *(.rela.data*) *(.rela.got*) } "
      ".rela.plt : { *(.rela.plt) *(.rela.iplt) } "
      ".text : { *(.text .text.*) } .rodata : { *(.rodata .rodata.*) } "
      ". = ALIGN(CONSTANT(MAXPAGESIZE)); "
      ".dynamic : { *(.dynamic) } .got : { *(.got .got.*) } "
      SRV_DATA SRV_DISCARD "}";
  return SRV_FORMAT "ENTRY(_start) PHDRS { text PT_LOAD FLAGS(5); ro PT_LOAD FLAGS(4); "
      "data PT_LOAD FLAGS(6); tls PT_TLS FLAGS(4); } "
      "SECTIONS { . = 0x1000000; .text : ALIGN(4096) { *(.text*) } :text "
      ".rodata : ALIGN(4096) { *(.rodata*) BYTE(0) } :ro "
      ".data : ALIGN(4096) { *(.data*) BYTE(0) } :data "
      ".init_array : ALIGN(16) { PROVIDE(__init_array_start = .); "
      "KEEP(*(SORT_BY_INIT_PRIORITY(.init_array.*))) KEEP(*(.init_array)) "
      "PROVIDE(__init_array_end = .); } :data "
      ".fini_array : ALIGN(16) { PROVIDE(__fini_array_start = .); "
      "KEEP(*(SORT_BY_INIT_PRIORITY(.fini_array.*))) KEEP(*(.fini_array)) "
      "PROVIDE(__fini_array_end = .); } :data "
      ".got : ALIGN(8) { *(.got .got.* .igot .igot.*) } :data "
      ".tdata : ALIGN(16) { *(.tdata*) } :data :tls "
      ".tbss : ALIGN(16) { *(.tbss*) } :data :tls "
      ".bss : ALIGN(4096) { *(COMMON) *(.bss*) } :data " SRV_DISCARD "}";
#undef SRV_FORMAT
#undef SRV_DATA
#undef SRV_DISCARD
}
