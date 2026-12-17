# numeric/dense against the reference BLAS and OpenBLAS

`numeric/dense`'s evidence is of two kinds: the reference BLAS's own test
programs, translated into runtime fixtures that run on every hosted
target and on the Cortex-M7 and Xtensa emulators, and
the time its `f64` matrix product takes beside OpenBLAS's on one core.

## The translated test programs

The `dense-blas-*` runtime fixtures translate `BLAS/TESTING` of
Reference-LAPACK 3.12.1, whose licence each fixture's NOTICE carries:

| fixture | translates | checks |
|---|---|---|
| `runtime/dense-blas-level-1` | `dblat1.f` and `sblat1.f` | the rotations, norms, sums, `iamax`, `dot`, `axpy`, `copy`, `swap` and `rot` against dblat1's tables, by its own comparison with its scale factor, and `nrm2`'s special values against its threshold |
| `runtime/dense-blas-level-2` | `dblat2.f` with `dblat2.in` | `gemv`, `symv`, `trmv`, `trsv`, `ger`, `syr` and `syr2` by dblat2's test ratio |
| `runtime/dense-blas-level-3` | `dblat3.f` with `dblat3.in` | `gemm`, `symm`, `trmm`, `trsm`, `syrk` and `syr2k` by dblat3's test ratio |

Each keeps its program's data generator, its parameters, its reference
computation and its checks that the operands a routine only reads, and
the triangle it must not touch, are unchanged. A test ratio is the
computed result's error over the error bound a correct routine meets,
`|computed - expected| / (ε · scale)`, which the BLAS's tests hold under
16; each fixture runs every case at `f64` and at `f32`, each with its own
ε, and exits 42 when every ratio is under 16 and every check holds.
They depart from the originals where `numeric/dense` differs from the BLAS,
and each header says how: a negative increment runs at its magnitude
(D2696), an empty dimension is checked against the mathematical result
rather than against an untouched output (D2699), the error exits and the
routines `numeric/dense` leaves out are not translated, and every matrix is
also run laid out by rows.

The factorizations and solvers are checked the same way by LAPACK's own
test programs, which [the LAPACK translations](../lapack/README.md)
describe, with the test-matrix generator they share.

## The timing

`scripts/dense_timing.py` builds `timing.ldn` with refine at `--optimize
speed` and `timing.c` against the pinned nixpkgs's OpenBLAS, and runs them
interleaved, each pinned to one core with OpenBLAS on one thread. Both
multiply the same two 1000 by 1000 `f64` matrices laid out by columns,
whose elements are small integers, so every sum is exact and the
checksums they print agree whatever order the sums take; each prints the
nanoseconds the product alone took on the monotonic clock.

```sh
python3 scripts/dense_timing.py \
    --refine "compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    --core 15 --output "$(mktemp -d)"
```

Run it inside `nix develop`, alone on its host. On Linux it samples the
pinned core and its SMT siblings via `/proc/stat` before and between runs,
refusing when either is busy (pass `--allow-busy` to warn instead, or omit
`--core` to pick an idle allowed core automatically). `--level=x86-64-v3`
(the hosted x86-64 default since D5154) holds 32-byte arrays in YMM
registers (D4560); `--level=x86-64-v1` builds at the baseline.
`--option=library_kernels=false` builds the product with its scalar kernel
(D4980), so one run of each times the kernel on vector arrays against the
scalar one on one machine.

### Wider arm64 kernel (17 December 2026)

The timing script selects this checkout's library with `--library` even
when `--refine` names a compiler built elsewhere. On core 9 of the
Cortex-X925, 19 interleaved runs of the speed builds gave these medians
for the same 1000 by 1000 product.

| kernel | time | multiple of OpenBLAS |
|---|---:|---:|
| four rows by four columns at `69727ac064c0` | 65.2 ms | 2.02 |
| eight rows by four columns | 49.2 ms | 1.52 |
| OpenBLAS | 32.4 ms | 1.00 |

[The kernel trials](../../../docs/decisions/D5177.md) also compare the
packed operands at both widths and explain the choice to keep the
existing shape on x86-64.

### Earlier two-machine measurements (`2026-12-12`, `18f2ee254`)

Measured on `2026-12-12` with a release `refine` of `main` at `18f2ee254`
(using the fused vector kernel, D5177) at `--optimize speed` and each
target's default level (`x86-64-v3` on x86-64), beside OpenBLAS 0.3.33,
each figure the median of seven interleaved runs on one pinned core:

