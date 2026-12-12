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

## `core/big` over 64-bit limbs, 2026-12-10

`core/big` was timed at the end of the work that gave it limbs as wide as
the target's word (D5337-D5342), against its start, every part on one
machine of each kind, base and end alternated: a rented CCX33 (EPYC
Milan), core 3, at the default (`x86-64-v3`) and at `--level=x86-64-v1`,
and the arm64 workstation's Cortex-X925, core 9, twice over; release
compilers of the start (`b097f4094`) and of the end (`e148458bd`, recorded
as revisions `295e257c` and `006feb48` on x86-64). The runs are under
`library-runs/2026-12-10-big-x86-64/` and `2026-12-10-big-arm64/`, `start-`
and `end-`. The workloads, as multiples of GMP at the start and at the end
(`x86-64-v3`, `x86-64-v1`, arm64), against the targets of 3 times GMP for
the first three and lower than the start for the next two:

| operation | start | end |
|---|---|---|
| `big-multiply` | 8.26, 8.55, 8.33 | 5.55, 5.59, 5.12 |
| `big-divide` | 7.09, 7.14, 6.65 | 3.95, 3.87, 3.60 |
| `big-power-modulo` | 6.38, 6.61, 6.30 | 3.50, 3.58, 2.78 |
| `big-decimal` | 8.00, 8.15, 8.41 | 4.56, 4.56, 4.65 |
| `big-gcd` | 5.03, 4.92, 5.43 | 3.85, 3.82, 3.34 |

The Benchmarks Game's pidigits at 10,000 digits, each tree's own port,
took 1.39 s against C's 0.342 s over GMP at the start and 1.23 s at the
end on x86-64, 4.08 to 3.58 times (4.11 to 3.59 at `x86-64-v1`), and 1.31
to 1.34 s against 0.349 s on arm64, 3.75 to 3.85 (`benchmarks-runs/2026-12-10-big-*`).
Built at `none` and `size` on the X925 it took 0.88 and 0.95 of the
start's time. Only power modulo on arm64 reaches 3 times GMP, and pidigits
misses 3 times C. What keeps the rest from it is the limb kernels'
loops, counted below: compare-and-increment carries where GMP chains the
carry flag (`adc`, `adcs`), a move or two of the carried limb at each
block of the loop's body, and no unrolling, so a limb takes three to five
times GMP's instructions.

The kernels' instructions per 64-bit limb, at `speed`, x86-64 counted by
`perf stat` over 20,000 calls on 1,000 limbs less those on one limb,
arm64 counted in the loops' code (the workstation's container gives no
counters), GMP 6.3.0's from its loops, four limbs a turn:

| kernel | x86-64 | GMP x86-64 | arm64 | GMP arm64 |
|---|---:|---:|---:|---:|
| `multiply_limb` against `mpn_mul_1` | 13 | 3.75 | 11 | 4.5 |
| `add_multiply_limb` against `mpn_addmul_1` | 18 | 3.75 | 15 | 6.5 |
| `subtract_multiply_limb` against `mpn_submul_1` | 20 | 3.75 | 15 | 6.5 |

The start's 32-bit kernels took 8, 10 and 22 instructions a limb on
x86-64, 16, 20 and 44 per 64 bits; at `none` the 64-bit ones take 402,
462 and 462 against the start's 236, 310 and 416 per 64 bits, the high
product's four products made in memory, so a product by one limb costs
more there, which pidigits' cheaper division outweighs.

Of the 120 operations the median took its start's time at every level
and on arm64. Two took more than 1.05 of it on x86-64 at both levels,
the start's code byte for byte: `filter-fir-f64` 1.21 and
`pde-grid-diffusion-f64` 1.10 and 1.08, in `measure-library-methods`,
which moved because the float conversions it links have 64-bit forms;
on a Zen 2 core both take the start's time. The rows above 1.05 at
`x86-64-v1` alone moved with their references, and those of one arm64
round alone did not repeat in the other. The maintainer accepted these
and pidigits at `speed` on arm64 as measured.

## The hosted heap's cost, 2026-12-10

`hosted/heap` mapped every block larger than 4 KiB on its own and
unmapped it when it was freed. Each operation's memory calls, page faults
and the system's share of its time are now in every run (D5380), and
the table at the end of this file holds them for every operation. They
were measured at the start (`b097f4094c61`, with this measurement's
`library_costs.py` laid over it) and with the heap that keeps freed pages
(D5377), on a rented CCX33 (EPYC Milan, core 3, transparent huge pages
`always`) at `x86-64-v3` and `x86-64-v1` and on the arm64 workstation's
Cortex-X925 (core 9), release compilers of each tree; the runs are kept
under `library-runs/2026-12-10-x86-64/` and `2026-12-10-arm64/`, `start-`
and `end-`.

