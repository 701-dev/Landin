# numeric/sparse against the SuiteSparse Matrix Collection

The iterative solver fixtures exercise matrices of the SuiteSparse Matrix
Collection on every hosted target and a subset on Cortex-M7 and Xtensa.
Cortex-M0 runs a small Poisson problem. The direct solver fixture runs
on hosted targets.

## Direct solves

`runtime/sparse-direct` forms b = A·1, factors A in natural order and
solves with L and Lᵀ at `f64`. The table compares ‖b − A·x‖₂ / ‖b‖₂ on
Linux x86-64 with SuiteSparse 5.13.0 CXSparse (`cs_di_cholsol`, order 0).
Both programs sum each row in increasing column order. The last column
bounds the Landin residual on every hosted target.

| HB matrix | n | Upper slots | L slots | Fill | Scratch bytes | Landin | CXSparse | Bound |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bcsstk01 | 48 | 224 | 877 | 653 | 1920 | 3.326e-16 | 3.303e-16 | 1e-15 |
| nos4 | 100 | 347 | 805 | 458 | 4000 | 1.102e-15 | 1.032e-15 | 3e-15 |
| bcsstk05 | 153 | 1288 | 2592 | 1304 | 6120 | 2.819e-15 | 2.816e-15 | 6e-15 |

Scratch counts four `usize` arrays and one `f64` array of length n with
64-bit indices. L separately takes n + 1 starts and one index and value
per slot. Run `python3 compiler/tests/sparse/direct.py /path/to/libcxsparse.so`
to repeat the reference solves from the pinned modules. It counts fill
independently by connecting each eliminated vertex's later neighbours.
The fixture checks the counts with exactly sized slices and tests a
rectangular product with cancellation and zero and negative pivots.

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

Run it inside `nix develop`, alone on its host. The iteration counts
and residuals below come from the x86-64-v1 run of 30 November 2026.
Use the command above to measure the cost on your own machine.

| matrix | solver | preconditioner | iterations | layout | residual |
|---|---|---|---:|---|---:|
| bcsstk01 | CG | none | 131 | rows | 2.1e-09 |
| bcsstk01 | CG | Jacobi | 47 | rows | 2.7e-09 |
| bcsstk01 | CG | Gauss–Seidel | 25 | rows | 4.4e-09 |
| bcsstk01 | CG | IC(0) | 16 | rows | 5.3e-09 |
| nos4 | CG | none | 84 | rows | 4.4e-09 |
| nos4 | CG | Jacobi | 77 | rows | 8.0e-09 |
| nos4 | CG | Gauss–Seidel | 32 | rows | 5.0e-09 |
| nos4 | CG | IC(0) | 23 | rows | 3.3e-09 |
| bcsstk05 | CG | none | 283 | rows | 7.6e-09 |
| bcsstk05 | CG | Jacobi | 134 | rows | 6.7e-09 |
| bcsstk05 | CG | Gauss–Seidel | 54 | rows | 5.5e-09 |
| bcsstk05 | CG | IC(0) | 37 | rows | 4.6e-09 |
| 494_bus | CG | none | 1149 | rows | 9.5e-09 |
| 494_bus | CG | Jacobi | 393 | rows | 6.0e-09 |
| 494_bus | CG | Gauss–Seidel | 191 | rows | 2.1e-09 |
| 494_bus | CG | IC(0) | 84 | rows | 7.3e-09 |
| nos6 | CG | none | 666 | columns | 7.0e-09 |
| nos6 | CG | Jacobi | 84 | columns | 9.6e-09 |
| nos6 | CG | Gauss–Seidel | 34 | columns | 5.4e-09 |
| nos6 | CG | IC(0) | 25 | columns | 3.6e-09 |
| gr_30_30 | CG | none | 41 | columns | 7.1e-09 |
| gr_30_30 | CG | Jacobi | 41 | columns | 7.1e-09 |
| gr_30_30 | CG | Gauss–Seidel | 29 | columns | 7.6e-09 |
| gr_30_30 | CG | IC(0) | 22 | columns | 6.7e-09 |

