#!/usr/bin/env python3
"""Write the `distribution-continuous-*` runtime fixtures: each holds rows
of a routine of numeric/distribution's continuous families, its inputs and
the value mpmath gives for them at 40 digits (mpmath 1.4.1; NumPy 2.4.4
for f32's rounding), rounded to f64 and, where the inputs are floats of
f32 too, to f32.  A quantile is found by bisection over the floats and
then Newton's method on the smaller tail.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.numpy])' \\
      -c python3 compiler/tests/statistics/answers_continuous.py

mpmath is not part of the pinned environment: the fixtures keep
the values, and this program is how they were computed, run once by hand.
Each row's bound is the routine's error stated in its doc comment in
numeric/distribution/continuous.ldn, in floats, and 1 at f32, where each
routine is the f64 result rounded once; a round trip, `below` of
`quantile` or `above` of `quantile_above`, is held within the two
routines' bounds, the quantile's carried through the slope.
"""
import math
import struct
import textwrap
from pathlib import Path

import mpmath as mp
import numpy as np

mp.mp.dps = 40
ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / 'compiler' / 'tests' / 'fixtures' / 'runtime'
ROUTINES = ['density', 'log_density', 'below', 'above', 'quantile', 'quantile_above',
            'round_trip', 'round_trip_above']
ARITY = {'uniform': 2, 'normal': 2, 'log_normal': 2, 'exponential': 1, 'gamma': 2, 'beta': 2,
         'chi_squared': 1, 'student_t': 1, 'f': 2, 'weibull': 2}

#  The f64 bound of each routine, in floats: the largest error the doc
#  comment states, rounded up; a family's entry replaces the default.
DEFAULT_BOUND = {'density': 4, 'log_density': 2, 'below': 2, 'above': 2, 'quantile': 2,
                 'quantile_above': 2}
BOUNDS = {
    'normal': {'quantile': 11, 'quantile_above': 10},
    'log_normal': {'density': 223, 'log_density': 7, 'below': 110, 'above': 128,
                   'quantile': 38, 'quantile_above': 13},
    'gamma': {'density': 163, 'below': 6, 'above': 6, 'quantile': 7, 'quantile_above': 5},
    'chi_squared': {'density': 130, 'below': 8, 'above': 9, 'quantile': 5, 'quantile_above': 6},
    'beta': {'density': 343, 'log_density': 3, 'below': 11, 'above': 13, 'quantile': 22,
             'quantile_above': 17},
    'student_t': {'density': 96, 'below': 5, 'above': 4, 'quantile': 4, 'quantile_above': 6},
    'f': {'density': 145, 'log_density': 7, 'below': 16, 'above': 19, 'quantile': 18,
          'quantile_above': 13},
    'weibull': {'density': 447, 'above': 367, 'quantile': 9, 'quantile_above': 4},
}


#  Student's t quantiles below 1 degree, which the incomplete beta
#  function's inverse finds, their sensitivity to p growing as 1/n.
BELOW_ONE_DEGREE = {'quantile': 16, 'quantile_above': 32}


def bound(family, routine, a=None):
    if family == 'student_t' and a is not None and a < 1 and routine in BELOW_ONE_DEGREE:
        return BELOW_ONE_DEGREE[routine]
    return BOUNDS.get(family, {}).get(routine, DEFAULT_BOUND[routine])


