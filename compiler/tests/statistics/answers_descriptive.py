#!/usr/bin/env python3
"""Print the reference values the `statistics-moments`,
`statistics-quantiles` and `statistics-correlation` runtime fixtures
hold, in the hexadecimal form the fixtures write.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.scipy p.numpy p.statsmodels])' \
      -c python3 compiler/tests/statistics/answers_descriptive.py

Written against SciPy 1.17.1, NumPy 2.4.4 and mpmath 1.4.1, which are not
part of the pinned environment: the fixtures keep the values, and this
program is how they were computed, run once by hand.

Every datum the fixtures use is exactly representable at its width, so
the moments, covariances and correlations below are exact: the central
sums are computed as fractions, and the square roots the standardized
moments and r need with mpmath at 60 digits, each rounded once to f64.
The f32 fixtures compare their results, widened to f64, with the same
exact values.  The quantiles and the histogram counts are NumPy's, at
each width (the f32 quantiles as `quantile_section` says); SciPy's `skew`, `kurtosis` and `pearsonr` are printed beside
the exact values they agree with.
"""
from fractions import Fraction

import mpmath as mp
import numpy as np
import scipy
import scipy.stats as st

mp.mp.dps = 60


def lcg(state):
    """The fixtures' generator: x <- (1103515245 x + 12345) mod 2^31,
    yielding bits 16 to 30 of each state."""
    while True:
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        yield state >> 16


def hexf(x):
    return float(x).hex()


def landin_array(name, kind, values, per_line=3):
    out = [f"{name}: [{len(values)}]{kind} = ["]
    items = [hexf(v) for v in values]
    lines = []
    for i in range(0, len(items), per_line):
        lines.append(", ".join(items[i:i + per_line]))
    return out[0] + (",\n" + " " * (len(out[0]))).join(lines) + "]"


# ---------------------------------------------------------------- moments


def moment_data(width):
    """The fixture's two data sets at a width: the four values offset +
    {4, 7, 13, 16}, and 300 values offset + k^2/scale with k the LCG's
    output mod 41 (f64) or 33 (f32), seeded 1."""
    if width == 64:
        offset, modulus, scale = 10**9, 41, 16
    else:
        offset, modulus, scale = 10**4, 33, 64
    small = [Fraction(offset + d) for d in (4, 7, 13, 16)]
    source = lcg(1)
    long = []
    for _ in range(300):
        k = next(source) % modulus
        long.append(Fraction(offset) + Fraction(k * k, scale))
    for v in small + long:
        assert float(v) == v and float(np.float32(v)) == v if width == 32 else float(v) == v
    return small, long


def exact_moments(values):
    n = len(values)
    mean = sum(values) / n
    m2 = sum((x - mean) ** 2 for x in values)
    m3 = sum((x - mean) ** 3 for x in values)
    m4 = sum((x - mean) ** 4 for x in values)
    return n, mean, m2, m3, m4


def standardized(n, m2, m3, m4):
    m2m = mp.mpf(m2.numerator) / m2.denominator
    m3m = mp.mpf(m3.numerator) / m3.denominator
    m4m = mp.mpf(m4.numerator) / m4.denominator
    g1 = mp.sqrt(n) * m3m / m2m ** mp.mpf(1.5)
    g2 = n * m4m / m2m**2 - 3
    big_g1 = g1 * mp.sqrt(n * (n - 1)) / (n - 2)
    big_g2 = ((n + 1) * g2 + 6) * (n - 1) / ((n - 2) * (n - 3))
    return g1, g2, big_g1, big_g2


def moments_section():
    print("== statistics-moments ==")
    for width in (64, 32):
        kind = "f64" if width == 64 else "f32"
        small, long = moment_data(width)
        rows = []
        for name, values in (("four", small), ("long", long)):
            n, mean, m2, m3, m4 = exact_moments(values)
            g1, g2, big_g1, big_g2 = standardized(n, m2, m3, m4)
            row = [mean, m2, m3, m4, m2 / (n - 1), m2 / n, g1, g2, big_g1, big_g2]
            rows.append(row)
            floats = np.array([float(v) for v in values])
            print(f"-- {kind} {name}: n {n}, exact mean {float(mean)!r}, m2 {float(m2)!r}, "
                  f"skew {mp.nstr(g1, 17)}, kurtosis {mp.nstr(g2, 17)}")
            print(f"   scipy skew {st.skew(floats)!r} bias=False {st.skew(floats, bias=False)!r}")
            print(f"   scipy kurtosis {st.kurtosis(floats)!r} "
                  f"bias=False {st.kurtosis(floats, bias=False)!r}")
            sigma = mp.sqrt(mp.mpf(m2.numerator) / m2.denominator / n)
            print(f"   condition 1 + |mean|/sigma = {mp.nstr(1 + abs(mean) / sigma, 6)}")
            data = np.array([float(v) for v in values],
                            dtype=np.float64 if width == 64 else np.float32)
            naive = (np.sum(data * data, dtype=data.dtype)
                     - np.sum(data, dtype=data.dtype) ** 2 / data.dtype.type(n))
            print(f"   naive one-pass sum of squares Σx² - (Σx)²/n in {kind}: {float(naive)!r}"
                  f" (exact {float(m2)!r})")
        print(landin_array(f"answers_{kind}", "f64", rows[0] + rows[1]))
    print()


# --------------------------------------------------------------- quantiles

QUANTILE_DATA = [3.0, -1.25, 100.0, 0.0, 2.5, 0.7, 10.0, -3.5, 0.1, 2.5, 1.0, 7.75, 0.0]
CHANCES = [0.0, 0.01, 0.1, 0.25, 1.0 / 3.0, 0.5, 0.6, 0.75, 0.9, 0.99, 1.0]
HISTOGRAM_DATA = [0.0, 1.0, 2.0, 2.5, 4.0, 5.0, 6.0, 7.5, 8.0, 9.99, 10.0, -0.5, 10.5,
                  float("nan"), 3.0, 6.0, 6.0, float("inf"), -float("inf")]


