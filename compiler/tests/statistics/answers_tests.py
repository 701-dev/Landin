#!/usr/bin/env python3
"""Print the data and the reference results of the `statistics-t-tests`,
`statistics-chi-squared` and `statistics-rank-tests` runtime fixtures,
as the Landin declarations each fixture's main.ldn holds after its
`-- answers_tests.py` comments, every result in the hexadecimal form the
fixtures write.  Each statistic and p-value is the one SciPy defines,
computed again from the data to 40 digits with mpmath and rounded to
f64; SciPy's own result is asserted to agree within 2^-36 relative.  So
the fixtures hold the exact value, not SciPy's rounding of it: SciPy's
chi2.sf(1.4559, 1), for one, is 66 units of 2^-52 from it.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.scipy p.numpy p.statsmodels])' \
      -c python3 compiler/tests/statistics/answers_tests.py

SciPy 1.17.1, NumPy 2.4.4 and mpmath 1.4.1.  SciPy is not part of the pinned
environment: the fixtures keep the values, and this program is how they
were computed, run once by hand.  Every datum is a short binary fraction,
exact at f32 and f64, so both widths of a fixture read the same data.
The rank tests are SciPy's method='asymptotic' (mannwhitneyu with
use_continuity=True, wilcoxon with zero_method='wilcox' and
correction=False) and, for `mann_whitney_exact`, method='exact'.
"""
import math

import mpmath as mp
import numpy as np
from scipy import stats

mp.mp.dps = 40

SIDES = {"two-sided": 0, "less": 1, "greater": 2}


def lit(x):
    """A value as a Landin f64 literal: exact decimals plainly, others hex."""
    x = float(x)
    if math.isnan(x):
        raise ValueError("NaN reference: the fixture checks NaN by itself")
    if x == 0.0:
        return "0.0"
    if x == round(x * 64) / 64 and abs(x) < 1e6:
        return repr(x)
    return x.hex()


def array(name, kind, values, per_line=4):
    values = list(values)
    if kind == "f64":
        items = [lit(v) for v in values]
    else:
        items = [str(int(v)) for v in values]
    lines = []
    for i in range(0, len(items), per_line):
        lines.append(", ".join(items[i:i + per_line]))
    body = (",\n" + " " * (len(name) + len(kind) + 7)).join(lines)
    return f"{name}: [{len(values)}]{kind} = [{body}]"


def agree(exact, scipy_value, what):
    """Assert SciPy's f64 result is within 2^-36 of the exact value."""
    exact = mp.mpf(exact)
    if exact == 0:
        assert abs(scipy_value) < 1e-20, (what, scipy_value)
    else:
        assert abs((mp.mpf(float(scipy_value)) - exact) / exact) < mp.mpf(2) ** -36, \
            (what, float(exact), scipy_value)
    return float(exact)


def t_sf(t, v):
    """P(T > t) for Student's t of v degrees of freedom."""
    t, v = mp.mpf(t), mp.mpf(v)
    tail = mp.betainc(v / 2, mp.mpf(1) / 2, 0, v / (v + t * t), regularized=True) / 2
    return tail if t > 0 else 1 - tail


def normal_sf(z):
    return mp.erfc(mp.mpf(z) / mp.sqrt(2)) / 2


def chi2_sf(x, k):
    x = mp.mpf(x)
    return mp.mpf(1) if x <= 0 else mp.gammainc(mp.mpf(k) / 2, x / 2, mp.inf, regularized=True)


def sided(sf, statistic, side):
    """The p-value for `side` from a symmetric statistic's upper tail."""
    if side == "two-sided":
        return min(mp.mpf(1), 2 * sf(abs(statistic)))
    if side == "greater":
        return sf(statistic)
    return sf(-statistic)


def centered(values):
    values = [mp.mpf(v) for v in values]
    mean = mp.fsum(values) / len(values)
    return mean, mp.fsum((v - mean) ** 2 for v in values)