# The references, in mpmath at 40 digits; the incomplete beta function's
# at 700, so that its argument and the argument's complement are exact.
def density(fam, x, a, b):
    x, a, b = mp.mpf(x), mp.mpf(a), mp.mpf(b)
    if x == 0 and fam in ('gamma', 'weibull', 'chi_squared', 'f', 'beta'):
        shape = {'gamma': a, 'weibull': a, 'chi_squared': a / 2, 'f': a / 2, 'beta': a}[fam]
        if shape != 1:
            return mp.inf if shape < 1 else mp.mpf(0)
        return {'gamma': 1 / b, 'weibull': 1 / b, 'chi_squared': mp.mpf(1) / 2, 'f': mp.mpf(1),
                'beta': b}[fam]
    if fam == 'uniform':
        return 1 / (b - a) if a <= x <= b else mp.mpf(0)
    if fam == 'normal':
        z = (x - a) / b
        return mp.exp(-z * z / 2) / (b * mp.sqrt(2 * mp.pi))
    if fam == 'log_normal':
        if x <= 0:
            return mp.mpf(0)
        z = (mp.log(x) - a) / b
        return mp.exp(-z * z / 2) / (b * x * mp.sqrt(2 * mp.pi))
    if fam == 'exponential':
        return a * mp.exp(-a * x) if x >= 0 else mp.mpf(0)
    if fam == 'gamma':
        if x <= 0:
            return mp.mpf(0)
        y = x / b
        return mp.exp((a - 1) * mp.log(y) - y - mp.loggamma(a)) / b
    if fam == 'chi_squared':
        return density('gamma', x, a / 2, 2)
    if fam == 'beta':
        if x == 1:
            return mp.inf if b < 1 else (a if b == 1 else mp.mpf(0))
        if x <= 0 or x >= 1:
            return mp.mpf(0)
        return mp.exp((a - 1) * mp.log(x) + (b - 1) * mp.log1p(-x) - mp.log(mp.beta(a, b)))
    if fam == 'student_t':
        if mp.isinf(a):
            return density('normal', x, 0, 1)
        return mp.exp(mp.loggamma((a + 1) / 2) - mp.loggamma(a / 2)
                      - (a + 1) / 2 * mp.log1p(x * x / a)) / mp.sqrt(a * mp.pi)
    if fam == 'f':
        if x <= 0:
            return mp.mpf(0)
        return mp.exp(a / 2 * mp.log(a / b) + (a / 2 - 1) * mp.log(x)
                      - (a + b) / 2 * mp.log1p(a * x / b) - mp.log(mp.beta(a / 2, b / 2)))
    if fam == 'weibull':
        if x <= 0:
            return mp.mpf(0)
        y = x / b
        return a / b * y**(a - 1) * mp.exp(-y**a)
    raise ValueError(fam)


def tails(fam, x, a, b):
    """P(X <= x) and P(X > x)."""
    x, a, b = mp.mpf(x), mp.mpf(a), mp.mpf(b)
    if fam in ('beta', 'f', 'student_t') and mp.mp.dps == 40:
        #  The incomplete beta function's argument z and 1 - z, each
        #  exact at 700 digits; then the function at 60 more digits than
        #  the smaller of them needs.
        with mp.workdps(700):
            if fam == 'beta':
                z = x
            elif fam == 'f':
                z = a * x / (a * x + b) if x > 0 else mp.mpf(0)
            else:
                z = a / (a + x * x) if mp.isfinite(a) else mp.mpf(1) / 2
            small = min(z, 1 - z)
            digits = 60 if small <= 0 or not mp.isfinite(small) else \
                60 + int(max(0, -mp.log10(small)))
        with mp.workdps(min(digits, 700)):
            c, s = tails(fam, x, a, b)
        return +c, +s
    if fam == 'uniform':
        if x <= a:
            return mp.mpf(0), mp.mpf(1)
        if x >= b:
            return mp.mpf(1), mp.mpf(0)
        return (x - a) / (b - a), (b - x) / (b - a)
    if fam == 'normal':
        z = (x - a) / b
        return mp.erfc(-z / mp.sqrt(2)) / 2, mp.erfc(z / mp.sqrt(2)) / 2
    if fam == 'log_normal':
        if x <= 0:
            return mp.mpf(0), mp.mpf(1)
        return tails('normal', mp.log(x), a, b)
    if fam == 'exponential':
        if x <= 0:
            return mp.mpf(0), mp.mpf(1)
        return -mp.expm1(-a * x), mp.exp(-a * x)
    if fam == 'gamma':
        if x <= 0:
            return mp.mpf(0), mp.mpf(1)
        y = x / b
        return mp.gammainc(a, 0, y, regularized=True), mp.gammainc(a, y, mp.inf, regularized=True)
    if fam == 'chi_squared':
        return tails('gamma', x, a / 2, 2)
    if fam == 'beta':
        if x <= 0:
            return mp.mpf(0), mp.mpf(1)
        if x >= 1:
            return mp.mpf(1), mp.mpf(0)
        return (mp.betainc(a, b, 0, x, regularized=True),
                mp.betainc(b, a, 0, 1 - x, regularized=True))
    if fam == 'student_t':
        if mp.isinf(a):
            return tails('normal', x, 0, 1)
        tail = mp.betainc(a / 2, mp.mpf(1) / 2, 0, a / (a + x * x), regularized=True) / 2
        return (tail, 1 - tail) if x < 0 else (1 - tail, tail)
    if fam == 'f':
        if x <= 0:
            return mp.mpf(0), mp.mpf(1)
        z = a * x / (a * x + b)
        w = b / (a * x + b)
        return (mp.betainc(a / 2, b / 2, 0, z, regularized=True),
                mp.betainc(b / 2, a / 2, 0, w, regularized=True))
    if fam == 'weibull':
        if x <= 0:
            return mp.mpf(0), mp.mpf(1)
        u = (x / b)**a
        return -mp.expm1(-u), mp.exp(-u)
    raise ValueError(fam)


