#!/usr/bin/env python3
"""Print the tables the `distribution-draws-continuous` and
`distribution-draws-discrete` runtime fixtures hold: for each family and
parameter set, the edges of ten bins of equal probability (the family's
quantiles at 1/10, ..., 9/10) or, for a discrete family, the bins of
consecutive counts and their probabilities; the chi-squared critical
value at p = 0.001 for the bins' degrees of freedom; the mean and
variance; and four standard errors of the sample mean and sample
variance for the fixture's sample size, from the fourth central moment
(NaN, so the program skips the check, where a moment is infinite).

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.scipy p.numpy p.statsmodels])' \
      -c python3 compiler/tests/statistics/answers_draws.py

SciPy 1.17.1, NumPy 2.4.4.  SciPy is not part of the pinned environment:
the fixtures keep the values, and this program is how they were
computed, run once by hand.  The draws pinned in the fixtures are the
program's own, recorded from Linux x86-64, not computed here.
"""
import math

import numpy as np
from scipy import stats

# The sample size of each set: small enough for the Cortex-M0 lane.
DRAWS_CONTINUOUS = 600
DRAWS_DISCRETE = 1000
BINS = 10

# (family code, first parameter, second parameter, frozen SciPy law)
CONTINUOUS = [
    (0, -2.0, 3.0, stats.uniform(loc=-2.0, scale=5.0)),
    (0, 10.0, 10.5, stats.uniform(loc=10.0, scale=0.5)),
    (1, 0.0, 1.0, stats.norm(0.0, 1.0)),
    (1, -3.0, 0.25, stats.norm(-3.0, 0.25)),
    (2, 0.0, 0.5, stats.lognorm(0.5, scale=1.0)),
    (2, 1.0, 0.25, stats.lognorm(0.25, scale=math.exp(1.0))),
    (3, 1.0, 0.0, stats.expon(scale=1.0)),
    (3, 4.0, 0.0, stats.expon(scale=0.25)),
    (4, 0.1, 1.0, stats.gamma(0.1, scale=1.0)),
    (4, 0.5, 3.0, stats.gamma(0.5, scale=3.0)),
    (4, 1.0, 2.0, stats.gamma(1.0, scale=2.0)),
    (4, 5.5, 0.5, stats.gamma(5.5, scale=0.5)),
    (5, 0.05, 0.05, stats.beta(0.05, 0.05)),
    (5, 0.5, 3.0, stats.beta(0.5, 3.0)),
    (5, 2.0, 5.0, stats.beta(2.0, 5.0)),
    (6, 1.0, 0.0, stats.chi2(1.0)),
    (6, 7.0, 0.0, stats.chi2(7.0)),
    (7, 1.5, 0.0, stats.t(1.5)),
    (7, 10.0, 0.0, stats.t(10.0)),
    (8, 0.5, 0.5, stats.f(0.5, 0.5)),
    (8, 3.0, 12.0, stats.f(3.0, 12.0)),
    (9, 0.5, 1.0, stats.weibull_min(0.5, scale=1.0)),
    (9, 2.0, 3.0, stats.weibull_min(2.0, scale=3.0)),
]

# (family code, trials, first parameter, chance, frozen SciPy law)
DISCRETE = [
    (0, 20, 0.0, 0.3, stats.binom(20, 0.3)),
    (0, 100, 0.0, 0.099, stats.binom(100, 0.099)),
    (0, 100, 0.0, 0.1, stats.binom(100, 0.1)),
    (0, 1000, 0.0, 0.5, stats.binom(1000, 0.5)),
    (0, 50, 0.0, 0.9, stats.binom(50, 0.9)),
    (0, 200, 0.0, 0.75, stats.binom(200, 0.75)),
    (1, 0, 0.5, 0.0, stats.poisson(0.5)),
    (1, 0, 9.99, 0.0, stats.poisson(9.99)),
    (1, 0, 10.0, 0.0, stats.poisson(10.0)),
    (1, 0, 1000.0, 0.0, stats.poisson(1000.0)),
    (2, 0, 1.0, 0.3, stats.nbinom(1, 0.3)),
    (2, 0, 1.0, 0.01, stats.nbinom(1, 0.01)),
    (3, 0, 0.5, 0.3, stats.nbinom(0.5, 0.3)),
    (3, 0, 5.0, 0.5, stats.nbinom(5.0, 0.5)),
    (3, 0, 50.0, 0.2, stats.nbinom(50.0, 0.2)),
]


def hexes(values):
    return ", ".join(float(v).hex() for v in values)


def moments(law, n):
    mean, variance, kurtosis = (float(v) for v in law.stats(moments="mvk"))
    mean_bound = 4.0 * math.sqrt(variance / n) if math.isfinite(variance) else math.nan
    fourth = (kurtosis + 3.0) * variance * variance
    variance_bound = (4.0 * math.sqrt((fourth - variance * variance) / n)
                      if math.isfinite(fourth) else math.nan)
    return mean, variance, mean_bound, variance_bound


def continuous():
    print("-- distribution-draws-continuous")
    print(f"critical (df {BINS - 1}):", float(stats.chi2.ppf(0.999, BINS - 1)).hex())
    for code, a, b, law in CONTINUOUS:
        edges = [law.ppf(i / BINS) for i in range(1, BINS)]
        mean, variance, mb, vb = moments(law, DRAWS_CONTINUOUS)
        print(f"set {code} {a} {b}")
        print("  edges:", hexes(edges))
        print("  moments:", hexes([mean, variance, mb, vb]))


def discrete_bins(law):
    """Bins of consecutive counts, each of probability near 1/BINS and at
    least 25 expected draws, the last open above."""
    tops, chances = [], []
    k, running, start = 0, 0.0, 0.0
    target = 1.0 / BINS
    while True:
        running = float(law.cdf(k))
        if running - start >= target or 1.0 - running < 1e-15:
            if 1.0 - running < max(target / 2, 25.0 / DRAWS_DISCRETE):
                break
            tops.append(k)
            chances.append(running - start)
            start = running
        k += 1
    tops.append(None)
    chances.append(float(law.sf(tops[-2])) if len(tops) > 1 else 1.0)
    return tops, chances


def discrete():
    print("-- distribution-draws-discrete")
    for code, n, a, c, law in DISCRETE:
        tops, chances = discrete_bins(law)
        assert min(chances) * DRAWS_DISCRETE >= 25.0, (code, n, a, c, chances)
        mean, variance, mb, vb = moments(law, DRAWS_DISCRETE)
        print(f"set {code} {n} {a} {c}: {len(tops)} bins, critical",
              float(stats.chi2.ppf(0.999, len(tops) - 1)).hex())
        print("  tops:", ", ".join("no_count" if t is None else str(t) for t in tops))
        print("  chances:", hexes(chances))
        print("  moments:", hexes([mean, variance, mb, vb]))


if __name__ == "__main__":
    continuous()
    discrete()
