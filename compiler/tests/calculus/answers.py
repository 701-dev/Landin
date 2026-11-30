#!/usr/bin/env python3
"""Print the known answers the `calculus-*`, `polynomial-*` and
`interpolation-*` runtime fixtures hold, to 40 digits with mpmath, each
beside the f64 nearest it in the hexadecimal form the fixtures write.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath])' -c python3 compiler/tests/calculus/answers.py

mpmath is not part of the pinned environment: the fixtures keep the
values, and this program is how they were computed, run once by hand.
"""
import mpmath as mp

mp.mp.dps = 40


def show(fixture, what, value):
    print(f"{fixture:26} {what:42} {mp.nstr(value, 22):>26} {float(value).hex()}")


def main():
    show("calculus-roots", "real root of x^3 - 2x - 5", mp.findroot(lambda x: x**3 - 2*x - 5, 2.09))
    show("calculus-roots", "fixed point of cos", mp.findroot(lambda x: mp.cos(x) - x, 0.74))
    show("calculus-roots", "root of e^x - 2, ln 2", mp.log(2))
    show("calculus-roots", "root of sin x - x/2 in [pi/2, pi]",
         mp.findroot(lambda x: mp.sin(x) - x / 2, 1.9))
    show("calculus-minima", "minimum of e^x - 2x, its value", 2 - 2 * mp.log(2))
    place = mp.mpf(4) ** (-mp.mpf(1) / 3)
    show("calculus-minima", "minimum of x^4 - x, 4^(-1/3)", place)
    show("calculus-minima", "its value", place**4 - place)
    show("calculus-derivative", "e", mp.e)
    show("calculus-derivative", "cos 1", mp.cos(1))
    show("calculus-derivative", "1/3", mp.mpf(1) / 3)
    s = mp.sqrt(mp.mpf(10) / 7)
    show("calculus-integrals", "5-point node sqrt(5 + 2s)/3", mp.sqrt(5 + 2 * s) / 3)
    show("calculus-integrals", "5-point node sqrt(5 - 2s)/3", mp.sqrt(5 - 2 * s) / 3)
    show("calculus-integrals", "weight (322 - 13 sqrt 70)/900", (322 - 13 * mp.sqrt(70)) / 900)
    show("calculus-integrals", "weight (322 + 13 sqrt 70)/900", (322 + 13 * mp.sqrt(70)) / 900)
    show("calculus-integrals", "weight 128/225", mp.mpf(128) / 225)
    show("calculus-integrals", "20-point largest node",
         mp.findroot(lambda t: mp.legendre(20, t), mp.cos(mp.pi * 0.75 / 20.5)))
    for name, value in [("2/3", mp.mpf(2) / 3), ("pi/4", mp.pi / 4), ("sqrt pi", mp.sqrt(mp.pi)),
                        ("pi/2", mp.pi / 2)]:
        show("calculus-integrals", name, value)
    runge = lambda x: 1 / (1 + 25 * x * x)
    for x in ["0.3", "1.7"]:
        show("polynomial-chebyshev", f"e^{x}", mp.exp(mp.mpf(x)))
    show("polynomial-chebyshev", "e^2 - 1", mp.e**2 - 1)
    show("polynomial-chebyshev", "Runge at 0.3", runge(mp.mpf("0.3")))
    show("polynomial-chebyshev", "(2/5) atan 5", mp.mpf(2) / 5 * mp.atan(5))
    for x in ["0.1", "0.77"]:
        show("interpolation-polynomial", f"e^{x}", mp.exp(mp.mpf(x)))
    for x in ["0.3", "0.95"]:
        show("interpolation-polynomial", f"Runge at {x}", runge(mp.mpf(x)))


if __name__ == "__main__":
    main()
