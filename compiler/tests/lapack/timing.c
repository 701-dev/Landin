/* LAPACK's side of scripts/lapack_timing.py: the factorizations
   timing.ldn times, by Reference LAPACK's interface as OpenBLAS provides
   it, on one thread.  Each is of the same 1000 by 1000 f64 matrix
   timing.ldn builds, laid out by columns, and prints one line,
       NAME nanoseconds T residual R
   with the nanoseconds the factorization alone took on the monotonic
   clock and the scaled residual of a solve through it,
   ‖A·x - b‖₁ / (‖A‖₁·‖x‖₁·n·ε), which says the factors are right.
   Every character argument is followed by its length, as gfortran's
   calling convention passes it. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

/* The pinned nixpkgs builds OpenBLAS with 64-bit integers. */
typedef int64_t lint;

enum { size = 1000 };

void dgetrf_(const lint *m, const lint *n, double *a, const lint *lda, lint *ipiv, lint *info);
void dgetrs_(const char *t, const lint *n, const lint *nrhs, const double *a, const lint *lda,
             const lint *ipiv, double *b, const lint *ldb, lint *info, size_t);
void dpotrf_(const char *u, const lint *n, double *a, const lint *lda, lint *info, size_t);
void dpotrs_(const char *u, const lint *n, const lint *nrhs, const double *a, const lint *lda,
             double *b, const lint *ldb, lint *info, size_t);
void dsytrf_(const char *u, const lint *n, double *a, const lint *lda, lint *ipiv,
             double *work, const lint *lwork, lint *info, size_t);
void dsytrs_(const char *u, const lint *n, const lint *nrhs, const double *a, const lint *lda,
             const lint *ipiv, double *b, const lint *ldb, lint *info, size_t);
void dgeqrf_(const lint *m, const lint *n, double *a, const lint *lda, double *tau,
             double *work, const lint *lwork, lint *info);
void dgeqp3_(const lint *m, const lint *n, double *a, const lint *lda, lint *jpvt, double *tau,
             double *work, const lint *lwork, lint *info);
void dormqr_(const char *side, const char *t, const lint *m, const lint *n, const lint *k,
             const double *a, const lint *lda, const double *tau, double *c, const lint *ldc,
             double *work, const lint *lwork, lint *info, size_t, size_t);
void dtrtrs_(const char *u, const char *t, const char *d, const lint *n, const lint *nrhs,
             const double *a, const lint *lda, double *b, const lint *ldb, lint *info,
             size_t, size_t, size_t);
void dgels_(const char *t, const lint *m, const lint *n, const lint *nrhs, double *a,
            const lint *lda, double *b, const lint *ldb, double *work, const lint *lwork,
            lint *info, size_t);

/* The same generator as timing.ldn: a linear congruential sequence whose
   draws are uniform in [-1, 1). */
static unsigned long long state;
static double draw(void) {
    state = state * 6364136223846793005ULL + 1442695040888963407ULL;
    return (double)(state >> 11) / 4503599627370496.0 - 1.0;
}

/* A general matrix, or a symmetric one, its diagonal raised by `shift`. */
static void generate(double *a, int symmetric, double shift) {
    state = 1988;
    for (long j = 0; j < size; j++)
        for (long i = 0; i < size; i++)
            if (!symmetric || i >= j) a[i + j * size] = draw();
    if (symmetric)
        for (long j = 0; j < size; j++)
            for (long i = 0; i < j; i++) a[i + j * size] = a[j + i * size];
    for (long i = 0; i < size; i++) a[i + i * size] += shift;
}

static long long since(const struct timespec *start) {
    struct timespec end;
    clock_gettime(CLOCK_MONOTONIC, &end);
    return (long long)(end.tv_sec - start->tv_sec) * 1000000000LL
           + (end.tv_nsec - start->tv_nsec);
}

/* ‖A·x - b‖₁ / (‖A‖₁·‖x‖₁·n·ε) for the original A. */
static double residual(const double *a, const double *x, const double *b) {
    double worst = 0, norm_a = 0, norm_x = 0;
    for (long j = 0; j < size; j++) {
        double column = 0;
        for (long i = 0; i < size; i++) column += fabs(a[i + j * size]);
        if (column > norm_a) norm_a = column;
        norm_x += fabs(x[j]);
    }
    for (long i = 0; i < size; i++) {
        double total = -b[i];
        for (long j = 0; j < size; j++) total += a[i + j * size] * x[j];
        worst += fabs(total);
    }
    return worst / (norm_a * norm_x * size * 0x1p-53);
}

