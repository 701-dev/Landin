/* The reference for the linear algebra part of the library measured:
   the operations of compiler/tests/fixtures/runtime/
   measure-library-linalg, computed on the same inputs by OpenBLAS and its
   LAPACK through LAPACKE, GSL's sparse matrices and GMRES, and plain C
   loops where no library has the operation: conjugate gradients, which
   GSL lacks, and the 4x4 transforms.  linalg.json names each operation's
   sizes, inputs and comparison.

   With no argument it runs every operation once at its small size; with
   `OP REPS` it runs operation OP, or every one for `all`, REPS times at
   its stated size, and prints the operation's name and the sum over its
   reps of the number the Landin program prints.

   OpenBLAS is nixpkgs' openblasCompat, its 32-bit integer interface, which
   GSL's CBLAS calls take too: libgsl's BLAS calls bind to OpenBLAS, and
   the CBLAS declarations are GSL's, gsl/gsl_cblas.h. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <lapacke.h>
#include <gsl/gsl_cblas.h>
#include <gsl/gsl_errno.h>
#include <gsl/gsl_spblas.h>
#include <gsl/gsl_splinalg.h>
#include <gsl/gsl_spmatrix.h>
#include <gsl/gsl_vector.h>

static uint64_t state;

static uint64_t draw(void) {
    state += 0x9E3779B97F4A7C15ull;
    uint64_t z = state;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

/* An f64 in [-1, 1). */
static double uniform(void) {
    return 2.0 * ((double)(draw() >> 11) * 0x1.0p-53) - 1.0;
}

static void fill_f64(double *v, size_t n) {
    for (size_t k = 0; k < n; k++) v[k] = uniform();
}

static void fill_f32(float *v, size_t n) {
    for (size_t k = 0; k < n; k++) v[k] = (float)uniform();
}

static double total_f64(const double *v, size_t n) {
    double t = 0.0;
    for (size_t k = 0; k < n; k++) t += v[k];
    return t;
}

static double total_f32(const float *v, size_t n) {
    double t = 0.0;
    for (size_t k = 0; k < n; k++) t += (double)v[k];
    return t;
}

static double weighted(const double *v, size_t n) {
    double t = 0.0;
    for (size_t k = 0; k < n; k++) t += (double)(k + 1) * v[k];
    return t;
}

static void symmetrize(double *a, size_t n) {
    for (size_t j = 0; j < n; j++)
        for (size_t i = j + 1; i < n; i++) a[i * n + j] = a[j * n + i];
}

static void *zeroed(size_t count, size_t size) {
    void *p = calloc(count ? count : 1, size);
    if (!p) { fprintf(stderr, "linalg: out of memory\n"); exit(1); }
    return p;
}

static void failed(const char *what) {
    fprintf(stderr, "linalg: %s failed\n", what);
    exit(1);
}

static double multiply_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *b = zeroed(n * n, 8), *c = zeroed(n * n, 8);
    fill_f64(a, n * n);
    fill_f64(b, n * n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        cblas_dgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, n, n, n, 1.0, a, n, b, n,
                    0.0, c, n);
        total += total_f64(c, n * n);
    }
    free(a); free(b); free(c);
    return total;
}

static double multiply_f32(size_t n, long reps) {
    float *a = zeroed(n * n, 4), *b = zeroed(n * n, 4), *c = zeroed(n * n, 4);
    fill_f32(a, n * n);
    fill_f32(b, n * n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        cblas_sgemm(CblasColMajor, CblasNoTrans, CblasNoTrans, n, n, n, 1.0f, a, n, b, n,
                    0.0f, c, n);
        total += total_f32(c, n * n);
    }
    free(a); free(b); free(c);
    return total;
}

static double lu_solve_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *w = zeroed(n * n, 8);
    double *b = zeroed(n, 8), *x = zeroed(n, 8);
    lapack_int *pivots = zeroed(n, sizeof(lapack_int));
    fill_f64(a, n * n);
    for (size_t i = 0; i < n; i++) a[i * n + i] += (double)n;
    fill_f64(b, n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 8);
        memcpy(x, b, n * 8);
        if (LAPACKE_dgesv(LAPACK_COL_MAJOR, n, 1, w, n, pivots, x, n)) failed("dgesv");
        total += total_f64(x, n);
    }
    free(a); free(w); free(b); free(x); free(pivots);
    return total;
}

