/* The reference for the library measurement's numbers part: the
 * operations of compiler/tests/fixtures/runtime/measure-library-numbers,
 * each on the same inputs through the C library numbers.json names:
 * openlibm (msun) for <math.h> and <complex.h>, C99's complex `*` and `/`
 * (libgcc's __muldc3 and __divdc3), GSL for the special functions and
 * polynomials, and GMP's mpz for the integers.  The program's interface, its inputs
 * and its results are the Landin program's: see its opening comment.
 *
 * Only the standard headers are included, so that GSL's and openlibm's
 * declarations do not meet; openlibm is linked first, so its sin, exp,
 * cexp and the rest are the ones every call binds to. */
/* The inputs are scaled as the Landin program scales them, each product
 * and sum rounded on its own: -march=native must not fuse them. */
#pragma GCC optimize("fp-contract=off")

#include <complex.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <gmp.h>
#include <gsl/gsl_chebyshev.h>
#include <gsl/gsl_errno.h>
#include <gsl/gsl_poly.h>
#include <gsl/gsl_sf_bessel.h>
#include <gsl/gsl_sf_gamma.h>

#define MOST 100000

static double xs[MOST], ys[MOST], zs[MOST];
static float narrow[MOST];
static double complex za[MOST], zb[MOST];
static float complex zn[MOST];
static uint32_t words[4096];
static char digits[48000];

