/* LAPACK's side of scripts/lapack_timing.py's second program: the
   eigenvalue and singular value drivers eigen_timing.ldn times, by
   Reference LAPACK's interface as OpenBLAS provides it, on one thread,
   on the same 1000 by 1000 f64 matrices laid out by columns, each
   printing one line,
       NAME nanoseconds T residual R
   with the nanoseconds the driver alone took on the monotonic clock and
   the ratio eigen_timing.ldn's header defines.  Every character argument
   is followed by its length, as gfortran's calling convention passes
   it. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

/* The pinned nixpkgs builds OpenBLAS with 64-bit integers. */
typedef int64_t lint;

enum { size = 1000 };
static const double epsilon = 0x1p-53;

void dsyev_(const char *jobz, const char *uplo, const lint *n, double *a, const lint *lda,
            double *w, double *work, const lint *lwork, lint *info, size_t, size_t);
void dsyevd_(const char *jobz, const char *uplo, const lint *n, double *a, const lint *lda,
             double *w, double *work, const lint *lwork, lint *iwork, const lint *liwork,
             lint *info, size_t, size_t);
void dgesvd_(const char *jobu, const char *jobvt, const lint *m, const lint *n, double *a,
             const lint *lda, double *s, double *u, const lint *ldu, double *vt,
             const lint *ldvt, double *work, const lint *lwork, lint *info, size_t, size_t);
void dgeev_(const char *jobvl, const char *jobvr, const lint *n, double *a, const lint *lda,
            double *wr, double *wi, double *vl, const lint *ldvl, double *vr,
            const lint *ldvr, double *work, const lint *lwork, lint *info, size_t, size_t);
void dgemm_(const char *ta, const char *tb, const lint *m, const lint *n, const lint *k,
            const double *alpha, const double *a, const lint *lda, const double *b,
            const lint *ldb, const double *beta, double *c, const lint *ldc, size_t, size_t);

/* timing.c's generator: a linear congruential sequence whose draws are
   uniform in [-1, 1). */
static unsigned long long state;
static double draw(void) {
    state = state * 6364136223846793005ULL + 1442695040888963407ULL;
    return (double)(state >> 11) / 4503599627370496.0 - 1.0;
}

static void generate(double *a, int symmetric) {
    state = 1988;
    for (long j = 0; j < size; j++)
        for (long i = 0; i < size; i++)
            if (!symmetric || i >= j) a[i + j * size] = draw();
    if (symmetric)
        for (long j = 0; j < size; j++)
            for (long i = 0; i < j; i++) a[i + j * size] = a[j + i * size];
}

static long long since(const struct timespec *start) {
    struct timespec end;
    clock_gettime(CLOCK_MONOTONIC, &end);
    return (long long)(end.tv_sec - start->tv_sec) * 1000000000LL
           + (end.tv_nsec - start->tv_nsec);
}

static double norm_one(const double *a) {
    double best = 0;
    for (long j = 0; j < size; j++) {
        double column = 0;
        for (long i = 0; i < size; i++) column += fabs(a[i + j * size]);
        if (column > best) best = column;
    }
    return best;
}

static double trace(const double *a) {
    double total = 0;
    for (long i = 0; i < size; i++) total += a[i + i * size];
    return total;
}

/* p ← A·Z. */
static void product(const double *a, const double *z, double *p) {
    const lint n = size;
    const double one = 1.0, zero = 0.0;
    dgemm_("N", "N", &n, &n, &n, &one, a, &n, z, &n, &zero, p, &n, 1, 1);
}

static void report(const char *name, long long nanoseconds, double r) {
    printf("%s nanoseconds %lld residual %.6f\n", name, nanoseconds, r);
}