def place(v):
    """A float's place in the order of all floats."""
    w = struct.unpack('<q', struct.pack('<d', v))[0]
    return w if w >= 0 else -(w & 0x7fffffffffffffff)


def unplace(k):
    return struct.unpack('<d', struct.pack('<q', k if k >= 0 else -k | -0x8000000000000000))[0]


def start(fam, p, a, b, upper):
    """The f64 nearest the quantile, by bisection over the floats of the
    family's support: the first at which the smaller tail passes p."""
    low = {'uniform': a, 'beta': 0.0}.get(fam, -1.7976931348623157e308)
    if fam in ('log_normal', 'exponential', 'gamma', 'chi_squared', 'f', 'weibull'):
        low = 0.0
    high = {'uniform': b, 'beta': 1.0}.get(fam, 1.7976931348623157e308)
    if fam == 'student_t' and a >= 1000:
        #  mpmath's incomplete beta function of a = n / 2 far out in its
        #  tail is slow or fails to converge: start from the normal's
        #  quantile, which these are near.
        with mp.workdps(60 + int(-mp.log10(min(p, 1 - p)))):
            z = mp.sqrt(2) * mp.erfinv(2 * mp.mpf(p) - 1)
        return float(-z if upper else z)
    lo, hi = place(low), place(high)
    while hi - lo > 1:
        middle = (lo + hi) // 2
        with mp.workdps(100):
            c, s = tails(fam, unplace(middle), a, b)
        if (s > p) if upper else (c < p):
            lo = middle
        else:
            hi = middle
    return unplace(hi)


def quantile(fam, p, a, b, upper):
    """The x at which P(X <= x) is p, or P(X > x) is p when `upper`, by
    Newton's method on the smaller tail from the nearest float; None at
    0 and 1."""
    p = mp.mpf(p)
    if p == 0 or p == 1:
        return None
    if p == mp.mpf(1) / 2 and fam in ('normal', 'student_t'):
        return mp.mpf(a) if fam == 'normal' else mp.mpf(0)
    use_upper = (p < mp.mpf(1) / 2) == upper
    target = p if use_upper == upper else 1 - p
    if fam in ('student_t', 'f', 'gamma', 'chi_squared', 'weibull', 'beta') \
            and not (fam == 'student_t' and math.isinf(a)):
        #  A quantile beyond the floats: past the largest, or below the
        #  least subnormal, where it rounds to 0 or to that subnormal.
        largest = mp.mpf(1.7976931348623157e308)
        for edge in ([-largest] if fam == 'student_t' else []) + [largest]:
            c, s = tails(fam, edge, a, b)
            if edge > 0 and (s > p if upper else c < p):
                return mp.inf
            if edge < 0 and (s < p if upper else c > p):
                return -mp.inf
        if fam != 'student_t':
            for edge, value in ((mp.mpf(2)**-1075, 0), (mp.mpf(2)**-1074, mp.mpf(2)**-1074)):
                c, s = tails(fam, edge, a, b)
                if (s <= p) if upper else (c >= p):
                    return mp.mpf(value)
    x = mp.mpf(start(fam, p, a, b, upper))
    if density(fam, x, a, b) in (0, mp.inf):
        #  The root is within an ulp of an end of the support, the float
        #  found: 1 for a beta tail of 1 - x below 2^-54.
        return x
    for _ in range(200):
        c, s = tails(fam, x, a, b)
        f = density(fam, x, a, b)
        step = ((s if use_upper else c) - target) / f
        nx = x + step if use_upper else x - step
        if fam in ('gamma', 'chi_squared', 'exponential', 'weibull', 'log_normal', 'f', 'beta') \
                and nx <= 0:
            nx = x / 2
        if fam == 'beta' and nx >= 1:
            nx = (x + 1) / 2
        done = abs(nx - x) <= abs(x) * mp.mpf(10)**-36
        x = nx
        if done:
            break
    c, s = tails(fam, x, a, b)
    assert abs((s if use_upper else c) / target - 1) < mp.mpf(10)**-30, (fam, p, a, b, upper)
    return x


