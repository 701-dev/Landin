/* The reference of the library's methods part: the operations of
   compiler/tests/fixtures/runtime/measure-library-methods on the same
   inputs, by FFTW and GSL, and by a plain C loop where neither has the
   operation (filters, the grid's assembly and rate, k-means and the
   nearest neighbours).  methods.json names each.

       methods            every operation once, small
       methods OP REPS    OP REPS times at its stated size
       methods all REPS   every operation so, in order

   Each line is the operation's name and the sum over its repetitions of
   the number it computes; REPS 0 makes the inputs and any plan and
   prints 0. */
#include <float.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <fftw3.h>
#include <gsl/gsl_blas.h>
#include <gsl/gsl_cdf.h>
#include <gsl/gsl_errno.h>
#include <gsl/gsl_fit.h>
#include <gsl/gsl_integration.h>
#include <gsl/gsl_matrix.h>
#include <gsl/gsl_multifit.h>
#include <gsl/gsl_multimin.h>
#include <gsl/gsl_odeiv2.h>
#include <gsl/gsl_roots.h>
#include <gsl/gsl_spline.h>
#include <gsl/gsl_statistics.h>
#include <gsl/gsl_vector.h>

static uint64_t state;

static void start(int operation) { state = 0x1000 + (uint64_t)operation; }

static uint64_t next(void) {
  state += 0x9E3779B97F4A7C15ull;
  uint64_t z = state;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
  return z ^ (z >> 31);
}

static double unit(void) { return (double)(next() >> 11) * 0x1.0p-53; }
static double signed_unit(void) { return 2.0 * unit() - 1.0; }

#define BIG 1048576
static double fa[BIG], fb[BIG], fc[BIG], fd[BIG], fe[BIG];
static float ga[BIG];
static size_t ua[BIG], ub[BIG];
static unsigned char held[262144];

static size_t pick(int stated, size_t large, size_t little) {
  return stated ? large : little;
}

static double absolute_sum(const double *v, size_t n) {
  double total = 0.0;
  for (size_t i = 0; i < n; i++) total += fabs(v[i]);
  return total;
}

static double magnitudes(const fftw_complex *v, size_t n) {
  double total = 0.0;
  for (size_t i = 0; i < n; i++) total += fabs(v[i][0]) + fabs(v[i][1]);
  return total;
}

/* fourier: FFTW, FFTW_ESTIMATE, in place on a copy of the input. */
static double fourier_forward_f64(int stated, long reps) {
  size_t n = pick(stated, 65536, 64);
  fftw_complex *input = fftw_malloc(sizeof(fftw_complex) * n);
  fftw_complex *data = fftw_malloc(sizeof(fftw_complex) * n);
  for (size_t j = 0; j < n; j++) {
    double re = signed_unit();
    double im = signed_unit();
    input[j][0] = re;
    input[j][1] = im;
  }
  fftw_plan p = fftw_plan_dft_1d((int)n, data, data, FFTW_FORWARD, FFTW_ESTIMATE);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    memcpy(data, input, sizeof(fftw_complex) * n);
    fftw_execute(p);
    result += magnitudes(data, n);
  }
  fftw_destroy_plan(p);
  fftw_free(input);
  fftw_free(data);
  return result;
}

static double fourier_forward_f32(int stated, long reps) {
  size_t n = pick(stated, 65536, 64);
  fftwf_complex *input = fftwf_malloc(sizeof(fftwf_complex) * n);
  fftwf_complex *data = fftwf_malloc(sizeof(fftwf_complex) * n);
  for (size_t j = 0; j < n; j++) {
    float re = (float)signed_unit();
    float im = (float)signed_unit();
    input[j][0] = re;
    input[j][1] = im;
  }
  fftwf_plan p = fftwf_plan_dft_1d((int)n, data, data, FFTW_FORWARD, FFTW_ESTIMATE);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    memcpy(data, input, sizeof(fftwf_complex) * n);
    fftwf_execute(p);
    double total = 0.0;
    for (size_t i = 0; i < n; i++)
      total += (double)fabsf(data[i][0]) + (double)fabsf(data[i][1]);
    result += total;
  }
  fftwf_destroy_plan(p);
  fftwf_free(input);
  fftwf_free(data);
  return result;
}