def quantile_section():
    print("== statistics-quantiles ==")
    for dtype, kind in ((np.float64, "f64"), (np.float32, "f32")):
        # NumPy forms the index (n - 1) p at the data's width, so at f32
        # 12 times f32(1/3) is 4 exactly where the chance stored is above
        # 1/3; the fixtures form it at f64, as NumPy does at f64.  The f32
        # answers are NumPy's quantiles of the f32 data and chances, both
        # widened to f64, rounded once to f32; NumPy's own at f32 are
        # printed beside them.
        data = np.sort(np.array(QUANTILE_DATA, dtype=dtype))
        chances = np.array(CHANCES, dtype=dtype)
        wide = data.astype(np.float64)
        whole = [dtype(np.quantile(wide, np.float64(p), method="linear")) for p in chances]
        even = [dtype(np.quantile(wide[:12], np.float64(p), method="linear")) for p in chances]
        for p, a, b in zip(chances, whole, even):
            own = (np.quantile(data, p, method="linear"),
                   np.quantile(data[:12], p, method="linear"))
            if own != (a, b):
                print(f"   at {kind} chance {float(p)!r} NumPy's own index gives "
                      f"{[float(v).hex() for v in own]}, not {[float(a).hex(), float(b).hex()]}")
        print(f"-- {kind}: median of 13 {np.median(data)!r}, of 12 {np.median(data[:12])!r}")
        print(landin_array(f"quantiles_{kind}", "f64",
                           [float(v) for v in whole + even]))
        for bins, lower, upper in ((4, 0.0, 10.0), (5, 0.0, 10.0)):
            values = np.array(HISTOGRAM_DATA, dtype=dtype)
            counts, edges = np.histogram(values, bins=bins, range=(lower, upper))
            below = int(np.sum(values < lower))
            above = int(np.sum(values > upper))
            missing = int(np.sum(np.isnan(values)))
            print(f"   histogram {bins} bins over [{lower}, {upper}]: {list(counts)} "
                  f"below {below} above {above} missing {missing}")
        # Tenths against edges i * 0.1, several of which round above the
        # tenth they stand for.
        tenths = np.array([i / 10 for i in range(11)] + [0.30000000000000004, 0.7],
                          dtype=dtype)
        counts, edges = np.histogram(tenths, bins=10, range=(0.0, 1.0))
        print(f"   tenths in 10 bins over [0, 1]: {list(counts)}; edges {[e.hex() for e in edges.astype(np.float64)]}")
    print()


# ------------------------------------------------------------- correlation


def correlation_data(width):
    """Four sets of pairs: ten hand-written ones; 200 far from zero from
    the LCG seeded 7; 64 on the line y = 3x + 1 and 64 on y = 7 - 2x,
    x = i/2; and 100 independent draws, seeded 11 and 13."""
    sets = []
    xs = [Fraction(i) for i in range(1, 11)]
    ys = [Fraction(v) for v in ("2.125", "3.875", "6.25", "7.75", "10.125", "12.25", "13.75",
                                "16.125", "18", "20.25")]
    sets.append((xs, ys))
    if width == 64:
        ox, oy, sx, sy = 10**9, -5 * 10**8, 16, 8
    else:
        ox, oy, sx, sy = 10**4, -5 * 10**3, 64, 32
    source = lcg(7)
    xs, ys = [], []
    for _ in range(200):
        k = next(source) % 400
        j = next(source) % 200
        xs.append(Fraction(ox) + Fraction(k, sx))
        ys.append(Fraction(oy) + Fraction(k + j, sy))
    sets.append((xs, ys))
    xs = [Fraction(i, 2) for i in range(64)]
    sets.append((xs, [3 * x + 1 for x in xs]))
    sets.append((xs, [7 - 2 * x for x in xs]))
    a, b = lcg(11), lcg(13)
    xs = [Fraction(next(a) % 1000, 8) for _ in range(100)]
    ys = [Fraction(next(b) % 1000, 8) for _ in range(100)]
    sets.append((xs, ys))
    for xs, ys in sets:
        for v in xs + ys:
            assert (float(np.float32(v)) if width == 32 else float(v)) == v
    return sets


def correlation_section():
    print("== statistics-correlation ==")
    for width in (64, 32):
        kind = "f64" if width == 64 else "f32"
        row = []
        for xs, ys in correlation_data(width):
            n = len(xs)
            mx, my = sum(xs) / n, sum(ys) / n
            sxx = sum((x - mx) ** 2 for x in xs)
            syy = sum((y - my) ** 2 for y in ys)
            sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            r = (mp.mpf(sxy.numerator) / sxy.denominator
                 / mp.sqrt(mp.mpf(sxx.numerator) / sxx.denominator)
                 / mp.sqrt(mp.mpf(syy.numerator) / syy.denominator))
            row += [mx, my, sxx, syy, sxy / (n - 1), r]
            fx = np.array([float(v) for v in xs])
            fy = np.array([float(v) for v in ys])
            print(f"-- {kind} n {n}: exact cov {float(sxy / (n - 1))!r} r {mp.nstr(r, 17)}; "
                  f"numpy cov {np.cov(fx, fy)[0, 1]!r}, scipy pearsonr {st.pearsonr(fx, fy)[0]!r}")
        print(landin_array(f"pairs_{kind}", "f64", row))
    print()


def main():
    print(f"SciPy {scipy.__version__}, NumPy {np.__version__}, mpmath {mp.__version__}")
    moments_section()
    quantile_section()
    correlation_section()


main()
