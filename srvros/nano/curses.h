/* Only the full-width windows and operations used by nano tiny. */
#ifndef NANO_CURSES_H
#define NANO_CURSES_H
#include <stdio.h>
#include <stdbool.h>
#include <stdarg.h>
typedef struct WINDOW WINDOW;
typedef unsigned long chtype;
extern int LINES, COLS;
extern WINDOW *stdscr;
#define TRUE 1
#define FALSE 0
#define ERR (-1)
#define OK 0
#define A_REVERSE 1
#define A_BOLD 2
#define A_NORMAL 0
extern WINDOW *curscr;
enum { KEY_DOWN=258, KEY_UP, KEY_LEFT, KEY_RIGHT, KEY_HOME, KEY_BACKSPACE,
 KEY_F0, KEY_DC=339, KEY_IC, KEY_NPAGE, KEY_PPAGE, KEY_A1, KEY_A3, KEY_B2, KEY_C1,
 KEY_C3, KEY_BEG, KEY_BTAB, KEY_CANCEL, KEY_END, KEY_ENTER, KEY_SBEG, KEY_SCANCEL,
 KEY_SDC, KEY_SLEFT, KEY_SRIGHT, KEY_SSUSPEND, KEY_SUSPEND };
#define KEY_F(n) (KEY_F0 + (n))

WINDOW *initscr(void);
WINDOW *newwin(int rows, int cols, int y, int x);
void delwin(WINDOW *w);
void endwin(void);
bool isendwin(void);
void raw(void);
void curs_set(int show);
void beep(void);
void napms(int ms);
void nodelay(WINDOW *w, int on);
int wgetch(WINDOW *w);
void ungetch(int key);
void wmove(WINDOW *w, int y, int x);
void wclrtoeol(WINDOW *w);
void waddch(WINDOW *w, int c);
void waddstr(WINDOW *w, const char *s);
void waddnstr(WINDOW *w, const char *s, int n);
void mvwprintw(WINDOW *w, int y, int x, const char *fmt, ...);
void wattron(WINDOW *w, int attr);
void wattroff(WINDOW *w, int attr);
void wscrl(WINDOW *w, int lines);
void wnoutrefresh(WINDOW *w);
void wrefresh(WINDOW *w);
void wredrawln(WINDOW *w, int start, int count);
void doupdate(void);
#define mvwaddch(w,y,x,c) (wmove(w,y,x), waddch(w,c))
#define mvwaddstr(w,y,x,s) (wmove(w,y,x), waddstr(w,s))
#define mvwaddnstr(w,y,x,s,n) (wmove(w,y,x), waddnstr(w,s,n))

/* cfmakeraw covers nonl and noecho. Nano decodes its own escape sequences
   and explicitly requests every scroll. Output is never deferred for input. */
#define nonl() ((void)0)
#define noecho() ((void)0)
#define keypad(w,on) ((void)0)
#define typeahead(fd) ((void)0)
#define scrollok(w,on) ((void)0)
#endif