def ranked(values):
    """Exact average ranks, from 1, and the sum of t^3 - t over ties."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [mp.mpf(0)] * len(values)
    ties = 0
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = mp.mpf(i + j) / 2 + 1
        t = j - i + 1
        ties += t**3 - t
        i = j + 1
    return ranks, ties


def u_above(k, n, m):
    """P(U >= k) for the Mann-Whitney U of sizes n and m without ties,
    from the exact integer frequencies, as a fraction."""
    from fractions import Fraction
    from math import comb
    counts = [0] * (n * m + 1)
    counts[0] = 1
    # Gaussian binomial coefficient [n + m choose n]_q.
    for i in range(1, n + 1):
        for d in range(n * m, m + i - 1, -1):
            counts[d] -= counts[d - m - i]
        for e in range(i, n * m + 1):
            counts[e] += counts[e - i]
    return Fraction(sum(counts[k:]), comb(n + m, n))


class Table:
    """Cases whose data are slices of one pool, with their answers."""

    def __init__(self, prefix):
        self.prefix = prefix
        self.pool = []
        self.columns = {}

    def put(self, values):
        start = len(self.pool)
        self.pool.extend(values)
        return start

    def add(self, **row):
        for key, value in row.items():
            self.columns.setdefault(key, []).append(value)

    def show(self, kinds):
        print(f"--  answers_tests.py: {self.prefix}")
        print(array(f"{self.prefix}_pool", "f64", self.pool, 3))
        for key, values in self.columns.items():
            per_line = 3 if kinds[key] == "f64" else 12
            print(array(f"{self.prefix}_{key}", kinds[key], values, per_line))
        print()


def t_tests():
    one = [([5.25, 4.75, 5.5, 6.0, 5.75, 4.5, 5.0, 6.25], 5.0),
           ([-1.5, 0.25, -0.75, -2.0, 0.5, -1.25], 0.0),
           ([12.0, 15.5, 11.25, 14.0, 13.5], 15.0)]
    pairs = [([10.5, 12.0, 9.75, 11.0, 13.25, 10.0, 12.5],
              [10.0, 11.25, 10.0, 10.5, 12.0, 9.5, 12.75]),
             ([3.0, 4.0, 5.0, 6.0, 7.0, 8.0], [3.5, 3.75, 5.5, 5.25, 7.75, 7.5])]
    two = [([20.5, 22.25, 19.75, 23.0, 21.5, 24.0, 20.0, 22.5],
            [18.25, 19.5, 21.0, 17.75, 20.25, 19.0]),
           ([1.0, 2.0, 3.0, 4.0, 5.0], [2.5, 4.5, 6.75, 8.0, 3.25, 9.5, 7.0])]
    t = Table("t")

    def one_sample(values, mu):
        n = len(values)
        mean, squares = centered(values)
        return (mean - mu) / mp.sqrt(squares / (n - 1) / n), mp.mpf(n - 1)

    def put(kind, a, n, b, m, mu, side, r, statistic, degrees):
        what = (kind, a, side)
        t.add(kind=kind, first=a, count=n, second=b, other=m, hypothesized=mu,
              side=SIDES[side], statistic=agree(statistic, r.statistic, what),
              p=agree(sided(lambda x: t_sf(x, degrees), statistic, side), r.pvalue, what),
              degrees=agree(degrees, r.df, what))

    # kind: 0 one-sample, 1 paired, 2 pooled, 3 Welch
    for values, mu in one:
        a = t.put(values)
        statistic, degrees = one_sample(values, mu)
        for side in SIDES:
            r = stats.ttest_1samp(values, mu, alternative=side)
            put(0, a, len(values), 0, 0, mu, side, r, statistic, degrees)
    for xs, ys in pairs:
        a = t.put(xs)
        b = t.put(ys)
        statistic, degrees = one_sample([mp.mpf(x) - y for x, y in zip(xs, ys)], 0)
        for side in SIDES:
            r = stats.ttest_rel(xs, ys, alternative=side)
            put(1, a, len(xs), b, len(ys), 0.0, side, r, statistic, degrees)
    for xs, ys in two:
        a = t.put(xs)
        b = t.put(ys)
        n, m = len(xs), len(ys)
        mx, sx = centered(xs)
        my, sy = centered(ys)
        pooled = (sx + sy) / (n + m - 2)
        welch_u, welch_v = sx / (n - 1) / n, sy / (m - 1) / m
        forms = [(2, True, (mx - my) / mp.sqrt(pooled * (mp.mpf(1) / n + mp.mpf(1) / m)),
                  mp.mpf(n + m - 2)),
                 (3, False, (mx - my) / mp.sqrt(welch_u + welch_v),
                  (welch_u + welch_v) ** 2 / (welch_u**2 / (n - 1) + welch_v**2 / (m - 1)))]
        for kind, equal, statistic, degrees in forms:
            for side in SIDES:
                r = stats.ttest_ind(xs, ys, equal_var=equal, alternative=side)
                put(kind, a, n, b, m, 0.0, side, r, statistic, degrees)
    t.show({"kind": "u8", "first": "usize", "count": "usize", "second": "usize", "other": "usize",
            "hypothesized": "f64", "side": "u8", "statistic": "f64", "p": "f64", "degrees": "f64"})


def chi_squared():
    fits = [([16, 18, 16, 14, 12, 12], [16, 16, 16, 16, 8, 16], 0),
            ([43, 52, 54, 40], [47.25] * 4, 0),
            ([43, 52, 54, 40], [47.25] * 4, 1),
            ([5, 9, 12, 7, 3], [6.5, 8.5, 10, 8, 3], 2),
            ([30, 10], [20, 20], 0),
            ([7, 11, 13, 9, 10, 6, 14], [10] * 7, 0)]
    f = Table("fit")
    for observed, expected, ddof in fits:
        a = f.put(observed)
        b = f.put(expected)
        r = stats.chisquare(observed, expected, ddof=ddof)
        statistic = mp.fsum((mp.mpf(o) - e) ** 2 / e for o, e in zip(observed, expected))
        degrees = len(observed) - 1 - ddof
        f.add(observed=a, expected=b, count=len(observed), constraints=ddof,
              statistic=agree(statistic, r.statistic, observed),
              p=agree(chi2_sf(statistic, degrees), r.pvalue, observed), degrees=degrees)
    f.show({"observed": "usize", "expected": "usize", "count": "usize", "constraints": "usize",
            "statistic": "f64", "p": "f64", "degrees": "f64"})
    tables = [([[12, 5], [7, 9]], True), ([[12, 5], [7, 9]], False),
              ([[5, 5], [5, 6]], True), ([[10, 20, 30], [6, 9, 17]], True),
              ([[8, 3, 4], [5, 9, 2], [3, 4, 10]], False), ([[4, 9, 2]], True),
              ([[25, 4], [3, 30]], True)]
    c = Table("table")
    for table, correction in tables:
        a = c.put([v for row in table for v in row])
        r = stats.chi2_contingency(table, correction=correction)
        rows, columns = len(table), len(table[0])
        total = mp.mpf(sum(sum(row) for row in table))
        expected = [[mp.mpf(sum(table[i])) * sum(row[j] for row in table) / total
                     for j in range(columns)] for i in range(rows)]
        degrees = (rows - 1) * (columns - 1)
        statistic = mp.mpf(0)
        for i in range(rows):
            for j in range(columns):
                d = table[i][j] - expected[i][j]
                if correction and degrees == 1:
                    d = mp.sign(d) * max(mp.mpf(0), abs(d) - mp.mpf(1) / 2)
                statistic += d * d / expected[i][j]
        p = chi2_sf(statistic, degrees) if degrees > 0 else mp.mpf(1)
        if degrees == 0:
            statistic = mp.mpf(0)
        cells = [agree(expected[i][j], r.expected_freq[i][j], table)
                 for i in range(rows) for j in range(columns)]
        e = c.put(cells)
        c.add(cells=a, expected=e, rows=rows, columns=columns, correction=int(correction),
              statistic=agree(statistic, r.statistic, table), p=agree(p, r.pvalue, table),
              degrees=agree(degrees, r.dof, table))
    c.show({"cells": "usize", "expected": "usize", "rows": "usize", "columns": "usize",
            "correction": "u8", "statistic": "f64", "p": "f64", "degrees": "f64"})


def rank_tests():
    r = Table("rank")
    sets = [[3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0, 6.0, 5.0, 3.0, 5.0],
            [2.5, 2.5, 2.5, 2.5], [7.0, -1.0, 0.0, 0.5]]
    for values in sets:
        a = r.put(values)
        ranks, ties = ranked(values)
        b = r.put([agree(x, y, values) for x, y in zip(ranks, stats.rankdata(values))])
        r.add(first=a, count=len(values), answer=b, ties=ties)
    r.show({"first": "usize", "count": "usize", "answer": "usize", "ties": "f64"})

    # kind: 0 Mann-Whitney asymptotic, 1 Mann-Whitney exact, 2 Wilcoxon,
    # 3 Kruskal-Wallis (`second` indexes `sizes`, `other` their count),
    # 4 Spearman.
    k = Table("case")
    sizes = []
    samples = [([1.5, 2.25, 3.0, 4.75, 7.0, 8.5], [3.0, 5.5, 6.25, 9.0, 9.75, 10.5, 11.0]),
               ([1.0, 2.0, 2.0, 3.0, 3.0, 3.0], [2.0, 3.0, 4.0, 4.0, 5.0]),
               ([0.5, 1.5, 2.5, 3.5], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]),
               ([4.0, 7.0, 1.0, 9.0, 12.0], [2.0, 3.0, 5.0, 6.0, 8.0, 10.0, 11.0, 13.0]),
               ([1.0, 4.0], [2.0, 3.0])]
    for which, (xs, ys) in enumerate(samples):
        a = k.put(xs)
        b = k.put(ys)
        n, m = len(xs), len(ys)
        ranks, ties = ranked(xs + ys)
        u1 = mp.fsum(ranks[:n]) - mp.mpf(n * (n + 1)) / 2
        big = n + m
        deviation = mp.sqrt(mp.mpf(n * m) / 12 * ((big + 1) - mp.mpf(ties) / (big * (big - 1))))
        for side, code in SIDES.items():
            u = {"two-sided": max(u1, n * m - u1), "less": n * m - u1, "greater": u1}[side]
            factor = 2 if side == "two-sided" else 1
            z = (u - mp.mpf(n * m) / 2 - mp.mpf(1) / 2) / deviation
            p = min(mp.mpf(1), factor * normal_sf(z))
            res = stats.mannwhitneyu(xs, ys, alternative=side, method="asymptotic")
            k.add(kind=0, first=a, count=n, second=b, other=m, side=code,
                  statistic=agree(u1, res.statistic, xs), p=agree(p, res.pvalue, xs), degrees=0.0)
            if which != 1:
                above = u_above(int(mp.floor(u)), min(n, m), max(n, m))
                p = min(mp.mpf(1), factor * mp.mpf(above.numerator) / above.denominator)
                res = stats.mannwhitneyu(xs, ys, alternative=side, method="exact")
                k.add(kind=1, first=a, count=n, second=b, other=m, side=code,
                      statistic=agree(u1, res.statistic, xs), p=agree(p, res.pvalue, xs),
                      degrees=0.0)
    differences = [[1.5, -2.0, 0.0, 3.0, 3.0, -1.0, 4.0, 0.0, 2.5],
                   [0.25, -0.5, 0.75, 1.25, -1.5, 2.0, 2.25, -0.25, 3.0, 1.0],
                   [-3.0, -2.0, -1.0, -4.0, 0.5, -5.0, -6.0],
                   [0.125, -0.125, 0.375, 0.5, -0.5, 0.5, 0.875, 1.0, -1.25, 1.5, 1.75, 2.0]]
    for d in differences:
        a = k.put(d)
        kept = [x for x in d if x != 0]
        ranks, ties = ranked([abs(x) for x in kept])
        n = len(kept)
        plus = mp.fsum(rk for rk, x in zip(ranks, kept) if x > 0)
        minus = mp.fsum(rk for rk, x in zip(ranks, kept) if x < 0)
        z = (plus - mp.mpf(n * (n + 1)) / 4) / mp.sqrt((n * (n + 1) * (2 * n + 1)
                                                         - mp.mpf(ties) / 2) / 24)
        for side, code in SIDES.items():
            res = stats.wilcoxon(d, alternative=side, method="asymptotic", zero_method="wilcox",
                                 correction=False)
            statistic = min(plus, minus) if side == "two-sided" else plus
            k.add(kind=2, first=a, count=len(d), second=0, other=0, side=code,
                  statistic=agree(statistic, res.statistic, d),
                  p=agree(sided(normal_sf, z, side), res.pvalue, d), degrees=0.0)
    groups = [[[2.5, 3.0, 4.5], [5.0, 6.25, 7.0, 3.0], [8.0, 9.5, 6.25, 10.0, 11.0]],
              [[1.0, 1.0, 2.0, 2.0], [2.0, 3.0, 3.0], [1.0, 3.0, 4.0, 4.0, 4.0]],
              [[10.0, 12.0, 9.5, 14.0], [11.0, 15.0, 16.5, 13.0, 18.0]],
              [[1.0, 5.0], [2.0, 6.0, 7.0], [3.0, 4.0], [8.0, 9.0, 0.5]]]
    for g in groups:
        values = [v for group in g for v in group]
        a = k.put(values)
        s = len(sizes)
        sizes.extend(len(group) for group in g)
        ranks, ties = ranked(values)
        n = mp.mpf(len(values))
        squares = mp.mpf(0)
        at = 0
        for group in g:
            squares += mp.fsum(ranks[at:at + len(group)]) ** 2 / len(group)
            at += len(group)
        h = (12 / (n * (n + 1)) * squares - 3 * (n + 1)) / (1 - ties / (n**3 - n))
        res = stats.kruskal(*g)
        k.add(kind=3, first=a, count=len(values), second=s, other=len(g), side=0,
              statistic=agree(h, res.statistic, g), p=agree(chi2_sf(h, len(g) - 1), res.pvalue, g),
              degrees=len(g) - 1)
    pairs = [([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], [2.0, 1.0, 4.0, 3.0, 6.0, 6.0]),
             ([10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0],
              [8.0, 6.0, 7.0, 5.0, 3.0, 4.0, 1.0, 2.0]),
             ([1.0, 1.0, 2.0, 3.0, 3.0, 4.0, 5.0], [2.5, 1.0, 2.5, 4.0, 3.0, 3.0, 7.0]),
             ([0.5, 1.5, 2.5, 3.5, 4.5], [1.0, 4.0, 9.0, 16.0, 25.0])]
    for which, (xs, ys) in enumerate(pairs):
        a = k.put(xs)
        b = k.put(ys)
        rx, _ = ranked(xs)
        ry, _ = ranked(ys)
        mx, sxx = centered(rx)
        my, syy = centered(ry)
        rho = mp.fsum((x - mx) * (y - my) for x, y in zip(rx, ry)) / mp.sqrt(sxx * syy)
        degrees = len(xs) - 2
        for side, code in SIDES.items():
            if which == 3 and code != 0:
                continue
            res = stats.spearmanr(xs, ys, alternative=side)
            if abs(rho) == 1:
                p = mp.mpf(0)
            else:
                t = rho * mp.sqrt(degrees / ((1 + rho) * (1 - rho)))
                p = sided(lambda x: t_sf(x, degrees), t, side)
            k.add(kind=4, first=a, count=len(xs), second=b, other=len(ys), side=code,
                  statistic=agree(rho, res.statistic, xs), p=agree(p, res.pvalue, xs),
                  degrees=degrees)
    k.show({"kind": "u8", "first": "usize", "count": "usize", "second": "usize", "other": "usize",
            "side": "u8", "statistic": "f64", "p": "f64", "degrees": "f64"})
    print(array("case_sizes", "usize", sizes, 12))


def main():
    print("== statistics-t-tests")
    t_tests()
    print("== statistics-chi-squared")
    chi_squared()
    print("== statistics-rank-tests")
    rank_tests()


if __name__ == "__main__":
    main()
