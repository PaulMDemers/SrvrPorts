#include <stdio.h>
#if __GNUC__ != 14 || __GNUC_MINOR__ != 4 || __STDC_VERSION__ < 201710L
#error GCC 14.4 in C17 mode is required
#endif
static int square(int x) { return x * x; }
int main(void) {
    volatile int x = 6;
    int y = _Generic(x, int: square)(x) + x;
    if (y != 42) return 1;
    puts("GCC14_C_42");
    return 0;
}