| host and level | `numeric/dense` `multiply` | OpenBLAS `cblas_dgemm` | multiple of OpenBLAS |
|---|---|---|---|
| x86-64, `x86-64-v3` default (rented Hetzner Cloud CCX33, AMD EPYC Milan, Debian 13, Linux 6.12, vCPU 3) | 0.0467 s (42.8 GFLOP/s) | 0.0387 s (51.7 GFLOP/s) | 1.21 |
| arm64 (Cortex-X925 arm64 workstation, Linux container on Ubuntu, Linux 6.17, core 9) | 0.0671 s (29.8 GFLOP/s) | 0.0327 s (61.1 GFLOP/s) | 2.05 |

Across the seven runs, Landin's times spanned 5.3 per cent on the CCX33
(0.0457 to 0.0482 s) and 1.6 per cent on the Cortex-X925 (0.0664 to
0.0674 s); OpenBLAS spanned 6.3 per cent and 3.0 per cent. The checksums
agree on both machines, since the elements are small integers.

These two-machine figures replace the earlier 8 December 2026 table
measured on a shared build host. The `--level=x86-64-v1` baseline (where
`fma_each` falls back to exact SSE2 emulation, D5175) and the pre-fused
D4981 kernel were not re-measured in the `2026-12-12` session; the
7 December two-machine table below records D4981 on the same two machine
types.

### Earlier two-machine progression

On 5 December 2026, on vCPU 3 of a rented Hetzner Cloud CCX33 (AMD EPYC
Milan, Debian 13) doing nothing else, with a release `refine` of `main`
at `994044ea4` at the `x86-64-v1` baseline and OpenBLAS 0.3.33, the
median of five runs, which differed by at most 9 per cent:

| product | time | rate |
|---|---|---|
| `numeric/dense` `multiply` | 0.216 s | 9.3 GFLOP/s |
| OpenBLAS `cblas_dgemm` | 0.038 s | 52 GFLOP/s |

`numeric/dense` took 5.6 times OpenBLAS's time with the scalar SSE2
kernel, where OpenBLAS's kernel did eight flops an instruction with
AVX2's fused multiply-add.

On 6 December 2026, with the kernel's straight-line blocks (D4900): on
vCPU 3 of a rented Hetzner Cloud CCX33 (AMD EPYC Milan) doing nothing
else, a release `refine` with them, and on core 9, a Cortex-X925, of the
arm64 workstation, its load average 1.5, the median of seven runs each,
the same tree's product with and without the blocks:

| host and level | with the blocks | with `assembly_kernels=false` | OpenBLAS |
|---|---|---|---|
| x86-64 baseline | 0.157 s, 4.1 times | 0.195 s, 5.0 times | 0.039 s |
| x86-64 `x86-64-v3` | 0.136 s, 3.5 times | 0.198 s, 5.1 times | 0.039 s |
| arm64 | no block | 0.116 s, 3.6 times | 0.032 s |

The blocks compute each sum exactly as the loop does, so the checksums
agree; NEON's exact block, timed at 0.122 s on the same core, was no
faster than the loop and was left out, and arm64 keeps the loop.

On 7 December 2026, on a rented Hetzner CX23's Intel Xeon (Skylake), two
shared vCPUs, with images a debug `refine` of the same tree built and
twenty-one interleaved rounds, the product took 0.434 s with the blocks
and 0.494 s without at the baseline, and 0.362 s and 0.488 s at
`x86-64-v3`, where the `f32` product took half its time; the AVX block
ends in `vzeroupper` and the `f32` one writes only VEX's 128-bit
registers, so no routine returns with the upper halves dirty, and LU and
the general eigenvalues stayed within 6 per cent either way. The four
builds printed the same results.

On 7 December 2026, with the kernel on vector arrays (D4981): on vCPU 3
of a rented Hetzner Cloud CCX33 (AMD EPYC Milan) doing nothing else, the
tree with the straight-line blocks (D4900), which the kernel replaces,
and the tree with the kernel measured in one session, and on core 9 of
the arm64 workstation, a Cortex-X925, its load average under 1.5, release
compilers and the median of nine runs each:

| host and level | the blocks (D4900) | the vector kernel | `library_kernels=false` | OpenBLAS |
|---|---|---|---|---|
| x86-64 baseline | 0.158 s, 4.1 times | 0.126 s, 3.2 times | 0.204 s | 0.039 s |
| x86-64 `x86-64-v3` | 0.138 s, 3.5 times | 0.063 s, 1.6 times | 0.207 s | 0.039 s |
| arm64 | 0.116 s, the loop | 0.080 s, 2.4 times | 0.117 s | 0.033 s |

Each sum is the scalar kernel's to the bit, so the checksums agree.
Fusing the multiply-adds (D5177) brought x86-64 `x86-64-v3` from 1.6 to
1.21 times OpenBLAS and arm64 from 2.4 to 2.05 times, as the `2026-12-12`
table above shows.
