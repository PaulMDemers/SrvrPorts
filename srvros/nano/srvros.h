#include <regex.h>

/* Nano tiny only uses exact long options without arguments. */
struct option { const char *name; int has_arg; int *flag; int val; };
int nano_getopt(int argc, char *const argv[], const char *shorts,
                const struct option *opts, int *index);
char *nano_dirname(char *path);
char *nano_strcasestr(const char *text, const char *needle);
int nano_suffix_match(const regex_t *regex, const char *line, size_t n, regmatch_t *matches);
