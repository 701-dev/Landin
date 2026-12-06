#!/usr/bin/env python3
"""Print the minima `F*` of the Moré–Garbow–Hillstrom problems that the
`optimize-*` fixtures hold their runs to, compiler/tests/optimize/runs's
`minima`, to 30 digits beside the f64 nearest each in hexadecimal.

Each minimum starts from a point a method of numeric/optimize reached, to
ten digits, or for Brown almost-linear's second minimum the paper's
(0, ..., 0, n + 1), and is refined by Levenberg–Marquardt steps in
mpmath at 34 digits over answers.py's definitions of the problems, the
Jacobian by numerical differentiation, until a step gains nothing at 28
digits.  A minimum whose gradient is not then below 10^-8 of `max(F, 1)`
is reported, not used.  Biggs EXP6's second minimum, 5.65565e-3 as the
paper prints it, lies at the end of a valley the refinement follows
down to 0, so the value the fixtures keep is the one BFGS converges to
at f64 with a gradient below 10^-10, which every gradient method
reaches to 14 digits.

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath])' -c python3 compiler/tests/optimize/minima.py

mpmath is not part of the pinned environment: the fixtures keep the
values, and this program is how they were computed, run once by hand.
It takes about half an hour.
"""
import mpmath as mp

import answers

mp.mp.dps = 34

# Problem and the point to start from, one row for each minimum.
STARTS = [
    (1, ['1', '1']),
    (2, ['5', '4']),
    (2, ['11.41277899', '-0.8968052533']),
    (3, ['1.09815933e-05', '9.10614674']),
    (4, ['1000000', '2e-06']),
    (5, ['3', '0.5']),
    (6, ['0.2578252137', '0.2578252137']),
    (7, ['1', '-4.323715067e-24', '0']),
    (8, ['0.08241055975', '1.133036092', '2.343695179']),
    (9, ['0.3989561378', '1.000019084', '-2.479865441e-19']),
    (10, ['0.005609636471', '6181.346346', '345.2236346']),
    (11, ['50', '25', '1.5']),
    (12, ['6.562861024', '6.562861024', '4.731166054e-17']),
    (13, ['4.557402339e-12', '-4.557402339e-13', '5.779740418e-13', '5.779740418e-13']),
    (14, ['1', '1', '1', '1']),
    (15, ['0.1928069346', '0.1912823289', '0.1230565069', '0.1360623308']),
    (16, ['-11.59443989', '13.20363004', '-0.4034395999', '0.2367791297']),
    (17, ['0.3754100521', '1.935846908', '-1.464687132', '0.01286753463', '0.02212269968']),
    (18, ['4', '10', '3', '5', '1', '1']),
    (18, ['1.711415997', '17.68319813', '1.163143662', '5.186561533', '1.711415997', '1.163143662']),
    (19, ['1.309977155', '0.4315537948', '0.633661699', '0.599430535', '0.7541832269', '0.9042885781', '1.365811836', '4.823698816', '2.398684866', '4.568874598', '5.675341471']),
    (20, ['-0.01572508663', '1.012434869', '-0.2329916258', '1.260430086', '-1.51372892', '0.9929964309']),
    (21, ['1', '1', '1', '1', '1', '1', '1', '1', '1', '1']),
    (22, ['5.926032746e-12', '-5.926032746e-13', '3.789841119e-12', '3.789841119e-12', '5.898087028e-12', '-5.898087028e-13', '2.926278852e-12', '2.926278852e-12', '-1.005028877e-12', '1.005028877e-13', '-3.265708089e-12', '-3.265708089e-12']),
    (23, ['0.1581222983', '0.158122299', '0.1581222996', '0.1581223002', '0.1581223008', '0.1581223014', '0.1581223021', '0.1581223027', '0.1581223033', '0.1581223039']),
    (24, ['0.1999836052', '0.01035065623', '0.01960493424', '0.03208906877', '0.04993266718', '0.07651398918', '0.1186240665', '0.1921448974', '0.3473205842', '0.3691643599']),
    (25, ['1', '1', '1', '1', '1', '1', '1', '1', '1', '1']),
    (26, ['0.03439628893', '0.03503231574', '0.03571919583', '0.03646522422', '0.03728091174', '0.03817986255', '0.03918014108', '0.04030650264', '0.1797201917', '0.1562408814']),
    (26, ['0.05515090424', '0.05684061725', '0.05876400211', '0.0609906088', '0.06362621475', '0.06684317985', '0.2081615171', '0.1643630946', '0.08500688754', '0.09143146546']),
    (27, ['1', '1', '1', '1', '1', '1', '1', '1', '1', '1']),
    (27, ['0'] * 9 + ['11']),
    (28, ['-0.04316498252', '-0.08157715654', '-0.1144857144', '-0.1409735769', '-0.1599086962', '-0.1698772023', '-0.1690899838', '-0.1552495352', '-0.1253558917', '-0.07541653369']),
    (29, ['-0.04316498252', '-0.08157715654', '-0.1144857144', '-0.1409735769', '-0.1599086962', '-0.1698772023', '-0.1690899838', '-0.1552495352', '-0.1253558917', '-0.07541653369']),
    (30, ['-0.570722132', '-0.68180695', '-0.702210076', '-0.7055106299', '-0.7049061557', '-0.701496607', '-0.6918893224', '-0.6657965144', '-0.596035109', '-0.4164122575']),
    (31, ['-0.4283028636', '-0.4765964244', '-0.5196524636', '-0.5580993248', '-0.5925061568', '-0.6245036822', '-0.6232394714', '-0.6213938418', '-0.6204535967', '-0.5864692707']),
    (31, ['0.2107138574', '0.2609766859', '0.2279476727', '0.1970255879', '0.2032296936', '0.2219159796', '0.1628122427', '0.04830253839', '-0.07935657232', '-0.153125174']),
    (32, ['-1', '-1', '-1', '-1', '-1']),
    (33, ['0.7298701299', '0.4597402597', '0.1896103896', '-0.08051948052', '-0.3506493506']),
    (34, ['1', '0.3914807302', '0.08722109533', '-0.2170385396', '1']),
    (35, ['0.04315276015', '0.1930908404', '0.2663287069', '0.5', '0.5', '0.7336712931', '0.8069091596', '0.9568472398']),
]


