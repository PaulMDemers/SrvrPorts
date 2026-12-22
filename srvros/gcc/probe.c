/* SPDX-License-Identifier: MIT */
#include <stdio.h>

#ifdef EXTERNAL
extern int result(int, int);
#else
int result(int a, int b) { return a * b; }
#endif

int main(void) {
    if (result(6, 7) != 42) return 1;
    puts("GCC_NATIVE_42");
    return 0;
}
