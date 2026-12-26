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

The [x86-64 run](library-runs/2026-12-26-x86-64/report.md) and
[arm64 run](library-runs/2026-12-26-arm64/report.md) of 2026-12-26
used a release compiler built from `main` at `6882075bf`, with the
comparison programs of that tree. The two machines built the compiler in
temporary Git repositories, recorded as `bc7c36e0` and `79b2d36c` with the
same source digest. Both used the wolfSSL packages that `flake.lock` pins,
from `nix-packages` commit `124a3c7`. The x86-64 host was a dedicated
CCX33 with an AMD EPYC Milan, core 3. The arm64 host ran on core 9, a
Cortex-X925. Its CPU name in the raw report is `unknown`.

This is the first run of the whole library to include the corpora,
images, numerics and regex parts, which were timed separately on arm64
on 2026-12-24, and the first x86-64 figures for them. Each host ran 244
primary operations and 142 alternate comparisons. 235 primary operations
and 131 alternates agreed with their references. The other nine primary
operations and eleven alternates have no equality test: the encoders,
whose output differs from the reference's by design and is checked by a
round trip, `text-format-f64`, and `cache-clean-cacheless`, which has no
reference. Each program ran five times per repetition count on one core,
with Landin built for speed and the references at `-O2 -march=native`.

## Each part against its references

The geometric means use the 243 positive primary ratios. The
[December 22 x86-64](library-runs/2026-12-22-x86-64/report.md) and
[arm64](library-runs/2026-12-22-arm64/report.md) runs give the preceding
comparison, and the [December 19 x86-64](library-runs/2026-12-19-x86-64/report.md)
and [arm64](library-runs/2026-12-19-arm64/report.md) runs the one before.
A part with no figure for 2026-12-22 was not part of that run.

| part | x86-64, Dec 22 | x86-64 | arm64, Dec 22 | arm64 |
|---|---:|---:|---:|---:|
| compression | 20.19× | 1.10× | 21.80× | 1.37× |
| corpora | — | 0.98× | — | 1.09× |
| crypto | 9.56× | 2.23× | 11.51× | 2.80× |
| data | 2.15× | 2.13× | 2.23× | 2.20× |
| images | — | 1.23× | — | 1.56× |
| linalg | 1.73× | 1.74× | 2.07× | 2.08× |
| methods | 1.10× | 1.10× | 0.94× | 0.94× |
| numbers | 2.07× | 2.05× | 2.30× | 2.30× |
| numerics | — | 2.68× | — | 3.12× |
| regex | — | 1.65× | — | 1.29× |
| scripts | 1.80× | 0.87× | 1.65× | 0.91× |
| sql | 1.15× | 1.06× | 1.10× | 1.04× |
| text | 1.76× | 1.38× | 1.78× | 1.37× |
| tls | 19.05× | 2.12× | 16.58× | 1.85× |
| wire | 1.25× | 1.24× | 1.63× | 1.65× |
| x509 | 1.08× | 0.48× | 1.01× | 0.46× |

## The application programs since December 22

The seven operations that dominated the application programs' cost on
2026-12-22, with their multiples then and now:

| operation | × x86-64, Dec 22 | × x86-64 | × arm64, Dec 22 | × arm64 | what it measures |
|---|---:|---:|---:|---:|---|
| `crc32` | 205.43 | 1.73 | 308.28 | 2.00 | The gzip checksum of `core/compress` over the 1 MiB log, with no decoding. |
| `deflate-stored` | 105.01 | 1.18 | 111.58 | 3.11 | Decoding stored blocks, which need no Huffman decoding, so the stream and history handling alone. |
| `unicode-script-runs` | 3.66 | 0.43 | 3.08 | 0.52 | Counting Greek scalars by summing the lengths of Greek ranges. A single lookup stays at 0.98× and 1.26× ICU. |
| `sqlite-scan` | 1.41 | 1.13 | 1.20 | 1.03 | One scan of 8,192 integer rows through the generic driver, against C asking SQLite directly for each integer. Both use the same SQLite. |
| `x509-chain` | 77.25 | 4.40 | 76.02 | 4.44 | Verifying one Ed25519 leaf against one trusted root: 322 and 203 µs. Parsing the leaf alone takes 0.51 and 0.48 µs. |
| `tls-handshake` | 37.28 | 3.01 | 30.36 | 3.24 | Both TLS 1.3 peers, the key exchange, and the client's checks of the certificate and the handshake signature. |
| `tls-aes` | 74.25 | 1.81 | 35.17 | 1.03 | One 16 KiB AES-128-GCM record each way: 390 and 382 µs, against 352 and 348 µs predicted from one quarter of the raw 64 KiB seal and open. |

