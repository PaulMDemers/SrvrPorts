char *asctime(const struct tm *t) {
    static char storage[32];
    static const char days[][4] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"};
    static const char months[][4] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun",
                                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
    if (!t || (unsigned)t->tm_wday >= 7 || (unsigned)t->tm_mon >= 12)
        return NULL;
    int n = snprintf(storage, sizeof storage, "%s %s %2d %02d:%02d:%02d %d\n",
                     days[t->tm_wday], months[t->tm_mon], t->tm_mday, t->tm_hour,
                     t->tm_min, t->tm_sec, t->tm_year + 1900);
    return n > 0 && n < (int)sizeof storage ? storage : NULL;
}

char *ctime(const time_t *t) { return asctime(localtime(t)); }