static double lu_solve_f32(size_t n, long reps) {
    float *a = zeroed(n * n, 4), *w = zeroed(n * n, 4);
    float *b = zeroed(n, 4), *x = zeroed(n, 4);
    lapack_int *pivots = zeroed(n, sizeof(lapack_int));
    fill_f32(a, n * n);
    for (size_t i = 0; i < n; i++) a[i * n + i] += (float)n;
    fill_f32(b, n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 4);
        memcpy(x, b, n * 4);
        if (LAPACKE_sgesv(LAPACK_COL_MAJOR, n, 1, w, n, pivots, x, n)) failed("sgesv");
        total += total_f32(x, n);
    }
    free(a); free(w); free(b); free(x); free(pivots);
    return total;
}

static double cholesky_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *w = zeroed(n * n, 8);
    fill_f64(a, n * n);
    symmetrize(a, n);
    for (size_t i = 0; i < n; i++) a[i * n + i] += (double)n;
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 8);
        if (LAPACKE_dpotrf(LAPACK_COL_MAJOR, 'L', n, w, n)) failed("dpotrf");
        for (size_t i = 0; i < n; i++) total += w[i * n + i];
    }
    free(a); free(w);
    return total;
}

static double qr_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *w = zeroed(n * n, 8), *tau = zeroed(n, 8);
    fill_f64(a, n * n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 8);
        if (LAPACKE_dgeqrf(LAPACK_COL_MAJOR, n, n, w, n, tau)) failed("dgeqrf");
        for (size_t i = 0; i < n; i++) total += fabs(w[i * n + i]);
    }
    free(a); free(w); free(tau);
    return total;
}

static double least_squares_f64(size_t n, long reps) {
    size_t m = 2 * n;
    double *a = zeroed(m * n, 8), *w = zeroed(m * n, 8);
    double *b = zeroed(m, 8), *x = zeroed(m, 8);
    fill_f64(a, m * n);
    fill_f64(b, m);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, m * n * 8);
        memcpy(x, b, m * 8);
        if (LAPACKE_dgels(LAPACK_COL_MAJOR, 'N', m, n, 1, w, m, x, m)) failed("dgels");
        total += total_f64(x, n);
    }
    free(a); free(w); free(b); free(x);
    return total;
}

static double symmetric_eigenvalues_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *w = zeroed(n * n, 8), *values = zeroed(n, 8);
    fill_f64(a, n * n);
    symmetrize(a, n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 8);
        if (LAPACKE_dsyev(LAPACK_COL_MAJOR, 'N', 'L', n, w, n, values)) failed("dsyev");
        total += weighted(values, n);
    }
    free(a); free(w); free(values);
    return total;
}

static double symmetric_eigen_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *w = zeroed(n * n, 8), *values = zeroed(n, 8);
    fill_f64(a, n * n);
    symmetrize(a, n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 8);
        if (LAPACKE_dsyevd(LAPACK_COL_MAJOR, 'V', 'L', n, w, n, values)) failed("dsyevd");
        total += weighted(values, n);
        for (size_t k = 0; k < n * n; k++) total += fabs(w[k]);
    }
    free(a); free(w); free(values);
    return total;
}

static double eigenvalues_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *w = zeroed(n * n, 8);
    double *re = zeroed(n, 8), *im = zeroed(n, 8);
    fill_f64(a, n * n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 8);
        if (LAPACKE_dgeev(LAPACK_COL_MAJOR, 'N', 'N', n, w, n, re, im, NULL, 1, NULL, 1))
            failed("dgeev");
        for (size_t k = 0; k < n; k++) total += sqrt(re[k] * re[k] + im[k] * im[k]);
    }
    free(a); free(w); free(re); free(im);
    return total;
}

static double singular_values_f64(size_t n, long reps) {
    double *a = zeroed(n * n, 8), *w = zeroed(n * n, 8);
    double *values = zeroed(n, 8), *superb = zeroed(n, 8);
    fill_f64(a, n * n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        memcpy(w, a, n * n * 8);
        if (LAPACKE_dgesvd(LAPACK_COL_MAJOR, 'N', 'N', n, n, w, n, values, NULL, 1, NULL, 1,
                           superb))
            failed("dgesvd");
        total += weighted(values, n);
    }
    free(a); free(w); free(values); free(superb);
    return total;
}

/* The five-point operator on a side by side grid, as triplets compressed
   by rows: 4 on the diagonal, -1 north and south, west and east beside. */
