/* SPDX-License-Identifier: MIT
 * Minimal allocation ABI for a single no-exceptions C++03 translation unit.
 * The compiler uses the Itanium C++ ABI's x86-64 new/delete entry points.
 */
#include <stdlib.h>
#include <stdio.h>

void *_Znwm(size_t size) {
    void *p = malloc(size ? size : 1);
    if (!p) abort();
    return p;
}
void *_Znam(size_t size) { return _Znwm(size); }
void _ZdlPv(void *p) { free(p); }
void _ZdaPv(void *p) { free(p); }

void _ZSt17__throw_bad_allocv(void) {
    fputs("C++ allocation failure\n", stderr);
    abort();
}
void _ZSt20__throw_length_errorPKc(const char *reason) {
    fprintf(stderr, "C++ length error: %s\n", reason);
    abort();
}
void _ZSt20__throw_out_of_rangePKc(const char *reason) {
    fprintf(stderr, "C++ range error: %s\n", reason);
    abort();
}
