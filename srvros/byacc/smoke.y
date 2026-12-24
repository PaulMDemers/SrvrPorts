%{
#include <stdio.h>
static const char *input = "ab";
static int yylex(void) { return *input++; }
static void yyerror(const char *message) { puts(message); }
%}
%%
start: 'a' 'b' { puts("BYACC_LIVE_OK"); } ;
%%
int main(void) { return yyparse(); }
