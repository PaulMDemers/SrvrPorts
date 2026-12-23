/* The guest shell cannot pass the full .def list on one command line.
 * Call Bash's release generator in process with stage.py's arguments. */
#define main generate_builtins
#include "builtins/mkbuiltins.c"
#undef main

int main(void) {
    static char *args[] = {
        "./mkbuiltins", "-externfile", "builtext.h", "-structfile", "builtins.c",
        "alias.def", "bind.def", "break.def", "builtin.def", "caller.def",
        "cd.def", "colon.def", "command.def", "declare.def", "echo.def",
        "enable.def", "eval.def", "getopts.def", "exec.def", "exit.def",
        "fc.def", "fg_bg.def", "hash.def", "help.def", "history.def",
        "jobs.def", "kill.def", "let.def", "read.def", "return.def",
        "set.def", "setattr.def", "shift.def", "source.def", "suspend.def",
        "test.def", "times.def", "trap.def", "type.def", "ulimit.def",
        "umask.def", "wait.def", "reserved.def", "pushd.def", "shopt.def",
        "printf.def", "complete.def", "mapfile.def",
        NULL
    };
    return generate_builtins(sizeof(args) / sizeof(args[0]) - 1, args);
}
