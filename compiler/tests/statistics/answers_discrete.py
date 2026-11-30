#!/usr/bin/env python3
"""Print the values the `distribution-discrete` and
`distribution-multivariate` runtime fixtures hold.

For `distribution-discrete`: each case's mass, its logarithm and both
tails of the binomial, Poisson, geometric and negative binomial
distributions, to 40 digits with mpmath and rounded to f64, and the
least counts the quantiles must find, by a search on the exact
distribution function, at probabilities chosen at least 10^-6 of the
smaller of p and 1 - p away from every tie, so that a quantile computed
to a few units in the last place finds the same count.  Every parameter and probability is an
f32, so that both widths compute with the same values.

For `distribution-multivariate`: the logarithm of the density of a
three-dimensional normal at three points, by mpmath at 40 digits beside
SciPy's multivariate_normal.logpdf, and the bounds of four standard
errors on the sample mean and covariance of the fixture's draws.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.scipy p.numpy p.statsmodels])' \
      -c python3 compiler/tests/statistics/answers_discrete.py

mpmath 1.4.1, SciPy 1.17.1, NumPy 2.4.4.  None of them is part of the
pinned environment: the fixtures keep the values, and this program is
how they were computed, run once by hand.
"""
import math

import mpmath as mp
import numpy as np
from scipy import stats

mp.mp.dps = 40


def f32(x):
    return float(np.float32(x))


# (family, k, trials, first parameter, chance); family 0 binomial, 1
# Poisson (first = mean), 2 geometric, 3 negative binomial (first =
# successes).  Parameters are rounded to f32 below.
CASES = [
    (0, 3, 10, 0.0, 0.25),
    (0, 0, 50, 0.0, 0.01),
    (0, 50, 50, 0.0, 0.99),
    (0, 5000, 10000, 0.0, 0.5),
    (0, 30, 10000, 0.0, 0.01),
    (0, 200, 10000, 0.0, 0.01),
    (0, 1, 1000, 0.0, 0.3),
    (0, 17, 20, 0.0, 0.999),
    (0, 19998, 20000, 0.0, 1.0 - 2.0**-14),
    (1, 0, 0, 0.5, 0.0),
    (1, 3, 0, 2.5, 0.0),
    (1, 100, 0, 50.0, 0.0),
    (1, 10, 0, 100.0, 0.0),
    (1, 1000, 0, 1000.0, 0.0),
    (1, 5, 0, 1.0e-3, 0.0),
    (1, 0, 0, 1000.0, 0.0),
    (2, 0, 0, 1.0, 0.3),
    (2, 10, 0, 1.0, 0.3),
    (2, 1000, 0, 1.0, 0.01),
    (2, 5, 0, 1.0, 1.0e-6),
    (2, 200, 0, 1.0, 0.5),
    (2, 7, 0, 1.0, 0.75),
    (3, 5, 0, 3.0, 0.4),
    (3, 0, 0, 2.5, 0.7),
    (3, 100, 0, 0.5, 0.1),
    (3, 50, 0, 20.0, 0.9),
    (3, 2, 0, 2.0**36, 1.0 - 2.0**-24),
    (3, 30, 0, 0.25, 0.02),
]

# Each quantile case: (family, trials, first, chance) and the
# probabilities asked of each tail.
QUANTILE_LAWS = [
    (0, 10, 0.0, 0.25),
    (0, 10000, 0.0, 0.01),
    (0, 1000, 0.0, 0.97),
    (1, 0, 2.5, 0.0),
    (1, 0, 1000.0, 0.0),
    (1, 0, 0.01, 0.0),
    (2, 0, 1.0, 0.3),
    (2, 0, 1.0, 1.0e-4),
    (3, 0, 3.0, 0.4),
    (3, 0, 0.25, 0.02),
]
BELOW_PROBABILITIES = [1.0e-10, 0.05, 0.5, 0.95, 1.0 - 1.0e-6]
ABOVE_PROBABILITIES = [1.0e-12, 0.01, 0.3]


def law_f32(family, trials, first, chance):
    return family, trials, f32(first), f32(chance)


def log_mass(family, k, n, a, c):
    k = mp.mpf(k)
    c = mp.mpf(c)
    if family == 0:
        if k > n:
            return -mp.inf
        n = mp.mpf(n)
        if c == 1:
            return mp.mpf(0) if k == n else -mp.inf
        return mp.log(mp.binomial(n, k)) + k * mp.log(c) + (n - k) * mp.log1p(-c)
    if family == 1:
        a = mp.mpf(a)
        return -a + k * mp.log(a) - mp.loggamma(k + 1)
    r = mp.mpf(1) if family == 2 else mp.mpf(a)
    return (mp.loggamma(k + r) - mp.loggamma(r) - mp.loggamma(k + 1) + r * mp.log(c)
            + k * mp.log1p(-c))


