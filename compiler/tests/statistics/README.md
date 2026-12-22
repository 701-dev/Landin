# Statistics and probability: values computed outside the program

`numeric/distribution` and `numeric/statistics` are held to the error each
routine states by values computed outside the program, each fixture's by
one of the reference programs here, which names the versions it used
(SciPy 1.17.1, NumPy 2.4.4, mpmath 1.4.1, statsmodels 0.14.6) and prints
or writes the f64 values the fixtures hold. They run as

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.scipy p.numpy p.statsmodels])' \
      -c python3 compiler/tests/statistics/answers_NAME.py

None of these packages is part of the pinned environment: the fixtures
keep the values, and these programs are how they were computed. Every
fixture holds both widths and exits 42 only when every check holds; a
fixture with more than 41 checks numbers its failures past 42, so no
failure reads as a pass. The routines use only IEEE arithmetic and
`core/math`, so every target computes the same bits, and the draws from a
seed are the same on every target.

## Descriptive statistics

| fixture | what it holds |
|---|---|
| statistics-moments | `add`, `moments_of` and `combine` of two halves on 1e9 + {4, 7, 13, 16} (f64), 1e4 + {4, 7, 13, 16} (f32) and 300 LCG values offset + k²/16 (f64) or + k²/64 (f32): mean, m2-m4, both variances, deviation, skewness, kurtosis and the adjusted forms within b = 4 n ε κ (streaming, combined) or 4 (n ε + (n ε κ)²) (two-pass) of the exact values; empty, one, constant, NaN and infinite data |
| statistics-quantiles | type-7 `quantile` at eleven chances and `median` of 13 and 12 values sorted by core/sort, exactly NumPy's (f32: NumPy at f64 on the f32 data, rounded); `histogram` counts exactly numpy.histogram's in 4, 5 and 10 bins, values on edges, at `upper`, below, above, ±infinity and NaN, the tenths on rounded edges; p outside [0, 1], NaN, empty, single and NaN data |
| statistics-correlation | `add_pair`, `pairs_of` and `combine_pairs` on five sets (hand-written; 200 pairs far from zero; y = 3x + 1; y = 7 - 2x; 100 independent): means, sums of squares, co-moment, covariances and r within the moments bounds of the exact values, r of the lines ±1 within ε; empty, one, constant, NaN and infinite data |

The survey cases in statistics-moments and statistics-quantiles use
`python3 compiler/tests/statistics/answers_survey.py`. At both widths the
weighted mean and central sums match the exact fractions, and the nine
unsorted quantiles match independently sorted ranks including ties.
A zero weight masks a NaN. The fixtures also check empty input, invalid
weights, a singleton and the unused tail of the scratch slice.

Reference program: compiler/tests/statistics/answers_descriptive.py
(SciPy 1.17.1, NumPy 2.4.4, mpmath 1.4.1).

### Errors measured, as a fraction of each fixture's bound (largest check)

| data | streaming | two-pass | combined |
|---|---|---|---|
| f64 four values, κ 2.1e8 | 1.1e-11 | 5.8e-5 | 1.1e-11 |
| f64 300 values, κ 3.2e7 | 1.3e-3 | 1.3e-4 | 2.4e-5 |
| f32 four values, κ 2,100 | 9.3e-6 | 6.3e-3 | 9.3e-6 |
| f32 300 values, κ 1,950 | 5.3e-4 | 2.2e-3 | 1.5e-4 |

Correlation: every check below 1.1% of its bound; r of the two lines is one
or two ulp inside ±1 (2^-53 or 2^-52 from it), as SciPy's pearsonr gives
(1 - 2^-52, -1 + 2^-53).

The textbook one-pass Σx² - (Σx)²/n: -512 for the four values' m2 = 90 at f64,
96 at f32; 262,144 for the 300's 290,940.56 at f64, 14,336 for 7,867.19 at f32.

## The continuous families

