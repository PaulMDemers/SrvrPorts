/* Partial link for TinyCC. Keep relocations, including local-exec TLS. */
SECTIONS {
    .text : { *(.text .text.*) }
    .rodata : { *(.rodata .rodata.*) }
    .data : { *(.data .data.*) }
    .bss : { *(.bss .bss.* COMMON) }
    .tbss : { *(.tbss .tbss.*) }
    .tdata : { *(.tdata .tdata.*) }
    ASSERT(SIZEOF(.tdata) == 0, "TinyCC SDK requires zero-initialized TLS")
    /DISCARD/ : { *(.debug* .comment .eh_frame .llvm_addrsig .note.GNU-stack) }
}
