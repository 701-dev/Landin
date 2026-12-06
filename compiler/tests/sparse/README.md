# numeric/sparse against the SuiteSparse Matrix Collection

`numeric/sparse`'s evidence is of three kinds: its iterative solvers on
matrices of the SuiteSparse Matrix Collection, on every hosted target and
on the Cortex-M7 and Xtensa emulators; a small Poisson problem on
Cortex-M0; and the iterations and times each case takes, which the
fixtures hold their bounds to.

## The matrices

`scripts/sparse_matrices.py` names eleven matrices of the collection by
the URL of the Matrix Market archive it serves and that archive's SHA-256,
fetches each into `$LANDIN_INPUTS/suitesparse` or
`~/.cache/landin/inputs/suitesparse`, refuses one whose bytes differ, and
writes its triplets as a test-support module,
`collection/GROUP_NAME/matrix.ldn`: the order, whether the file gives only
a symmetric matrix's lower triangle, and the triplets' rows, columns and
values in the file's order, counted from 0. Only the notation changes,
which the collection's CC BY 4.0 licence allows with the notice and
citations in `collection/NOTICE`.

```sh
python3 scripts/sparse_matrices.py --fetch      # fetch, verify and write
python3 scripts/sparse_matrices.py --check      # the modules are what the cache writes
```

| matrix | order | stored | kind |
|---|---:|---:|---|
| HB/bcsstk01 | 48 | 400 | structural stiffness, symmetric positive definite |
| HB/nos4 | 100 | 594 | finite element beam, symmetric positive definite |
| HB/bcsstk05 | 153 | 2,423 | structural stiffness, symmetric positive definite |
| HB/494_bus | 494 | 1,666 | power network admittance, symmetric positive definite |
| HB/nos6 | 675 | 3,255 | Poisson's equation in an L-shaped region, symmetric positive definite |
| HB/gr_30_30 | 900 | 7,744 | nine-point grid Laplacian, symmetric positive definite |
| HB/saylr1 | 238 | 1,128 | oil reservoir simulation, nonsymmetric |
| Bai/pde900 | 900 | 4,380 | five-point convection–diffusion, nonsymmetric |
| HB/sherman4 | 1,104 | 3,786 | oil reservoir simulation, nonsymmetric |
| Bai/cdde1 | 961 | 4,681 | convection–diffusion, nonsymmetric |
| HB/orsirr_1 | 1,030 | 6,858 | oil reservoir simulation, nonsymmetric |

## The cases

`cases/` is the test-support module the fixtures and the timing program
share. A case builds a module's matrix from its triplets, mirroring a
symmetric one's lower triangle, by rows or by columns, makes one
preconditioner of it, sets `b` to `A·1` and `x` to 0, and solves by one
solver to a true relative residual `‖b − A·x‖₂ / ‖b‖₂` of at most 10⁻⁸;
GMRES restarts every 30 iterations.

| fixture | matrices | solvers and preconditioners |
|---|---|---|
| `runtime/sparse-collection-symmetric` | bcsstk01, nos4, bcsstk05 and 494_bus by rows, nos6 and gr_30_30 by columns | conjugate gradients with none, Jacobi, symmetric Gauss–Seidel and IC(0): 24 cases |
| `runtime/sparse-collection-general-saylr1-pde900-sherman4`, `-cdde1`, `-orsirr-1` | saylr1, pde900 and sherman4 by rows, cdde1 and orsirr_1 by columns, one program each for cdde1 and orsirr_1 | BiCGSTAB and GMRES(30) with none, Jacobi, symmetric Gauss–Seidel and ILU(0): 36 cases |

A case passes when it converges in no more iterations than a tenth and
two over the count recorded below, so a change that slows a solver is
seen while one that moves the last bit of a sum is not. Left out are the
cases that do not converge in ten thousand iterations, saylr1 with no
preconditioner and GMRES(30) on it with Jacobi's, and two whose counts
swing by thousands with the rounding of GMRES's restarts: GMRES on saylr1
with Gauss–Seidel's and on orsirr_1 with none. Firmware runs bcsstk01's
and nos4's cases and saylr1's, which its 20 seconds hold; on the
Cortex-M7 lane, with 4 MiB of memory, they execute at every profile, and
on Cortex-M0 and the RV32 lanes the matrices are past 32 KiB, which their
corpus rows record.

