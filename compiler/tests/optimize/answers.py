#!/usr/bin/env python3
"""Print what the `optimize-problems` runtime fixture holds for each of
the 35 test problems of Moré, Garbow and Hillstrom, "Testing
Unconstrained Optimization Software", ACM TOMS 7(1), 1981, pp. 17-41,
at the sizes compiler/tests/optimize/problems fixes: the objective
F(x0) = sum f_i(x0)^2 at the paper's standard starting point, and two
checksums of the Jacobian there, S1 = sum |J_ij| and
S2 = sum J_ij (i+1)(j+1) for i, j counted from 0. Each is printed to 25
digits beside the f64 nearest it in hexadecimal.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath])' -c python3 compiler/tests/optimize/answers.py

With `--landin` it prints the three tables the fixture holds instead.

The problems are defined here again from the paper, independently of
the Landin module, and the Jacobian is found by mpmath's numerical
differentiation of the residuals at 40 digits, so that it does not
share the module's analytic derivatives. The starting point and the
data are the paper's decimal values, exact here. mpmath is not part of
the pinned environment: the fixture keeps the values, and this program
is how they were computed, run once by hand.
"""
import sys

import mpmath as mp

mp.mp.dps = 40

M = mp.mpf


def dec(text):
    return [M(t) for t in text.split()]


BARD_Y = dec("0.14 0.18 0.22 0.25 0.29 0.32 0.35 0.39 0.37 0.58 0.73 0.96 1.34 2.10 4.39")
GAUSS_Y = dec("0.0009 0.0044 0.0175 0.0540 0.1295 0.2420 0.3521 0.3989"
              " 0.3521 0.2420 0.1295 0.0540 0.0175 0.0044 0.0009")
MEYER_Y = dec("34780 28610 23650 19630 16370 13720 11540 9744 8261 7030 6005"
              " 5147 4427 3820 3307 2872")
KOWALIK_Y = dec("0.1957 0.1947 0.1735 0.1600 0.0844 0.0627 0.0456 0.0342 0.0323 0.0235 0.0246")
KOWALIK_U = dec("4 2 1 0.5 0.25 0.167 0.125 0.1 0.0833 0.0714 0.0625")
OSBORNE1_Y = dec("0.844 0.908 0.932 0.936 0.925 0.908 0.881 0.850 0.818 0.784 0.751"
                 " 0.718 0.685 0.658 0.628 0.603 0.580 0.558 0.538 0.522 0.506 0.490"
                 " 0.478 0.467 0.457 0.448 0.438 0.431 0.424 0.420 0.414 0.411 0.406")
OSBORNE2_Y = dec("1.366 1.191 1.112 1.013 0.991 0.885 0.831 0.847 0.786 0.725 0.746"
                 " 0.679 0.608 0.655 0.616 0.606 0.602 0.626 0.651 0.724 0.649 0.649"
                 " 0.694 0.644 0.624 0.661 0.612 0.558 0.533 0.495 0.500 0.423 0.395"
                 " 0.375 0.372 0.391 0.396 0.405 0.428 0.429 0.523 0.562 0.607 0.653"
                 " 0.672 0.708 0.633 0.668 0.645 0.632 0.591 0.559 0.597 0.625 0.739"
                 " 0.710 0.729 0.720 0.636 0.581 0.428 0.292 0.162 0.098 0.054")


def theta(x1, x2):
    t = mp.atan(x2 / x1) / (2 * mp.pi)
    return t if x1 > 0 else t + M("0.5")


def chebyshev(i, x):
    """T_i of the interval [0, 1]."""
    return mp.chebyt(i, 2 * x - 1)