static double fourier_real_f64(int stated, long reps) {
  size_t n = pick(stated, 131072, 128);
  double *input = fftw_malloc(sizeof(double) * n);
  fftw_complex *output = fftw_malloc(sizeof(fftw_complex) * (n / 2 + 1));
  fftw_plan p = fftw_plan_dft_r2c_1d((int)n, input, output, FFTW_ESTIMATE);
  for (size_t j = 0; j < n; j++) input[j] = signed_unit();
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    fftw_execute(p);
    result += magnitudes(output, n / 2 + 1);
  }
  fftw_destroy_plan(p);
  fftw_free(input);
  fftw_free(output);
  return result;
}

static double fourier_prepare_f64(int stated, long reps) {
  size_t n = pick(stated, 65536, 64);
  fftw_complex *data = fftw_malloc(sizeof(fftw_complex) * n);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    fftw_plan p = fftw_plan_dft_1d((int)n, data, data, FFTW_FORWARD, FFTW_ESTIMATE);
    result += (double)n;
    fftw_destroy_plan(p);
  }
  fftw_free(data);
  return result;
}

/* filter: a plain C loop, as numeric/filter's fir and cascade compute. */
static double filter_fir_f64(int stated, long reps) {
  size_t taps = pick(stated, 64, 16);
  size_t n = pick(stated, 100000, 256);
  double t[64], s[64];
  for (size_t k = 0; k < taps; k++) t[k] = signed_unit() / (double)taps;
  for (size_t j = 0; j < n; j++) fa[j] = signed_unit();
  size_t kept = taps - 1;
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    for (size_t k = 0; k < kept; k++) s[k] = 0.0;
    for (size_t i = 0; i < n; i++) {
      double sum = 0.0;
      size_t inside = i + 1 < taps ? i + 1 : taps;
      for (size_t k = 0; k < inside; k++) sum += t[k] * fa[i - k];
      for (size_t k = inside; k < taps; k++) sum += t[k] * s[kept + i - k];
      fb[i] = sum;
    }
    for (size_t j = 0; j < kept; j++) s[j] = fa[n - kept + j];
    result += absolute_sum(fb, n);
  }
  return result;
}

/* An eighth-order Butterworth lowpass at 0.2 of the Nyquist frequency,
   designed as scipy.signal.butter does (fs = 2, prewarped, bilinear),
   each section scaled to a gain of 1 at zero frequency. */
static double filter_cascade_f64(int stated, long reps) {
  size_t n = pick(stated, 500000, 256);
  for (size_t j = 0; j < n; j++) fa[j] = signed_unit();
  enum { order = 8, count = 4 };
  double b0[count], b1[count], b2[count], a1[count], a2[count], st[2 * count];
  double warped = 4.0 * tan(M_PI * 0.2 / 2.0);
  for (int k = 0; k < count; k++) {
    double angle = M_PI * (2.0 * k + order + 1) / (2.0 * order);
    double pr = warped * cos(angle), pi = warped * sin(angle);
    /* z = (4 + s)/(4 - s) */
    double nr = 4.0 + pr, ni = pi, dr = 4.0 - pr, di = -pi;
    double d = dr * dr + di * di;
    double zr = (nr * dr + ni * di) / d, zi = (ni * dr - nr * di) / d;
    a1[k] = -2.0 * zr;
    a2[k] = zr * zr + zi * zi;
    double g = (1.0 + a1[k] + a2[k]) / 4.0;
    b0[k] = g;
    b1[k] = 2.0 * g;
    b2[k] = g;
  }
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    for (int k = 0; k < 2 * count; k++) st[k] = 0.0;
    for (size_t i = 0; i < n; i++) {
      double x = fa[i];
      for (int k = 0; k < count; k++) {
        double y = b0[k] * x + st[2 * k];
        st[2 * k] = b1[k] * x - a1[k] * y + st[2 * k + 1];
        st[2 * k + 1] = b2[k] * x - a2[k] * y;
        x = y;
      }
      fb[i] = x;
    }
    result += absolute_sum(fb, n);
  }
  return result;
}

/* statistics: GSL. */
static double statistics_variance_f64(int stated, long reps) {
  size_t n = pick(stated, 1000000, 1000);
  for (size_t j = 0; j < n; j++) fa[j] = signed_unit();
  double result = 0.0;
  for (long r = 0; r < reps; r++) result += gsl_stats_variance(fa, 1, n);
  return result;
}

