#ifndef GMAKE_ALLOCA_H
#define GMAKE_ALLOCA_H
#ifdef __TINYC__
/* The SDK has no alloca. Call GNU Make's portable implementation.
   TinyCC reserves the literal function name alloca for a stack helper. */
#include <stddef.h>
#define alloca gmake_alloca
void *gmake_alloca(size_t);
#else
#define alloca __builtin_alloca
#endif
#endif
