# Functions of one variable: test problems with known answers

`numeric/calculus`, `numeric/polynomial` and `numeric/interpolation` are held to
the tolerance each routine states by test problems whose answers are
known: a closed form, or a value computed to 40 digits with mpmath
outside the program, by [`answers.py`](answers.py), which names each and
prints the f64 the fixtures write. Every fixture runs both widths, the
same checks at f32 and f64, and exits 42 only when every check holds.

The routines use only IEEE arithmetic and `core/math`, so every target
computes the same bits, and the number of times a method evaluates its
function is the same everywhere: each fixture holds those counts exactly,
and they are recorded below. A change that makes a method spend more or
fewer evaluations changes its fixture's table, which is the point.

## The fixtures

| fixture | what it holds |
|---|---|
| `runtime/calculus-roots` | `bisection`, `root` and `newton` on seven problems, to full precision and to a tolerance of 2^-20: each root within twice the stopping width and eight floats; a bracket without a sign change fails `not_bracketed` |
| `runtime/calculus-minima` | `golden_section` and `minimum` on five problems, to full precision and to 2^-10: the place within 4√ε of the scale and twice the tolerance, the value within 4ε and 8 tolerance² |
| `runtime/calculus-derivative` | `derivative` of six functions from a step of 0.1: within 2^-42 at f64 and 2^-17 at f32, relative above 1 |
| `runtime/calculus-integrals` | `gauss_legendre`'s 5-point rule against its closed form and its 20-point largest node; an 8-point rule exact on x^14; `integrate` on ten integrands to a relative 10^-10 at f64 and 10^-5 at f32, each converged, within the tolerance, and its error estimate no smaller than its error |
| `runtime/polynomial-arithmetic` | every arithmetic routine exact on small integer polynomials |
| `runtime/polynomial-roots` | `roots` of eight polynomials, each root within the problem's bound in ε |
| `runtime/polynomial-chebyshev` | fits of x³, e^x on [0, 2] and Runge's function, their values, derivative and integral |
| `runtime/interpolation-polynomial` | barycentric weights reproducing a cubic, Chebyshev points in closed form, e^x at 15 points within 8ε, Runge's function at 81 within 10^-6 |
| `runtime/interpolation-splines` | linear tables exact, the not-a-knot and clamped splines reproducing a cubic within 64ε, the natural spline through sin within 10^-5, the monotone cubic through a step monotone and within it |
| `runtime/library-shared-calculus`, `-polynomial`, `-interpolation` | each module's small consumer at f32, which fits Cortex-M0 |

## Evaluations

The problems of `calculus-roots`, each bracket and root: x³ - 2x - 5 on
[2, 3]; cos x - x on [0, 1]; e^x - 2 on [0, 2]; (x - 1)³ on [0, 3], a
triple root; x^10 - 1 on [0, 1.5]; sin x - x/2 on [π/2, π]; and
x² - 2^-40 on [0, 1], whose root 2^-20 is tiny. Evaluations of
bisection, Brent's method and Newton's, at full precision and then to
2^-20:

| problem | f64, 0 | f64, 2^-20 | f32, 0 | f32, 2^-20 |
|---|---|---|---|---|
| x³ - 2x - 5 | 51, 8, 9 | 22, 7, 8 | 22, 7, 8 | 21, 7, 8 |
| cos x - x | 53, 9, 7 | 22, 7, 7 | 24, 6, 6 | 22, 6, 6 |
| e^x - 2 | 52, 10, 8 | 23, 8, 7 | 24, 9, 8 | 23, 8, 7 |
| (x - 1)³ | 54, 152, 85 | 24, 62, 34 | 25, 64, 36 | 23, 60, 33 |
| x^10 - 1 | 53, 12, 11 | 23, 11, 10 | 24, 10, 10 | 22, 10, 10 |
| sin x - x/2 | 52, 9, 8 | 23, 8, 8 | 23, 8, 8 | 22, 8, 8 |
| x² - 2^-40 | 22, 40, 27 | 22, 3, 22 | 22, 40, 26 | 22, 3, 22 |

