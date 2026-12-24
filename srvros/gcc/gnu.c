#include <stdio.h>
#include "gnu.h"

int multiply(int a, int b) { return a * b; }

int main(void) {
    if (multiply(6, 7) != EXPECTED_RESULT) return 1;
    puts("GCC_GNU_C_OK");
    return 0;
}