| matrix | solver | preconditioner | iterations | layout | residual |
|---|---|---|---:|---|---:|
| saylr1 | biCGstab | none | not in 10000 | rows | 2.8e-04 |
| saylr1 | biCGstab | Jacobi | 1356 | rows | 4.1e-09 |
| saylr1 | biCGstab | Gauss–Seidel | 375 | rows | 8.6e-09 |
| saylr1 | biCGstab | ILU(0) | 14 | rows | 2.0e-09 |
| saylr1 | GMRES(30) | none | not in 10000 | rows | 3.4e-03 |
| saylr1 | GMRES(30) | Jacobi | not in 10000 | rows | 2.9e-05 |
| saylr1 | GMRES(30) | Gauss–Seidel | 3269 | rows | 1.0e-08 |
| saylr1 | GMRES(30) | ILU(0) | 18 | rows | 7.6e-09 |
| pde900 | biCGstab | none | 79 | rows | 4.4e-09 |
| pde900 | biCGstab | Jacobi | 77 | rows | 5.0e-09 |
| pde900 | biCGstab | Gauss–Seidel | 24 | rows | 3.1e-09 |
| pde900 | biCGstab | ILU(0) | 20 | rows | 6.8e-09 |
| pde900 | GMRES(30) | none | 331 | rows | 9.2e-09 |
| pde900 | GMRES(30) | Jacobi | 284 | rows | 9.7e-09 |
| pde900 | GMRES(30) | Gauss–Seidel | 44 | rows | 9.4e-09 |
| pde900 | GMRES(30) | ILU(0) | 31 | rows | 7.9e-09 |
| sherman4 | biCGstab | none | 100 | rows | 9.3e-09 |
| sherman4 | biCGstab | Jacobi | 70 | rows | 2.5e-09 |
| sherman4 | biCGstab | Gauss–Seidel | 29 | rows | 4.8e-09 |
| sherman4 | biCGstab | ILU(0) | 25 | rows | 9.8e-09 |
| sherman4 | GMRES(30) | none | 540 | rows | 9.7e-09 |
| sherman4 | GMRES(30) | Jacobi | 342 | rows | 9.5e-09 |
| sherman4 | GMRES(30) | Gauss–Seidel | 52 | rows | 6.3e-09 |
| sherman4 | GMRES(30) | ILU(0) | 33 | rows | 8.5e-09 |
| cdde1 | biCGstab | none | 95 | columns | 5.3e-09 |
| cdde1 | biCGstab | Jacobi | 95 | columns | 9.0e-09 |
| cdde1 | biCGstab | Gauss–Seidel | 36 | columns | 6.8e-09 |
| cdde1 | biCGstab | ILU(0) | 30 | columns | 7.9e-09 |
| cdde1 | GMRES(30) | none | 775 | columns | 9.8e-09 |
| cdde1 | GMRES(30) | Jacobi | 775 | columns | 9.8e-09 |
| cdde1 | GMRES(30) | Gauss–Seidel | 65 | columns | 9.5e-09 |
| cdde1 | GMRES(30) | ILU(0) | 56 | columns | 6.6e-09 |
| orsirr_1 | biCGstab | none | 1451 | columns | 9.7e-09 |
| orsirr_1 | biCGstab | Jacobi | 465 | columns | 9.0e-09 |
| orsirr_1 | biCGstab | Gauss–Seidel | 136 | columns | 7.3e-09 |
| orsirr_1 | biCGstab | ILU(0) | 31 | columns | 9.6e-09 |
| orsirr_1 | GMRES(30) | none | 3837 | columns | 1.0e-08 |
| orsirr_1 | GMRES(30) | Jacobi | 442 | columns | 9.7e-09 |
| orsirr_1 | GMRES(30) | Gauss–Seidel | 176 | columns | 9.5e-09 |
| orsirr_1 | GMRES(30) | ILU(0) | 56 | columns | 8.0e-09 |

A sweep by columns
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
