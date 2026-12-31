/* The GCC-built live CRT has no TinyCC bootstrap helpers. Share the
   port builder's private atomics with its developer heap. */
#define boot_cas port_heap_cas
#define boot_exchange port_heap_exchange
#define boot_add_overflow port_add_overflow
#include "../tinycc/bootstrap/compat.h"
#include "posix_stdio.c"

int port_add_overflow(long a, long b, long *result)
{
    if ((b > 0 && a > LONG_MAX - b) || (b < 0 && a < LONG_MIN - b))
        return 1;
    *result = a + b;
    return 0;
}