static double statistics_variance_f32(int stated, long reps) {
  size_t n = pick(stated, 1000000, 1000);
  for (size_t j = 0; j < n; j++) ga[j] = (float)signed_unit();
  double result = 0.0;
  for (long r = 0; r < reps; r++) result += gsl_stats_float_variance(ga, 1, n);
  return result;
}

static double statistics_regression_f64(int stated, long reps) {
  size_t n = pick(stated, 1000000, 1000);
  for (size_t j = 0; j < n; j++) {
    double x = 10.0 * unit();
    fa[j] = x;
    fb[j] = 2.0 * x + 1.0 + signed_unit();
  }
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double c0, c1, cov00, cov01, cov11, sumsq;
    gsl_fit_linear(fa, 1, fb, 1, n, &c0, &c1, &cov00, &cov01, &cov11, &sumsq);
    result += c1 + c0;
  }
  return result;
}

/* distribution: GSL's cdf. */
static double distribution_normal_below_f64(int stated, long reps) {
  size_t n = pick(stated, 50000, 1000);
  for (size_t j = 0; j < n; j++) fa[j] = 16.0 * unit() - 8.0;
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double total = 0.0;
    for (size_t j = 0; j < n; j++) total += gsl_cdf_ugaussian_P(fa[j]);
    result += total;
  }
  return result;
}

static double distribution_gamma_below_f64(int stated, long reps) {
  size_t n = pick(stated, 10000, 200);
  for (size_t j = 0; j < n; j++) {
    fa[j] = 0.5 + 20.0 * unit();
    fb[j] = 40.0 * unit();
  }
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double total = 0.0;
    for (size_t j = 0; j < n; j++) total += gsl_cdf_gamma_P(fb[j], fa[j], 1.0);
    result += total;
  }
  return result;
}

static double distribution_student_t_quantile_f64(int stated, long reps) {
  size_t n = pick(stated, 100, 20);
  for (size_t j = 0; j < n; j++) {
    fa[j] = 0.001 + 0.998 * unit();
    fb[j] = 1.0 + 29.0 * unit();
  }
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double total = 0.0;
    for (size_t j = 0; j < n; j++) total += fabs(gsl_cdf_tdist_Pinv(fa[j], fb[j]));
    result += total;
  }
  return result;
}

/* ode: GSL odeiv2's driver; Van der Pol's oscillator from (2, 0). */
static int van_der_pol(double t, const double y[], double f[], void *params) {
  (void)t;
  double mu = *(double *)params;
  f[0] = y[1];
  f[1] = mu * (1.0 - y[0] * y[0]) * y[1] - y[0];
  return GSL_SUCCESS;
}

static int van_der_pol_jacobian(double t, const double y[], double *dfdy, double dfdt[],
                                void *params) {
  (void)t;
  double mu = *(double *)params;
  dfdy[0] = 0.0;
  dfdy[1] = 1.0;
  dfdy[2] = -2.0 * mu * y[0] * y[1] - 1.0;
  dfdy[3] = mu * (1.0 - y[0] * y[0]);
  dfdt[0] = 0.0;
  dfdt[1] = 0.0;
  return GSL_SUCCESS;
}

static double ode_run(const gsl_odeiv2_step_type *kind, double mu, double finish,
                      double relative, double absolute, long reps) {
  gsl_odeiv2_system system = {van_der_pol, van_der_pol_jacobian, 2, &mu};
  gsl_odeiv2_driver *d = gsl_odeiv2_driver_alloc_y_new(&system, kind, 1e-6, absolute, relative);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double y[2] = {2.0, 0.0};
    double t = 0.0;
    gsl_odeiv2_driver_reset(d);
    int status = gsl_odeiv2_driver_apply(d, &t, finish, y);
    if (status != GSL_SUCCESS) {
      fprintf(stderr, "ode: status %d\n", status);
      exit(1);
    }
    result += fabs(y[0]) + fabs(y[1]);
  }
  gsl_odeiv2_driver_free(d);
  return result;
}

static double ode_dormand_prince_f64(int stated, long reps) {
  return ode_run(gsl_odeiv2_step_rkf45, 1.0, stated ? 200.0 : 2.0, 1e-10, 1e-12, reps);
}

