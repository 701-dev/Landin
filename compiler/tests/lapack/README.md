# core/dense against LAPACK's test programs

`core/dense`'s factorizations and solvers are checked by LAPACK's own
test programs for the linear-equation and least-squares routines,
`TESTING/LIN` of Reference-LAPACK 3.12.1, translated into the
`dense-lapack-*` runtime fixtures as `compiler/tests/dense/README.md`
describes the BLAS's. Each fixture keeps its program's matrices, its
parameters from `dtest.in`, its reference computations and its test
ratios, which are held under 20 at `f64` and at `f32`, each with its
own ε: the roadmap's threshold, stricter than `dtest.in`'s 30.

## The shared generator

The test programs draw their matrices from LAPACK's matrix generator,
and so do the fixtures: `generate/` is one test-support module,
`compiler/tests/lapack/generate`, which every fixture imports with
`import compiler/tests/lapack/generate` from the root
`../../../../..`. It is a translation of LAPACK's code, not library code,
so that a fixture draws the matrices LAPACK's program draws; its NOTICE
carries LAPACK's licence. It holds:

| routine | LAPACK | what it gives |
|---|---|---|
| `seed_of`, `uniform_batch`, `random_vector`, `random_uniform`, `random_number` | `dlaruv`, `dlarnv`, `dlaran`, `dlarnd` | the random numbers from an `ISEED` of four integers, uniform on (0, 1) or (-1, 1) or normal, the same sequence LAPACK draws |
| `diagonal_values` | `dlatm1` | the singular values or eigenvalues a matrix is made from, by `MODE` 1 to 6 and `COND` |
| `general_matrix`, `symmetric_matrix` | `dlagge`, `dlagsy` | a matrix with those values under random orthogonal transformations, reduced to a band |
| `test_matrix` | `dlatms` | the test matrix: general (`SYM` 'N') or symmetric ('S', 'P'), scaled to `ANORM`, a band of `KL` and `KU` made by Givens rotations or by `dlagge`/`dlagsy` as `dlatms` chooses, stored full ('N'), as a triangle ('U', 'L') or as a band ('B', 'Z') |
| `random_matrix` | `dlatmr`, `dlatm2` | the eigenvalue and singular value programs' matrix of random elements: general ('N') or symmetric ('S'), its diagonal `dlatm1`'s values and the rest of a band of `KL` and `KU` drawn one at a time, a fraction `SPARSE` of them zero, scaled to `ANORM`, stored full ('N') or as a triangle ('U', 'L'); not graded and not pivoted, as no caller asks |
| `eigenvalue_matrix` | `dlatme`, `dlarge` | the general matrix of given eigenvalues: `dlatm1`'s values on the diagonal, with mode 5 pairs of them made 2 by 2 blocks of complex eigenvalues, random elements above it (`UPPER` 'T'), then `X·A·X⁻¹` with `X = U·S·V`, `U` and `V` random orthogonal and `S` diagonal of `dlatm1`'s `DS` (`SIM` 'T'), scaled to `ANORM`; without `EI`'s list of eigenvalue kinds and the reduction to a band, as no caller asks |
| `matrix_kind` | `dlatb4` | each kind's band, condition, scale, mode and distribution for the paths DGE, DGT, DPO, DPT, DSY and DQR |
| `epsilon`, `precision`, `safe_minimum` | `dlamch` 'E', 'P', 'S' | 2^-53, 2^-52 and 2^-1022 at `f64`; 2^-24, 2^-23 and 2^-126 at `f32` |
| `general_norm`, `symmetric_norm` | `dlange`, `dlansy` | the max, 1-, ∞- and Frobenius norms; `dlange`'s are `core/dense`'s own |
| `solution_error`, `condition_ratio` | `dget04`, `dget06` | the solution-error and condition-estimate ratios every family uses |
| `set_matrix` | `dlaset` | a matrix set to one value off its diagonal and another on it |

Every routine is generic over `math.floating` and written once: LAPACK's
s-routines are its d-routines at single precision, so at `f32` the
generator computes in `f32` as `slatms` does and draws single
precision's sequence. A matrix is LAPACK's: column-major storage with a
leading dimension, as `dlatms` writes it; a fixture lays it out by rows
too by copying it into a `dense.matrix` view. The level 1 and 2
operations `dlagge` and `dlagsy` call are written out in the reference
BLAS's order, so the matrices are LAPACK's to the rounding of the
elementary functions.