At the start nine operations asked the system for memory every rep, by
a mapping, an unmapping or the faults of pages mapped afresh. The others
made no mapping a rep, or made only a first rep's: a size class's first
chunk, or the block a zone or an arena reuses, spread over R as D5380
says, as the last three rows below do. Each with its calls, faults and
system share at `x86-64-v3`, start to end, and its multiple of its
reference at the start and the end (`x86-64-v3`, `x86-64-v1`, arm64):

| operation | mmap a rep | faults a rep | system share | µs, x86-64-v3 | × reference, start | × reference, end |
|---|---|---|---|---|---|---|
| `regex-compile` | 5 to 0.002 | 6 to 0 | 40% to 0% | 114 to 57 | 8.62, 8.45, 7.10 | 4.45, 4.10, 5.06 |
| `tree-build` | 1.05 to 0.03 | 1177 to 10 | 45% to 1% | 5,109 to 2,081 | 1.52, 1.63, 1.78 | 0.63, 0.60, 1.01 |
| `vec-push-u64` | 1.23 to 0.21 | 1461 to 47 | 26% to 1% | 11,683 to 8,480 | 1.92, 1.78, 1.59 | 1.36, 1.31, 1.32 |
| `vec-append-bytes` | 1.07 to 0.046 | 522 to 4 | 35% to 1% | 2,949 to 1,640 | 0.68, 0.79, 0.89 | 0.43, 0.37, 0.67 |
| `map-count-u64` | 25.4 to 0.88 | 1320 to 50 | 19% to 1% | 15,534 to 11,797 | 6.57, 6.74, 9.18 | 5.11, 5.29, 7.94 |
| `map-count-bytes` | 26 to 1.3 | 1496 to 106 | 18% to 2% | 24,037 to 20,133 | 3.04, 3.16, 2.44 | 2.56, 2.64, 2.23 |
| `map-remove-u64` | 31.8 to 3 | 2958 to 294 | 19% to 3% | 37,854 to 38,393 | 6.71, 9.06, 12.02 | 6.81, 6.52, 10.17 |
| `big-multiply` | 1 to 0.004 | 8 to 0 | 4% to 0% | 611 to 584 | 8.22, 8.45, 8.27 | 7.89, 7.94, 8.15 |
| `big-decimal` | 2 to 0.012 | 20 to 0 | 4% to 0% | 1,816 to 1,742 | 8.14, 8.10, 8.32 | 7.66, 8.69, 8.20 |
| `zone-allocate` | 0.436 to 0.5 | 16 to 3 | 2% to 2% | 6,877 to 6,986 | 4.02, 3.91, 2.44 | 3.91, 4.03, 2.44 |
| `region-allocate` | 1.96 to 2 | 31 to 33 | 2% to 2% | 3,717 to 3,753 | 0.67, 0.66, 1.05 | 0.67, 0.66, 0.91 |
| `heap-allocate-free` | 0.197 to 0.18 | 3 to 3 | 0% to 0% | 4,538 to 4,064 | 2.93, 2.59, 3.66 | 2.55, 2.61, 3.72 |

`map-remove-u64`'s end run at `x86-64-v3` came out at its start's time;
a second CCX33 run that timed the start and the end interleaved twice, 21
runs a side (`again-*`), gives the end 0.75 of the start's time at
`x86-64-v3` and 0.80 at `x86-64-v1`, `map-count-u64` 0.76 and 0.78,
`vec-push-u64` 0.66 and 0.72, `tree-build` 0.35 and 0.39 and
`regex-compile` 0.52 and 0.51. `zone-allocate`, `region-allocate` and
`heap-allocate-free` paid only their first rep's chunks and took their
start's time.

Of the 123 operations the median took 1.007 of its start's time at
`x86-64-v3`, 0.972 at `x86-64-v1` and 0.998 on arm64. Above 1.05 at one
level of the first run were `map-lookup-bytes` (1.84 at `x86-64-v3`,
0.58 at `x86-64-v1`, 1.07 on arm64), `geometry-multiply4-f64`,
`ode-dormand-prince-f64`, `pde-rate-f64` and `sparse-multiply-vector-f64`
(1.05 to 1.06 at `x86-64-v3`). None of them asks the heap for anything a
rep, and in the interleaved run each took 0.97 to 1.01 of its start's
time but `map-lookup-bytes`, whose start alone took 19.2 and 24.3 ms in
its two passes at `x86-64-v3` and 21.0 and 10.6 at `x86-64-v1`, the end
19.1 to 27.0 and 11.9 to 14.0: the lookups of one image vary by up to
twice from run to run, as `map-lookup-u64`'s do, on this host too with
address randomization off.

What the heap keeps is bounded by D5377: at most eight runs of pages and
32 MiB. Measured as each operation's peak resident size at its R, the
start's image against the end's (`/usr/bin/time`'s `%M` in KiB, on the
development host's EPYC at `x86-64-v3`, the `OP 0` column the setup's
own), the cost is where a workload frees large blocks and does not take
them again: `zone-allocate`, whose zone keeps its 64 MiB block and gives
its 64 MiB of older ones back at each reset, holds 32 MiB more, the
bound, and the maps a few MiB:

