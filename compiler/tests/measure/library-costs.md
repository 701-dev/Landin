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

Two whole-library runs of 2026-12-19 at `97f8cef0398b` (with the new `wire`
and `crypto` parts, D6917; no library or compiler changes), Landin programs
built by its release `refine` at `--optimize=speed` (default `x86-64-v3` on
x86-64) and references with the pinned GCC 16.1 at `-O2 -march=native`.
Each measurement host built its release `refine` from a tarball of the same
`97f8cef0398b`-based tree in a fresh temporary git repository, so the
archived `results.json` files record those temporary tree commits
(`dd41c6b7` on x86-64, `d840bef0` on arm64) alongside the common source
base:

- **x86-64** ([report](library-runs/2026-12-19-x86-64/report.md)): a rented Hetzner Cloud
  CCX33 doing nothing else, eight dedicated vCPUs of an AMD EPYC Milan,
  Debian 13, every run on core 3; load average 1.04 when the library run
  ended.
- **arm64** ([report](library-runs/2026-12-19-arm64/report.md)): one Cortex-X925 core
  (core 9) of an otherwise idle arm64 workstation, in a container of the
  pinned environment; load average 1.94 before and 1.11 after.

Across all seven parts in both runs there are 155 primary rows (154 with
references and ratios, `cache-clean-cacheless` having no reference; 153
checked primary agreements, `text-format-f64` using `compare: none` by
design) and 21 agreeing second references (6 `@pcre2`, 14 `@wolfssl`, 1
`@libblake3`), with zero disagreements. The earlier whole-library baseline
runs of 2026-12-01 (`f3dc2649682d`) remain archived under
`library-runs/2026-12-01-*`.

## Each part against its references

The geometric mean of a part's multiples over its primary references (for
`crypto`, portable C without hardware acceleration; beside it, wolfSSL 5.9.1
over its 14 operations is 52.12 on x86-64 with AES-NI/SP ASM and 16.85 on
arm64 with `WOLFSSL_ARMASM_NO_HW_CRYPTO`, or 49.61 and 16.74 including
`libblake3` for BLAKE3):

| part | operations | x86-64 (19 Dec) | arm64 (19 Dec) | x86-64 (1 Dec) | arm64 (1 Dec) |
|---|---:|---:|---:|---:|---:|
| crypto (`core/sha2`, `sha3`, `blake3`, `hmac`, `chacha`, `gcm`, `curve25519`) | 15 | 10.85 | 12.53 | — | — |
| data (containers, `sort`, `cmp`, `bits`, `random`, allocators) | 25 | 2.29 | 2.26 | 4.72 | 4.00 |
| numbers (`core/math`, `complex`, `special`, `big`, `polynomial`) | 21 | 2.11 | 2.36 | 9.78 | 7.54 |
| text (`core/text`, `unicode`, `encoding`, `regex`, `locale`) | 26 | 1.89 | 2.01 | 5.00 | 4.59 |
| linear algebra (`numeric/dense`, `sparse`, `geometry`) | 19 | 1.72 | 2.07 | 4.65 | 3.82 |
| wire (`core/json`, `cbor`, `msgpack`, `csv`, `toml`, `data/xml`, `base64`, `hex`, `url`, `date`) | 23 | 1.25 | 1.66 | — | — |
| methods (`numeric/fourier` to `numeric/learn`) | 25 | 1.08 | 0.99 | 3.53 | 2.12 |

## The leading costs and whose they are

The operations at the head of the 2026-12-19 list, with what pays each
where it is known, by D4060: **R22** where the library's algorithm, data
layout or blocking pays it, so that a library item takes it; **R16** where
the code the compiler emits does; **unattributed** where neither has been
measured apart, which the item that takes the cost measures first. The
multiples are x86-64's and arm64's.