def reference(fam, routine, x, a, b):
    if routine == 'density':
        return density(fam, x, a, b)
    if routine == 'log_density':
        d = density(fam, x, a, b)
        return mp.log(d) if d > 0 else -mp.inf
    if routine == 'below':
        return tails(fam, x, a, b)[0]
    if routine == 'above':
        return tails(fam, x, a, b)[1]
    if routine.startswith('quantile'):
        upper = routine == 'quantile_above'
        q = quantile(fam, x, a, b, upper)
        if q is None:
            lowest = {'uniform': a, 'normal': -mp.inf, 'student_t': -mp.inf}.get(fam, 0)
            highest = {'uniform': b, 'beta': 1}.get(fam, mp.inf)
            return lowest if (x == 0) != upper else highest
        return q
    return mp.mpf(x)


def bits64(v):
    return struct.unpack('<Q', struct.pack('<d', v))[0]


def bits32(v):
    return struct.unpack('<I', struct.pack('<f', v))[0]


def to64(v):
    if mp.isinf(v):
        return math.copysign(math.inf, v)
    return float(v)


def to32(v):
    if mp.isinf(v):
        return float(np.float32(math.copysign(math.inf, v)))
    with np.errstate(all='ignore'):
        # The f64 nearest, then f32: within the bound of 1 either way.
        return float(np.float32(float(v)))


def ulp64(v):
    v = abs(v)
    return 2.0**-1074 if v < 2.0**-1022 else math.ulp(v)


def ulp32(v):
    v = abs(v)
    return 2.0**-149 if v < 2.0**-126 else float(np.spacing(np.float32(v)))


def f32_exact(v):
    return math.isinf(v) or float(np.float32(v)) == v


def row(fam, routine, x, a, b):
    """The row of a routine at (x, a, b): its number within the family,
    the inputs, the f64 reference and bound, and the f32 reference and
    bound, or None where the inputs are not floats of f32 or its result
    leaves f32's normal range."""
    number = ROUTINES.index(routine)
    want = reference(fam, routine, x, a, b)
    wide = to64(want)
    if routine.startswith('round_trip'):
        upper = routine == 'round_trip_above'
        q = quantile(fam, x, a, b, upper)
        quant = 'quantile_above' if upper else 'quantile'
        tail = 'above' if upper else 'below'
        slope = 0 if q is None else density(fam, q, a, b) * ulp64(to64(q)) / ulp64(x)
        wide_bound = bound(fam, tail) + 1 + int(mp.ceil(bound(fam, quant, a) * slope))
    else:
        wide_bound = bound(fam, routine, a)
    narrow = narrow_bound = None
    if all(f32_exact(v) for v in (x, a, b)):
        want32 = reference(fam, routine, x, a, b)
        value = to32(want32)
        if math.isinf(value) or value == 0.0 or abs(value) >= 2.0**-126:
            narrow = value
            narrow_bound = 1
            if routine.startswith('round_trip'):
                upper = routine == 'round_trip_above'
                q = quantile(fam, x, a, b, upper)
                slope = 0 if q is None else density(fam, q, a, b) * ulp32(float(np.float32(
                    to64(q)))) / ulp32(x)
                narrow_bound = 2 + int(mp.ceil(2 * slope))
    assert wide_bound < 65536 and (narrow_bound or 0) < 256, (fam, routine, x, a, b)
    return dict(family=fam, routine=number, x=x, a=a, b=b, wide=wide, wide_bound=wide_bound,
                narrow=narrow, narrow_bound=narrow_bound)


def f32(v):
    return float(np.float32(v))


# Each fixture's families and points.  A point is (routine names, x or p,
# a, b); inputs given through f32() are floats of both widths.
def tails_rows(fam, xs, a, b, routines=('density', 'below', 'above')):
    return [row(fam, r, x, a, b) for x in xs for r in routines]