## The iterations and times

`scripts/sparse_timing.py` builds `timing.ldn` at `--optimize speed`, which
runs every case of the two fixtures and the ones they leave out, and
prints each case's iterations, true residual and the nanoseconds making
its preconditioner and solving took on the monotonic clock. It runs the
program five times on one pinned core, requires the iterations and
residuals of every run to agree, and reports each case's median times:

```sh
python3 scripts/sparse_timing.py \
    --refine "compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    --core 15 --output "$(mktemp -d)"
```

Run it inside `nix develop`, alone on its host. On 30 November 2026, on
one core of an AMD EPYC 7302 (Zen 2) under NixOS at a load near 7, with
refine at the x86-64-v1 baseline, the median of five runs:

| matrix | solver | preconditioner | iterations | layout | residual | preconditioner ms | solve ms |
|---|---|---|---:|---|---:|---:|---:|
| bcsstk01 | CG | none | 131 | rows | 2.1e-09 | 0.000 | 0.27 |
| bcsstk01 | CG | Jacobi | 47 | rows | 2.7e-09 | 0.005 | 0.09 |
| bcsstk01 | CG | Gauss–Seidel | 25 | rows | 4.4e-09 | 0.005 | 0.11 |
| bcsstk01 | CG | IC(0) | 16 | rows | 5.3e-09 | 0.019 | 0.16 |
| nos4 | CG | none | 84 | rows | 4.4e-09 | 0.000 | 0.28 |
| nos4 | CG | Jacobi | 77 | rows | 8.0e-09 | 0.009 | 0.26 |
| nos4 | CG | Gauss–Seidel | 32 | rows | 5.0e-09 | 0.009 | 0.22 |
| nos4 | CG | IC(0) | 23 | rows | 3.3e-09 | 0.014 | 0.45 |
| bcsstk05 | CG | none | 283 | rows | 7.6e-09 | 0.000 | 2.08 |
| bcsstk05 | CG | Jacobi | 134 | rows | 6.7e-09 | 0.015 | 1.00 |
| bcsstk05 | CG | Gauss–Seidel | 54 | rows | 5.5e-09 | 0.014 | 0.98 |
| bcsstk05 | CG | IC(0) | 37 | rows | 4.6e-09 | 0.098 | 1.38 |
| 494_bus | CG | none | 1149 | rows | 9.5e-09 | 0.000 | 15.15 |
| 494_bus | CG | Jacobi | 393 | rows | 6.0e-09 | 0.049 | 5.25 |
| 494_bus | CG | Gauss–Seidel | 191 | rows | 2.1e-09 | 0.045 | 5.82 |
| 494_bus | CG | IC(0) | 84 | rows | 7.3e-09 | 0.040 | 7.49 |
| nos6 | CG | none | 666 | columns | 7.0e-09 | 0.000 | 14.22 |
| nos6 | CG | Jacobi | 84 | columns | 9.6e-09 | 0.059 | 1.86 |
| nos6 | CG | Gauss–Seidel | 34 | columns | 5.4e-09 | 0.059 | 7.05 |
| nos6 | CG | IC(0) | 25 | columns | 3.6e-09 | 0.064 | 3.12 |
| gr_30_30 | CG | none | 41 | columns | 7.1e-09 | 0.000 | 1.58 |
| gr_30_30 | CG | Jacobi | 41 | columns | 7.1e-09 | 0.078 | 1.59 |
| gr_30_30 | CG | Gauss–Seidel | 29 | columns | 7.6e-09 | 0.078 | 8.70 |
| gr_30_30 | CG | IC(0) | 22 | columns | 6.7e-09 | 0.187 | 4.10 |

