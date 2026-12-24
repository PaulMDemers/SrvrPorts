/* Go's amd64 syscall sites can run on a small or movable goroutine stack.
 * Switch to the calling thread's SDK stack and preserve all registers
 * except the result and the two scratch registers of SYSCALL. */
.text
.global srvcall
.type srvcall,@function
srvcall:
    mov %rsp,%rcx
    mov %fs:sdk_stack@tpoff,%rsp
    sub $576,%rsp
    mov %rax,0(%rsp)
    mov %rdi,8(%rsp)
    mov %rsi,16(%rsp)
    mov %rdx,24(%rsp)
    mov %r10,32(%rsp)
    mov %r8,40(%rsp)
    mov %r9,48(%rsp)
    mov %rcx,56(%rsp)
    fxsave64 64(%rsp)
    mov %rsp,%rdi
    call srvdispatch
    fxrstor64 64(%rsp)
    mov 8(%rsp),%rdi
    mov 16(%rsp),%rsi
    mov 24(%rsp),%rdx
    mov 32(%rsp),%r10
    mov 40(%rsp),%r8
    mov 48(%rsp),%r9
    mov 56(%rsp),%rsp
    ret
.size srvcall, .-srvcall
.section .note.GNU-stack,"",@progbits
