/* The SDK's small break ends at the user stack. Give the development
 * allocator one contiguous, demand-paged arena for the GNU tools.
 * Only the allocator in this translation unit uses this private break. */
#include <stddef.h>
#include <stdint.h>
#include <sys/mman.h>
#include <unistd.h>

static void *tool_break(intptr_t increment)
{
    static unsigned char *base;
    static size_t used;
    const size_t capacity = 1024u * 1024 * 1024;
    if (increment < 0 || (size_t)increment > capacity - used)
        return (void *)-1;
    if (!base) {
        void *p = mmap(NULL, capacity, PROT_READ | PROT_WRITE,
                       MAP_ANONYMOUS | MAP_PRIVATE, -1, 0);
        if (p == MAP_FAILED) return (void *)-1;
        base = p;
    }
    unsigned char *previous = base + used;
    used += increment;
    return previous;
}

#define sbrk tool_break
#define SRVROS_DEVKIT_HEAP
#include "posix_alloc.c"
