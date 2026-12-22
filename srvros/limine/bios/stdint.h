#include <stddef.h>
#define UINT8_MAX 255
#define UINT16_MAX 65535
#define INT_MAX 2147483647
#define INT32_MAX INT_MAX
#define UINT32_MAX 4294967295U
#define UINT64_MAX 18446744073709551615ULL
#define UINTPTR_MAX UINT32_MAX
#define SIZE_MAX UINT32_MAX
#define __builtin_unreachable() do { for (;;) {} } while (0)
#define ULONG_MAX UINT32_MAX
#define __builtin_add_overflow(a,b,r) ((*(r)=(a)+(b))<(a))
#define __builtin_mul_overflow(a,b,r) ((*(r)=(a)*(b)), (b)!=0 && *(r)/(b)!=(a))
#define _Static_assert(c,m) extern int checked_condition[(c)?1:-1]
