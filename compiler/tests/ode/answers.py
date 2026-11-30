#!/usr/bin/env python3
"""Print the reference solutions the `ode-*` runtime fixtures hold, each
beside the f64 nearest it in the hexadecimal form the fixtures write.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.numpy p.scipy])' \\
      -c python3 compiler/tests/ode/answers.py

Closed forms are computed with mpmath to 40 digits.  The stiff problems
without one, Robertson's and van der Pol's, are integrated with SciPy's
Radau IIA (`scipy.integrate.solve_ivp`, method "Radau") at a relative
tolerance of 1e-13.  Robertson's are printed beside the values the test
set for IVP solvers of the University of Bari publishes (Mazzia and
Magherini), which agree with Radau's within 1e-12 relative, and the
fixtures hold the published ones.  Van der Pol's, from (2, -0.66) at
e = 1e-6 to t = 2, are Radau's, beside LSODA's at the same tolerance,
which agree within 1e-11.  None of this is part of the pinned environment:
the fixtures keep the values, and this program is how they were found,
run once by hand.
"""
import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_ivp

mp.mp.dps = 40


def show(fixture, what, value):
    print(f"{fixture:15} {what:46} {mp.nstr(mp.mpf(value), 22):>26} {float(value).hex()}")


def robertson(t, y):
    a = -0.04 * y[0] + 1.0e4 * y[1] * y[2]
    c = 3.0e7 * y[1] ** 2
    return [a, -a - c, c]


def robertson_jacobian(t, y):
    return [[-0.04, 1.0e4 * y[2], 1.0e4 * y[1]],
            [0.04, -1.0e4 * y[2] - 6.0e7 * y[1], -1.0e4 * y[1]],
            [0.0, 6.0e7 * y[1], 0.0]]


def van_der_pol(t, y, e=1.0e-6):
    return [y[1], ((1 - y[0] ** 2) * y[1] - y[0]) / e]


def kepler(t, y):
    cube = np.hypot(y[0], y[1]) ** 3
    return [y[2], y[3], -y[0] / cube, -y[1] / cube]


def scipy_counts():
    """The steps and evaluations of SciPy's RK23 and RK45, Bogacki and
    Shampine's and Dormand and Prince's pairs, on ode-adaptive's problems
    at f64: the fixture's own for the same pairs."""
    problems = (("oscillator", lambda t, y: [y[1], -y[0]], (0.0, 10.0), [1.0, 0.0]),
                ("-2ty^2", lambda t, y: [-2 * t * y[0] ** 2], (0.0, 10.0), [1.0]),
                ("Kepler", kepler, (0.0, 2 * np.pi), [0.5, 0.0, 0.0, 3 ** 0.5]),
                ("oscillator back", lambda t, y: [y[1], -y[0]], (10.0, 0.0),
                 [np.cos(10.0), -np.sin(10.0)]))
    for tolerance in (1e-6, 1e-10):
        for method in ("RK23", "RK45"):
            for name, f, span, start in problems:
                run = solve_ivp(f, span, start, method=method, rtol=tolerance, atol=tolerance)
                print(f"  {method} {name:16} {tolerance:g}: {run.t.size - 1} steps, "
                      f"{run.nfev} evaluations")


def main():
    print(f"SciPy {scipy.__version__}, NumPy {np.__version__}, mpmath {mp.__version__}")
    show("ode-fixed", "1/(1+t^2) at t = 2", 1 / (1 + mp.mpf(2) ** 2))
    show("ode-adaptive", "cos 10", mp.cos(10))
    show("ode-adaptive", "-sin 10", -mp.sin(10))
    show("ode-adaptive", "1/(1+t^2) at t = 10, 1/101", mp.mpf(1) / 101)
    e = mp.mpf(1) / 2
    show("ode-adaptive", "Kepler e = 1/2: p_y at perihelion", mp.sqrt((1 + e) / (1 - e)))
    show("ode-adaptive", "Arenstorf's period", mp.mpf("17.0652165601579625588917206249"))
    show("ode-adaptive", "Arenstorf's initial v_y", mp.mpf("-2.00158510637908252240537862224"))
    show("ode-events", "pi/2", mp.pi / 2)
    show("ode-events", "3pi/2", 3 * mp.pi / 2)
    show("ode-events", "fall from 10 at g = 9.81, sqrt(20/9.81)", mp.sqrt(mp.mpf(20) / mp.mpf("9.81")))
    show("ode-events", "pi/6", mp.pi / 6)
    show("ode-stiff", "sin 10", mp.sin(10))
    for end, published in ((40.0, ("0.7158270687193165", "0.9185534764557054e-05",
                                   "0.2841637457458800")),
                           (1.0e11, ("0.2083340149701255e-07", "0.8333360770334713e-13",
                                     "0.9999999791665050"))):
        run = solve_ivp(robertson, (0.0, end), [1.0, 0.0, 0.0], method="Radau", rtol=1e-13,
                        atol=[1e-17, 1e-23, 1e-17], jac=robertson_jacobian)
        for i in range(3):
            print(f"  Radau y{i + 1}({end:g}) = {run.y[i, -1]:.16e}")
            show("ode-stiff", f"Robertson y{i + 1}({end:g}), published", mp.mpf(published[i]))
    radau = solve_ivp(van_der_pol, (0.0, 2.0), [2.0, -0.66], method="Radau", rtol=1e-13,
                      atol=1e-16)
    lsoda = solve_ivp(van_der_pol, (0.0, 2.0), [2.0, -0.66], method="LSODA", rtol=1e-13,
                      atol=1e-16)
    for i in range(2):
        print(f"  LSODA y{i + 1}(2) = {lsoda.y[i, -1]:.16e}")
        show("ode-stiff", f"van der Pol e = 1e-6: y{i + 1}(2), Radau's", radau.y[i, -1])

if __name__ == "__main__":
    main()
    scipy_counts()
