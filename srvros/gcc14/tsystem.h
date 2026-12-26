#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <sched.h>
#define gcc_assert(c) ((c) ? (void)0 : abort())
#define gcc_unreachable() abort()
#define DWARF_REG_TO_UNWIND_COLUMN(r) (r)
#define alloca __builtin_alloca
#define ATTRIBUTE_UNUSED __attribute__((unused))