# Each problem: (number, name, n, m, x0, residuals x -> list of f_i).
def problems():
    out = []

    def add(number, name, n, m, x0, f):
        out.append((number, name, n, m, [M(v) for v in x0], f))

    add(1, "Rosenbrock", 2, 2, ["-1.2", 1],
        lambda x: [10 * (x[1] - x[0] ** 2), 1 - x[0]])
    add(2, "Freudenstein and Roth", 2, 2, ["0.5", -2],
        lambda x: [-13 + x[0] + ((5 - x[1]) * x[1] - 2) * x[1],
                   -29 + x[0] + ((x[1] + 1) * x[1] - 14) * x[1]])
    add(3, "Powell badly scaled", 2, 2, [0, 1],
        lambda x: [10 ** 4 * x[0] * x[1] - 1,
                   mp.exp(-x[0]) + mp.exp(-x[1]) - M("1.0001")])
    add(4, "Brown badly scaled", 2, 3, [1, 1],
        lambda x: [x[0] - 10 ** 6, x[1] - 2 * M(10) ** -6, x[0] * x[1] - 2])
    add(5, "Beale", 2, 3, [1, 1],
        lambda x: [y - x[0] * (1 - x[1] ** i)
                   for i, y in zip((1, 2, 3), (M("1.5"), M("2.25"), M("2.625")))])
    add(6, "Jennrich and Sampson", 2, 10, ["0.3", "0.4"],
        lambda x: [2 + 2 * i - (mp.exp(i * x[0]) + mp.exp(i * x[1])) for i in range(1, 11)])
    add(7, "Helical valley", 3, 3, [-1, 0, 0],
        lambda x: [10 * (x[2] - 10 * theta(x[0], x[1])),
                   10 * (mp.sqrt(x[0] ** 2 + x[1] ** 2) - 1), x[2]])

    def bard(x):
        r = []
        for i in range(1, 16):
            u, v = M(i), M(16 - i)
            w = min(u, v)
            r.append(BARD_Y[i - 1] - (x[0] + u / (v * x[1] + w * x[2])))
        return r
    add(8, "Bard", 3, 15, [1, 1, 1], bard)
    add(9, "Gaussian", 3, 15, ["0.4", 1, 0],
        lambda x: [x[0] * mp.exp(-x[1] * ((8 - i) / M(2) - x[2]) ** 2 / 2) - GAUSS_Y[i - 1]
                   for i in range(1, 16)])
    add(10, "Meyer", 3, 16, ["0.02", 4000, 250],
        lambda x: [x[0] * mp.exp(x[1] / (45 + 5 * i + x[2])) - MEYER_Y[i - 1]
                   for i in range(1, 17)])

    def gulf(x):
        r = []
        for i in range(1, 11):
            t = M(i) / 100
            y = 25 + (-50 * mp.log(t)) ** (M(2) / 3)
            r.append(mp.exp(-abs(y - x[1]) ** x[2] / x[0]) - t)
        return r
    add(11, "Gulf research and development", 3, 10, [5, "2.5", "0.15"], gulf)

    def box(x):
        r = []
        for i in range(1, 11):
            t = M(i) / 10
            r.append(mp.exp(-t * x[0]) - mp.exp(-t * x[1])
                     - x[2] * (mp.exp(-t) - mp.exp(-10 * t)))
        return r
    add(12, "Box three-dimensional", 3, 10, [0, 10, 20], box)
    add(13, "Powell singular", 4, 4, [3, -1, 0, 1],
        lambda x: [x[0] + 10 * x[1], mp.sqrt(5) * (x[2] - x[3]),
                   (x[1] - 2 * x[2]) ** 2, mp.sqrt(10) * (x[0] - x[3]) ** 2])
    add(14, "Wood", 4, 6, [-3, -1, -3, -1],
        lambda x: [10 * (x[1] - x[0] ** 2), 1 - x[0], mp.sqrt(90) * (x[3] - x[2] ** 2),
                   1 - x[2], mp.sqrt(10) * (x[1] + x[3] - 2),
                   (x[1] - x[3]) / mp.sqrt(10)])
    add(15, "Kowalik and Osborne", 4, 11, ["0.25", "0.39", "0.415", "0.39"],
        lambda x: [KOWALIK_Y[i] - x[0] * (u * u + u * x[1]) / (u * u + u * x[2] + x[3])
                   for i, u in enumerate(KOWALIK_U)])

    def brown_dennis(x):
        r = []
        for i in range(1, 21):
            t = M(i) / 5
            r.append((x[0] + t * x[1] - mp.exp(t)) ** 2
                     + (x[2] + x[3] * mp.sin(t) - mp.cos(t)) ** 2)
        return r
    add(16, "Brown and Dennis", 4, 20, [25, 5, -5, -1], brown_dennis)
    add(17, "Osborne 1", 5, 33, ["0.5", "1.5", -1, "0.01", "0.02"],
        lambda x: [OSBORNE1_Y[i] - (x[0] + x[1] * mp.exp(-10 * i * x[3])
                                    + x[2] * mp.exp(-10 * i * x[4])) for i in range(33)])

    def biggs(x):
        r = []
        for i in range(1, 14):
            t = M(i) / 10
            y = mp.exp(-t) - 5 * mp.exp(-10 * t) + 3 * mp.exp(-4 * t)
            r.append(x[2] * mp.exp(-t * x[0]) - x[3] * mp.exp(-t * x[1])
                     + x[5] * mp.exp(-t * x[4]) - y)
        return r
    add(18, "Biggs EXP6", 6, 13, [1, 2, 1, 1, 1, 1], biggs)

    def osborne2(x):
        r = []
        for i in range(65):
            t = M(i) / 10
            r.append(OSBORNE2_Y[i] - (x[0] * mp.exp(-t * x[4])
                                      + x[1] * mp.exp(-(t - x[8]) ** 2 * x[5])
                                      + x[2] * mp.exp(-(t - x[9]) ** 2 * x[6])
                                      + x[3] * mp.exp(-(t - x[10]) ** 2 * x[7])))
        return r
    add(19, "Osborne 2", 11, 65,
        ["1.3", "0.65", "0.65", "0.7", "0.6", 3, 5, 7, 2, "4.5", "5.5"], osborne2)

    def watson(x, n=6):
        r = []
        for i in range(1, 30):
            t = M(i) / 29
            s1 = mp.fsum((j - 1) * x[j - 1] * t ** (j - 2) for j in range(2, n + 1))
            s2 = mp.fsum(x[j - 1] * t ** (j - 1) for j in range(1, n + 1))
            r.append(s1 - s2 ** 2 - 1)
        r.append(x[0])
        r.append(x[1] - x[0] ** 2 - 1)
        return r
    add(20, "Watson", 6, 31, [0] * 6, watson)

    def ext_rosenbrock(x):
        r = []
        for k in range(0, 10, 2):
            r += [10 * (x[k + 1] - x[k] ** 2), 1 - x[k]]
        return r
    add(21, "Extended Rosenbrock", 10, 10, ["-1.2", 1] * 5, ext_rosenbrock)

    def ext_powell(x):
        r = []
        for k in range(0, 12, 4):
            r += [x[k] + 10 * x[k + 1], mp.sqrt(5) * (x[k + 2] - x[k + 3]),
                  (x[k + 1] - 2 * x[k + 2]) ** 2, mp.sqrt(10) * (x[k] - x[k + 3]) ** 2]
        return r
    add(22, "Extended Powell singular", 12, 12, [3, -1, 0, 1] * 3, ext_powell)
    a = M("1e-5")
    add(23, "Penalty I", 10, 11, list(range(1, 11)),
        lambda x: [mp.sqrt(a) * (v - 1) for v in x] + [mp.fsum(v * v for v in x) - M("0.25")])

    def penalty2(x, n=10):
        r = [x[0] - M("0.2")]
        for i in range(2, n + 1):
            y = mp.exp(M(i) / 10) + mp.exp(M(i - 1) / 10)
            r.append(mp.sqrt(a) * (mp.exp(x[i - 1] / 10) + mp.exp(x[i - 2] / 10) - y))
        for i in range(n + 1, 2 * n):
            r.append(mp.sqrt(a) * (mp.exp(x[i - n] / 10) - mp.exp(M(-1) / 10)))
        r.append(mp.fsum((n - j + 1) * x[j - 1] ** 2 for j in range(1, n + 1)) - 1)
        return r
    add(24, "Penalty II", 10, 20, ["0.5"] * 10, penalty2)

    def variably(x, n=10):
        s = mp.fsum(j * (x[j - 1] - 1) for j in range(1, n + 1))
        return [v - 1 for v in x] + [s, s * s]
    add(25, "Variably dimensioned", 10, 12, [1 - M(j) / 10 for j in range(1, 11)], variably)

    def trigonometric(x, n=10):
        c = mp.fsum(mp.cos(v) for v in x)
        return [n - c + i * (1 - mp.cos(x[i - 1])) - mp.sin(x[i - 1]) for i in range(1, n + 1)]
    add(26, "Trigonometric", 10, 10, [M(1) / 10] * 10, trigonometric)

    def almost_linear(x, n=10):
        s = mp.fsum(x)
        return [x[i] + s - (n + 1) for i in range(n - 1)] + [mp.fprod(x) - 1]
    add(27, "Brown almost-linear", 10, 10, ["0.5"] * 10, almost_linear)
    h = M(1) / 11
    tt = [(j + 1) * h for j in range(10)]
    xi = [t * (t - 1) for t in tt]

    def boundary(x):
        r = []
        for i in range(10):
            left = x[i - 1] if i > 0 else 0
            right = x[i + 1] if i < 9 else 0
            r.append(2 * x[i] - left - right + h * h * (x[i] + tt[i] + 1) ** 3 / 2)
        return r
    add(28, "Discrete boundary value", 10, 10, xi, boundary)

    def integral(x):
        r = []
        for i in range(10):
            below = mp.fsum(tt[j] * (x[j] + tt[j] + 1) ** 3 for j in range(i + 1))
            above = mp.fsum((1 - tt[j]) * (x[j] + tt[j] + 1) ** 3 for j in range(i + 1, 10))
            r.append(x[i] + h * ((1 - tt[i]) * below + tt[i] * above) / 2)
        return r
    add(29, "Discrete integral equation", 10, 10, xi, integral)

    def tridiagonal(x):
        r = []
        for i in range(10):
            left = x[i - 1] if i > 0 else 0
            right = x[i + 1] if i < 9 else 0
            r.append((3 - 2 * x[i]) * x[i] - left - 2 * right + 1)
        return r
    add(30, "Broyden tridiagonal", 10, 10, [-1] * 10, tridiagonal)

    def banded(x, n=10, lower=5, upper=1):
        r = []
        for i in range(n):
            s = mp.fsum(x[j] * (1 + x[j]) for j in range(max(0, i - lower), min(n, i + upper + 1))
                        if j != i)
            r.append(x[i] * (2 + 5 * x[i] ** 2) + 1 - s)
        return r
    add(31, "Broyden banded", 10, 10, [-1] * 10, banded)

    def full_rank(x, n=5, m=10):
        s = mp.fsum(x)
        return [x[i] - 2 * s / m - 1 for i in range(n)] + [-2 * s / m - 1] * (m - n)
    add(32, "Linear function - full rank", 5, 10, [1] * 5, full_rank)

    def rank1(x, n=5, m=10):
        s = mp.fsum((j + 1) * x[j] for j in range(n))
        return [(i + 1) * s - 1 for i in range(m)]
    add(33, "Linear function - rank 1", 5, 10, [1] * 5, rank1)

    def rank1_zero(x, n=5, m=10):
        s = mp.fsum((j + 1) * x[j] for j in range(1, n - 1))
        return [M(-1)] + [i * s - 1 for i in range(1, m - 1)] + [M(-1)]
    add(34, "Linear function - rank 1 with zero columns and rows", 5, 10, [1] * 5, rank1_zero)

    def chebyquad(x, n=8, m=8):
        r = []
        for i in range(1, m + 1):
            mean = mp.fsum(chebyshev(i, v) for v in x) / n
            exact = M(-1) / (i * i - 1) if i % 2 == 0 else M(0)
            r.append(mean - exact)
        return r
    add(35, "Chebyquad", 8, 8, [M(j) / 9 for j in range(1, 9)], chebyquad)
    return out