/* x ← R⁻¹·Qᵀ·b through a QR factorization in f and tau. */
static void solve_qr(const double *f, const double *tau, double *x, double *work, lint lwork) {
    const lint n = size, one = 1;
    lint info = 0;
    dormqr_("L", "T", &n, &one, &n, f, &n, tau, x, &n, work, &lwork, &info, 1, 1);
    dtrtrs_("U", "N", "N", &n, &one, f, &n, x, &n, &info, 1, 1, 1);
}

static void report(const char *name, long long nanoseconds, double r) {
    printf("%s nanoseconds %lld residual %.6f\n", name, nanoseconds, r);
}

int main(void) {
    const lint n = size, one = 1;
    double *a = malloc(sizeof(double) * size * size);
    double *f = malloc(sizeof(double) * size * size);
    double *b = malloc(sizeof(double) * size), *x = malloc(sizeof(double) * size);
    double *tau = malloc(sizeof(double) * size);
    lint *pivots = malloc(sizeof(lint) * size);
    lint lwork = 64 * size, info = 0;
    double *work = malloc(sizeof(double) * lwork);
    if (!a || !f || !b || !x || !tau || !pivots || !work) return 1;
    for (long i = 0; i < size; i++) b[i] = 1.0;
    struct timespec start;
    long long t;

    generate(a, 0, 0.0);
    memcpy(f, a, sizeof(double) * size * size);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgetrf_(&n, &n, f, &n, pivots, &info);
    t = since(&start);
    if (info) return 2;
    memcpy(x, b, sizeof(double) * size);
    dgetrs_("N", &n, &one, f, &n, pivots, x, &n, &info, 1);
    report("lu", t, residual(a, x, b));

    generate(a, 1, (double)size);
    memcpy(f, a, sizeof(double) * size * size);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dpotrf_("L", &n, f, &n, &info, 1);
    t = since(&start);
    if (info) return 3;
    memcpy(x, b, sizeof(double) * size);
    dpotrs_("L", &n, &one, f, &n, x, &n, &info, 1);
    report("cholesky", t, residual(a, x, b));

    generate(a, 1, 0.0);
    memcpy(f, a, sizeof(double) * size * size);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dsytrf_("L", &n, f, &n, pivots, work, &lwork, &info, 1);
    t = since(&start);
    if (info) return 4;
    memcpy(x, b, sizeof(double) * size);
    dsytrs_("L", &n, &one, f, &n, pivots, x, &n, &info, 1);
    report("ldl", t, residual(a, x, b));

    generate(a, 0, 0.0);
    memcpy(f, a, sizeof(double) * size * size);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgeqrf_(&n, &n, f, &n, tau, work, &lwork, &info);
    t = since(&start);
    if (info) return 5;
    memcpy(x, b, sizeof(double) * size);
    solve_qr(f, tau, x, work, lwork);
    report("qr", t, residual(a, x, b));

    memcpy(f, a, sizeof(double) * size * size);
    memset(pivots, 0, sizeof(lint) * size);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgeqp3_(&n, &n, f, &n, pivots, tau, work, &lwork, &info);
    t = since(&start);
    if (info) return 6;
    memcpy(x, b, sizeof(double) * size);
    solve_qr(f, tau, x, work, lwork);
    /* The solution of A·P·y = b is x = P·y: y's element k is x's at
       column pivots[k], numbered from 1. */
    memcpy(tau, x, sizeof(double) * size);
    for (long k = 0; k < size; k++) x[pivots[k] - 1] = tau[k];
    report("qr-pivoted", t, residual(a, x, b));

    memcpy(f, a, sizeof(double) * size * size);
    memcpy(x, b, sizeof(double) * size);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgels_("N", &n, &n, &one, f, &n, x, &n, work, &lwork, &info, 1);
    t = since(&start);
    if (info) return 7;
    report("least-squares", t, residual(a, x, b));
    return 0;
}
