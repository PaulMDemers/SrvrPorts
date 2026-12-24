#include <stddef.h>

// Nearest rank, converted to a zero-based index. The caller validates
// nonempty input and percentages from 1 to 100.
size_t nearest_rank(size_t count, unsigned percent) {
    return (count * percent - 1) / 100;
}
