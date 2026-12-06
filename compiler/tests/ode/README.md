# Differential equations: problems with known solutions

`numeric/ode` is held to its tolerances by initial value problems whose
solutions are known: a closed form, a value published for the problem,
or one computed outside the program to a far tighter tolerance, by
[`answers.py`](answers.py), which names each and prints the f64 the
fixtures write. Every fixture runs both widths, the same checks at f32
and f64, and exits 42 only when every check holds.

The routines use only IEEE arithmetic and `core/math`, so every target
computes the same bits, and a method's steps and evaluations are the same
everywhere: each fixture holds those counts exactly, and they are
recorded below. A change that makes a method take more or fewer steps
changes its fixture's table, which is the point.

The tolerance a stepper is given bounds the error each step makes, not
the error at the end, which accumulates over the steps and grows with
the problem's instability. The fixtures state how far from the solution
each problem's end may be, in tolerances: twenty for every problem but
Kepler's orbit, whose error in phase is swept into position through the
close pass and reaches 506 tolerances, Dormand and Prince's at f32 and
10^-3, which is allowed 600.

## The fixtures

| fixture | what it holds |
|---|---|
| `runtime/ode-adaptive` | `bogacki_shampine`, `dormand_prince` and `rodas` on the harmonic oscillator forward and backward, y' = -2ty² and one period of Kepler's orbit of eccentricity 1/2, at two tolerances a width, their ends and their dense output at three times within the bound |
| `runtime/ode-stiff` | `rodas` on Robertson's kinetics to t = 40 and 10^11, van der Pol's oscillator at ε = 10^-6, Prothero and Robinson's problem at λ = -10^6 and a linear system with eigenvalues -1 and -1000, its Jacobian by differences and given; and `dormand_prince` stopping at its step limit on van der Pol's |
| `runtime/ode-events` | `solve_until` stopping at falling, rising and either sign changes, forward and backward, explicit and stiff, at the event's known time within twenty tolerances, and finishing when there is none |
| `runtime/ode-fixed` | the five fixed-step methods landing on the end exactly, a stage's evaluation a step, and showing their orders |
| `runtime/ode-symplectic` | `verlet` and `forest_ruth` keeping the oscillator's energy without drift for a hundred periods where `runge_kutta` drifts, Kepler's angular momentum to the rounding, and showing their orders |
| `runtime/library-shared-ode` | the module's small consumer at f32, which fits Cortex-M0 |

## Reference solutions

Robertson's values at t = 40 and 10^11 are those the test set for IVP
solvers of the University of Bari publishes; SciPy's Radau IIA at a
relative tolerance of 10^-13 agrees with them within 10^-12. Van der
Pol's from (2, -0.66) at ε = 10^-6 has no published value at this start,
and its reference is Radau IIA's at that tolerance, which LSODA's agrees
with within 10^-11; at f32 the problem's fast jump near t = 0.807 needs
steps finer than f32 resolves time there, and `rodas` stops there with
`step_too_small`, which the fixture holds. The other problems have closed
forms.

The explicit pairs take, on every problem of `ode-adaptive` at f64,
exactly the steps and evaluations SciPy 1.17.1's `RK23` and `RK45` take
with the same tolerances, and end with the same errors: the same pairs,
the same starting step and the same step control. `answers.py` prints
SciPy's counts beside the fixture's.

## Steps and evaluations

`ode-adaptive`, each cell steps, rejected steps and evaluations, at a
relative and absolute tolerance of the column's:

| method | problem | f64, 10^-6 | f64, 10^-10 | f32, 10^-3 | f32, 10^-5 |
|---|---|---|---|---|---|
| `bogacki_shampine` | oscillator to 10 | 246, 0, 740 | 5272, 0, 15818 | 26, 0, 80 | 115, 0, 347 |
| `bogacki_shampine` | y' = -2ty² to 10 | 102, 4, 320 | 2091, 6, 6293 | 15, 2, 53 | 49, 3, 158 |
| `bogacki_shampine` | Kepler, one period | 194, 0, 584 | 4175, 0, 12527 | 22, 8, 92 | 91, 0, 275 |
| `bogacki_shampine` | oscillator, 10 back to 0 | 245, 0, 737 | 5272, 0, 15818 | 26, 0, 80 | 114, 0, 344 |
| `dormand_prince` | oscillator to 10 | 38, 0, 230 | 235, 0, 1412 | 10, 0, 62 | 24, 0, 146 |
| `dormand_prince` | y' = -2ty² to 10 | 27, 3, 182 | 130, 4, 806 | 13, 1, 86 | 20, 2, 134 |
| `dormand_prince` | Kepler, one period | 29, 9, 230 | 170, 0, 1022 | 10, 3, 80 | 19, 5, 146 |
| `dormand_prince` | oscillator, 10 back to 0 | 38, 0, 230 | 235, 0, 1412 | 10, 0, 62 | 24, 0, 146 |
| `rodas` | oscillator to 10 | 28, 0, 309 | 163, 0, 1794 | 9, 0, 100 | 19, 1, 217 |
| `rodas` | y' = -2ty² to 10 | 34, 1, 348 | 180, 4, 1829 | 13, 0, 131 | 24, 1, 248 |
| `rodas` | Kepler, one period | 54, 0, 703 | 331, 4, 4332 | 17, 2, 236 | 35, 1, 463 |
| `rodas` | oscillator, 10 back to 0 | 28, 0, 309 | 163, 0, 1794 | 9, 0, 100 | 20, 0, 221 |

