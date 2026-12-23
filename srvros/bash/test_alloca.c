/* Call the actual live port helper even with GCC's alloca builtin enabled. */
#include <stdint.h>

#ifdef __TINYC__
void *alloca(unsigned long);
#define reserve alloca
#else
void *reserve(unsigned long) __asm__("alloca");
#endif

int main(void) {
    volatile unsigned char *first = reserve(17);
    for (int i = 0; i < 17; ++i) first[i] = (unsigned char)(i + 1);
    volatile unsigned char *second = reserve(260);
    if (((uintptr_t)first | (uintptr_t)second) & 15) return 1;
    if ((uintptr_t)second + 260 > (uintptr_t)first) return 2;
    for (int i = 0; i < 260; ++i) second[i] = (unsigned char)i;
    for (int i = 0; i < 17; ++i) if (first[i] != i + 1) return 3;
    return second[259] != 3;
}
