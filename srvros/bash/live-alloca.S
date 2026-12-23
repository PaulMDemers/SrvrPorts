/* SPDX-License-Identifier: GPL-3.0-or-later
 * SrvrOS x86-64 SysV helper for this port. Move the caller's return address
 * below a 16-byte-rounded allocation. ret leaves rsp at the first byte. */
.text
.globl alloca
alloca:
    movq (%rsp), %r11
    leaq 15(%rdi), %rax
    andq $-16, %rax
    subq %rax, %rsp
    movq %r11, (%rsp)
    leaq 8(%rsp), %rax
    ret
.section .note.GNU-stack,"",@progbits
