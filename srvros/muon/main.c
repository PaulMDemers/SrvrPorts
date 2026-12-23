#include <stdio.h>
#include <string.h>

const char *message(void);

int main(int argc, char **argv)
{
    const char *text = message();
    puts(text);
    return argc != 2 || strcmp(text, argv[1]) != 0;
}