def total(f, x):
    return mp.fsum(r * r for r in f(x))


def refine(f, x, m):
    """Levenberg–Marquardt from x: F, the gradient's largest element over
    max(F, 1), and the point."""
    n = len(x)
    best = total(f, x)
    mu = mp.mpf("1e-12")
    for _ in range(80):
        r = f(x)
        jac = mp.matrix(answers.jacobian(f, x, m))
        g = jac.T * mp.matrix(r)
        if max(abs(v) for v in g) <= mp.mpf("1e-30") * max(best, 1):
            break
        a = jac.T * jac
        moved = False
        for _ in range(40):
            b = a.copy()
            for k in range(n):
                b[k, k] += mu * (a[k, k] + mp.mpf("1e-30"))
            try:
                p = mp.lu_solve(b, -g)
            except ZeroDivisionError:
                mu *= 4
                continue
            y = [x[k] + p[k] for k in range(n)]
            fy = total(f, y)
            if fy < best:
                small = best - fy <= mp.mpf("1e-28") * best
                x, best, moved = y, fy, not small
                mu = max(mu / 3, mp.mpf("1e-40"))
                break
            mu *= 4
        if not moved:
            break
    jac = mp.matrix(answers.jacobian(f, x, m))
    g = jac.T * mp.matrix(f(x))
    return best, max(abs(2 * v) for v in g) / max(best, 1)


def main():
    problems = {p[0]: p for p in answers.problems()}
    for number, point in STARTS:
        _, name, _, m, _, f = problems[number]
        x = [mp.mpf(t) for t in point]
        start = total(f, x)
        value, gradient = refine(f, x, m)
        note = ""
        if start > mp.mpf("1e-10") and value < start * (1 - mp.mpf("1e-6")):
            note = f" (left the start's valley; the start's own F is {mp.nstr(start, 15)})"
        if gradient > mp.mpf("1e-8"):
            note += f" (gradient {mp.nstr(gradient, 3)}: not a minimum)"
        if value < mp.mpf("1e-30"):
            value = mp.mpf(0)
        print(f"{number:2} {name:50} {mp.nstr(value, 30):>36} {float(value).hex()}{note}")


if __name__ == "__main__":
    main()