def jacobian(f, x, m):
    j = [[M(0)] * len(x) for _ in range(m)]
    for k in range(len(x)):
        for i in range(m):
            def fi(v, i=i, k=k):
                y = list(x)
                y[k] = v
                return f(y)[i]
            j[i][k] = mp.diff(fi, x[k])
    return j


def answers():
    rows = []
    for number, name, n, m, x0, f in problems():
        assert len(x0) == n, number
        r = f(x0)
        assert len(r) == m, number
        value = mp.fsum(v * v for v in r)
        jac = jacobian(f, x0, m)
        s1 = mp.fsum(abs(jac[i][k]) for i in range(m) for k in range(n))
        s2 = mp.fsum(jac[i][k] * (i + 1) * (k + 1) for i in range(m) for k in range(n))
        rows.append((number, name, n, m, value, s1, s2))
    return rows


def table(title, values):
    print(f"{title}: [35]f64 = [")
    for k in range(0, 35, 3):
        line = ", ".join(float(v).hex() for v in values[k:k + 3])
        print(f"    {line}{',' if k + 3 < 35 else ']'}")


def main():
    rows = answers()
    if "--landin" in sys.argv[1:]:
        table("objectives", [r[4] for r in rows])
        table("sums", [r[5] for r in rows])
        table("weighted", [r[6] for r in rows])
        return
    for number, name, n, m, value, s1, s2 in rows:
        print(f"{number:2} {name} (n {n}, m {m})")
        for what, v in (("F(x0)", value), ("S1", s1), ("S2", s2)):
            print(f"   {what:6} {mp.nstr(v, 25, min_fixed=-1, max_fixed=-1):>32} {float(v).hex()}")


if __name__ == "__main__":
    main()
