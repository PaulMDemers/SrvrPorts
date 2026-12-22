%{
#include <stdio.h>
int yylex(void);
void yyerror(const char *s) { fprintf(stderr, "%s\n", s); }
%}
%token NUMBER
%%
product: NUMBER '*' NUMBER { printf("PRODUCT=%d\n", $1 * $3); } ;
%%
int main(void) { return yyparse(); }
