// Expose the runtime linked into the static Node executable to SDK DSOs.
#include <srvros/dl.h>
#include <node_api.h>
#include <math.h>
#include <sqlite3.h>
#include <stdio.h>
#include <string.h>

// libc++'s hash-table growth helper and integer to_string entry point.
// Only their addresses are taken here. The C++ caller supplies the ABI.
extern void _ZNSt3__112__next_primeEm(void);
extern void _ZNSt3__19to_stringEi(void);

void *srvros_dl_export(const char *name) {
    #define EXPORT(fn) if (!strcmp(name, #fn)) return (void *)&fn;
    #include "napi_exports.inc"
    #include "sqlite/exports.inc"
    EXPORT(_ZNSt3__112__next_primeEm)
    EXPORT(_ZNSt3__19to_stringEi)
    EXPORT(ceilf)
    EXPORT(log2)
    EXPORT(remove)
    #undef EXPORT
    return 0;
}