def quantile_rows(fam, ps, a, b):
    return [row(fam, r, p, a, b) for p in ps for r in ('quantile', 'quantile_above')]


def trip_rows(fam, p, q, a, b):
    """The round trips at p and q, less any whose slope makes its bound
    too wide to be a check."""
    rows = []
    for name, value in (('round_trip', p), ('round_trip_above', q)):
        try:
            rows.append(row(fam, name, value, a, b))
        except AssertionError:
            pass
    return rows


def points_symmetric():
    rows = []
    a, b = -2.0, 3.0
    rows += tails_rows('uniform', [a - 0.5, a, f32(-0.5), b, b + 1.0], a, b,
                       ('density', 'log_density', 'below', 'above'))
    rows += quantile_rows('uniform', [0.0, f32(0.1), 0.5, f32(0.9), 1.0], a, b)
    for a, b in [(0.0, 1.0), (-1.5, 4.0)]:
        for z in [-37.5, -8.0, f32(-1.96), 0.0, 1.0, 8.0]:
            x = a + b * z
            rows += [row('normal', 'density', x, a, b), row('normal', 'below', x, a, b),
                     row('normal', 'above', 2 * a - x, a, b)]
        rows += [row('normal', 'log_density', a + b * 30.0, a, b),
                 row('normal', 'log_density', a + b * f32(0.7), a, b)]
        rows += quantile_rows('normal', [1e-300, 2.0**-100, f32(0.025), 0.5, f32(0.975), 1.0],
                              a, b)
        rows += trip_rows('normal', 2.0**-60, f32(0.3), a, b)
    for a, b in [(0.0, 1.0), (-1.0, 2.0)]:
        rows += tails_rows('log_normal', [0.0, 1e-30, f32(0.1), 2.5, 100.0, 1e30], a, b)
        rows.append(row('log_normal', 'log_density', 7.0, a, b))
        rows += quantile_rows('log_normal', [1e-200, f32(0.025), 0.5, f32(0.975)], a, b)
        rows += trip_rows('log_normal', f32(0.01), f32(0.01), a, b)
    #  Where an intermediate leaves the range and the result does not, as
    #  the review of 2026-12-10 found: x - mean past the range with z = 2,
    #  deviation·z past it before mean is added, z² past it in the log
    #  density, and an interval wider than the range.
    a, b = -1e308, 1e308
    rows += [row('normal', r, 1e308, a, b) for r in ('density', 'below', 'above')]
    rows += [row('normal', 'quantile', 0.99, a, b), row('normal', 'quantile_above', 0.01, a, b)]
    rows += [row('normal', 'log_density', x, 0.0, 1.0) for x in (2.0**510, 2.0**600)]
    rows += tails_rows('uniform', [0.0, 5e307], a, b, ('density', 'log_density', 'below', 'above'))
    return rows


def points_student_t():
    rows = []
    for n in [0.5, 3.5, 30.0, 1e6, math.inf]:
        for x in [-1e10, -2.0, f32(-0.4), 50.0]:
            rows += [row('student_t', 'density', x, n, 0.0),
                     row('student_t', 'below', x, n, 0.0),
                     row('student_t', 'above', -x, n, 0.0)]
        rows.append(row('student_t', 'log_density', 1e3, n, 0.0))
        #  (mpmath's incomplete beta function of a = n / 2 = 5e5 far out in
        #  its tail takes hours, so the deepest quantile stops at 30.)
        deepest = [1e-300] if n <= 30 or math.isinf(n) else []
        rows += quantile_rows('student_t', deepest + [1e-10, f32(0.4), f32(0.975)], n, 0.0)
        rows += trip_rows('student_t', f32(0.01), f32(0.001), n, 0.0)
    #  Where y = n / (n + t^2) is below 2^-900 (D4142): the incomplete beta
    #  function's powers lost 697 ulp at the first, and a quantile whose
    #  steps take the tail there.
    n = 2.056218881876613
    rows += [row('student_t', 'above', 3.7071304042978194e148, n, 0.0),
             row('student_t', 'below', -3.7071304042978194e148, n, 0.0),
             row('student_t', 'quantile_above', 2.1263004006485234e-270, 1.829364062724736, 0.0)]
    #  Near 1/2, where the steps take the central probability (D4141):
    #  the beta inverse's result was 19 ulp out at this one.
    rows.append(row('student_t', 'quantile', 0.5000026556601652, 101506.99492297915, 0.0))
    return rows