static gsl_spmatrix *assemble(size_t side, double west, double east) {
    size_t n = side * side;
    gsl_spmatrix *t = gsl_spmatrix_alloc_nzmax(n, n, 5 * n, GSL_SPMATRIX_COO);
    for (size_t row = 0; row < side; row++)
        for (size_t column = 0; column < side; column++) {
            size_t i = row * side + column;
            if (row > 0) gsl_spmatrix_set(t, i, i - side, -1.0);
            if (column > 0) gsl_spmatrix_set(t, i, i - 1, west);
            gsl_spmatrix_set(t, i, i, 4.0);
            if (column + 1 < side) gsl_spmatrix_set(t, i, i + 1, east);
            if (row + 1 < side) gsl_spmatrix_set(t, i, i + side, -1.0);
        }
    gsl_spmatrix *a = gsl_spmatrix_compress(t, GSL_SPMATRIX_CSR);
    gsl_spmatrix_free(t);
    return a;
}

static void fill_rhs(double *v, size_t n) {
    for (size_t k = 0; k < n; k++) v[k] = (uniform() + 1.0) / 2.0;
}

static double sparse_multiply_f64(size_t side, long reps) {
    size_t n = side * side;
    gsl_spmatrix *a = assemble(side, -1.25, -0.75);
    gsl_vector *x = gsl_vector_alloc(n), *y = gsl_vector_calloc(n);
    fill_f64(x->data, n);
    double total = 0.0;
    for (long r = 0; r < reps; r++) {
        gsl_spblas_dgemv(CblasNoTrans, 1.0, a, x, 0.0, y);
        total += total_f64(y->data, n);
    }
    gsl_spmatrix_free(a); gsl_vector_free(x); gsl_vector_free(y);
    return total;
}

/* y = A·x over GSL's compressed rows, as a plain loop. */
static void csr_times(const gsl_spmatrix *a, const double *x, double *y) {
    for (size_t i = 0; i < a->size1; i++) {
        double s = 0.0;
        for (int k = a->p[i]; k < a->p[i + 1]; k++) s += a->data[k] * x[a->i[k]];
        y[i] = s;
    }
}

static double dot(const double *x, const double *y, size_t n) {
    double s = 0.0;
    for (size_t k = 0; k < n; k++) s += x[k] * y[k];
    return s;
}

/* Unpreconditioned conjugate gradients from x = 0, Barrett et al.'s
   Figure 2.5, as a plain C loop: GSL has no conjugate gradients. */
static void conjugate_gradients(const gsl_spmatrix *a, const double *b, double *x,
                                double tolerance, long limit, double *r, double *p,
                                double *q) {
    size_t n = a->size1;
    memset(x, 0, n * 8);
    memcpy(r, b, n * 8);
    memcpy(p, b, n * 8);
    double target = tolerance * sqrt(dot(b, b, n));
    double rho = dot(r, r, n);
    for (long it = 0; it < limit && sqrt(rho) > target; it++) {
        csr_times(a, p, q);
        double alpha = rho / dot(p, q, n);
        for (size_t k = 0; k < n; k++) {
            x[k] += alpha * p[k];
            r[k] -= alpha * q[k];
        }
        double next = dot(r, r, n);
        double beta = next / rho;
        rho = next;
        for (size_t k = 0; k < n; k++) p[k] = r[k] + beta * p[k];
    }
}

static double sparse_cg_f64(size_t side, long reps) {
    size_t n = side * side;
    gsl_spmatrix *a = assemble(side, -1.0, -1.0);
    double *b = zeroed(n, 8), *x = zeroed(n, 8);
    double *r = zeroed(n, 8), *p = zeroed(n, 8), *q = zeroed(n, 8);
    fill_rhs(b, n);
    double total = 0.0;
    for (long rep = 0; rep < reps; rep++) {
        conjugate_gradients(a, b, x, 1e-10, 10000, r, p, q);
        total += total_f64(x, n);
    }
    gsl_spmatrix_free(a); free(b); free(x); free(r); free(p); free(q);
    return total;
}

