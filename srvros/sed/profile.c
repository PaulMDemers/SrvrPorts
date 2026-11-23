/* Bounded command-line and input handling for the upstream GNU sed engine. */
#include "sed.h"
#include "exitfail.h"
#include "progname.h"
#include "profile.h"

#include <errno.h>
#include <fcntl.h>
#include <locale.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define SCRIPT_LIMIT 1024u
#define INPUT_LIMIT (256u * 1024u)
#define RECORD_LIMIT 8192u
#define LINE_LIMIT 65536u

/* GNU's compiler and executor share these settings with the CLI. */
int extended_regexp_flags;
char buffer_delimiter = '\n';
bool unbuffered;
bool no_default_output;
bool separate_files;
bool follow_symlinks;
bool sandbox = true;
bool debug;
char *in_place_extension;
char const *read_mode = "r";
char const *write_mode = "w";
enum posixicity_types posixicity = POSIXLY_EXTENDED;
intmax_t lcmd_out_line_len = 70;
struct localeinfo localeinfo;

static void usage_error(const char *reason) {
    fprintf(stderr, "gsed: %s (see --help)\n", reason);
    exit(EXIT_BAD_USAGE);
}

static void open_error(const char *name, int status) {
    fprintf(stderr, "gsed: %s: %s\n", name, strerror(errno));
    exit(status);
}

static int open_regular(const char *path, int status) {
    int fd = open(path, O_RDONLY | O_NONBLOCK);
    gsed_poll();
    if (fd < 0) open_error(path, status);
    struct stat st;
    if (fstat(fd, &st)) open_error(path, status);
    if (!S_ISREG(st.st_mode)) {
        fprintf(stderr, "gsed: %s: expected a regular file\n", path);
        exit(status);
    }
    return fd;
}

static ssize_t checked_read(int fd, void *buffer, size_t length, const char *label) {
    for (;;) {
        ssize_t count = read(fd, buffer, length);
        gsed_poll();
        if (count >= 0) return count;
        if (errno != EINTR) panic("%s: %s", label, strerror(errno));
    }
}

static void checked_close(int fd) {
    int result = close(fd);
    gsed_poll();
    if (result) panic("close: %s", strerror(errno));
}

static struct vector *append_script(struct vector *program, char *text,
                                    size_t length, size_t *used) {
    size_t separator = program != NULL;
    if (length > SCRIPT_LIMIT || *used + separator + length > SCRIPT_LIMIT)
        usage_error("script exceeds 1024 bytes");
    *used += separator + length;
    return compile_string(program, text, length);
}

static size_t read_script(const char *path, char script[SCRIPT_LIMIT + 1]) {
    if (!strcmp(path, "-")) usage_error("-f requires a regular script file");
    int fd = open_regular(path, EXIT_PANIC);
    size_t used = 0;
    while (used <= SCRIPT_LIMIT) {
        ssize_t count = checked_read(fd, script + used, SCRIPT_LIMIT + 1 - used, path);
        if (!count) break;
        if (memchr(script + used, '\0', (size_t)count))
            usage_error("NUL byte in script");
        used += (size_t)count;
    }
    checked_close(fd);
    return used;
}

