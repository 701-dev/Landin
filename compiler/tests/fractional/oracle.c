/* The MPFR reference for numeric/fractional's elementary functions.
 *
 * Reads lines `FUNCTION BITS A [B]` from standard input, where A and B are
 * the integers of fractions of 2^BITS, and writes for each the exact
 * result computed by MPFR at 160 bits, rounded to nearest, as a C99
 * hexadecimal float: far past the 2^-31 of a q31, so the error measured
 * against it is the routine's.  The functions take an angle in
 * half-turns as numeric/fractional does, through MPFR's sinpi, cospi, tanpi,
 * atanpi and atan2pi, whose results are those of x·π exactly.
 * scripts/fractional_oracle.py builds and runs it.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <mpfr.h>

int main(void)
{
    char name[32];
    int bits;
    long long a, b;
    char line[256];
    mpfr_t x, y, r;
    mpfr_inits2(160, x, y, r, (mpfr_ptr) 0);
    while (fgets(line, sizeof line, stdin)) {
        b = 0;
        if (sscanf(line, "%31s %d %lld %lld", name, &bits, &a, &b) < 3) {
            fprintf(stderr, "oracle: unreadable line: %s", line);
            return 2;
        }
        mpfr_set_si(x, (long) a, MPFR_RNDN);
        mpfr_div_2si(x, x, bits, MPFR_RNDN);
        mpfr_set_si(y, (long) b, MPFR_RNDN);
        mpfr_div_2si(y, y, bits, MPFR_RNDN);
        if (strcmp(name, "sin") == 0)
            mpfr_sinpi(r, x, MPFR_RNDN);
        else if (strcmp(name, "cos") == 0)
            mpfr_cospi(r, x, MPFR_RNDN);
        else if (strcmp(name, "tan") == 0)
            mpfr_tanpi(r, x, MPFR_RNDN);
        else if (strcmp(name, "atan") == 0)
            mpfr_atanpi(r, x, MPFR_RNDN);
        else if (strcmp(name, "atan2") == 0)
            mpfr_atan2pi(r, x, y, MPFR_RNDN);
        else if (strcmp(name, "exp") == 0)
            mpfr_exp(r, x, MPFR_RNDN);
        else if (strcmp(name, "log") == 0)
            mpfr_log(r, x, MPFR_RNDN);
        else {
            fprintf(stderr, "oracle: no function %s\n", name);
            return 2;
        }
        if (mpfr_inf_p(r))
            printf("%sinf\n", mpfr_signbit(r) ? "-" : "");
        else if (mpfr_nan_p(r))
            printf("nan\n");
        else
            mpfr_printf("%Ra\n", r);
    }
    mpfr_clears(x, y, r, (mpfr_ptr) 0);
    return 0;
}
