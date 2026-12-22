# numeric/optimize: test problems and what each method spends on them

`numeric/optimize`'s methods are held to the 35 test problems of Moré,
Garbow and Hillstrom, to four problems with bounds whose minima are
closed forms, and to eleven small linear programs. These methods use only
IEEE arithmetic and `core/math`, so every target computes the same bits:
the fixtures hold how each run ended, the minimum it reached and the
evaluations it spent exactly, and this file records them. A change that
makes a method spend more or reach less changes its fixture's table,
which is the point.

## Smooth inequalities

[`optimize-inequalities`](../fixtures/runtime/optimize-inequalities/main.ldn)
checks two problems from Hock and Schittkowski, *Test Examples for
Nonlinear Programming Codes*. The reference points can also be verified
by substitution. Both objectives are strictly convex and the constraints
are convex, so the following feasible stationary points are minima.

| Problem | Start | Minimum point | Objective | Multipliers for c ≤ 0 |
|---|---|---|---:|---|
| [HS12](https://raw.githubusercontent.com/casadi/casadi/main/test/python/hock_schittkowski/hs012.py) | (0, 0) | (2, 3) | −30 | 1/2 |
| [HS22](https://raw.githubusercontent.com/casadi/casadi/main/test/python/hock_schittkowski/hs022.py) | (2, 2) | (1, 1) | 1 | 2/3, 2/3 |

The fixture recomputes feasibility, complementarity and both stationarity
equations at the returned point to 10⁻⁷. It checks iteration budgets
of zero and one separately from callback counts. The
[f32 fixture](../fixtures/runtime/optimize-inequalities-narrow/main.ldn) uses a sphere in
16 variables to exercise eight inactive constraints and an impossible
variant with a stationary start. The scratch holds 192 elements, 768
bytes at f32 or 1,536 at f64.

## The problems

`problems/` is one test-support module, `compiler/tests/optimize/problems`,
which a fixture imports with `import compiler/tests/optimize/problems`
from the root `../../../../..`. It holds the 35 problems of J. J. Moré,
B. S. Garbow and K. E. Hillstrom, "Testing Unconstrained Optimization
Software", ACM TOMS 7(1), 1981, pp. 17-41. Each problem is its residuals
f_i(x), i = 1 to m, with their analytic Jacobian. Its objective is the
paper's F(x) = sum f_i(x)^2, and `problems.start` gives the paper's
standard starting point x0. The routines are generic over
`math.floating`.

Where the paper leaves n or m open, the module fixes the size commonly
used with the set. F* is the least F the paper prints, at these sizes;
where it prints two, both are given.

| # | problem | n | m | F* |
|---|---|---|---|---|
| 1 | Rosenbrock | 2 | 2 | 0 |
| 2 | Freudenstein and Roth | 2 | 2 | 0; 48.9842... |
| 3 | Powell badly scaled | 2 | 2 | 0 |
| 4 | Brown badly scaled | 2 | 3 | 0 |
| 5 | Beale | 2 | 3 | 0 |
| 6 | Jennrich and Sampson | 2 | 10 | 124.362... |
| 7 | Helical valley | 3 | 3 | 0 |
| 8 | Bard | 3 | 15 | 8.21487...e-3; 17.4286... |
| 9 | Gaussian | 3 | 15 | 1.12793...e-8 |
| 10 | Meyer | 3 | 16 | 87.9458... |
| 11 | Gulf research and development | 3 | 10 | 0 |
| 12 | Box three-dimensional | 3 | 10 | 0 |
| 13 | Powell singular | 4 | 4 | 0 |
| 14 | Wood | 4 | 6 | 0 |
| 15 | Kowalik and Osborne | 4 | 11 | 3.07505...e-4; 1.02734...e-3 |
| 16 | Brown and Dennis | 4 | 20 | 85822.2... |
| 17 | Osborne 1 | 5 | 33 | 5.46489...e-5 |
| 18 | Biggs EXP6 | 6 | 13 | 5.65565...e-3; 0 |
| 19 | Osborne 2 | 11 | 65 | 4.01377...e-2 |
| 20 | Watson | 6 | 31 | 2.28767...e-3 |
| 21 | Extended Rosenbrock | 10 | 10 | 0 |
| 22 | Extended Powell singular | 12 | 12 | 0 |
| 23 | Penalty I | 10 | 11 | 7.08765...e-5 |
| 24 | Penalty II | 10 | 20 | 2.93660...e-4 |
| 25 | Variably dimensioned | 10 | 12 | 0 |
| 26 | Trigonometric | 10 | 10 | 0 |
| 27 | Brown almost-linear | 10 | 10 | 0; 1 |
| 28 | Discrete boundary value | 10 | 10 | 0 |
| 29 | Discrete integral equation | 10 | 10 | 0 |
| 30 | Broyden tridiagonal | 10 | 10 | 0 |
| 31 | Broyden banded | 10 | 10 | 0 |
| 32 | Linear function, full rank | 5 | 10 | m - n = 5 |
| 33 | Linear function, rank 1 | 5 | 10 | m(m - 1)/(2(2m + 1)) = 2.14285... |
| 34 | Linear function, rank 1 with zero columns and rows | 5 | 10 | (m² + 3m - 6)/(2(2m - 3)) = 3.64705... |
| 35 | Chebyquad | 8 | 8 | 3.51687...e-3 |

`answers.py` defines the 35 problems again in mpmath, from the paper and
independently of the module. At each x0 it computes F(x0) to 40 digits,
and two checksums of the Jacobian, S1 = sum |J_ij| and
S2 = sum J_ij (i+1)(j+1). It finds the Jacobian by numerical
differentiation of the residuals, so it shares nothing with the
module's analytic derivatives. The paper prints no F(x0) to compare
with. The runtime fixture `optimize-problems` holds the module to these
values at f64, and holds F(x0) at f32 too. The fixture's header gives
the tolerances.

## The minima

[`minima.py`](minima.py) computes every minimum the fixtures hold a run
to, to 30 digits: from a point some method reached, it takes
Levenberg–Marquardt steps in mpmath at 34 digits over `answers.py`'s
definitions until a step gains nothing at 28 digits, and reports the
gradient there. Besides each problem's least value these are the local
minima the methods reach from the standard starts: Freudenstein and
Roth's 48.98…, Biggs EXP6's 5.65565…e-3, the trigonometric function's
2.79506…e-5 and Broyden banded's 3.05728…; Brown almost-linear's 1, which
the paper prints, no method reaches. Biggs EXP6's second minimum lies at
the end of a valley the refinement follows down to 0, so `runs`
keeps the value BFGS converges to there at f64, which every gradient
method reaches to 14 digits. `compiler/tests/optimize/runs` holds the
values as f64, `runs.minima`.

## The runs

Each `optimize-*` fixture below runs its methods on every problem from
the standard start and holds, for each run, how it ended, which minimum
it reached and its evaluations, the differences' included. A run
reached a minimum `F*` when its value is within `10^-8·F* + 10^-12` of
it at f64; `optimize-differences` allows `10^-6·F* + 10^-8`, what
differenced derivatives leave, and `optimize-narrow` `10^-4·F* +
10^-5` at f32. The gradient methods stop at a gradient of 10^-10,
10^-6 with differences and 10^-4 at f32, Nelder–Mead at a simplex
within 10^-12, the least squares methods at `Jᵀ·f` of 10^-10 and the
systems' at residuals of 10^-10; every run stops at 3000 evaluations,
Nelder–Mead's at 20000.

In the tables a number is the run's evaluations; ` s` marks a run that
stalled, ` l` one that ran out of evaluations, and neither one that
converged. A run that reached the problem's least value has no other
mark, `†` marks a local minimum named above, and `–` a run that reached
none. A stalled run is not a failed one: a gradient of 10^-10 cannot be
met where `F*` is large, and the method then stops when no step makes
progress, at the minimum to the arithmetic's precision.

How many of the 35 problems each method brings to a minimum, and to the
least value:

| fixture | method | a minimum | the least value |
|---|---|---|---|
| `optimize-quasi-newton` | BFGS | 35 | 31 |
| | limited-memory BFGS | 33 | 30 |
| `optimize-conjugate-fletcher-reeves` | Fletcher–Reeves | 31 | 28 |
| `optimize-conjugate-polak-ribiere` | Polak–Ribière | 31 | 28 |
| `optimize-conjugate-hager-zhang` | Hager–Zhang | 31 | 27 |
| `optimize-nelder-mead-1-21`, `-22-23`, `-24-35` | Nelder–Mead | 35 | 33 |
| `optimize-least-squares` | Gauss–Newton | 29 | 29 |
| | Levenberg–Marquardt | 35 | 33 |
| `optimize-equations`, of 14 | Newton | 12 | 12 |
| | Powell's hybrid | 14 | 12 |
| `optimize-differences` | L-BFGS, forward | 31 | 28 |
| | L-BFGS, central | 30 | 27 |
| | Levenberg–Marquardt, forward | 35 | 33 |
| | Levenberg–Marquardt, central | 35 | 33 |
| `optimize-narrow`, at f32 | BFGS | 31 | 27 |
| | Polak–Ribière | 27 | 25 |
| | Nelder–Mead | 31 | 29 |
| | Levenberg–Marquardt | 31 | 29 |
| | Powell's hybrid, of 14 | 14 | 12 |

The problems no method misses are the small, well-scaled ones; Meyer's
(10), whose residuals span eight orders of magnitude, and Powell's badly
scaled function (3) separate the methods most. The systems' fourteen are
the problems with as many residuals as variables. Chebyquad of eight (35)
has no zero, so the least of its sum of squares is the most a solver can
reach; the trigonometric function (26) has a zero the hybrid method does
not reach from its start, ending in the local minimum instead.

The methods use only IEEE arithmetic and `core/math`, so these are the
evaluations on every target. The fixtures keep their work space in their
modules' storage, not on the stack, so that the firmware lanes, whose
stacks are 4 KiB on the reference and 64 KiB on the Cortex-M7, can run
them. The Cortex-M7 lane makes every run but `optimize-differences`'s,
of which it makes every fourth from the first within the session's 20
seconds; the Xtensa lanes, whose processors compute `f64` in software,
make every second run of `optimize-quasi-newton`, every third of
`optimize-narrow` and of `optimize-least-squares`, every fourth of each
`optimize-conjugate-*`, every seventh of `optimize-differences`, the
fourteen of the `optimize-nelder-mead-*` recorded at 1000 evaluations or
fewer, and every run of the rest; their fused multiply-adds are software
too. The fixtures
past Cortex-M0's 32 KiB, all but `library-shared-optimize`, record their
sizes there as image limits.

### `optimize-quasi-newton`

| problem | BFGS | L-BFGS |
|---|---|---|
| 1 | 48 | 46 |
| 2 | 45 s† | 21† |
| 3 | 231 | 3000 s– |
| 4 | 39 | 40 |
| 5 | 19 | 18 |
| 6 | 69 s | 191 s |
| 7 | 34 | 37 |
| 8 | 27 | 80 |
| 9 | 9 | 9 |
| 10 | 582 s | 513 s– |
| 11 | 235 | 242 |
| 12 | 41 | 44 |
| 13 | 74 | 97 |
| 14 | 47 | 130 |
| 15 | 41 | 194 s |
| 16 | 71 s | 173 s |
| 17 | 176 s | 324 s |
| 18 | 52† | 55† |
| 19 | 147 s | 459 s |
| 20 | 79 s | 210 s |
| 21 | 48 | 51 |
| 22 | 74 | 106 |
| 23 | 84 | 78 |
| 24 | 481 s | 1095 s |
| 25 | 2 | 20 |
| 26 | 64 s† | 185 s† |
| 27 | 25 | 21 |
| 28 | 36 | 139 |
| 29 | 11 | 10 |
| 30 | 23 | 38 |
| 31 | 105 s† | 23 |
| 32 | 3 | 3 |
| 33 | 3 | 3 |
| 34 | 3 | 3 |
| 35 | 40 | 95 s |

### `optimize-conjugate-fletcher-reeves`, `-polak-ribiere` and `-hager-zhang`

One fixture for each method, a column of the table each.


| problem | FR | PR | HZ |
|---|---|---|---|
| 1 | 131 | 118 | 112 |
| 2 | 81 | 79 | 132 s† |
| 3 | 503 s– | 599 s– | 539 |
| 4 | 100 s | 116 s | 122 s |
| 5 | 82 | 63 | 105 |
| 6 | 143 s | 156 s | 171 s |
| 7 | 153 | 181 | 254 |
| 8 | 165 s | 232 s | 217 s |
| 9 | 32 | 31 | 34 |
| 10 | 3000 s– | 3000 l– | 3000 s– |
| 11 | 3000 l– | 3000 s– | 3000 l– |
| 12 | 164 | 66 | 299 |
| 13 | 877 | 888 | 1096 |
| 14 | 188 | 221 | 651 |
| 15 | 475 s | 324 s | 915 s |
| 16 | 121 s | 145 s | 162 s |
| 17 | 3000 s– | 3000 s– | 3000 l– |
| 18 | 677 s† | 541 s† | 1178 s† |
| 19 | 1984 s | 2299 s | 916 s |
| 20 | 2495 s | 3000 l | 1276 s |
| 21 | 176 | 117 | 112 |
| 22 | 624 | 478 | 1497 |
| 23 | 186 | 135 | 160 |
| 24 | 1507 s | 1470 s | 3000 l– |
| 25 | 2 | 2 | 2 |
| 26 | 167 s† | 188 s† | 175 s† |
| 27 | 96 | 73 | 65 |
| 28 | 346 | 521 | 416 |
| 29 | 55 | 59 | 56 |
| 30 | 62 | 65 | 78 |
| 31 | 184 s† | 158 s† | 250 s† |
| 32 | 3 | 3 | 3 |
| 33 | 4 | 4 | 4 |
| 34 | 4 | 4 | 4 |
| 35 | 166 s | 208 s | 181 s |

### `optimize-nelder-mead-1-21`, `-22-23` and `-24-35`

One fixture for each range of problems, the rows of the table they run.


| problem | NM |
|---|---|
| 1 | 339 |
| 2 | 227† |
| 3 | 884 |
| 4 | 357 |
| 5 | 218 |
| 6 | 183 |
| 7 | 504 |
| 8 | 566 |
| 9 | 347 |
| 10 | 3219 s |
| 11 | 1647 |
| 12 | 630 |
| 13 | 1297 |
| 14 | 1126 |
| 15 | 712 |
| 16 | 1082 s |
| 17 | 1822 |
| 18 | 4606 |
| 19 | 4647 |
| 20 | 1675 |
| 21 | 6498 |
| 22 | 14010 |
| 23 | 7223 |
| 24 | 11666 |
| 25 | 3034 |
| 26 | 2603† |
| 27 | 3004 |
| 28 | 2261 |
| 29 | 1848 |
| 30 | 2024 |
| 31 | 1971 |
| 32 | 991 |
| 33 | 759 |
| 34 | 817 |
| 35 | 1854 |

### `optimize-least-squares`

| problem | GN | LM |
|---|---|---|
| 1 | 27 | 21 |
| 2 | 446 s– | 29 s† |
| 3 | 96 | 74 |
| 4 | 30 | 24 |
| 5 | 10 | 13 |
| 6 | 308 s– | 29 s |
| 7 | 13 | 15 |
| 8 | 7 | 9 |
| 9 | 3 | 4 |
| 10 | 22 s | 155 s |
| 11 | 3000 l– | 183 |
| 12 | 7 | 7 |
| 13 | 15 | 15 |
| 14 | 130 | 53 |
| 15 | 43 | 16 |
| 16 | 3000 l | 438 s |
| 17 | 17 | 26 |
| 18 | 444 s– | 45 |
| 19 | 27 | 18 |
| 20 | 12 | 15 |
| 21 | 27 | 21 |
| 22 | 15 | 15 |
| 23 | 105 | 82 |
| 24 | 3000 l– | 97 |
| 25 | 11 | 14 |
| 26 | 15 | 26† |
| 27 | 14 | 8 |
| 28 | 4 | 7 |
| 29 | 4 | 4 |
| 30 | 6 | 6 |
| 31 | 7 | 7 |
| 32 | 2 | 4 |
| 33 | 2 | 7 |
| 34 | 2 | 12 s |
| 35 | 3000 l– | 64 s |

### `optimize-equations`

| problem | Newton | hybrid |
|---|---|---|
| 1 | 27 | 36 |
| 2 | 560 s– | 124 s† |
| 3 | 95 | 156 |
| 7 | 12 | 38 |
| 13 | 20 | 28 |
| 21 | 27 | 36 |
| 22 | 20 | 28 |
| 26 | 15 | 462 s† |
| 27 | 16 | 12 |
| 28 | 4 | 5 |
| 29 | 4 | 5 |
| 30 | 6 | 13 |
| 31 | 7 | 23 |
| 35 | 3000 l– | 324 s |

### `optimize-differences`

| problem | L-BFGS, forward | L-BFGS, central | LM, forward | LM, central |
|---|---|---|---|---|
| 1 | 138 | 220 | 51 | 83 |
| 2 | 63† | 105† | 56† | 83† |
| 3 | 177 s– | 745– | 214 | 356 |
| 4 | 330 s– | 200 | 57 | 91 |
| 5 | 48 | 80 | 27 | 43 |
| 6 | 408 s | 565 s | 66 s | 97 s |
| 7 | 524 s | 231 | 47 | 80 |
| 8 | 108 | 189 | 28 | 49 |
| 9 | 32 | 56 | 12 | 21 |
| 10 | 1664 s– | 3003 s– | 621 s | 1036 s |
| 11 | 376– | 644– | 690 | 1200 |
| 12 | 152 | 266 | 24 | 42 |
| 13 | 640 | 387 | 55 | 99 |
| 14 | 800 s | 1026 | 224 | 396 |
| 15 | 230 | 405 | 42 | 74 |
| 16 | 580 s | 783 s | 1958 s | 3005 l |
| 17 | 2394 s | 3003 l | 133 | 243 |
| 18 | 336† | 650† | 239 | 437 |
| 19 | 2952 | 3013 l– | 134 | 255 |
| 20 | 1260 | 1144 | 70 | 130 |
| 21 | 1727 | 1596 | 179 | 339 |
| 22 | 2535 | 2950 | 143 | 275 |
| 23 | 803 | 1512 | 665 | 1265 |
| 24 | 2222 | 3003 l– | 973 | 1853 |
| 25 | 220 | 420 | 132 | 252 |
| 26 | 352† | 672† | 169† | 319† |
| 27 | 209 | 399 | 77 | 147 |
| 28 | 1650 | 1638 | 55 | 105 |
| 29 | 77 | 147 | 33 | 63 |
| 30 | 286 | 546 | 55 | 105 |
| 31 | 165 | 315 | 66 | 126 |
| 32 | 24 | 33 | 18 | 33 |
| 33 | 246 s | 33 | 24 | 44 |
| 34 | 606 s | 33 | 24 | 44 |
| 35 | 288 | 527 | 233 | 433 |

### `optimize-narrow` at f32

| problem | BFGS | PR | NM | LM | hybrid |
|---|---|---|---|---|---|
| 1 | 46 | 97 | 219 | 19 | 36 |
| 2 | 23 s† | 60 | 120† | 22 s† | 61 s† |
| 3 | 19 s– | 53 s– | 753 | 72 | 93 |
| 4 | 36 | 38 s– | 45– | 21 |  |
| 5 | 16 | 34 | 108 | 10 |  |
| 6 | 74 s | 98 s | 66 | 18 s |  |
| 7 | 31 | 127 | 256 | 13 | 35 |
| 8 | 23 | 88 s | 291 | 6 |  |
| 9 | 3 | 3 | 96 | 2 |  |
| 10 | 8 s– | 83 s– | 2939 s– | 152 s– |  |
| 11 | 2– | 2– | 637 | 5– |  |
| 12 | 38 | 49 | 409 | 6 |  |
| 13 | 35 | 187 | 429 | 8 | 13 |
| 14 | 44 | 133 | 762 | 51 |  |
| 15 | 35 | 138 | 323 | 8 |  |
| 16 | 40 s | 92 s | 637 s | 241 s |  |
| 17 | 51 s– | 340 s– | 342– | 22 |  |
| 18 | 46† | 412 s– | 3000 l | 34 |  |
| 19 | 83 | 996 s– | 2695 | 11 |  |
| 20 | 54 | 1954 s– | 907 | 9 |  |
| 21 | 45 | 83 | 3000 l– | 19 | 36 |
| 22 | 35 | 129 | 3000 l | 8 | 13 |
| 23 | 19 | 27 | 3001 l | 31– |  |
| 24 | 27 | 46 | 3000 l | 84 |  |
| 25 | 2 | 2 | 1863 | 11 |  |
| 26 | 28† | 67† | 784† | 16† | 137 s† |
| 27 | 20 | 33 | 1698 | 3– | 9 |
| 28 | 30 | 317 | 984 | 3 | 3 |
| 29 | 6 | 22 | 586 | 3 | 3 |
| 30 | 18 | 36 | 818 | 5 | 7 |
| 31 | 51† | 98 s† | 734 | 6 | 12 |
| 32 | 3 | 3 | 398 | 3 |  |
| 33 | 10 s | 43 s | 259 | 11 s |  |
| 34 | 4 s | 44 s | 273 | 8 |  |
| 35 | 35 | 67 s | 627 | 26 | 211 s |


## Linear programs

`runtime/optimize-linear-programs` solves eleven programs at f64 and
f32, whose optima [`linear.py`](linear.py) finds by enumerating every
vertex in exact rational arithmetic, independently of the simplex
method. Each optimal value is within 10^-12 at f64 and 10^-4 at f32,
relative above 1, and the point meets every row. The pivots, both
phases', are the same at both widths:

| program | optimum | pivots |
|---|---|---|
| Wyndor glass, three rows at most | -36 at (2, 6) | 2 |
| two rows at least | 14/5 at (8/5, 6/5) | 2 |
| two equations | 3 at (1, 2) | 2 |
| x at most 1 and at least 2 | infeasible | 1 |
| -x with x - y at most 1 | unbounded | 1 |
| Beale's cycling example | -5/4 | 6 |
| Klee–Minty cube of four variables | -625 | 15 |
| a redundant equation | -2 at (0, 2) | 2 |
| a negative bound | 4 at (2, 0) | 1 |
| transportation, two sources and three sinks | 465 | 6 |
| diet, three rows at least and one at most | 10 | 4 |

Dantzig's rule alone cycles on Beale's example; the method's switch to
Bland's rule after a pivot that did not move ends it in six. The
Klee–Minty cube takes Dantzig's rule through all 2^4 - 1 vertices.

## Bounds

`runtime/optimize-bounds` runs the limited-memory BFGS with bounds on
four problems whose constrained minima are closed forms: Σ (x_i - i)^2
over [0, 2.5]^5, three upper bounds active; Rosenbrock's function with
x0 at most 1/2; a quadratic with x1's lower bound active; and
Σ e^x_i - 2 x_i with one bound active at each end and one variable free.
Each converges within 10^-11 at f64 and 10^-5 at f32, its gradient
given, by forward and by central differences. Evaluations:

| problem | f64 given, forward, central | f32 given, forward, central |
|---|---|---|
| Σ (x_i - i)^2 | 3, 18, 37 | 3, 24, 37 |
| Rosenbrock, x0 ≤ 1/2 | 33, 99, 161 | 32, 99, 172 |
| quadratic, x1 ≥ 1 | 5, 15, 22 | 5, 15, 22 |
| Σ e^x_i - 2 x_i | 6, 24, 32 | 5, 20, 27 |

## Edges

`runtime/optimize-edges` holds five behaviours reviews of the routines
found missing, at f64: Nelder–Mead from a point where the function is
NaN ranks it as +∞ and converges to (2, 2) in 158 evaluations rather
than reporting the NaN converged; Nelder–Mead in one variable takes the
classic coefficients, so a shrink does not collapse the simplex, and
finds sin 5x's minimum in 94; the limited-memory BFGS by forward
differences beside a variable whose bounds are equal steps past neither
and converges in 6; and Powell's hybrid method refuses a trial outside
the logarithm's domain without taking Broyden's update from it and finds
ln x = 1's root in 11; and Nelder–Mead in one variable takes the
centroid of its one best point as that point, not half of it, and
finds (x − 10)²'s minimum from 8 with a step of 0.1 in 70, where it
reported 8.8 converged before the review of 2026-12-10.
