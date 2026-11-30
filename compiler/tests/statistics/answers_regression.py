"""Reference values for the statistics-regression fixture.

Run with SciPy 1.17.1, NumPy 2.4.4, mpmath 1.4.1 and statsmodels 0.14.6:

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.mpmath p.scipy p.numpy p.statsmodels])' \
      -c python3 compiler/tests/statistics/answers_regression.py

The fixture's data are written here and printed with the answers, as
Landin arrays of f64 in hex.  Every answer is computed with mpmath at 60
digits from the data as the program holds them, the floats nearest the
published decimals, so that the reference carries no rounding of its own;
statsmodels' OLS and SciPy's linregress are run beside it and their
largest relative difference from it printed.  Longley's data and the
certified values of NIST's Statistical Reference Datasets, which assume
the decimals exact, are printed beside them too.

- Longley (NIST StRD, Longley.dat): employment on six economic series,
  16 rows and an intercept, condition 4.9e9 in the 2-norm.
- A well-conditioned set made here, 20 rows, every value a multiple of a
  power of 2 that f32 holds exactly: fitted with an intercept and two
  regressors, and without the intercept.
- Norris (NIST StRD, Norris.dat): a straight line through 36 pairs, for
  simple_regression at f64; and the made set's first regressor and
  response at f32.
"""
from fractions import Fraction
import mpmath as mp
import numpy as np
import scipy
import statsmodels
import statsmodels.api as sm
from scipy import stats

mp.mp.dps = 60

LONGLEY = """
60323 83.0 234289 2356 1590 107608 1947
61122 88.5 259426 2325 1456 108632 1948
60171 88.2 258054 3682 1616 109773 1949
61187 89.5 284599 3351 1650 110929 1950
63221 96.2 328975 2099 3099 112075 1951
63639 98.1 346999 1932 3594 113270 1952
64989 99.0 365385 1870 3547 115094 1953
63761 100.0 363112 3578 3350 116219 1954
66019 101.2 397469 2904 3048 117388 1955
67857 104.6 419180 2822 2857 118734 1956
68169 108.4 442769 2936 2798 120445 1957
66513 110.8 444546 4681 2637 121950 1958
68655 112.6 482704 3813 2552 123366 1959
69564 114.2 502601 3931 2514 125368 1960
69331 115.7 518173 4806 2572 127852 1961
70551 116.9 554894 4007 2827 130081 1962
"""

# NIST's certified values for Longley: estimates, standard deviations,
# residual standard deviation, R^2, F.
LONGLEY_CERTIFIED = dict(
    params=["-3482258.63459582", "15.0618722713733", "-0.358191792925910E-01",
            "-2.02022980381683", "-1.03322686717359", "-0.511041056535807E-01",
            "1829.15146461355"],
    bse=["890420.383607373", "84.9149257747669", "0.334910077722432E-01",
         "0.488399681651699", "0.214274163161675", "0.226073200069370",
         "455.478499142212"],
    sd="304.854073561965", r2="0.995479004577296", f="330.285339234588")

NORRIS = """
0.1 0.2
338.8 337.4
118.1 118.2
888.0 884.6
9.2 10.1
228.1 226.5
668.5 666.3
998.5 996.3
449.1 448.6
778.9 777.0
559.2 558.2
0.3 0.4
0.1 0.6
778.1 775.5
668.8 666.9
339.3 338.0
448.9 447.5
10.8 11.6
557.7 556.0
228.3 228.1
998.0 995.8
888.8 887.6
119.6 120.2
0.3 0.3
0.6 0.3
557.6 556.8
339.3 339.1
888.0 887.2
998.5 999.0
778.9 779.0
10.2 11.1
117.6 118.3
228.9 229.2
668.4 669.1
449.2 448.9
0.2 0.5
"""
NORRIS_CERTIFIED = dict(b0="-0.262323073774029", b1="1.00211681802045",
                        sb0="0.232818234301152", sb1="0.429796848199937E-03",
                        sd="0.884796396144373", r2="0.999993745883712")


