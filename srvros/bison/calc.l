%option noyywrap noinput nounput
%{
#include "calc.h"
%}
%%
[0-9]+  { yylval = atoi(yytext); return NUMBER; }
[ \t\n]+ ;
.       { return yytext[0]; }
%%
