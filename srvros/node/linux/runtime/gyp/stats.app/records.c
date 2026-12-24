#include "feed.h"
#include <string.h>

#if !FEED_RECORDS
#error missing feed configuration
#endif

size_t count_records(const unsigned char* data, size_t length) {
    size_t records = 0;
    while (length) {
        const unsigned char* end = memchr(data, '\n', length);
        if (!end) return records + 1;
        records++;
        length -= (size_t)(end - data) + 1;
        data = end + 1;
    }
    return records;
}