| operation | × x86-64 | × arm64 | whose | what pays it |
|---|---:|---:|---|---|
| `curve25519-ed-verify`, `curve25519-ed-sign` | 96.2, 86.5 (263–265 vs wolfSSL) | 78.2, 71.8 (85–106 vs wolfSSL) | R22 | `core/curve25519` represents field elements in 17 radix-2^16 `[17]u32` limbs (289 limb products per multiply) and computes scalar multiplies without precomputed basepoint tables or extended-coordinate doubling, where Monocypher uses 10-limb / 5-limb field arithmetic |
| `gcm-seal-256`, `gcm-open-128`, `gcm-seal-128` | 56.8, 51.7, 51.5 (1,094–1,419 vs wolfSSL AES-NI) | 90.1, 80.5, 76.8 (99–115 vs wolfSSL) | R22 | `core/gcm` runs byte-by-byte GF(2^8) AES and bit-by-bit 128-step GHASH per block, where BearSSL's portable C bitslices 4 AES blocks in 64-bit registers (`br_aes_ct64`) and uses 64-bit Karatsuba GHASH (`br_ghash_ctmul64`) |
| `bits-read-u32-big` | 44.4 | 8.93 | R22 and R16 | `bits.read_u32` reads a byte at a time through `read_raw`; GCC turns the C loop into wide loads and byte swaps, which no Landin backend does |
| `curve25519-x25519` | 27.8 (81.4 vs wolfSSL) | 21.6 (18.5 vs wolfSSL) | R22 | same 17-limb radix-2^16 field arithmetic in `core/curve25519/field.ldn` against Monocypher's compact limb representation |
| `bits-multiply-wide-u64` | 11.0 | 9.83 | R16 | portable 32-bit half-word product where no backend yet lowers the carry-complete 128-bit multiply instruction |
| `complex-multiply-f64` | 7.84 | 11.4 | R22 | NaN/infinity recovery path and register pressure around the four-multiply fast path against C99's inline `double complex *` |
| `learn-kmeans-f64` | 7.65 | 3.38 | R16 | plain inner distance loop against GCC's auto-vectorised C loop |
| `blake3-hash` | 4.76 (24.8 vs libblake3) | 6.99 (15.3 vs libblake3) | R22 and R16 | `core/blake3`'s `mix` and `compress` index `[16]u32` state arrays in loops rather than keeping the 16 state words in scalar locals |
| `hex-encode`, `hex-decode` | 4.00, 5.54 | 7.01, 4.31 | R22 | `strings/hex` decodes in two full passes (validation then decoding) and encodes byte-by-byte with bounds checks |
| `text-split` | 6.68 | 3.83 | R22 and R16 | byte-wise delimiter scan against glibc's SIMD `memchr` |
| `chacha-seal`, `chacha-open` | 6.47, 6.42 (23.9 vs wolfSSL) | 6.48, 6.49 (7.6 vs wolfSSL) | R22 | `core/chacha` calls `chacha_quarter` on indexed array slots and runs Poly1305 in small-limb loops |
| `map-remove-u64`, `map-count-u64` | 5.34, 4.05 | 6.36, 5.66 | R22 and R16 | probe and rehash overhead against klib `khash` |
| `xml-dom` | 5.02 | 6.29 | R22 | `core/data/xml` validates every UTF-8 scalar and XML name character per byte and copies text into a separate store, where `pugixml` parses in-place |
| `sha3-256`, `sha3-512` | 4.17, 3.85 (6.6–6.9 vs wolfSSL) | 6.19, 5.84 (13.1–13.5 vs wolfSSL) | R22 and R16 | `core/sha3` absorbs one byte at a time into `[25]u64` and runs Keccak-f[1600] over indexed array elements |
| `optimize-bfgs-f64` | 4.61 | 6.17 | unattributed | 64 variables; GSL's BFGS keeps no dense inverse Hessian |
| `distribution-normal-below-f64` | 4.98 | 5.71 | unattributed | |
| `random-next` | 2.99 | 5.64 | R16 | loop overhead and rotation lowering around xoshiro256** |
| `regex-compile` | 4.17 against RE2, 3.31 against PCRE2 | 4.95, 3.43 | R22 | NFA/DFA construction overhead (down from 120× on 1 Dec) |
| `base64-decode` | 3.40 | 4.46 | R22 | two-pass decode (`checked_digits` then decode) against libsodium's single-pass `sodium_base642bin` |

Every earlier 1 December leader above 15× (`complex-multiply-f64` 723×,
`distribution-student-t-quantile-f64` 151×, `regex-compile` 120×, `big-gcd`
110×, `complex-divide-f64` 86×, `unicode-nfc` 66×, `big-decimal` 35×,
`special-beta-lower-f64` 25×, `big-divide` 23×, `fourier-forward-f32` 22×,
`geometry-rotate-f32` 20×, `pool-allocate-free` 19×) is now at or below 11.4×
(arm64 `complex-multiply-f64` at 11.38×, most between 1× and 4×). In `wire`, zero-allocation streaming codecs beat
DOM-allocating C/C++ libraries (`cbor-write` 0.20× / 0.23×, `cbor-read`
0.26× / 0.35×, `toml-write` 0.30× / 0.50×, `base64-encode` 0.33× / 0.45×,
`date-format-rfc3339` 0.48× / 0.79×, `date-parse-rfc3339` 0.50× / 0.56×,
`msgpack-read` 0.49× / 1.03×, `json-write` 0.95× / 1.70×).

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

## Four numeric costs and the BFGS update, 2026-12-19

These ratios compare Landin with itself at `9d0bb1d74024`. The two
versions ran in alternating order on one core with the same compiler at
`--optimize=speed`. On the shared EPYC 7302 the figure is median user CPU
time over seven pairs, on the Cortex-X925 median elapsed time over eight.
The timed calls used a sixteenth and a sixth respectively of the repetition
counts in the whole-library runs above, rounded to the nearest positive
integer. At the full counts both versions gave the recorded Landin results
for all 25 `methods` operations and both `numbers` complex exponentials,
within each reference tolerance.

| Operation | x86-64 after / before | arm64 after / before |
|---|---:|---:|
| `learn-kmeans-f64` | 0.755 | 0.627 |
| `optimize-bfgs-f64` | 1.004 | 1.001 |
| `distribution-normal-below-f64` | 0.947 | 0.892 |
| `distribution-gamma-below-f64` | 0.535 | 0.550 |
| `complex-exp-f64` | 0.884 | 0.777 |
| `complex-exp-f32` | 0.800 | 0.821 |