| Fixture | What it holds |
|---|---|
| `distribution-continuous-symmetric` | 156 rows: the uniform, normal and log-normal families' densities, log-densities, both tails, both quantiles and both round trips (`below` of `quantile`, `above` of `quantile_above`), at f64 against mpmath's 40-digit values within each routine's stated bound, and at f32 within one float where the inputs are f32 floats; tails to 1e-300, the normal at 37.5 deviations. |
| `distribution-continuous-student-t` | 117 rows: Student's t of 0.5, 3.5, 30, 10^6 and infinitely many degrees, `x` from -10^10 to 50, quantiles from 1e-300 (an infinity at 0.5 degrees) to 0.975; both tails at |t| = 3.7e148, 2.06 degrees, a quantile of 2.1e-270 at 1.83, where y is below 2^-900, and one of 1/2 + 2.7e-6 at 101,507 degrees. |
| `distribution-continuous-gamma` | 116 rows: the gamma of shapes 0.5, 2.5, 100 and 1000 at zero, near the mode and in both tails, quantiles from 1e-200; chi-squared of 1 and 50 degrees. |
| `distribution-continuous-exponential` | 115 rows: the exponential of rates 0.5 and 3, the Weibull of shapes 0.5, 1.5 and 5, quantiles from 1e-300. |
| `distribution-continuous-beta` | 191 rows: the beta of (1/2, 1/2), (2, 3), (1/4, 4) and (1000, 2000) at both ends, near the mean and in the tails; Snedecor's F of (1, 1), (3, 7), (500, 1000) and (1/2, 2). |