def made_set():
    """20 rows: x = i/4 - 2.5, z = ((7i mod 11) - 5)/8, and y = 1.5 +
    0.75x - 0.5z + ((13i mod 17) - 8)/32, all exact in f32."""
    xs, zs, ys = [], [], []
    for i in range(20):
        x = Fraction(i, 4) - Fraction(5, 2)
        z = Fraction((7 * i) % 11 - 5, 8)
        y = Fraction(3, 2) + Fraction(3, 4) * x - Fraction(1, 2) * z + Fraction((13 * i) % 17 - 8, 32)
        xs.append(x); zs.append(z); ys.append(y)
    return xs, zs, ys


def tail_t(t, df):
    """2 P(T > |t|) for Student's t of df degrees."""
    t = mp.mpf(t); df = mp.mpf(df)
    return mp.betainc(df / 2, mp.mpf(1) / 2, 0, df / (df + t * t), regularized=True)


def tail_f(f, d1, d2):
    f = mp.mpf(f); d1 = mp.mpf(d1); d2 = mp.mpf(d2)
    return mp.betainc(d2 / 2, d1 / 2, 0, d2 / (d2 + d1 * f), regularized=True)


def ols(rows, y, intercept):
    """Exact OLS by mpmath: the coefficients from the normal equations at
    60 digits, the rest from them."""
    X = mp.matrix([[mp.mpf(v) for v in row] for row in rows])
    Y = mp.matrix([mp.mpf(v) for v in y])
    n, p = X.rows, X.cols
    XtX = X.T * X
    inv = XtX ** -1
    beta = inv * (X.T * Y)
    res = Y - X * beta
    rss = sum(r * r for r in res)
    df = n - p
    s2 = rss / df
    bse = [mp.sqrt(s2 * inv[i, i]) for i in range(p)]
    tv = [beta[i] / bse[i] for i in range(p)]
    pv = [tail_t(t, df) for t in tv]
    if intercept:
        my = sum(Y) / n
        tss = sum((v - my) ** 2 for v in Y)
        k = 1
    else:
        tss = sum(v * v for v in Y)
        k = 0
    r2 = 1 - rss / tss
    adj = 1 - mp.mpf(n - k) / df * (1 - r2)
    dfm = p - k
    f = ((tss - rss) / dfm) / s2
    fp = tail_f(f, dfm, df)
    return dict(params=[beta[i] for i in range(p)], bse=bse, tvalues=tv, pvalues=pv,
                scale=s2, df=df, dfm=dfm, rsquared=r2, rsquared_adj=adj, fvalue=f, f_pvalue=fp)


def linreg(x, y):
    """SciPy's linregress formulas, exactly."""
    n = len(x)
    x = [mp.mpf(v) for v in x]; y = [mp.mpf(v) for v in y]
    mx = sum(x) / n; my = sum(y) / n
    sxx = sum((v - mx) ** 2 for v in x) / n
    syy = sum((v - my) ** 2 for v in y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y)) / n
    r = sxy / mp.sqrt(sxx * syy)
    slope = sxy / sxx
    icpt = my - slope * mx
    df = n - 2
    t = r * mp.sqrt(df / ((1 - r) * (1 + r)))
    p = tail_t(t, df)
    se = mp.sqrt((1 - r * r) * syy / sxx / df)
    ise = se * mp.sqrt(sxx + mx * mx)
    return [slope, icpt, r, p, se, ise]


def hexes(values, width=64):
    if width == 32:
        return [float(np.float32(float(v))).hex() for v in values]
    return [float(v).hex() for v in values]


def show(name, values, kind="f64", width=64):
    vals = hexes(values, width)
    body = ", ".join(vals)
    print(f"{name}: [{len(vals)}]{kind} = [{body}]")


def relative(a, b):
    a = mp.mpf(a); b = mp.mpf(b)
    return abs(a - b) / abs(b) if b != 0 else abs(a)


def fit_vector(r):
    return (r["params"] + r["bse"] + r["tvalues"] + r["pvalues"]
            + [r["scale"], r["df"], r["dfm"], r["rsquared"], r["rsquared_adj"],
               r["fvalue"], r["f_pvalue"]])


