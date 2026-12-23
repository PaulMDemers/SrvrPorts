#include <stdio.h>
#include <string.h>
#include <mpfr.h>

int main(void) {
    mpfr_t x, y;
    mpz_t n;
    char buf[48];
    if (strcmp(mpfr_get_version(), "4.2.2")) return 1;
    mpfr_init2(x, 128);
    mpfr_init2(y, 128);
    mpz_init_set_ui(n, 1764);
    mpfr_set_z(x, n, MPFR_RNDN);
    if (mpfr_sqrt(y, x, MPFR_RNDN) || mpfr_cmp_ui(y, 42)) return 2;
    mpfr_set_ui(x, 1, MPFR_RNDN);
    if (mpfr_div_ui(y, x, 3, MPFR_RNDD) >= 0) return 3;
    if (mpfr_div_ui(x, x, 3, MPFR_RNDU) <= 0 || mpfr_cmp(x, y) <= 0) return 4;
    mpfr_nextabove(y);
    if (mpfr_cmp(x, y)) return 5;
    mpfr_const_pi(x, MPFR_RNDN);
    if (mpfr_snprintf(buf, sizeof buf, "%.20Rf", x) < 0 ||
        strcmp(buf, "3.14159265358979323846")) return 6;
    mpz_clear(n);
    mpfr_clear(x);
    mpfr_clear(y);
    mpfr_free_cache();
    puts("MPFR_SMOKE_OK");
    return 0;
}
