.text
.globl main
main:
    xorl %eax, %eax
    .align 16
    nop
    .balign 8
    nop
    .p2align 4
    ret
    .align 8, 0xcc
    .skip 1
    .space 2
.data
    .byte 42
    .align 8
    .byte 43