def compare_statsmodels(rows, y, exact, label):
    X = np.array(rows, dtype=float)
    res = sm.OLS(np.array(y, dtype=float), X, hasconst=None).fit()
    pairs = [(res.params, exact["params"]), (res.bse, exact["bse"]),
             (res.tvalues, exact["tvalues"]), (res.pvalues, exact["pvalues"]),
             ([res.scale], [exact["scale"]]), ([res.rsquared], [exact["rsquared"]]),
             ([res.rsquared_adj], [exact["rsquared_adj"]]),
             ([res.fvalue], [exact["fvalue"]]), ([res.f_pvalue], [exact["f_pvalue"]])]
    worst = max(float(relative(a, b)) for s, e in pairs for a, b in zip(s, e))
    print(f"-- {label}: statsmodels {statsmodels.__version__} within {worst:.2e} relative")


def main():
    print(f"-- SciPy {scipy.__version__}, NumPy {np.__version__}, mpmath {mp.__version__},"
          f" statsmodels {statsmodels.__version__}")
    rows = [line.split() for line in LONGLEY.strip().splitlines()]
    y = [float(r[0]) for r in rows]
    X = [[1.0] + [float(v) for v in r[1:]] for r in rows]
    show("longley_design", [v for row in X for v in row])
    show("longley_response", y)
    exact = ollong = ols(X, y, True)
    show("longley_answers", fit_vector(exact))
    compare_statsmodels(X, y, exact, "Longley")
    cond = np.linalg.cond(np.array(X))
    print(f"-- Longley: condition {cond:.3e} in the 2-norm")
    c = LONGLEY_CERTIFIED
    d1 = max(float(relative(a, mp.mpf(b))) for a, b in zip(exact["params"], c["params"]))
    d2 = max(float(relative(a, mp.mpf(b))) for a, b in zip(exact["bse"], c["bse"]))
    print(f"-- Longley: exact on the floats within {d1:.2e} (coefficients) and {d2:.2e}"
          " (errors) of NIST's certified values")
    show("longley_certified", [mp.mpf(v) for v in c["params"] + c["bse"]])

    xs, zs, ys = made_set()
    X3 = [[1, x, z] for x, z in zip(xs, zs)]
    show("made_design", [v for row in X3 for v in row])
    show("made_response", ys)
    for intercept, rows3, name in [(True, X3, "made_answers"),
                                   (False, [r[1:] for r in X3], "made_through_zero")]:
        e = ols(rows3, ys, intercept)
        show(name + "_wide", fit_vector(e))
        show(name + "_narrow", fit_vector(e), "f64", 32)
        compare_statsmodels([[float(v) for v in r] for r in rows3], [float(v) for v in ys], e,
                            name)

    pairs = [line.split() for line in NORRIS.strip().splitlines()]
    ny = [float(p[0]) for p in pairs]
    nx = [float(p[1]) for p in pairs]
    show("norris_x", nx)
    show("norris_y", ny)
    ln = linreg(nx, ny)
    show("norris_answers", ln)
    sp = stats.linregress(nx, ny)
    spv = [sp.slope, sp.intercept, sp.rvalue, sp.pvalue, sp.stderr, sp.intercept_stderr]
    worst = max(float(relative(a, b)) for a, b in zip(spv[:3] + spv[4:], ln[:3] + ln[4:]))
    print(f"-- Norris: SciPy linregress within {worst:.2e} relative (p is {sp.pvalue:.3g},"
          f" exactly {mp.nstr(ln[3], 5)})")
    cn = NORRIS_CERTIFIED
    print(f"-- Norris: exact on the floats within"
          f" {float(max(relative(ln[0], mp.mpf(cn['b1'])), relative(ln[1], mp.mpf(cn['b0'])))):.2e}"
          " of NIST's certified coefficients")
    small = linreg([float(v) for v in xs], [float(v) for v in ys])
    show("made_line_wide", small)
    show("made_line_narrow", small, "f64", 32)
    sp = stats.linregress([float(v) for v in xs], [float(v) for v in ys])
    spv = [sp.slope, sp.intercept, sp.rvalue, sp.pvalue, sp.stderr, sp.intercept_stderr]
    worst = max(float(relative(a, b)) for a, b in zip(spv, small))
    print(f"-- made line: SciPy linregress within {worst:.2e} relative")


main()
