# numeric/dense against LAPACK's test programs

`numeric/dense`'s factorizations and solvers are checked by LAPACK's own
test programs for the linear-equation and least-squares routines,
`TESTING/LIN` of Reference-LAPACK 3.12.1, and its eigenvalue and
singular value routines by those of `TESTING/EIG`, translated into the
`dense-lapack-*` runtime fixtures as `compiler/tests/dense/README.md`
describes the BLAS's. Each fixture keeps its program's matrices, its
parameters from `dtest.in`, `sep.in`, `svd.in`, `nep.in` or `ded.in`,
its reference computations and its test ratios, which are held under 20
at `f64` and at `f32`, each with its own ε: stricter than `dtest.in`'s
30 and `sep.in`'s and `svd.in`'s 50. The one exception is the
symmetric eigenvalue comparisons at the orders the fixtures add past
`sep.in`'s, held under its 50 (D3643).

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
| `general_norm`, `symmetric_norm` | `dlange`, `dlansy` | the max, 1-, ∞- and Frobenius norms; `dlange`'s are `numeric/dense`'s own |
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
| `runtime/dense-lapack-lu-f64-columns`, `-f64-rows`, `-f32-columns`, `-f32-rows` | `dchkge.f`, one layout each | `factor_lu`, `invert_lu`, `solve_lu`, `solve_lu_transposed` and `condition_lu` by `dget01`, `dget03`, `dget02`, `dget04` and `dget06`, over the eleven DGE kinds, and at orders 65, 130, 130 by 70 and 70 by 130 past LU's block of 64 |
| `runtime/dense-lapack-tridiagonal` | `dchkgt.f` | `factor_tridiagonal`, its solves and `condition_tridiagonal` by `dgtt01`, `dgtt02`, `dget04` and `dget06`, over the twelve DGT kinds |
| `runtime/dense-lapack-tridiagonal-definite` | `dchkpt.f` | `factor_tridiagonal_definite`, its solve and condition number by `dptt01`, `dptt02`, `dget04` and `dget06`, over the twelve DPT kinds |
| `runtime/dense-lapack-cholesky-f64`, `-f32` | `dchkpo.f` | `factor_cholesky`, `invert_cholesky`, `solve_cholesky` and `condition_cholesky` by `dpot01`, `dpot03`, `dpot02`, `dget04` and `dget06`, either triangle, over the nine DPO kinds |
| `runtime/dense-lapack-ldl-f64`, `-f32` | `dchksy.f` | `factor_ldl`, `invert_ldl`, `solve_ldl` and `condition_ldl` by `dsyt01`, `dpot03`, `dpot02`, `dget04` and `dget06`, either triangle, over the ten DSY kinds |
| `runtime/dense-lapack-qr-f64-columns`, `-f64-rows`, `-f32-columns`, `-f32-rows` | `dchkqr.f`, one layout each | `factor_qr`, `form_q`, `multiply_q` and its transpose from either side, and the least-squares solve through them, by `dqrt01`, `dqrt02`, `dqrt03` and `dget02`, over the eight DQR kinds |
| `runtime/dense-lapack-qr-pivoted-f64`, `-f32` | `dchkq3.f` | `factor_qr_pivoted` by `dqrt12`, `dqpt01` and `dqrt11`, over `dchkq3`'s six kinds |
| `runtime/dense-lapack-orthogonal-f64`, `-f32` | `dchktz.f` | `factor_complete_orthogonal` and `multiply_z` by `dqrt12`, `drzt01` and `drzt02` |
| `runtime/dense-lapack-least-squares-f64`, `-f32` | `ddrvls.f`'s DGELS runs | `solve_least_squares`, either orientation, by `dqrt16`, `dqrt17` and `dqrt14`, over `dqrt13`'s matrices at three scales |
| `runtime/dense-lapack-least-squares-rank-f64`, `-f32` | `ddrvls.f`'s DGELSY runs | `solve_least_squares_rank` by `dqrt12`, `dqrt16`, `dqrt17` and `dqrt14`, over `dqrt15`'s rank-deficient matrices at three scales |
| `runtime/dense-lapack-symmetric-f64-columns`, `-f64-rows`, `-f32-columns`, `-f32-rows` | `dchkst.f` | `reduce_tridiagonal` from either triangle, `form_tridiagonal_q`, `tridiagonal_eigen`, `tridiagonal_eigenvalues` and `tridiagonal_eigen_split` by `dsyt21`, `dstt21` and `dstech`'s Sturm counts, over `sep.in`'s 21 types, and at orders 37 and 70 past the blocks |
| `runtime/dense-lapack-symmetric-drivers-f64`, `-f32` | `ddrvst.f`'s DSYEV, DSYEVD, DSTEV and DSTEVD runs | `symmetric_eigen` by the QL iteration and by divide and conquer, `symmetric_eigenvalues` and the tridiagonal routines, by `dsyt21`, `dstt21` and the values' comparisons, at order 37 too |
| `runtime/dense-lapack-bidiagonal-f64`, `-f32`, and `-bidiagonal-panels-f64-columns`, `-f64-rows`, `-f32-columns`, `-f32-rows` | `dchkbd.f` | `reduce_bidiagonal`, `form_bidiagonal_q`, `form_bidiagonal_p` and `bidiagonal_svd` by `dbdt01`, `dbdt02`, `dbdt03` and `dort01`, over `svd.in`'s sizes, its parameter sets split between the two, and a case past the panels |
| `runtime/dense-lapack-singular-f64-columns`, `-f64-rows`, `-f32-columns`, `-f32-rows` | `ddrvbd.f`'s DGESVD runs, one layout each | `singular_value_decomposition`, whole, thin, one-sided and values alone, at four scratch lengths, by `dbdt01`, `dort01` and `dort03` |
| `runtime/dense-lapack-schur-f64-columns`, `-f64-rows`, `-f32-columns`, `-f32-rows` | `dchkhs.f` | `reduce_hessenberg`, `form_hessenberg_q`, `multiply_hessenberg_q`, `schur`, `schur_eigenvalues`, `hessenberg_eigenvalues`, `schur_eigenvectors` and `eigenvectors_from_schur` by `dhst01`, `dget10` and `dget22`, over `nep.in`'s 21 kinds, and at orders 37 and 80 past the panels and into the multishift QR |
| `runtime/dense-lapack-general-eigen-f64-columns`, `-f64-rows`, `-f32-columns`, `-f32-rows` | `ddrvev.f` | `eigenvalues`, `eigen` and `eigen_both` by `dget22` and its normalization, with `ded.in`'s DEV sizes and seed |
| `runtime/dense-lapack-schur-driver-f64`, `-f32` | `ddrves.f` unsorted | `schur_decomposition` by `dhst01`, `T`'s form and its eigenvalues |
| `runtime/dense-lapack-balance` | `dchkbl.f`, `dchkbk.f` and their single-precision twins | `balance` and `undo_balance` against `dbal.in`'s and `dbak.in`'s results |

