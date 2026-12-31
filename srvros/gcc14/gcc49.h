/* GCC 4.9 predates checked arithmetic builtins. The two fseek callers
   add signed long offsets and need to reject overflow before seeking. */
static inline int checked_offset(long a, long b, long *result)
{
    if ((b > 0 && a > __LONG_MAX__ - b) ||
        (b < 0 && a < -__LONG_MAX__ - 1 - b))
        return 1;
    *result = a + b;
    return 0;
}
#define __builtin_add_overflow checked_offset

/* SrvrOS x86-64 stores the thread pointer at FS:0. This target builtin
   is unavailable in the GCC 4.9 x86 backend. */
static inline void *srvros_thread_pointer(void)
{
    void *pointer;
    __asm__("movq %%fs:0, %0" : "=r"(pointer));
    return pointer;
}
#define __builtin_thread_pointer srvros_thread_pointer