def points_gamma():
    rows = []
    for k, theta in [(0.5, 1.0), (2.5, 2.0), (100.0, 0.5), (1000.0, 1.0)]:
        mode = max(k - 1, 0.25) * theta
        rows += tails_rows('gamma', [0.0, f32(0.01 * mode), mode, f32(4.0 * mode + 30 * theta)],
                           k, theta)
        rows.append(row('gamma', 'log_density', f32(1.5 * mode), k, theta))
        rows += quantile_rows('gamma', [1e-200, f32(0.05), f32(0.95)], k, theta)
        rows += trip_rows('gamma', f32(0.2), 1e-30, k, theta)
    for n in [1.0, 50.0]:
        rows += tails_rows('chi_squared', [f32(0.5), n, f32(3.0 * n + 20.0)], n, 0.0)
        rows.append(row('chi_squared', 'log_density', n, n, 0.0))
        rows += quantile_rows('chi_squared', [1e-100, f32(0.05), f32(0.95)], n, 0.0)
    return rows


def points_exponential():
    rows = []
    for rate in [0.5, 3.0]:
        rows += tails_rows('exponential', [0.0, f32(0.001), 1.0, 10.0, 230.0], rate, 0.0)
        rows.append(row('exponential', 'log_density', 300.0, rate, 0.0))
        rows += quantile_rows('exponential', [1e-300, f32(0.1), 0.5, 1.0], rate, 0.0)
        rows += trip_rows('exponential', f32(0.3), 1e-100, rate, 0.0)
    for k, lam in [(0.5, 1.0), (1.5, 2.0), (5.0, 0.5)]:
        rows += tails_rows('weibull', [0.0, f32(0.001), lam, f32(3.0 * lam)], k, lam)
        rows.append(row('weibull', 'log_density', f32(20.0 * lam), k, lam))
        rows += quantile_rows('weibull', [1e-250, f32(0.1), f32(0.9)], k, lam)
        rows += trip_rows('weibull', f32(0.2), f32(0.001), k, lam)
    #  (x / lambda)^k past the range, which made all four NaN before the
    #  review of 2026-12-10.
    rows += tails_rows('weibull', [1000.0], 200.0, 1.0,
                       ('density', 'log_density', 'below', 'above'))
    return rows


def points_beta():
    rows = []
    for a, b in [(0.5, 0.5), (2.0, 3.0), (0.25, 4.0), (1000.0, 2000.0)]:
        mean = a / (a + b)
        rows += tails_rows('beta', [0.0, f32(1e-6), f32(mean / 2), f32(mean), 1.0], a, b)
        rows.append(row('beta', 'log_density', f32((1 + mean) / 2), a, b))
        rows += quantile_rows('beta', [1e-150, f32(0.05), f32(0.95)], a, b)
        rows += trip_rows('beta', f32(0.2), f32(0.001), a, b)
    for m, n in [(1.0, 1.0), (3.0, 7.0), (500.0, 1000.0), (0.5, 2.0)]:
        rows += tails_rows('f', [0.0, f32(0.01), 1.0, f32(2.5), 100.0], m, n)
        rows.append(row('f', 'log_density', f32(1.2), m, n))
        rows += quantile_rows('f', [1e-100, f32(0.05), f32(0.95)], m, n)
        rows += trip_rows('f', f32(0.2), f32(0.001), m, n)
    return rows


FIXTURE_SETS = {
    'distribution-continuous-symmetric': (
        ['uniform', 'normal', 'log_normal'], points_symmetric,
        'uniform, normal and log-normal families'),
    'distribution-continuous-student-t': (
        ['student_t'], points_student_t, "Student's t family, of 0.5 to infinitely many degrees"),
    'distribution-continuous-gamma': (
        ['gamma', 'chi_squared'], points_gamma, 'gamma and chi-squared families'),
    'distribution-continuous-exponential': (
        ['exponential', 'weibull'], points_exponential, 'exponential and Weibull families'),
    'distribution-continuous-beta': (
        ['beta', 'f'], points_beta, "beta family and Snedecor's F"),
}


def call(fam, name, x):
    args = 'x, a' if ARITY[fam] == 1 else 'x, a, b'
    return f'distribution.{fam}_{name}({args.replace("x", x, 1)})'


