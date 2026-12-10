# The library's costs, ranked

The library's ranked list: what each operation of the library costs against the
library a C programmer reaches for, on one core, from which the library's
optimization items take their scope. [The library](../../../docs/measurement.md#the-library)
in docs/measurement.md says how it is measured (D4058) and which references
are used (D4059); `scripts/library_costs.py` measures, and
`compiler/tests/measure/library/` holds each part's reference program and
the description of its operations. A multiple is Landin's time for one
operation at its stated size over the reference's, so above 1 Landin is
slower. The gate holds the same programs' size, instructions, wall time
and cycles from run to run as R16's workloads are held (D4057); this list
is the comparison with other code, which no gate repeats.

## The runs

Two runs of the tree of `f3dc2649682d`, its Landin programs built by its
`refine` at `--optimize=speed` and its references with the pinned GCC 16.1
at `-O2 -march=native`:

- **x86-64**: a Hetzner Cloud CCX33 doing nothing else, eight dedicated
  vCPUs of an AMD EPYC Milan, Debian 13, every run on core 3, as the
  Benchmarks Game comparison's first run. The `data` part was timed by the run's first pass; the other
  four by a second pass on the same machine with `library_costs.py`'s
  calibration fix of `8df6da2e7f51`, after the first pass had sized a
  sparse operation's R from a difference within its setup's noise.
- **arm64**: one Cortex-X925 core (core 9) of an otherwise idle arm64
  workstation, in a container of the pinned environment, as that comparison's
  second run; its load average was 1.1 when it ended.

Every operation's results agreed with its reference's by its stated
comparison in both runs.

## Each part against its references

The geometric mean of a part's multiples, over the operations that have a
reference:

| part | operations | x86-64 | arm64 |
|---|---:|---:|---:|
| numbers (`core/math`, `complex`, `special`, `big`, `polynomial`) | 21 | 9.78 | 7.54 |
| text (`core/text`, `unicode`, `encoding`, `regex`, `locale`) | 32 | 5.00 | 4.59 |
| data (containers, `sort`, `cmp`, `bits`, `random`, allocators) | 25 | 4.72 | 4.00 |
| linear algebra (`numeric/dense`, `sparse`, `geometry`) | 19 | 4.65 | 3.82 |
| methods (`numeric/fourier` to `numeric/learn`) | 25 | 3.53 | 2.12 |

## The leading costs and whose they are

The operations at the head of the list, with what pays each where it is
known, by D4060: **R22** where the library's algorithm, data layout or
blocking pays it, so that a library item takes it;
**R16** where the code the compiler emits does; **unattributed** where
neither has been measured apart, which the item that takes the cost
measures first. The multiples are x86-64's and arm64's.

| operation | × x86-64 | × arm64 | whose | what pays it |
|---|---:|---:|---|---|
| `complex-multiply-f64` | 723 | 102 | R22 | `complex.multiply` checks each operand's range with `math.scale` and `greatest_exponent` and forms each part with `math.fma` on every call, where C multiplies four times and recovers only a NaN; on x86-64's default level, which has no fused multiply-add, the four `fma` calls are software, the rest of x86-64's multiple |
| `distribution-student-t-quantile-f64` | 151 | 100 | R22 | about 120 µs a quantile against GSL's 1 µs: a root search over the incomplete beta function where GSL starts from a closed form |
| `bits-read-u32-big` | 128 | 28 | R22 and R16 | `bits.read_u32` reads a byte at a time through `read_raw`; GCC turns the C loop into wide loads and byte swaps, which no Landin backend does |
| `regex-compile` | 120 against RE2, 98 against PCRE2 | 149, 98 | R22 | about 0.5 ms a pattern; not yet measured apart, and likely the two lazy DFA caches, `cache_size` of 512 KiB, and the one-pass table made at compile rather than on first use |
| `big-gcd` | 110 | 84 | R22 | Euclid's algorithm by full division, where GMP uses Lehmer's and its half-GCD |
| `complex-divide-f64` | 86 | 21 | R22 | as the multiply: scaling and `fma` on every call |
| `unicode-nfc`, `unicode-nfd` | 66, 22 | 54, 17 | R22 | about 0.36 s and 0.16 s a MiB on x86-64; not yet measured apart |
| `big-decimal` | 35 | 69 | R22 | quadratic: a pass dividing by 10^9 per nine digits |
| `special-beta-lower-f64` | 25 | 19 | R22 | not yet measured apart; its error is stated beside it |
| `big-divide`, `big-multiply`, `big-power-modulo` | 23, 8.7, 14 | 23, 10, 17 | R22 | Knuth's Algorithm D, Toom-3 without GMP's assembly kernels, and a reduction by division after every product with no Montgomery form, which `big-power-modulo` has had since D4860, 6.6 and 6.3 times GMP's |
| `fourier-forward-f32` | 22 | 9.8 | unattributed | slower than the f64 transform on x86-64; FFTW's codelets are vectorised, which no backend emits |
| `geometry-rotate-f32` | 20 | 13 | unattributed | against a plain C loop; the 4×4 routines are 1.8 to 5.3 times theirs |
| `pool-allocate-free` | 19 | 21 | R22 | its heap of free indices, `take_free_index` and `return_free_index`, 79% of its time, against a free list |
| `optimize-bfgs-f64` | 17 | 19 | unattributed | 64 variables; GSL's BFGS keeps no dense inverse Hessian |
| `bits-ones-u64`, `bits-multiply-wide-u64` | 17, 13 | 9.9, 14 | R16 | the library counts bits and forms a high product from 32-bit halves in portable code, which no backend recognises as the population count or high-multiply instruction the target has |
| `random-next` | 15 | 13 | R16 | `rotate_left_u64` and `width_u64` stay calls inside it at `speed`, a quarter of its time |
| `map-remove-u64`, `map-count-u64` | 12, 11 | 22, 11 | R22 and R16 | rehashing, 36% of 100,000 insertions, and `mem.length` and `map.slots` left as calls at `speed` |
| `dense-lu-solve-f32`, `dense-multiply-f32` | 12, 9.7 | 8.4, 5.7 | R22 and R16 | the f32 routines take the f64 ones' time where OpenBLAS's take half: no vector instructions, and no blocking for the narrower type |
| `distribution-normal-below-f64`, `-gamma-below-f64` | 12, 10 | 11, 6.6 | unattributed | |
| `dense-cholesky-f64` | 10 | 7.1 | R22 and R16 | unblocked against OpenBLAS's blocked and vectorised kernels |

Below about five times, most operations are a plain loop against a
vectorised library routine (`text-find` against `memmem` at 7.3,
`text-split` at 9.9) or the same algorithm with calls the inliner left;
Landin is faster than its reference where the reference does more:
`learn-nearest-f64` against a brute-force search, GSL's variance and
regression and its natural spline, and on arm64 its Nelder-Mead.

## Size on the 32 KiB reference

The firmware workloads hold what fits every firmware target at every
profile. What does not, measured by the streams that wrote them at
`none/off` on Cortex-M0 alone: `math.sin` at f32, 27,980 bytes, whose
reduction is in f64; `complex.multiply` 24,500 and
`complex.divide` 27,276; `complex.exp` 9,836 past the limit;
`polynomial.roots` 29,196 on RV32; `core/map` 31,148; and `core/big`
32 KiB past it. Each is timed in its hosted workload.

## `core/big` and `numeric/dense` measured again, 2026-12-05

The round planning of 2026-12-05 timed the `numbers` and `linalg` parts
again at `994044ea4ffd` and, beside them, images built from that tree
with each candidate fix, by the same protocol on the same core: on a
rented CCX33 (EPYC Milan), another machine than 1 December's, so that
only multiples and differences within one run compare, and on the arm64
workstation's Cortex-X925, its load average 1.5 when the run began. The runs are
kept under `library-runs/2026-12-05-x86-64/` and `-arm64/`, each with
`candidates.json`, the candidates' times.

Every multiple but two is the 1 December figure within 7 per cent:
`big-gcd` is Lehmer's gcd since D4151, and `big-decimal`'s reference ran
faster on this machine.

| operation | × x86-64, 1 Dec | × x86-64, 5 Dec | × arm64, 1 Dec | × arm64, 5 Dec |
|---|---:|---:|---:|---:|
| `big-multiply` | 8.68 | 9.12 | 10.35 | 10.29 |
| `big-divide` | 22.66 | 22.94 | 23.41 | 23.68 |
| `big-power-modulo` | 14.00 | 13.72 | 16.51 | 16.55 |
| `big-gcd` | 110.27 | 7.25 | 83.83 | 13.12 |
| `big-decimal` | 34.85 | 41.39 | 68.73 | 68.96 |
| `dense-multiply-f64` | 5.12 | 5.26 | 3.03 | 3.01 |
| `dense-multiply-f32` | 9.73 | 9.62 | 5.69 | 5.75 |
| `dense-lu-solve-f64` | 6.75 | 6.69 | 5.80 | 6.01 |
| `dense-lu-solve-f32` | 11.61 | 11.73 | 8.44 | 8.41 |
| `dense-cholesky-f64` | 10.31 | 10.26 | 7.11 | 7.06 |
| `dense-qr-f64` | 5.19 | 4.87 | 5.25 | 5.27 |
| `dense-least-squares-f64` | 4.78 | 4.84 | 4.29 | 4.41 |
| `dense-symmetric-eigenvalues-f64` | 3.99 | 4.01 | 3.29 | 3.29 |
| `dense-symmetric-eigen-f64` | 4.76 | 4.72 | 4.37 | 4.41 |
| `dense-eigenvalues-f64` | 3.90 | 3.91 | 3.92 | 3.94 |
| `dense-singular-values-f64` | 8.37 | 8.58 | 5.71 | 5.69 |

What the candidates gave, as each operation's time with the candidate
over its time without, x86-64 first and arm64 where an arm64 image was
built. A library candidate was compiled by `refine`; a hand-patched kernel
replaced the routine in the linked image. Each candidate's results agreed
with the unchanged image's by the operation's comparison.

| candidate | kind | operation: time with / without |
|---|---|---|
| Montgomery's reduction, a sliding window and a squaring routine in `big.power_modulo` | library | `big-power-modulo` 0.43, 0.44 on arm64; the reduction and the window without the squaring routine 0.52 on x86-64 |
| the three limb kernels over 64-bit words with `mulx` and `adc`, hand-patched | assembly | `big-divide` 0.27, `big-power-modulo` 0.42, `big-multiply` 0.67, `big-gcd` 0.53, x86-64 only; with the row above, `big-power-modulo` 0.23 |
| eight limbs of the add-multiply as one straight-line `assembler.block` | library | `big-multiply` 0.98 at `x86-64-v1`, `big-divide` 1.03 |
| eight steps of `numeric/dense`'s kernel as one straight-line block for each level | library | `dense-multiply-f64` 0.80 at `x86-64-v1`, 0.63 at `x86-64-v3`, 0.86 on arm64; `-f32` 0.65, 0.58, 0.76; LU, Cholesky and QR 0.95 to 0.97, 0.90 to 0.92, 0.96 to 0.98 |
| LU's triangular solves by blocks of 16 through the product | library | `dense-lu-solve-f64` 0.84, 0.83 on arm64; `-f32` 0.89, 0.87 |
| `dense.multiply_vector`'s loops `unchecked` | library | `dense-singular-values-f64` 0.88, 0.97 on arm64; `dense-cholesky-f64` 0.87, 0.98; `dense-symmetric-eigenvalues-f64` 0.92, 0.99 |
| the three `numeric/dense` candidates together | library | x86-64 at `x86-64-v3`: `dense-multiply-f64` 0.63, `-f32` 0.58, `dense-lu-solve-f64` 0.76, `dense-cholesky-f64` 0.78, `dense-singular-values-f64` 0.85; arm64: 0.85, 0.75, 0.82, 0.95, 0.97 |

The first candidate has been `big.power_modulo` since D4860, whose item
timed the `numbers` part on 2026-12-06 with the release compiler of its
base tree and of its own, twice each and interleaved, on a rented CCX33's
core 3 and the arm64 workstation's Cortex-X925 core 9. `big-power-modulo`
took 0.36 of its time on x86-64, 4,224 µs to 1,540, 18.3 times GMP's
`mpz_powm` to 6.6, and 0.38 on arm64, 3,601 µs to 1,367, 16.1 times to
6.3; every other operation of the part was within 3 per cent of its own,
and every run's results agreed with the reference's.

## `numeric/dense`'s kernel blocks, 2026-12-06

The `linalg` and `methods` parts were timed with `numeric/dense`'s kernel
blocks (D4900) and, by the same protocol in the same run, with
`--option=assembly_kernels=false`, the same tree's ordinary loop: on a
rented CCX33 (EPYC Milan) at the baseline and at `x86-64-v3`, and on the
arm64 workstation's Cortex-X925 at its default level, where the block was
NEON's, since left out. The runs are kept under
`library-runs/2026-12-06-x86-64/` and `-arm64/`, one file for each level
and setting, as `library_costs.py run --level --option` records them.
Each operation's time with the blocks over its time without:

| operation | x86-64 baseline | x86-64 `x86-64-v3` | × x86-64, 5 Dec | × baseline, 6 Dec | × `x86-64-v3`, 6 Dec |
|---|---:|---:|---:|---:|---:|
| `dense-multiply-f64` | 0.83 | 0.73 | 5.26 | 4.34 | 3.98 |
| `dense-multiply-f32` | 0.70 | 0.70 | 9.62 | 7.03 | 7.01 |
| `dense-lu-solve-f64` | 0.95 | 0.93 | 6.69 | 5.95 | 5.70 |
| `dense-lu-solve-f32` | 0.91 | 0.92 | 11.73 | 10.15 | 10.04 |
| `dense-cholesky-f64` | 0.91 | 0.90 | 10.26 | 5.83 | 4.94 |
| `dense-qr-f64` | 0.92 | 0.96 | 4.87 | 4.16 | 4.72 |
| `dense-least-squares-f64` | 0.96 | 0.97 | 4.84 | 3.46 | 4.38 |
| `dense-symmetric-eigenvalues-f64` | 0.96 | 0.97 | 4.01 | 3.28 | 3.66 |
| `dense-symmetric-eigen-f64` | 0.97 | 0.97 | 4.72 | 4.27 | 4.42 |
| `dense-eigenvalues-f64` | 0.96 | 1.00 | 3.91 | 3.03 | 3.16 |
| `dense-singular-values-f64` | 0.98 | 0.99 | 8.58 | 4.92 | 5.51 |
| `filter-fir-f64` | 0.80 | — | | | |

The operations that never reach the kernel moved by up to 4 per cent
either way between the two runs, together, which is the runs' drift;
`pde-grid-diffusion-f64`, 1.05 in the first, was 1.00 and 1.04 timed
again with eleven runs a side. The general eigenvalues, 1.03 to 1.05
with the blocks taken at every depth of eight or more, are within it
since the blocks wait for a depth of 32. The multiples moved since 5 December
by the blocks and by what main merged in between, which took Cholesky's
and the singular values' furthest. On arm64 the exact NEON block took
`dense-multiply-f64` to 1.04 and `-f32` to 0.97 of the loop's time,
which is why it is not kept.

## `numeric/dense`'s product on vector arrays, 2026-12-07

Every part was timed with the tree that holds the kernel blocks (D4900)
and with the tree whose product keeps its sums in arrays of the level's
vector registers (D4981), each with its own release compiler: on a rented
CCX33 (EPYC Milan) at the baseline and, for `linalg`, at `x86-64-v3`, the
two trees one after the other on the same core, and on the arm64
workstation's Cortex-X925 at its default level, where the tree before
kept the scalar loop. The runs are kept under
`library-runs/2026-12-07-x86-64/` and `-arm64/`, `blocks-` and `loop-`
for the tree before and `vectors-` for this one. Each operation's time
with the vector kernel over its time before, and its multiple of the
reference after:

| operation | x86-64 baseline | x86-64 `x86-64-v3` | arm64 | × baseline | × `x86-64-v3` | × arm64 |
|---|---:|---:|---:|---:|---:|---:|
| `dense-multiply-f64` | 0.88 | 0.58 | 0.71 | 3.62 | 2.13 | 2.16 |
| `dense-multiply-f32` | 0.69 | 0.38 | 0.39 | 4.69 | 2.63 | 2.25 |
| `dense-lu-solve-f64` | 1.00 | 0.80 | 0.97 | 5.74 | 4.48 | 5.48 |
| `dense-lu-solve-f32` | 0.86 | 0.69 | 0.76 | 8.11 | 6.86 | 6.11 |
| `dense-cholesky-f64` | 0.93 | 0.68 | 0.91 | 5.25 | 3.24 | 4.41 |
| `dense-qr-f64` | 0.94 | 0.82 | 0.92 | 3.76 | 3.04 | 4.48 |
| `dense-least-squares-f64` | 1.01 | 0.90 | 0.97 | 3.20 | 2.72 | 3.49 |
| `dense-symmetric-eigenvalues-f64` | 1.02 | 0.87 | 0.97 | 3.27 | 2.92 | 2.60 |
| `dense-symmetric-eigen-f64` | 0.99 | 0.88 | 0.95 | 4.01 | 3.63 | 3.80 |
| `dense-eigenvalues-f64` | 0.97 | 0.95 | 1.00 | 3.03 | 2.76 | 3.40 |
| `dense-singular-values-f64` | 1.03 | 0.77 | 0.98 | 4.87 | 4.15 | 4.20 |
| `filter-cascade-f64` | 1.03 | — | 0.75 | 1.34 | | 1.13 |

The x86-64 baseline's two passes ran an hour apart, and the references,
the same C programs, took 4.3 per cent longer in the second, this tree's:
OpenBLAS's product 0.041 s against 0.039 s. Every operation that never
reaches the kernel moved by that much, and the multiples above carry it.
The operations at 0.97 to 1.03, and the slowest ten of the others, were
timed again on the same core with the two trees alternating, three times
each at one count of repetitions: `dense-lu-solve-f64` 0.96,
`dense-least-squares-f64` 0.94, `dense-symmetric-eigenvalues-f64` 0.95,
`dense-eigenvalues-f64` 0.95, `dense-singular-values-f64` 0.98,
`filter-cascade-f64` 1.01 and `filter-fir-f64` 0.99 of their time before,
and the ten others 0.98 to 1.03, among them `math-log-f64` at 1.02, whose
instructions are the same in both trees, and `ode-rodas-f64` at 1.02,
0.15 per cent more instructions. The arm64 runs, an hour apart too,
moved the references by nothing; their operations that never reach the
kernel moved by up to 5 per cent either way.

## `x86-64-v3` the default, 2026-12-08

Since 8 December a hosted x86-64 build assumes `x86-64-v3` (D5154). Every
part was timed on a rented CCX33 (EPYC Milan), core 3, with a release
compiler of the tree at `26e8f6218`, at its default and at
`--level=x86-64-v1`, the level every x86-64 run above was the default's;
the runs are kept under `library-runs/2026-12-08-x86-64/`, `default` and
`x86-64-v1`. Of the 123 operations the median takes the baseline's time,
18 are under 0.9 of it, the product, the factorizations, the solvers and
`optimize-bfgs-f64` among them (`dense-multiply-f32` 0.54,
`dense-cholesky-f64` 0.58, `dense-lu-solve-f64` 0.65, `sparse-gmres-f64`
0.78), and five over 1.05: `map-lookup-u64` 1.64 and `map-remove-u64`
1.56, `unicode-lower`, `sort-f64` and `big-divide` 1.07 or 1.08.
`map-lookup-bytes` took 0.48.

The map operations were timed again on a fresh CCX33, three rounds at
each level alternating at one count of repetitions: the rounds overlap at
both levels, `map-lookup-u64` 13.2 to 13.7 ms a lookup batch at the
default and 11.9 to 16.9 at the baseline, and its instructions and
`map-remove-u64`'s are the same at both levels to 0.1 per cent;
`map-lookup-bytes` runs 1.7 per cent more at the default. On a Zen 2 core
of the shared workstation, both levels alternating twice, the 123 took
the same median, and only `text-split` (1.24) and `text-find-byte`
(1.19) were slower beyond the runs' drift, by a `vzeroupper` at each call
(D5158) and a search's 32-byte lanes (D5159), both fixed before these
runs; `ode-rodas-f64` takes 4 per cent more cycles for the same
instructions there.

## The library's largest costs left, 2026-12-09

The library was timed at the end of the work on its largest costs left,
against its start, every part on one machine of
each kind: a rented CCX33 (EPYC Milan), core 3, at the default
(`x86-64-v3`) and at `--level=x86-64-v1`, and the arm64 workstation's
Cortex-X925, core 9, release compilers of the tree at its start
(`ac162d547e8f`, recorded as revision `1a995d16` on x86-64 and `c01332aa`
on arm64) and at its end before its last fix (`c3bb7d832`, recorded as
`74ffc3ed` and `2031f97b`); the runs are kept under
`library-runs/2026-12-09-x86-64/` and `2026-12-09-arm64/`, `start-` and
`end-`. Its nine workloads, as multiples of their references at the
start and at the end (`x86-64-v3`, `x86-64-v1`, arm64):

| operation | start | end |
|---|---|---|
| `complex-multiply-f64` | 30.65, 31.95, 28.20 | 9.56, 16.83, 11.98 |
| `special-beta-lower-f64` | 15.45, 14.77, 12.32 | 3.79, 5.76, 3.10 |
| `distribution-student-t-quantile-f64` | 14.49, 14.01, 9.97 | 3.78, 5.43, 2.83 |
| `regex-compile` against RE2 | 20.62, 19.87, 17.38 | 7.48, 7.44, 6.99 |
| `regex-compile` against PCRE2 | 13.92, 13.80, 11.80 | 5.12, 5.02, 4.97 |
| `fourier-forward-f32` | 19.14, 18.95, 7.70 | 1.41, 1.73, 2.23 |
| `fourier-forward-f64` | 5.25, 5.19, 6.85 | 1.71, 2.65, 2.71 |
| `big-divide` | 5.52, 5.58, 6.93 | 5.42, 5.40, 6.76 |
| `unicode-nfc` | 13.32, 13.24, 12.34 | 2.19, 2.18, 2.38 |
| `unicode-nfd` | 5.67, 5.23, 4.95 | 2.02, 2.01, 2.12 |

The Benchmarks Game's pidigits at 10,000 digits took 1.96 s against C's
0.344 s over GMP at the start and 1.41 s at the end on x86-64, 5.69 to
4.09 times (6.18 to 4.09 at `x86-64-v1`), and 2.08 to 1.31 s against
0.349 s on arm64, 5.95 to 3.76 (`benchmarks-runs/2026-12-09-*`);
regex-redux took the same time at both ends. Of the 123 operations the
median took its start's time at every level. Five took more than 1.05 of
it on x86-64 at both levels, and not on arm64: `geometry-inverse4-f32`
1.29, `geometry-inverse4-f64` 1.15, `distribution-normal-below-f64` 1.09
and 1.11, `locale-integer-de` 1.085 and `locale-decimal-de` 1.05 and 1.06.
The inverses were a float negation given an XMM register keeping registers
the products needed, which the allocator now gives back (D5276), restoring
the start's instructions and cycles. A second CCX33 run, the start and
that fix interleaved twice, gives fixed over start: the inverses 0.96 to
1.00, `locale-integer-de` 0.98 and 1.00, `math-sin-f32` 0.99 and 1.02,
and two still slower. `distribution-normal-below-f64` takes 1.09 at both
levels with fewer instructions: its one negation in `exp(-x * x)`, an
`xorpd` in the XMM register since D5259, makes the identical `exp` code
after it slower, for no reason found yet. `locale-decimal-de` takes 1.06 at
`x86-64-v3` and 0.99 at `x86-64-v1`, its instructions and hot routines the
start's, and the same 64 bytes' move of the start's code does not
reproduce it. The maintainer is asked whether both stand.

## `core/pool`'s free slots as a stack, 2026-12-10

The pool's free indices became a stack in place of a min heap (D5537).
The `data` part was timed at the tree before it, `53d2bb2818a9`, and at
the change, `e230ed2f0bb8`, one after the other on one machine of each
kind: a rented CCX33 (EPYC Milan), core 3, at the default level, and the
arm64 workstation's Cortex-X925, core 9; release compilers, recorded as
revisions `da7f0740` and `21dde3b4` on x86-64 and `870de5e1` and `49201919` on arm64. The runs
are kept under `library-runs/2026-12-10-x86-64/` and
`2026-12-10-arm64/`, `pool-start-data` and `pool-end-data`.

| | x86-64 | arm64 |
|---|---|---|
| `pool-allocate-free`, µs, start and end | 47,141 and 13,905 | 42,302 and 10,487 |
| as multiples of the C free list | 8.46 and 2.52 | 15.28 and 3.70 |
| instructions of its million steps, start and end | 776,569,114 and 187,619,793 | 884,207,778 and 179,114,344 |

The instructions are counted by `measure_count.py` under QEMU, x86-64 at
`x86-64-v3`, as `pool-allocate-free 1` less `pool-allocate-free 0`.
Every result agreed with its reference's at both ends. On x86-64 the part's other operations took 0.71 to 1.02 of their start's time. On arm64
the part's other operations took 0.93 to 1.01 of their start's time but
`map-lookup-bytes`, 1.06, which executes the same 80,294,612 instructions
at both ends: the pool's smaller code moved the map's after it. The
firmware image of `library-shared-pool` is 552 to 1,064 bytes smaller on
the Cortex-M places, 604 to 976 on RV32 and 420 to 468 on Xtensa, at
every profile the corpus builds.

## Every operation

Each part's operations from its largest multiple on x86-64 down, from
the end runs of 2026-12-09 (`library-runs/2026-12-09-x86-64/end-default`
and `2026-12-09-arm64/end-default`). The microseconds are x86-64's; the
last two columns are each run's multiple.
`library_costs.py report` writes this table from the runs'
`results.json` under compiler/tests/measure/library-runs/.

| part | operation | stated size | Landin µs | reference | reference µs | × (AMD EPYC-Milan Processor) | × (Cortex-X925) |
|---|---|---|---:|---|---:|---:|---:|
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 4,273 | memcpy and __builtin_bswap32, as C reads one | 72 | 59.36 | 9.97 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 6,367 | unsigned __int128 multiplication | 505 | 12.61 | 11.62 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 46,585 | none in a library: a plain C free list threaded through the free slots | 4,668 | 9.98 | 15.29 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 3,045 | __builtin_popcountll at -march=native | 389 | 7.82 | 5.63 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 37,141 | klib khash kh_put, kh_del | 4,848 | 7.66 | 13.00 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 15,186 | klib khash (KHASH_MAP_INIT_INT64) | 2,088 | 7.27 | 8.94 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 4,155 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 818 | 5.08 | 6.25 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 6,058 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,301 | 4.66 | 3.19 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 8,257 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 1,799 | 4.59 | 2.46 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 5,073 | klib khash kh_get | 1,370 | 3.70 | 5.26 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 24,209 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,281 | 3.33 | 2.52 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 4,358 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 1,346 | 3.24 | 2.64 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 17,395 | none in a library: the plain C LEB128 loops | 6,840 | 2.54 | 2.49 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 12,352 | C++ std::vector push_back without reserve | 4,939 | 2.50 | 1.66 |
| data | `random-normal` | sum of 200,000 normal draws | 6,993 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 2,972 | 2.35 | 3.44 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 20,308 | C qsort with a comparison function | 9,346 | 2.17 | 2.49 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 5,343 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 2,724 | 1.96 | 1.72 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 10,367 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 5,351 | 1.94 | 3.00 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 13,019 | C++ std::sort | 7,014 | 1.86 | 2.86 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 8,679 | klib khash kh_get (KHASH_MAP_INIT_STR) | 4,825 | 1.80 | 2.16 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,992 | glibc malloc and free | 2,233 | 1.79 | 3.67 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 8,511 | C++ std::sort | 4,861 | 1.75 | 1.99 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 3,126 | C++ std::vector<uint8_t>::insert at the end | 3,024 | 1.03 | 0.94 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 12,196 | SipHash reference C implementation of the word's 8 little-endian bytes | 15,104 | 0.81 | 0.64 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 3,493 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 5,079 | 0.69 | 0.96 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 1,840 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — | — |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 5,109 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 276 | 18.50 | 11.68 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 4,844 | none: a plain C loop | 904 | 5.36 | 3.53 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 927 | OpenBLAS LAPACKE_sgesv | 226 | 4.11 | 4.00 |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 7,877 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,943 | 4.05 | 3.30 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 5,366 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,790 | 3.00 | 3.05 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 1,312 | OpenBLAS LAPACKE_dgesv | 439 | 2.99 | 3.91 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 8,184 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 2,749 | 2.98 | 3.20 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 520 | OpenBLAS LAPACKE_dpotrf 'L' | 175 | 2.96 | 3.74 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 5,833 | none: a plain C loop | 2,178 | 2.68 | 5.47 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 3,112 | OpenBLAS LAPACKE_dgeqrf | 1,221 | 2.55 | 3.59 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 8,643 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 3,434 | 2.52 | 2.31 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 10,891 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 4,387 | 2.48 | 3.12 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 8,265 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 3,518 | 2.35 | 1.76 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,652 | OpenBLAS LAPACKE_dgels 'N' | 724 | 2.28 | 2.70 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 5,670 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,528 | 2.24 | 2.29 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 2,529 | GSL gsl_spblas_dgemv on CSR | 1,250 | 2.02 | 1.94 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 626 | OpenBLAS cblas_sgemm | 379 | 1.65 | 1.89 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 1,050 | OpenBLAS cblas_dgemm | 718 | 1.46 | 1.82 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 6,135 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 14,701 | 0.42 | 0.46 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 4,083 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 433 | 9.43 | 9.11 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 4,724 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 588 | 8.04 | 3.76 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 8,212 | GSL gsl_cdf_ugaussian_P | 1,289 | 6.37 | 7.63 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 311 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 55.9 | 5.56 | 8.84 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 5,935 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 1,504 | 3.95 | 3.66 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 7,724 | GSL gsl_cdf_gamma_P | 2,008 | 3.85 | 4.00 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 310 | GSL gsl_cdf_tdist_Pinv | 82.1 | 3.78 | 2.83 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 4,560 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 1,378 | 3.31 | 3.09 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 3,664 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 1,254 | 2.92 | 3.42 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 8,874 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 3,096 | 2.87 | 2.42 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 1,601 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 689 | 2.32 | 3.82 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 1,135 | none in GSL: a plain C loop over the same compressed rows | 592 | 1.92 | 1.71 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 5,419 | none in FFTW or GSL: a plain C loop, the direct form | 2,989 | 1.81 | 1.86 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 6,621 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 3,713 | 1.78 | 1.47 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 1,133 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 664 | 1.71 | 2.71 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,826 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 2,519 | 1.52 | 1.54 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 680 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 481 | 1.41 | 2.23 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 13,726 | GSL gsl_spline_eval with a gsl_interp_accel | 13,210 | 1.04 | 1.05 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,790 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 2,754 | 0.65 | 0.50 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 4,645 | GSL gsl_multifit_linear on the features after a column of ones | 7,451 | 0.62 | 0.53 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 3,119 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 5,519 | 0.57 | 0.10 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 4,118 | GSL gsl_fit_linear | 11,329 | 0.36 | 0.26 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 2,413 | GSL gsl_stats_variance | 16,565 | 0.15 | 0.02 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 2,335 | GSL gsl_stats_float_variance | 16,326 | 0.14 | 0.02 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 410 | none in GSL: a plain C brute-force loop | 15,061 | 0.03 | 0.08 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 185 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 19.3 | 9.56 | 11.98 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 1,784 | GMP mpz_get_str base 10 into a buffer made once | 257 | 6.93 | 8.25 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 604 | GMP mpz_mul | 91.5 | 6.60 | 8.36 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 449 | GMP mpz_tdiv_qr | 82.9 | 5.42 | 6.76 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 7,125 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 1,316 | 5.41 | 6.61 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 3,334 | openlibm cexp | 694 | 4.80 | 4.69 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 1,704 | GMP mpz_powm | 367 | 4.65 | 6.26 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 139 | GMP mpz_gcd | 35.9 | 3.86 | 5.43 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 1,035 | GSL gsl_sf_beta_inc | 273 | 3.79 | 3.10 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 1,799 | openlibm expf | 528 | 3.41 | 2.22 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 3,157 | openlibm cexpf | 1,134 | 2.78 | 5.09 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,847 | openlibm exp | 834 | 2.21 | 2.02 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 3,346 | openlibm sin | 1,586 | 2.11 | 1.45 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 224 | C99 double complex `/` (libgcc __divdc3) | 108 | 2.07 | 2.77 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 3,452 | GSL gsl_cheb_init, its series made once before the reps | 1,838 | 1.88 | 1.97 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 2,597 | openlibm sinf | 1,510 | 1.72 | 1.67 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,776 | GSL gsl_sf_gamma_inc_P | 1,110 | 1.60 | 1.70 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 884 | openlibm log | 622 | 1.42 | 2.18 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 5,586 | openlibm pow | 4,711 | 1.19 | 2.37 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 866 | GSL gsl_poly_eval | 774 | 1.12 | 1.40 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 3,347 | GSL gsl_sf_bessel_Jnu | 4,070 | 0.82 | 0.93 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 5,309 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 509 | 10.42 | 3.97 |
| text | `regex-level@pcre2` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,752 | PCRE2 10.47 pcre2_match with its JIT | 290 | 9.48 | 5.01 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,334 | glibc memmem, in a loop | 308 | 7.58 | 6.36 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 101 | RE2 2025-11-05, the RE2 constructor | 13.5 | 7.48 | 6.99 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 10,788 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 1,605 | 6.72 | 3.91 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 23,317 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 3,600 | 6.48 | 5.61 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,934 | PCRE2 10.47 pcre2_match with its JIT | 1,071 | 6.47 | 5.14 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 101 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 19.8 | 5.12 | 4.97 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,803 | none in libc: a memmem and memcpy loop into a buffer made once | 612 | 4.58 | 5.48 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 39,882 | glibc strtod | 10,726 | 3.72 | 6.47 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 15,326 | ICU 78 ucasemap_utf8ToLower, root locale | 4,620 | 3.32 | 3.47 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 15,152 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 4,729 | 3.20 | 3.64 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 6,903 | ICU 78 u_strFromUTF8 | 2,175 | 3.17 | 3.69 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 15,538 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 4,927 | 3.15 | 3.32 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 187 | glibc memchr, in a loop | 62.4 | 3.00 | 1.25 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 12,333 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 4,671 | 2.64 | 3.78 |
| text | `regex-level` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,752 | RE2 2025-11-05 RE2::Match, in a loop | 1,120 | 2.46 | 1.60 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 13,417 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 5,589 | 2.40 | 2.98 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 15,534 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 6,498 | 2.39 | 2.77 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 4,029 | ICU 78 u_strToUTF8 | 1,715 | 2.35 | 2.53 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,934 | RE2 2025-11-05 RE2::Match, in a loop | 3,047 | 2.28 | 1.82 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 11,916 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 5,432 | 2.19 | 2.38 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 10,788 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,987 | 2.16 | 1.91 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 28,300 | RE2 2025-11-05 RE2::Match, in a loop | 13,838 | 2.05 | 1.81 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 14,678 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 7,273 | 2.02 | 2.12 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 34,361 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 17,575 | 1.96 | 1.42 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 23,317 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 12,577 | 1.85 | 2.08 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 26,068 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 14,997 | 1.74 | 1.49 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 3,133 | glibc strtoll | 2,657 | 1.18 | 1.57 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 17,927 | glibc snprintf "%.17g\n" | 24,187 | 0.74 | 0.59 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 28,300 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 39,384 | 0.72 | 0.51 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 3,881 | glibc snprintf "%lld\n" | 5,674 | 0.68 | 0.74 |
