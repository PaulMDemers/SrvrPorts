#include <config.h>
#include <errno.h>

#ifdef __srvros__
const char *gmake_ctime(const time_t *when)
{
    static char text[64];
    struct tm date;
    if (localtime_r(when, &date) &&
        strftime(text, sizeof(text), "%a %b %d %H:%M:%S %Y\n", &date))
        return text;
    return "unknown\n";
}

int getloadavg(double values[], int count)
{
    (void)values;
    (void)count;
    errno = ENOSYS;
    return -1;
}
#endif