```text
regex-compile          R=1036  peak KiB base     780 new     792 (+12)  OP 0: 268
map-remove-u64         R=3     peak KiB base   15700 new   18176 (+2476)  OP 0: 768
map-count-u64          R=8     peak KiB base    4772 new    5376 (+604)  OP 0: 768
map-count-bytes        R=5     peak KiB base    6004 new    7936 (+1932)  OP 0: 2048
vec-push-u64           R=8     peak KiB base    8192 new    8192 (+0)  OP 0: 272
vec-append-bytes       R=32    peak KiB base    2620 new    2560 (+-60)  OP 0: 264
tree-build             R=16    peak KiB base    6912 new    6912 (+0)  OP 0: 300
zone-allocate          R=5     peak KiB base   43232 new   75776 (+32544)  OP 0: 7680
region-allocate        R=25    peak KiB base    9728 new    9728 (+0)  OP 0: 768
heap-allocate-free     R=25    peak KiB base    2048 new    2048 (+0)  OP 0: 1024
big-multiply           R=186   peak KiB base     284 new     272 (+-12)  OP 0: 280
big-decimal            R=62    peak KiB base     272 new     284 (+12)  OP 0: 276
```

The Benchmarks Game's programs took their start's time and memory at
both levels and on arm64 (`benchmarks-runs/2026-12-10-*`), within 4 per
cent, fannkuch-redux's at `x86-64-v1` the most though its image is the
start's, and binary-trees' peak 2 MB more of its 130; none of them asks
the heap for memory a rep. On arm64 the run of all ten gave
reverse-complement 1.55 times its start's time; nine runs a side of it
alone gave 0.96 (`benchmarks-runs/2026-12-10-arm64/reverse-complement/`).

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

## The methods part's loops, 2026-12-11

Seven rewrites of loops in `numeric/fourier`, `filter`, `pde`, `learn`,
`optimize` and `distribution`, each keeping every result's bits
(D5860-D5865). The `methods` part was timed at the tree before them,
`97816f0de538`, and at the change, `4d8d5322f5e2`, one after the other
on one machine of each kind: a rented CCX33 (EPYC Milan), core 3, at the
default level, and the arm64 workstation's Cortex-X925, core 9; release
compilers, recorded as revisions `7463ed5c` and `f11e1d0a` on x86-64 and
`983d786f` and `181a20aa` on arm64. The runs are kept under
`library-runs/2026-12-11-x86-64/` and `2026-12-11-arm64/`,
`methods-start-default` and `methods-end-default`.

| operation | x86-64 µs, start and end | its multiple | arm64 µs, start and end | its multiple | instructions, start and end |
|---|---|---|---|---|---|
| `fourier-prepare-f64` | 3,876 and 503 | 7.83 and 1.20 | 2,398 and 346 | 9.08 and 1.34 | 39,489,302 and 6,844,838 |
| `fourier-real-f64` | 1,172 and 754 | 1.89 and 1.38 | 1,280 and 1,043 | 3.86 and 3.16 | 20,096,076 and 17,409,135 |
| `filter-fir-f64` | 5,006 and 2,291 | 2.48 and 1.29 | 2,827 and 2,089 | 1.84 and 1.37 | 104,903,932 and 55,201,922 |
| `filter-cascade-f64` | 5,851 and 3,255 | 1.33 and 0.83 | 4,356 and 2,648 | 1.50 and 0.92 | 123,500,803 and 63,001,076 |
| `pde-grid-diffusion-f64` | 7,247 and 2,789 | 5.25 and 2.06 | 3,388 and 2,087 | 3.64 and 2.09 | 72,693,428 and 63,067,329 |
| `learn-kmeans-f64` | 4,451 and 3,816 | 8.51 and 7.31 | 2,847 and 2,619 | 3.73 and 3.48 | 75,436,829 and 48,701,501 |
| `optimize-bfgs-f64` | 280 and 201 | 5.92 and 4.70 | 283 and 198 | 8.61 and 5.66 | 6,091,029 and 4,683,155 |
| `distribution-normal-below-f64` | 7,762 and 6,025 | 6.14 and 4.98 | 5,032 and 4,070 | 7.49 and 5.67 | 51,357,189 and 45,557,300 |

The instructions are a call's, `OP 3` less `OP 0` over 3, counted by
`perf` on an EPYC Genoa at `x86-64-v3`; the part's other seventeen
operations retired the same instructions at both ends, within 0.001 per
cent. Every result agreed with its reference's at both ends. The part's
geometric mean of multiples went from 1.33 to 1.09 on x86-64 and from
1.18 to 0.99 on arm64. The other operations took a median 0.96 of their
start's time on x86-64 and 1.02 on arm64; the four above 1.03, all on
arm64 (`calculus-integrate-f64` 1.055, `interpolation-natural-spline-f64`
1.034, `optimize-nelder-mead-f64` 1.068, `pde-rate-f64` 1.037), moved
with their references. A first timing of the change, with both of the
cascade's sections' coefficients in locals, took `filter-cascade-f64`
to 1.12 of its start on x86-64, where a product on a recurrence's path
went through the stack; it was not so on the EPYC 7302 the prototype was
counted on, and D5861 says what replaced it.

