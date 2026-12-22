; TinyCC 0.9.27's inline assembler lacks these instructions.
bits 64
section .text
global flush_line, hw_seed, hw_rand
flush_line:
    mov rax, rdi
    clflush [rax]
    ret

%macro entropy 1
    mov ecx, 10
.retry:
    %1 eax
    jc .done
    loop .retry
    xor eax, eax
.done:
    ret
%endmacro
hw_seed:
    entropy rdseed
hw_rand:
    entropy rdrand