| matrix | solver | preconditioner | iterations | layout | residual | preconditioner ms | solve ms |
|---|---|---|---:|---|---:|---:|---:|
| saylr1 | biCGstab | none | not in 10000 | rows | 2.8e-04 | 0.000 | 137.78 |
| saylr1 | biCGstab | Jacobi | 1356 | rows | 4.1e-09 | 0.014 | 18.76 |
| saylr1 | biCGstab | Gauss–Seidel | 375 | rows | 8.6e-09 | 0.014 | 11.09 |
| saylr1 | biCGstab | ILU(0) | 14 | rows | 2.0e-09 | 0.039 | 0.41 |
| saylr1 | GMRES(30) | none | not in 10000 | rows | 3.4e-03 | 0.000 | 182.61 |
| saylr1 | GMRES(30) | Jacobi | not in 10000 | rows | 2.9e-05 | 0.014 | 183.44 |
| saylr1 | GMRES(30) | Gauss–Seidel | 3269 | rows | 1.0e-08 | 0.015 | 86.20 |
| saylr1 | GMRES(30) | ILU(0) | 18 | rows | 7.6e-09 | 0.039 | 0.39 |
| pde900 | biCGstab | none | 79 | rows | 4.4e-09 | 0.000 | 4.05 |
| pde900 | biCGstab | Jacobi | 77 | rows | 5.0e-09 | 0.052 | 4.01 |
| pde900 | biCGstab | Gauss–Seidel | 24 | rows | 3.1e-09 | 0.052 | 2.67 |
| pde900 | biCGstab | ILU(0) | 20 | rows | 6.8e-09 | 0.149 | 2.16 |
| pde900 | GMRES(30) | none | 331 | rows | 9.2e-09 | 0.000 | 22.17 |
| pde900 | GMRES(30) | Jacobi | 284 | rows | 9.7e-09 | 0.052 | 18.88 |
| pde900 | GMRES(30) | Gauss–Seidel | 44 | rows | 9.4e-09 | 0.053 | 4.05 |
| pde900 | GMRES(30) | ILU(0) | 31 | rows | 7.9e-09 | 0.145 | 3.03 |
| sherman4 | biCGstab | none | 100 | rows | 9.3e-09 | 0.000 | 5.75 |
| sherman4 | biCGstab | Jacobi | 70 | rows | 2.5e-09 | 0.066 | 4.11 |
| sherman4 | biCGstab | Gauss–Seidel | 29 | rows | 4.8e-09 | 0.066 | 3.33 |
| sherman4 | biCGstab | ILU(0) | 25 | rows | 9.8e-09 | 0.143 | 2.77 |
| sherman4 | GMRES(30) | none | 540 | rows | 9.7e-09 | 0.000 | 42.82 |
| sherman4 | GMRES(30) | Jacobi | 342 | rows | 9.5e-09 | 0.066 | 26.91 |
| sherman4 | GMRES(30) | Gauss–Seidel | 52 | rows | 6.3e-09 | 0.066 | 5.40 |
| sherman4 | GMRES(30) | ILU(0) | 33 | rows | 8.5e-09 | 0.141 | 3.48 |
| cdde1 | biCGstab | none | 95 | columns | 5.3e-09 | 0.000 | 5.65 |
| cdde1 | biCGstab | Jacobi | 95 | columns | 9.0e-09 | 0.055 | 5.77 |
| cdde1 | biCGstab | Gauss–Seidel | 36 | columns | 6.8e-09 | 0.055 | 15.32 |
| cdde1 | biCGstab | ILU(0) | 30 | columns | 7.9e-09 | 0.154 | 7.70 |
| cdde1 | GMRES(30) | none | 775 | columns | 9.8e-09 | 0.000 | 57.02 |
| cdde1 | GMRES(30) | Jacobi | 775 | columns | 9.8e-09 | 0.055 | 57.57 |
| cdde1 | GMRES(30) | Gauss–Seidel | 65 | columns | 9.5e-09 | 0.055 | 22.51 |
| cdde1 | GMRES(30) | ILU(0) | 56 | columns | 6.6e-09 | 0.154 | 12.16 |
| orsirr_1 | biCGstab | none | 1451 | columns | 9.7e-09 | 0.000 | 103.88 |
| orsirr_1 | biCGstab | Jacobi | 465 | columns | 9.0e-09 | 0.064 | 33.80 |
| orsirr_1 | biCGstab | Gauss–Seidel | 136 | columns | 7.3e-09 | 0.062 | 67.24 |
| orsirr_1 | biCGstab | ILU(0) | 31 | columns | 9.6e-09 | 0.273 | 9.70 |
| orsirr_1 | GMRES(30) | none | 3837 | columns | 1.0e-08 | 0.000 | 319.28 |
| orsirr_1 | GMRES(30) | Jacobi | 442 | columns | 9.7e-09 | 0.064 | 36.83 |
| orsirr_1 | GMRES(30) | Gauss–Seidel | 176 | columns | 9.5e-09 | 0.062 | 68.53 |
| orsirr_1 | GMRES(30) | ILU(0) | 56 | columns | 8.0e-09 | 0.270 | 13.97 |