## `core/sort`, `core/map`'s rebuild and `core/bits`' count, 2026-12-11

`sort` and `sort_by` became introsort on every target but freestanding
(D5880), a map's rebuild fills its new buckets by one call of
`mem.admit_copies`, and `ones` on a `u64` counts the whole word where the
word is 64 bits (D5881). The `data` part was timed at the tree before
them, `97816f0de538`, and at the change, `42aaabfcb1e9`, one after the
other on one machine of each kind: a rented CCX33 (EPYC Milan), core 3,
at the default level, and the arm64 workstation's Cortex-X925, core 9;
release compilers of the same compiler sources. The runs are kept under
`library-runs/2026-12-11-x86-64/` and `2026-12-11-arm64/`,
`sort-map-bits-start-data` and `sort-map-bits-end-data`, with three more
interleaved pairs of the map's operations on arm64, `maps-start-N` and
`maps-end-N`.

| operation, end over start | x86-64 | arm64 |
|---|---:|---:|
| `sort-u64` | 0.37 | 0.34 |
| `sort-f64` | 0.51 | 0.38 |
| `sort-by-record` | 0.61 | 0.56 |
| `bits-ones-u64` | 0.57 | 0.44 |
| `map-remove-u64` | 0.92 | 1.04 |
| `map-count-u64` | 0.98 | 0.94 |

Instructions a rep, counted by `perf` on an EPYC host for x86-64 and by
`measure_count.py` under QEMU at `armv8-a` for arm64, start and end:
`sort-f64` 160.7 and 107.2 million, `sort-u64` 93.9 and 46.4,
`sort-by-record` 241.2 and 118.1, `bits-ones-u64` 64.0 and 36.0,
`map-remove-u64` 357.5 and 324.0 (arm64 328.6 and 302.1), `map-count-u64`
153.9 and 145.5 (arm64 146.2 and 139.6). On arm64 `map-remove-u64` is the
exception: over the three interleaved pairs it took 28.75 against 29.3 ms,
and against the same tree with only the map's change undone 1.02. The
fill is now a fast run of stores, after which the rebuild's probes of the
new buckets take 52% of `rehash`'s cycles in place of 35%. Whether that
stands is a question to the maintainer in the roadmap. A first introsort, partitioned
by Hoare's scans for `sort` as well, took 1.15 of `sort-f64`'s start on a
CCX33 for its 693,000 mispredicted branches a rep, against heapsort's
64,000; `sort` now partitions without a branch on the comparison (D5880).

Every result agreed with its reference's at both ends. The part's other
operations took 0.96 to 1.02 of their start's time on x86-64 and 0.97 to
1.02 on arm64 but `map-lookup-bytes`, 1.06, which executes the same
instructions at both ends, as the pool's run of 2026-12-10 saw. No firmware image holds
introsort or the 64-bit count; every firmware image of the change's
consumers, 9,156 at every place and profile, keeps its limits.

## The merged tree of batch 33, 2026-12-11

The whole library was timed once more on the tree in which batch 33's
library and backend items met (`79804b1c6`: the roots of
`numeric/polynomial` and `complex.exp`, `core/sort`, `core/map`'s rebuild
and `core/bits`' count, the methods part's loops, and the backends' work
beside them), every part at the default level on one machine of each
kind with a release compiler of that tree: a rented CCX33 (EPYC Milan),
core 3, doing nothing else (its tree recorded as revision `d1bf4510`;
1-minute load 1.20 before and 1.00 after), and the arm64 workstation's
Cortex-X925, core 9, under the host's one timing lock and once its load
had fallen to 2 (`818ee4c5`; 1.80 before, 1.13 after). The runs are kept
as `library-runs/2026-12-11-x86-64/batch-33-default` and
`2026-12-11-arm64/batch-33-default`, and every operation's results agreed
with its reference's in both. The geometric mean of each part's
multiples, then in the end runs of 2026-12-10 that the list below held
until now, and now:

| part | operations | x86-64 then | x86-64 now | arm64 then | arm64 now |
|---|---:|---:|---:|---:|---:|
| numbers | 21 | 2.77 | 2.32 | 3.25 | 2.57 |
| text | 32 | 2.51 | 2.20 | 2.46 | 2.09 |
| data | 25 | 2.78 | 2.37 | 3.09 | 2.41 |
| linear algebra | 19 | 2.49 | 2.14 | 2.84 | 2.35 |
| methods | 25 | 1.33 | 1.15 | 1.17 | 1.02 |