static double ode_rodas_f64(int stated, long reps) {
  return ode_run(gsl_odeiv2_step_msbdf, 1000.0, stated ? 3000.0 : 1.0, 1e-8, 1e-10, reps);
}

/* optimize: GSL multimin. */
static double rosenbrock_f(const gsl_vector *x, void *params) {
  (void)params;
  double value = 0.0;
  for (size_t i = 0; i < x->size / 2; i++) {
    double a = gsl_vector_get(x, 2 * i), b = gsl_vector_get(x, 2 * i + 1);
    double t1 = b - a * a, t2 = 1.0 - a;
    value += 100.0 * t1 * t1 + t2 * t2;
  }
  return value;
}

static void rosenbrock_df(const gsl_vector *x, void *params, gsl_vector *g) {
  (void)params;
  for (size_t i = 0; i < x->size / 2; i++) {
    double a = gsl_vector_get(x, 2 * i), b = gsl_vector_get(x, 2 * i + 1);
    double t1 = b - a * a, t2 = 1.0 - a;
    gsl_vector_set(g, 2 * i, -400.0 * a * t1 - 2.0 * t2);
    gsl_vector_set(g, 2 * i + 1, 200.0 * t1);
  }
}

static void rosenbrock_fdf(const gsl_vector *x, void *params, double *f, gsl_vector *g) {
  *f = rosenbrock_f(x, params);
  rosenbrock_df(x, params, g);
}

/* BFGS (GSL's vector_bfgs2, first step 0.01, line search tolerance 0.1)
   until the gradient's largest element is at most 1e-8, the test
   numeric/optimize's bfgs makes. */
static double optimize_bfgs_f64(int stated, long reps) {
  size_t n = pick(stated, 64, 4);
  gsl_multimin_function_fdf f = {rosenbrock_f, rosenbrock_df, rosenbrock_fdf, n, NULL};
  gsl_multimin_fdfminimizer *m =
      gsl_multimin_fdfminimizer_alloc(gsl_multimin_fdfminimizer_vector_bfgs2, n);
  gsl_vector *x = gsl_vector_alloc(n);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    for (size_t i = 0; i < n / 2; i++) {
      gsl_vector_set(x, 2 * i, -1.2);
      gsl_vector_set(x, 2 * i + 1, 1.0);
    }
    gsl_multimin_fdfminimizer_set(m, &f, x, 0.01, 0.1);
    for (int iteration = 0; iteration < 100000; iteration++) {
      if (gsl_multimin_fdfminimizer_iterate(m) != GSL_SUCCESS) break;
      gsl_vector *g = gsl_multimin_fdfminimizer_gradient(m);
      if (fabs(gsl_vector_get(g, gsl_blas_idamax(g))) <= 1e-8) break;
    }
    gsl_vector *at = gsl_multimin_fdfminimizer_x(m);
    double total = 0.0;
    for (size_t i = 0; i < n; i++) total += gsl_vector_get(at, i);
    result += total;
  }
  gsl_vector_free(x);
  gsl_multimin_fdfminimizer_free(m);
  return result;
}

static double bowl(const gsl_vector *x, void *params) {
  (void)params;
  double value = 0.0;
  for (size_t i = 0; i < x->size; i++) {
    double d = gsl_vector_get(x, i) - 1.0;
    value += (double)(i + 1) * d * d;
  }
  return value;
}

/* Nelder and Mead's simplex (GSL's nmsimplex2) from 0, steps 0.5, until
   the simplex's size is at most 1e-8. */
static double optimize_nelder_mead_f64(int stated, long reps) {
  size_t n = pick(stated, 16, 2);
  gsl_multimin_function f = {bowl, n, NULL};
  gsl_multimin_fminimizer *m =
      gsl_multimin_fminimizer_alloc(gsl_multimin_fminimizer_nmsimplex2, n);
  gsl_vector *x = gsl_vector_alloc(n);
  gsl_vector *step = gsl_vector_alloc(n);
  gsl_vector_set_all(step, 0.5);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    gsl_vector_set_all(x, 0.0);
    gsl_multimin_fminimizer_set(m, &f, x, step);
    for (int iteration = 0; iteration < 10000000; iteration++) {
      if (gsl_multimin_fminimizer_iterate(m) != GSL_SUCCESS) break;
      if (gsl_multimin_test_size(gsl_multimin_fminimizer_size(m), 1e-8) == GSL_SUCCESS) break;
    }
    gsl_vector *at = gsl_multimin_fminimizer_x(m);
    double total = 0.0;
    for (size_t i = 0; i < n; i++) total += gsl_vector_get(at, i);
    result += total;
  }
  gsl_vector_free(step);
  gsl_vector_free(x);
  gsl_multimin_fminimizer_free(m);
  return result;
}