Symmetric Gauss–Seidel's sweeps over a matrix laid out by columns take
three to four times as long as over the same matrix by rows: gr_30_30's
29 iterations take 6.5 to 9.5 ms by columns against 2.2 to 2.5 by rows in
three runs of a program that builds it both ways. A sweep by columns
subtracts each element's product from an element of `x` in memory where
one by rows sums a row's products, and finds each column's diagonal by a
binary search first. IC(0) applies `L` by rows and `Lᵀ` by columns
whatever the matrix's layout, and ILU(0) of a matrix by columns applies
both of its factors by columns, which is why the cases by columns take
longer a solve with them too.

## Cortex-M0

`runtime/sparse-poisson-cg`, `-bicgstab` and `-gmres` solve `−Δu = 1` on
the unit square, the five-point Laplacian on an 8 by 8 grid of interior
points, 64 rows and 288 stored elements, at f32 in software where there
is no float unit, each solver unpreconditioned and with Jacobi,
symmetric Gauss–Seidel and IC(0) for conjugate gradients or ILU(0) for
the others, to a relative residual of 10⁻⁵. A fixture each keeps each
solver's image within Cortex-M0's 32 KiB at `size` and `speed`; at
`none` each is past it, which the corpus records.

Each fixture's hash is the host's, so Cortex-M0 takes the same
iterations to the same solutions, bit for bit. `scripts/measure.py
count` counts the instructions each program executes from `main`,
assembling the matrix and solving four times, under the Cortex-M0 lane's
QEMU, with the image sizes that build reports:

```sh
python3 scripts/measure.py count --target cortex-m0 --level armv6-m \
    --fixture runtime/sparse-poisson-cg --fixture runtime/sparse-poisson-bicgstab \
    --fixture runtime/sparse-poisson-gmres --optimize size \
    --refine "compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" --output "$(mktemp -d)"
```

| fixture | iterations: none, Jacobi, Gauss–Seidel, IC(0) or ILU(0) | flash at `size/auto` | instructions at `size/auto` | at `speed/auto` |
|---|---|---:|---:|---:|
| `runtime/sparse-poisson-cg` | 10, 10, 9, 8 | 23,520 | 14,075,683 | 13,917,559 |
| `runtime/sparse-poisson-bicgstab` | 8, 8, 5, 4 | 24,796 | 16,236,659 | 16,050,805 |
| `runtime/sparse-poisson-gmres` | 13, 13, 9, 8 | 26,384 | 19,834,567 | 19,613,338 |

Jacobi's preconditioner is the identity scaled here, every diagonal
element being 4, so it takes the unpreconditioned iterations. A Poisson
problem small enough for 12 KiB of RAM converges in a few iterations
whatever the preconditioner; the iterations that tell the
preconditioners apart are the collection's, above.
