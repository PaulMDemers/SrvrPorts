bits 64
section .text
global _start, efi_call
extern uefi_entry
_start:
    cld
    mov rdi, rcx
    mov rsi, rdx
    and rsp, -16
    call uefi_entry
    ud2

; SysV (fn, argc, a1..a4, stack...) -> Microsoft x64 (a1..a4, stack...).
; Both ABIs put subsequent arguments in 8-byte slots. Reserve shadow
; space and up to six more arguments (the PXE Mtftp call uses ten).
efi_call:
    push rbp
    mov rbp, rsp
    and rsp, -16
    sub rsp, 80
    xchg rcx, rdx
    cmp esi, 10
    ja .bad
    sub esi, 4
    jle .invoke
.copy:
    mov rax, [rbp+rsi*8+8]
    mov [rsp+rsi*8+24], rax
    dec esi
    jnz .copy
.invoke:
    call rdi
    leave
    ret
.bad:
    ud2