def tails(family, k, n, a, c):
    """P(X <= k) and P(X > k), exactly."""
    k = mp.mpf(k)
    c = mp.mpf(c)
    if family == 0:
        if k >= n:
            return mp.mpf(1), mp.mpf(0)
        n = mp.mpf(n)
        return (mp.betainc(n - k, k + 1, 0, 1 - c, regularized=True),
                mp.betainc(k + 1, n - k, 0, c, regularized=True))
    if family == 1:
        a = mp.mpf(a)
        return (mp.gammainc(k + 1, a, mp.inf, regularized=True),
                mp.gammainc(k + 1, 0, a, regularized=True))
    if family == 2:
        above = (1 - c) ** (k + 1)
        return 1 - above, above
    r = mp.mpf(a)
    # Both tails as integrals from 0, which do not cancel.
    return (mp.betainc(r, k + 1, 0, c, regularized=True),
            mp.betainc(k + 1, r, 0, 1 - c, regularized=True))


def least(meets, start):
    """The least k >= 0 with meets(k), for a monotone meets, stepping
    from `start`, SciPy's quantile, which is at most a count or two off."""
    k = max(int(start), 0)
    if meets(k):
        while k > 0 and meets(k - 1):
            k -= 1
        return k
    while not meets(k + 1):
        k += 1
    return k + 1


def scipy_law(family, n, a, c):
    if family == 0:
        return stats.binom(n, c)
    if family == 1:
        return stats.poisson(a)
    return stats.nbinom(1.0 if family == 2 else a, c)


def quantile_case(law, p, from_above):
    """An f32 probability near p at least 10^-6 from a tie, and its count."""
    family, n, a, c = law
    frozen = scipy_law(family, n, a, c)
    for attempt in range(60):
        step = (1.0 + 1.0e-3) ** attempt
        p32 = f32(1.0 - (1.0 - p) * step if p > 0.5 else p * step)
        if from_above:
            k = least(lambda j: tails(family, j, n, a, c)[1] <= p32, frozen.isf(p32))
            near = [tails(family, k, n, a, c)[1]]
            if k > 0:
                near.append(tails(family, k - 1, n, a, c)[1])
        else:
            k = least(lambda j: tails(family, j, n, a, c)[0] >= p32, frozen.ppf(p32))
            near = [tails(family, k, n, a, c)[0]]
            if k > 0:
                near.append(tails(family, k - 1, n, a, c)[0])
        if all(abs(v - p32) > 1.0e-6 * min(p32, 1.0 - p32) for v in near):
            return p32, k
    raise ValueError((law, p, from_above))


def show_cases():
    print("-- distribution-discrete: family, k, trials, first, chance;"
          " log mass, mass, below, above")
    for family, k, n, a, c in CASES:
        _, _, a, c = law_f32(family, n, a, c)
        lm = log_mass(family, k, n, a, c)
        below, above = tails(family, k, n, a, c)
        print(f"case {family} {k} {n} {a.hex()} {c.hex()}:",
              ", ".join(float(v).hex() for v in (lm, mp.exp(lm), below, above)))
    print("-- quantiles: family, trials, first, chance, p, from above, k")
    for law in QUANTILE_LAWS:
        law = law_f32(*law)
        for p in BELOW_PROBABILITIES:
            p32, k = quantile_case(law, p, False)
            print("quantile", law[0], law[1], law[2].hex(), law[3].hex(), p32.hex(), "false", k)
        for q in ABOVE_PROBABILITIES:
            q32, k = quantile_case(law, q, True)
            print("quantile", law[0], law[1], law[2].hex(), law[3].hex(), q32.hex(), "true", k)


COVARIANCE = [[4.0, 1.25, -0.5], [1.25, 2.0, 0.375], [-0.5, 0.375, 1.0]]
MEAN = [1.0, -2.0, 0.5]
POINTS = [[1.0, -2.0, 0.5], [3.0, 0.0, -1.0], [-4.0, 5.0, 6.0]]
DRAWS = 2000


def show_multivariate():
    print("-- distribution-multivariate: log densities at the points")
    sigma = mp.matrix(COVARIANCE)
    inverse = sigma ** -1
    determinant = mp.det(sigma)
    law = stats.multivariate_normal(MEAN, COVARIANCE)
    for x in POINTS:
        d = mp.matrix([x[i] - MEAN[i] for i in range(3)])
        quadratic = (d.T * inverse * d)[0]
        exact = -(3 * mp.log(2 * mp.pi) + mp.log(determinant) + quadratic) / 2
        print("point", x, float(exact).hex(), "SciPy", float(law.logpdf(x)).hex())
    print("-- four standard errors of the sample mean, then of the sample covariance")
    print("mean:", ", ".join(float(4 * math.sqrt(COVARIANCE[i][i] / DRAWS)).hex()
                             for i in range(3)))
    print("covariance:", ", ".join(
        float(4 * math.sqrt((COVARIANCE[i][i] * COVARIANCE[j][j] + COVARIANCE[i][j] ** 2)
                            / DRAWS)).hex()
        for i in range(3) for j in range(3)))


if __name__ == "__main__":
    show_cases()
    show_multivariate()
