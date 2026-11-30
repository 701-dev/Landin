"""Reference values for the statistics-kolmogorov-smirnov fixtures.

Run with SciPy 1.17.1, NumPy 2.4.4 and mpmath 1.4.1:

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.scipy p.numpy p.statsmodels])' \
      -c python3 compiler/tests/statistics/answers_smirnov.py [large | measure]

It prints the Landin arrays of the statistics-kolmogorov-smirnov fixture,
or with `large` those of statistics-kolmogorov-smirnov-large, as f64 in
hex.  The references are SciPy's: `kstwo.sf` and `ksone.sf` for the
distributions, `ks_1samp` with method='exact' and `ks_2samp` with
method='auto' for the tests.  The data are made by the formulas below,
which the fixtures repeat with the same operations in the same order, so
that both hold the same floats; the f32 cases round each f64 value once,
and their distribution function's values too, as the program does.

With `measure` it prints instead the error of SciPy's two-sided values
against the exact distribution computed with mpmath at 50 digits, by
Pomeranz's recursion, at the points where nd <= 30, and of its one-sided
values against Birnbaum and Tingey's sum at 50 digits; that takes some
minutes.
"""
import math
import sys

import mpmath as mp
import numpy as np
import scipy
from scipy import stats

# The distribution points: (count, statistic), every method's regime.
POINTS = [
    (1, 0.3), (1, 0.75), (1, 1.0), (2, 0.2), (2, 0.4), (2, 0.6), (2, 0.9),
    (10, 0.07), (10, 0.15), (10, 0.3), (10, 0.45), (10, 0.55), (10, 0.95),
    (100, 0.05), (100, 0.15), (100, 0.2), (100, 0.25), (100, 0.5),
    (140, 0.07), (140, 0.16), (140, 0.3),
    (141, 0.04), (141, 0.08), (141, 0.13), (141, 0.6),
    (1000, 0.01), (1000, 0.03), (1000, 0.06), (1000, 0.2), (1000, 0.7),
]
LARGE_POINTS = [
    (100000, 0.0005), (100000, 0.003), (100000, 0.006), (100000, 0.02), (100000, 0.07),
    (200000, 0.002), (200000, 0.0045),
]

# The one-sample cases: (cdf, n, a, b, c): x_i = a u + b u^2 with u =
# (i + c)/n, for i from 0; `normal` takes x_i = 5 u - 2.5 + a u^2.
ONE_SAMPLE = [
    ("uniform", 1, 1.0, 0.0, 0.3),
    ("uniform", 2, 0.7, 0.3, 0.2),
    ("uniform", 10, 1.0, 0.0, 0.5),
    ("uniform", 10, 1.0, 0.0, 0.8),
    ("uniform", 10, 0.001, 0.0, 0.5),
    ("uniform", 100, 0.9, 0.15, 0.5),
    ("uniform", 1000, 0.95, 0.08, 0.5),
    ("normal", 10, 0.0, 0.0, 0.5),
    ("normal", 100, 0.3, 0.0, 0.5),
    ("normal", 1000, 0.0, 0.0, 0.5),
]

# The two-sample cases: (m, n, shift, grid): x_i = u + u^2/4, y_j = v +
# shift + v^2/8 with u = (i + 1/2)/m and v = (j + 1/3)/n, each rounded
# down to a multiple of 1/grid when grid is not 0, which makes ties.
TWO_SAMPLE = [
    (1, 1, 0.0, 0), (5, 7, 0.1, 0), (30, 20, 0.2, 0), (50, 50, 0.05, 0),
    (300, 200, 0.03, 64), (1, 40, 0.0, 0),
]
LARGE_TWO_SAMPLE = [(12000, 60, 0.04, 0), (10001, 400, 0.01, 0)]

SIDES = ["two-sided", "greater", "less"]


def one_sample_data(kind, n, a, b, c):
    xs = []
    for i in range(n):
        u = (float(i) + c) / float(n)
        if kind == "uniform":
            xs.append(a * u + b * (u * u))
        else:
            xs.append(5.0 * u - 2.5 + a * (u * u))
    return xs


def two_sample_data(m, n, shift, grid):
    xs, ys = [], []
    for i in range(m):
        u = (float(i) + 0.5) / float(m)
        xs.append(u + u * u / 4.0)
    for j in range(n):
        v = (float(j) + 1.0 / 3.0) / float(n)
        ys.append(v + shift + v * v / 8.0)
    if grid:
        xs = [math.floor(x * grid) / grid for x in xs]
        ys = [math.floor(y * grid) / grid for y in ys]
    return xs, ys


def narrow(x):
    return float(np.float32(x))


def uniform_cdf(x):
    return np.clip(x, 0.0, 1.0)


def cdf_for(kind, width):
    base = uniform_cdf if kind == "uniform" else stats.norm.cdf
    if width == 64:
        return base
    return lambda x: np.asarray(base(x), dtype=np.float32).astype(np.float64)