/* calculus: GSL's QAG with the 15-point rule, and Brent's root. */
struct wave { double a, b; };

static double damped(double x, void *params) {
  struct wave *w = params;
  return exp(-w->a * x) * cos(w->b * x);
}

static double calculus_integrate_f64(int stated, long reps) {
  size_t n = pick(stated, 400, 2);
  for (size_t j = 0; j < n; j++) {
    fa[j] = 0.5 + 2.0 * unit();
    fb[j] = 10.0 * unit();
  }
  gsl_integration_workspace *w = gsl_integration_workspace_alloc(1000);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double total = 0.0;
    for (size_t j = 0; j < n; j++) {
      struct wave parameters = {fa[j], fb[j]};
      gsl_function f = {damped, &parameters};
      double value, error;
      gsl_integration_qag(&f, 0.0, 10.0, 0.0, 1e-10, 1000, GSL_INTEG_GAUSS15, w, &value,
                          &error);
      total += fabs(value);
    }
    result += total;
  }
  gsl_integration_workspace_free(w);
  return result;
}

static double slanted_cosine(double x, void *params) {
  return cos(x) - *(double *)params * x;
}

static double calculus_root_f64(int stated, long reps) {
  size_t n = pick(stated, 10000, 10);
  for (size_t j = 0; j < n; j++) fa[j] = 0.5 + unit();
  gsl_root_fsolver *s = gsl_root_fsolver_alloc(gsl_root_fsolver_brent);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double total = 0.0;
    for (size_t j = 0; j < n; j++) {
      gsl_function f = {slanted_cosine, &fa[j]};
      gsl_root_fsolver_set(s, &f, 0.0, 2.0);
      for (int iteration = 0; iteration < 200; iteration++) {
        gsl_root_fsolver_iterate(s);
        double lower = gsl_root_fsolver_x_lower(s), upper = gsl_root_fsolver_x_upper(s);
        if (gsl_root_test_interval(lower, upper, 0.0, 4.0 * DBL_EPSILON) == GSL_SUCCESS) break;
      }
      total += gsl_root_fsolver_root(s);
    }
    result += total;
  }
  gsl_root_fsolver_free(s);
  return result;
}

/* interpolation: GSL's natural cubic spline. */
static void spline_nodes(size_t n) {
  for (size_t i = 0; i < n; i++) {
    fa[i] = (double)i + 0.25 + 0.5 * unit();
    fb[i] = signed_unit();
  }
}

static double interpolation_natural_spline_f64(int stated, long reps) {
  size_t n = pick(stated, 100000, 64);
  spline_nodes(n);
  gsl_spline *spline = gsl_spline_alloc(gsl_interp_cspline, n);
  gsl_interp_accel *accel = gsl_interp_accel_alloc();
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    gsl_spline_init(spline, fa, fb, n);
    double total = 0.0;
    for (int q = 0; q < 16; q++) {
      double t = ((double)q + 0.5) * (double)(n - 1) / 16.0;
      total += gsl_spline_eval(spline, t, accel);
    }
    result += total;
  }
  gsl_interp_accel_free(accel);
  gsl_spline_free(spline);
  return result;
}

static double interpolation_cubic_f64(int stated, long reps) {
  size_t n = pick(stated, 100000, 64);
  size_t queries = pick(stated, 100000, 64);
  spline_nodes(n);
  for (size_t q = 0; q < queries; q++) fe[q] = 1.0 + (double)(n - 3) * unit();
  gsl_spline *spline = gsl_spline_alloc(gsl_interp_cspline, n);
  gsl_interp_accel *accel = gsl_interp_accel_alloc();
  gsl_spline_init(spline, fa, fb, n);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double total = 0.0;
    for (size_t q = 0; q < queries; q++) total += fabs(gsl_spline_eval(spline, fe[q], accel));
    result += total;
  }
  gsl_interp_accel_free(accel);
  gsl_spline_free(spline);
  return result;
}