def dispatch(fam):
    """The generic function that applies routine r of the family."""
    lines = [f'{fam}_at: (item: type is math.floating, r: u8, x: item, a: item, b: item)',
             ' ' * len(f'{fam}_at: ') + '-> (y: item) =']
    names = ROUTINES[:6]
    for i, name in enumerate(names):
        keyword = 'if' if i == 0 else 'elsif'
        lines.append(f'    {keyword} r == {i} then')
        lines.append(f'        y = {call(fam, name, "x")}')
    lines.append('    elsif r == 6 then')
    lines.append(f'        y = {call(fam, "below", call(fam, "quantile", "x"))}')
    lines.append('    else')
    lines.append(f'        y = {call(fam, "above", call(fam, "quantile_above", "x"))}')
    lines.append('    end if')
    lines.append(f'end {fam}_at')
    return '\n'.join(lines)


def literal(v):
    """The shorter of a float's shortest decimal and its hexadecimal form,
    each exact."""
    if math.isinf(v):
        return 'f64.infinity' if v > 0 else '-f64.infinity'
    text = repr(v)
    if 'e' in text and '.' not in text.split('e')[0]:
        text = text.replace('e', '.0e')
    elif '.' not in text:
        text += '.0'
    mantissa, exponent = v.hex().split('p')
    mantissa = mantissa.rstrip('0')
    hexed = (mantissa + '0' if mantissa.endswith('.') else mantissa) + 'p' + exponent
    return text if len(text) <= len(hexed) else hexed


def wrapped(name, kind, items):
    """An array of the items' text, as many to a line as fit 99 columns."""
    lines, line = [], '   '
    for i, item in enumerate(items):
        piece = ' ' + item + (',' if i + 1 < len(items) else '')
        if len(line) + len(piece) > 99:
            lines.append(line)
            line = '   '
        line += piece
    lines.append(line)
    return f'{name}: [{len(items)}]{kind} = [\n' + '\n'.join(lines) + '\n]'


def array(name, kind, words, per_line, width):
    body = []
    for i in range(0, len(words), per_line):
        body.append('    ' + ', '.join(f'0x{w:0{width}x}' for w in words[i:i + per_line]))
    return f'{name}: [{len(words)}]{kind} = [\n' + ',\n'.join(body) + '\n]'