`ode-stiff`, each cell steps, rejected steps, evaluations, Jacobians and
factorizations; a relative tolerance of the column's, the absolute one
the same but a millionth of it for Robertson's. The differences cost
`size` + 1 evaluations a Jacobian, one of them for ∂f/∂t:

| problem | Jacobian | f64, 10^-4 | f64, 10^-8 | f32, 10^-3 | f32, 10^-4 |
|---|---|---|---|---|---|
| Robertson to 40 | differences | 26, 1, 320, 26, 27 | 155, 2, 1875, 155, 157 | 21, 0, 253, 21, 21 | 28, 0, 337, 28, 28 |
| Robertson to 40 | given | 26, 1, 216, 26, 27 | 155, 2, 1255, 155, 157 | 21, 1, 176, 21, 22 | 28, 0, 225, 28, 28 |
| Robertson to 10^11 | differences | 120, 1, 1448, 120, 121 | 651, 2, 7827, 651, 653 | 191, 41, 2454, 191, 232 | 325, 87, 4454, 325, 412 |
| Robertson to 10^11 | given | 120, 1, 968, 120, 121 | 651, 2, 5223, 651, 653 | 197, 51, 1780, 197, 248 | 335, 77, 3157, 335, 412 |
| van der Pol, ε = 10^-6 | differences | 202, 38, 2489, 202, 240 | 1962, 18, 21709, 1962, 1980 | 38, 9, 486, 39, 47 | 60, 17, 781, 60, 77 |
| van der Pol, ε = 10^-6 | given | 202, 37, 1876, 202, 239 | 1962, 17, 15816, 1962, 1979 | 34, 8, 330, 34, 42 | 60, 18, 608, 60, 78 |
| Prothero–Robinson | differences | 7, 0, 71, 7, 7 | 19, 2, 205, 19, 21 | 7, 0, 71, 7, 7 | 7, 0, 71, 7, 7 |
| Prothero–Robinson | given | 7, 0, 57, 7, 7 | 18, 2, 159, 18, 20 | 7, 0, 57, 7, 7 | 7, 0, 57, 7, 7 |
| linear, -1 and -1000 | differences | 11, 0, 122, 11, 11 | 48, 7, 578, 48, 55 | 11, 0, 122, 11, 11 | 12, 0, 133, 12, 12 |
| linear, -1 and -1000 | given | 11, 0, 89, 11, 11 | 44, 1, 360, 44, 45 | 9, 0, 73, 9, 9 | 12, 0, 97, 12, 12 |

`dormand_prince` on van der Pol's at 10^-4 with a step limit of 1000
takes 865 steps and refuses 135 at f64, 860 and 140 at f32, 6002
evaluations, and stops near t = 0.099 of 2: an explicit method's step is
held to the fast eigenvalue, about 10^-6 here, wherever the solution is
smooth.

`ode-events`, each cell steps, evaluations of the system and of the event
function, at a relative and absolute tolerance of 10^-8 at f64 and 10^-4
at f32:

| case | f64, 10^-8 | f32, 10^-4 |
|---|---|---|
| oscillator falling, `bogacki_shampine` | 180, 542, 185 | 10, 32, 14 |
| oscillator falling, `dormand_prince` | 16, 98, 21 | 4, 26, 9 |
| oscillator falling, `rodas` | 12, 133, 17 | 4, 45, 9 |
| oscillator rising | 45, 272, 50 | 8, 50, 13 |
| oscillator either way | 16, 98, 21 | 4, 26, 9 |
| oscillator backward, either way | 21, 128, 26 | 5, 32, 9 |
| falling body | 4, 26, 14 | 3, 20, 11 |
| Prothero–Robinson rising, `rodas` | 9, 91, 15 | 9, 91, 14 |
| no event, `dormand_prince` | 94, 566, 95 | 16, 98, 17 |
| no event, `rodas` | 66, 727, 67 | 13, 144, 14 |
| again from π/2, either way | 30, 182, 35 | 6, 38, 11 |


Locating an event costs three to nine evaluations of the event function
beyond one a step, and none of the system, since the search runs on the step's
dense output.

`ode-fixed` takes N and 2N steps, N 400, 100, 100, 40 and 40 for the five
methods at f64 and 400, 50, 50, 16 and 16 at f32, short of f32's
rounding, and the orders it observes are within 0.25 of 1, 2, 2, 4 and 4,
the classical method's 3.77 on y' = -2ty² at f32 the farthest.
`ode-symplectic`'s energy error over the oscillator's first and last ten
periods at h = 2π/50 is 1.97·10^-3 and 1.97·10^-3 for `verlet`, 9.6·10^-6
and 9.6·10^-6 for `forest_ruth`; on Kepler's orbit the orders observed
are 1.99 and 3.90 at f64, and the angular momentum changes by at most
four hundredths of a float a step.