/* pde: the five-point diffusion on an N by N grid of the unit square as
   numeric/pde's grid assembles it, in compressed rows, by a plain C loop:
   the left side (x = 0) of fixed values, the others of fixed outward
   gradients, Γ = 1.5. */
struct grid_system { size_t n, side, *starts, *indices, *diagonal; double *values, *source; };

static struct grid_system grid_pattern(size_t side) {
  struct grid_system s = {side * side, side, ua, ub, ua + side * side + 1, fa, fb};
  size_t at = 0;
  for (size_t node = 0; node < s.n; node++) {
    size_t i = node % side, j = node / side;
    s.starts[node] = at;
    if (j > 0) s.indices[at++] = node - side;
    if (i > 0) s.indices[at++] = node - 1;
    s.diagonal[node] = at;
    s.indices[at++] = node;
    if (i + 1 < side) s.indices[at++] = node + 1;
    if (j + 1 < side) s.indices[at++] = node + side;
  }
  s.starts[s.n] = at;
  return s;
}

static size_t place(struct grid_system *s, size_t row, size_t column) {
  size_t at = s->starts[row];
  while (s->indices[at] != column) at++;
  return at;
}

static void couple(struct grid_system *s, size_t row, size_t column, double c) {
  if (held[column])
    s->source[row] -= c * s->source[column];
  else if (row == column)
    s->values[s->diagonal[row]] += c;
  else
    s->values[place(s, row, column)] += c;
}

/* sides: fe[0..side) fixed values at x = 0, then the gradients at x = 1,
   y = 0 and y = 1, side values each, in the order of their nodes. */
static void grid_assemble(struct grid_system *s, const double *sides, double diffusivity) {
  size_t side = s->side, n = s->n;
  double h = 1.0 / (double)(side - 1);
  for (size_t at = 0; at < s->starts[n]; at++) s->values[at] = 0.0;
  for (size_t node = 0; node < n; node++) {
    s->source[node] = 0.0;
    held[node] = 0;
  }
  for (size_t j = 0; j < side; j++) {
    size_t node = j * side;
    held[node] = 1;
    s->source[node] = sides[j];
    s->values[s->diagonal[node]] = 1.0;
  }
  for (size_t node = 0; node < n; node++) {
    if (held[node]) continue;
    size_t index[2] = {node % side, node / side};
    size_t stride[2] = {1, side};
    for (int a = 0; a < 2; a++) {
      size_t other = index[1 - a];
      double area = (other == 0 || other == side - 1) ? h / 2.0 : h;
      double coefficient = diffusivity * area / h;
      /* The place along the side: the other axis's index. */
      if (index[a] > 0) {
        couple(s, node, node, coefficient);
        couple(s, node, node - stride[a], -coefficient);
      } else {
        s->source[node] += diffusivity * area * sides[(2 * a) * side + other];
      }
      if (index[a] + 1 < side) {
        couple(s, node, node, coefficient);
        couple(s, node, node + stride[a], -coefficient);
      } else {
        s->source[node] += diffusivity * area * sides[(2 * a + 1) * side + other];
      }
    }
  }
}

static void grid_sides(size_t side) {
  for (size_t k = 0; k < 4 * side; k++) fe[k] = signed_unit();
}

static double pde_grid_diffusion_f64(int stated, long reps) {
  size_t side = pick(stated, 250, 8);
  grid_sides(side);
  struct grid_system s = grid_pattern(side);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    grid_assemble(&s, fe, 1.5);
    result += absolute_sum(s.values, s.starts[s.n]) + absolute_sum(s.source, s.n);
  }
  return result;
}

static double pde_rate_f64(int stated, long reps) {
  size_t side = pick(stated, 400, 8);
  grid_sides(side);
  size_t n = side * side;
  for (size_t i = 0; i < n; i++) fc[i] = signed_unit();
  struct grid_system s = grid_pattern(side);
  grid_assemble(&s, fe, 1.5);
  double h = 1.0 / (double)(side - 1);
  for (size_t node = 0; node < n; node++) {
    size_t i = node % side, j = node / side;
    double wx = (i == 0 || i == side - 1) ? h / 2.0 : h;
    double wy = (j == 0 || j == side - 1) ? h / 2.0 : h;
    fd[node] = 1.0 * wx * wy;
  }
  double *into = fe + side * 4;
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    for (size_t i = 0; i < n; i++) {
      if (held[i]) {
        into[i] = 0.0;
      } else {
        double total = s.source[i];
        for (size_t at = s.starts[i]; at < s.starts[i + 1]; at++)
          total -= s.values[at] * fc[s.indices[at]];
        into[i] = total / fd[i];
      }
    }
    result += absolute_sum(into, n);
  }
  return result;
}

