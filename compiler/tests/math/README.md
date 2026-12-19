# core/math against MPFR and Arb, numeric/complex against MPC

`core/math`'s routines are measured against MPFR's correctly rounded
values, or Arb's for the special functions MPFR lacks, computed outside
the program under test. Three kinds of evidence
come from here:

- **The `math-*` runtime fixtures**, which run on every target a runtime
  fixture runs on, the firmware lanes' Cortex-M, RV32 and Xtensa included.
  Each holds tables of inputs and the correctly rounded result for each,
  and exits 42 only when every result `core/math` gives is within the
  table's bound of it, counted in representable floats: 0 for a routine
  that is exact or correctly rounded, 1 for one whose error is below one
  unit in the last place. A table holds the specials its description
  names, random inputs drawn from its domains, and the inputs of a larger
  random pool whose exact results lie nearest a rounding boundary, which
  are the hardest to round.
- **`measure`**, a million random inputs of one routine at one width,
  drawn from the same domains, run on the host and checked by MPFR, which
  reports the largest error in units in the last place of the exact
  result and an input that gives it.
- **`exhaustive`**, every one of the 2^32 inputs of a one-argument `f32`
  routine, checked the same way.

The results are the same bits on every target, save which NaN a NaN
result is, since the routines use only IEEE arithmetic, which every target
rounds alike; the fixtures check the values on each, and `digest` compares
all 2^32 `f32` results of a routine between targets bit for bit, every NaN
counted as one. Both run for hours, so they run on a host and never in a
gate, and their results are
[a record](../records/math-f32-exhaustive.json) the gate reports fresh
or stale against the code they checked (D2874).

## Files

| file | what it is |
|---|---|
| `oracle.c` | the MPFR and MPC program: case tables, input sets and the check; its header says how each is computed |
| `cases/*.json` | one file per family of routines: each fixture's tables, with their bound, domains and specials; `complex-*.json` are `numeric/complex`'s |
| `evaluate.ldn` | generated: the program `measure` and `exhaustive` run, which applies one routine to inputs it reads or enumerates |

## Commands

Inside `nix develop`:

```sh
python3 scripts/math_oracle.py fixtures [NAME...]
python3 scripts/math_oracle.py measure FUNCTION WIDTH [--count N]
python3 scripts/math_oracle.py exhaustive FUNCTION [--jobs N]
```

