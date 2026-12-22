/* Internal to the bootstrap library sources. TinyCC targets x86-64 only.
 * Aligned volatile loads/stores implement the acquire/release operations used
 * here on x86 TSO. The compiler does no instruction reordering. */
#define _Alignas(n) __attribute__((aligned(n)))
#define _Alignof(t) __alignof__(t)
#define __atomic_load_n(p,o) (*(volatile __typeof__(*(p)) *)(p))
#define __atomic_store_n(p,x,o) (*(volatile __typeof__(*(p)) *)(p) = (x))
#define __atomic_compare_exchange_n(p,e,d,w,s,f) boot_cas(p,e,d)
#define __atomic_exchange_n(p,v,o) boot_exchange(p,v)
#define __atomic_add_fetch(p,v,o) boot_add_fetch(p,v)
#define __builtin_add_overflow boot_add_overflow
#define __builtin_clz boot_clz
#define __builtin_trap() __asm__ volatile("ud2")
#define __builtin_unreachable() do { for (;;) {} } while (0)
#define __builtin_nan(x) ((union { unsigned long bits; double value; }){0x7ff8000000000000UL}).value
int boot_cas(volatile void *, void *, unsigned);
unsigned boot_exchange(volatile void *, unsigned);
unsigned boot_add_fetch(volatile void *, unsigned);
int boot_add_overflow(long, long, long *);
int boot_clz(unsigned);
unsigned long boot_mul_add(unsigned long, unsigned long, unsigned long, unsigned long *);

/* One zero-initialized page below the thread pointer, allocated by the
 * native ELF loader for each thread. Keep the final array pointer-aligned. */
struct boot_tls_block {
    int error, resolver;
    volatile int dispatching, depth;
    unsigned long anchor;
    struct pthread_start_record *start;
    struct pthread_once_frame *frames;
    unsigned long keys[256];
};
struct boot_tls_block *boot_tls(void);
typedef char boot_tls_check[sizeof(struct boot_tls_block) <= 4096 ? 1 : -1];
#define __builtin_huge_val() ((union { unsigned long bits; double value; }){0x7ff0000000000000UL}).value
#define __builtin_signbit(x) ((union { double value; unsigned long bits; }){(x)}.bits >> 63)