/* learn: Lloyd's k-means as numeric/learn's kmeans iterates, a plain C
   loop; no cluster empties on these data. */
static double learn_kmeans_f64(int stated, long reps) {
  size_t rows = pick(stated, 5000, 200), k = 8, d = 4;
  for (size_t j = 0; j < rows * d; j++) fa[j] = unit();
  double centres[32], sums[32], sizes[8];
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    memcpy(centres, fa, sizeof(double) * k * d);
    size_t iterations = 0;
    int converged = 0;
    while (iterations < 10 && !converged) {
      int changed = iterations == 0;
      memset(sums, 0, sizeof sums);
      memset(sizes, 0, sizeof sizes);
      for (size_t i = 0; i < rows; i++) {
        size_t best = 0;
        double best_distance = 0.0;
        for (size_t c = 0; c < k; c++) {
          double distance = 0.0;
          for (size_t f = 0; f < d; f++) {
            double e = fa[i * d + f] - centres[c * d + f];
            distance += e * e;
          }
          if (c == 0 || distance < best_distance) {
            best = c;
            best_distance = distance;
          }
        }
        if (ua[i] != best) changed = 1;
        ua[i] = best;
        for (size_t f = 0; f < d; f++) sums[best * d + f] += fa[i * d + f];
        sizes[best] += 1.0;
      }
      for (size_t c = 0; c < k; c++) {
        if (sizes[c] == 0.0) {
          fprintf(stderr, "kmeans: an empty cluster\n");
          exit(1);
        }
        double scale = 1.0 / sizes[c];
        for (size_t f = 0; f < d; f++) centres[c * d + f] = sums[c * d + f] * scale;
      }
      iterations++;
      converged = !changed;
    }
    double inertia = 0.0;
    for (size_t i = 0; i < rows; i++) {
      size_t best = 0;
      double best_distance = 0.0;
      for (size_t c = 0; c < k; c++) {
        double distance = 0.0;
        for (size_t f = 0; f < d; f++) {
          double e = fa[i * d + f] - centres[c * d + f];
          distance += e * e;
        }
        if (c == 0 || distance < best_distance) {
          best = c;
          best_distance = distance;
        }
      }
      if (!converged) ua[i] = best;
      size_t c = ua[i];
      double distance = 0.0;
      for (size_t f = 0; f < d; f++) {
        double e = fa[i * d + f] - centres[c * d + f];
        distance += e * e;
      }
      inertia += distance;
    }
    result += inertia;
  }
  return result;
}

/* Ordinary least squares with an intercept: GSL's multifit_linear on
   the data with a column of ones before them. */
static double learn_least_squares_f64(int stated, long reps) {
  size_t rows = pick(stated, 8000, 100), columns = 16;
  gsl_matrix *x = gsl_matrix_alloc(rows, columns + 1);
  gsl_vector *y = gsl_vector_alloc(rows);
  gsl_vector *c = gsl_vector_alloc(columns + 1);
  gsl_matrix *cov = gsl_matrix_alloc(columns + 1, columns + 1);
  for (size_t i = 0; i < rows; i++) {
    double target = 3.0;
    gsl_matrix_set(x, i, 0, 1.0);
    for (size_t j = 0; j < columns; j++) {
      double v = signed_unit();
      gsl_matrix_set(x, i, j + 1, v);
      target += (double)(j + 1) * v;
    }
    gsl_vector_set(y, i, target + 0.1 * signed_unit());
  }
  gsl_multifit_linear_workspace *w = gsl_multifit_linear_alloc(rows, columns + 1);
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double chisq;
    gsl_multifit_linear(x, y, c, cov, &chisq, w);
    double total = 0.0;
    for (size_t j = 0; j <= columns; j++) total += gsl_vector_get(c, j);
    result += total;
  }
  gsl_multifit_linear_free(w);
  gsl_matrix_free(cov);
  gsl_vector_free(c);
  gsl_vector_free(y);
  gsl_matrix_free(x);
  return result;
}