def program(name, families, rows, what):
    inputs, wides, facts, narrows = [], [], [], []
    for r in rows:
        family = families.index(r['family'])
        inputs += [literal(r['x']), literal(r['a']), literal(r['b'])]
        wides.append(bits64(r['wide']))
        routine = family * 8 + r['routine']
        nb = r['narrow_bound'] if r['narrow'] is not None else 0
        facts.append(routine | (nb << 8) | (r['wide_bound'] << 16))
        narrows.append(bits32(r['narrow']) if r['narrow'] is not None else 0xffffffff)
    dispatchers = '\n\n'.join(dispatch(f) for f in families)
    arms = []
    for i, f in enumerate(families):
        keyword = 'if' if i == 0 else 'elsif'
        arms.append(f'    {keyword} routine / 8 == {i} then\n'
                    f'        y = {f}_at(item: item, r: routine % 8, x: x, a: a, b: b)')
    arms.append('    else\n        y = math.nan(item: item)\n    end if')
    header = textwrap.fill(
        'Generated by compiler/tests/statistics/answers_continuous.py: edit that and run it, '
        f"never this file.  numeric/distribution's routines of the {what} against mpmath's "
        'values at 40 digits: each row holds a routine, its inputs, the value rounded to '
        'f64 and its bound in floats, and, where the inputs are floats of f32 too, the '
        'value rounded to f32 and its bound.  A row numbered 6 is `below` of `quantile`, '
        'one numbered 7 `above` of `quantile_above`, against the probability given.  The '
        'program exits 42 when every result is within its bound, and otherwise with 100 + '
        'r at f64 and 150 + r at f32 for the first row whose routine r, 8 times the '
        "family's place in the list plus the routine's number, missed it, so that no "
        'failure reads as 42.', width=75, initial_indent='--  ', subsequent_indent='--  ')
    return f'''\
{header}
import numeric/distribution
import core/math

{dispatchers}

apply: (item: type is math.floating, routine: u8, x: item, a: item, b: item) -> (y: item) =
{chr(10).join(arms)}
end apply

--  Reading and comparing bits, written here rather than taken from
--  core/math, so that the check does not lean on what it checks.
bits_64: (x: f64) -> (bits: u64) =
    view: ptr u64 = ptr(usize(addr x))
    bits = view.val
end bits_64

bits_32: (x: f32) -> (bits: u32) =
    view: ptr u32 = ptr(usize(addr x))
    bits = view.val
end bits_32

--  A float's place in the order of all floats: the next float up is one
--  more, and both zeros are one place.
place_64: (bits: u64) -> (key: u64) =
    key = if bits >> 63 == 1 then 0x8000000000000000 - (bits & 0x7fffffffffffffff)
          else 0x8000000000000000 + bits end if
end place_64

place_32: (bits: u32) -> (key: u32) =
    key = if bits >> 31 == 1 then 0x80000000 - (bits & 0x7fffffff)
          else 0x80000000 + bits end if
end place_32

--  Whether `got` is within `bound` floats of `want`: an infinity only
--  for itself.
within_64: (got: f64, want: u64, bound: u64) -> (yes: bool) =
    have := bits_64(got)
    if got <> got then
        yes = false
    elsif want & 0x7fffffffffffffff == 0x7ff0000000000000
      or have & 0x7fffffffffffffff == 0x7ff0000000000000 then
        yes = have == want
    else
        a := place_64(have)
        b := place_64(want)
        yes = (if a > b then a - b else b - a end if) <= bound
    end if
end within_64

within_32: (got: f32, want: u32, bound: u32) -> (yes: bool) =
    have := bits_32(got)
    if got <> got then
        yes = false
    elsif want & 0x7fffffff == 0x7f800000 or have & 0x7fffffff == 0x7f800000 then
        yes = have == want
    else
        a := place_32(have)
        b := place_32(want)
        yes = (if a > b then a - b else b - a end if) <= bound
    end if
end within_32

--  Three floats a row: x, a and b.
{wrapped('inputs', 'f64', inputs)}

--  A row's value at f64.
{array('wide', 'u64', wides, 4, 16)}

--  A row's routine, its bound at f32 shifted 8 and at f64 shifted 16.
{array('facts', 'u32', facts, 6, 8)}

--  The value at f32, or all ones where the row is not checked there.
{array('narrow', 'u32', narrows, 6, 8)}

--  The first row that missed its bound, as the header says, or 0.
run: () -> (failed: u8) =
    failed = 0
    for i in usize(0)..<{len(rows)} do
        routine := u8(facts[i] & 0xff)
        x := inputs[3 * i]
        a := inputs[3 * i + 1]
        b := inputs[3 * i + 2]
        got := apply(item: f64, routine: routine, x: x, a: a, b: b)
        if not within_64(got, wide[i], u64(facts[i] >> 16)) then
            failed = 100 + routine
            return
        end if
        if narrow[i] <> 0xffffffff then
            small := apply(item: f32, routine: routine, x: math.from_f64(item: f32, x: x),
                           a: math.from_f64(item: f32, x: a), b: math.from_f64(item: f32, x: b))
            if not within_32(small, narrow[i], (facts[i] >> 8) & 0xff) then
                failed = 150 + routine
                return
            end if
        end if
    end for
end run

public main: () -> (code: i32) =
    failed := run()
    code = if failed == 0 then 42 else i32(failed) end if
end main
'''


META = '''\
class: runtime
profiles: standard
summary: numeric/distribution's {what}: densities, their logarithms, both tails and both quantiles, and their round trips, within each routine's stated error of mpmath's 40-digit values at f64 and one float at f32
program: main.ldn
root: ../../../../..
status: 42
targets: linux-x86-64, linux-arm64, darwin-arm64, freebsd-x86-64, freebsd-arm64, linux-rv64, windows-x86-64, windows-arm64
constructs: 0170, 0290
'''


def main():
    import sys
    names = sys.argv[1:] or list(FIXTURE_SETS)
    for name in names:
        families, points, what = FIXTURE_SETS[name]
        rows = points()
        directory = FIXTURES / name
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'main.ldn').write_text(program(name, families, rows, what), encoding='utf-8')
        (directory / 'fixture.meta').write_text(META.format(what=what), encoding='utf-8')
        print(f'{name}: {len(rows)} rows')


if __name__ == '__main__':
    main()