On x86-64, nearest-centre search took 83% of the k-means samples.
On hosted targets with four contiguous features the search now loads
a sample once for all centres, preserving the order of addition and the first centre on a
tie. The BFGS update took 26% against matrix-vector multiplication's 52%.
Its three rank-one updates already share a pass that both backends
vectorize. Explicit groups of four cost 3.47 times as much for the whole
minimization on arm64 and saved nothing on x86-64, so the loop stands.

The standard normal needs no residual for subtracting zero and dividing
by one. In a separate test of the earlier 1.09 slowdown, replacing the
sign-mask XOR before `exp` with a sign-bit flip through a general register
at four placements of `exp` (0, 16, 32 and 48 bytes past alignment) gave
XOR over flip ratios of 1.030, 1.003, 1.013 and 1.014 on the EPYC 7302.
We record the earlier result as placement sensitive. The instruction
change alone did not reproduce it here.

Gamma was evaluating both regularized functions for each tail. It now
calls only the one requested, still applying the scale correction.
Complex exponential can multiply directly where the product exceeds
the smallest normal in magnitude. It keeps both scaling steps near
underflow, where rounding twice can make a difference.

The other `methods` operations showed no repeatable slowdown. Their
arm64 ratios lay within 0.7% of one. The x86-64 instruction counts
matched, and the two apparent increases above 5%, cascade filtering
and natural splines, measured 1.014 and 0.999 over eleven longer pairs.

## Stretch targets for the application libraries, 2026-12-22

The roadmap's items for compression, SQLite, script properties, X.509
and TLS carry only their first targets. The maintainer decided on
2026-12-21 that the further targets below are recorded here instead, as
the direction after those items, and are no item's exit criterion. Each
multiple is Landin's time over the named reference's, on both
measurement hosts, as in the table of every operation. A portable
wolfSSL built without assembly is the primary X.509 and TLS reference.
mbedTLS and BearSSL, the other C libraries a programmer reaches for,
verify no Ed25519 certificate, so their X.509 becomes comparable only
once ECDSA P-256 is supported.

| library | stretch target |
|---|---|
| compression | decoding within 1.5 times zlib and no slower than miniz; CRC-32 by carry-less multiplication under the library's CPU kernels; fixed level-1 encoding within 1.2 times zlib; the log's encoded size within 5% of zlib's default level, which needs a dynamic-Huffman encoder with 32 KiB lazy matching and is feature work in its own right; encoder state within 2 KiB at a 32 KiB window; the decoder's Thumb code within 1.2 times miniz's `tinfl` built by the pinned `arm-none-eabi-gcc -Os` |
| SQLite | inserts and the scan within 1.05 times raw C and point selects within 1.10; no allocator call for unprepared `execute` either; the wrapper within 8 KiB of `.text` on x86-64 at `size` |
| regex and Unicode | the regex operations' geometric mean within 1.2 times RE2 and regex-redux within 1.5 times C; normalization, case mapping and script lookup within 1.25 times ICU; Script and Script_Extensions tables within 12 KiB linked, as a two-stage table; a script-filtering caller within the 32 KiB reference at `speed/auto` as well as `size/auto` |
| X.509 | Ed25519 verification within 1.5 times Monocypher; the parser no slower than portable wolfSSL's; the parser within 4 KiB of Thumb and the parser with a compact curve within 20 KiB; `verify` within 2 KiB of stack beyond the caller's certificates |
| TLS | bulk transfer at 97% of the raw AEAD's throughput; ChaCha20-Poly1305 at parity with BearSSL's portable code, with a vector kernel under the library's CPU kernels; AES-128-GCM at parity with BearSSL's `ct64`, and AES-NI or the Armv8 cryptography extension behind the constant-time checks; handshakes within 3 times portable wolfSSL's rate; a firmware profile with 4 KiB records within 24 KiB a connection, so an RP2040 or ESP32 holds one; a client with X.509 within 48 KiB of flash |

## Every operation

Each part's operations from its largest multiple on x86-64 down, from
the whole-library runs of 2026-12-19 (`library-runs/2026-12-19-x86-64`
and `2026-12-19-arm64`), covering all seven parts (`crypto`, `data`,
`linalg`, `methods`, `numbers`, `text` and `wire`). The microseconds are
x86-64's; the last two columns are each run's multiple. What the system
does for each operation follows, from the x86-64 run.
`library_costs.py report` writes these tables from the runs'
`results.json` under compiler/tests/measure/library-runs/; the arm64
column header `× (unknown)` is the Cortex-X925 (core 9) of the arm64
workstation, whose container `/proc/cpuinfo` omits `model name`.

