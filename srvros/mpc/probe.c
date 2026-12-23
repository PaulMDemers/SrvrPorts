#include <stdio.h>
#include <string.h>
#include <mpc.h>

int main(void) {
    mpc_t a, b;
    mpfr_t length;
    if (strcmp(mpc_get_version(), "1.3.1")) return 1;
    mpc_init2(a, 128);
    mpc_init2(b, 128);
    mpfr_init2(length, 128);
    if (mpc_set_si_si(a, 3, 4, MPC_RNDNN)) return 2;
    if (mpc_abs(length, a, MPFR_RNDN) || mpfr_cmp_ui(length, 5)) return 3;
    if (mpc_sqr(b, a, MPC_RNDNN) || mpc_cmp_si_si(b, -7, 24)) return 4;
    if (mpc_div(b, b, a, MPC_RNDNN) || mpc_cmp(a, b)) return 5;
    mpc_clear(b);
    mpc_clear(a);
    mpfr_clear(length);
    mpfr_free_cache();
    puts("MPC_SMOKE_OK");
    return 0;
}
