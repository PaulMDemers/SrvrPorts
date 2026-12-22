#include <config.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include "srvros.h"

int nano_getopt(int argc, char *const argv[], const char *shorts,
                const struct option *opts, int *index)
{
    if (optind < argc && !strncmp(argv[optind], "--", 2) && argv[optind][2]) {
        const char *s = argv[optind++] + 2;
        for (int i = 0; opts[i].name; ++i)
            if (!strcmp(opts[i].name, s) && !opts[i].has_arg) {
                if (index) *index = i;
                return opts[i].val;
            }
        return '?';
    }
    return getopt(argc, argv, shorts);
}

char *nano_dirname(char *path)
{
    size_t n = strlen(path);
    while (n > 1 && path[n - 1] == '/') path[--n] = 0;
    char *sep = strrchr(path, '/');
    if (!sep) return ".";
    while (sep > path && sep[-1] == '/') --sep;
    if (sep == path) return "/";
    *sep = 0;
    return path;
}

char *nano_strcasestr(const char *text, const char *needle)
{
    size_t n = strlen(needle);
    if (!n) return (char *)text;
    for (; *text; ++text)
        if (!strncasecmp(text, needle, n)) return (char *)text;
    return NULL;
}

/* Every use of REG_STARTEND in tiny scans to the terminating NUL.
   Shift both overall and captured matches back to line-relative offsets. */
int nano_suffix_match(const regex_t *regex, const char *line, size_t n, regmatch_t *matches)
{
    regoff_t start = matches[0].rm_so;
    if (start < 0 || start > matches[0].rm_eo ||
        (size_t)matches[0].rm_eo != strlen(line))
        return REG_NOMATCH;
    int rc = regexec(regex, line + start, n, matches, start ? REG_NOTBOL : 0);
    if (!rc) {
        for (size_t i = 0; i < n; ++i) {
            if (matches[i].rm_so < 0) continue;
            matches[i].rm_so += start;
            matches[i].rm_eo += start;
        }
    }
    return rc;
}