static void snapshot_input(const char *path) {
    int input = STDIN_FILENO;
    int owned_input = path && strcmp(path, "-");
    if (owned_input) input = open_regular(path, EXIT_BAD_INPUT);
    else if (fcntl(input, F_GETFD) < 0) open_error("standard input", EXIT_BAD_INPUT);

    FILE *snapshot = tmpfile();
    gsed_poll();
    if (!snapshot) panic("temporary snapshot: %s", strerror(errno));
    size_t line = 0, records = 0, total = 0;
    unsigned char buffer[4096];
    for (;;) {
        size_t want = INPUT_LIMIT + 1 - total;
        if (want > sizeof buffer) want = sizeof buffer;
        ssize_t count = checked_read(input, buffer, want, "input");
        if (!count) break;
        total += (size_t)count;
        if (total > INPUT_LIMIT) panic("input exceeds 262144 bytes");
        for (ssize_t offset = 0; offset < count; ++offset) {
            if (!buffer[offset]) panic("NUL byte in input");
            if (!line && ++records > RECORD_LIMIT) panic("input exceeds 8192 records");
            if (++line > LINE_LIMIT) panic("input line exceeds 65536 bytes");
            if (buffer[offset] == '\n') line = 0;
        }
        if (fwrite(buffer, 1, (size_t)count, snapshot) != (size_t)count)
            panic("temporary snapshot: %s", strerror(errno));
        gsed_poll();
    }
    if (owned_input) checked_close(input);
    if (fflush(snapshot) || fseek(snapshot, 0, SEEK_SET))
        panic("temporary snapshot: %s", strerror(errno));
    /* Duplicate first, so a file-only invocation with closed stdin can use
       descriptor zero for the temporary stream without keeping that stream. */
    int fd = dup(fileno(snapshot));
    if (fd < 0 || fclose(snapshot))
        panic("temporary snapshot: %s", strerror(errno));
    if (fd != STDIN_FILENO) {
        if (dup2(fd, STDIN_FILENO) < 0)
            panic("temporary snapshot: %s", strerror(errno));
        checked_close(fd);
    }
}

int main(int argc, char **argv) {
    gsed_runtime_init();
    set_program_name("gsed");
    exit_failure = EXIT_PANIC;
    if (!setlocale(LC_ALL, "C")) panic("C locale unavailable");
    initialize_mbcs();
    init_localeinfo(&localeinfo);

    if (argc == 2 && !strcmp(argv[1], "--help")) {
        static const char help[] =
            "Usage: gsed [-En] [-e SCRIPT] [-f SCRIPT_FILE] [--] [SCRIPT] [FILE]\n"
            "Bounded GNU sed 4.10 for C-locale text. Commands: addressed p, d, s.\n"
            "One regular input or finite stdin. Output goes to stdout.\n";
        gsed_write_stdout(help, sizeof help - 1);
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--version")) {
        static const char version[] = "gsed (GNU sed) 4.10, SrvrOS bounded profile\n";
        gsed_write_stdout(version, sizeof version - 1);
        return 0;
    }

    struct vector *program = NULL;
    char file_script[SCRIPT_LIMIT + 1];
    int have_file_script = 0;
    int end_options = 0;
    size_t script_used = 0;
    int argument = 1;
    while (argument < argc && argv[argument][0] == '-' && argv[argument][1]) {
        char *option = argv[argument++] + 1;
        if (!strcmp(option, "-")) {
            end_options = 1;
            break;
        }
        while (*option) {
            int flag = *option++;
            if (flag == 'E') extended_regexp_flags = REG_EXTENDED;
            else if (flag == 'n') no_default_output = true;
            else if (flag == 'e' || flag == 'f') {
                char *value;
                if (*option) value = option;
                else if (argument < argc) value = argv[argument++];
                else usage_error("missing option argument");
                if (flag == 'f') {
                    if (have_file_script) usage_error("only one -f is supported");
                    have_file_script = 1;
                    size_t length = read_script(value, file_script);
                    program = append_script(program, file_script, length, &script_used);
                } else {
                    program = append_script(program, value, strlen(value), &script_used);
                }
                break;
            } else usage_error("unsupported option");
        }
    }
    if (!program) {
        if (argument == argc) usage_error("missing script");
        char *script = argv[argument++];
        program = append_script(program, script, strlen(script), &script_used);
    }
    if (argc - argument > 1) usage_error("only one input is supported");
    const char *path = argument < argc ? argv[argument] : NULL;
    if (!end_options && path && path[0] == '-' && path[1])
        usage_error("options must precede the script and input");
    check_final_program(program);
    snapshot_input(path);

    char *inputs[] = {NULL};
    int status = process_files(program, inputs);
    finish_program(program);
    gsed_heap_report();
    ck_fclose(NULL);
    return status;
}
