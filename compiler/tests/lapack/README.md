# core/dense against LAPACK's test programs

`core/dense`'s factorizations and solvers are checked by LAPACK's own
test programs for the linear-equation and least-squares routines,
`TESTING/LIN` of Reference-LAPACK 3.12.1, translated into the
`dense-lapack-*` runtime fixtures as `compiler/tests/dense/README.md`
describes the BLAS's. Each fixture keeps its program's matrices, its
parameters from `dtest.in`, its reference computations and its test
ratios, which are held under LAPACK's threshold of 20 at `f64` and at
`f32`, each with its own ε.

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

The module leaves out what the linear-equation fixtures do not use: `dlatms`'s
packed 'C', 'R' and 'Q' storage, and `dlatb4`'s banded GB and PB,
triangular TR, TP and TB, and column-pivoting QK paths (LQ, QL and RQ
have QR's table, and the packed PP and SP have PO's and SY's).

## The generator against LAPACK

`runtime/dense-lapack-generator` checks the module against LAPACK
itself. `oracle/oracle.py` writes a Fortran driver for the cases in
`oracle/cases.py`, compiles it with LAPACK's own `MATGEN`, `dlatb4`,
`dlaruv`, `dlarnv` and the reference BLAS by gfortran at `-O2
-ffp-contract=off`, runs it at double and single precision and writes the
fixture's `expected.ldn`, every number a hexadecimal literal:

```sh
nix shell --inputs-from . nixpkgs#gfortran --command \
    python3 compiler/tests/lapack/oracle/oracle.py \
        --lapack PATH/lapack-3.12.1 --work "$(mktemp -d)"
```

The fixture compares the uniform random numbers and every seed exactly,
and the normal numbers and `dlatms`'s values and matrices within 8 units
of `dlamch('P')` of each case's largest magnitude: `core/math`'s `sin`,
`cos`, `log`, `exp` and `pow` round differently from glibc's in the last
place, and a chain of band rotations spreads that over the matrix. The
cases take each of `dlatms`'s ways of making a matrix: the diagonal,
`dlagge`, `dlagsy`, and the Givens rotations from the bottom up and,
for increasing values, from the top down.