static double sparse_gmres_f64(size_t side, long reps) {
    size_t n = side * side;
    gsl_spmatrix *a = assemble(side, -1.25, -0.75);
    gsl_vector *b = gsl_vector_alloc(n), *x = gsl_vector_calloc(n);
    gsl_splinalg_itersolve *work = gsl_splinalg_itersolve_alloc(gsl_splinalg_itersolve_gmres,
                                                                 n, 30);
    fill_rhs(b->data, n);
    double total = 0.0;
    for (long rep = 0; rep < reps; rep++) {
        gsl_vector_set_zero(x);
        int status;
        long cycles = 0;
        do {
            status = gsl_splinalg_itersolve_iterate(a, b, 1e-10, x, work);
        } while (status == GSL_CONTINUE && ++cycles < 10000 / 30);
        total += total_f64(x->data, n);
    }
    gsl_splinalg_itersolve_free(work);
    gsl_spmatrix_free(a); gsl_vector_free(b); gsl_vector_free(x);
    return total;
}

/* 4x4 matrices by columns, element (i, j) at m[4 * j + i]. */
static void matrix4(double *m, double boost) {
    for (int k = 0; k < 16; k++) m[k] = uniform() + ((k % 5 == 0) ? boost : 0.0);
}

static double multiply4_f64(size_t count, long reps) {
    double *ms = zeroed(16 * count, 8);
    for (size_t k = 0; k < count; k++) matrix4(ms + 16 * k, 0.0);
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t k = 0; k < count; k++) {
            const double *a = ms + 16 * k, *b = ms + 16 * (k + 1 == count ? 0 : k + 1);
            double c[16];
            for (int j = 0; j < 4; j++)
                for (int i = 0; i < 4; i++)
                    c[4 * j + i] = a[i] * b[4 * j] + a[4 + i] * b[4 * j + 1]
                                   + a[8 + i] * b[4 * j + 2] + a[12 + i] * b[4 * j + 3];
            double s = 0.0;
            for (int e = 0; e < 16; e++) s += c[e];
            total += s;
        }
    free(ms);
    return total;
}

static double multiply4_f32(size_t count, long reps) {
    float *ms = zeroed(16 * count, 4);
    for (size_t k = 0; k < count; k++) {
        double m[16];
        matrix4(m, 0.0);
        for (int e = 0; e < 16; e++) ms[16 * k + e] = (float)m[e];
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t k = 0; k < count; k++) {
            const float *a = ms + 16 * k, *b = ms + 16 * (k + 1 == count ? 0 : k + 1);
            float c[16];
            for (int j = 0; j < 4; j++)
                for (int i = 0; i < 4; i++)
                    c[4 * j + i] = a[i] * b[4 * j] + a[4 + i] * b[4 * j + 1]
                                   + a[8 + i] * b[4 * j + 2] + a[12 + i] * b[4 * j + 3];
            double s = 0.0;
            for (int e = 0; e < 16; e++) s += (double)c[e];
            total += s;
        }
    free(ms);
    return total;
}