| part | operation | stated size | Landin µs | reference | reference µs | × (AMD EPYC-Milan Processor) | × (unknown) |
|---|---|---|---:|---|---:|---:|---:|
| crypto | `gcm-seal-128@wolfssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 32,186 | wolfSSL 5.9.1 wc_AesGcmEncrypt 128-bit (accelerated) | 22.7 | 1418.50 | 99.20 |
| crypto | `gcm-seal-256@wolfssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 44,671 | wolfSSL 5.9.1 wc_AesGcmEncrypt 256-bit (accelerated) | 37.5 | 1190.75 | 115.42 |
| crypto | `gcm-open-128@wolfssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 31,950 | wolfSSL 5.9.1 wc_AesGcmDecrypt 128-bit (accelerated) | 29.2 | 1093.77 | 99.55 |
| crypto | `curve25519-ed-sign@wolfssl` | 16 Ed25519 signatures over a 256-byte message | 113,533 | wolfSSL 5.9.1 wc_ed25519_sign_msg (accelerated) | 429 | 264.95 | 84.96 |
| crypto | `curve25519-ed-verify@wolfssl` | 16 Ed25519 verifications over a 256-byte message | 169,394 | wolfSSL 5.9.1 wc_ed25519_verify_msg (accelerated) | 645 | 262.68 | 106.12 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 169,394 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 1,760 | 96.23 | 78.24 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 113,533 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 1,312 | 86.53 | 71.76 |
| crypto | `curve25519-x25519@wolfssl` | 16 X25519 scalar multiplications | 32,481 | wolfSSL 5.9.1 wc_curve25519_shared_secret_ex (accelerated) | 399 | 81.42 | 18.47 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 44,671 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 787 | 56.80 | 90.07 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 31,950 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 618 | 51.73 | 80.53 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 32,186 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 625 | 51.51 | 76.81 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 32,481 | Monocypher 4.0.3 crypto_x25519 (portable C) | 1,167 | 27.84 | 21.57 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 508 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 20.4 | 24.84 | 15.28 |
| crypto | `chacha-seal@wolfssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 936 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Encrypt (accelerated) | 39.2 | 23.91 | 7.63 |
| crypto | `chacha-open@wolfssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 934 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Decrypt (accelerated) | 39.2 | 23.85 | 7.62 |
| crypto | `hmac-sha256@wolfssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 498 | wolfSSL 5.9.1 wc_Hmac (WC_SHA256, accelerated) | 41 | 12.15 | 2.05 |
| crypto | `sha2-256@wolfssl` | SHA-256 of 64 KiB (65,536 bytes) | 487 | wolfSSL 5.9.1 wc_Sha256 (accelerated) | 40.3 | 12.06 | 2.06 |
| crypto | `sha3-256@wolfssl` | SHA3-256 of 64 KiB (65,536 bytes) | 1,289 | wolfSSL 5.9.1 wc_Sha3_256 (accelerated) | 188 | 6.87 | 13.47 |
| crypto | `sha3-512@wolfssl` | SHA3-512 of 64 KiB (65,536 bytes) | 2,344 | wolfSSL 5.9.1 wc_Sha3_512 (accelerated) | 354 | 6.61 | 13.05 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 936 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 145 | 6.47 | 6.48 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 934 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 146 | 6.42 | 6.49 |
| crypto | `hmac-sha512@wolfssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 412 | wolfSSL 5.9.1 wc_Hmac (WC_SHA512, accelerated) | 78.6 | 5.24 | 4.25 |
| crypto | `sha2-512@wolfssl` | SHA-512 of 64 KiB (65,536 bytes) | 411 | wolfSSL 5.9.1 wc_Sha512 (accelerated) | 78.4 | 5.24 | 4.29 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 508 | portable C BLAKE3 (scalar compression, no SIMD) | 107 | 4.76 | 6.99 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 1,289 | libtomcrypt 1.18.2 sha3_256 (portable C) | 309 | 4.17 | 6.19 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 2,344 | libtomcrypt 1.18.2 sha3_512 (portable C) | 609 | 3.85 | 5.84 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 411 | BearSSL 0.6 br_sha512 (portable C) | 150 | 2.74 | 2.95 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 412 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 153 | 2.69 | 2.96 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 498 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 242 | 2.06 | 2.16 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 487 | BearSSL 0.6 br_sha256 (portable C) | 240 | 2.02 | 2.16 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 3,494 | memcpy and __builtin_bswap32, as C reads one | 78.6 | 44.43 | 8.93 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 5,109 | unsigned __int128 multiplication | 466 | 10.97 | 9.83 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 29,720 | klib khash kh_put, kh_del | 5,561 | 5.34 | 6.36 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,546 | __builtin_popcountll at -march=native | 335 | 4.61 | 1.98 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 9,105 | klib khash (KHASH_MAP_INIT_INT64) | 2,250 | 4.05 | 5.66 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 6,638 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 1,759 | 3.77 | 2.44 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,690 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,326 | 3.54 | 2.87 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 2,608 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 872 | 2.99 | 5.64 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 4,303 | klib khash kh_get | 1,449 | 2.97 | 4.53 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 15,713 | klib khash kh_get (KHASH_MAP_INIT_STR) | 5,503 | 2.86 | 1.90 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 3,460 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 1,224 | 2.83 | 2.63 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,918 | glibc malloc and free | 1,494 | 2.62 | 3.56 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 17,052 | none in a library: the plain C LEB128 loops | 6,695 | 2.55 | 2.43 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 13,773 | none in a library: a plain C free list threaded through the free slots | 5,578 | 2.47 | 3.63 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 18,844 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,984 | 2.36 | 1.81 |
| data | `random-normal` | sum of 200,000 normal draws | 5,747 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 2,784 | 2.06 | 3.15 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 9,903 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 6,250 | 1.58 | 2.62 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 14,404 | C qsort with a comparison function | 9,945 | 1.45 | 1.35 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 7,787 | C++ std::vector push_back without reserve | 6,200 | 1.26 | 1.19 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 5,324 | C++ std::sort | 6,008 | 0.89 | 0.67 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 10,758 | SipHash reference C implementation of the word's 8 little-endian bytes | 13,846 | 0.78 | 0.64 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 5,626 | C++ std::sort | 7,449 | 0.76 | 0.99 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 3,841 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 5,672 | 0.68 | 0.88 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,947 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 3,295 | 0.59 | 0.78 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,572 | C++ std::vector<uint8_t>::insert at the end | 3,676 | 0.43 | 0.60 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 2,418 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — | — |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 6,195 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,948 | 3.18 | 3.27 |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 748 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 267 | 2.80 | 3.38 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 629 | OpenBLAS LAPACKE_sgesv | 232 | 2.71 | 2.65 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 2,564 | none: a plain C loop | 1,000 | 2.56 | 2.32 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 449 | OpenBLAS LAPACKE_dpotrf 'L' | 183 | 2.45 | 2.90 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,874 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,599 | 2.42 | 2.78 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 6,481 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 2,808 | 2.31 | 2.55 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 8,673 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 4,071 | 2.13 | 2.48 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 915 | OpenBLAS LAPACKE_dgesv | 441 | 2.08 | 2.81 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,315 | OpenBLAS LAPACKE_dgels 'N' | 690 | 1.91 | 2.37 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 2,218 | OpenBLAS LAPACKE_dgeqrf | 1,185 | 1.87 | 2.77 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 4,432 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,474 | 1.79 | 1.95 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 2,049 | GSL gsl_spblas_dgemv on CSR | 1,289 | 1.59 | 1.78 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 2,713 | none: a plain C loop | 1,761 | 1.54 | 2.95 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 442 | OpenBLAS cblas_sgemm | 387 | 1.14 | 1.18 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 2,884 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,556 | 1.13 | 1.69 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,099 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,762 | 1.12 | 1.48 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 781 | OpenBLAS cblas_dgemm | 751 | 1.04 | 1.24 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,606 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 13,706 | 0.34 | 0.44 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 3,710 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 485 | 7.65 | 3.38 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 5,998 | GSL gsl_cdf_ugaussian_P | 1,204 | 4.98 | 5.71 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 206 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 44.7 | 4.61 | 6.17 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 7,438 | GSL gsl_cdf_gamma_P | 2,137 | 3.48 | 3.94 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 4,446 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 1,298 | 3.42 | 3.83 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 261 | GSL gsl_cdf_tdist_Pinv | 87.9 | 2.97 | 2.81 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 3,257 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 1,258 | 2.59 | 3.04 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 7,864 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 3,056 | 2.57 | 2.31 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 2,495 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 1,316 | 1.90 | 2.03 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 986 | none in GSL: a plain C loop over the same compressed rows | 620 | 1.59 | 1.61 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,809 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 2,594 | 1.47 | 1.52 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 758 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 578 | 1.31 | 3.14 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,403 | none in FFTW or GSL: a plain C loop, the direct form | 1,876 | 1.28 | 1.36 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 520 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 447 | 1.16 | 1.33 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 675 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 615 | 1.10 | 2.75 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 490 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 488 | 1.01 | 2.22 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 12,947 | GSL gsl_spline_eval with a gsl_interp_accel | 13,877 | 0.93 | 1.03 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 3,412 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 4,090 | 0.83 | 0.94 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 3,097 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 5,501 | 0.56 | 0.10 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 3,430 | GSL gsl_multifit_linear on the features after a column of ones | 6,385 | 0.54 | 0.50 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,674 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 3,230 | 0.52 | 0.50 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 3,184 | GSL gsl_fit_linear | 11,438 | 0.28 | 0.26 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 2,014 | GSL gsl_stats_float_variance | 16,324 | 0.12 | 0.02 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 1,990 | GSL gsl_stats_variance | 16,375 | 0.12 | 0.02 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 427 | none in GSL: a plain C brute-force loop | 13,846 | 0.03 | 0.08 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 142 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 18.1 | 7.84 | 11.38 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 3,090 | openlibm cexp | 684 | 4.52 | 3.12 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 306 | GMP mpz_mul | 71.6 | 4.28 | 4.20 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 204 | GMP mpz_tdiv_qr | 63.1 | 3.23 | 3.12 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 1,639 | openlibm expf | 528 | 3.11 | 2.21 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 942 | GSL gsl_sf_beta_inc | 313 | 3.01 | 3.06 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 738 | GMP mpz_powm | 246 | 3.00 | 2.34 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 609 | GMP mpz_get_str base 10 into a buffer made once | 214 | 2.85 | 3.09 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 3,397 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 1,269 | 2.68 | 2.54 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,744 | openlibm exp | 849 | 2.05 | 2.01 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 3,310 | openlibm sin | 1,645 | 2.01 | 1.46 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 2,054 | openlibm cexpf | 1,127 | 1.82 | 3.30 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 50.6 | GMP mpz_gcd | 30.6 | 1.66 | 1.38 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 3,439 | GSL gsl_cheb_init, its series made once before the reps | 2,250 | 1.53 | 1.77 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 2,440 | openlibm sinf | 1,607 | 1.52 | 1.67 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,616 | GSL gsl_sf_gamma_inc_P | 1,197 | 1.35 | 1.69 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 179 | C99 double complex `/` (libgcc __divdc3) | 138 | 1.30 | 2.66 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 5,313 | openlibm pow | 4,276 | 1.24 | 2.36 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 761 | openlibm log | 627 | 1.21 | 2.17 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 679 | GSL gsl_poly_eval | 680 | 1.00 | 1.41 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 3,037 | GSL gsl_sf_bessel_Jnu | 3,882 | 0.78 | 0.90 |
| text | `regex-level@pcre2` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,771 | PCRE2 10.47 pcre2_match with its JIT | 253 | 7.01 | 4.12 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 3,663 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 548 | 6.68 | 3.83 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 9,569 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 1,482 | 6.46 | 3.90 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 20,516 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 3,179 | 6.45 | 4.06 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,085 | PCRE2 10.47 pcre2_match with its JIT | 1,065 | 5.71 | 4.39 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 51.3 | RE2 2025-11-05, the RE2 constructor | 12.3 | 4.17 | 4.95 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 51.3 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 18.8 | 2.73 | 3.41 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 12,656 | ICU 78 ucasemap_utf8ToLower, root locale | 5,135 | 2.46 | 3.31 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 12,502 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 5,361 | 2.33 | 3.11 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 793 | glibc memmem, in a loop | 354 | 2.24 | 2.24 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,512 | none in libc: a memmem and memcpy loop into a buffer made once | 675 | 2.24 | 3.76 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 12,527 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 5,651 | 2.22 | 3.55 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 181 | glibc memchr, in a loop | 82.1 | 2.21 | 1.14 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 9,569 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,444 | 2.15 | 1.90 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 11,901 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 5,573 | 2.14 | 2.35 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 12,773 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 6,161 | 2.07 | 2.79 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,085 | RE2 2025-11-05 RE2::Match, in a loop | 2,941 | 2.07 | 1.93 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 4,105 | ICU 78 u_strToUTF8 | 2,015 | 2.04 | 2.39 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 14,117 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 7,068 | 2.00 | 2.09 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 4,942 | ICU 78 u_strFromUTF8 | 2,513 | 1.97 | 2.55 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 8,575 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 4,612 | 1.86 | 2.56 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 31,298 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 16,952 | 1.85 | 1.46 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 24,888 | RE2 2025-11-05 RE2::Match, in a loop | 13,787 | 1.81 | 1.82 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 11,036 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 6,272 | 1.76 | 2.28 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 25,042 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 14,942 | 1.68 | 1.48 |
| text | `regex-level` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,771 | RE2 2025-11-05 RE2::Match, in a loop | 1,077 | 1.64 | 1.38 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 20,516 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 13,121 | 1.56 | 2.08 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 3,138 | glibc strtoll | 2,480 | 1.27 | 1.53 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 10,086 | glibc strtod | 11,438 | 0.88 | 0.87 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 4,089 | glibc snprintf "%lld\n" | 5,643 | 0.72 | 0.72 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 16,949 | glibc snprintf "%.17g\n" | 24,610 | 0.69 | 0.58 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 24,888 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 43,598 | 0.57 | 0.51 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 18,401 | libsodium 1.0.22 sodium_hex2bin | 3,319 | 5.54 | 4.31 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 3,308 | pugixml 1.16 pugi::xml_document::load_buffer | 658 | 5.02 | 6.29 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,690 | libsodium 1.0.22 sodium_bin2hex | 423 | 4.00 | 7.01 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 2,908 | Expat 2.8.2 XML_Parse | 844 | 3.44 | 2.75 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 20,904 | libsodium 1.0.22 sodium_base642bin | 6,146 | 3.40 | 4.46 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 2,875 | pugixml 1.16 pugi::xml_document::save (format_raw) | 1,033 | 2.78 | 2.71 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 5,698 | uriparser 1.0.2 uriParseSingleUriExA | 2,328 | 2.45 | 3.28 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 302 | msgpack-c 7.0.1 msgpack_pack_* | 128 | 2.36 | 2.55 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,049 | handwritten C++ RFC 4180 streaming loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,037 | 1.98 | 3.29 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 1,016 | yyjson 0.12.0 yyjson_read | 550 | 1.85 | 2.76 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 1,976 | tomlplusplus 3.4.0 toml::parse | 1,247 | 1.58 | 2.18 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,191 | uriparser 1.0.2 uriAddBaseUriA | 2,883 | 1.45 | 2.22 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 2,265 | handwritten C++ RFC 4180 writer loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,619 | 1.40 | 1.49 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 6,726 | uriparser 1.0.2 uriEscapeExA | 6,296 | 1.07 | 1.64 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 3,437 | uriparser 1.0.2 uriUnescapeInPlaceExA | 3,375 | 1.02 | 1.44 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 453 | yyjson 0.12.0 yyjson_mut_write | 475 | 0.95 | 1.70 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 4,323 | cctz 2.5 cctz::parse | 8,685 | 0.50 | 0.56 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 517 | msgpack-c 7.0.1 msgpack_unpack_next | 1,045 | 0.49 | 1.03 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 4,742 | cctz 2.5 cctz::format | 9,917 | 0.48 | 0.79 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 1,212 | libsodium 1.0.22 sodium_bin2base64 | 3,653 | 0.33 | 0.45 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 38.6 | tomlplusplus 3.4.0 toml::table serialization | 130 | 0.30 | 0.50 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 553 | libcbor 0.14.0 cbor_load | 2,161 | 0.26 | 0.35 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 415 | libcbor 0.14.0 cbor_serialize | 2,031 | 0.20 | 0.23 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| crypto | `gcm-seal-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 2.5 | 100% |
| crypto | `gcm-seal-256@wolfssl` | 0 | 0 | 0 | 0.143 | 0% | 0 | 0 | 0 | 3.43 | 0% |
| crypto | `gcm-open-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 2.5 | 0% |
| crypto | `curve25519-ed-sign@wolfssl` | 0 | 0 | 0 | 1.33 | 0% | 0 | 0 | 0 | 2.67 | 0% |
| crypto | `curve25519-ed-verify@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 6 | 52% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.5 | 77% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 1.33 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-x25519@wolfssl` | 0 | 0 | 0 | 0.3 | 0% | 0 | 0 | 0 | 0.5 | 50% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0.143 | 0% | 0 | 0 | 0 | 3.29 | 7% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.3 | 0% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.7 | 0% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0.3 | 0% | 0 | 0 | 0 | 0.1 | 0% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| crypto | `chacha-seal@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.077 | 55% |
| crypto | `chacha-open@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.078 | 36% |
| crypto | `hmac-sha256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 15% |
| crypto | `sha2-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 15% |
| crypto | `sha3-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.022 | 9% |
| crypto | `sha3-512@wolfssl` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0.023 | 0% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.052 | 0% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.059 | 0% |
| crypto | `hmac-sha512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 7% |
| crypto | `sha2-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0 | 5% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.033 | 0% |
| data | `map-remove-u64` | 3.22 | 0 | 0 | 339 | 1% | 0.222 | 0.222 | 4.44 | 469 | 8% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| data | `map-count-u64` | 0.75 | 0 | 0 | 27.2 | 1% | 0.062 | 0.062 | 3.88 | 220 | 12% |
| data | `zone-allocate` | 0.447 | 0.053 | 0 | 16 | 5% | 0.263 | 0.263 | 0 | 93.1 | 16% |
| data | `arena-allocate` | 0 | 0 | 0 | 3.28 | 3% | 0 | 0 | 0 | 3.28 | 5% |
| data | `random-next` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 2.42 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| data | `heap-allocate-free` | 0.173 | 0 | 0 | 2.77 | 0% | 0 | 0 | 0.067 | 2.48 | 0% |
| data | `bits-uleb128` | 0 | 0 | 0 | 13.4 | 0% | 0 | 0 | 0 | 0.056 | 0% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.739 | 0% | 0 | 0 | 0 | 2.83 | 0% |
| data | `map-count-bytes` | 1.39 | 0 | 0 | 77.4 | 0% | 0.154 | 0.154 | 3.69 | 220 | 4% |
| data | `random-normal` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `random-shuffle` | 0 | 0 | 0 | 0.1 | 1% | 0 | 0 | 0 | 0.067 | 0% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.143 | 0% | 0.048 | 0.048 | 0.048 | 18.6 | 0% |
| data | `vec-push-u64` | 0.194 | 0 | 0.306 | 42.8 | 1% | 0.194 | 0.194 | 7.78 | 1.93e+03 | 67% |
| data | `sort-u64` | 0 | 0 | 0 | 0.089 | 1% | 0 | 0 | 0 | 0.018 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0.071 | 0% | 0 | 0 | 0 | 0.036 | 0% |
| data | `sort-f64` | 0 | 0 | 0 | 0.056 | 1% | 0 | 0 | 0 | 0.019 | 1% |
| data | `region-allocate` | 2.2 | 0 | 0 | 35.3 | 3% | 0.062 | 0.062 | 29.8 | 1.28e+03 | 36% |
| data | `tree-build` | 0.029 | 0 | 0.079 | 9.21 | 0% | 0.043 | 0.043 | 6.95 | 1.32e+03 | 76% |
| data | `vec-append-bytes` | 0.045 | 0 | 0.056 | 3.58 | 1% | 0.028 | 0.028 | 6.97 | 991 | 48% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.229 | 0% | 0.021 | 0.021 | 0 | 2.5 | 0% |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 1.2 | 1% | 0 | 0 | 0 | 0.005 | 4% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.021 | 0% | 0.002 | 0.004 | 0 | 0.165 | 4% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 0.017 | 1% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.007 | 0% | 0.001 | 0.001 | 0 | 0.208 | 0% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.304 | 1% | 0.043 | 0.022 | 0.022 | 8.76 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.429 | 0% | 0.029 | 0.029 | 0 | 1.91 | 1% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.027 | 0% | 0.003 | 0.006 | 0 | 0.429 | 1% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.043 | 0% | 0.004 | 0.009 | 0 | 0.4 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.088 | 1% | 0.007 | 0.007 | 0 | 1.28 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.174 | 0% | 0.014 | 0 | 0 | 2.41 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0.013 | 1% | 0 | 0 | 0 | 0.006 | 2% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.005 | 0% | 0.002 | 0.003 | 0 | 0.103 | 2% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.056 | 1% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.013 | 1% | 0.003 | 0.003 | 0 | 0.365 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0.046 | 0% | 0.015 | 0.015 | 0 | 1.11 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.183 | 1% | 0 | 0 | 0 | 0.085 | 2% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.041 | 0% | 0 | 0 | 0 | 0.102 | 1% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0.049 | 1% | 0 | 0 | 0 | 0.293 | 0% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.104 | 0% | 0 | 0 | 0 | 0.164 | 1% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.053 | 1% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.128 | 0% | 0 | 0 | 0 | 0.256 | 0% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0.025 | 1% | 0 | 0 | 0 | 0 | 0% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.386 | 0% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0.026 | 1% | 0 | 0 | 0 | 0.064 | 0% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.658 | 2% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 0.025 | 0% | 0 | 0 | 0 | 0 | 2% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.002 | 0% | 0.003 | 0.003 | 0.007 | 0.618 | 0% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.585 | 3% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.259 | 1% | 0 | 0 | 0 | 0.423 | 0% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0.067 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.062 | 0% | 0 | 0 | 0 | 0.021 | 0% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 0.149 | 0% | 0 | 0 | 0 | 3.3 | 1% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 0.022 | 0% | 0.022 | 0.022 | 5.97 | 756 | 40% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.4 | 1% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.026 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0 | 6% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.018 | 0% | 0 | 0 | 0 | 0.018 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.01 | 4% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.016 | 1% | 0 | 0 | 0 | 0.022 | 4% |
| numbers | `big-power-modulo` | 0.007 | 0 | 0 | 0.125 | 0% | 0 | 0 | 0 | 0.012 | 1% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.069 | 0% | 0 | 0 | 0 | 0.048 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.044 | 0% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.034 | 2% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 4% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.023 | 0% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0.021 | 0% | 0 | 0 | 0 | 0.021 | 2% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.038 | 2% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0.002 | 1% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.133 | 0% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0.059 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-split` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0.194 | 0% | 0 | 0 | 0 | 0 | 6% |
| text | `regex-replace@pcre2` | 0.067 | 0 | 0.533 | 14.7 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-compile` | 0.002 | 0 | 0 | 0.026 | 1% | 0 | 0 | 0 | 0.001 | 0% |
| text | `regex-compile@pcre2` | 0.002 | 0 | 0 | 0.026 | 1% | 0 | 0 | 0 | 0.003 | 1% |
| text | `unicode-lower` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.167 | 0% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.208 | 2% |
| text | `text-find` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-replace` | 0.005 | 0 | 0.041 | 1.3 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 21.3 | 0% | 0 | 0 | 0 | 0.042 | 0% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-captures` | 0 | 0 | 0 | 0.194 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0.04 | 0% | 0 | 0 | 0 | 0.08 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.042 | 0% |
| text | `regex-ip` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 3% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.091 | 2% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 5% |
| text | `locale-integer-de` | 0.083 | 0 | 0.194 | 2.81 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 2% |
| text | `regex-variants` | 0 | 0 | 0 | 7.62 | 0% | 0 | 0 | 0 | 0.077 | 0% |
| text | `locale-decimal-de` | 0.111 | 0 | 0.222 | 2.85 | 1% | 0 | 0 | 0 | 0.074 | 0% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.25 | 2% |
| text | `regex-level` | 0 | 0 | 0 | 0.059 | 0% | 0 | 0 | 0 | 0.006 | 2% |
| text | `regex-replace` | 0.067 | 0 | 0.533 | 14.7 | 0% | 0.2 | 0.2 | 6.73 | 814 | 12% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.01 | 0% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0.031 | 0% | 0 | 0 | 0 | 0.031 | 0% |
| text | `text-format-i64` | 0.041 | 0 | 0.122 | 4.09 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-f64` | 0.111 | 0 | 0.5 | 28.6 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 7.62 | 0% | 0 | 0 | 0 | 0 | 1% |
| wire | `hex-decode` | 0 | 0 | 0 | 0.056 | 1% | 0 | 0 | 0 | 28.3 | 7% |
| wire | `xml-dom` | 0 | 0 | 0 | 0.011 | 0% | 0.011 | 0.011 | 6.99 | 201 | 56% |
| wire | `hex-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-read` | 0 | 0 | 0 | 0 | 0% | 0.01 | 0.01 | 0.021 | 0.763 | 5% |
| wire | `base64-decode` | 0 | 0 | 0 | 0.067 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-write` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 7.01 | 226 | 41% |
| wire | `url-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.019 | 0% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0.003 | 0.023 | 1% |
| wire | `csv-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| wire | `json-read` | 0 | 0 | 0 | 0 | 0% | 0.003 | 0.003 | 3.98 | 127 | 38% |
| wire | `toml-read` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0.046 | 1.16 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.014 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.869 | 0% |
| wire | `url-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0.005 | 0% | 0.005 | 0.005 | 4 | 154 | 55% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.014 | 1% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 83 | 150 | 48% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0.029 | 0.876 | 0% |