static uint64_t next(uint64_t *state)
{
    uint64_t z = (*state += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

static double uniform(uint64_t *state)
{
    return (double)(next(state) >> 11) * 0x1.0p-53;
}

#define OFFSET 0xcbf29ce484222325ull

static void fold_byte(uint64_t *hash, uint64_t byte)
{
    *hash = (*hash ^ (byte & 0xff)) * 0x100000001b3ull;
}

static void fold_word(uint64_t *hash, uint64_t word)
{
    for (int k = 0; k < 8; k++)
        fold_byte(hash, word >> (8 * k));
}

static uint64_t low_word(const mpz_t value)
{
    return mpz_size(value) ? (uint64_t)mpz_getlimbn(value, 0) : 0;
}

static void fold_value(uint64_t *hash, const mpz_t value)
{
    size_t count = 0;
    unsigned char *bytes = mpz_export(NULL, &count, -1, 1, 0, 0, value);
    for (size_t i = 0; i < count; i++)
        fold_byte(hash, bytes[i]);
    free(bytes);
}

/* `count` u32 limbs from the generator, each draw two limbs, low first. */
static void draw_words(uint64_t *state, size_t count)
{
    for (size_t i = 0; i < count; i += 2) {
        uint64_t word = next(state);
        words[i] = (uint32_t)word;
        words[i + 1] = (uint32_t)(word >> 32);
    }
}

static void draw_integer(mpz_t into, uint64_t *state, size_t count)
{
    draw_words(state, count);
    mpz_import(into, count, -1, sizeof(uint32_t), 0, 0, words);
}

static void draw_odd_full(mpz_t into, uint64_t *state, size_t count)
{
    draw_words(state, count);
    words[0] |= 1;
    words[count - 1] |= 0x80000000u;
    mpz_import(into, count, -1, sizeof(uint32_t), 0, 0, words);
}

static double sin_f64(size_t n, long reps)
{
    uint64_t state = 1;
    for (size_t i = 0; i < n; i++)
        xs[i] = uniform(&state) * 2000.0 - 1000.0;
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += fabs(sin(xs[i]));
    return total;
}

static double sin_f32(size_t n, long reps)
{
    uint64_t state = 2;
    for (size_t i = 0; i < n; i++)
        narrow[i] = (float)(uniform(&state) * 2000.0 - 1000.0);
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += (double)fabsf(sinf(narrow[i]));
    return total;
}

static double exp_f64(size_t n, long reps)
{
    uint64_t state = 3;
    for (size_t i = 0; i < n; i++)
        xs[i] = uniform(&state) * 20.0 - 10.0;
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += exp(xs[i]);
    return total;
}

static double exp_f32(size_t n, long reps)
{
    uint64_t state = 4;
    for (size_t i = 0; i < n; i++)
        narrow[i] = (float)(uniform(&state) * 20.0 - 10.0);
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += (double)expf(narrow[i]);
    return total;
}

static double log_f64(size_t n, long reps)
{
    uint64_t state = 5;
    for (size_t i = 0; i < n; i++)
        xs[i] = uniform(&state) * 1.0e6 + 1.0e-3;
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += fabs(log(xs[i]));
    return total;
}

static double pow_f64(size_t n, long reps)
{
    uint64_t state = 6;
    for (size_t i = 0; i < n; i++) {
        xs[i] = uniform(&state) * 10.0 + 0.1;
        ys[i] = uniform(&state) * 20.0 - 10.0;
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += pow(xs[i], ys[i]);
    return total;
}

static double magnitudes(double complex z)
{
    return fabs(creal(z)) + fabs(cimag(z));
}

static void draw_pairs(size_t n, uint64_t seed)
{
    uint64_t state = seed;
    for (size_t i = 0; i < n; i++) {
        double re = uniform(&state) * 2.0 - 1.0;
        double im = uniform(&state) * 2.0 - 1.0;
        za[i] = CMPLX(re, im);
        double wre = uniform(&state) * 2.0 - 1.0;
        double wim = uniform(&state) * 2.0 - 1.0;
        zb[i] = CMPLX(wre, wim);
    }
}

static double multiply_f64(size_t n, long reps)
{
    draw_pairs(n, 7);
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += magnitudes(za[i] * zb[i]);
    return total;
}

static double divide_f64(size_t n, long reps)
{
    draw_pairs(n, 8);
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += magnitudes(za[i] / zb[i]);
    return total;
}

static double complex_exp_f64(size_t n, long reps)
{
    uint64_t state = 9;
    for (size_t i = 0; i < n; i++) {
        double re = uniform(&state) * 20.0 - 10.0;
        double im = uniform(&state) * 2000.0 - 1000.0;
        za[i] = CMPLX(re, im);
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += magnitudes(cexp(za[i]));
    return total;
}

static double complex_exp_f32(size_t n, long reps)
{
    uint64_t state = 10;
    for (size_t i = 0; i < n; i++) {
        float re = (float)(uniform(&state) * 20.0 - 10.0);
        float im = (float)(uniform(&state) * 2000.0 - 1000.0);
        zn[i] = CMPLXF(re, im);
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++) {
            float complex w = cexpf(zn[i]);
            total += (double)fabsf(crealf(w)) + (double)fabsf(cimagf(w));
        }
    return total;
}

static double gamma_lower_f64(size_t n, long reps)
{
    uint64_t state = 11;
    for (size_t i = 0; i < n; i++) {
        xs[i] = uniform(&state) * 100.0 + 0.01;
        ys[i] = uniform(&state) * 200.0;
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += gsl_sf_gamma_inc_P(xs[i], ys[i]);
    return total;
}

static double beta_lower_f64(size_t n, long reps)
{
    uint64_t state = 12;
    for (size_t i = 0; i < n; i++) {
        xs[i] = uniform(&state) * 50.0 + 0.5;
        ys[i] = uniform(&state) * 50.0 + 0.5;
        zs[i] = uniform(&state);
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += gsl_sf_beta_inc(xs[i], ys[i], zs[i]);
    return total;
}

static double bessel_j_f64(size_t n, long reps)
{
    uint64_t state = 13;
    for (size_t i = 0; i < n; i++) {
        xs[i] = uniform(&state) * 20.0;
        ys[i] = uniform(&state) * 50.0;
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += fabs(gsl_sf_bessel_Jnu(xs[i], ys[i]));
    return total;
}

static double evaluate_f64(size_t n, long reps)
{
    uint64_t state = 14;
    double series[16];
    for (int k = 0; k < 16; k++)
        series[k] = uniform(&state) * 2.0 - 1.0;
    for (size_t i = 0; i < n; i++)
        xs[i] = uniform(&state) * 2.0 - 1.0;
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t i = 0; i < n; i++)
            total += fabs(gsl_poly_eval(series, 16, xs[i]));
    return total;
}

static double roots_f64(size_t count, long reps)
{
    uint64_t state = 15;
    for (size_t i = 0; i < count * 21; i++)
        xs[i] = uniform(&state) * 2.0 - 1.0;
    gsl_poly_complex_workspace *work = gsl_poly_complex_workspace_alloc(21);
    double found[40];
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t p = 0; p < count; p++) {
            gsl_poly_complex_solve(xs + p * 21, 21, work, found);
            for (int k = 0; k < 40; k++)
                total += fabs(found[k]);
        }
    gsl_poly_complex_workspace_free(work);
    return total;
}

static double exp_scaled(double x, void *by)
{
    return exp(*(double *)by * x);
}

static double chebyshev_fit_f64(size_t count, long reps)
{
    uint64_t state = 16;
    for (size_t i = 0; i < count; i++)
        xs[i] = uniform(&state) * 4.0 - 2.0;
    gsl_cheb_series *series = gsl_cheb_alloc(63);
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t p = 0; p < count; p++) {
            gsl_function f = {exp_scaled, &xs[p]};
            gsl_cheb_init(series, &f, -1.0, 1.0);
            const double *c = gsl_cheb_coeffs(series);
            /* GSL keeps the first coefficient doubled. */
            total += fabs(c[0] / 2.0);
            for (int k = 1; k < 64; k++)
                total += fabs(c[k]);
        }
    gsl_cheb_free(series);
    return total;
}

static uint64_t multiply_big(size_t limbs, long reps)
{
    uint64_t state = 17;
    mpz_t a, b, c;
    mpz_inits(a, b, c, NULL);
    draw_integer(a, &state, limbs);
    draw_integer(b, &state, limbs);
    uint64_t hash = OFFSET;
    for (long r = 0; r < reps; r++) {
        mpz_mul(c, a, b);
        fold_word(&hash, low_word(c));
    }
    if (reps > 0)
        fold_value(&hash, c);
    mpz_clears(a, b, c, NULL);
    return hash;
}

static uint64_t divide_big(size_t limbs, long reps)
{
    uint64_t state = 18;
    mpz_t a, b, q, m;
    mpz_inits(a, b, q, m, NULL);
    draw_integer(a, &state, 2 * limbs);
    draw_integer(b, &state, limbs);
    uint64_t hash = OFFSET;
    for (long r = 0; r < reps; r++) {
        mpz_tdiv_qr(q, m, a, b);
        fold_word(&hash, low_word(q));
        fold_word(&hash, low_word(m));
    }
    if (reps > 0) {
        fold_value(&hash, q);
        fold_value(&hash, m);
    }
    mpz_clears(a, b, q, m, NULL);
    return hash;
}

static uint64_t power_modulo_big(size_t limbs, long reps)
{
    uint64_t state = 19;
    mpz_t base, exponent, modulus, c;
    mpz_inits(base, exponent, modulus, c, NULL);
    draw_integer(base, &state, limbs);
    draw_integer(exponent, &state, limbs);
    draw_odd_full(modulus, &state, limbs);
    uint64_t hash = OFFSET;
    for (long r = 0; r < reps; r++) {
        mpz_powm(c, base, exponent, modulus);
        fold_word(&hash, low_word(c));
    }
    if (reps > 0)
        fold_value(&hash, c);
    mpz_clears(base, exponent, modulus, c, NULL);
    return hash;
}

static uint64_t gcd_big(size_t limbs, long reps)
{
    uint64_t state = 20;
    mpz_t a, b, g, c;
    mpz_inits(a, b, g, c, NULL);
    draw_integer(c, &state, limbs / 4 * 3);
    draw_integer(g, &state, limbs / 4);
    mpz_mul(a, c, g);
    draw_integer(c, &state, limbs / 4 * 3);
    mpz_mul(b, c, g);
    uint64_t hash = OFFSET;
    for (long r = 0; r < reps; r++) {
        mpz_gcd(c, a, b);
        fold_word(&hash, low_word(c));
    }
    if (reps > 0)
        fold_value(&hash, c);
    mpz_clears(a, b, g, c, NULL);
    return hash;
}

static uint64_t decimal_big(size_t limbs, long reps)
{
    uint64_t state = 21;
    mpz_t a;
    mpz_init(a);
    draw_integer(a, &state, limbs);
    uint64_t hash = OFFSET;
    for (long r = 0; r < reps; r++) {
        mpz_get_str(digits, 10, a);
        for (const char *d = digits; *d; d++)
            fold_byte(&hash, (unsigned char)*d);
    }
    mpz_clear(a);
    return hash;
}

#define OPERATIONS 21

static const char *const names[OPERATIONS] = {
    "math-sin-f64", "math-sin-f32", "math-exp-f64",
    "math-exp-f32", "math-log-f64", "math-pow-f64",
    "complex-multiply-f64", "complex-divide-f64",
    "complex-exp-f64", "complex-exp-f32",
    "special-gamma-lower-f64", "special-beta-lower-f64",
    "special-bessel-j-f64",
    "polynomial-evaluate-f64", "polynomial-roots-f64",
    "polynomial-chebyshev-fit-f64",
    "big-multiply", "big-divide", "big-power-modulo",
    "big-gcd", "big-decimal",
};

static void run(int which, int stated, long reps)
{
    const char *name = names[which];
    size_t elementary = stated ? MOST : 1000;
    size_t pairs = stated ? 20000 : 1000;
    double value = 0.0;
    uint64_t hash = 0;
    int integer = which >= 16;
    switch (which) {
    case 0: value = sin_f64(elementary, reps); break;
    case 1: value = sin_f32(elementary, reps); break;
    case 2: value = exp_f64(elementary, reps); break;
    case 3: value = exp_f32(elementary, reps); break;
    case 4: value = log_f64(elementary, reps); break;
    case 5: value = pow_f64(elementary, reps); break;
    case 6: value = multiply_f64(pairs, reps); break;
    case 7: value = divide_f64(pairs, reps); break;
    case 8: value = complex_exp_f64(pairs, reps); break;
    case 9: value = complex_exp_f32(pairs, reps); break;
    case 10: value = gamma_lower_f64(stated ? 5000 : 100, reps); break;
    case 11: value = beta_lower_f64(stated ? 1000 : 100, reps); break;
    case 12: value = bessel_j_f64(stated ? 10000 : 100, reps); break;
    case 13: value = evaluate_f64(elementary, reps); break;
    case 14: value = roots_f64(stated ? 50 : 2, reps); break;
    case 15: value = chebyshev_fit_f64(stated ? 50 : 2, reps); break;
    case 16: hash = multiply_big(stated ? 2048 : 64, reps); break;
    case 17: hash = divide_big(stated ? 1024 : 32, reps); break;
    case 18: hash = power_modulo_big(stated ? 32 : 4, reps); break;
    case 19: hash = gcd_big(stated ? 256 : 32, reps); break;
    default: hash = decimal_big(stated ? 2048 : 128, reps); break;
    }
    if (integer)
        printf("%s %llu\n", name, (unsigned long long)hash);
    else
        printf("%s %.17g\n", name, value);
}

static int usage(void)
{
    fputs("usage: numbers [OP|all REPS]\n", stderr);
    return 1;
}

int main(int argc, char **argv)
{
    gsl_set_error_handler_off();
    if (argc == 1) {
        for (int which = 0; which < OPERATIONS; which++)
            run(which, 0, 1);
        return 0;
    }
    if (argc != 3)
        return usage();
    char *end;
    long reps = strtol(argv[2], &end, 10);
    if (*end || reps < 0)
        return usage();
    for (int which = 0; which < OPERATIONS; which++)
        if (strcmp(argv[1], "all") == 0 || strcmp(argv[1], names[which]) == 0) {
            run(which, 1, reps);
            if (strcmp(argv[1], "all") != 0)
                return 0;
        }
    return strcmp(argv[1], "all") == 0 ? 0 : usage();
}