`fixtures` writes each `compiler/tests/fixtures/runtime/math-*` and
`complex-*` fixture a description names, and `evaluate.ldn`; a new fixture
is then made known with `scripts/add_fixture.py`. A `numeric/complex` routine
is named `complex.NAME`, as `measure complex.exp 64`. The oracle is built
against the MPFR, MPC and GMP of `flake.lock`'s nixpkgs, which `nix build
--inputs-from .` fetches, or the prefixes `$LANDIN_MPFR`, `$LANDIN_MPC` and
`$LANDIN_GMP` name.

## Size on Cortex-M0

Historical breakdown of each image on Cortex-M0's constrained reference at
`size/auto`, measured by the firmware lane's map of the linked image, in
bytes. `core/math` is the routines the fixture calls and their private
helpers, at both widths unless the name says one, with the concept's
evidence tables, 192 bytes each; libgcc is the soft float and division
helpers those routines need, which any program's float arithmetic shares;
the rest is the fixture's own tables and checks.

| fixture | `core/math` | libgcc | the fixture | text |
|---|---:|---:|---:|---:|
| the constants, `floor`, `round`, `round_even`, `split`, `scale`, `classify` (`library-shared-math`) | 3498 | 5882 | 1806 | 10656 |
| `math-acosh` | 12322 | 14114 | 3410 | 29320 |
| `math-arcsine` | 8646 | 14334 | 5078 | 27528 |
| `math-arctangent` | 7548 | 13250 | 7182 | 27496 |
| `math-asinh` | 12584 | 14114 | 3410 | 29584 |
| `math-atanh` | 6508 | 13498 | 3434 | 22952 |
| `math-cbrt` | 2606 | 11806 | 3362 | 17240 |
| `math-cosh` | 11070 | 13498 | 3506 | 27584 |
| `math-cosine` | 15426 | 10680 | 3522 | 29016 |
| `math-erf` | 12052 | 13498 | 3514 | 28576 |
| `math-erfc` | 12282 | 13498 | 3562 | 28856 |
| `math-exp` | 4796 | 13498 | 3578 | 21384 |
| `math-exp2` | 4756 | 13250 | 3626 | 21144 |
| `math-expm1` | 5840 | 13498 | 3626 | 22472 |
| `math-floor` | 2722 | 2132 | 5954 | 10256 |
| `math-fma-f32` | 2520 | 9808 | 1848 | 13604 |
| `math-fma-f64` | 6144 | 5292 | 3136 | 14364 |
| `math-gamma` | 10248 | 13718 | 3634 | 27112 |
| `math-hypot-f32` | 2182 | 4712 | 1548 | 8404 |
| `math-hypot-f64` | 3916 | 9370 | 2550 | 15652 |
| `math-log` | 4914 | 13498 | 3482 | 21400 |
| `math-log10` | 4086 | 13498 | 3554 | 20648 |
| `math-log1p` | 5280 | 13498 | 3578 | 21864 |
| `math-log2` | 3920 | 13498 | 3530 | 20456 |
| `math-pow-f32` | 5636 | 4856 | 1980 | 12436 |
| `math-pow-f64` | 9032 | 9474 | 3414 | 21732 |
| `math-remainder` | 2572 | 6910 | 3658 | 12648 |
| `math-remainder-nearest` | 4496 | 13250 | 3658 | 20912 |
| classification and the representation (`math-representation`) | 8058 | 12866 | 4728 | 25124 |
| `math-round` | 2464 | 2132 | 4598 | 8632 |
| `math-sine` | 15422 | 10680 | 3522 | 29008 |
| `math-sinh` | 11208 | 13498 | 3506 | 27728 |
| `math-sqrt` | 2788 | 8802 | 3362 | 14416 |
| `math-tangent` | 15906 | 12674 | 3522 | 31512 |
| `math-tanh` | 7264 | 13498 | 3410 | 23680 |

With D5900's direct integer conversion and the three-product approximation,
the mixed-width `math-sine`, `math-cosine` and `math-tangent` fixtures now
use 23,516, 23,524 and 26,044 bytes of `.text` at `size/auto`.

The trigonometric fixtures carry the Payne-Hanek argument reduction and
its table, about 9 KiB at `none/off` and 5 at `size/auto`, which every
`sin`, `cos` and `tan` takes at `f64`; at `f32` they reduce and evaluate
in integers and link no soft double (D4155), so a program calling
`math.sin` at `f32` alone needs 11,284 bytes of flash at `none/off` and 5,464 at
`size/auto`, with constant shifts inline and the runtime’s direct
conversion from `u64` to `f32` (D4149, D5900). At `none/off`, the
trigonometric fixtures except arctangent, along with the hyperbolic,
error and gamma fixtures, exceed the 32 KiB of flash, which
`compiler/tests/cortex-m/corpus.json` records as their profile limits; the
other profiles execute them. The arctangent's and `pow` at `f64` fit at
every profile since the firmware runtime subtracts and multiplies with
routines of its own (D5900).

## The special functions against Arb

`numeric/special`'s routines (D3295, D3304), and `log_gamma` since D3302, compute at `f64`
for both widths, so an `f32` table's bound is one float. Their oracle is
Arb, FLINT's ball arithmetic, for all but `digamma` and
`exponential_integral`, which MPFR gives (D3296):

- **A ball rounded once.** Each value is Arb's ball at a working
  precision doubled until both of its ends round to the same float, for
  the correctly rounded result, or until it is narrow to 2^-328 of the
  value, for the exact one.
- **An inverse by its floats.** `gamma_lower_inverse` and the other
  inverses are found by bisecting the format's floats on the forward
  function, which gives the correctly rounded root directly, then refined
  by Newton's method at high precision for the exact one. Each costs some
  64 forward evaluations, so the inverses' hard-case pools are small.
- **The definition's own values.** `special_case` in `oracle.c` gives
  each function's value outside its domain and at the points its
  definition fixes; the routines' doc comments state the same.
- **An envelope where there are zeros.** J's and Y's error is counted in
  units of their modulus √(J² + Y²) beyond the turning point and of the
  larger term of their reflection below it for a negative order, I's of a
  negative order in units of I + K, and digamma's below zero in units of
  the larger term of its reflection, wherever that exceeds the value. A
  table marked `"envelope": true` carries each case's own bound in floats
  after its result.
- **Integer orders.** The domain `integer:LO:HI` draws an integer
  uniformly from [LO, HI].

Arb's lower incomplete gamma is slow for a large `a`, some 36 seconds a
value at a = 1000, so `gamma_lower` and its inverse are measured to a =
500 and 256, and `gamma_upper` and its inverse, which Arb gives quickly,
to 10^4 and 8192.

The special functions' fixtures on Cortex-M0's constrained reference, the
whole image's flash in bytes at `size/auto`. Those past 32 KiB are
recorded as profile limits and leave Cortex-M0 out of their targets; the
Cortex-M7 lane executes them, and `compiler/tests/cortex-m/corpus.json`
records the RV32 lanes' own limits:

| fixture | flash at `size/auto` |
|---|---:|
| `library-shared-special`, the inverse error functions at `f32` | 21328 |
| `special-inverse-erf` | 23472 |
| `special-inverse-erfc` | 23128 |
| `special-digamma` | 23896 |
| `special-exponential-integral` | 27800 |
| `math-log-gamma` | 29012 |
| `math-log-gamma-f32` | 29292 |
| `special-gamma`, the incomplete gamma functions and their inverses | 116264 |
| `special-bessel`, J, Y, I and K | 119208 |
| `special-beta`, `log_beta` and the incomplete beta functions and their inverses | 216480 |

`special-exponential-integral`, `math-log-gamma` and `math-log-gamma-f32`
exceed 32 KiB at `none/off` alone, and are left out of Cortex-M0's
targets as `math-erf` is.

## A description

```json
{"fixtures": {"math-roots": {"summary": "...", "tables": [
  {"fn": "cbrt", "width": 64, "bound": 1, "random": 32, "hard": 16,
   "pool": 20000, "domains": ["bits", "log:-1074:1024:+-"],
   "specials": ["0", "-0", "inf", "nan", "0x1p-1074"]}]}}}
