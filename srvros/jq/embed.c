/* Reproduce the numeric initializer that prepare.py emits for builtin.jq. */
#include <stdio.h>
int main(void)
{
    int byte;
    while ((byte = getchar()) != EOF)
        if (printf("0%03o,\n", (unsigned)byte) < 0) return 1;
    return ferror(stdin) || fflush(stdout) || ferror(stdout);
}