The median operation takes 0.94 of its time then on x86-64 and 0.95 on
arm64, the references 0.97 and 1.00. The largest gains are the items'
own: `fourier-prepare-f64` 0.14 and 0.15 of its time then,
`text-parse-f64` 0.25 and 0.14, `pool-allocate-free` 0.25 and 0.24,
`geometry-rotate-f32` 0.29 on both, `text-find` 0.34 and 0.35,
`polynomial-roots-f64` 0.49 and 0.39, `sort-f64` 0.47 and 0.34, and
`core/big`'s divide, decimal, power and multiply 0.45 to 0.64. Slower by
more than a tenth on both machines are `statistics-variance-f64` and
`-f32`, 1.62 and 1.87 of their time then on x86-64 and 1.47 and 1.48 on
arm64, their references unchanged. No run kept under `library-runs/`
timed the change that slowed them: `descriptive_mean`'s loop, rewritten to
test each value's finiteness (`0ba98f0e9`, merged at `f3789f75e`), which
was on main before this tree's batch. Timed alone on the Cortex-X925, the
f64 operation took 2.05 ms before that merge and 3.41 ms after it, the
f32 one 2.00 and 3.36 ms, and this tree takes 3.00 and 2.95 ms, a little
faster than main before it. They still take a quarter of GSL's time on
x86-64 and a fortieth on arm64. Slower on x86-64 alone are `map-lookup-u64`
(1.29) and `bits-multiply-wide-u64` (1.35, its reference 0.88): both have
moved as far between earlier CCX33s (`map-lookup-u64` 4.9 to 12.9 ms in
the runs above, `bits-multiply-wide-u64` 4.3 to 6.4 ms), and neither
moved on arm64 (0.94 and 0.93).

## Every operation

Each part's operations from its largest multiple on x86-64 down, from
batch 33's runs of 2026-12-11 (`library-runs/2026-12-11-x86-64/batch-33-default`
and `2026-12-11-arm64/batch-33-default`). The microseconds are x86-64's; the
last two columns are each run's multiple. What the system does for each
operation follows, from the x86-64 run.
`library_costs.py report` writes these tables from the runs'
`results.json` under compiler/tests/measure/library-runs/.

