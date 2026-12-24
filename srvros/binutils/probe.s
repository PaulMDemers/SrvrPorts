.text
.globl srvr_square
.type srvr_square, @function
srvr_square:
    movl %edi, %eax
    imull %edi, %eax
    ret
.size srvr_square, .-srvr_square
