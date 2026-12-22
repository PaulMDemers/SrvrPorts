#ifndef SRVROS_TCC_STDINT_H
#define SRVROS_TCC_STDINT_H
/* TinyCC defines the fixed-width types in stddef.h on LP64. */
#include <stddef.h>
#define INT8_MAX 127
#define INT16_MAX 32767
#define INT32_MAX 2147483647
#define INT64_MAX 9223372036854775807L
#define INT8_MIN (-INT8_MAX-1)
#define INT16_MIN (-INT16_MAX-1)
#define INT32_MIN (-INT32_MAX-1)
#define INT64_MIN (-INT64_MAX-1)
#define UINT8_MAX 255
#define UINT16_MAX 65535
#define UINT32_MAX 4294967295U
#define UINT64_MAX 18446744073709551615UL
#define SIZE_MAX UINT64_MAX
#define INTPTR_MAX INT64_MAX
#define INTPTR_MIN INT64_MIN
#define UINTPTR_MAX UINT64_MAX
#define INT32_C(x) x
#define INT64_C(x) x##L
#define UINT32_C(x) x##U
#define UINT64_C(x) x##UL
typedef int64_t intmax_t;
typedef uint64_t uintmax_t;
#endif

#ifndef _Static_assert
#define __srv_assert_name_(n) srv_static_assert_##n
#define __srv_assert_name(n) __srv_assert_name_(n)
#define _Static_assert(c,msg) typedef char __srv_assert_name(__COUNTER__)[(c) ? 1 : -1]
#endif
#define ULONG_MAX UINT64_MAX
#define INT_MAX INT32_MAX
#define __builtin_unreachable() do { for (;;) {} } while (0)
#define __builtin_add_overflow(a,b,r) ((*(r)=(a)+(b))<(a))
#define __builtin_mul_overflow(a,b,r) ((*(r)=(a)*(b)), (b)!=0 && *(r)/(b)!=(a))