int main(void) {
    const lint n = size;
    const long elements = (long)size * size;
    double *a = malloc(sizeof(double) * elements), *f = malloc(sizeof(double) * elements);
    double *z = malloc(sizeof(double) * elements), *p = malloc(sizeof(double) * elements);
    double *w = malloc(sizeof(double) * size), *wi = malloc(sizeof(double) * size);
    if (!a || !f || !z || !p || !w || !wi) return 1;
    lint info = 0, query = -1, liwork = 0, iquery = 0;
    double size_of_work = 0;
    struct timespec start;
    long long t;

    /* The workspaces: the largest each driver asks for. */
    lint lwork = 0;
    generate(a, 1);
    dsyevd_("V", "L", &n, a, &n, w, &size_of_work, &query, &iquery, &query, &info, 1, 1);
    lwork = (lint)size_of_work;
    liwork = iquery;
    dgesvd_("S", "S", &n, &n, a, &n, w, z, &n, p, &n, &size_of_work, &query, &info, 1, 1);
    if ((lint)size_of_work > lwork) lwork = (lint)size_of_work;
    dgeev_("N", "V", &n, a, &n, w, wi, z, &n, z, &n, &size_of_work, &query, &info, 1, 1);
    if ((lint)size_of_work > lwork) lwork = (lint)size_of_work;
    dsyev_("N", "L", &n, a, &n, w, &size_of_work, &query, &info, 1, 1);
    if ((lint)size_of_work > lwork) lwork = (lint)size_of_work;
    double *work = malloc(sizeof(double) * lwork);
    lint *iwork = malloc(sizeof(lint) * liwork);
    if (!work || !iwork) return 1;

    generate(a, 1);
    memcpy(f, a, sizeof(double) * elements);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dsyev_("N", "L", &n, f, &n, w, work, &lwork, &info, 1, 1);
    t = since(&start);
    if (info) return 2;
    double total = 0;
    for (long j = 0; j < size; j++) total += w[j];
    report("symmetric-values", t, fabs(total - trace(a)) / (size * epsilon * norm_one(a)));

    memcpy(z, a, sizeof(double) * elements);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dsyevd_("V", "L", &n, z, &n, w, work, &lwork, iwork, &liwork, &info, 1, 1);
    t = since(&start);
    if (info) return 3;
    product(a, z, p);
    for (long j = 0; j < size; j++)
        for (long i = 0; i < size; i++) p[i + j * size] -= w[j] * z[i + j * size];
    report("symmetric-vectors", t, norm_one(p) / (size * epsilon * norm_one(a)));

    generate(a, 0);
    memcpy(f, a, sizeof(double) * elements);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgesvd_("N", "N", &n, &n, f, &n, w, z, &n, p, &n, work, &lwork, &info, 1, 1);
    t = since(&start);
    if (info) return 4;
    double squares = 0, frobenius = 0;
    for (long j = 0; j < size; j++) squares += w[j] * w[j];
    for (long k = 0; k < elements; k++) frobenius += a[k] * a[k];
    report("singular-values", t, fabs(squares - frobenius) / (size * epsilon * frobenius));

    memcpy(f, a, sizeof(double) * elements);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgesvd_("S", "S", &n, &n, f, &n, w, z, &n, p, &n, work, &lwork, &info, 1, 1);
    t = since(&start);
    if (info) return 5;
    /* A - U·Σ·Vᵀ. */
    for (long j = 0; j < size; j++)
        for (long i = 0; i < size; i++) z[i + j * size] *= w[j];
    {
        const double minus = -1.0, one = 1.0;
        memcpy(f, a, sizeof(double) * elements);
        dgemm_("N", "N", &n, &n, &n, &minus, z, &n, p, &n, &one, f, &n, 1, 1);
    }
    report("singular-vectors", t, norm_one(f) / (size * epsilon * norm_one(a)));

    memcpy(f, a, sizeof(double) * elements);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgeev_("N", "N", &n, f, &n, w, wi, z, &n, z, &n, work, &lwork, &info, 1, 1);
    t = since(&start);
    if (info) return 6;
    total = 0;
    for (long j = 0; j < size; j++) total += w[j];
    report("general-values", t, fabs(total - trace(a)) / (size * epsilon * norm_one(a)));

    memcpy(f, a, sizeof(double) * elements);
    clock_gettime(CLOCK_MONOTONIC, &start);
    dgeev_("N", "V", &n, f, &n, w, wi, z, &n, z, &n, work, &lwork, &info, 1, 1);
    t = since(&start);
    if (info) return 7;
    product(a, z, p);
    for (long j = 0; j < size;) {
        if (wi[j] == 0) {
            for (long i = 0; i < size; i++) p[i + j * size] -= w[j] * z[i + j * size];
            j += 1;
        } else {
            double re = w[j], im = wi[j];
            for (long i = 0; i < size; i++) {
                double v = z[i + j * size], u = z[i + (j + 1) * size];
                p[i + j * size] -= re * v - im * u;
                p[i + (j + 1) * size] -= im * v + re * u;
            }
            j += 2;
        }
    }
    report("general-vectors", t, norm_one(p) / (size * epsilon * norm_one(a)));
    return 0;
}