def show(name, values, kind="f64"):
    items = []
    for v in values:
        if kind == "usize":
            items.append(str(int(v)))
        else:
            items.append(float(v).hex() if v != 0 else "0.0")
    print(f"{name}: [{len(items)}]{kind} = [{', '.join(items)}]")


def exact_two_sided(n, d):
    """P(D_n >= d) by Pomeranz's recursion at 50 digits."""
    mp.mp.dps = 50
    d = mp.mpf(d)
    t = n * d
    T = int(mp.floor(t))
    f = t - T
    a = min(f, 1 - f)
    lows, highs = -1, 0
    prev = {0: mp.mpf(1)}
    for step in range(2 * n + 1):
        k = step // 2
        second = step % 2 == 1
        is_lower = step < 2 * n and (second != (f <= mp.mpf(0.5)))
        is_upper = step < 2 * n and not is_lower
        if is_lower:
            lows = k
        lo = max(lows - T + 1, 0)
        hi = min(highs + T, n)
        g = a if step in (0, 2 * n) else (1 - 2 * a if second else 2 * a)
        nxt = {}
        for j in range(lo, hi + 1):
            nxt[j] = sum(v * g ** (j - i) / mp.factorial(j - i) for i, v in prev.items() if i <= j)
        prev = nxt
        if is_upper:
            highs += 1
    below = prev.get(n, 0) * mp.factorial(n) / mp.mpf(n) ** n
    return 1 - below


def exact_one_sided(n, d):
    mp.mp.dps = 50
    d = mp.mpf(d)
    s = 0
    for j in range(0, int(mp.floor(n * (1 - d))) + 1):
        s += mp.binomial(n, j) * (1 - d - mp.mpf(j) / n) ** (n - j) * (d + mp.mpf(j) / n) ** (j - 1)
    return d * s


def points(table, prefix, measure):
    if measure:
        measure_points(table)
        return
    counts = [c for c, _ in table]
    show(prefix + "counts", counts, "usize")
    show(prefix + "statistics", [d for _, d in table])
    show(prefix + "two_wide", [stats.kstwo.sf(d, c) for c, d in table])
    show(prefix + "two_narrow", [narrow(stats.kstwo.sf(narrow(d), c)) for c, d in table])
    show(prefix + "one_wide", [stats.ksone.sf(d, c) for c, d in table])
    show(prefix + "one_narrow", [narrow(stats.ksone.sf(narrow(d), c)) for c, d in table])


def measure_points(table):
    """Print SciPy's relative error against the exact values at each
    point, the two-sided where nd <= 30, and the worst of each."""
    worst2 = worst1 = 0.0
    for c, d in table:
        line = f"-- n {c} d {d}:"
        if c * d <= 30:
            e = exact_two_sided(c, d)
            s = stats.kstwo.sf(d, c)
            if e > 1e-300:
                r = float(abs(s - e) / e)
                worst2 = max(worst2, r)
                line += f" kstwo {r:.2e}"
        e = exact_one_sided(c, d)
        s = stats.ksone.sf(d, c)
        if e > 1e-300:
            r = float(abs(s - e) / e)
            worst1 = max(worst1, r)
            line += f" ksone {r:.2e}"
        print(line)
    print(f"-- SciPy's kstwo.sf within {worst2:.2e} relative of the exact values where nd <= 30,"
          f" ksone.sf within {worst1:.2e} where they are above 10^-300")


def one_samples():
    rows = []
    for kind, n, a, b, c in ONE_SAMPLE:
        xs = one_sample_data(kind, n, a, b, c)
        for width in (64, 32):
            data = xs if width == 64 else [narrow(x) for x in xs]
            for side in SIDES:
                r = stats.ks_1samp(np.array(data), cdf_for(kind, width), alternative=side,
                                   method="exact")
                st, p = float(r.statistic), float(r.pvalue)
                if width == 32:
                    st, p = narrow(st), narrow(p)
                rows.append((st, p))
    show("one_sample_answers", [v for row in rows for v in row])


def two_samples(table, name):
    rows = []
    for m, n, shift, grid in table:
        xs, ys = two_sample_data(m, n, shift, grid)
        for width in (64, 32):
            a = xs if width == 64 else [narrow(x) for x in xs]
            b = ys if width == 64 else [narrow(y) for y in ys]
            for side in SIDES:
                r = stats.ks_2samp(a, b, alternative=side, method="auto")
                st, p = float(r.statistic), float(r.pvalue)
                if width == 32:
                    st, p = narrow(st), narrow(p)
                rows.append((st, p))
    show(name, [v for row in rows for v in row])


def main():
    print(f"-- SciPy {scipy.__version__}, NumPy {np.__version__}, mpmath {mp.__version__}")
    if len(sys.argv) > 1 and sys.argv[1] == "large":
        points(LARGE_POINTS, "", False)
        two_samples(LARGE_TWO_SAMPLE, "two_sample_answers")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "measure":
        points(POINTS, "", True)
        return
    points(POINTS, "", False)
    one_samples()
    two_samples(TWO_SAMPLE, "two_sample_answers")


main()
