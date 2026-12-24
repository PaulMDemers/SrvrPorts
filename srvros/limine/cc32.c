/* Freestanding i386 object compiler, hosted on x86-64 SrvrOS. */
#include "libtcc.h"
#include <stdio.h>

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    TCCState *s = tcc_new();
    if (!s) return 1;
    tcc_set_options(s, "-nostdinc -nostdlib -DBIOS -DCOM_OUTPUT=1 -DE9_OUTPUT=1");
    int failed = tcc_add_include_path(s, ".") ||
                 tcc_add_include_path(s, "libc-compat") ||
                 tcc_set_output_type(s, TCC_OUTPUT_OBJ) ||
                 tcc_add_file(s, argv[1]) || tcc_output_file(s, argv[2]);
    tcc_delete(s);
    if (failed) fprintf(stderr, "cc32: failed to compile %s\n", argv[1]);
    return failed;
}