The last three multiples use portable wolfSSL. Its chain operation
checks the path without DNS matching. The trust operation scans a
one-root PEM in Landin. Against OpenSSL's preloaded store the lookup
takes 8.60× and 6.25× as long. [The measurement method](../../../docs/measurement.md#the-library)
describes the setup and timing boundaries.

Both machines encoded the 1,048,612-byte log in 473,698 bytes with
Landin, 412,954 with fixed level-1 zlib and 245,166 with default zlib;
on 2026-12-22 Landin's output was 635,366 bytes. The following figures
are bytes. The two script programs differ only in their choice of regex
options, so the difference also includes non-script Unicode tables. The
connected pair counts are retained storage for two peers, with OpenSSL's
BIO buffers included.

| measurement | x86-64 | arm64 |
|---|---:|---:|
| Lean regex image | 220,764 | 242,576 |
| Default regex image | 286,516 | 308,728 |
| Compression round trip, Landin code | 46,903 | 45,588 |
| Compression round trip, static miniz code | 35,461 | 36,432 |
| Landin stream pair | 99,744 | 99,744 |
| Portable wolfSSL pair | 127,077 | 127,077 |
| Dispatched wolfSSL pair | 128,469 | 127,077 |
| OpenSSL pair | 174,214 | 174,214 |

## X.509 parsing and refusals on December 23

On Linux, five runs per side on core 9 used the library from
`8f7a1bfd312e` and the speed setting. The x86-64 CPU was an AMD EPYC
7302 and the arm64 core was a Cortex-X925. The command was
`scripts/library_costs.py run --part crypto` with `--only` for
`x509-parse`, `x509-malformed` and `x509-trust`, and `--no-calls`.
Times are microseconds
per operation after subtracting setup. Each multiple divides Landin's
time by the reference time before rounding.

| Operation | Reference | x86-64 Landin | Reference | × | arm64 Landin | Reference | × |
|---|---|---:|---:|---:|---:|---:|---:|
| Parse leaf | portable wolfSSL | 1.43 | 3.87 | 0.37 | 0.474 | 1.97 | 0.24 |
| Refuse truncated leaf | portable wolfSSL | 0.0525 | 0.335 | 0.16 | 0.0216 | 0.127 | 0.17 |
| Find one root | OpenSSL | 1.51 | 0.137 | 11.05 | 0.336 | 0.0553 | 6.08 |

The timed refusal drops the last byte. In a separate counting build
all 371 shorter prefixes returned `malformed` before any signature
verification. The complete path passed with one verification.
Landin scans and decodes the PEM bundle on every lookup. OpenSSL
looks up the subject in a store loaded before the loop and compares
the certificate it finds.

## Regex and Unicode on December 23

These focused Linux runs compare the library at `e9a674103a35` with
`fc60f846d`. Each column gives Landin time divided by RE2 time for
regex and ICU time for Unicode. Both hosts used core 9, five runs per
side and operation, and `scripts/library_costs.py run --part text`
with `--only` for the operations below, `--seconds 0.1 --no-calls`.
All results agreed. The x86-64 host was a shared EPYC 7302, different
from the Milan above. The arm64 host used the same Cortex-X925.

| Operation | x86-64 before | x86-64 after | arm64 before | arm64 after |
|---|---:|---:|---:|---:|
| `regex-captures` | 1.92 | 0.49 | 1.59 | 0.39 |
| `regex-compile` | 3.12 | 1.41 | 4.40 | 1.87 |
| `regex-ip` | 2.07 | 0.73 | 1.35 | 0.49 |
| `regex-level` | 1.38 | 1.37 | 1.02 | 1.08 |
| `regex-replace` | 1.62 | 0.54 | 1.04 | 0.44 |
| `regex-script` | 1.56 | 1.37 | 1.13 | 1.14 |
| `regex-variants` | 1.83 | 1.43 | 1.28 | 1.27 |
| `unicode-fold` | 2.84 | 1.01 | 3.06 | 1.22 |
| `unicode-lower` | 2.83 | 1.03 | 3.23 | 1.24 |
| `unicode-nfc` | 1.96 | 1.74 | 2.30 | 1.91 |
| `unicode-nfd` | 1.89 | 1.45 | 2.03 | 1.89 |
| `unicode-script-lookup` | 0.97 | 0.97 | 1.26 | 1.27 |
| `unicode-script-runs` | 3.09 | 0.32 | 2.99 | 0.52 |

In the x86-64 cycle profile, the ASCII scan and UTF-8 decoding together
took 43% of folding time. Default lowercase and folding now buffer
ASCII, common two-byte mappings and Hangul together. Canonical
normalization takes ASCII starters and common combining marks directly.
Regex compilation spent time building tries, compacting instructions
and copying literal products. Separated ASCII runs can now use a direct
scan, and a single common prefix can stop literal expansion before an
alternation.

The primary Script trie takes 14,248 bytes. Script_Extensions adds
1,916 bytes of trie and 1,321 of offsets and values. The joint run
index takes 1,382 bytes, down from 1,789. Together these arrays take
18,867 bytes, down from 19,274, before alignment and excluding name
lookup. The hosted case and mark shortcuts add 2,048 and 224 bytes
respectively outside the script tables.

The [script filter](library/script_filter.ldn) compares the input's
primary Script with Greek alpha's. At `size/auto` on Cortex-M0 it
links just the primary trie. The firmware build report gives 15,016
bytes of flash out of 32,768, including startup and vectors. This
measures a direct property filter. The regex image pair above includes
the pattern compiler.

## Regex against the Rust crate and rebar's rows, 2026-12-24

The regex part of `scripts/library_costs.py`, new in this run, timed
`strings/regex` on the tree of `c47b92fb6` against the Rust `regex` crate
1.13.2 (rustc 1.97.1), RE2 2025-11-05 and PCRE2 10.47 with its JIT off
and on. It ran on core 9 of the Cortex-X925 workstation, five runs a
side, with the debug compiler building at `speed`. The machine built the
compiler in a temporary Git repository, recorded as `171d7ef1`. The run
is the [regex run](library-runs/2026-12-24-regex-arm64/report.md). The
workstation's 1-minute load was 1.16 before and 1.25 after. An earlier
run of `1f4b2aea2` was stopped unfinished when review changed the
programs. No x86-64 run was made.

All 76 pairs agreed exactly, at the small size before timing and at the
stated one. Each search's checksum holds every match's place, and the
replacement's holds its last rep's whole text. Times are microseconds per
rep. Every haystack is about one mebibyte, so 1,000 µs is about
1,050 MB/s. Each multiple is Landin's time over the reference's. The
part's mean, the primary one, is against Rust alone.

| Operation | Landin µs | Rust µs | × Rust | × RE2 | × PCRE2 | × PCRE2 JIT |
|---|---:|---:|---:|---:|---:|---:|
| `regex-compile` | 15.2 | 86.3 | 0.18 | 1.84 | 9.42 | 1.30 |
| `regex-variants` | 15,456 | 2,817 | 5.49 | 1.26 | 0.10 | 0.39 |
| `regex-ip` | 1,274 | 718 | 1.78 | 0.48 | 0.39 | 1.73 |
| `regex-captures` | 1,670 | 2,418 | 0.69 | 0.39 | 0.17 | 1.56 |
| `regex-level` | 1,078 | 356 | 3.03 | 1.08 | 1.83 | 7.20 |
| `regex-replace` | 4,333 | 4,440 | 0.98 | 0.43 | 1.16 | 2.28 |
| `regex-script` | 3,173 | 2,183 | 1.45 | 1.16 | 0.30 | 1.10 |
| `rebar-literal-en` | 58.8 | 30 | 1.96 | 1.31 | 0.79 | 2.42 |
| `rebar-literal-casei-en` | 2,048 | 107 | 19.20 | 1.48 | 1.35 | 2.51 |
| `rebar-literal-ru` | 1,707 | 30.9 | 55.29 | 0.84 | 0.38 | 58.43 |
| `rebar-literal-casei-ru` | 1,725 | 97.5 | 17.70 | 1.26 | 0.24 | 67.83 |
| `rebar-alternation-en` | 652 | 102 | 6.42 | 0.46 | 0.91 | 0.75 |
| `rebar-alternation-casei-en` | 1,779 | 363 | 4.90 | 1.25 | 0.30 | 1.11 |
| `rebar-alternation-ru` | 1,746 | 117 | 14.89 | 1.25 | 0.15 | 2.21 |
| `rebar-alternation-casei-ru` | 1,760 | 459 | 3.84 | 1.25 | 0.09 | 0.57 |
| `rebar-words-en` | 20,820 | 8,033 | 2.59 | 1.09 | 2.37 | 4.94 |
| `rebar-words-ru` | 131,903 | 48,126 | 2.74 | 10.05 | 14.02 | 31.78 |
| `rebar-letters-ru` | 4,247 | 2,748 | 1.55 | 1.12 | 0.52 | 1.68 |
| `rebar-capture-en` | 1,796 | 135 | 13.26 | 1.26 | 1.15 | 3.38 |
| geometric mean | | | 3.65 | 1.11 | 0.65 | 2.89 |

Landin compiles the four log patterns in 15.2 µs, 0.18 of the Rust
crate's time. Landin is furthest behind wherever a literal can be
searched for first, where Rust and PCRE2's JIT are quickest. Landin takes about 1,700 µs over the Russian prose for the plain
literal, the case-insensitive literal and both alternations alike. It
takes 2,048 µs for its case-insensitive English literal and 58.8 µs for
the plain one. Rust takes 31 µs for the Russian literal and
107 µs for the English case-insensitive one. The 55.29 and 19.20
multiples are the largest against Rust; against PCRE2's JIT the Russian
literals reach 58.43 and 67.83. `rebar-capture-en`, 13.26×, has
the surnames as a literal suffix. Against RE2 the part's mean is 1.11×
and only `rebar-words-ru` is far off, 10.05×. RE2 there matches a class
of letters, marks, digits and connectors and needs no `\b`. PCRE2's
interpreter is slower than Landin on 12 of the 19 operations.

The size programs compile and match one ASCII pattern. The figures are
allocated bytes, `.text` in parentheses. Rust's programs link the C
library dynamically, so their figures leave it out. Landin's include
everything.

| measurement | arm64 |
|---|---:|
| Landin, lean options | 233,412 (227,916) |
| Landin, default options | 299,564 (236,900) |
| Rust `regex`, `default-features = false` and `std` | 536,998 (385,672) |
| Rust `regex`, default features | 1,341,486 (619,880) |

## Earlier leading costs and whose they are

The operations at the head of the 2026-12-19 list, with what pays each
where it is known, by D4060: **R22** where the library's algorithm, data
layout or blocking pays it, so that a library item takes it; **R16** where
the code the compiler emits does; **unattributed** where neither has been
measured apart, which the item that takes the cost measures first. The
multiples are x86-64's and arm64's.

| operation | × x86-64 | × arm64 | whose | what pays it |
|---|---:|---:|---|---|
| `curve25519-ed-verify`, `curve25519-ed-sign` | 96.2, 86.5 (263–265 vs wolfSSL) | 78.2, 71.8 (85–106 vs wolfSSL) | R22 | the measured `core/curve25519` used 17 radix-2^15 limbs (289 limb products per multiply) against Monocypher’s 10-limb or 5-limb arithmetic |
| `gcm-seal-256`, `gcm-open-128`, `gcm-seal-128` | 56.8, 51.7, 51.5 (1,094–1,419 vs wolfSSL AES-NI) | 90.1, 80.5, 76.8 (99–115 vs wolfSSL) | R22 | `core/gcm` runs byte-by-byte GF(2^8) AES and bit-by-bit 128-step GHASH per block, where BearSSL's portable C bitslices 4 AES blocks in 64-bit registers (`br_aes_ct64`) and uses 64-bit Karatsuba GHASH (`br_ghash_ctmul64`) |
| `bits-read-u32-big` | 44.4 | 8.93 | R22 and R16 | `bits.read_u32` reads a byte at a time through `read_raw`; GCC turns the C loop into wide loads and byte swaps, which no Landin backend does |
| `curve25519-x25519` | 27.8 (81.4 vs wolfSSL) | 21.6 (18.5 vs wolfSSL) | R22 | same measured 17-limb radix-2^15 field arithmetic in `core/curve25519/field.ldn` against Monocypher's compact limb representation |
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

## Compression, 2026-12-22

These focused runs compare the wire operations at `9fe85c788` with
`46d44b3d4f5b` and zlib. Times are microseconds per operation.
The first two columns reproduce the December 22 whole-library runs.
The new comparisons use one core on a shared EPYC 7302 (the earlier
x86-64 run used Milan) and core 9 on the same arm64 system. Each
number is the median of three elapsed times, each less its own
zero-repetition run, divided by the repetition count. The Landin
programs used `--optimize=speed`. All six result checksums agreed with zlib.
Rerunning the starting tree on the same cores gave CRC-32 and
Adler-32 times of 56057 and 8936 µs on x86-64, 34455 and 3603 µs
on arm64. Even against the earlier whole-library times, both checksums
sped up by at least 16 times on each machine.

| Operation | Earlier x86-64 | Earlier arm64 | Repetitions | x86-64 | x86-64 zlib | arm64 | arm64 zlib |
|---|---:|---:|---:|---:|---:|---:|---:|
| `deflate-encode` | 15321 | 11590 | 30 | 11037 | 9767 | 6111 | 5099 |
| `deflate-decode` | 27655 | 22562 | 40 | 7626 | 3884 | 5390 | 2437 |
| `deflate-stored` | 9487 | 7292 | 400 | 202 | 110 | 175 | 63.8 |
| `gzip-small` | 8.43 | 9.34 | 120000 | 2.84 | 1.52 | 2.13 | 0.803 |
| `crc32` | 44225 | 34574 | 100 | 2682 | 250 | 2078 | 152 |
| `adler32` | 6029 | 3615 | 500 | 286 | 352 | 119 | 271 |

On the 1 MiB log the fixed encoder produced 473698 bytes, down from
635366 and 14.7% above zlib's 412954 at level 1 with `Z_FIXED`. The
hosted encoder spends 32 KiB each on input and match positions.
Firmware retains a 1 KiB chunk and 512 bytes of positions.

The two complete `size/auto` images below include the memory provider
and test code. `runtime/compress-window` decoded 2400 bytes across two
wraps of the 1024-byte history and refused a 1023-byte slice.
`runtime/library-shared-compress` encoded a repeated pair. Both ran
on the Cortex-M0 and SiFive E emulators. The decoder image exceeded
32 KiB flash at `none/off` on both.

| Target | Decoder flash | Decoder .text | Decoder stack observed | Encoder flash | Encoder .text | Encoder stack observed |
|---|---:|---:|---:|---:|---:|---:|
| Cortex-M0 | 16508 | 13728 | 3368 | 9856 | 7632 | 2672 |
| RV32IMAC | 16548 | 13828 | 3524 | 9944 | 7784 | 2684 |

## Compression on the Silesia corpus, 2026-12-24

The corpora part of `scripts/library_costs.py` timed the tree of
`7c1c423ed` on core 9 of the Cortex-X925 workstation, five runs a side,
with the debug compiler building at `speed`. The wire part's compression
operations ran on the tree of `ba569a753`, whose wire programs are the
same. Every decoded result agreed with its reference. Every stream
decoded back to its file, each checked whole by the decoder it was timed
with. The runs are the
[corpora run](library-runs/2026-12-24-corpora-arm64/report.md) and the
[compression run](library-runs/2026-12-24-compression-arm64/report.md). The workstation's
1-minute load stayed between 1.14 and 1.91 across the two runs and its
15-minute load between 2.6 and 4, so absolute times may carry some of
its other users' work. No x86-64
pair was run. The earlier x86-64 figures came from a shared machine,
and none of these is a dedicated machine's.

Each cell gives microseconds per operation and megabytes per second of
the file's own size. The decoders take zlib's level-6 stream of each
file: 3,871,628, 687,991 and 6,045,111 bytes.

| Decode | Landin | zlib 1.3.2 | zlib-ng 2.3.3 | libdeflate 1.25 | miniz 3.1.2 |
|---|---:|---:|---:|---:|---:|
| `dickens` | 57,705 (177) | 19,709 (517) | 11,950 (853) | 8,170 (1,248) | 19,357 (527) |
| `xml` | 11,028 (485) | 4,017 (1,331) | 2,416 (2,212) | 1,524 (3,507) | 3,969 (1,347) |
| `x-ray` | 104,209 (81) | 25,538 (332) | 18,554 (457) | 13,791 (614) | 22,074 (384) |

| Fixed-code encode | Landin | zlib level 1 `Z_FIXED` | miniz level 1 `MZ_FIXED` |
|---|---:|---:|---:|
| `dickens` | 84,339 (121) | 75,765 (135) | 78,054 (131) |
| `xml` | 19,945 (268) | 16,145 (331) | 22,253 (240) |
| `x-ray` | 64,406 (132) | 99,314 (85) | 94,809 (89) |

Decoding takes 2.75 to 4.08 times zlib's time and 2.78 to 4.72 times
miniz's. The gap is widest on `x-ray`, whose stream compresses least, to
71% of the file. On the server log's fixed codes it is 2.20 times
zlib's. The fixed encoder is within 1.24 times zlib's on every file. It
is faster on `x-ray`, where its output is 5% longer than zlib's.

Each file's encoded length in bytes:

| Encoder | `dickens` | `xml` | `x-ray` |
|---|---:|---:|---:|
| Landin, fixed codes | 6,991,740 | 1,414,576 | 7,759,274 |
| zlib level 1 `Z_FIXED` | 5,877,663 | 1,143,454 | 7,366,548 |
| miniz level 1 `MZ_FIXED` | 6,368,967 | 1,524,230 | 7,374,937 |
| zlib level 1 | 4,585,612 | 965,242 | 6,033,926 |
| zlib level 6 | 3,871,628 | 687,991 | 6,045,111 |
| zlib level 9 | 3,854,729 | 658,899 | 6,045,032 |
| zlib-ng level 1 | 6,023,619 | 1,183,173 | 7,872,339 |
| zlib-ng level 6 | 3,895,405 | 681,859 | 6,281,064 |
| libdeflate level 1 | 4,217,525 | 887,708 | 6,293,390 |
| libdeflate level 6 | 3,859,436 | 684,405 | 5,998,438 |
| libdeflate level 12 | 3,679,105 | 629,349 | 5,747,146 |

Landin's fixed output is 1.05 to 1.24 times zlib's fixed level 1. It is
1.29 to 1.52 times zlib's default level 1, and 1.28 to 2.06 times its
level 6. Coming within 1.25 times level 1 needs dynamic Huffman codes in
the encoder.

The same session reran the wire part's six compression operations on
the same tree. Landin took 5,974, 5,376, 176, 2.14, 2,082 and 118 µs for
`deflate-encode`, `deflate-decode`, `deflate-stored`, `gzip-small`,
`crc32` and `adler32`, against 6,111, 5,390, 175, 2.13, 2,078 and 119
µs in the December 22 arm64 column above. That is within 1% except
`deflate-encode`, 2.2% faster. zlib took 5,124, 2,443, 63.6, 0.804, 144
and 271 µs, against 5,099, 2,437, 63.8, 0.803, 152 and 271. That is
within 0.5% except `crc32`, 5.3% faster. The multiples moved by at most
6%: `crc32` from 13.7 to 14.4 and `deflate-encode` from 1.20 to 1.17.

## SQLite integer reads, 2026-12-23

The SQL part of `scripts/library_costs.py run --part sql --core 9`
ran five times per side on Linux with the debug compiler building at
`speed`. The two trees used the same compiler sources at `6ea45bf17`.
The x86-64 host was a shared EPYC 7302 and the arm64 host a Cortex-X925.
Each cell gives Landin and C microseconds for 8192 rows, then their ratio.
Both programs prepare and finalize once per insert or point query and
once per complete scan. All checksums agreed.

| Operation | x86-64 before | x86-64 after | arm64 before | arm64 after |
|---|---:|---:|---:|---:|
| Insert | 25142 / 23567 (1.07) | 19190 / 18195 (1.05) | 8559 / 8126 (1.05) | 8596 / 8120 (1.06) |
| Point select | 27105 / 29307 (0.92) | 26762 / 25928 (1.03) | 10355 / 9748 (1.06) | 10102 / 9790 (1.03) |
| Scan | 1295 / 919 (1.41) | 1041 / 981 (1.06) | 856 / 717 (1.19) | 739 / 717 (1.03) |

`sqlite.next_integer` reads column zero directly, matching the C
reference. It keeps the driver's owner and execution checks. The
generic column operation still copies text and blobs for callers
that retain them. The linked benchmark including its command line and
output code, excluding dynamically linked SQLite, occupied 42750
allocated bytes on x86-64 (36871 of text) and 40051 on arm64 (33876
of text).

In a separate single-threaded x86-64 build, a counter incremented on
entry to each of the hosted heap's alloc, grow, resize and free routines.
Around each complete `work` call with `all 1` the count and peak bytes
were unchanged and live bytes were zero. This includes preparation and
all steps. SQLite manages its own memory outside these counters.

## Machine numbers, 2026-12-24

The [arm64 run](library-runs/2026-12-24-numerics-arm64/report.md) timed
the new numerics part, `library_costs.py run --part numerics`. It used
core 9 of the Cortex-X925 host, five runs per side, at the default level.
The comparison programs and library were those of `3826edf57`, batch
76's promoted tree `03e9334a83d5` plus the part's commits. The compiler was built
from that tree in a temporary repository recorded as `02ccd348`. There
was no x86-64 run in this step. All 31 primary comparisons and 17
alternates agreed: Clang for the integers, and GCC `-O3` for the masked
kernels.
[The library](../../../docs/measurement.md#the-library) describes the
operations. Each multiple is Landin's time over GCC `-O2`'s.

| group | operations | × GCC | × alternate | Landin ÷ Landin | whose |
|---|---|---:|---:|---:|---|
| 128-bit quotients | `u128-divide`, `-modulo`, `-by-u64`, `i128-divide`, `-modulo` | 90.7–136 | 84.1–166 (Clang) | | R16 |
| 128-bit products | `u128-multiply`, `u128-multiply-wide-u64`, `bits-multiply-wide`, `i128-multiply` | 3.56, 9.42, 8.73, 18.5 | 4.20, 12.3, 12.0, 21.5 | 1.02, `u128` over `bits` | R16 |
| carried sum | `u128-add-carry` | 2.15 | 3.76 | | R16 |
| `f16` widening | `reduced-widen-f16`, mixed | 5.02, 5.42 | | | R16, R22 |
| `f16` narrowing | `reduced-narrow-f16`, mixed | 24.6, 19.4 | | | R16, R22 |
| `bf16` ↔ `f32` | `reduced-widen-bf16`, `-narrow-bf16`, both mixed | 1.66–2.34 | | | R22 |
| masked image | `masked-invert-u8-4k`, `-64k`, `-1m` | 12.5–13.5 | 18.3–18.5 (`-O3`) | | R16 |
| masked audio and fold | `masked-gain-f32-4k`, `-64k`, `-1m` | 11.2–11.9 | 12.2–13.4 (`-O3`) | | R16 |
| strided views | `view-transpose-copy`, `-crop-read`, `-reversed-read` | 5.24, 16.7, 13.6 | | 4.41, 6.35, 5.66 over `slice-` | R16, R22 |
| plain slices | `slice-transpose-copy`, `-crop-read`, `-reversed-read` | 1.18, 2.51, 2.30 | | | R16 |

Every 128-bit quotient costs Landin about 1.13 ms per thousand, whether
the divisor fits in 64 bits or needs 128, which points to one general
routine with no short path; GCC calls libgcc's `__udivti3` and
`__umodti3`. Each of these operations ran one rep of 1,000,000
divisions, so the C time is one rep's difference of two process runs and
the less precise side; the multiples lie between 84 and 166 either way.
Writing the product of two words as `u128(x) * u128(y)` costs 1.02 times
`bits.multiply_wide`; they are 9.4 and 8.7 times GCC's `umulh` and `mul`
pair. The checked `i128` product costs five times the wrapped `u128`
product's multiple. GCC vectorises the plain image and gain loops at
`-O2` and `-O3`, with 16-byte `sub` and `fmul`. A view's `get` checks
every coordinate and multiplies every stride, which costs 4.4 to 6.4
times the same loop over a plain slice. The `f16` conversions use
`numeric/reduced`'s integer encoding. GCC widens with `fcvtl` and
narrows with SVE's `fcvt` on vectors, 0.5 ns an element, which makes
narrowing the larger multiple. The `bf16` conversions are closer because
GCC narrows to bfloat16 with libgcc's `__truncsfbf2` and widens with a
shift.

## Firmware against C, 2026-12-24

The [run of 2026-12-24](firmware-c-runs/2026-12-24/report.md) built
every workload of `compiler/tests/measure/firmware-c/` twice. The
Landin image came from the debug compiler built at `38fd037b`, at
`size/auto`; its compiler and library sources are `03e9334a`'s. The C
image came from the lanes' pinned GCC 16.1 at `-Os` with section
garbage collection
([Firmware against C](../../../docs/measurement.md#firmware-against-c),
D7859). All 50 images returned their status and the digest of the
published or generated output. Flash and instructions are given less
each side's own startup. Landin's startup is 572 bytes and 160
instructions on Cortex-M0 and 636 bytes and 236 instructions on RV32.
C's is 180 bytes and 34 instructions, and 160 bytes and 46
instructions. Each cell gives Landin over C. The figures behind them
are in the run's report.

| Workload | C reference | M0 flash | M0 instructions | RV32 flash | RV32 instructions |
|---|---|---:|---:|---:|---:|
| `x25519` | Monocypher 4.0.2 | 0.59 | 4.54 | 0.75 | 14.85 |
| `ed25519-sign` | Monocypher 4.0.2 | 0.87 | 20.02 | 1.10 | 58.72 |
| `ed25519-verify` | Monocypher 4.0.2 | 0.89 | 30.36 | 1.16 | 102.74 |
| `chacha-poly` | Monocypher 4.0.2 | 2.00 | 5.91 | 2.20 | 5.72 |
| `sha256` | BearSSL 0.6 | 1.77 | 3.27 | 1.68 | 2.47 |
| `aes-gcm` | BearSSL 0.6 `aes_ct` | 1.52 | 17.91 | 1.43 | 17.28 |
| `inflate` | miniz 3.0.2 `tinfl` | 2.83 | 6.79 | 2.83 | 5.61 |
| `inflate` | uzlib 2.9.5 | 4.85 | 3.32 | 4.63 | 1.99 |
| `qoi-decode` | `qoi.h` | 1.86 | 6.42 | 1.92 | 3.94 |
| `json-validate` | cJSON 1.7.18 | 0.22 | 2.47 | 0.19 | 1.89 |
| `json-read` | cJSON 1.7.18 | 0.28 | 2.36 | 0.27 | 1.80 |
| `protobuf-relay` | nanopb 0.4.9.1 | 2.27 | 3.04 | 2.55 | 3.35 |

- Curve25519's flash is below Monocypher's on Cortex-M0: X25519 is
  4,948 bytes against 8,416, and Ed25519 signing and verification are
  12,328 and 12,840 against 14,132 and 14,404. Its instructions are
  the largest multiples here: Ed25519 verification takes 30 times
  Monocypher's count on Cortex-M0 and 103 times on RV32. On 32-bit
  targets both fields use ten limbs of 25.5 bits, so the representation
  alone does not explain the multiple, and where the instructions go
  was not profiled. The survey's firmware target, flash within 1.3
  times Monocypher per primitive, holds for the three curve
  operations on both targets and fails for ChaCha20-Poly1305 by 2.0
  and 2.2.
- AES-128-GCM takes 18 times BearSSL's bitsliced `aes_ct` with
  `ghash_ctmul32` on both targets, for 1.4 to 1.5 times its flash.
- The decoder is 16,180 bytes of Thumb against `tinfl`'s 5,720 and
  uzlib's 3,336. That is 2.8 and 4.9 times, against the stretch target
  of 1.2 times `tinfl` above. The Landin image streams through its
  1 KiB history and `core/io`'s memory host. Both C decoders write
  into the whole output buffer.
- cJSON's images are 40,372 and 40,740 bytes on Cortex-M0, and 36,780
  and 36,916 of those are newlib. `strtod` brings in `malloc`, the
  locale and the reentrancy layer. The survey's target, a validating
  image no larger than cJSON's, holds against the whole image. Against
  cJSON's own code and its driver, 3,592 and 3,824 bytes, the Landin
  images are 2.4 and 3.0 times larger. cJSON also builds the
  document's tree while it validates.

### Curve25519 after D7941 to D7944

The 32-bit field now keeps its digits weakly reduced, writes its rows
out, squares by its own rows and takes a caller's scratch (D7943). RV32
forms each digit pair's high word as one `mulhu` (D7941), firmware
signs with a signed four-tooth comb (D7944), and verification reduces
the challenge modulo L and adds both scalars' multiples in one
double-and-add (D7942). `firmware_c.py run` on the three curve
workloads, with the same references, start-up subtraction and
`size/auto` as the table above, gives:

| Workload | M0 flash | M0 instructions | RV32 flash | RV32 instructions |
|---|---:|---:|---:|---:|
| `x25519` | 1.22 | 1.97 | 1.00 | 2.72 |
| `ed25519-sign` | 1.22 | 2.96 | 1.26 | 4.38 |
| `ed25519-verify` | 1.17 | 4.70 | 1.22 | 6.84 |

The images are 10,244, 17,304 and 16,816 bytes on Cortex-M0 and
8,272, 18,320 and 17,832 on RV32. X25519 runs 20.7 M instructions on
Cortex-M0 and 6.0 M on RV32, where it ran 47.8 M and 33.0 M. Flash
grew past Monocypher's, which the written-out rows cost, and stays
within 1.3 times it for every primitive on both targets. RV32
signing is closest, at 1.26.

On x86-64, counted by Callgrind over 16 operations of
`curve25519-x25519`, `curve25519-ed-sign` and `curve25519-ed-verify`
from `library_costs.py`'s images, Landin runs 4.90, 8.09 and 5.44
times Monocypher 4.0.3's instructions, down from 5.92, 9.64 and 6.52.
That is 16% to 17% fewer instructions for each operation. The 64-bit
field changed only in taking its caller's scratch. The rest came from
the dedicated doubling's caller-owned temporaries and the shorter
verification.

## Images, 2026-12-24

The images part of `scripts/library_costs.py`, new in this run, timed
`core/qoi`, `core/png` and `core/jpeg` on the tree of `086802f9f`. It ran
on core 9 of the Cortex-X925 workstation, five runs a side, with the
debug compiler building at `speed`. The machine built the compiler in a
temporary Git repository, recorded as `ab1f3c88`. The run is the
[images run](library-runs/2026-12-24-images-arm64/report.md). The
workstation's 1-minute load was 1.80 before and 1.23 after. Two earlier
runs, of `bd2f76756` and `7ecd20eb9`, before review changes that made
every rep's output observed, gave every time within 4.5% of these. No
x86-64 run was made.

The inputs are four photographs of the Kodak suite, three of 768 by 512
pixels and one of 512 by 768. Each rep converts all four, 1,572,864
pixels. The run made the 56 inputs, and their SHA-256s equal those of the
same inputs made on x86-64. Of the 31 timed pairs, the 19 decoding and
QOI encoding pairs agreed: equal checksums for QOI and PNG, and both
errors within the bound for JPEG. The 12 PNG and JPEG encoding pairs are
not compared, since encoders' output differs by design. Instead every
encoder's output passed its round-trip check, as did every program's
check of its last rep's whole output. Each cell gives microseconds per
rep, megapixels per second, and Landin's multiple of that time.

| QOI | Landin | qoi.h |
|---|---:|---:|
| decode RGB | 9,028 (174) | 5,096 (309) 1.77× |
| decode RGBA | 9,339 (168) | 4,904 (321) 1.90× |
| encode RGB | 21,538 (73) | 7,956 (198) 2.71× |
| encode RGBA | 22,125 (71) | 8,291 (190) 2.67× |

| PNG | Landin | libspng 0.7.4 | libpng 1.6.58 | stb_image(_write) |
|---|---:|---:|---:|---:|
| decode gray | 38,780 (41) | 9,763 (161) 3.97× | 9,255 (170) 4.19× | 12,087 (130) 3.21× |
| decode RGB | 109,098 (14) | 18,519 (85) 5.89× | 18,674 (84) 5.84× | 27,657 (57) 3.94× |
| decode RGBA | 128,811 (12) | 22,218 (71) 5.80× | 22,559 (70) 5.71× | 32,201 (49) 4.00× |
| encode gray | 35,722 (44) | 22,893 (69) 1.56× | 22,134 (71) 1.61× | 51,198 (31) 0.70× |
| encode RGB | 102,682 (15) | 55,021 (29) 1.87× | 54,996 (29) 1.87× | 124,590 (13) 0.82× |
| encode RGBA | 128,507 (12) | 69,158 (23) 1.86× | 68,787 (23) 1.87× | 156,416 (10) 0.82× |

| JPEG | Landin | libjpeg-turbo 3.1.4.1, no SIMD | with SIMD | stb_image(_write) |
|---|---:|---:|---:|---:|
| decode 4:4:4 | 127,001 (12) | 9,221 (171) 13.77× | 5,340 (295) 23.78× | 11,355 (139) 11.18× |
| decode 4:2:0 | 85,582 (18) | 6,298 (250) 13.59× | 4,084 (385) 20.95× | 8,860 (178) 9.66× |
| encode 4:4:4 | 137,220 (11) | 15,053 (104) 9.12× | 8,215 (191) 16.70× | 45,322 (35) 3.03× |

The part's geometric mean over its 13 primary ratios is 3.76×.

The four images' encoded bytes:

| Encoder | gray PNG | RGB PNG | RGBA PNG | JPEG 4:4:4 |
|---|---:|---:|---:|---:|
| Landin | 1,497,863 | 3,999,857 | 4,877,096 | 2,286,230 |
| libspng and libpng, level 1 `Z_FIXED`; libjpeg-turbo, quantizer 2 | 1,455,073 | 3,800,469 | 4,478,841 | 1,382,993 |
| stb_image_write, level 1; quality 100 | 1,463,684 | 3,776,204 | 4,493,937 | 1,964,042 |

The JPEG decoders' largest mean squared error against libjpeg-turbo's
`JDCT_ISLOW` decoding is 0.048 (4:4:4) and 0.057 (4:2:0) for Landin, 0
for libjpeg-turbo with or without SIMD, and 0.015 and 0.109 for
stb_image against the smooth decoding.

Where the time goes, from the code; nothing here was profiled:

- QOI is a probe of the code the compiler emits, R16's. Both sides do the
  same work, and qoi.h also allocates its output on every call, where
  Landin writes into the caller's buffer. The survey's target is 1.2×
  qoi.h.
- PNG decoding first copies every IDAT body into one buffer. It then
  inflates with `core/compress`, whose decoder is 2.75 to 4.08 times
  zlib's on the Silesia files. It unfilters a byte at a time, choosing the
  filter's predictor for each byte, and checks each chunk's CRC a bit at
  a time. These are R22's.
- PNG encoding pays the same bitwise CRC over its single IDAT beside
  fixed-code deflate. Its output is 3 to 9% longer than zlib's
  `Z_FIXED` at level 1. stb_image_write's own deflate is slower than
  both.
- JPEG decoding and encoding transform each block with the full 8 by 8
  matrix in 64-bit products: 1,024 multiplications a block, where
  `JDCT_ISLOW`'s separable passes need under a fifth as many. Each
  Huffman symbol is decoded a bit at a time, with no lookup table, and
  color is converted a pixel at a time with 64-bit products. The
  encoder writes core/jpeg's uniform quantizer of 2 with its own fixed
  Huffman tables, so its output is 1.65 times libjpeg-turbo's with the
  same quantizer and the standard tables. These are R22's. The survey's
  target is 2× libjpeg-turbo without SIMD.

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

The table ranks each group's operations by the x86-64 multiple.
Microseconds and system counts come from x86-64. The final two
columns of the first table show the multiples for both hosts.

| part | operation | stated size | Landin µs | reference | reference µs | × (AMD EPYC-Milan Processor) | × (Cortex-X925) |
|---|---|---|---:|---|---:|---:|---:|
| compression | `crc32` | CRC-32 over the 1 MiB server log | 331 | zlib crc32 | 191 | 1.73 | 2.00 |
| compression | `deflate-stored` | decode a 1 MiB server log in stored DEFLATE blocks of up to 65,535 bytes | 114 | zlib inflate raw | 96.6 | 1.18 | 3.11 |
| compression | `deflate-encode` | encode the 1 MiB server log to raw fixed Huffman DEFLATE, check the last round trip | 8,959 | zlib deflateInit2 level 1 Z_FIXED | 7,634 | 1.17 | 1.20 |
| compression | `gzip-small` | decode one gzip member holding at least 256 bytes of whole server-log lines | 1.09 | zlib inflate gzip | 0.943 | 1.15 | 1.52 |
| compression | `deflate-decode` | decode the 1 MiB server log from raw fixed Huffman DEFLATE | 3,613 | zlib inflate raw | 3,348 | 1.08 | 1.35 |
| compression | `adler32` | Adler-32 over the 1 MiB server log | 180 | zlib adler32 | 305 | 0.59 | 0.43 |
| corpora | `inflate-xml@libdeflate` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 2,587 | 2.72 | 3.06 |
| corpora | `inflate-dickens@libdeflate` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 12,973 | 2.62 | 2.94 |
| corpora | `inflate-xml@zlibng` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 3,168 | 2.22 | 1.95 |
| corpora | `inflate-dickens@zlibng` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 15,368 | 2.21 | 2.03 |
| corpora | `inflate-x-ray@libdeflate` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 20,794 | 2.09 | 2.50 |
| corpora | `inflate-x-ray@zlibng` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 24,247 | 1.79 | 1.84 |
| corpora | `inflate-x-ray@miniz` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 34,143 | 1.27 | 1.52 |
| corpora | `deflate-xml` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 28,835 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 25,318 | 1.14 | 1.26 |
| corpora | `inflate-x-ray` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | zlib 1.3.2 inflate raw | 38,875 | 1.12 | 1.31 |
| corpora | `deflate-dickens` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 122,192 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 115,066 | 1.06 | 1.12 |
| corpora | `deflate-dickens@miniz` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 122,192 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 119,025 | 1.03 | 1.09 |
| corpora | `inflate-dickens` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | zlib 1.3.2 inflate raw | 33,594 | 1.01 | 1.22 |
| corpora | `inflate-xml` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | zlib 1.3.2 inflate raw | 6,968 | 1.01 | 1.15 |
| corpora | `inflate-xml@miniz` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 7,043 | 1.00 | 1.16 |
| corpora | `inflate-dickens@miniz` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 34,026 | 1.00 | 1.24 |
| corpora | `deflate-xml@miniz` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 28,835 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 33,134 | 0.87 | 0.91 |
| corpora | `deflate-x-ray@miniz` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 89,697 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 135,292 | 0.66 | 0.68 |
| corpora | `deflate-x-ray` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 89,697 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 138,264 | 0.65 | 0.65 |
| crypto | `gcm-seal-256@wolfssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 859 | wolfSSL 5.9.1 wc_AesGcmEncrypt 256-bit (accelerated) | 15.2 | 56.67 | 2.54 |
| crypto | `gcm-open-128@wolfssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 704 | wolfSSL 5.9.1 wc_AesGcmDecrypt 128-bit (accelerated) | 14 | 50.34 | 2.30 |
| crypto | `gcm-seal-128@wolfssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 702 | wolfSSL 5.9.1 wc_AesGcmEncrypt 128-bit (accelerated) | 14 | 50.29 | 2.31 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 649 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 19.8 | 32.72 | 17.27 |
| crypto | `curve25519-ed-sign@wolfssl` | 16 Ed25519 signatures over a 256-byte message | 5,347 | wolfSSL 5.9.1 wc_ed25519_sign_msg (accelerated) | 408 | 13.12 | 5.81 |
| crypto | `hmac-sha256@wolfssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 383 | wolfSSL 5.9.1 wc_Hmac (WC_SHA256, accelerated) | 38.1 | 10.05 | 1.93 |
| crypto | `sha2-256@wolfssl` | SHA-256 of 64 KiB (65,536 bytes) | 378 | wolfSSL 5.9.1 wc_Sha256 (accelerated) | 39.1 | 9.67 | 1.94 |
| crypto | `curve25519-ed-verify@wolfssl` | 16 Ed25519 verifications over a 256-byte message | 4,663 | wolfSSL 5.9.1 wc_ed25519_verify_msg (accelerated) | 515 | 9.06 | 4.33 |
| crypto | `curve25519-x25519@wolfssl` | 16 X25519 scalar multiplications | 2,908 | wolfSSL 5.9.1 wc_curve25519_generic (accelerated) | 382 | 7.62 | 2.51 |
| crypto | `sha3-256@wolfssl` | SHA3-256 of 64 KiB (65,536 bytes) | 1,215 | wolfSSL 5.9.1 wc_Sha3_256 (accelerated) | 180 | 6.76 | 13.73 |
| crypto | `sha3-512@wolfssl` | SHA3-512 of 64 KiB (65,536 bytes) | 2,275 | wolfSSL 5.9.1 wc_Sha3_512 (accelerated) | 341 | 6.68 | 12.75 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 649 | portable C BLAKE3 (scalar compression, no SIMD) | 101 | 6.40 | 8.11 |
| crypto | `chacha-seal@wolfssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 205 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Encrypt (accelerated) | 37.7 | 5.45 | 1.54 |
| crypto | `chacha-open@wolfssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 207 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Decrypt (accelerated) | 38.2 | 5.42 | 1.55 |
| crypto | `hmac-sha512@wolfssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 345 | wolfSSL 5.9.1 wc_Hmac (WC_SHA512, accelerated) | 76.6 | 4.50 | 3.87 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 5,347 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 1,195 | 4.47 | 5.05 |
| crypto | `sha2-512@wolfssl` | SHA-512 of 64 KiB (65,536 bytes) | 326 | wolfSSL 5.9.1 wc_Sha512 (accelerated) | 73.7 | 4.42 | 4.01 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 1,215 | libtomcrypt 1.18.2 sha3_256 (portable C) | 293 | 4.15 | 6.18 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 2,275 | libtomcrypt 1.18.2 sha3_512 (portable C) | 568 | 4.01 | 5.88 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 4,663 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 1,704 | 2.74 | 3.10 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 2,908 | Monocypher 4.0.3 crypto_x25519 (portable C) | 1,126 | 2.58 | 2.95 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 345 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 149 | 2.32 | 2.68 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 326 | BearSSL 0.6 br_sha512 (portable C) | 146 | 2.23 | 2.75 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 378 | BearSSL 0.6 br_sha256 (portable C) | 218 | 1.74 | 2.03 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 383 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 233 | 1.65 | 2.03 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 205 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 140 | 1.47 | 1.32 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 207 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 142 | 1.46 | 1.32 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 702 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 603 | 1.16 | 1.90 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 704 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 607 | 1.16 | 1.88 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 859 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 760 | 1.13 | 1.93 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 3,701 | memcpy and __builtin_bswap32, as C reads one | 80.6 | 45.92 | 9.02 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,466 | unsigned __int128 multiplication | 478 | 9.34 | 9.39 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,584 | __builtin_popcountll at -march=native | 335 | 4.73 | 2.04 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 9,014 | klib khash (KHASH_MAP_INIT_INT64) | 2,305 | 3.91 | 5.67 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 6,744 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 1,727 | 3.91 | 2.38 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 20,662 | klib khash kh_put, kh_del | 5,486 | 3.77 | 6.35 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,772 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,267 | 3.77 | 2.89 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 2,724 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 903 | 3.02 | 5.75 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 3,469 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 1,236 | 2.81 | 2.64 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 3,770 | klib khash kh_get | 1,475 | 2.56 | 4.48 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 17,761 | none in a library: the plain C LEB128 loops | 6,976 | 2.55 | 2.41 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 14,194 | none in a library: a plain C free list threaded through the free slots | 5,784 | 2.45 | 3.58 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,799 | glibc malloc and free | 1,553 | 2.45 | 2.84 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 16,442 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,671 | 2.14 | 1.79 |
| data | `random-normal` | sum of 200,000 normal draws | 6,015 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 2,846 | 2.11 | 3.13 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 10,181 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 6,432 | 1.58 | 2.54 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 14,759 | C qsort with a comparison function | 10,325 | 1.43 | 1.35 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 8,264 | C++ std::vector push_back without reserve | 5,990 | 1.38 | 1.11 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 7,116 | klib khash kh_get (KHASH_MAP_INIT_STR) | 5,299 | 1.34 | 1.83 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 5,459 | C++ std::sort | 6,147 | 0.89 | 0.67 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 10,899 | SipHash reference C implementation of the word's 8 little-endian bytes | 14,164 | 0.77 | 0.64 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 3,519 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 5,534 | 0.64 | 0.85 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,916 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 3,219 | 0.60 | 0.79 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 4,525 | C++ std::sort | 7,629 | 0.59 | 0.82 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,593 | C++ std::vector<uint8_t>::insert at the end | 4,197 | 0.38 | 0.55 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 2,588 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — | — |
| images | `jpeg-encode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,356 | libjpeg-turbo with SIMD, the same tables | 10,266 | 5.10 | 4.95 |
| images | `jpeg-decode-420@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,906 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 5,712 | 3.83 | 4.60 |
| images | `jpeg-decode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 28,898 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 7,696 | 3.75 | 4.68 |
| images | `jpeg-decode-420` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,906 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 9,856 | 2.22 | 2.92 |
| images | `jpeg-decode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 28,898 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 14,997 | 1.93 | 2.67 |
| images | `qoi-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 31,665 | qoi.h qoi_encode | 16,545 | 1.91 | 2.68 |
| images | `qoi-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 30,730 | qoi.h qoi_encode | 16,083 | 1.91 | 2.73 |
| images | `jpeg-decode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 28,898 | stb_image stbi_load_from_memory, smooth upsampling | 15,526 | 1.86 | 2.25 |
| images | `jpeg-decode-420@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,906 | stb_image stbi_load_from_memory, smooth upsampling | 12,492 | 1.75 | 2.05 |
| images | `qoi-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,249 | qoi.h qoi_decode | 10,183 | 1.60 | 1.91 |
| images | `qoi-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 15,447 | qoi.h qoi_decode | 10,385 | 1.49 | 1.77 |
| images | `png-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 47,760 | libspng spng_decode_image SPNG_FMT_PNG | 36,038 | 1.33 | 1.46 |
| images | `png-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 37,815 | libspng spng_decode_image SPNG_FMT_PNG | 28,744 | 1.32 | 1.45 |
| images | `png-decode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 37,815 | libpng png_read_image | 28,986 | 1.30 | 1.45 |
| images | `png-decode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 47,760 | libpng png_read_image | 36,665 | 1.30 | 1.46 |
| images | `png-decode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,564 | libpng png_read_image | 14,126 | 1.17 | 1.27 |
| images | `png-decode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 47,760 | stb_image stbi_load_from_memory | 43,564 | 1.10 | 1.03 |
| images | `png-decode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,564 | stb_image stbi_load_from_memory | 15,429 | 1.07 | 0.98 |
| images | `png-decode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 37,815 | stb_image stbi_load_from_memory | 35,629 | 1.06 | 0.98 |
| images | `png-decode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,564 | libspng spng_decode_image SPNG_FMT_PNG | 15,900 | 1.04 | 1.18 |
| images | `jpeg-encode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,356 | libjpeg-turbo without SIMD, JDCT_ISLOW, every quantizer 2, 4:4:4, standard tables | 54,132 | 0.97 | 2.73 |
| images | `png-encode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 71,296 | libpng, filter none, zlib level 1 Z_FIXED | 102,779 | 0.69 | 0.71 |
| images | `png-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 71,296 | libspng, filter none, zlib level 1 Z_FIXED | 103,388 | 0.69 | 0.71 |
| images | `png-encode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,154 | libpng, filter none, zlib level 1 Z_FIXED | 80,518 | 0.65 | 0.68 |
| images | `png-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,154 | libspng, filter none, zlib level 1 Z_FIXED | 81,348 | 0.64 | 0.67 |
| images | `jpeg-encode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,356 | stb_image_write quality 100 (every quantizer 1), 4:4:4 | 94,632 | 0.55 | 0.88 |
| images | `png-encode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,354 | libpng, filter none, zlib level 1 Z_FIXED | 32,318 | 0.51 | 0.53 |
| images | `png-encode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,354 | libspng, filter none, zlib level 1 Z_FIXED | 33,393 | 0.49 | 0.51 |
| images | `png-encode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 71,296 | stb_image_write, filter none, level 1 (its own deflate) | 255,927 | 0.28 | 0.31 |
| images | `png-encode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,154 | stb_image_write, filter none, level 1 (its own deflate) | 204,863 | 0.25 | 0.30 |
| images | `png-encode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,354 | stb_image_write, filter none, level 1 (its own deflate) | 85,054 | 0.19 | 0.23 |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 6,332 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,989 | 3.18 | 3.27 |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 752 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 270 | 2.78 | 3.37 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 625 | OpenBLAS LAPACKE_sgesv | 236 | 2.65 | 2.65 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 2,644 | none: a plain C loop | 1,020 | 2.59 | 2.44 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,966 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,607 | 2.47 | 2.77 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 452 | OpenBLAS LAPACKE_dpotrf 'L' | 187 | 2.42 | 2.91 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 6,545 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 2,769 | 2.36 | 2.54 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 8,997 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 4,173 | 2.16 | 2.47 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 921 | OpenBLAS LAPACKE_dgesv | 441 | 2.09 | 2.81 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 1,894 | GSL gsl_spblas_dgemv on CSR | 981 | 1.93 | 1.76 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,358 | OpenBLAS LAPACKE_dgels 'N' | 706 | 1.92 | 2.39 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 2,247 | OpenBLAS LAPACKE_dgeqrf | 1,192 | 1.88 | 2.76 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 4,531 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,532 | 1.79 | 1.97 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 2,828 | none: a plain C loop | 1,837 | 1.54 | 2.93 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 3,013 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,612 | 1.15 | 1.67 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 439 | OpenBLAS cblas_sgemm | 387 | 1.14 | 1.18 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,226 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,876 | 1.12 | 1.48 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 787 | OpenBLAS cblas_dgemm | 770 | 1.02 | 1.24 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,715 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 14,261 | 0.33 | 0.44 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 2,214 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 465 | 4.76 | 2.12 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 196 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 42.7 | 4.59 | 6.19 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 4,887 | GSL gsl_cdf_ugaussian_P | 1,156 | 4.23 | 5.06 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 4,161 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 1,248 | 3.33 | 3.65 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 271 | GSL gsl_cdf_tdist_Pinv | 83 | 3.27 | 2.84 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 3,074 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 1,182 | 2.60 | 3.01 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 7,388 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 3,028 | 2.44 | 2.30 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 2,341 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 1,218 | 1.92 | 2.04 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 3,978 | GSL gsl_cdf_gamma_P | 2,142 | 1.86 | 2.15 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 875 | none in GSL: a plain C loop over the same compressed rows | 500 | 1.75 | 1.63 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,728 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 2,514 | 1.48 | 1.52 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 13,972 | GSL gsl_fit_linear | 10,583 | 1.32 | 0.26 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 770 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 590 | 1.30 | 3.14 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,488 | none in FFTW or GSL: a plain C loop, the direct form | 1,943 | 1.28 | 1.38 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 540 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 458 | 1.18 | 1.33 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 690 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 630 | 1.09 | 2.72 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 494 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 493 | 1.00 | 2.23 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 11,329 | GSL gsl_spline_eval with a gsl_interp_accel | 13,187 | 0.86 | 1.02 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 3,535 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 4,210 | 0.84 | 0.93 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 3,117 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 5,368 | 0.58 | 0.10 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 3,330 | GSL gsl_multifit_linear on the features after a column of ones | 6,046 | 0.55 | 0.49 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,614 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 3,013 | 0.54 | 0.53 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 2,147 | GSL gsl_stats_variance | 16,728 | 0.13 | 0.02 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 1,896 | GSL gsl_stats_float_variance | 16,542 | 0.11 | 0.02 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 421 | none in GSL: a plain C brute-force loop | 13,282 | 0.03 | 0.07 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 139 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 17.2 | 8.09 | 11.34 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 307 | GMP mpz_mul | 72.5 | 4.24 | 4.23 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 1,097 | GSL gsl_sf_beta_inc | 315 | 3.48 | 3.15 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 206 | GMP mpz_tdiv_qr | 59.5 | 3.47 | 3.13 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 1,610 | openlibm expf | 492 | 3.27 | 2.21 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 2,106 | openlibm cexp | 688 | 3.06 | 2.41 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 749 | GMP mpz_powm | 248 | 3.02 | 2.34 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 613 | GMP mpz_get_str base 10 into a buffer made once | 223 | 2.75 | 3.09 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 3,397 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 1,310 | 2.59 | 2.56 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,750 | openlibm exp | 853 | 2.05 | 2.01 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 3,342 | openlibm sin | 1,704 | 1.96 | 1.45 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 51.3 | GMP mpz_gcd | 30.3 | 1.69 | 1.38 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 3,537 | GSL gsl_cheb_init, its series made once before the reps | 2,238 | 1.58 | 1.76 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,702 | openlibm cexpf | 1,141 | 1.49 | 2.55 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 2,407 | openlibm sinf | 1,637 | 1.47 | 1.56 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,648 | GSL gsl_sf_gamma_inc_P | 1,223 | 1.35 | 1.68 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 172 | C99 double complex `/` (libgcc __divdc3) | 140 | 1.23 | 2.69 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 757 | openlibm log | 625 | 1.21 | 2.16 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 5,228 | openlibm pow | 4,374 | 1.20 | 2.35 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 648 | GSL gsl_poly_eval | 692 | 0.94 | 1.38 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 2,880 | GSL gsl_sf_bessel_Jnu | 3,716 | 0.78 | 0.91 |
| numerics | `u128-modulo@clang` | 1,000,000 remainders of u128 by a u128 divisor | 61,166 | unsigned __int128 remainder (__umodti3), Clang | 3,684 | 16.60 | 5.68 |
| numerics | `u128-modulo` | 1,000,000 remainders of u128 by a u128 divisor | 61,166 | unsigned __int128 remainder (__umodti3), GCC | 3,771 | 16.22 | 5.86 |
| numerics | `masked-gain-f32-4k@o3` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 41.7 | the same C loop at -O3 | 2.66 | 15.67 | 10.73 |
| numerics | `masked-gain-f32-64k` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 664 | the plain C loops, GCC -O2 | 42.4 | 15.64 | 9.48 |
| numerics | `masked-gain-f32-4k` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 41.7 | the plain C loops, GCC -O2 | 2.67 | 15.64 | 9.45 |
| numerics | `masked-gain-f32-64k@o3` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 664 | the same C loop at -O3 | 42.5 | 15.62 | 10.79 |
| numerics | `masked-gain-f32-1m@o3` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 10,517 | the same C loop at -O3 | 735 | 14.31 | 9.86 |
| numerics | `masked-gain-f32-1m` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 10,517 | the plain C loops, GCC -O2 | 738 | 14.25 | 8.88 |
| numerics | `i128-multiply@clang` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 11,703 | __int128 multiplication, Clang | 904 | 12.94 | 10.15 |
| numerics | `i128-multiply` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 11,703 | __int128 multiplication, GCC | 987 | 11.85 | 8.72 |
| numerics | `bits-multiply-wide@clang` | 1,000,000 128-bit products of u64 pairs | 5,001 | unsigned __int128 multiplication, Clang | 507 | 9.86 | 11.13 |
| numerics | `bits-multiply-wide` | 1,000,000 128-bit products of u64 pairs | 5,001 | unsigned __int128 multiplication, GCC | 543 | 9.21 | 8.32 |
| numerics | `u128-divide-by-u64@clang` | 1,000,000 quotients of u128 by a 64-bit divisor | 45,390 | unsigned __int128 division (__udivti3), Clang | 6,615 | 6.86 | 2.47 |
| numerics | `u128-modulo-by-u64@clang` | 1,000,000 remainders of u128 by a 64-bit divisor | 45,504 | unsigned __int128 remainder (__umodti3), Clang | 6,652 | 6.84 | 2.34 |
| numerics | `u128-divide-by-u64` | 1,000,000 quotients of u128 by a 64-bit divisor | 45,390 | unsigned __int128 division (__udivti3), GCC | 6,920 | 6.56 | 2.45 |
| numerics | `u128-modulo-by-u64` | 1,000,000 remainders of u128 by a 64-bit divisor | 45,504 | unsigned __int128 remainder (__umodti3), GCC | 6,987 | 6.51 | 2.42 |
| numerics | `i128-modulo@clang` | 1,000,000 remainders of i128 by an i128 divisor | 80,491 | __int128 remainder (__modti3), Clang | 12,462 | 6.46 | 5.81 |
| numerics | `i128-modulo` | 1,000,000 remainders of i128 by an i128 divisor | 80,491 | __int128 remainder (__modti3), GCC | 12,661 | 6.36 | 5.84 |
| numerics | `reduced-narrow-f16-mixed` | round 1,048,576 f32 of eight kinds to binary16 | 4,207 | float to _Float16, GCC | 737 | 5.70 | 4.50 |
| numerics | `u128-divide@clang` | 1,000,000 quotients of u128 by a u128 divisor | 61,041 | unsigned __int128 division (__udivti3), Clang | 11,078 | 5.51 | 6.35 |
| numerics | `u128-divide` | 1,000,000 quotients of u128 by a u128 divisor | 61,041 | unsigned __int128 division (__udivti3), GCC | 11,501 | 5.31 | 6.40 |
| numerics | `reduced-narrow-f16` | round 1,048,576 f32 in binary16's normal range | 3,536 | float to _Float16, GCC | 736 | 4.81 | 2.78 |
| numerics | `i128-divide` | 1,000,000 quotients of i128 by an i128 divisor | 80,176 | __int128 division (__divti3), GCC | 19,108 | 4.20 | 6.12 |
| numerics | `i128-divide@clang` | 1,000,000 quotients of i128 by an i128 divisor | 80,176 | __int128 division (__divti3), Clang | 19,188 | 4.18 | 6.17 |
| numerics | `u128-multiply@clang` | 1,000,000 wrapped products of u128 pairs | 2,599 | unsigned __int128 multiplication, Clang | 690 | 3.77 | 3.02 |
| numerics | `masked-invert-u8-4k` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 3.61 | the plain C loop, GCC -O2 | 1.18 | 3.07 | 6.13 |
| numerics | `masked-invert-u8-4k@o3` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 3.61 | the same C loop at -O3 | 1.19 | 3.04 | 8.73 |
| numerics | `masked-invert-u8-64k` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 57.3 | the plain C loop, GCC -O2 | 18.9 | 3.03 | 6.24 |
| numerics | `masked-invert-u8-64k@o3` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 57.3 | the same C loop at -O3 | 19.1 | 3.00 | 8.77 |
| numerics | `masked-invert-u8-1m` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 913 | the plain C loop, GCC -O2 | 310 | 2.94 | 6.02 |
| numerics | `masked-invert-u8-1m@o3` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 913 | the same C loop at -O3 | 318 | 2.87 | 8.38 |
| numerics | `u128-multiply-wide-u64@clang` | 1,000,000 128-bit products of u64 pairs | 1,367 | unsigned __int128 multiplication, Clang | 507 | 2.70 | 2.61 |
| numerics | `slice-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 853 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 321 | 2.65 | 2.51 |
| numerics | `u128-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 1,367 | unsigned __int128 multiplication, GCC | 541 | 2.53 | 1.97 |
| numerics | `slice-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 1,033 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 441 | 2.34 | 2.30 |
| numerics | `u128-multiply` | 1,000,000 wrapped products of u128 pairs | 2,599 | unsigned __int128 multiplication, GCC | 1,186 | 2.19 | 2.56 |
| numerics | `reduced-widen-f16-mixed` | widen 1,048,576 binary16, every encoding sixteen times | 1,486 | _Float16 to float, GCC | 687 | 2.16 | 2.40 |
| numerics | `u128-add-carry@clang` | the sum of two 1,000,000-word u128 numbers with carries | 11,765 | unsigned __int128 addition with a carry, Clang | 5,459 | 2.15 | 3.68 |
| numerics | `reduced-widen-f16` | widen 1,048,576 normal finite binary16 to f32 | 1,418 | _Float16 to float, GCC | 684 | 2.07 | 2.61 |
| numerics | `u128-add-carry` | the sum of two 1,000,000-word u128 numbers with carries | 11,765 | unsigned __int128 addition with a carry, GCC | 6,421 | 1.83 | 2.07 |
| numerics | `view-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 656 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 444 | 1.48 | 1.44 |
| numerics | `view-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 345 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 319 | 1.08 | 1.27 |
| numerics | `slice-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 5,767 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 7,283 | 0.79 | 1.19 |
| numerics | `view-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 5,165 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 7,275 | 0.71 | 1.83 |
| numerics | `reduced-narrow-bf16` | round 1,048,576 normal f32 to bfloat16 | 3,932 | float to __bf16, GCC | 9,526 | 0.41 | 0.46 |
| numerics | `reduced-widen-bf16` | widen 1,048,576 normal finite bfloat16 to f32 | 1,806 | __bf16 to float, GCC | 5,985 | 0.30 | 2.23 |
| numerics | `reduced-widen-bf16-mixed` | widen 1,048,576 bfloat16, every encoding sixteen times | 1,808 | __bf16 to float, GCC | 6,292 | 0.29 | 2.24 |
| numerics | `reduced-narrow-bf16-mixed` | round 1,048,576 f32 of eight kinds to bfloat16 | 4,444 | float to __bf16, GCC | 59,028 | 0.08 | 0.45 |
| regex | `rebar-words-ru@pcre2-jit` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 6,732 | 25.28 | 32.81 |
| regex | `rebar-words-ru@pcre2` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 12,843 | 13.25 | 14.04 |
| regex | `rebar-words-ru@re2` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | RE2 2025-11-05 RE2::Match, in a loop, as '[\p{L}\p{M}\p{Nd}\p{Pc}]+' | 14,551 | 11.70 | 10.02 |
| regex | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | PCRE2 10.47 pcre2_compile (PCRE2_UTF), its JIT off (the interpreter): the fair comparison | 2.48 | 10.36 | 12.06 |
| regex | `rebar-words-en@pcre2-jit` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 7,293 | 4.42 | 5.05 |
| regex | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | Rust regex 1.13.2 Regex::find_iter, counted, for each pattern | 4,771 | 4.24 | 5.44 |
| regex | `rebar-literal-en` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | Rust regex 1.13.2 Regex::find_iter, counted | 20 | 3.34 | 1.54 |
| regex | `regex-level@pcre2-jit` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 266 | 3.24 | 3.82 |
| regex | `rebar-alternation-casei-ru` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | Rust regex 1.13.2 Regex::find_iter, counted | 769 | 3.02 | 3.78 |
| regex | `rebar-words-en@pcre2` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 11,288 | 2.86 | 2.35 |
| regex | `rebar-capture-en` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | Rust regex 1.13.2 Regex::captures_read_at with CaptureLocations made once before the reps, in a loop | 141 | 2.84 | 1.94 |
| regex | `rebar-alternation-casei-en` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | Rust regex 1.13.2 Regex::find_iter, counted | 192 | 2.61 | 0.72 |
| regex | `rebar-words-en` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | Rust regex 1.13.2 Regex::find_iter, counted | 12,461 | 2.59 | 2.60 |
| regex | `rebar-words-ru` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | Rust regex 1.13.2 Regex::find_iter, counted | 67,146 | 2.54 | 2.75 |
| regex | `rebar-literal-ru` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | Rust regex 1.13.2 Regex::find_iter, counted | 20 | 2.36 | 0.98 |
| regex | `rebar-literal-casei-ru@pcre2-jit` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 45.5 | 2.21 | 2.40 |
| regex | `regex-compile@re2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | RE2 2025-11-05 the RE2 constructor | 12.6 | 2.04 | 2.31 |
| regex | `regex-replace@pcre2-jit` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once, with its JIT: the ceiling | 3,317 | 2.00 | 2.32 |
| regex | `regex-ip@pcre2-jit` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 1,095 | 1.97 | 1.76 |
| regex | `rebar-alternation-en` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | Rust regex 1.13.2 Regex::find_iter, counted | 93.1 | 1.96 | 1.27 |
| regex | `rebar-alternation-ru` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | Rust regex 1.13.2 Regex::find_iter, counted | 86.4 | 1.82 | 0.84 |
| regex | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | Rust regex 1.13.2 Regex::find_iter, counted | 1,202 | 1.79 | 1.76 |
| regex | `rebar-letters-ru@pcre2-jit` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 3,141 | 1.76 | 1.72 |
| regex | `rebar-literal-en@re2` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | RE2 2025-11-05 RE2::Match, in a loop | 38.1 | 1.75 | 1.04 |
| regex | `rebar-words-en@re2` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | RE2 2025-11-05 RE2::Match, in a loop | 19,193 | 1.68 | 1.11 |
| regex | `rebar-literal-ru@pcre2-jit` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 28.3 | 1.67 | 1.12 |
| regex | `regex-captures@pcre2-jit` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | PCRE2 10.47 pcre2_match, the ovector, with its JIT: the ceiling | 1,581 | 1.62 | 1.55 |
| regex | `rebar-literal-en@pcre2-jit` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 41.2 | 1.62 | 1.88 |
| regex | `rebar-letters-ru` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | Rust regex 1.13.2 Regex::find_iter, counted | 3,539 | 1.56 | 1.58 |
| regex | `regex-level` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | Rust regex 1.13.2 Regex::find_iter, counted | 580 | 1.49 | 1.60 |
| regex | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | Rust regex 1.13.2 Regex::find_iter, counted | 3,122 | 1.49 | 1.48 |
| regex | `regex-variants@re2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | RE2 2025-11-05 RE2::Match, in a loop | 14,272 | 1.42 | 1.26 |
| regex | `rebar-alternation-casei-ru@re2` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | RE2 2025-11-05 RE2::Match, in a loop | 1,651 | 1.41 | 1.25 |
| regex | `regex-script@re2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | RE2 2025-11-05 RE2::Match, in a loop | 3,332 | 1.39 | 1.17 |
| regex | `rebar-letters-ru@re2` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | RE2 2025-11-05 RE2::Match, in a loop | 3,972 | 1.39 | 1.14 |
| regex | `regex-compile@pcre2-jit` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | PCRE2 10.47 pcre2_compile and pcre2_jit_compile, with its JIT: the ceiling | 19.2 | 1.34 | 1.67 |
| regex | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once, its JIT off (the interpreter): the fair comparison | 5,230 | 1.27 | 1.19 |
| regex | `regex-script@pcre2-jit` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | PCRE2 10.47 pcre2_match, \p{sc:Greek}+ for primary Script, with its JIT: the ceiling | 3,789 | 1.23 | 1.13 |
| regex | `regex-level@pcre2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 750 | 1.15 | 0.96 |
| regex | `rebar-literal-casei-ru` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | Rust regex 1.13.2 Regex::find_iter, counted | 95.8 | 1.05 | 0.72 |
| regex | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | Rust regex 1.13.2 Regex::find_iter, copying the gaps and '#' into a String made once, counting the replacements | 6,629 | 1.00 | 0.99 |
| regex | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | Rust regex 1.13.2 Regex::captures_read_at with CaptureLocations made once before the reps, in a loop | 3,014 | 0.85 | 0.69 |
| regex | `regex-level@re2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | RE2 2025-11-05 RE2::Match, in a loop | 1,127 | 0.77 | 0.57 |
| regex | `rebar-literal-casei-en` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | Rust regex 1.13.2 Regex::find_iter, counted | 108 | 0.74 | 0.53 |
| regex | `regex-ip@re2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | RE2 2025-11-05 RE2::Match, in a loop | 3,116 | 0.69 | 0.49 |
| regex | `rebar-alternation-casei-ru@pcre2-jit` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 3,718 | 0.62 | 0.57 |
| regex | `rebar-literal-en@pcre2` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 107 | 0.62 | 0.64 |
| regex | `rebar-capture-en@pcre2-jit` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | PCRE2 10.47 pcre2_match, the ovector, with its JIT: the ceiling | 678 | 0.59 | 0.51 |
| regex | `regex-captures@re2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,737 | 0.54 | 0.39 |
| regex | `regex-replace@re2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 13,509 | 0.49 | 0.45 |
| regex | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 4,559 | 0.47 | 0.40 |
| regex | `rebar-letters-ru@pcre2` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 12,092 | 0.46 | 0.53 |
| regex | `regex-variants@pcre2-jit` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | PCRE2 10.47 pcre2_match, PCRE2_NO_UTF_CHECK after one check, with its JIT: the ceiling | 45,695 | 0.44 | 0.39 |
| regex | `rebar-alternation-casei-en@re2` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | RE2 2025-11-05 RE2::Match, in a loop | 1,557 | 0.32 | 0.19 |
| regex | `rebar-capture-en@re2` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 1,582 | 0.25 | 0.19 |
| regex | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | PCRE2 10.47 pcre2_match, \p{sc:Greek}+ for primary Script, its JIT off (the interpreter): the fair comparison | 18,605 | 0.25 | 0.30 |
| regex | `rebar-alternation-casei-en@pcre2-jit` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 2,418 | 0.21 | 0.17 |
| regex | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | Rust regex 1.13.2 Regex::new | 128 | 0.20 | 0.22 |
| regex | `rebar-alternation-en@pcre2` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 912 | 0.20 | 0.18 |
| regex | `rebar-capture-en@pcre2` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | PCRE2 10.47 pcre2_match, the ovector, its JIT off (the interpreter): the fair comparison | 2,050 | 0.19 | 0.17 |
| regex | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | PCRE2 10.47 pcre2_match, the ovector, its JIT off (the interpreter): the fair comparison | 13,731 | 0.19 | 0.17 |
| regex | `rebar-alternation-en@pcre2-jit` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 1,095 | 0.17 | 0.15 |
| regex | `rebar-alternation-ru@pcre2-jit` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 1,102 | 0.14 | 0.12 |
| regex | `rebar-alternation-en@re2` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | RE2 2025-11-05 RE2::Match, in a loop | 1,521 | 0.12 | 0.09 |
| regex | `rebar-alternation-ru@re2` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | RE2 2025-11-05 RE2::Match, in a loop | 1,509 | 0.10 | 0.07 |
| regex | `rebar-alternation-casei-ru@pcre2` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 25,315 | 0.09 | 0.09 |
| regex | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | PCRE2 10.47 pcre2_match, PCRE2_NO_UTF_CHECK after one check, its JIT off (the interpreter): the fair comparison | 223,857 | 0.09 | 0.10 |
| regex | `rebar-literal-casei-en@pcre2-jit` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 1,207 | 0.07 | 0.07 |
| regex | `rebar-alternation-casei-en@pcre2` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 7,592 | 0.07 | 0.05 |
| regex | `rebar-literal-casei-ru@re2` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | RE2 2025-11-05 RE2::Match, in a loop | 1,584 | 0.06 | 0.05 |
| regex | `rebar-literal-casei-en@re2` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | RE2 2025-11-05 RE2::Match, in a loop | 1,586 | 0.05 | 0.04 |
| regex | `rebar-literal-casei-en@pcre2` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 1,939 | 0.04 | 0.04 |
| regex | `rebar-literal-ru@re2` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | RE2 2025-11-05 RE2::Match, in a loop | 1,609 | 0.03 | 0.01 |
| regex | `rebar-alternation-ru@pcre2` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 13,203 | 0.01 | 0.01 |
| regex | `rebar-literal-casei-ru@pcre2` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 9,848 | 0.01 | 0.01 |
| regex | `rebar-literal-ru@pcre2` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 6,232 | 0.01 | 0.01 |
| scripts | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,398 | RE2 2025-11-05 RE2::Match | 2,887 | 1.52 | 1.17 |
| scripts | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,398 | PCRE2 pcre2_match with its JIT, \p{sc:Greek}+ for primary Script | 3,461 | 1.27 | 0.15 |
| scripts | `unicode-script-lookup` | count the Greek primary Script among 100,000 scalars, each one splitmix64 draw from seed 0x5c71 modulo 0x3000, generated before the repetitions | 297 | ICU 78 uscript_getScript | 303 | 0.98 | 1.26 |
| scripts | `unicode-script-runs` | count scalars of Greek primary Script below U+3000 by summing the lengths of Greek ranges | 4.7 | ICU 78 ucpmap_getRange on the UCHAR_SCRIPT map | 10.8 | 0.43 | 0.52 |
| sql | `sqlite-scan` | one scan of 8,192 integer rows | 686 | raw SQLite full table scan | 607 | 1.13 | 1.03 |
| sql | `sqlite-point-select` | 8,192 primary-key selects | 15,694 | raw SQLite prepared point select | 14,793 | 1.06 | 1.04 |
| sql | `sqlite-insert` | 8,192 parameterized inserts in one transaction | 11,410 | raw SQLite prepared insert | 11,575 | 0.99 | 1.06 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 2,376 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 555 | 4.28 | 2.11 |
| text | `regex-level@pcre2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 930 | PCRE2 10.47 pcre2_match with its JIT | 243 | 3.83 | 1.70 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 12,122 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 5,417 | 2.24 | 3.55 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 732 | glibc memmem, in a loop | 335 | 2.19 | 2.23 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 12,256 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 5,877 | 2.09 | 2.77 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,057 | PCRE2 10.47 pcre2_match with its JIT | 989 | 2.08 | 1.39 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 169 | glibc memchr, in a loop | 81.4 | 2.08 | 1.18 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 3,914 | ICU 78 u_strToUTF8 | 1,886 | 2.08 | 2.44 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 23.8 | RE2 2025-11-05, the RE2 constructor | 11.6 | 2.06 | 2.38 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 10,191 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 5,139 | 1.98 | 1.90 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,054 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 3,120 | 1.94 | 0.92 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 4,730 | ICU 78 u_strFromUTF8 | 2,448 | 1.93 | 2.50 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 29,885 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 15,548 | 1.92 | 1.45 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 13,148 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 7,067 | 1.86 | 1.86 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 8,284 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 4,597 | 1.80 | 2.51 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 10,768 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 6,075 | 1.77 | 2.24 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 2,406 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 1,408 | 1.71 | 0.47 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 24,041 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 14,197 | 1.69 | 1.47 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 18,429 | RE2 2025-11-05 RE2::Match, in a loop | 12,999 | 1.42 | 1.25 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 23.8 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 17.6 | 1.35 | 1.65 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 836 | none in libc: a memmem and memcpy loop into a buffer made once | 646 | 1.29 | 2.21 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 3,111 | glibc strtoll | 2,469 | 1.26 | 1.48 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 5,090 | ICU 78 ucasemap_utf8ToLower, root locale | 4,809 | 1.06 | 1.23 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 4,801 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 5,052 | 0.95 | 1.21 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 9,220 | glibc strtod | 10,760 | 0.86 | 0.87 |
| text | `regex-level` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 930 | RE2 2025-11-05 RE2::Match, in a loop | 1,112 | 0.84 | 0.55 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 3,855 | glibc snprintf "%lld\n" | 5,310 | 0.73 | 0.72 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,057 | RE2 2025-11-05 RE2::Match, in a loop | 2,845 | 0.72 | 0.49 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 16,239 | glibc snprintf "%.17g\n" | 23,104 | 0.70 | 0.58 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 2,406 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,323 | 0.56 | 0.41 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,054 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 12,904 | 0.47 | 0.45 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 18,429 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 41,511 | 0.44 | 0.35 |
| tls | `tls-aes@wolfssl` | one 16384-byte AES-128-GCM record | 390 | wolfSSL dispatched | 8.67 | 45.05 | 1.02 |
| tls | `tls-aes@openssl` | one 16384-byte AES-128-GCM record | 390 | OpenSSL | 10.3 | 37.85 | 61.43 |
| tls | `tls-handshake@wolfssl` | both TLS 1.3 peers, X25519 and Ed25519 | 1,876 | wolfSSL dispatched | 228 | 8.24 | 3.17 |
| tls | `tls-chacha@wolfssl` | one 16384-byte ChaCha20-Poly1305 record | 115 | wolfSSL dispatched | 21.9 | 5.23 | 1.69 |
| tls | `tls-chacha@openssl` | one 16384-byte ChaCha20-Poly1305 record | 115 | OpenSSL | 22.1 | 5.19 | 5.66 |
| tls | `tls-handshake@openssl` | both TLS 1.3 peers, X25519 and Ed25519 | 1,876 | OpenSSL | 442 | 4.24 | 4.83 |
| tls | `tls-handshake` | both TLS 1.3 peers, X25519 and Ed25519 | 1,876 | wolfSSL portable | 623 | 3.01 | 3.24 |
| tls | `tls-small` | one 64-byte ChaCha20-Poly1305 record | 2.3 | wolfSSL portable | 1.02 | 2.24 | 2.08 |
| tls | `tls-aes` | one 16384-byte AES-128-GCM record | 390 | wolfSSL portable | 216 | 1.81 | 1.03 |
| tls | `tls-chacha` | one 16384-byte ChaCha20-Poly1305 record | 115 | wolfSSL portable | 69.1 | 1.66 | 1.69 |
| tls | `tls-small@wolfssl` | one 64-byte ChaCha20-Poly1305 record | 2.3 | wolfSSL dispatched | 1.5 | 1.53 | 2.04 |
| tls | `tls-small@openssl` | one 64-byte ChaCha20-Poly1305 record | 2.3 | OpenSSL | 1.98 | 1.16 | 1.95 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 18,365 | libsodium 1.0.22 sodium_hex2bin | 3,022 | 6.08 | 4.34 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 3,274 | pugixml 1.16 pugi::xml_document::load_buffer | 696 | 4.70 | 6.18 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,701 | libsodium 1.0.22 sodium_bin2hex | 406 | 4.19 | 7.04 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 22,679 | libsodium 1.0.22 sodium_base642bin | 6,203 | 3.66 | 4.46 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 2,933 | Expat 2.8.2 XML_Parse | 854 | 3.43 | 2.77 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 2,758 | pugixml 1.16 pugi::xml_document::save (format_raw) | 981 | 2.81 | 2.71 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 5,467 | uriparser 1.0.2 uriParseSingleUriExA | 2,353 | 2.32 | 3.28 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 310 | msgpack-c 7.0.1 msgpack_pack_* | 134 | 2.31 | 2.50 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,010 | handwritten C++ RFC 4180 streaming loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,074 | 1.87 | 3.29 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 967 | yyjson 0.12.0 yyjson_read | 561 | 1.72 | 2.70 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 2,156 | tomlplusplus 3.4.0 toml::parse | 1,261 | 1.71 | 2.15 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 2,372 | handwritten C++ RFC 4180 writer loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,608 | 1.47 | 1.48 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,056 | uriparser 1.0.2 uriAddBaseUriA | 2,859 | 1.42 | 2.23 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 6,323 | uriparser 1.0.2 uriEscapeExA | 5,971 | 1.06 | 1.63 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 3,238 | uriparser 1.0.2 uriUnescapeInPlaceExA | 3,116 | 1.04 | 1.42 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 453 | yyjson 0.12.0 yyjson_mut_write | 483 | 0.94 | 1.69 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 537 | msgpack-c 7.0.1 msgpack_unpack_next | 1,060 | 0.51 | 1.00 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 4,109 | cctz 2.5 cctz::parse | 8,587 | 0.48 | 0.57 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 4,420 | cctz 2.5 cctz::format | 10,117 | 0.44 | 0.78 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 1,172 | libsodium 1.0.22 sodium_bin2base64 | 3,725 | 0.31 | 0.45 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 38.7 | tomlplusplus 3.4.0 toml::table serialization | 129 | 0.30 | 0.49 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 570 | libcbor 0.14.0 cbor_load | 2,020 | 0.28 | 0.35 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 405 | libcbor 0.14.0 cbor_serialize | 2,075 | 0.20 | 0.23 |
| x509 | `x509-trust@openssl` | find the root in a one-certificate PEM bundle | 0.545 | OpenSSL | 0.0633 | 8.60 | 6.25 |
| x509 | `x509-chain@wolfssl` | verify one Ed25519 leaf against one trusted root | 322 | wolfSSL dispatched | 40.3 | 7.98 | 4.34 |
| x509 | `x509-chain` | verify one Ed25519 leaf against one trusted root | 322 | wolfSSL portable | 73.1 | 4.40 | 4.44 |
| x509 | `x509-chain@openssl` | verify one Ed25519 leaf against one trusted root | 322 | OpenSSL | 99 | 3.25 | 3.32 |
| x509 | `x509-trust@wolfssl` | find the root in a one-certificate PEM bundle | 0.545 | wolfSSL dispatched | 1.17 | 0.47 | 0.24 |
| x509 | `x509-trust` | find the root in a one-certificate PEM bundle | 0.545 | wolfSSL portable | 1.18 | 0.46 | 0.24 |
| x509 | `x509-parse` | parse the leaf without signature verification | 0.512 | wolfSSL portable | 2.62 | 0.20 | 0.24 |
| x509 | `x509-parse@wolfssl` | parse the leaf without signature verification | 0.512 | wolfSSL dispatched | 2.73 | 0.19 | 0.24 |
| x509 | `x509-malformed@wolfssl` | reject a leaf missing its last DER byte | 0.0268 | wolfSSL dispatched | 0.193 | 0.14 | 0.17 |
| x509 | `x509-malformed` | reject a leaf missing its last DER byte | 0.0268 | wolfSSL portable | 0.193 | 0.14 | 0.17 |
| x509 | `x509-malformed@openssl` | reject a leaf missing its last DER byte | 0.0268 | OpenSSL | 0.407 | 0.07 | 0.08 |
| x509 | `x509-parse@openssl` | parse the leaf without signature verification | 0.512 | OpenSSL | 10.2 | 0.05 | 0.07 |

## Landin against Landin

Landin's time for an operation over Landin's for another of its part's on the same inputs.

| part | operation | against | × (AMD EPYC-Milan Processor) | × (Cortex-X925) |
|---|---|---|---:|---:|
| numerics | `u128-multiply-wide-u64` | `bits-multiply-wide` | 0.27 | 0.24 |
| numerics | `view-transpose-copy` | `slice-transpose-copy` | 0.90 | 1.54 |
| numerics | `view-crop-read` | `slice-crop-read` | 0.40 | 0.51 |
| numerics | `view-reversed-read` | `slice-reversed-read` | 0.63 | 0.63 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compression | `crc32` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-stored` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-encode` | 0 | 0 | 0 | 0.027 | 0% | 0 | 0 | 0 | 0.054 | 0% |
| compression | `gzip-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-decode` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `adler32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| corpora | `inflate-xml@libdeflate` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-dickens@libdeflate` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml@zlibng` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-dickens@zlibng` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0.111 | 0% |
| corpora | `inflate-x-ray@libdeflate` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-x-ray@zlibng` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0.571 | 0% |
| corpora | `inflate-x-ray@miniz` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `deflate-xml` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 4 | 32.8 | 1% |
| corpora | `inflate-x-ray` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `deflate-dickens` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 4 | 33 | 0% |
| corpora | `deflate-dickens@miniz` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.333 | 23 | 0% |
| corpora | `inflate-dickens` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0.023 | 0% |
| corpora | `inflate-xml@miniz` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0.023 | 0% |
| corpora | `inflate-dickens@miniz` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `deflate-xml@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.091 | 6.36 | 0% |
| corpora | `deflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.25 | 17.5 | 1% |
| corpora | `deflate-x-ray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 4 | 33 | 1% |
| crypto | `gcm-seal-256@wolfssl` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.074 | 64% |
| crypto | `gcm-open-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.059 | 0% |
| crypto | `gcm-seal-128@wolfssl` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0 | 0.058 | 0% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `curve25519-ed-sign@wolfssl` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.241 | 0% |
| crypto | `hmac-sha256@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.004 | 5% |
| crypto | `sha2-256@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| crypto | `curve25519-ed-verify@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.185 | 4% |
| crypto | `curve25519-x25519@wolfssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.038 | 0% |
| crypto | `sha3-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| crypto | `sha3-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.036 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 3% |
| crypto | `chacha-seal@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.015 | 2% |
| crypto | `chacha-open@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.016 | 2% |
| crypto | `hmac-sha512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 2% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0 | 6% |
| crypto | `sha2-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 2% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 7% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.009 | 1% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.006 | 2% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0 | 0.044 | 2% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.033 | 0% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.051 | 2% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 56% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| data | `map-count-u64` | 0.727 | 0 | 0 | 26.5 | 0% | 0.061 | 0.061 | 3.88 | 220 | 22% |
| data | `zone-allocate` | 0.436 | 0.051 | 0 | 15.5 | 3% | 0.256 | 0.256 | 0 | 90.7 | 11% |
| data | `map-remove-u64` | 2.42 | 0 | 0 | 254 | 2% | 0.167 | 0.167 | 4.58 | 471 | 12% |
| data | `arena-allocate` | 0 | 0 | 0 | 5.08 | 0% | 0 | 0 | 0 | 3.19 | 0% |
| data | `random-next` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| data | `bits-uleb128` | 0 | 0 | 0 | 15.3 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.818 | 0% | 0 | 0 | 0 | 2.82 | 0% |
| data | `heap-allocate-free` | 0.167 | 0 | 0 | 2.67 | 0% | 0 | 0 | 0.064 | 2.38 | 0% |
| data | `map-count-bytes` | 1.06 | 0 | 0 | 59.2 | 0% | 0.118 | 0.118 | 3.77 | 220 | 6% |
| data | `random-normal` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.082 | 3% |
| data | `random-shuffle` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.19 | 0% | 0.048 | 0.048 | 0.048 | 18.7 | 0% |
| data | `vec-push-u64` | 0.2 | 0 | 0.314 | 44 | 1% | 0.2 | 0.2 | 7.77 | 1.91e+03 | 61% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `sort-u64` | 0 | 0 | 0 | 0.089 | 0% | 0 | 0 | 0 | 0.018 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.037 | 0% |
| data | `region-allocate` | 1.93 | 0 | 0 | 30.9 | 3% | 0.055 | 0.055 | 29.8 | 1.29e+03 | 38% |
| data | `tree-build` | 0.028 | 0 | 0.076 | 9.4 | 0% | 0.041 | 0.041 | 6.95 | 1.31e+03 | 76% |
| data | `sort-f64` | 0 | 0 | 0 | 0.091 | 1% | 0 | 0 | 0 | 0.015 | 0% |
| data | `vec-append-bytes` | 0.044 | 0 | 0.055 | 3.51 | 1% | 0.028 | 0.028 | 6.97 | 1.27e+03 | 52% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| images | `jpeg-encode-444@simd` | 0 | 0 | 0 | 0 | 3% | 0 | 0 | 0 | 44.5 | 6% |
| images | `jpeg-decode-420@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.214 | 0% |
| images | `jpeg-decode-444@simd` | 0 | 0 | 0 | 0.273 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-420` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-444` | 0 | 0 | 0 | 0.273 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `qoi-encode-rgba` | 0 | 0 | 0 | 0.111 | 0% | 0 | 0 | 0.444 | 84.2 | 5% |
| images | `qoi-encode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.4 | 73 | 2% |
| images | `jpeg-decode-444@stb` | 0 | 0 | 0 | 0.273 | 1% | 0 | 0 | 1.46 | 232 | 2% |
| images | `jpeg-decode-420@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `qoi-decode-rgba` | 0 | 0 | 0 | 0.105 | 1% | 0 | 0 | 0 | 0.158 | 4% |
| images | `qoi-decode-rgb` | 0 | 0 | 0 | 25.6 | 2% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.143 | 2% |
| images | `png-decode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.375 | 0% |
| images | `png-decode-rgb@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-decode-gray@libpng` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| images | `png-decode-rgba@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.429 | 105 | 0% |
| images | `png-decode-gray@stb` | 0 | 0 | 0 | 0 | 1% | 0.053 | 0.053 | 0.053 | 8.58 | 0% |
| images | `png-decode-rgb@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.375 | 68.1 | 0% |
| images | `png-decode-gray` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.053 | 0% |
| images | `jpeg-encode-444` | 0 | 0 | 0 | 0 | 3% | 0 | 0 | 0 | 44.8 | 0% |
| images | `png-encode-rgba@libpng` | 0 | 0 | 0 | 0.6 | 1% | 0 | 0 | 0 | 187 | 0% |
| images | `png-encode-rgba` | 0 | 0 | 0 | 0.6 | 1% | 0 | 0 | 0 | 218 | 0% |
| images | `png-encode-rgb@libpng` | 0 | 0 | 0 | 85 | 1% | 0 | 0 | 0 | 13 | 0% |
| images | `png-encode-rgb` | 0 | 0 | 0 | 85 | 1% | 0 | 0 | 0 | 155 | 2% |
| images | `jpeg-encode-444@stb` | 0 | 0 | 0 | 0 | 3% | 0 | 0 | 0 | 36.5 | 1% |
| images | `png-encode-gray@libpng` | 0 | 0 | 0 | 0.053 | 0% | 0 | 0 | 0 | 7.37 | 0% |
| images | `png-encode-gray` | 0 | 0 | 0 | 0.053 | 0% | 0 | 0 | 16 | 534 | 2% |
| images | `png-encode-rgba@stb` | 0 | 0 | 0 | 0.6 | 1% | 0 | 0 | 0.4 | 303 | 0% |
| images | `png-encode-rgb@stb` | 0 | 0 | 0 | 85 | 1% | 0 | 0 | 0.5 | 146 | 0% |
| images | `png-encode-gray@stb` | 0 | 0 | 0 | 0.053 | 0% | 0 | 0 | 36 | 1.45e+03 | 5% |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.229 | 0% | 0.021 | 0.021 | 0 | 2.48 | 0% |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.023 | 0% | 0.002 | 0.002 | 0 | 0.159 | 0% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 4.43 | 1% | 0 | 0 | 0 | 0.009 | 0% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.011 | 1% | 0.002 | 0 | 0 | 0.216 | 0% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.308 | 0% | 0.051 | 0.051 | 0.026 | 10.4 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.441 | 0% | 0.029 | 0.029 | 0 | 2.06 | 0% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.03 | 1% | 0.003 | 0.003 | 0 | 0.436 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.006 | 0% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.041 | 0% | 0.005 | 0 | 0 | 0.416 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.082 | 0% | 0.007 | 0.015 | 0 | 1.29 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.182 | 0% | 0.015 | 0.015 | 0 | 2.54 | 1% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0 | 2% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.006 | 0% | 0.001 | 0.001 | 0 | 0.102 | 1% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0.011 | 1% | 0 | 0 | 0 | 0.011 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.008 | 0% | 0.003 | 0 | 0 | 0.361 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0 | 0% | 0.016 | 0.016 | 0 | 1.16 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.103 | 0% | 0 | 0 | 0 | 0.059 | 0% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0.097 | 0% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.074 | 0% | 0 | 0 | 0 | 0.147 | 0% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.03 | 0% | 0 | 0 | 0 | 0.061 | 1% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.073 | 0% | 0 | 0 | 0 | 0.195 | 0% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.04 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.145 | 0% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.063 | 0% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.227 | 0% | 0 | 0 | 0 | 5.82 | 1% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.66 | 0% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.004 | 0% | 0.004 | 0.004 | 0.007 | 0.645 | 2% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.609 | 1% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.26 | 0% | 0 | 0 | 0 | 0.427 | 1% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0.037 | 0% | 0 | 0 | 0 | 0.148 | 0% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.048 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.049 | 0% | 0 | 0 | 0 | 0.019 | 0% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 0.133 | 0% | 0 | 0 | 0 | 3.18 | 0% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 0.026 | 0% | 0.021 | 0.021 | 5.97 | 755 | 44% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.589 | 0% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.019 | 0% | 0 | 0 | 0 | 0.022 | 0% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.047 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0 | 4% |
| numbers | `big-power-modulo` | 0.008 | 0 | 0 | 0.131 | 0% | 0 | 0 | 0 | 0.026 | 0% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.062 | 0% | 0 | 0 | 0 | 0.046 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0.018 | 1% | 0 | 0 | 0 | 0.705 | 0% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 2% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.024 | 2% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0.025 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.027 | 0% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0 | 2% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.127 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0.121 | 0% |
| numerics | `u128-modulo@clang` | 0 | 0 | 0 | 0.4 | 1% | 0 | 0 | 0 | 0 | 5% |
| numerics | `u128-modulo` | 0 | 0 | 0 | 0.4 | 1% | 0 | 0 | 0 | 0 | 21% |
| numerics | `masked-gain-f32-4k@o3` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k` | 0 | 0 | 0 | 0.002 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-4k` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k@o3` | 0 | 0 | 0 | 0.002 | 1% | 0 | 0 | 0 | 0.004 | 0% |
| numerics | `masked-gain-f32-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.077 | 0% |
| numerics | `masked-gain-f32-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 19% |
| numerics | `i128-multiply@clang` | 0 | 0 | 0 | 0.077 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-multiply` | 0 | 0 | 0 | 0.077 | 1% | 0 | 0 | 0 | 0 | 1% |
| numerics | `bits-multiply-wide@clang` | 0 | 0 | 0 | 0.034 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `bits-multiply-wide` | 0 | 0 | 0 | 0.034 | 1% | 0 | 0 | 0 | 0 | 2% |
| numerics | `u128-divide-by-u64@clang` | 0 | 0 | 0 | 0.286 | 3% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-modulo-by-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 16% |
| numerics | `u128-divide-by-u64` | 0 | 0 | 0 | 0.286 | 3% | 0 | 0 | 0 | 0 | 8% |
| numerics | `u128-modulo-by-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-modulo@clang` | 0 | 0 | 0 | 0.5 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-modulo` | 0 | 0 | 0 | 0.5 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-f16-mixed` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.027 | 0% |
| numerics | `u128-divide@clang` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0.2 | 0% |
| numerics | `u128-divide` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0.2 | 0% |
| numerics | `reduced-narrow-f16` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-divide` | 0 | 0 | 0 | 0.5 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-divide@clang` | 0 | 0 | 0 | 0.5 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply@clang` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.017 | 0% |
| numerics | `masked-invert-u8-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| numerics | `masked-invert-u8-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| numerics | `masked-invert-u8-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply-wide-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| numerics | `slice-crop-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| numerics | `slice-reversed-read` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.009 | 3% |
| numerics | `reduced-widen-f16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| numerics | `u128-add-carry@clang` | 0 | 0 | 0 | 0.037 | 1% | 0 | 0 | 0 | 0.037 | 0% |
| numerics | `reduced-widen-f16` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-add-carry` | 0 | 0 | 0 | 0.037 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-reversed-read` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-crop-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.002 | 0% |
| numerics | `slice-transpose-copy` | 0 | 0 | 0 | 0.038 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-transpose-copy` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.051 | 0% |
| numerics | `reduced-narrow-bf16` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16-mixed` | 0 | 0 | 0 | 0.006 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-bf16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.029 | 0% |
| regex | `rebar-words-ru@pcre2-jit` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 0 | 2 | 23% |
| regex | `rebar-words-ru@pcre2` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 0 | 0.5 | 0% |
| regex | `rebar-words-ru@re2` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 0 | 0.5 | 11% |
| regex | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-words-en@pcre2-jit` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0.3 | 6% |
| regex | `regex-variants` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-en` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 5% |
| regex | `regex-level@pcre2-jit` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.012 | 1% |
| regex | `rebar-alternation-casei-ru` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0.008 | 0.291 | 4% |
| regex | `rebar-words-en@pcre2` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0.1 | 0% |
| regex | `rebar-capture-en` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 4% |
| regex | `rebar-alternation-casei-en` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0.005 | 0.017 | 3% |
| regex | `rebar-words-en` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-words-ru` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 1 | 31 | 0% |
| regex | `rebar-literal-ru` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-ru@pcre2-jit` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-compile@re2` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-replace@pcre2-jit` | 0 | 0 | 0 | 4.8 | 1% | 0 | 0 | 0 | 0.067 | 0% |
| regex | `regex-ip@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.029 | 0% |
| regex | `rebar-alternation-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-ru` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-ip` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru@pcre2-jit` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0 | 0.02 | 1% |
| regex | `rebar-literal-en@re2` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0.001 | 3% |
| regex | `rebar-words-en@re2` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-ru@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-captures@pcre2-jit` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0.035 | 0% |
| regex | `rebar-literal-en@pcre2-jit` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0.02 | 0.224 | 0% |
| regex | `regex-level` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 1% |
| regex | `regex-script` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-variants@re2` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-ru@re2` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-script@re2` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru@re2` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0.02 | 4.22 | 0% |
| regex | `regex-compile@pcre2-jit` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-replace@pcre2` | 0 | 0 | 0 | 4.8 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-script@pcre2-jit` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0.077 | 1% |
| regex | `regex-level@pcre2` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| regex | `rebar-literal-casei-ru` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 1% |
| regex | `regex-replace` | 0 | 0 | 0 | 4.8 | 1% | 0 | 0 | 0 | 4.8 | 1% |
| regex | `regex-captures` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-level@re2` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-ip@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| regex | `rebar-alternation-casei-ru@pcre2-jit` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| regex | `rebar-literal-en@pcre2` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-capture-en@pcre2-jit` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| regex | `regex-captures@re2` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-replace@re2` | 0 | 0 | 0 | 4.8 | 1% | 0.067 | 0.067 | 6.91 | 822 | 12% |
| regex | `regex-ip@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| regex | `rebar-letters-ru@pcre2` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-variants@pcre2-jit` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0.133 | 0% |
| regex | `rebar-alternation-casei-en@re2` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-capture-en@re2` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-script@pcre2` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0.046 | 0% |
| regex | `rebar-alternation-casei-en@pcre2-jit` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0 | 0.005 | 0% |
| regex | `regex-compile` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| regex | `rebar-alternation-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-capture-en@pcre2` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-captures@pcre2` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0.018 | 0% |
| regex | `rebar-alternation-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| regex | `rebar-alternation-ru@pcre2-jit` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| regex | `rebar-alternation-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-ru@re2` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-casei-ru@pcre2` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| regex | `regex-variants@pcre2` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| regex | `rebar-literal-casei-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-casei-en@pcre2` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0 | 0.003 | 0% |
| regex | `rebar-literal-casei-ru@re2` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-literal-casei-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-ru@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-ru@pcre2` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-literal-casei-ru@pcre2` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-literal-ru@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| scripts | `regex-script` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| scripts | `regex-script@pcre2` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 0 | 0.078 | 0% |
| scripts | `unicode-script-lookup` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 2% |
| scripts | `unicode-script-runs` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-scan` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-point-select` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-insert` | 0 | 0 | 0 | 0.893 | 1% | 0 | 0 | 0.071 | 0.893 | 0% |
| text | `text-split` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 2% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.087 | 1% |
| text | `text-find` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 0.04 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| text | `regex-compile` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0.033 | 0% | 0 | 0 | 0 | 0.1 | 0% |
| text | `regex-replace@pcre2` | 0.021 | 0 | 0.167 | 4.5 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.1 | 3% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0.04 | 1% | 0 | 0 | 0 | 0.12 | 0% |
| text | `locale-integer-de` | 0.083 | 0 | 0.194 | 2.72 | 1% | 0 | 0 | 0 | 0.083 | 0% |
| text | `locale-decimal-de` | 0.111 | 0 | 0.222 | 2.85 | 0% | 0 | 0 | 0 | 0 | 3% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.385 | 0% |
| text | `regex-variants` | 0 | 0 | 0 | 5.76 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `text-replace` | 0.003 | 0 | 0.023 | 0.701 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-lower` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.065 | 1% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.048 | 1% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.031 | 1% |
| text | `regex-level` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-i64` | 0.042 | 0 | 0.125 | 4.18 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-ip` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| text | `text-format-f64` | 0.105 | 0 | 0.474 | 27.2 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-captures` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.031 | 0% |
| text | `regex-replace` | 0.021 | 0 | 0.167 | 4.5 | 0% | 0.062 | 0.062 | 6.92 | 821 | 12% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 5.76 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-aes@wolfssl` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| tls | `tls-aes@openssl` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.008 | 44% |
| tls | `tls-handshake@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.006 | 0.348 | 0% |
| tls | `tls-chacha@wolfssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.005 | 0% |
| tls | `tls-chacha@openssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.002 | 0% |
| tls | `tls-handshake@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.019 | 0.316 | 0% |
| tls | `tls-handshake` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.006 | 0.31 | 3% |
| tls | `tls-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-aes` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.012 | 2% |
| tls | `tls-chacha` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.004 | 0% |
| tls | `tls-small@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-small@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| wire | `hex-decode` | 0 | 0 | 0 | 0.056 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-dom` | 0 | 0 | 0 | 0.022 | 0% | 0.011 | 0.011 | 6.99 | 201 | 50% |
| wire | `hex-encode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 3.01 | 3% |
| wire | `base64-decode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.071 | 1% |
| wire | `xml-read` | 0 | 0 | 0 | 0 | 0% | 0.01 | 0.01 | 0.02 | 0.806 | 5% |
| wire | `xml-write` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 7.01 | 226 | 45% |
| wire | `url-parse` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 0% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.003 | 0.028 | 0% |
| wire | `csv-read` | 0 | 0 | 0 | 0.014 | 1% | 0 | 0 | 0 | 0.021 | 0% |
| wire | `json-read` | 0 | 0 | 0 | 0 | 0% | 0.003 | 0.003 | 3.98 | 127 | 49% |
| wire | `toml-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.043 | 1.29 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0.968 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.056 | 0% |
| wire | `url-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0.002 | 0% | 0.005 | 0.005 | 4 | 154 | 57% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 83 | 150 | 54% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0.027 | 0% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.028 | 0.858 | 0% |
| x509 | `x509-trust@openssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 11% |
| x509 | `x509-chain@wolfssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.024 | 0% |
| x509 | `x509-chain` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.022 | 6% |
| x509 | `x509-chain@openssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0.002 | 0.156 | 4% |
| x509 | `x509-trust@wolfssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| x509 | `x509-trust` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
