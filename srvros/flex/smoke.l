%option noyywrap noinput nounput
%%
[0-9]+   { printf("FLEX_SMOKE_%s\n", yytext); }
.        { return 1; }
%%
int main(void) { yy_scan_string("42"); return yylex(); }