/* The 5 nearest by brute force, a plain C loop: each sample's distance,
   the square root of the squared differences added in the features'
   order, kept among the five least, the smaller row first on a tie. */
static double learn_nearest_f64(int stated, long reps) {
  size_t rows = pick(stated, 20000, 200), queries = pick(stated, 300, 10);
  for (size_t j = 0; j < rows * 3; j++) fa[j] = unit();
  for (size_t j = 0; j < queries * 3; j++) fc[j] = unit();
  double result = 0.0;
  for (long r = 0; r < reps; r++) {
    double total = 0.0;
    for (size_t q = 0; q < queries; q++) {
      double best[5];
      size_t count = 0;
      const double *p = fc + 3 * q;
      for (size_t i = 0; i < rows; i++) {
        double e0 = fa[3 * i] - p[0], e1 = fa[3 * i + 1] - p[1], e2 = fa[3 * i + 2] - p[2];
        double distance = sqrt(e0 * e0 + e1 * e1 + e2 * e2);
        if (count == 5 && !(distance < best[4])) continue;
        size_t at = count < 5 ? count++ : 4;
        while (at > 0 && distance < best[at - 1]) {
          best[at] = best[at - 1];
          at--;
        }
        best[at] = distance;
      }
      for (size_t i = 0; i < 5; i++) total += best[i];
    }
    result += total;
  }
  return result;
}

struct operation {
  const char *name;
  double (*run)(int stated, long reps);
};

static const struct operation operations[] = {
    {"fourier-forward-f64", fourier_forward_f64},
    {"fourier-forward-f32", fourier_forward_f32},
    {"fourier-real-f64", fourier_real_f64},
    {"fourier-prepare-f64", fourier_prepare_f64},
    {"filter-fir-f64", filter_fir_f64},
    {"filter-cascade-f64", filter_cascade_f64},
    {"statistics-variance-f64", statistics_variance_f64},
    {"statistics-variance-f32", statistics_variance_f32},
    {"statistics-regression-f64", statistics_regression_f64},
    {"distribution-normal-below-f64", distribution_normal_below_f64},
    {"distribution-gamma-below-f64", distribution_gamma_below_f64},
    {"distribution-student-t-quantile-f64", distribution_student_t_quantile_f64},
    {"ode-dormand-prince-f64", ode_dormand_prince_f64},
    {"ode-rodas-f64", ode_rodas_f64},
    {"optimize-bfgs-f64", optimize_bfgs_f64},
    {"optimize-nelder-mead-f64", optimize_nelder_mead_f64},
    {"calculus-integrate-f64", calculus_integrate_f64},
    {"calculus-root-f64", calculus_root_f64},
    {"interpolation-natural-spline-f64", interpolation_natural_spline_f64},
    {"interpolation-cubic-f64", interpolation_cubic_f64},
    {"pde-grid-diffusion-f64", pde_grid_diffusion_f64},
    {"pde-rate-f64", pde_rate_f64},
    {"learn-kmeans-f64", learn_kmeans_f64},
    {"learn-least-squares-f64", learn_least_squares_f64},
    {"learn-nearest-f64", learn_nearest_f64},
};

#define COUNT (sizeof operations / sizeof operations[0])

static void report(size_t i, int stated, long reps) {
  start((int)i);
  double value = operations[i].run(stated, reps);
  printf("%s %.17g\n", operations[i].name, value);
}

int main(int argc, char **argv) {
  gsl_set_error_handler_off();
  if (argc == 1) {
    for (size_t i = 0; i < COUNT; i++) report(i, 0, 1);
    return 0;
  }
  if (argc != 3) {
    fprintf(stderr, "usage: methods [OP|all REPS]\n");
    return 1;
  }
  char *end;
  long reps = strtol(argv[2], &end, 10);
  if (*end != '\0' || reps < 0) {
    fprintf(stderr, "usage: methods [OP|all REPS]\n");
    return 1;
  }
  int found = 0;
  for (size_t i = 0; i < COUNT; i++) {
    if (strcmp(argv[1], "all") == 0 || strcmp(argv[1], operations[i].name) == 0) {
      report(i, 1, reps);
      found = 1;
    }
  }
  if (!found) {
    fprintf(stderr, "usage: methods [OP|all REPS]\n");
    return 1;
  }
  return 0;
}