`runtime/dense-pseudo-inverse-f64` and `-f32`, which have no LAPACK
counterpart, hold `pseudo_inverse` to the four Moore-Penrose conditions
and `rank` to every rank of matrices made with known singular values.
The eigenvalue programs' checks are three more test-support modules
beside `orthogonal/`, each with LAPACK's NOTICE: `symmetric/` (`dsyt21`,
`dstt21`, `dstt22` and `dstech`), `singular/` (`dbdt01` to `dbdt03`,
`dort01` and `dort03`) and `nonsymmetric/` (`dhst01`, `dget10`, `dget22`
and `dlafts`'s reading of a ratio). The seed runs on from each program
to the next, as `dchkee`'s does, so each fixture draws the matrices of
the programs before it in its input file.

Each draws every random number its program draws, in the same order, so
a case's matrix is LAPACK's; the cases a fixture leaves out still draw.
Every header lists its departures. Those every fixture shares: LAPACK's
`NB` becomes a scratch length, no scratch for an `NB` of 1, the blocks
of that width for 3 and 20, and the fastest length beside them (D3457);
the routines left out of `numeric/dense` are not translated, though the
cases that run them still draw: refinement, `dgerfs`, `dgtrfs`, `dptrfs`,
`dporfs` and `dsyrfs` with their ratios, and in the eigenvalue
programs `stebz`, `stein`, `stemr`, `pteqr`, packed storage, `hsein`,
`bdsdc`, `bdsvdx` and every driver but DSYEV, DSYEVD, DSTEV, DSTEVD,
DGESVD, DGEEV and DGEES unsorted; the error exits are not translated, a
mistaken call stopping the program (D2698); and `INFO`, where `numeric/dense` fails instead
(D3456), is recovered from the factors where it can be, the first zero
of `U`'s diagonal, and otherwise checked as the failure itself. The
QR checks and `ddrvls`'s generators, `dqrt13`, `dqrt15` and `dlaror`,
are the test-support module `orthogonal/`, with its own NOTICE; its
`dqrt12` finds singular values by `dense.singular_values`, as LAPACK's
by its bidiagonal reduction and QR. `ddrvls`'s
DGELSS, DGELSD, DGELST and DGETSLS runs draw their data and solve
nothing.

On firmware the fixtures run the orders up to 10 and a stride of the
cases in a run's 20 seconds on the Cortex-M7 and Xtensa lanes, with
every case's data drawn as on a hosted target; the images, 100 to 230
KiB at `size/auto`, are past the 32 KiB of Cortex-M0 and the RV32 lanes,
which record them as image limits.

## The timing

`scripts/lapack_timing.py` builds two pairs of programs, `timing.ldn`
and `eigen_timing.ldn` with refine at `--optimize speed`, and
`timing.c` and `eigen_timing.c` against the pinned nixpkgs's OpenBLAS,
whose LAPACK takes 64-bit integers, and runs them interleaved, each
pinned to one core with OpenBLAS on one thread. Each pair works on the
same 1000 by 1000 `f64` matrices, laid out by columns and drawn by the
same generator: a general one for LU, QR, pivoted QR, least squares,
the singular value decomposition and the general eigenproblem, a
symmetric one for LDLᵀ and the symmetric eigenproblem, and the same
raised by 1000 on its diagonal for Cholesky. Each prints the nanoseconds
the routine alone took and a ratio that says its answer is right, which
must be under 20 on both sides: for a factorization the scaled residual
of a solve through it, `‖A·x - b‖₁ / (‖A‖₁·‖x‖₁·n·ε)`; for eigenvalues
or singular values alone their sum, or the sum of their squares,
against the trace or the squared Frobenius norm; and with vectors the
residual `‖A·Z - Z·Λ‖₁` or `‖A - U·Σ·Vᵀ‖₁` over `n·ε·‖A‖₁`.

```sh
python3 scripts/lapack_timing.py \
    --refine "compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    --core 12 --output "$(mktemp -d)"
```

Run it inside `nix develop`, alone on its host, on a core no other job
holds: a core another job keeps busy doubles both sides' times. On Linux
the script samples the pinned core and its SMT siblings via `/proc/stat`
before and between runs, refusing when either is busy (pass `--allow-busy`
to warn instead, or omit `--core` to pick an idle allowed core
automatically).

On 30 November 2026, on one idle core of an AMD EPYC 7302 (Zen 2) under
NixOS, its load average near 3 of its 32 threads, refine at the
x86-64-v1 baseline and OpenBLAS 0.3.33, the median of five runs:

| routine | numeric/dense | LAPACK | multiple |
|---|---|---|---|
| LU, `getrf` | 0.178 s | 0.021 s | 8.5 |
| Cholesky, `potrf` | 0.106 s | 0.010 s | 10.7 |
| LDLᵀ, `sytrf` | 0.123 s | 0.014 s | 8.6 |
| QR, `geqrf` | 0.373 s | 0.041 s | 9.0 |
| pivoted QR, `geqp3` | 0.664 s | 0.065 s | 10.2 |
| least squares, `gels` | 0.405 s | 0.049 s | 8.2 |
| symmetric eigenvalues, `syev` | 0.652 s | 0.088 s | 7.4 |
| symmetric eigenvectors, `syevd` | 1.509 s | 0.194 s | 7.8 |
| singular values, `gesvd` | 1.750 s | 0.155 s | 11.3 |
| singular vectors, `gesvd` | 7.689 s | 2.047 s | 3.8 |
| general eigenvalues, `geev` | 3.642 s | 0.577 s | 6.3 |
| general eigenvectors, `geev` | 6.884 s | 0.855 s | 8.0 |

The factorizations take about the matrix product's own 8.2 times
`compiler/tests/dense/README.md`'s, for most of their time is in
`dense.multiply`'s kernel, 61 per cent for Cholesky and 70 for QR. The
reductions to tridiagonal, bidiagonal and Hessenberg form do half their
work in matrix-vector products, `dense.multiply_symmetric_vector` and
`dense.multiply_vector`, which are not packed, and that half is where
the eigenvalue and singular value drivers lose most: 63 per cent of the
tridiagonal reduction's time is its `symv`. The singular vectors are
closest, for `gesvd`'s bidiagonal QR spends its time applying rotations,
as numeric/dense's does; the symmetric eigenvectors come by divide and
conquer, three times as fast as the QL iteration's 4.4 seconds; and the
general eigenproblem takes the multishift QR with aggressive early
deflation.

On 6 December 2026 the same programs were timed again on one core of a
rented AMD EPYC Milan (Zen 3) under Debian 13, the machine idle but for
them, numeric/dense before and after its second level's loops ran
unchecked (D4920) and OpenBLAS beside them, built as the script builds
them and run interleaved, the median of five runs:

| routine | before | after | LAPACK | multiple after |
|---|---|---|---|---|
| LU, `getrf` | 0.088 s | 0.086 s | 0.017 s | 5.1 |
| Cholesky, `potrf` | 0.045 s | 0.043 s | 0.008 s | 5.6 |
| LDLᵀ, `sytrf` | 0.053 s | 0.051 s | 0.011 s | 4.8 |
| QR, `geqrf` | 0.186 s | 0.170 s | 0.032 s | 5.3 |
| pivoted QR, `geqp3` | 0.341 s | 0.201 s | 0.054 s | 3.7 |
| least squares, `gels` | 0.201 s | 0.180 s | 0.038 s | 4.7 |
| symmetric eigenvalues, `syev` | 0.331 s | 0.233 s | 0.069 s | 3.4 |
| symmetric eigenvectors, `syevd` | 0.773 s | 0.645 s | 0.147 s | 4.4 |
| singular values, `gesvd` | 0.652 s | 0.507 s | 0.122 s | 4.2 |
| singular vectors, `gesvd` | 3.738 s | 3.578 s | 1.672 s | 2.1 |
| general eigenvalues, `geev` | 1.593 s | 1.454 s | 0.407 s | 3.6 |
| general eigenvectors, `geev` | 2.886 s | 2.757 s | 0.634 s | 4.4 |

The routines that work through the matrix-vector products gain most:
the symmetric eigenvalues 30 per cent, their tridiagonal reduction's
`symv` and `gemv` being half their time, the singular values 22, and
pivoted QR 41, whose panel, as `laqps`'s, forms each reflector's
products with the panel and its updated row through
`dense.multiply_vector`. Cholesky and LDLᵀ gain the update of their
diagonal blocks. What is left of those loops is the backend's: their
steps and storage are reloaded from the frame each step.
