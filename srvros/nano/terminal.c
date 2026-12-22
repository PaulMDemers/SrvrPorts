/* ANSI terminal operations for nano's tiny build. All its windows span the
   terminal width. Nano owns input decoding, scrolling and line editing. */
#include <config.h>
#include <errno.h>
#include <poll.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
#include "curses.h"

struct WINDOW {
    int y, rows;
    int row, col;
    unsigned attr;
    int immediate;
};

struct cell { unsigned char byte, attr; };
static struct cell *screen, *previous;
static struct termios saved;
static bool active;
static int pushed = ERR;
static int cursor_row, cursor_col;
int LINES, COLS;
static struct WINDOW root;
WINDOW *stdscr = &root, *curscr = &root;

static struct cell *at(WINDOW *w, int row)
{
    return screen + (w->y + row) * COLS;
}

static void blank(struct cell *p, int count)
{
    while (count-- > 0)
        *p++ = (struct cell){ ' ', 0 };
}

WINDOW *initscr(void)
{
    struct winsize ws;
    if (!isatty(1) || tcgetattr(0, &saved) || ioctl(1, TIOCGWINSZ, &ws) ||
        ws.ws_row < 2 || ws.ws_col < 8 || ws.ws_row > 1024 || ws.ws_col > 2048) {
        fputs("nano: an interactive terminal (at least 8 x 2) is required\n", stderr);
        return NULL;
    }
    LINES = ws.ws_row;
    COLS = ws.ws_col;
    root.rows = LINES;
    screen = calloc(LINES * COLS, sizeof(*screen));
    previous = calloc(LINES * COLS, sizeof(*previous));
    if (!screen || !previous || atexit(endwin))
        return NULL;
    blank(screen, LINES * COLS);
    active = true;
    fputs("\033[?1049h\033[0m\033[2J", stdout);
    fflush(stdout);
    return stdscr;
}

void raw(void)
{
    struct termios settings = saved;
    cfmakeraw(&settings);
    if (tcsetattr(0, TCSANOW, &settings)) {
        perror("nano: tcsetattr");
        exit(1);
    }
}

bool isendwin(void) { return !active; }

void endwin(void)
{
    if (!active) return;
    active = false;
    tcsetattr(0, TCSANOW, &saved);
    fputs("\033[0m\033[?25h\033[?1049l", stdout);
    fflush(stdout);
    free(previous);
    free(screen);
}

WINDOW *newwin(int rows, int cols, int y, int x)
{
    WINDOW *w = calloc(1, sizeof(*w));
    if (!w || cols != COLS || x || rows <= 0 || y < 0 || y + rows > LINES)
        exit(1);
    w->y = y;
    w->rows = rows;
    return w;
}

void delwin(WINDOW *w) { free(w); }

void curs_set(int show)
{
    fputs(show ? "\033[?25h" : "\033[?25l", stdout);
    fflush(stdout);
}

void wmove(WINDOW *w, int y, int x)
{
    if (y >= 0 && y < w->rows && x >= 0 && x < COLS) {
        w->row = y;
        w->col = x;
    }
}

void wattron(WINDOW *w, int attr) { w->attr |= attr; }
void wattroff(WINDOW *w, int attr) { w->attr &= ~attr; }

void wclrtoeol(WINDOW *w)
{
    blank(at(w, w->row) + w->col, COLS - w->col);
}

void waddch(WINDOW *w, int c)
{
    if (w->col >= COLS) return;
    unsigned char b = c;
    if (b < ' ' || b == 127) b = '?';
    at(w, w->row)[w->col++] = (struct cell){ b, w->attr };
}

void waddnstr(WINDOW *w, const char *s, int n)
{
    while (*s && n-- && w->col < COLS)
        waddch(w, *s++);
}

void waddstr(WINDOW *w, const char *s) { waddnstr(w, s, -1); }

void mvwprintw(WINDOW *w, int y, int x, const char *fmt, ...)
{
    char buf[2049];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    mvwaddstr(w, y, x, buf);
}

void wscrl(WINDOW *w, int lines)
{
    int shift = lines < 0 ? -lines : lines;
    if (shift >= w->rows) {
        blank(at(w, 0), w->rows * COLS);
        return;
    }
    memmove(at(w, lines < 0 ? shift : 0), at(w, lines > 0 ? shift : 0),
            (w->rows - shift) * COLS * sizeof(*screen));
    blank(at(w, lines < 0 ? 0 : w->rows - shift), shift * COLS);
}

void wredrawln(WINDOW *w, int start, int count)
{
    if (start >= 0 && count > 0 && start + count <= w->rows)
        memset(previous + (w->y + start) * COLS, 0, count * COLS * sizeof(*previous));
}

void wnoutrefresh(WINDOW *w)
{
    cursor_row = w->y + w->row;
    cursor_col = w->col < COLS ? w->col : COLS - 1;
}

/* Write runs of changed cells with a common style, leaving the cursor in
   whichever window nano refreshed last. Avoid a syscall per character. */
void doupdate(void)
{
    char line[2048];
    int style = 0;
    for (int y = 0; y < LINES; ++y) {
        int i = y * COLS;
        int end = i + COLS;
        while (i < end) {
            if (screen[i].byte == previous[i].byte && screen[i].attr == previous[i].attr) {
                ++i;
                continue;
            }
            printf("\033[%d;%dH", y + 1, i % COLS + 1);
            if (style != screen[i].attr) {
                style = screen[i].attr;
                printf("\033[0%s%sm", style & A_BOLD ? ";1" : "", style & A_REVERSE ? ";7" : "");
            }
            int n = 0;
            do {
                line[n++] = screen[i].byte;
                previous[i] = screen[i];
                ++i;
            } while (i < end && screen[i].attr == style &&
                     (screen[i].byte != previous[i].byte || screen[i].attr != previous[i].attr));
            fwrite(line, 1, n, stdout);
        }
    }
    printf("\033[0m\033[%d;%dH", cursor_row + 1, cursor_col + 1);
    fflush(stdout);
}

void wrefresh(WINDOW *w)
{
    if (w == curscr) wredrawln(w, 0, LINES);
    else wnoutrefresh(w);
    doupdate();
}

void beep(void) { fputc('\a', stdout); fflush(stdout); }
void napms(int ms) { usleep(ms * 1000); }
void nodelay(WINDOW *w, int on) { w->immediate = on; }
void ungetch(int key) { pushed = key; }

int wgetch(WINDOW *w)
{
    if (pushed != ERR) {
        int key = pushed;
        pushed = ERR;
        return key;
    }
    if (w->immediate) {
        struct pollfd fd = { 0, POLLIN, 0 };
        if (poll(&fd, 1, 0) <= 0 || !(fd.revents & POLLIN)) return ERR;
    }
    unsigned char byte;
    ssize_t got;
    do {
        got = read(0, &byte, 1);
    } while (got < 0 && errno == EINTR);
    return got == 1 ? byte : ERR;
}