/* The inverse by cofactors, as MESA's gluInvertMatrix writes it. */
#define INVERT4(T, m, inv, ok)                                                          \
    do {                                                                                \
        T det;                                                                          \
        inv[0] = m[5] * m[10] * m[15] - m[5] * m[11] * m[14] - m[9] * m[6] * m[15]      \
                 + m[9] * m[7] * m[14] + m[13] * m[6] * m[11] - m[13] * m[7] * m[10];   \
        inv[4] = -m[4] * m[10] * m[15] + m[4] * m[11] * m[14] + m[8] * m[6] * m[15]     \
                 - m[8] * m[7] * m[14] - m[12] * m[6] * m[11] + m[12] * m[7] * m[10];   \
        inv[8] = m[4] * m[9] * m[15] - m[4] * m[11] * m[13] - m[8] * m[5] * m[15]       \
                 + m[8] * m[7] * m[13] + m[12] * m[5] * m[11] - m[12] * m[7] * m[9];    \
        inv[12] = -m[4] * m[9] * m[14] + m[4] * m[10] * m[13] + m[8] * m[5] * m[14]     \
                  - m[8] * m[6] * m[13] - m[12] * m[5] * m[10] + m[12] * m[6] * m[9];   \
        inv[1] = -m[1] * m[10] * m[15] + m[1] * m[11] * m[14] + m[9] * m[2] * m[15]     \
                 - m[9] * m[3] * m[14] - m[13] * m[2] * m[11] + m[13] * m[3] * m[10];   \
        inv[5] = m[0] * m[10] * m[15] - m[0] * m[11] * m[14] - m[8] * m[2] * m[15]      \
                 + m[8] * m[3] * m[14] + m[12] * m[2] * m[11] - m[12] * m[3] * m[10];   \
        inv[9] = -m[0] * m[9] * m[15] + m[0] * m[11] * m[13] + m[8] * m[1] * m[15]      \
                 - m[8] * m[3] * m[13] - m[12] * m[1] * m[11] + m[12] * m[3] * m[9];    \
        inv[13] = m[0] * m[9] * m[14] - m[0] * m[10] * m[13] - m[8] * m[1] * m[14]      \
                  + m[8] * m[2] * m[13] + m[12] * m[1] * m[10] - m[12] * m[2] * m[9];   \
        inv[2] = m[1] * m[6] * m[15] - m[1] * m[7] * m[14] - m[5] * m[2] * m[15]        \
                 + m[5] * m[3] * m[14] + m[13] * m[2] * m[7] - m[13] * m[3] * m[6];     \
        inv[6] = -m[0] * m[6] * m[15] + m[0] * m[7] * m[14] + m[4] * m[2] * m[15]       \
                 - m[4] * m[3] * m[14] - m[12] * m[2] * m[7] + m[12] * m[3] * m[6];     \
        inv[10] = m[0] * m[5] * m[15] - m[0] * m[7] * m[13] - m[4] * m[1] * m[15]       \
                  + m[4] * m[3] * m[13] + m[12] * m[1] * m[7] - m[12] * m[3] * m[5];    \
        inv[14] = -m[0] * m[5] * m[14] + m[0] * m[6] * m[13] + m[4] * m[1] * m[14]      \
                  - m[4] * m[2] * m[13] - m[12] * m[1] * m[6] + m[12] * m[2] * m[5];    \
        inv[3] = -m[1] * m[6] * m[11] + m[1] * m[7] * m[10] + m[5] * m[2] * m[11]       \
                 - m[5] * m[3] * m[10] - m[9] * m[2] * m[7] + m[9] * m[3] * m[6];       \
        inv[7] = m[0] * m[6] * m[11] - m[0] * m[7] * m[10] - m[4] * m[2] * m[11]        \
                 + m[4] * m[3] * m[10] + m[8] * m[2] * m[7] - m[8] * m[3] * m[6];       \
        inv[11] = -m[0] * m[5] * m[11] + m[0] * m[7] * m[9] + m[4] * m[1] * m[11]       \
                  - m[4] * m[3] * m[9] - m[8] * m[1] * m[7] + m[8] * m[3] * m[5];       \
        inv[15] = m[0] * m[5] * m[10] - m[0] * m[6] * m[9] - m[4] * m[1] * m[10]        \
                  + m[4] * m[2] * m[9] + m[8] * m[1] * m[6] - m[8] * m[2] * m[5];       \
        det = m[0] * inv[0] + m[1] * inv[4] + m[2] * inv[8] + m[3] * inv[12];           \
        ok = det != 0;                                                                  \
        for (int e = 0; e < 16; e++) inv[e] = inv[e] / det;                             \
    } while (0)

static double inverse4_f64(size_t count, long reps) {
    double *ms = zeroed(16 * count, 8);
    for (size_t k = 0; k < count; k++) matrix4(ms + 16 * k, 4.0);
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t k = 0; k < count; k++) {
            const double *m = ms + 16 * k;
            double inv[16];
            int ok;
            INVERT4(double, m, inv, ok);
            if (!ok) failed("inverse4");
            double s = 0.0;
            for (int e = 0; e < 16; e++) s += inv[e];
            total += s;
        }
    free(ms);
    return total;
}

static double inverse4_f32(size_t count, long reps) {
    float *ms = zeroed(16 * count, 4);
    for (size_t k = 0; k < count; k++) {
        double m[16];
        matrix4(m, 4.0);
        for (int e = 0; e < 16; e++) ms[16 * k + e] = (float)m[e];
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t k = 0; k < count; k++) {
            const float *m = ms + 16 * k;
            float inv[16];
            int ok;
            INVERT4(float, m, inv, ok);
            if (!ok) failed("inverse4");
            double s = 0.0;
            for (int e = 0; e < 16; e++) s += (double)inv[e];
            total += s;
        }
    free(ms);
    return total;
}