| part | operation | stated size | Landin µs | reference | reference µs | × (AMD EPYC-Milan Processor) | × (Cortex-X925) |
|---|---|---|---:|---|---:|---:|---:|
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 3,557 | memcpy and __builtin_bswap32, as C reads one | 76.9 | 46.24 | 9.03 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 6,300 | unsigned __int128 multiplication | 428 | 14.71 | 10.92 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 37,719 | klib khash kh_put, kh_del | 5,535 | 6.81 | 9.97 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 11,090 | klib khash (KHASH_MAP_INIT_INT64) | 2,309 | 4.80 | 6.91 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,567 | __builtin_popcountll at -march=native | 327 | 4.79 | 2.15 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 6,979 | klib khash kh_get | 1,489 | 4.69 | 4.89 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 6,285 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 1,708 | 3.68 | 2.48 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,521 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,267 | 3.57 | 3.10 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 2,707 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 884 | 3.06 | 5.69 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 3,401 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 1,232 | 2.76 | 2.93 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 16,351 | none in a library: the plain C LEB128 loops | 6,447 | 2.54 | 2.41 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 19,748 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,812 | 2.53 | 2.03 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,651 | glibc malloc and free | 1,508 | 2.42 | 3.60 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 12,723 | none in a library: a plain C free list threaded through the free slots | 5,413 | 2.35 | 3.62 |
| data | `random-normal` | sum of 200,000 normal draws | 6,008 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 2,765 | 2.17 | 3.21 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 9,453 | klib khash kh_get (KHASH_MAP_INIT_STR) | 4,907 | 1.93 | 2.09 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 10,527 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 6,337 | 1.66 | 2.67 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 14,512 | C qsort with a comparison function | 10,160 | 1.43 | 1.36 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 7,957 | C++ std::vector push_back without reserve | 6,066 | 1.31 | 1.37 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 5,424 | C++ std::sort | 5,876 | 0.92 | 0.67 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 5,922 | C++ std::sort | 7,504 | 0.79 | 0.99 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 10,900 | SipHash reference C implementation of the word's 8 little-endian bytes | 14,064 | 0.78 | 0.64 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 3,443 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 5,410 | 0.64 | 0.90 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,892 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 3,272 | 0.58 | 0.87 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,612 | C++ std::vector<uint8_t>::insert at the end | 3,683 | 0.44 | 0.53 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 2,360 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — | — |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 1,462 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 274 | 5.33 | 3.38 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 3,578 | none: a plain C loop | 939 | 3.81 | 2.41 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 785 | OpenBLAS LAPACKE_sgesv | 230 | 3.41 | 3.68 |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 5,969 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,966 | 3.04 | 3.29 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 7,520 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 2,758 | 2.73 | 3.03 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 454 | OpenBLAS LAPACKE_dpotrf 'L' | 178 | 2.55 | 3.76 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,907 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,578 | 2.48 | 2.79 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 1,059 | OpenBLAS LAPACKE_dgesv | 434 | 2.44 | 3.74 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 898 | OpenBLAS cblas_sgemm | 382 | 2.35 | 1.92 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 9,380 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 4,158 | 2.26 | 2.76 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 2,423 | OpenBLAS LAPACKE_dgeqrf | 1,167 | 2.08 | 3.44 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 5,245 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,555 | 2.05 | 1.68 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 5,017 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,489 | 2.02 | 2.07 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,294 | OpenBLAS LAPACKE_dgels 'N' | 688 | 1.88 | 2.59 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 1,396 | OpenBLAS cblas_dgemm | 757 | 1.84 | 1.83 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 1,901 | GSL gsl_spblas_dgemv on CSR | 1,085 | 1.75 | 1.74 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 4,702 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,831 | 1.66 | 1.48 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 2,652 | none: a plain C loop | 1,800 | 1.47 | 2.89 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,582 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 13,971 | 0.33 | 0.45 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 3,734 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 503 | 7.42 | 3.39 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 5,856 | GSL gsl_cdf_ugaussian_P | 1,129 | 5.19 | 5.72 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 204 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 45.5 | 4.48 | 5.85 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 7,478 | GSL gsl_cdf_gamma_P | 2,018 | 3.71 | 3.98 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 272 | GSL gsl_cdf_tdist_Pinv | 84.7 | 3.22 | 2.79 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 3,561 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 1,303 | 2.73 | 3.00 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 8,189 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 3,119 | 2.63 | 2.39 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 3,226 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 1,268 | 2.54 | 3.03 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 2,724 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 1,297 | 2.10 | 2.02 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 950 | none in GSL: a plain C loop over the same compressed rows | 531 | 1.79 | 1.59 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 4,125 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 2,628 | 1.57 | 1.52 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 797 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 576 | 1.38 | 3.15 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,469 | none in FFTW or GSL: a plain C loop, the direct form | 1,935 | 1.28 | 1.38 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 538 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 455 | 1.18 | 1.35 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 698 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 642 | 1.09 | 2.74 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 482 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 507 | 0.95 | 2.21 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 12,448 | GSL gsl_spline_eval with a gsl_interp_accel | 14,261 | 0.87 | 1.05 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 3,502 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 4,170 | 0.84 | 0.92 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 3,132 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 5,447 | 0.57 | 0.10 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 3,495 | GSL gsl_multifit_linear on the features after a column of ones | 6,446 | 0.54 | 0.50 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,704 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 3,270 | 0.52 | 0.54 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 4,373 | GSL gsl_stats_float_variance | 16,582 | 0.26 | 0.02 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 2,966 | GSL gsl_fit_linear | 11,456 | 0.26 | 0.26 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 4,156 | GSL gsl_stats_variance | 16,411 | 0.25 | 0.02 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 462 | none in GSL: a plain C brute-force loop | 14,106 | 0.03 | 0.08 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 142 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 18.3 | 7.72 | 11.54 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 373 | GMP mpz_mul | 73.2 | 5.09 | 4.72 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 2,960 | openlibm cexp | 691 | 4.28 | 3.23 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 969 | GMP mpz_get_str base 10 into a buffer made once | 227 | 4.26 | 4.44 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 248 | GMP mpz_tdiv_qr | 64 | 3.87 | 3.53 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 115 | GMP mpz_gcd | 30.6 | 3.76 | 3.17 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 868 | GMP mpz_powm | 250 | 3.47 | 2.84 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 1,640 | openlibm expf | 532 | 3.08 | 2.23 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 949 | GSL gsl_sf_beta_inc | 317 | 3.00 | 3.06 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 3,458 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 1,291 | 2.68 | 2.56 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 2,929 | openlibm cexpf | 1,143 | 2.56 | 3.31 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,758 | openlibm exp | 854 | 2.06 | 2.03 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 3,367 | openlibm sin | 1,678 | 2.01 | 1.45 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 3,509 | GSL gsl_cheb_init, its series made once before the reps | 2,283 | 1.54 | 1.94 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 2,446 | openlibm sinf | 1,630 | 1.50 | 1.64 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,666 | GSL gsl_sf_gamma_inc_P | 1,216 | 1.37 | 1.69 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 5,479 | openlibm pow | 4,168 | 1.31 | 2.36 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 181 | C99 double complex `/` (libgcc __divdc3) | 141 | 1.28 | 2.67 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 780 | openlibm log | 635 | 1.23 | 2.17 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 698 | GSL gsl_poly_eval | 698 | 1.00 | 1.40 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 3,038 | GSL gsl_sf_bessel_Jnu | 3,928 | 0.77 | 0.91 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 23,103 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 3,235 | 7.14 | 4.01 |
| text | `regex-level@pcre2` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,846 | PCRE2 10.47 pcre2_match with its JIT | 266 | 6.94 | 4.07 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 3,731 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 560 | 6.66 | 3.72 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 10,307 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 1,562 | 6.60 | 2.20 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,403 | PCRE2 10.47 pcre2_match with its JIT | 1,092 | 5.87 | 5.28 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 54.9 | RE2 2025-11-05, the RE2 constructor | 12.6 | 4.34 | 4.85 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 54.9 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 19.2 | 2.86 | 3.42 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 13,640 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 4,788 | 2.85 | 2.56 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 13,203 | ICU 78 ucasemap_utf8ToLower, root locale | 5,427 | 2.43 | 3.27 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 12,996 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 5,536 | 2.35 | 3.17 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,518 | none in libc: a memmem and memcpy loop into a buffer made once | 668 | 2.27 | 3.68 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 12,202 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 5,586 | 2.18 | 2.33 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 10,307 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,752 | 2.17 | 1.87 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 12,639 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 5,927 | 2.13 | 3.48 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 5,247 | ICU 78 u_strFromUTF8 | 2,479 | 2.12 | 2.55 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 13,270 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 6,271 | 2.12 | 2.81 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 175 | glibc memchr, in a loop | 83.6 | 2.09 | 1.16 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,403 | RE2 2025-11-05 RE2::Match, in a loop | 3,134 | 2.04 | 1.87 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 4,135 | ICU 78 u_strToUTF8 | 2,049 | 2.02 | 2.38 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 14,485 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 7,229 | 2.00 | 2.07 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 693 | glibc memmem, in a loop | 359 | 1.93 | 2.24 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 32,412 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 17,078 | 1.90 | 1.42 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 12,220 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 6,489 | 1.88 | 2.25 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 23,103 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 12,828 | 1.80 | 1.96 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 25,686 | RE2 2025-11-05 RE2::Match, in a loop | 14,301 | 1.80 | 1.81 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 26,148 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 15,249 | 1.71 | 1.45 |
| text | `regex-level` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,846 | RE2 2025-11-05 RE2::Match, in a loop | 1,126 | 1.64 | 1.31 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 3,204 | glibc strtoll | 2,480 | 1.29 | 1.52 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 10,005 | glibc strtod | 11,551 | 0.87 | 0.87 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 4,220 | glibc snprintf "%lld\n" | 5,732 | 0.74 | 0.73 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 17,103 | glibc snprintf "%.17g\n" | 25,005 | 0.68 | 0.58 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 25,686 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 45,363 | 0.57 | 0.51 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0.043 | 1% | 0 | 0 | 0 | 0.043 | 0% |
| data | `map-remove-u64` | 3 | 0 | 0 | 294 | 3% | 0.25 | 0.25 | 4.38 | 468 | 18% |
| data | `map-count-u64` | 0.84 | 0 | 0 | 47.8 | 1% | 0.08 | 0.08 | 3.84 | 220 | 20% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `zone-allocate` | 0.415 | 0.049 | 0 | 14.8 | 5% | 0.244 | 0.244 | 0 | 80 | 11% |
| data | `arena-allocate` | 0 | 0 | 0 | 7.12 | 2% | 0 | 0 | 0 | 3.24 | 5% |
| data | `random-next` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 4% |
| data | `bits-uleb128` | 0 | 0 | 0 | 43.4 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `map-count-bytes` | 1.29 | 0 | 0 | 106 | 2% | 0.143 | 0.143 | 3.71 | 220 | 4% |
| data | `heap-allocate-free` | 0.159 | 0 | 0 | 2.54 | 1% | 0 | 0 | 0.061 | 2.28 | 3% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.75 | 1% | 0 | 0 | 0 | 2.67 | 1% |
| data | `random-normal` | 0 | 0 | 0 | 0.038 | 0% | 0 | 0 | 0 | 0.075 | 3% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 3% |
| data | `random-shuffle` | 0 | 0 | 0 | 0.034 | 0% | 0 | 0 | 0 | 0.103 | 0% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.143 | 0% | 0.048 | 0.048 | 0.048 | 18.5 | 0% |
| data | `vec-push-u64` | 0.194 | 0 | 0.306 | 42.8 | 3% | 0.194 | 0.194 | 7.78 | 1.91e+03 | 69% |
| data | `sort-u64` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.018 | 0% |
| data | `sort-f64` | 0 | 0 | 0 | 0.078 | 0% | 0 | 0 | 0 | 0.02 | 1% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `region-allocate` | 2.01 | 0 | 0 | 32.2 | 2% | 0.057 | 0.057 | 29.8 | 1.29e+03 | 41% |
| data | `tree-build` | 0.026 | 0 | 0.073 | 7.99 | 1% | 0.04 | 0.04 | 6.95 | 1.31e+03 | 75% |
| data | `vec-append-bytes` | 0.045 | 0 | 0.056 | 3.54 | 1% | 0.028 | 0.028 | 6.97 | 1.01e+03 | 50% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0.005 | 0 | 0 | 7% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0.012 | 0 | 0 | 0% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.013 | 0% | 0.003 | 0 | 0 | 0.189 | 0% |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.137 | 0% | 0.02 | 0.039 | 0 | 2.33 | 2% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.225 | 0% | 0.05 | 0.05 | 0.025 | 10.1 | 4% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.009 | 0% | 0.002 | 0.002 | 0 | 0.219 | 3% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.017 | 0% | 0.003 | 0.003 | 0 | 0.507 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0 | 1% | 0.003 | 0.003 | 0 | 0.202 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.406 | 0% | 0.031 | 0.031 | 0 | 2.16 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.055 | 0% | 0.008 | 0.008 | 0 | 1.34 | 3% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0.019 | 1% | 0 | 0 | 0 | 0.019 | 3% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.1 | 1% | 0.017 | 0.017 | 0 | 2.8 | 0% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.031 | 0% | 0.004 | 0.004 | 0 | 0.397 | 3% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.026 | 0% | 0.004 | 0.009 | 0 | 0.622 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.006 | 7% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0.047 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0.008 | 1% | 0 | 0 | 0 | 0 | 2% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0.03 | 0% | 0.015 | 0.015 | 0 | 1.04 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.207 | 1% | 0 | 0 | 0 | 0.122 | 0% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.058 | 0% | 0 | 0 | 0 | 0.173 | 7% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0.047 | 0% | 0 | 0 | 0 | 0.279 | 1% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.012 | 4% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.067 | 0% | 0 | 0 | 0 | 0.1 | 0% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.054 | 0% | 0 | 0 | 0 | 0.189 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.062 | 3% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.982 | 0% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0 | 0.368 | 2% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0.068 | 0% | 0 | 0 | 0 | 0.082 | 0% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.663 | 0% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.004 | 0% | 0.004 | 0.004 | 0.007 | 0.636 | 1% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.609 | 0% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.268 | 0% | 0 | 0 | 0 | 0.417 | 1% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0.035 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.064 | 0% | 0 | 0 | 0 | 0.021 | 1% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 0.102 | 1% | 0 | 0 | 0 | 3.26 | 1% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 0.017 | 1% | 0.023 | 0.023 | 5.96 | 756 | 38% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.052 | 1% | 0 | 0 | 0 | 0.906 | 0% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.048 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.015 | 10% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.021 | 0% | 0 | 0 | 0 | 0.021 | 6% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0 | 6% |
| numbers | `big-decimal` | 0.007 | 0 | 0 | 0.104 | 1% | 0 | 0 | 0 | 0.075 | 0% |
| numbers | `big-divide` | 0.002 | 0 | 0 | 0.015 | 0% | 0 | 0 | 0 | 0.013 | 5% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-power-modulo` | 0.009 | 0 | 0 | 0.145 | 0% | 0 | 0 | 0 | 0.02 | 2% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.005 | 4% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.025 | 4% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.019 | 1% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0.024 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.033 | 3% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0.023 | 0% | 0 | 0 | 0 | 0.035 | 0% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.025 | 1% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0.017 | 1% | 0 | 0 | 0 | 0.101 | 0% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.018 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.131 | 1% |
| text | `regex-replace@pcre2` | 0.071 | 0 | 0.571 | 15.8 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0.073 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-split` | 0 | 0 | 0 | 0.025 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0.2 | 1% | 0 | 0 | 0 | 0.033 | 8% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0.191 | 0% | 0 | 0 | 0 | 0 | 7% |
| text | `regex-compile` | 0.002 | 0 | 0 | 0.026 | 0% | 0 | 0 | 0 | 0.001 | 4% |
| text | `regex-compile@pcre2` | 0.002 | 0 | 0 | 0.026 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| text | `locale-integer-de` | 0.136 | 0 | 0.318 | 4.59 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-lower` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.208 | 0% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.13 | 3% |
| text | `text-replace` | 0.005 | 0 | 0.041 | 1.27 | 1% | 0 | 0 | 0 | 0 | 2% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0.04 | 1% | 0 | 0 | 0 | 0.04 | 2% |
| text | `regex-captures` | 0 | 0 | 0 | 0.2 | 1% | 0 | 0 | 0 | 0.133 | 0% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.167 | 0% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 3% | 0 | 0 | 0 | 0.033 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 22 | 0% | 0 | 0 | 0 | 0.087 | 0% |
| text | `text-find-byte` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.002 | 3% |
| text | `regex-ip` | 0 | 0 | 0 | 0.191 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.143 | 1% |
| text | `text-find` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `locale-decimal-de` | 0.12 | 0 | 0.24 | 3.08 | 1% | 0 | 0 | 0 | 0.04 | 0% |
| text | `regex-replace` | 0.071 | 0 | 0.571 | 15.8 | 0% | 0.214 | 0.214 | 6.71 | 813 | 12% |
| text | `regex-variants` | 0 | 0 | 0 | 8.25 | 0% | 0 | 0 | 0 | 0.167 | 2% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.333 | 0% |
| text | `regex-level` | 0 | 0 | 0 | 0.073 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-format-i64` | 0.042 | 0 | 0.127 | 4.22 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-f64` | 0.118 | 0 | 0.529 | 30.3 | 1% | 0 | 0 | 0 | 0.176 | 0% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 8.25 | 0% | 0 | 0 | 0 | 0.167 | 1% |
