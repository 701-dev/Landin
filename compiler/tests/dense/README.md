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
builds `timing.ldn` at that level, where refine holds 32-byte arrays in
YMM registers (D4560); without it refine builds at its baseline.
`--option=library_kernels=false` builds the product with its scalar
kernel (D4980), so one run of each times the kernel on vector arrays
against the scalar one on one machine.

On 5 December 2026, on vCPU 3 of a rented Hetzner CCX33 (AMD EPYC
Milan, Debian 13) doing nothing else, with a release refine of `main` at
`994044ea4` at the x86-64-v1 baseline and OpenBLAS 0.3.33, the median of
five runs, which differed by at most 9 per cent:

| product | time | rate |
|---|---|---|
| `numeric/dense` `multiply` | 0.216 s | 9.3 GFLOP/s |
| OpenBLAS `cblas_dgemm` | 0.038 s | 52 GFLOP/s |

`numeric/dense` takes 5.6 times OpenBLAS's time. On 26 November, on one
core of an AMD EPYC 7302 (Zen 2) under NixOS, it took 0.41 s against
OpenBLAS's 0.049 s, 8.2 times (D2703); the kernel's loads and products
have since stayed in registers. OpenBLAS's kernel does eight flops an
instruction with AVX2's fused multiply-add; refine emits scalar SSE2,
two, at any `--level`, and the register records what the scalar
kernel's loop still carries.

On 6 December 2026, with the kernel's straight-line blocks (D4900): on
vCPU 3 of a rented CCX33 (AMD EPYC Milan) doing nothing else, a release
refine with them, and on core 9, a Cortex-X925, of the arm64
workstation, its load average 1.5, the median of seven runs each, the
same tree's product with and without the blocks:

| host and level | with the blocks | with `assembly_kernels=false` | OpenBLAS |
|---|---|---|---|
| x86-64 baseline | 0.157 s, 4.1 times | 0.195 s, 5.0 times | 0.039 s |
| x86-64 `x86-64-v3` | 0.136 s, 3.5 times | 0.198 s, 5.1 times | 0.039 s |
| arm64 | no block | 0.116 s, 3.6 times | 0.032 s |

The blocks compute each sum exactly as the loop does, so the checksums
agree; NEON's exact block, timed at 0.122 s on the same core, was no
faster than the loop and was left out, and arm64 keeps the loop.

On 7 December, on a rented Hetzner CX23's Intel Xeon (Skylake), two
shared vCPUs, with images a debug refine of the same tree built and
twenty-one interleaved rounds, the product took 0.434 s with the blocks
and 0.494 s without at the baseline, and 0.362 s and 0.488 s at
`x86-64-v3`, where the `f32` product took half its time; the AVX block
ends in `vzeroupper` and the `f32` one writes only VEX's 128-bit
registers, so no routine returns with the upper halves dirty, and LU and
the general eigenvalues stayed within 6 per cent either way. The four
builds printed the same results.

On 7 December 2026, with the kernel on vector arrays (D4981): on vCPU 3
of a rented CCX33 (AMD EPYC Milan) doing nothing else, the tree with
the straight-line blocks (D4900), which the kernel replaces, and the
tree with the kernel measured in one session,
and on core 9 of the arm64 workstation, a Cortex-X925, its load average
under 1.5, release compilers and the median of nine runs each:

| host and level | the blocks (D4900) | the vector kernel | `library_kernels=false` | OpenBLAS |
|---|---|---|---|---|
| x86-64 baseline | 0.158 s, 4.1 times | 0.126 s, 3.2 times | 0.204 s | 0.039 s |
| x86-64 `x86-64-v3` | 0.138 s, 3.5 times | 0.063 s, 1.6 times | 0.207 s | 0.039 s |
| arm64 | 0.116 s, the loop | 0.080 s, 2.4 times | 0.117 s | 0.033 s |

Each sum is the scalar kernel's to the bit, so the checksums agree. The
kernel at `x86-64-v3` multiplies and adds each product separately, as the
scalar one does; the measurement round of 5 December put a 12 by 4
kernel with fused multiply-adds there, written by hand, at 1.15 times
OpenBLAS's time, which waits on whether
the library may give results whose last bits differ from the scalar
kernel's.

On 8 December 2026, with every step fused (D5177) and twelve sums in
registers at `x86-64-v3`: debug-built compilers of the tree before it and of
this one, the median of seven runs each, on core 11 of an EPYC 7302
shared with other work and on core 9 of the arm64 workstation's
Cortex-X925:

| host and level | D4981's kernel | the fused kernel | OpenBLAS |
|---|---|---|---|
| x86-64 `x86-64-v3` | 0.104 s | 0.068 s, 1.4 times | 0.048 s |
| arm64 | 0.081 s | 0.066 s, 2.1 times | 0.032 s |
| x86-64 baseline | 0.217 s | 25.6 to 38.1 s | 0.049 s |

At the baseline every step is `fma_each`'s exact emulation in SSE2
(D5175), which a lanewise comparison would shorten. The checksums agree, since the
elements are small integers.
