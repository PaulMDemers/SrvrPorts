/* GCC's system.h drops the SDK putc macro. Keep its addressable form. */
#include <stdio.h>
#include <time.h>
#undef putc
static inline int putc(int ch, FILE *file) { return fputc(ch, file); }
extern "C" {
char *ctime(const time_t *);
char *asctime(const struct tm *);
}