```

A domain is `bits`, every bit pattern alike; `uniform:LO:HI`; or
`log:E1:E2:SIGN`, a power of two drawn from [E1, E2) with a uniform
significand, signed `+`, `-` or `+-`. `domains2` to `domains4` are the
second to fourth input float's; a complex argument is two, its real part
first. A special is a decimal or hexadecimal float Python reads, rounded
to the table's width, or a list of one per input float. `"norm": true`
measures a complex result in units of its larger part, as `pow`'s table
does. A
fixture's image must fit Cortex-M0's 32 KiB of flash, so a family's tables
are split among several fixtures where they do not.

## numeric/complex against MPC

The `complex-*` fixtures and `measure complex.NAME` hold `numeric/complex`
to MPC's correctly rounded values the same way, with these differences:

- **Each part on its own.** A complex result's real and imaginary parts
  are rounded and measured each against the same part of MPC's result,
  in units in its own last place, and a case passes only when both are
  within the bound. `pow`'s table is measured in units of the larger
  part instead, since a part much smaller than the other, or an exact
  zero part beside a rounded one, as `(-2)^0.5` has, has no small error
  of its own; its domains keep the parts of `z` within 4 and of `w`
  within 2, and `measure complex.pow 64 --domain uniform:-100:100
  --domain2 uniform:-100:100 --domain3 uniform:-1000:1000 --domain4
  uniform:-1000:1000` shows the error does not grow with |w·log z|.
- **A part beside NaN by magnitude.** Annex G leaves the sign of nearly
  every zero or infinity beside a NaN part unspecified, so such a part is
  compared by magnitude alone, in the fixtures and in `measure`.
- **MPC in MPFR's whole exponent range.** MPC's intermediate values
  underflow in the format's range, so the oracle evaluates MPC's functions
  unrestricted and rounds the result into the format once, by its ternary
  value. `tanh`'s and `tan`'s tables still stop at |x| = 2^59, past which
  MPC's own e^(2x) overflows MPFR's range and loses the sign of the
  imaginary zero.
- **The specials** are a grid: each part one of 0, -0, 1, -1, 0.5, -2.5,
  the least subnormal, the greatest finite value, the infinities and NaN,
  every pair of them for a one-argument routine, and a pair of twelve
  numbers for each argument of `add`, `subtract`, `multiply`, `divide` and
  `pow`, with exact powers beside `pow`'s.

The largest error of a million random inputs per routine and width, in
units in the last place of a part, as each routine's doc comment states
it. f32's `pow`, `tan` and `tanh` round each part once from f64's, and a
million random inputs were all correctly rounded:

| routine | f64 | f32 |
|---|---:|---:|
| `add`, `subtract`, `negate`, `conjugate`, `project` | 0 | 0 |
| `multiply` | 1.00 | 1.00 |
| `divide` | 3.21 | 3.32 |
| `abs` | 0.91 | 1.08 |
| `arg` | 1.42 | 1.45 |
| `from_polar` | 1.53 | 1.46 |
| `exp` | 2.10 | 2.03 |
| `log` | 1.47 | 1.45 |
| `pow`, of the larger part | 3.44 | 0.50 |
| `sqrt` | 2.00 | 2.00 |
| `sin` | 2.72 | 3.04 |
| `cos` | 2.84 | 2.73 |
| `tan` | 2.32 | 0.50 |
| `sinh` | 2.63 | 2.73 |
| `cosh` | 2.84 | 2.81 |
| `tanh` | 2.28 | 0.50 |
| `asin` | 3.05 | 3.22 |
| `acos`, `acosh` | 3.30 | 3.40 |
| `atan` | 3.44 | 3.52 |
| `asinh` | 3.31 | 3.63 |
| `atanh` | 3.30 | 3.54 |

Cortex-M0's constrained reference holds 32 KiB of flash. The families
whose `f32` half fits there have a fixture per width; the image at
`size/auto`, in bytes:

| fixture | flash at `size/auto` |
|---|---:|
| `complex-arithmetic-f32` | 13696 |
| `complex-arithmetic-f64` | 25080 |
| `complex-multiply-f32` | 23624 |
| `complex-multiply-f64` | 32664 |
| `complex-divide-f32` | 25592 |
| `complex-sqrt-f32` | 14100 |
| `complex-sqrt-f64` | 25584 |
| `complex-exp-f32` | 31696 |
| `complex-log-f32` | 24844 |
| `complex-arctangent-f32` | 20500 |
| `complex-atanh-f32` | 20228 |
| `complex-signs` | 31576 |
| `complex-polar-form`, `polar` at `f32` | 10552 |

Every other fixture, and these at `none/off` where the table above is
near the limit, is past it with the `core/math` routines it calls and
libgcc's soft float: a single elementary function at `f64`, and a
trigonometric or hyperbolic one at either width, whose `f32` argument
reduction is in `f64`. `compiler/tests/cortex-m/corpus.json` records each
as a profile limit with its size, and the Cortex-M7 corpus lane, with 4
MiB of code memory, executes them all.
