/* x86-64 SrvrOS uses the SysV integer argument registers for int 0x80.
 * Discard the leading syscall number from the argument list. */
.text
.global srv_syscall0
.global srv_syscall1
.global srv_syscall2
.global srv_syscall3
.global srv_syscall4
.global srv_syscall5
.global srv_syscall6
srv_syscall0:
srv_syscall1:
srv_syscall2:
srv_syscall3:
srv_syscall4:
srv_syscall5:
srv_syscall6:
    mov %rdi,%rax
    mov %rsi,%rdi
    mov %rdx,%rsi
    mov %rcx,%rdx
    mov %r8,%rcx
    mov %r9,%r8
    mov 8(%rsp),%r9
    int $0x80
    ret

.global boot_tls
boot_tls:
    mov %fs:0,%rax
    sub $4096,%rax
    ret

/* Scalar builtins used by the C runtime. */
.global boot_cas
boot_cas:
    mov (%rsi),%eax
    lock cmpxchgl %edx,(%rdi)
    je 1f
    mov %eax,(%rsi)
    xor %eax,%eax
    ret
1:
    mov $1,%eax
    ret

.global boot_exchange
boot_exchange:
    mov %esi,%eax
    xchgl %eax,(%rdi)
    ret

.global boot_add_fetch
boot_add_fetch:
    mov %esi,%eax
    lock xaddl %eax,(%rdi)
    add %esi,%eax
    ret

.global boot_add_overflow
boot_add_overflow:
    xor %eax,%eax
    add %rdi,%rsi
    seto %al
    mov %rsi,(%rdx)
    ret

.global boot_clz
boot_clz:
    bsr %edi,%eax
    xor $31,%eax
    ret

.global boot_mul_add
boot_mul_add:
    mov %rdi,%rax
    mov %rdx,%r8
    mulq %rsi
    add %r8,%rax
    adc $0,%rdx
    mov %rax,(%rcx)
    mov %rdx,%rax
    ret

.section .tbss,"awT",@nobits
.align 16
.space 4096