The module leaves out what its fixtures do not use: `dlatms`'s
packed 'C', 'R' and 'Q' storage, `dlatmr`'s grading (`GRADE` other than
'N', with its `DL`, `DR`, `MODEL` and `MODER`), pivoting (`PIVTNG`
other than 'N', and so `dlatm3`) and banded and packed storage,
`dlatme`'s `EI` and its reduction to a band (`KL` or `KU` below
`n - 1`), and `dlatb4`'s banded GB and PB,
triangular TR, TP and TB, and column-pivoting QK paths (LQ, QL and RQ
have QR's table, and the packed PP and SP have PO's and SY's).

## The generator against LAPACK

`runtime/dense-lapack-generator` checks the module against LAPACK
itself. `oracle/oracle.py` writes a Fortran driver for the cases in
`oracle/cases.py`, compiles it with LAPACK's own `MATGEN`, `dlatb4`,
the `SRC` routines they call and the reference BLAS by gfortran at `-O2
-ffp-contract=off`, runs it at double and single precision and writes the
fixture's `expected.ldn`, every number a hexadecimal literal:

```sh
nix shell --inputs-from . nixpkgs#gfortran --command \
    python3 compiler/tests/lapack/oracle/oracle.py \
        --lapack PATH/lapack-3.12.1 --work "$(mktemp -d)"
```

The fixture compares the uniform random numbers and every seed exactly,
and the normal numbers and the generated values and matrices within 8
units of `dlamch('P')` of each case's largest magnitude: `core/math`'s
`sin`, `cos`, `log`, `exp` and `pow` round differently from glibc's in
the last place, and a chain of band rotations spreads that over the
matrix. `dlatme`'s matrices are held within 32 units: its two random
similarities, on either side of the scaling by `S` and `S⁻¹`, spread a
last-place difference further, and one case needed 16.

The cases take each of `dlatms`'s ways of making a matrix: the
diagonal, `dlagge`, `dlagsy`, and the Givens rotations from the bottom
up and, for increasing values, from the top down, with `ddrvst`'s
symmetric band stored as 'Z' and `dchkbd`'s band past the matrix's
edges. For `dlatmr` and `dlatme` they take every form `dchkst`,
`ddrvst`, `dchkbd`, `dchkhs` and `ddrvev` pass, and the other forms the
module translates.

## The fixtures

| fixture | translates | checks |
|---|---|---|
| `runtime/dense-lapack-lu-f64`, `-f32` | `dchkge.f` | `factor_lu`, `invert_lu`, `solve_lu`, `solve_lu_transposed` and `condition_lu` by `dget01`, `dget03`, `dget02`, `dget04` and `dget06`, over the eleven DGE kinds, and at orders 65, 130, 130 by 70 and 70 by 130 past LU's block of 64 |
| `runtime/dense-lapack-tridiagonal` | `dchkgt.f` | `factor_tridiagonal`, its solves and `condition_tridiagonal` by `dgtt01`, `dgtt02`, `dget04` and `dget06`, over the twelve DGT kinds |
| `runtime/dense-lapack-tridiagonal-definite` | `dchkpt.f` | `factor_tridiagonal_definite`, its solve and condition number by `dptt01`, `dptt02`, `dget04` and `dget06`, over the twelve DPT kinds |
| `runtime/dense-lapack-cholesky-f64`, `-f32` | `dchkpo.f` | `factor_cholesky`, `invert_cholesky`, `solve_cholesky` and `condition_cholesky` by `dpot01`, `dpot03`, `dpot02`, `dget04` and `dget06`, either triangle, over the nine DPO kinds |
| `runtime/dense-lapack-ldl-f64`, `-f32` | `dchksy.f` | `factor_ldl`, `invert_ldl`, `solve_ldl` and `condition_ldl` by `dsyt01`, `dpot03`, `dpot02`, `dget04` and `dget06`, either triangle, over the ten DSY kinds |
| `runtime/dense-lapack-qr-f64`, `-f32` | `dchkqr.f` | `factor_qr`, `form_q`, `multiply_q` and its transpose from either side, and the least-squares solve through them, by `dqrt01`, `dqrt02`, `dqrt03` and `dget02`, over the eight DQR kinds |
| `runtime/dense-lapack-qr-pivoted-f64`, `-f32` | `dchkq3.f` | `factor_qr_pivoted` by `dqrt12`, `dqpt01` and `dqrt11`, over `dchkq3`'s six kinds |
| `runtime/dense-lapack-orthogonal-f64`, `-f32` | `dchktz.f` | `factor_complete_orthogonal` and `multiply_z` by `dqrt12`, `drzt01` and `drzt02` |
| `runtime/dense-lapack-least-squares-f64`, `-f32` | `ddrvls.f`'s DGELS runs | `solve_least_squares`, either orientation, by `dqrt16`, `dqrt17` and `dqrt14`, over `dqrt13`'s matrices at three scales |
| `runtime/dense-lapack-least-squares-rank-f64`, `-f32` | `ddrvls.f`'s DGELSY runs | `solve_least_squares_rank` by `dqrt12`, `dqrt16`, `dqrt17` and `dqrt14`, over `dqrt15`'s rank-deficient matrices at three scales |

Each draws every random number its program draws, in the same order, so
a case's matrix is LAPACK's; the cases a fixture leaves out still draw.
Every header lists its departures. Those every fixture shares: LAPACK's
`NB` becomes a scratch length, no scratch for an `NB` of 1, the blocks
of that width for 3 and 20, and the fastest length beside them (D3457);
the refinement routines and their ratios, `dgerfs`, `dgtrfs`, `dptrfs`,
`dporfs` and `dsyrfs`, are not translated, refinement being left out
of `core/dense`; the error exits are not translated, a mistaken call stopping
the program (D2698); and `INFO`, where `core/dense` fails instead
(D3456), is recovered from the factors where it can be, the first zero
of `U`'s diagonal, and otherwise checked as the failure itself. The
QR checks and `ddrvls`'s generators, `dqrt13`, `dqrt15` and `dlaror`,
are the test-support module `orthogonal/`, with its own NOTICE; its
`dqrt12` finds singular values by a one-sided Jacobi iteration where
LAPACK's reduces to bidiagonal form, `core/dense` having no singular
value decomposition yet. `ddrvls`'s
DGELSS, DGELSD, DGELST and DGETSLS runs draw their data and solve
nothing.

On firmware the fixtures run the orders up to 10 and a stride of the
cases in a run's 20 seconds on the Cortex-M7 and Xtensa lanes, with
every case's data drawn as on a hosted target; the images, 100 to 230
KiB at `size/auto`, are past the 32 KiB of Cortex-M0 and the RV32 lanes,
which record them as image limits.

## The timing

`scripts/lapack_timing.py` builds `timing.ldn` with refine at `--optimize
speed` and `timing.c` against the pinned nixpkgs's OpenBLAS, whose
LAPACK takes 64-bit integers, and runs them interleaved, each pinned to
one core with OpenBLAS on one thread. Both factor the same 1000 by 1000
`f64` matrices, laid out by columns and drawn by the same generator: a
general one for LU, QR, pivoted QR and least squares, a symmetric one
for LDLᵀ and the same raised by 1000 on its diagonal for Cholesky. Each
prints the nanoseconds the factorization alone took and the scaled
residual of a solve through it, `‖A·x - b‖₁ / (‖A‖₁·‖x‖₁·n·ε)`, which
must be under 20 on both sides.

```sh
python3 scripts/lapack_timing.py \
    --refine "compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    --core 15 --output "$(mktemp -d)"
```

Run it inside `nix develop`, alone on its host.

On 29 November 2026, on one core of an AMD EPYC 7302 (Zen 2) under
NixOS, refine at the x86-64-v1 baseline and OpenBLAS 0.3.33, the
median of five runs. The host was not alone: other builds kept its load
average near 40 of its 32 threads, so these figures are noisier than
`compiler/tests/dense/README.md`'s.

| factorization | core/dense | LAPACK | multiple |
|---|---|---|---|
| LU, `getrf` | 0.345 s | 0.058 s | 6.0 |
| Cholesky, `potrf` | 0.223 s | 0.017 s | 13.4 |
| LDLᵀ, `sytrf` | 0.240 s | 0.024 s | 10.0 |
| QR, `geqrf` | 0.764 s | 0.097 s | 7.8 |
| pivoted QR, `geqp3` | 1.407 s | 0.184 s | 7.6 |
| least squares, `gels` | 0.907 s | 0.097 s | 9.3 |

The sweeps that chose the blocks, at a load near 10, measured LU at 8.4
times `dgetrf`, Cholesky at 9.3 to 9.6 times `dpotrf`, LDLᵀ at 8.6 to
8.7 times `dsytrf`, QR at 8.8 times `dgeqrf`, pivoted QR at 9.7 times
`dgeqp3` and least squares at 8.2 times `dgels`: each about the matrix
product's own 8.2, for most of each factorization's time is in
`dense.multiply`'s kernel, 61 per cent for Cholesky and 70 for QR. An
unloaded run of the script is the figure to keep.
