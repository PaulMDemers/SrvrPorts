#include <stdio.h>
#include <string.h>
#include <gmp.h>

int main(void) {
    mpz_t a, b;
    mpq_t x, y;
    mpf_t f;
    char text[128];
    if (strcmp(gmp_version, "6.3.0") || mp_bits_per_limb != 64) return 1;
    mpz_init(a);
    mpz_init(b);
    mpz_ui_pow_ui(a, 2, 100);
    mpz_add_ui(a, a, 37);
    if (strcmp(mpz_get_str(text, 10, a), "1267650600228229401496703205413")) return 2;
    mpz_mul(b, a, a);
    mpz_divexact(b, b, a);
    if (mpz_cmp(a, b)) return 3;
    mpq_init(x);
    mpq_init(y);
    mpq_set_ui(x, 1, 3);
    mpq_set_ui(y, 1, 6);
    mpq_add(x, x, y);
    if (mpq_cmp_ui(x, 1, 2)) return 4;
    mpf_init2(f, 128);
    mpf_set_q(f, x);
    mpf_mul_ui(f, f, 84);
    if (mpf_cmp_ui(f, 42)) return 5;
    mpf_clear(f);
    mpq_clear(y);
    mpq_clear(x);
    mpz_clear(b);
    mpz_clear(a);
    puts("GMP_SMOKE_OK");
    return 0;
}
