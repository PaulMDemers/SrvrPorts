%{
#include <stdio.h>
static const char *text = "6*7";
static int yylex(void)
{
    int ch = *text++;
    if (ch < '0' || ch > '9') return ch;
    return '0';
}
static void yyerror(const char *msg) { puts(msg); }
%}
%%
product: '0' '*' '0' { puts("BISON_SMOKE_OK"); } ;
%%
int main(void) { return yyparse(); }