Each fixture is written by `compiler/tests/statistics/answers_continuous.py`
(mpmath 1.4.1, NumPy 2.4.4 for f32's rounding): a quantile's reference by
bisection over the floats, then Newton's method on the smaller tail, the
incomplete beta function's at as many digits as its argument's complement
needs.  A row's f64 bound is the routine's doc comment's figure rounded
up; a round trip's adds the quantile's bound times the slope.  The program
exits 42, or 100 + r (f64) or 150 + r (f32) for the first routine r that
missed, r = 8 x the family's place + the routine's number.

### The continuous families against mpmath

400 random inputs per routine, at 40 digits; parameters drawn as the doc
comments say (log-uniformly over their ranges), `x` the quantile of a
probability drawn uniformly from (0, 1) or log-uniformly down to 1e-300
from either end.  f64 error in ulp (of max(|result|, 1) for log-densities),
in brackets where the result is above 1e-20; every f32 result in the
sample was correctly rounded.

| Family | density | log | below | above | quantile | quantile_above |
|---|---|---|---|---|---|---|
| uniform | 1.14 | 0.61 | 0.96 | 1.09 | 0.50 | 0.50 |
| normal | 3.18 | 1.79 | 1.77 | 1.99 | 10.5 | 9.34 |
| log_normal | 223 (15.6) | 6.97 | 110 (11.2) | 128 (9.10) | 37.1 | 12.9 |
| exponential | 2.21 | 1.94 | 0.95 | 1.38 | 1.02 | 1.14 |
| gamma | 163 (22.3) | 1.90 | 5.69 | 5.53 | 6.04 | 4.68 |
| chi_squared | 130 (16.0) | 1.27 | 7.78 | 8.17 | 4.30 | 5.46 |
| beta | 343 (26.7) | 2.56 | 10.9 | 12.8 | 21.5 | 16.7 |
| student_t | 95.5 (10.3) | 1.01 | 4.54 | 3.96 | 3.98 [15.7] | 5.35 [31.9] |
| f | 145 (14.3) | 6.72 | 16.0 | 18.1 | 17.9 | 12.3 |
| weibull | 447 (13.1) | 1.81 | 1.44 | 367 (3.64) | 8.98 | 3.53 |

Student's t quantiles were measured again on 2,200 inputs when they came
to start from a closed form (1,292 and 908 a routine, `p` also within
10^-15 to 10^-1 of 1/2): the figure from 1 degree up, and in square
brackets below it, where the incomplete beta function's inverse finds them
and the result's sensitivity to `p` grows as 1/n; the fixture holds each
range to its own bound.

The large figures are far-tail densities and tails whose exponent is
several hundred: the result's relative error is that exponent's absolute
error, an ulp of log x (log-normal), (x/scale)^k (Weibull) or n log(n/m)
(the deviances), within the function's own sensitivity to `x`.  The
normal and log-normal quantiles' largest errors are where the mean and the
scaled deviate nearly cancel.  Some beta `quantile_above` inputs near 1 had no mpmath
reference (Newton did not converge at 40 digits) and are not in the
figure.

## The discrete families, the multivariate normal and the draws

| fixture | what it holds |
|---|---|
| distribution-discrete | the binomial, Poisson, geometric and negative binomial masses, log masses and both tails at 27 cases (far tails, k near n, the k << r expansion) against mpmath at 40 digits, 80 quantiles from below and above against an exact search, and the domain's edges (`no_count`, NaN, certain outcomes), at f64 and f32 |
| distribution-multivariate | a 3-dimensional normal: factor, log density and density at three points against mpmath (SciPy's logpdf within 2 ulp of it), an indefinite and a NaN covariance refused, 2000 draws' sample mean and covariance within four standard errors, first two draws pinned; f64 and f32 |
| distribution-draws-continuous | ten continuous families at 23 parameter sets, 600 draws each at f64: chi-squared fit over ten equal-probability bins (SciPy ppf edges) at p = 0.001, mean and variance within four standard errors where finite; three draws pinned per set, a digest of all draws; f32 draws are the f64 ones rounded once; domain errors give NaN and draw nothing |
| distribution-draws-discrete | four discrete families at 15 parameter sets (the inversion/rejection boundaries n·p and mean 9.9/10, a chance above 1/2), 1000 draws each: chi-squared fit over bins of about a tenth of the probability, mean and variance within four standard errors; three draws pinned per set, a digest; domain errors give `no_count` and draw nothing |

Reference scripts: `answers_discrete.py` (also the multivariate values) and
`answers_draws.py`. Pinned draws and digests are the program's own on Linux
x86-64.

Measured error (870 random inputs, about 215 per family, against mpmath at
30 digits, upper tails as integrals from 0):

| family | log mass (ulp) | mass (ulp per max(1, abs log p)) | below (ulp) | above (ulp) |
|---|---|---|---|---|
| binomial | 15.7 | 13.4 | 45 (k = 0; else 20) | 9.8 |
| Poisson | 16.1 | 11.2 | 7.7 | 9.7 |
| geometric | 1.4 | 0.8 (6.2 ulp absolute) | 1.1 | 9.5 |
| negative binomial | 7.3 | 5.1 | 8.9 | 7.9 |

Fixture times on Linux x86-64 (executable alone, debug refine's output):
distribution-discrete 8 ms, distribution-multivariate 6 ms,
distribution-draws-continuous 11 ms, distribution-draws-discrete 9 ms.
Draw counts: continuous 23 sets x (600 + 2 x 50) draws, discrete 15 sets x
(1000 + 2 x 20), multivariate 2 x 2000 vectors of 3 normals.

## The tests

| fixture | what it holds |
|---|---|
| `statistics-t-tests` | `t_test`, `t_test_paired`, `t_test_pooled` and `t_test_welch` on three one-sample sets, two paired sets and two pairs of samples of unequal sizes, each for the three alternatives (27 cases), and the edges of one value (NaN) and values all equal (t infinite, p = 0), at f64 and f32: the statistic within 4 ε and the p-value within 32 ε of the values SciPy 1.17.1's ttest_1samp, ttest_rel and ttest_ind define, computed to 40 digits with mpmath, relative, and the degrees of freedom (Welch's fractional) within 4 ε |
| `statistics-chi-squared` | `chi_squared_fit` on six sets of counts with 0 to 2 constraints, and `chi_squared_independence` on seven tables: two by two with and without Yates's correction, one whose cells are all within half a count of the expected (X² = 0), two by three, three by three, one row (no degrees of freedom: X² = 0, p = 1) and a strongly dependent two by two (p ≈ 5e-9), and a fit with no degrees of freedom left (p NaN); at f64 and f32 the statistic and the expected counts within 8 ε, the p-value within 32 ε of SciPy's chisquare and chi2_contingency's definitions to 40 digits, the degrees exact |
| `statistics-rank-tests` | `ranks` on three sets with ties (ranks and Σ(t³ - t) exact); `mann_whitney` (asymptotic) on five pairs of samples, with ties and without, each alternative; `mann_whitney_exact` on four pairs, one with a tie and one whose two-sided p is clipped to 1, each alternative; `wilcoxon` on four sets of differences with zeros and tied magnitudes, each alternative; `kruskal_wallis` on four groupings of two to four samples, with ties; `spearman` on four pairs, with ties, negative and perfectly monotone (ρ = 1, p = 0); at f64 and f32 the statistic within 4 ε and the p-value within 32 ε of SciPy 1.17.1's definitions to 40 digits, degrees exact or NaN; and the NaN edges: a NaN among ranked values, every difference zero, an empty sample, every value equal, a constant sample's correlation |

The references: `compiler/tests/statistics/answers_tests.py` (SciPy
1.17.1, NumPy 2.4.4, mpmath 1.4.1) prints each fixture's data and answers;
it asserts SciPy's own results within 2^-36 of the exact values it
writes.

Measured errors (least power-of-two bound that passes, in units of the
width's ε, relative; the fixtures' bounds are wider by 2 to 4 for the
distribution functions):

| routine | statistic, f64 | p, f64 | f32 |
|---|---|---|---|
| `t_test` | 1 | 2 | correctly rounded |
| `t_test_paired` | exact | 4 | correctly rounded |
| `t_test_pooled` | 2 | 8 | correctly rounded |
| `t_test_welch` | 2 (and degrees) | 16 | correctly rounded |
| `chi_squared_fit`, `chi_squared_independence` | 4 (and expected counts) | 8 | correctly rounded |
| `mann_whitney` | exact | 4 | correctly rounded |
| `mann_whitney_exact` | exact | correctly rounded | correctly rounded |
| `wilcoxon` | exact | 4 | correctly rounded |
| `kruskal_wallis` | 1 | 1 | correctly rounded |
| `spearman` | exact | 8 | correctly rounded |

Fixture bounds: t-tests 4 and 32, chi-squared 8 and 32, rank tests 4
and 32 (statistic and p, in ε).

## Kolmogorov–Smirnov and linear regression

| fixture | what it holds |
|---|---|
| statistics-kolmogorov-smirnov | `kolmogorov_above` and `smirnov_above` at 30 points (n 1 to 1000) taking every method; `kolmogorov_smirnov` on ten made samples against the uniform and standard normal, each side; `kolmogorov_smirnov_two` on six pairs, one with ties; f64 within 2^-40 relative + 2^-46 of SciPy 1.17.1, f32 within 2^-22 (measured: equal); edges. Scratch 2,048 f64. |
| statistics-kolmogorov-smirnov-large | the distributions at n = 100,000 and 200,000 (Durbin of order 101, Pelz-Good, 10^5-term one-sided sum, zero) and the asymptotic two-sample path (12,000 + 60, 10,001 + 400); hosted only: 28,680 f64 of scratch and 12,000-value samples. |
| statistics-regression | `linear_regression`, `coefficient_test`, `simple_regression` on NIST Longley (cond 4.9e9; measured 7.7e-13, tolerance 2^-36, NIST certified values too), a made set of condition 3.6 with and without intercept (f64 3e-14 / 2^-40; f32 5.2e-6 / 2^-13), NIST Norris (p 4.7e-90 off 5.8e-10 / 2^-27) and the made line; edges: singular design, n = p, two pairs, equal xs, one-sided p's. |

References: compiler/tests/statistics/answers_smirnov.py (SciPy; `large`
for the large fixture; `measure` prints SciPy's error against the exact
distribution by mpmath, about 70 s) and answers_regression.py (mpmath at
60 digits on the floats the program holds; statsmodels and linregress
cross-checked: Longley statsmodels within 1.2e-11, exact-on-floats within
2.4e-15 of NIST's certified values).

Measured error of SciPy's kstwo.sf against exact (nd <= 30): <= 1e-16
closed forms/Durbin; Pomeranz 7e-12 at (100, 0.2) (ours 2.4e-12); 2 x
one-sided at (141, 0.13) 3.7e-7; Pelz-Good 5.0e-6 at (141, 0.08), 9.9e-8
at (1000, 0.03). Ours follows SciPy's to 2^-40.

## The small consumers

| fixture | what it holds |
|---|---|
| `runtime/library-shared-statistics` | streaming and two-pass moments of eight readings near 1000, their lower quartile and their histogram, at f32 |
| `runtime/library-shared-distribution` | the uniform distribution's functions at points where they are exact, its quantiles undoing them, and draws from a fixed seed inside its support, at f32, small enough for Cortex-M0 |