Brent's method takes about a sixth of bisection's evaluations at a
simple root, and more at the triple root, where its interpolation keeps
stepping short; Newton's method with its derivative takes about as many
as Brent's at a simple root.

The problems of `calculus-minima`: (x - 2)² + 1 on [0, 5]; cos x on
[2, 4]; e^x - 2x on [0, 2]; x⁴ - x on [0, 1]; and x + 1/x on [0.5, 3].
Evaluations of golden section and Brent's method, at full precision and
then to 2^-10:

| problem | f64, 0 | f64, 2^-10 | f32, 0 | f32, 2^-10 |
|---|---|---|---|---|
| (x - 2)² + 1 | 75, 6 | 19, 6 | 33, 6 | 19, 6 |
| cos x | 72, 9 | 17, 6 | 30, 6 | 17, 6 |
| e^x - 2x | 75, 11 | 17, 8 | 33, 8 | 17, 8 |
| x⁴ - x | 74, 11 | 15, 8 | 32, 8 | 15, 8 |
| x + 1/x | 75, 14 | 17, 11 | 33, 16 | 17, 11 |

`calculus-derivative`'s functions, e^x at 1, sin x at 1, x³ at 2, 1/x at
0.5, log x at 3 and atan x at 1, took 14, 12, 8, 16, 14 and 18
evaluations at f64 and 10, 8, 8, 12, 10 and 16 at f32.

`calculus-integrals`' integrands: √x on [0, 1]; sin x on [0, π]; 1/(1 +
x²) on [0, 1]; e^-x on [0, ∞); e^-x² on (-∞, ∞); 1/(1 + x²) on (-∞, 0];
log x on [0, 1]; 1/√x on [0, 1]; sin x on [π, 0]; and x e^-x on [0, ∞).
Evaluations, 15 for each interval and 30 for each on the whole line:

| integrand | f64, 10^-10 | f32, 10^-5 |
|---|---|---|
| √x | 585 | 285 |
| sin x | 15 | 15 |
| 1/(1 + x²) | 45 | 15 |
| e^-x | 135 | 105 |
| e^-x² | 390 | 150 |
| 1/(1 + x²), half-infinite | 75 | 45 |
| log x | 1005 | 555 |
| 1/√x | 1965 | 1035 |
| sin x, reversed | 15 | 15 |
| x e^-x | 165 | 135 |

The singularities at an end, of log x and 1/√x and of √x's derivative,
take the most intervals: QUADPACK's qags would extrapolate them by Wynn's
ε-algorithm, which `integrate` does not.

`polynomial-roots`' polynomials and the sweeps of evaluations, at f64 and
f32: (x - 1)(x - 2)(x - 3)(x² + 1), 30 and 30; x⁸ - 1, 48 and 40;
Wilkinson's of degree 10, 110 and 90; (x - 1)³(x + 2), 64 and 32;
x²(x - 5), whose zero roots are exact and whose third is linear, 0; (x -
2^-10)(x - 2^10), 56 and 30; 2x + 3, 0; and the constant 5, which has no
roots. The worst root's error, in ε of its scale: 2 and 2, 1 and 1, about
1.9·10^5 and 6.3·10^5 for Wilkinson's, whose roots are that ill
conditioned, 2.9·10^10 and 5.5·10^4 for the triple root, ε^(1/3) of it,
and at most 2 for the rest.

## Firmware

Every fixture here but the three `library-shared-*` ones holds both
widths and calls `core/math`'s routines for its test functions, so its
image is past Cortex-M0's 32 KiB of flash with the soft float:
`compiler/tests/cortex-m/corpus.json` records each as a profile limit
with its sizes, and the Cortex-M7 corpus lane, with 4 MiB of code
memory, executes it. `polynomial-arithmetic` fits at every profile but
`none/off`. The `library-shared-*` fixtures execute on Cortex-M0 at every
profile.