/* v rotated by the unit quaternion (w, u): v + w·t + u × t, t = 2·(u × v). */
static double rotate_f32(size_t count, long reps) {
    float *ps = zeroed(7 * count, 4);
    for (size_t k = 0; k < count; k++) {
        double w = uniform(), x = uniform(), y = uniform(), z = uniform();
        double length = sqrt(w * w + x * x + y * y + z * z);
        double vx = uniform(), vy = uniform(), vz = uniform();
        float *p = ps + 7 * k;
        p[0] = (float)(w / length); p[1] = (float)(x / length);
        p[2] = (float)(y / length); p[3] = (float)(z / length);
        p[4] = (float)vx; p[5] = (float)vy; p[6] = (float)vz;
    }
    double total = 0.0;
    for (long r = 0; r < reps; r++)
        for (size_t k = 0; k < count; k++) {
            const float *p = ps + 7 * k;
            float qw = p[0], ux = p[1], uy = p[2], uz = p[3];
            float vx = p[4], vy = p[5], vz = p[6];
            float tx = 2.0f * (uy * vz - uz * vy);
            float ty = 2.0f * (uz * vx - ux * vz);
            float tz = 2.0f * (ux * vy - uy * vx);
            float rx = vx + qw * tx + (uy * tz - uz * ty);
            float ry = vy + qw * ty + (uz * tx - ux * tz);
            float rz = vz + qw * tz + (ux * ty - uy * tx);
            total += (double)rx + (double)ry + (double)rz;
        }
    free(ps);
    return total;
}

static const char *names[] = {
    "dense-multiply-f64", "dense-multiply-f32", "dense-lu-solve-f64", "dense-lu-solve-f32",
    "dense-cholesky-f64", "dense-qr-f64", "dense-least-squares-f64",
    "dense-symmetric-eigenvalues-f64", "dense-symmetric-eigen-f64", "dense-eigenvalues-f64",
    "dense-singular-values-f64", "sparse-multiply-vector-f64", "sparse-cg-f64",
    "sparse-gmres-f64", "geometry-multiply4-f64", "geometry-multiply4-f32",
    "geometry-inverse4-f64", "geometry-inverse4-f32", "geometry-rotate-f32",
};
enum { operation_count = sizeof names / sizeof names[0] };

static double run(int k, int stated, long reps) {
    size_t dense_n = stated ? 256 : 16, general_n = stated ? 128 : 16;
    size_t tall_n = stated ? 128 : 8, eigen_n = stated ? 192 : 16;
    size_t grid = stated ? 512 : 8, cg_grid = stated ? 48 : 8, gmres_grid = stated ? 32 : 8;
    size_t many = stated ? 100000 : 64;
    state = (uint64_t)(k + 1);
    switch (k) {
    case 0: return multiply_f64(dense_n, reps);
    case 1: return multiply_f32(dense_n, reps);
    case 2: return lu_solve_f64(dense_n, reps);
    case 3: return lu_solve_f32(dense_n, reps);
    case 4: return cholesky_f64(dense_n, reps);
    case 5: return qr_f64(dense_n, reps);
    case 6: return least_squares_f64(tall_n, reps);
    case 7: return symmetric_eigenvalues_f64(dense_n, reps);
    case 8: return symmetric_eigen_f64(eigen_n, reps);
    case 9: return eigenvalues_f64(general_n, reps);
    case 10: return singular_values_f64(eigen_n, reps);
    case 11: return sparse_multiply_f64(grid, reps);
    case 12: return sparse_cg_f64(cg_grid, reps);
    case 13: return sparse_gmres_f64(gmres_grid, reps);
    case 14: return multiply4_f64(many, reps);
    case 15: return multiply4_f32(many, reps);
    case 16: return inverse4_f64(many, reps);
    case 17: return inverse4_f32(many, reps);
    default: return rotate_f32(many, reps);
    }
}

int main(int argc, char **argv) {
    int stated = 0, all = 1, chosen = 0;
    long reps = 1;
    if (argc == 3) {
        char *end;
        stated = 1;
        reps = strtol(argv[2], &end, 10);
        if (*end || reps < 0) goto usage;
        all = strcmp(argv[1], "all") == 0;
        if (!all) {
            chosen = operation_count;
            for (int k = 0; k < operation_count; k++)
                if (strcmp(argv[1], names[k]) == 0) chosen = k;
            if (chosen == operation_count) goto usage;
        }
    } else if (argc != 1) {
        goto usage;
    }
    gsl_set_error_handler_off();
    for (int k = 0; k < operation_count; k++)
        if (all || k == chosen) printf("%s %.17g\n", names[k], run(k, stated, reps));
    return 0;
usage:
    fprintf(stderr, "usage: linalg [OP|all REPS]\n");
    return 2;
}
