# Checking secret-dependent code

For each routine, write down which arguments and memory contents are
secret, which sizes and addresses are public, and where a result may be
revealed. Keep the public inputs fixed and vary the secrets. The sequence
of branches and memory addresses must stay the same. Neither operand of
division or remainder may depend on a secret. Include error paths, implicit
checks and calls in that review. A mask stays secret even when its only
possible values are zero and all ones.

For example, `bits.ct_select(bits.ct_lt(x, y), x, y)` returns the smaller
unsigned word. The comparison returns all ones when `x < y` and zero
otherwise. `bits.ct_eq` does the same for equality. The three operations in
`core/bits` work on `u32`. Selection takes each set bit from the first
choice and each clear bit from the second. Branching on the answer or
using it to pick a table entry can undo the protection.

Clear caller-owned scratch on every normal and error return with
`mem.zero_explicit(bytes)` from `core/mem`. The mutable slice must be
valid, its address and length public. A volatile store writes each byte
once, even if nothing reads it afterwards. A compiler barrier follows
the loop, including for an empty slice. This gives no device fence and
clears no other copy, register spill or saved context. A trap can prevent
cleanup.

## Exercise TLS streams

With OpenSSL 3 on PATH, Python linked to OpenSSL 3 and a GnuTLS 3
shared library, run the independent peer checks from the repository root.

```sh
refine compile --library=. scripts/crypto/tls.ldn -o /tmp/landin-tls
python3 scripts/crypto/tls_peers.py /tmp/landin-tls
```

Use `--openssl` and `--gnutls-library` to name tools outside the search
paths. The test issues a disposable Ed25519 chain and relays fragmented
traffic over local socket pairs in both roles. Each peer checks the
negotiated profile, splits the application message and tests clean closure
and premature EOF with ChaCha20-Poly1305 and AES-128-GCM. GnuTLS
requests a key update and its client also checks that the Landin server
chooses ChaCha20-Poly1305 when AES appears first. The regular runtime
fixture uses an in-memory transport with repeatable test inputs. Neither
exercise extends the primitive audits to the TLS implementation.

## What the gate runs

`scripts/crypto/evidence.py` runs the checks below by name. It prints
one line for each check with its counts, then a table. A check that
cannot run fails. That includes a missing compiler, Z3, C compiler or
wolfSSL, a skipped compiled control, a missing routine and a vector file
whose digest is not pinned. It also includes a solver's `unknown` and a
Z3 or wolfSSL other than the development shell's. The gate's `crypto`
job runs the batch checks with the debug compiler. A full gate also runs
the four scheduled checks in `crypto-schedule`. The runner supplies the C
compiler and the flake supplies Z3 and wolfSSL. The checks run offline.

| Check | What it runs | When |
|---|---|---|
| `hash-flow` | `hash_flow.py`: ten hash and KDF kernels at `speed` on the eleven native targets | every batch |
| `aead-flow` | `aead_flow.py`: 24 AEAD and comparison audits, four more on x86-64 and arm64, the nine routines `gcm.encrypt_block` reaches and the four `seal` and `open` wrappers on eleven targets by four profiles | every batch |
| `curve-flow` | `curve_flow.py`: 39 curve and helper routines, 44 on Cortex-M0 and Xtensa and 45 on RV32, on eleven targets by four profiles | every batch |
| `compiled-controls` | `test_crypto` and `test_crypto_curve` with `LANDIN_REFINE` set, a skip failing | every batch |
| `machine-controls` | `machine_flow.py --controls`: 13 controls on the fourteen targets, each leaky one refused | every batch |
| `machine-flow` | `machine_flow.py`: the emitted code on fourteen targets at each one's first CPU level by four profiles, 95 routines on x86-64, arm64 and Cortex-M0, 96 on Xtensa and wasm32, 97 on RV32, 94 on wasm32-wasi and wasm32-browser and 91 on RV64 | every batch |
| `field-proof` | `field.py`'s twenty groups under Z3 4.16.0, the narrowed 29-bit product bound and a strict bound on the third 32-bit limb refuted | every batch |
| `limb-proof` | `limb_math.py` at 8, 16, 32 and 64 bits, each broken variant refuted | every batch |
| `arithmetic-proof` | Poly1305 and Ed25519 scalar arithmetic under Z3, including four counterexamples | every batch |
| `arithmetic-oracle` | the compiled private routines against Python integers | every batch |
| `wycheproof` | the eight Wycheproof files under `compiler/tests/crypto/wycheproof`, the AEAD files also on a copy of the library compiled with the 32-bit kernels of Cortex-M and of RV32 and Xtensa, the RFC 7748 and RFC 8032 vectors | every batch |
| `erasure-fixtures` | `erasure.py check`: the twelve stack-scan fixtures are what the generator writes | every batch |
| `erasure-control` | `erasure.py control`: with the Keccak row's, any of the four BLAKE3 output blocks' or one of two 32-bit AEAD wipes removed, the scan finds the copy | every batch |
| `machine-matrix` | `machine_flow.py`: the same inventories at every CPU level of the fourteen targets by four profiles, the matrix printed | the nightly schedule, a full dispatch and `Gate: complete` |
| `wolfssl` | SHA-256, both AEADs and Curve25519 compared with wolfSSL 5.9.1 | the nightly schedule, a full dispatch and `Gate: complete` |
| `seeded` | Split updates, AEADs and curves against wolfSSL, unkeyed BLAKE3 against its vectors and a SHA-256 padding control | the nightly schedule, a full dispatch and `Gate: complete` |
| `million` | RFC 7748's million-step chain, checked against wolfSSL every 10,000 steps | the nightly schedule, a full dispatch and `Gate: complete` |

The word and wipe controls, `controls.py`, run in the first Linux x86-64
debug compiler shard, as described below. A full gate's `crypto-timing`
job runs the [timing checks](#timing-checks) once on each Linux host.
The throughput figures and symbol sizes later in this document are
local measurements. No gate runs them.

In the development shell, run the gate's checks against its debug
build with `python3 scripts/crypto/evidence.py batch`. On Linux, `batch
schedule` runs all of them; the shell on macOS has no wolfSSL, so there
the three wolfSSL checks fail as unable to run. Name one check to run it
alone. `--refine` names another compiler.

### Vector coverage and replay

The eight files come from
[Wycheproof at the pinned revision](https://github.com/C2SP/wycheproof/tree/cb2308fa39a7451e03405ef4796d62dc9924d82d/testvectors_v1).
On a refresh compare each case by file and `tcId`, including its group,
inputs, output, flags and disposition. Review additions and removals too
before changing the pins, policy exceptions and counts together.

| File | Checked results | Other dispositions |
|---|---|---|
| `aes_gcm_test.json` | AES-128, 40 valid and 27 invalid. AES-192, 37 and 27. AES-256, 39 and 27 | 119 other IV lengths excluded (113 valid, 6 invalid) |
| `chacha20_poly1305_test.json` | 256 valid, 60 invalid | 9 other IV lengths excluded (all invalid) |
| `x25519_test.json` | 264 valid, 254 acceptable | 31 of these produce zero and require refusal |
| `ed25519_test.json` | 117 valid accepted, 64 invalid refused | Of 29 acceptable, the 21 under a mixed-order key accepted and the 8 under a small-order key refused (D7942) |
| `hmac_sha256_test.json` | 33 full tags accepted, 54 refused | All 87 truncated tags refused |
| `hmac_sha512_test.json` | 33 full tags accepted, 54 refused | All 87 truncated tags refused |
| `hkdf_sha256_test.json` | 83 outputs matched | 3 requests for 8,161 bytes refused without writing |
| `hkdf_sha512_test.json` | 80 outputs matched | 3 requests for 16,321 bytes refused without writing |

Run `python3 scripts/crypto/evidence.py seeded` to repeat the scheduled
2,098 cases with seed 24301. Each of SHA-256, SHA-512, all four SHA-3
widths, both HMACs and both HKDFs has 114 cases. SHAKE128 and SHAKE256
have 108 each. The runner compares random partitions, including empty
updates, with wolfSSL on the whole input. Lengths straddle block,
padding and sponge rate boundaries. SHAKE also squeezes across a rate
boundary. For BLAKE3 the 35 unkeyed
[reference messages](https://github.com/BLAKE3-team/BLAKE3/blob/1.5.5/test_vectors/test_vectors.json)
include both sides of the 1,024-byte chunk boundary. Each runs with 32
and 131 output bytes, for 70 comparisons. Each AEAD key width and
ChaCha20-Poly1305 have 112 cases, as do X25519 and Ed25519. A changed
tag must leave the entire output unchanged on refusal.

A streaming mismatch reports the algorithm, zero-based case number,
message prefix length, update lengths and output length. The runner
shortens the failing prefix where the oracle allows it, merges adjacent
updates and repeats the reduced case. To check the check, it compiles a
private copy of SHA-256 with padding byte `0x81` in place of `0x80`.
It must detect the difference and reproduce it with one empty update.

The runtime fixture `crypto-corpus` takes the high byte after each step
of a 32-bit linear congruential generator seeded with `0x9e3779b9`.
Two records exercise all 19 variants. It hashes 3,410 output bytes in
call order and returns 42 only after verification and a match with
`359ae8553cc5b2ded40528c1858a2baffe7fb40ff5b6c205841f5442cf550d6b`.
The same oracle runs on hosted targets, WebAssembly and firmware.
The [firmware corpus](../environments/cortex-m/README.md#the-corpus-inventory)
records the constrained image limits separately from larger-map runs.

### Poly1305 and Ed25519 arithmetic

Run both checks with `python3 scripts/crypto/evidence.py arithmetic-proof
arithmetic-oracle`. The models in `scripts/crypto/arithmetic_proof.py`
assume Landin operations, valid disjoint buffers and a zeroed initial
Poly1305 state. The proof composes integer identities with word bounds.
For each column the input plus incoming carry equals the output digit
plus the radix times the outgoing carry. Weighting by digit position
cancels the internal carries. A borrow counts as a negative carry.

* Poly1305 uses radix B = 2¹³ on 32-bit targets and B = 2²⁶ on
  64-bit targets. Each block starts with limb zero below 52 × B and
  the remaining limbs below B. Adding the block and folding the top
  carry leaves every limb at most B + 4. Each product column fits
  in 32 or 57 bits respectively. The last product column has no factors
  of five, so its folded carry restores the starting bound. This proves
  the block step for any number of blocks. Finish reduces modulo
  2¹³⁰ − 5 before adding the pad modulo 2¹²⁸.
* `ed_mul_add` produces the exact 64-byte sum. Starting with zero,
  `ed_reduce` maintains the canonical residue of the prefix after each
  of 512 bits. The shifted value needs at most one subtraction of the
  order. The model checks the intentional wrapping subtractions in
  `ed_borrow` byte by byte. On every target the reduction subtracts
  in 16-bit digits as it shifts, then uses the final borrow to select
  the shifted value or the difference.

Z3 must find counterexamples for 14-bit limbs, losing the first carry,
omitting the third finish pass and changing an order byte. The third
pass control lets the first remainder and carry vary independently.
Under the tighter block invariant a carry leaves a small remainder,
so the second pass never carries out. Dropping only the third pass
would give the same tag on those inputs. The oracle also calls finish
directly with 2¹³¹ − 1 to exercise the third pass outside that bound.

`scripts/crypto/arithmetic.py` pins the Poly1305 section and the scalar
file by digest, including comments. Review any change against the models
before updating a digest. The oracle compiles those same routines with
test callers at `speed`. It selects each Poly1305 width in turn on the
host by fixing the word-size condition and compares intermediate and final results at
the moduli, on maximal digits and across long carry chains. The source
match and examples leave the translation into solver formulas and the
compiler outside the proof.

## Inspect the compiler output

Run from the checkout in the development shell. Set `REFINE` to the
compiler being evaluated. Keep the commit, target, level, optimization
and specialization settings with the results.

```sh
python3 scripts/script_tests.py test_crypto
python3 scripts/crypto/controls.py "$REFINE"
work=$(mktemp -d)
"$REFINE" compile --library=. --optimize=speed --emit=ir \
    scripts/crypto/control.ldn -o "$work/control.ir"
python3 scripts/crypto/ct.py "$work/control.ir" @ct_select mask yes no
```

The last command marks the three parameters secret in the compact IR
that the backend receives. Use a link name for an export or prefix a
unique internal routine name with `@`. An unlisted scalar argument is
public. The checker propagates secrets through values and local slots
until another pass adds nothing, including across loop edges. Once a slot
holds a secret, every read counts as secret. An indirect read returns
secret data even at a public address. This can reject safe code.

The checker rejects secret branch conditions, addresses, division
and remainder operands, shift counts, comparisons and logical negation.
Even returning `x < y` can introduce a branch when the backend turns
the comparison into a boolean on Cortex-M0 or Xtensa. Use a word mask
and keep it as a word. The same restriction applies on every target.
Unsupported operations such as calls left after inlining, assembly and
indirect stores also stop the check. Run it on scalar routines and review
the surrounding program separately, including how it uses the result.

The first Linux x86-64 debug compiler shard runs the controls at speed
for the eleven native and three WebAssembly targets at their default
levels. The sources and
reviewed output live under `compiler/tests/crypto` so changes to them
invalidate a previous compiler pass. The commands under `scripts/crypto`
link there. The three word routines must pass and the leaky controls must
fail for the expected reason. The IR must keep the volatile byte store
and compiler barrier in the wipe and both inlined callers. A caller that
does not inline must still call the wipe. One caller clears a local
array that nobody reads again.

For these controls the gate compares complete assembly bodies with the
records under `compiler/tests/crypto/assembly`. It includes the exported
equality and minimum routines, the three word operations, the wipe and
both callers. A separate control records the complete body of
`mem.equal_constant_time`. Follow its public length check and byte loop
through the final zero test. Cortex-M0 may branch on the returned bit
after the loop. Local label numbers may change if their uses move with
them. The two FreeBSD targets share the corresponding Linux records. On
the WebAssembly targets the records are the disassembled functions of
the module, and each wipe must hold exactly one store of zero.
When a comparison fails, trace the input registers, branches and
addresses through the printed diff before editing a record. In particular,
check the literal shift count, including the register loaded with 31 on
Xtensa, and follow the wipe from entry through its loop test, byte store,
increment and exit. A changed register allocation also needs this review.
The IR checker cannot see a later instruction selection change in a
routine outside these records; the [emitted-code check](#check-the-emitted-code)
can.

For each shipping configuration, inspect the final machine code too.
Trace conditions, effective addresses and variable-latency instructions
back to their inputs. Check the actual processor's instruction timings.
Repeat after changing the compiler, options or target. Neither this
discipline nor a timing sample rules out speculative execution, power
or electromagnetic leakage.

## CPU levels and throughput

D7579 lists the opt-in CPU levels. The assembler checks in
`machine_flow.py` require the accelerated instructions in their kernels
and reject them elsewhere on levels lacking the feature. At speed the
full-block ChaCha XOR uses 16-byte vectors on arm64 and on x86-64 v1 and
v2, and 32-byte vectors from v3. A short tail stays scalar. The RISC-V
vector SHA helpers set a length of four for each group of rounds.
On Arm the SHA-2 path accelerates SHA-256. SHA-512 retains the portable
rounds even when the level exposes SHA-512 instructions. Both RV64
crypto levels use portable AES-GCM. On x86-64, SSSE3 and AVX2 alone
leave the routines other than ChaCha portable. For dynamically linked
Linux executables at `x86-64-v3-crypto`, the ELF ISA note specifies v3.
Check AES-NI, PCLMULQDQ and SHA support separately before deployment.

These Linux measurements use `--optimize=speed`, the shared library
wrappers from `scripts/crypto/aead.py` and `reference.py`, and wolfSSL
5.9.1 on the same host. Each cell gives Landin / wolfSSL in MiB/s,
the median of five runs. Each run seals sixteen 4 KiB messages with
13 bytes of associated data or hashes 256 inputs of 64 KiB. The x86-64
host lacks v4. The figures include wrapper costs and describe these
runs only.

| Level | ChaCha20-Poly1305 seal | AES-256-GCM seal | SHA-256 |
| --- | ---: | ---: | ---: |
| `x86-64-v1` | 109.52 / 258.84 | 18.52 / 215.03 | 84.51 / 1228.88 |
| `x86-64-v2` | 106.82 / 254.34 | 18.43 / 214.72 | 85.53 / 1227.45 |
| `x86-64-v3` | 107.15 / 260.77 | 18.51 / 215.20 | 83.67 / 1227.22 |
| `x86-64-v3-crypto` | 108.48 / 248.31 | 33.24 / 208.48 | 257.66 / 1232.01 |
| `armv8-a` | 266.22 / 362.46 | 52.55 / 135.79 | 180.72 / 332.60 |
| `armv8.1-a` | 264.76 / 361.16 | 52.60 / 135.82 | 180.56 / 331.74 |
| `armv8-a+crypto` | 265.84 / 363.34 | 114.43 / 135.94 | 209.53 / 333.96 |
| `armv8-a+crypto+sha3` | 266.06 / 359.43 | 114.36 / 135.98 | 211.06 / 333.82 |

For the Hazard3 RAM images, run `scripts/crypto/boards.py build` with
`--board rp2350_hazard3` and once more with
`--hazard3-level rv32imac_zbb_zbkb` in a second directory. For set zero,
GNU size reports 8,694 text bytes for ChaCha seal at `rv32imac` and
8,666 at `rv32imac_zbb_zbkb`. GCM seal takes 9,350 and 9,326 bytes.
Both images in each pair have 8 bytes of data and 260 bytes of BSS.
The board result and the JSON judgment summary record the CPU level.
For older results without a level, the summary gives `null`.

On the same RP2350 Hazard3, the two builds gave these cycles per
operation at 12 MHz from `mcycle`. Each column used the same compiler,
seed (`r29.120-boards`) and inputs. The [board procedure](#on-the-boards)
loaded each of the 16 RAM images three times per level. Each operation
gave one count across all 16 secrets and all three loads. All checksums
matched. At both levels the control detected the deliberate 15-cycle
difference (p = 0.0005). The boot check restored the fixed Hazard3 image.

| Operation | `rv32imac` | `rv32imac_zbb_zbkb` |
| --- | ---: | ---: |
| X25519 | 28,359,717 | 28,359,717 |
| Ed25519 signing | 103,311,278 | 103,311,278 |
| ChaCha20-Poly1305 seal | 45,443 | 44,163 |
| ChaCha20-Poly1305 refused open | 33,019 | 32,379 |
| AES-256-GCM seal | 654,240 | 653,394 |
| AES-256-GCM refused open | 390,749 | 390,319 |

## Check the emitted code

The IR audits below read what the backend receives, so they cannot see
a branch the backend makes on its own, such as Cortex-M0 and Xtensa
turning a comparison into a truth value. `scripts/crypto/machine_flow.py`
reads what the backend emits: the assembly file on the eleven native
targets and the module on the three WebAssembly targets. It checks the
hash, AEAD and curve inventories (95 routines on x86-64, arm64 and
Cortex-M0, 96 on Xtensa and wasm32, 97 on RV32, 94 on wasm32-wasi and
wasm32-browser, 91 on RV64, the nine `gcm.encrypt_block` reaches among
them) at every CPU level
`refine targets` lists, by the four profiles none/off, size/off,
size/auto and speed/auto, and prints the matrix.

```sh
python3 scripts/crypto/machine_flow.py "$REFINE"
python3 scripts/crypto/machine_flow.py "$REFINE" --target cortex-m0 --level armv7-m --profile speed/auto
python3 scripts/crypto/machine_flow.py "$REFINE" --controls
```

Each routine starts with its secret arguments, the same ones the IR
audits name, and its public addresses and lengths. The hash inventory includes
SHA-2's start, update, finalization and digest store, which carry the
secret words HMAC and Ed25519 signing hash. A hash state's status,
buffered count and message length are public fields and its chaining
words and buffered bytes secret: a secret stored in a public field is a
finding, and a call to a checked routine leaves those fields public.
`test_crypto.py`'s `test_compiled_digest_store_leak` adds a branch on
the digest word to `store_512` and requires the finding. The checker follows
every register, flag, stack slot and caller buffer through each path
until nothing changes, with value ranges for public indices. A finding
is a conditional branch, a WebAssembly `select` or a memory address fed
by a secret, a division or remainder with a secret operand, a variable
shift count that is secret, or a multiply the level lists as
variable-latency with a secret operand. A native conditional move or
select (`cmov`, `csel`, `cset`) reads the flags as data: its result is
secret, and a branch or address it feeds is the finding. A
WebAssembly `select` is refused itself, since an engine may compile it
to a branch. Only Cortex-M3's long multiplies
at `armv7-m` are on that list: they end early on small operands. The
x86-64, arm64, RV64, RV32 and Xtensa multiplies these levels emit, and
Cortex-M0, M4, M7 and M33's, take the same time for every operand. A call
must reach a routine of the inventory, under the contract of what it
reads and writes, or one of the helpers the checker knows; any other
callee is refused. A narrowing conversion is accepted only where its
range is proved, since its check would otherwise branch. An instruction
the decoder does not know stops the check.

The public wrappers, `seal` and `open` of both AEADs, signing and the
exchange, and `mem.equal_constant_time`, may disclose one status. It is a
single test against zero, made after the whole result is folded and
outside any loop; `open` may branch on the comparison's bit. A status tested
before then, such as a tag compared byte by byte with an early return,
is refused. The IR audit of `aead_flow.py` checks the same disclosure in
the wrappers before lowering. Its conversions to the status are checked
ones.

A routine the checker cannot clear may pass on a reviewed record in
`compiler/tests/crypto/machine-reviewed.txt`. The record names the target,
level, profile and routine, and the first 16 digits of the body's SHA-256
as the check prints them. A changed body fails, and so does a record for
a body the check clears. No routine needs one today.

`--controls` checks 13 controls on each target's first level at
speed/auto. The leaks of a branch, a table lookup, a division, an
unproved narrowing and an early status each produce a finding on every
target. An unknown callee is refused everywhere. A comparison returned as
a truth value is a finding only where the backend makes it by a branch,
on Cortex-M0 and Xtensa. A secret logical negation is clean on every
target, because each backend makes it without a branch; the IR checker
still refuses it. The word operations, the wipes and the forgotten
local are clean. `scripts/tests/test_crypto_machine.py` holds the unit
tests of the checker and its records.

`evidence.py machine-flow` runs each target's first level on every batch,
`machine-matrix` every level on the schedule, and `machine-controls`
the controls. With four jobs on the development host the first took about
three minutes and the controls a little over one.

## Time on a WebAssembly engine

WebAssembly fixes what each instruction computes, not how long it takes.
The checker can show that no `if`, `br_if`, `br_table`, `select`, load or
store address and division in the module depends on a secret, and the
wipe controls count the zero stores of each wipe in the module. What the
engine makes of the module is outside that evidence.

An engine compiles the module to machine code of its own, by one or
more tiers that may replace a function while it runs. The specification
promises none of the following: that a `select` stays a conditional move
rather than becoming a branch, that an `i32.mul` or `i64.mul` takes the
same time for every operand on the host processor, that bounds checks do
not depend on the address beyond the memory's size, or that stores to
memory nothing reads again are kept. A garbage-collecting embedding may
also copy linear memory when it grows, leaving an old copy the wipe
cannot reach. Browsers coarsen their timers, which makes a measurement
harder but removes no difference.

What it does promise is that every instruction completes with the
result the specification gives, that linear memory is private to the
instance and the threads that share it, and that a store is visible to a
later load in the same thread. Treat a WebAssembly build like a build
for an unknown processor: the module is checked, and the engine and
processor that run it need the same review as any native target.

## Check the test equipment

These commands exercise the adapters with independent controls. On
Linux, the development shell holds wolfSSL 5.9.1, a test dependency that
no compiled program links. `wolfssl-config` names its library. The
shell holds Z3 on every system, but on macOS it has no wolfSSL, so the
commands that name `--wolfssl` run on Linux.

```sh
wolf=$(wolfssl-config --libs | sed -n 's/^-L\([^ ]*\).*/\1/p')
python3 scripts/crypto/reference.py --wolfssl "$wolf/libwolfssl.so"
python3 scripts/crypto/vectors.py
python3 scripts/crypto/vectors_test.py
python3 scripts/crypto/limb_math.py
```

The differential run compares SHA-256 with Python's hashlib and reports
median throughput including wrapper costs. The reference runs first.
Each native invocation receives a private copy and fails if the input
differs on return. To measure a candidate,
add `--candidate FILE` with a shared library exporting
`int candidate_sha256(const unsigned char *, uint32_t, unsigned char *)`.
It must write 32 bytes and return zero on success. Record the library
versions, hardware, input sizes and repetitions. Compare identical inputs
on an idle host.

The vector smoke uses embedded excerpts. Supply `--nist SHA256ShortMsg.rsp`
or `--nist SHA256LongMsg.rsp` for the NIST byte-oriented SHA-256 files.
The runner requires the pinned file digest after normalizing line endings
and checks the count of 65 short or 64 long cases. Only explicit
`excerpt=True` calls to `run_nist` skip the full-file checks. Supply
`--wycheproof hmac_sha256_test.json` or `--wycheproof hmac_sha512_test.json`
to check the original verdicts with Python's HMAC, including truncated
tags. The gate reads both pinned files and calls Landin's verification
for all 174 cases per file. Each call initializes and updates a fresh
state. It expects 33 accepted and 54 refused full-length tags per file.
It checks all 87 truncated tags per file for refusal under Landin's
full-length tag policy, including 33 tags Wycheproof marks valid for
truncated verification. To run these checks against a local build, use
`python3 scripts/crypto/evidence.py --refine "$REFINE" wycheproof`.

The Z3 script models add with carry at 8, 16, 32 and 64 bits and a
widened modular addition with two reduced inputs. It checks bounds and
equivalence, requires satisfiable assumptions and demands counterexamples
to broken variants. For each new arithmetic routine, map every intermediate
to the model and justify its input bounds. The solver checks the stated
formulas only.

## Streaming hashes and key derivation

The [library examples](library.md#coresha2) double as runtime fixtures.
The eight programs run the following byte-oriented cases. All expected
bytes are in the programs so a firmware run needs no host oracle.

| Source | Cases |
|---|---|
| [NIST CAVP](https://csrc.nist.gov/projects/cryptographic-algorithm-validation-program/secure-hashing) | SHA256ShortMsg at 448 bits, SHA512ShortMsg at 896 bits and all four SHA3 and both SHAKE ShortMsg files at 16 bits, SHA3_256LongMsg at 2,184 bits and SHAKE256VariableOut case 675 (137 output bytes) |
| [NIST ACVP](https://github.com/usnistgov/ACVP-Server/tree/master/gen-val/json-files/SHA2-256-1.0) | SHA2-256-1.0 AFT group 1 case 62, including an empty update after one block |
| [BLAKE3](https://github.com/BLAKE3-team/BLAKE3/blob/master/test_vectors/test_vectors.json) | Unkeyed hashes of 3,072 and 3,073 bytes, checking 131 output bytes across three output blocks |
| [RFC 4231](https://www.rfc-editor.org/rfc/rfc4231#section-4.6) | Case 6 for HMAC-SHA-256 and HMAC-SHA-512 with a key longer than either block |
| [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869#appendix-A.1) | Case 1 for HKDF-SHA-256, plus the same inputs with SHA-512 and 74 output bytes calculated with Python hmac |

Use the pinned development shell on Linux x86-64, with the compiler
and wolfSSL paths from the preceding sections.

```sh
LANDIN_REFINE="$REFINE" python3 scripts/script_tests.py test_crypto
python3 scripts/crypto/hash_flow.py "$REFINE"
"$REFINE" run --library=. scripts/crypto/hkdf_limits.ldn
"$REFINE" compile --library=. --optimize=speed --emit=asm \
    scripts/crypto/candidate.ldn -o "$work/candidate.s"
cc -shared "$work/candidate.s" -o "$work/candidate.so"
python3 scripts/crypto/reference.py --wolfssl "$wolf/libwolfssl.so" \
    --candidate "$work/candidate.so"
nm -S --radix=d "$work/candidate.so" "$wolf/libwolfssl.so" \
    | grep -E ' (compress_256|Transform_Sha256|Transform_Sha256_AVX1_Sha)$'
```

The hosted limits probe refuses a request one byte too long, retries on
the same state and compares block 255 for both widths. On the Cortex-M0
reference, the HKDF-SHA-512 runtime fixture used 3,880 of 4,096 stack
bytes at none/off and 2,344 at size/auto. Budget for your own callers
and interrupt frames separately.

Treat message, salt, key, context and derived bytes as secret. Chaining
words, message schedules and the BLAKE3 tree contents are secret too.
Only expose the requested result to its caller. Lengths, addresses,
algorithm choices, tree shape, padding positions, rounds and rotation
counts are public. The HMAC long-key path depends on key length. HKDF
returns `too_long` before consuming the state. Keep writable buffers disjoint
and wipe any state abandoned before finalization with its module's wipe:
`sha2.wipe_256`, `sha2.wipe_512`, `sha3.wipe`, `blake3.wipe`,
`hmac.wipe_256`, `hmac.wipe_512`, `hkdf.wipe_256` or `hkdf.wipe_512`. Each
clears every byte of the state with `mem.zero_explicit` and consumes it,
so a later update or finalization traps, except that an HKDF
finalization asked for more than its limit still returns `too_long`
first, as it does before reading any state.

Always reinitialize a consumed state. SHA-2, SHA-3, SHAKE, HMAC and
BLAKE3 trap on update or finalization of a zeroed or consumed state.
HMAC verification consumes the state even for a wrong-length tag.
The runtime fixtures flip each of the 256 or 512 tag bits individually
and require every changed tag to fail. BLAKE3 reads the
original message block through a pointer and permutes public indices.
This avoids leaving a whole block in schedule arrays or argument copies.
Each BLAKE3 compression writes its sixteen words into a block its caller
owns and wipes, and the Keccak permutation wipes the row it keeps in a
local. [What the stack keeps](#what-the-stack-keeps) says how that is
measured and what stays unprotected.

The hash flow check inspects speed IR at the default level on eleven
targets. It tracks words in the two SHA-2 compressors, Keccak absorption
and permutation, BLAKE3 mixing and compression, both HMAC initializers
and both HKDF finalizers. It checks the lowered signatures of Keccak
absorption and BLAKE3 mixing and marks their secret scalar arguments
by position. The compiled tests rename the input byte and introduce a
branch on it. They also introduce a branch and a lookup on message
words read at constant indices. On Linux x86-64 and Cortex-M0 they
branch on a local written through a pointer and on an array element
written at a computed index after conversion to `usize`. They exercise
both local and module-level arrays. Each mutant must fail.
Without `LANDIN_REFINE` the script tests skip compilation. The gate's
`compiled-controls` check sets it and fails on a skip.

The check treats every indirect read as secret. It also marks indexed
and field reads of `u8`, `u32` and `u64` from non-public local slots
as secret. It follows scalar values and slots across loops and checks
computed indices for secret flow. An indexed secret write marks the
whole destination slot secret, regardless of element type. The check
rejects secret stores without a unique slot, including direct writes
to module data. Compact IR omits the base object of a place address,
so an indirect secret write marks all potential local reloads of the
pointee type secret, even in unrelated locals.
An unknown pointee type stops the check. Public
inputs include the immutable rotation table and HKDF's one-byte block
counter, passed to HMAC for reading only. Calls to the byte readers
return secret data. Calls passing slices and state use public addresses.
Review those contracts, wrapper control flow, checked conversions and
final machine code separately. This check neither tracks arbitrary
aliases nor proves constant time on a processor.

On an AMD EPYC 7302 running Linux x86-64, the speed build agreed with
wolfSSL 5.9.1 on 113 SHA-256 messages. Median throughput including
wrappers was 45.71 MiB/s for Landin and 1,135.28 MiB/s for the dispatched
wolfSSL build (five samples of 256 calls on 64 KiB). The ELF symbol sizes
were 1,185 bytes for Landin's `compress_256`, 1,384 for wolfSSL's generic
`Transform_Sha256` and 662 for its `Transform_Sha256_AVX1_Sha`. These
measure individual compression routines, excluding tables, other helpers
and dispatch. The timing covers the whole call and does not identify
which transform wolfSSL selected. Treat it as a local sample on a shared
host. The adapter also passed the 65 short and 64 long CAVP messages
and all 512 AFT cases in the cited ACVP group.

A separate Linux x86-64 speed run fed 61-byte chunks through a test
adapter and compared all 4,428 cases in the byte-oriented NIST files
below. The counts include both ShortMsg and LongMsg and, for SHAKE,
VariableOut. The firmware fixtures use the selections above.

| Algorithm | ShortMsg | LongMsg | VariableOut |
|---|---:|---:|---:|
| SHA-256 | 65 | 64 | — |
| SHA-512 | 129 | 128 | — |
| SHA3-224 | 145 | 100 | — |
| SHA3-256 | 137 | 100 | — |
| SHA3-384 | 105 | 100 | — |
| SHA3-512 | 73 | 100 | — |
| SHAKE128 | 337 | 100 | 1,126 |
| SHAKE256 | 273 | 100 | 1,246 |

## What the stack keeps

The `crypto-erasure-*` runtime fixtures measure what each public entry
that handles a secret, in the hashes, MACs, key derivation, both AEADs,
X25519 and Ed25519, leaves behind. `scripts/crypto/erasure.py` generates
them. Each program keeps its keys, messages, states and outputs in static
storage. It
paints the stack below a probe, calls one entry and copies the painted
region to static storage with a loop that makes no call. Then it
searches the copy and the state the entry returned for 16 bytes in a row
of any secret. The secrets are the key or message, the clamped scalar,
AES round keys in all three layouts, the GHASH key and counter blocks, the
32-bit targets' first and last counter pairs and GHASH result, ChaCha20 keystream
blocks and the Poly1305 key, the SHA-2 and BLAKE3 chaining words, the
Keccak lanes and rows, and the Ed25519 expanded seed and nonce, in the
byte order the library keeps them in. Python reference code computes
them, not the library. The HMAC patterns include the message and the
inner chaining words after each of its blocks, and HKDF's include every
chaining state of its
extract. The entries run after a success, a refused
`open`, a refused tag, a zero exchange, and an HKDF `too_long` followed
by a retry and by a wipe. Each streaming hash, MAC and key derivation
also stops after `init` or `update`, and HKDF after a refused
finalization, with its state still live, so its own frames are scanned
before a later call reuses them; only the stack is searched then. HKDF's
expansion patterns are each output block's own HMAC, over the previous
block, the info and the counter. The scan excludes public entries that
read no secret. These include `ed_valid_key`, which reads only a public
key, `ed_verify`, which also reads the message and signature, and the
constructors `sha2.new_256`,
`sha2.new_512`, `sha3.new_224` to `new_512`, `sha3.shake_128`,
`sha3.shake_256` and `blake3.init`, which take no input. Of these,
`sha2.new_256`, `sha2.new_512`, `sha3.new_256`, `sha3.shake_256` and
`blake3.init` run inside the scanned entries. Entry
0 copies a key into a local without wiping it, and each program fails
unless the scan finds that copy in the region. A
program also fails if an entry reaches the bottom 64 bytes of the
painted region, which it would otherwise leave unsearched. The region is
16 KiB on 64-bit targets (32 KiB for GCM and the curve entries, to cover
the unoptimized bitsliced rounds and wide products) and 3,584 or 3,712
bytes on 32-bit ones. Every hosted and firmware lane runs the twelve
programs at the four standard
profiles, with one exception: at none/off, Ed25519 signing alone already
needs nearly all of an RV32 lane's 32 KiB, so `crypto-erasure-ed25519-sign`
is recorded there as that lane's capacity limit (D698). It runs on RV32
at the other three profiles. A 32-bit image of `crypto-erasure-gcm`
leaves out the patterns of the 64-bit kernels' layouts, the bitsliced
round keys and interleaved counters, to fit. A firmware program reports
only its status: 42, or which entry left a secret and whether in the
region or in the
state. An entry records its call's outcome, a refusal or a success,
without making a call. The program checks that outcome only after the
snapshot, so no check's frame overwrites what the entry left.

`python3 scripts/crypto/erasure.py report` prints every contiguous match
by entry, secret, length and depth below the region's top on the hosted
Linux targets, and fails if it would record more matches than it holds.
This eight-byte hosted measurement covers Linux only. The Darwin,
Windows and FreeBSD return paths have no such measurement.
The report also prints the 8-byte matches that a single spilled 64-bit word, or two
adjacent 32-bit ones, make. A match that short fails the report on
Linux x86-64 and arm64. On Linux RV64 the report prints it and keeps
the 16-byte failure threshold. `erasure.py control` removes, one at a
time, each clear this scan exists to check, the Keccak row's and the four
BLAKE3 output blocks'
(`right`, `top`, `next` and the final `block`), and two of the 32-bit
AEAD wipes, of the counter loop's last pair and of the last GHASH
product, from a copy of the library under
`core/control/`, outside the compiler's module selection, and requires
the report to find a contiguous copy. For the 32-bit wipes the copy
decides its word-size and architecture tests as RV32 does, so the
hosted target runs the 32-bit code. The BLAKE3
message is three chunks long so that `join` runs. At none/off a later
call at the same depth can overwrite the copy before the probe reads it,
so a control need show at one profile; on Linux x86-64 they show at 23
of the 28.

By default the report uses each Linux target's baseline and the control
runs on Linux x86-64. Append `--level armv8-a+crypto+sha3` to either
command to exercise the Arm SHA-3 permutation. Run both
`erasure.py report --accelerated` and `erasure.py control --accelerated`
to check all five opt-in Linux crypto levels across the four profiles.
Use an x86-64 host supporting the selected level and the development
shell's QEMU user emulators for arm64 and RV64. Add `--target` with a
Linux target name to restrict the run to that architecture.

The report cannot see a secret held in a register, fewer than eight
consecutive bytes of a pattern, or
the bytes between the probe's frame and the region's top, where the
entry's return address and saved registers go. It cannot see the
Curve25519 field elements either, because the patterns do not model
their limb encodings. The whole working state is wiped at once instead.
A trap or an interrupt before cleanup leaves everything in place, and an
interrupt handler's own frame is outside the region.

### What a return clears

[The module list](decisions/D7297.md) includes SHA-512's two byte
writers. The compiler clears each part of the frame after its last use.
An ordinary failure uses the same teardown. On x86-64 the error travels
in r10, on arm64 in x8 and on Cortex-M in r12. Integer scratch registers
are cleared, along with
xmm0–15 on x86-64 and v0–7 and v16–31 on arm64. The Cortex-M routines
use integer registers. The selected routines clear outgoing stack
arguments when a Landin call returns. This does not cover the stack
area for a call through the C ABI. The frame pointer and return address
survive. Clearing a frame does not erase data in other routines, in an
inlined copy in an unprotected caller, or in a processor's internal
buffers.

For example, compile `runtime/library-shared-gcm` at size/auto at the
first CPU level. In `open`, the Boolean result survives the call to
`gcm_wipe`. These are static instructions and text bytes from the
start of the return clear up to the ordinary teardown, excluding call
sites in the body. The Thumb branch replaces the teardown, so its
shared destination is listed separately.

| Target | Frame bytes cleared | Instructions | Text bytes |
|---|---:|---:|---:|
| Linux x86-64 | 896 | 30 | 111 |
| Linux arm64 | 896 | 45 | 180 |
| Cortex-M0 | 432 | 3 | 8 |
| Cortex-M0 shared return including saved registers and return | 16 more | 23 | 46 |

The x86 count includes one `rep stosb`. The arm64 loop runs 112 times,
three instructions each, and the Thumb loop 108 times, four each.
The same machine code serves every frame size whose count fits the
same immediate. Small arm64 frames can use straight-line stores.
At speed, arm64 clears frames of at least 64 bytes in pairs of zeroed
128-bit vectors, with one pair of zero registers for a 16-byte tail.

Here are the corresponding return costs for the 37 distinct scanned
entries at none/off, where each has its own routine. Each cell gives
instructions and text bytes, with the shared Thumb return counted once
above. The hash and KDF rows include both widths. These counts come
from the `crypto-erasure-*` assembly at the first CPU level. Count
from the result save or accumulator clear through the last XMM clear
on x86-64, from `mov x9, sp` through the last vector clear on arm64,
and from preparing the result registers and word count through the
branch to `.Llandin_clear_return` on Cortex-M0.

| Entry | Linux x86-64 | Linux arm64 | Cortex-M0 |
|---|---:|---:|---:|
| HMAC verify, ChaCha and GCM open, X25519 | 30/111 | 45/180 | 3/8 |
| HKDF finalize | 27/102 | 46/184 | 4/10 |
| SHA-2, SHA-3 and BLAKE3 wipe | 28/105 | 45/180 | 4/10 |
| HMAC wipe | 28/105 | 44/176 | 4/10 |
| HKDF wipe | 28/105 | 43/172 | 4/10 |
| All other scanned entries | 28/105 | 46/184 | 4/10 |

The hosted report on RV64 still found 189 short matches across the
four profiles. To repeat the eight-byte measurement on firmware, copy
each generated program to a separate file, change only
`window: usize = 16` to `window: usize = 8`, then use the
[firmware runner](../environments/cortex-m/README.md) or
[Xtensa runner](../environments/xtensa/README.md) with `--program`
and the checkout as `--root`. These measurements leave the committed
16-byte fixtures unchanged. Each program stops at its first match.

The twelve programs returned 42 at none/off, size/off, size/auto and
speed/auto on both Cortex-M0 (`--level armv6-m`) and Thumb-2
(`--level armv8-m.main`), 48 runs apiece. At speed/auto the Thumb-2
assembly test checks that `gcm.open` restores r8 and r10 before
clearing the frame and that its loop covers every word reserved by
the prologue.

On both RV32 lanes nine
of the 47 programs that fit found a match. SHA-3 update did at every
profile, SHA-512 update and HMAC-SHA-512 and HKDF-SHA-512 init at
none/off, and SHA-512 finalize at size/off and size/auto. Ed25519
signing still exceeded flash at none/off. On both Xtensa chips the
two matches in 48 programs were SHA-512 finalize and SHA-3 update at
none/off. These backends have no return clearing convention.

## Timing checks

`scripts/crypto/timing.py` times the AEADs, HMAC, HKDF, X25519 and
Ed25519 on a native Linux x86-64 or arm64 host. It follows the plan in
`scripts/crypto/timing_plan.json`, which fixes every test before a run:
its two classes of inputs, its samples, the test order, the seed for
each run, the threshold and the outlier bound. Run it in the development
shell on a CPU nothing else is pinned to:

```sh
python3 scripts/crypto/timing.py run --run 1 --core 15 --refine "$REFINE" --output "$work/run-1"
python3 scripts/crypto/timing.py judge RUN_DIRECTORY ...
```

The command compiles `scripts/crypto/timed.ldn` at `speed` and links it
into the sampler, `scripts/crypto/timing.c`. On a host without the
compiler, `--assembly` takes the file `--emit=asm --target=linux-arm64`
or `linux-x86-64` wrote elsewhere. The sampler is pinned to the CPU. It
reads RDTSC on x86-64 and CNTVCT_EL0 on arm64. Each test interleaves its
classes in an order the run's seed fixes, and the first 1,000 calls are
not counted. Welch's t compares the classes at five crops of the pooled
distribution, without a crop, and as a second-order test at the 90th
percentile. The test's statistic is the largest |t|.

Every family starts with two controls. The delayed control is the
family's own call with a short secret branch in one class, and it must
reach 10. The null control draws both classes alike and must stay below
4.5. A family is inconclusive if it misses the delayed control, flags
the null control, or has more than 5% of samples above 1.5 times the
median. One inconclusive family makes the run inconclusive. Otherwise
every test must stay below 4.5. `judge` asks for three passed runs, one
for each declared seed, on each of two hosts. `--noise` starts a busy
process on the same CPU. A noise run is marked as such and never counts
as evidence. It shows whether the verdicts notice the damage: a run
passes only if its controls and outlier bound still hold.

| Routine | Classes compared |
|---|---|
| X25519 | fixed against random scalars; scalars with every bit clear, every bit set, or one bit changed from either, against random; peer coordinates from p − 3 to p + 18 and 2^255 − 1, with and without the masked top bit, against random; the low-order points and their non-canonical forms against random |
| Ed25519 public key and signing | fixed against random seeds; extreme-weight seeds against random |
| each AEAD, sealing | fixed against random keys; extreme-weight keys against random; fixed against random plaintexts |
| each AEAD, refused opening | a tag wrong in byte *i* against a tag wrong in a random byte, for each of the 16 bytes; fixed against random keys |
| ChaCha20-Poly1305 | plaintexts and ciphertexts whose Poly1305 accumulator is at or above 2^130 − 5 when the final reduction compares it, against random, for sealing and for accepted opening |
| HMAC-SHA-256 and -512 verification | fixed against random keys; extreme-weight keys against random; a tag wrong in its first byte against one wrong in its last |
| HKDF-SHA-256 and -512 | fixed against random input key material; extreme-weight material against random |

The exit evidence for the plan in this checkout, digest `a3a37a07`,
comes from runs 1, 2 and 3 on two hosts. They timed the compiler as it
stood before batch 58 was merged, which changed the x86-64 backend. The
full gate's job times every later tree. Both are Linux, with the
sampler pinned to one CPU. The x86-64 host is an AMD EPYC 7302 on CPU
15, read with RDTSC, and it is shared: its load average was 5 to 8 as
each run started. The arm64 host is an Arm Cortex-X925 (CPU part `0xd87`) on CPU
5, read with CNTVCT_EL0 at 1 GHz under the `performance` governor. All
six runs passed. The arm64 runs needed no retry. The x86-64 runs retried
five families nine times between them. Every retried attempt had more
than 5% of some test's samples past the outlier bound, and one also
missed its delayed control (3.4). No discarded attempt had a test above
2.85. The table gives each
family's largest test statistic over the three runs and its weakest
delayed control. The threshold is 4.5 and the detection bar 10.

| family | largest test, x86-64 | largest test, arm64 | weakest delayed control, x86-64 | weakest delayed control, arm64 |
|---|---:|---:|---:|---:|
| x25519 | 2.73 | 2.54 | 23.9 | 130.6 |
| ed25519-public | 2.17 | 2.44 | 20.5 | 180.4 |
| ed25519-sign | 2.52 | 2.39 | 96.2 | 696.2 |
| chacha20-poly1305 | 2.93 | 1.73 | 682.2 | 547.4 |
| chacha20-poly1305-open | 2.87 | 3.23 | 622.6 | 674.2 |
| aes-128-gcm | 2.71 | 1.80 | 281.3 | 338.7 |
| aes-128-gcm-open | 3.54 | 3.64 | 425.8 | 325.9 |
| aes-192-gcm | 2.18 | 1.82 | 249.4 | 304.8 |
| aes-192-gcm-open | 3.30 | 3.23 | 426.4 | 335.5 |
| aes-256-gcm | 2.25 | 2.39 | 254.4 | 214.1 |
| aes-256-gcm-open | 3.04 | 3.07 | 413.4 | 322.4 |
| hmac-sha-256 | 2.44 | 3.00 | 324.6 | 516.2 |
| hmac-sha-512 | 1.96 | 2.22 | 775.6 | 349.6 |
| hkdf-sha-256 | 2.69 | 3.82 | 210.6 | 292.5 |
| hkdf-sha-512 | 2.70 | 2.37 | 145.7 | 177.4 |

Every null control stayed below 3. A run with `--noise`, restricted to
X25519, signing, ChaCha20-Poly1305 and HMAC-SHA-256, was reported
inconclusive on arm64: 28% of the X25519 samples lay past 1.5 times the
median. On x86-64 the scheduler shared the CPU evenly, so the noise
stretched every X25519 sample about 2.7 times instead of producing
outliers. That family's first attempt missed its delayed control, its
retry reached 11.6, and the run passed. An earlier x86-64 run of
Ed25519 key derivation alone with `--noise` missed the delayed control
in all three attempts and was reported inconclusive.

A full gate runs the plan's `schedule` seed once on GitHub's Linux
x86-64 and arm64 runners, in the `crypto-timing` job. A failed test
fails the job. An inconclusive run is reported in the job summary and
passes, because a shared runner cannot promise a quiet core. A passed
run only says that these classes were not told apart on that processor
with this compiler. It does not rule out other inputs, other processors,
speculative execution or physical channels.

### On the boards

`scripts/crypto/boards.py` counts X25519 from the base point, Ed25519
signing, ChaCha20-Poly1305 and AES-256-GCM sealing, and both openings
refused, on every board port at its target and level, at `speed`.
`build` makes one RAM image for each set of secrets. The program,
`scripts/crypto/boards/loop.ldn`, masks maskable interrupts and reads
the core's cycle counter around each operation: DWT CYCCNT on the
RP2350's M33 and the STM32H753's M7, `mcycle` on Hazard3 and the
ESP32-C5, `mpccr` on the ESP32-C3, and CCOUNT on the Xtensa chips. The
RP2040's M0+ has no cycle counter. There SysTick counts the processor's
cycles in 24 bits, and the microsecond timer of the same 12 MHz crystal
counts its wraps. Each operation runs over 16 secrets: all zeros, all
ones and 14 drawn from the recorded seed. The bundle records every
secret. Before the counted trials, the first trial's operation runs
once uncounted, so no trial pays for a cold first pass. After each
operation, also uncounted, the image folds its outputs into a 32-bit
FNV-1a checksum. `build` computes the expected value with the host's
build of the same routines, `scripts/crypto/timed.ldn`, and a load whose
checksum differs fails, so every count is of a correct answer. `remote` runs
each image three times on the rig through the SRAM helper's timing plan.

`judge` sorts each operation's counts on each port into one of three
kinds, and any other result fails. An exact result has one count for
every secret and load. A positional result has one count at each trial
position for every secret and load, which differs only between positions,
as a core's warm state does after the trials before it. A noisy result
has the same secret's count vary from load to load, and a permutation
test finds no difference between secrets; it exchanges counts among the
secrets at one trial position, and 2,000 seeded permutations must give p
of at least 0.01.

The control runs a ChaCha20-Poly1305 seal behind one branch on a key
bit. Its two sets of secrets have the bit set at opposite trial
positions, and the same test must find the bit.

```sh
python3 scripts/crypto/boards.py build --refine "$REFINE" --output BUNDLE
python3 scripts/crypto/boards.py remote --bundle BUNDLE --output RESULTS
python3 scripts/crypto/boards.py judge --results RESULTS
```

The Pico 2's Arm port needs an `rp2350` boot check first, as
[the board tools](../environments/boards/README.md#one-pico-2-port-alone)
describe. A Hazard3 boot check afterwards leaves the board on its
resting image.

The exit evidence ran on every port with one compiler of this checkout
and seed `r29.120-boards`. Every operation had 16 secrets and three loads
of each image, and the RP2040's signing used eight sets of two. Every
load's checksum matched the host's answers. The bundle's `boards.json`
records each image's secrets, expected checksum, digest and placement.
The STM32H753 runs from its tightly coupled memories, and every other
port from SRAM. Each count below is the fewest cycles an operation took.
A count with no mark was the same for every secret and load. (p) marks a
count that was positional, and (n) one that was noise. The four AEAD
columns are those of the scalar kernels the 32-bit targets ran before
D8001-D8003; the rig has not yet counted the bitsliced ones.

| port | level, clock, counter | X25519 | signing | ChaCha seal | GCM seal | ChaCha open | GCM open |
|---|---|---:|---:|---:|---:|---:|---:|
| `rp2040` | `cortex-m0`, 12 MHz, SysTick and TIMERAWL | 84,921,946 | 300,314,558 | 87,881 | 1,692,416 | 61,607 | 947,924 |
| `rp2350` | `armv8-m.main`, 12 MHz, DWT_CYCCNT | 59,897,598 (n) | 211,759,715 (n) | 54,503 (n) | 1,232,936 (n) | 39,358 (n) | 680,388 (n) |
| `rp2350_hazard3` | `rv32imac`, 12 MHz, mcycle | 43,057,630 | 153,226,805 | 50,458 | 1,224,934 | 35,144 | 691,743 |
| `stm32h753` | `armv7e-m`, 64 MHz, DWT_CYCCNT | 42,134,368 (n) | 148,529,661 (n) | 41,154 | 931,884 | 29,019 | 513,588 |
| `esp32c3` | `rv32imc`, 20 MHz, mpccr | 46,572,458 | 167,053,320 | 53,129 | 1,266,224 | 37,440 | 715,114 |
| `esp32c5` | `rv32imac`, 48 MHz, mcycle | 43,215,609 (p) | 153,868,653 (p) | 51,862 (p) | 1,171,493 (p) | 36,147 (p) | 664,731 (p) |
| `esp32` | `xtensa-esp32`, 40 MHz, CCOUNT | 79,377,359 | 283,089,289 | 80,208 | 2,567,602 | 56,553 | 1,418,304 |
| `esp32s3` | `xtensa-esp32s3`, 40 MHz, CCOUNT | 70,064,702 | 249,782,886 | 70,231 | 2,263,185 | 49,605 | 1,250,900 |

On the ESP32-C5 the first trial, and sometimes the next two, cost up to
309 cycles more. The same position costs the same for every secret and
load. The RP2350's Arm port varies by up to 397 cycles in signing and 6
in a ChaCha20-Poly1305 seal, with p between 0.09 and 0.98. On the
STM32H753, signing varies by 6 cycles (p 0.04). In X25519 one trial in 48
took exactly 540 cycles more (p 1.0). In earlier passes, events of 540 or
580 cycles fell on every second trial and came and went from load to load
for the same secret. The register records
the open question of where this noise comes from. Every control was
found at p = 0.0005, the smallest p that 2,000 permutations give. The
ESP32 and the ESP32-S3 were counted exactly only after their selector
stopped deciding comparison values with a branch (D6998). Before that,
AES-GCM and signing gave each secret its own count, repeatable from load
to load and up to 136 cycles apart.

## Authenticated encryption

The two [library modules](library.md#corechacha) take public buffer
addresses and lengths. The nonce and associated data may be public.
Treat the key, plaintext, working words and unverified tag comparison
as secret. Sealing releases ciphertext and a tag. Opening combines all
16 byte differences with bitwise OR before revealing a single success
bit. Only success starts decryption. Any overlap between a writable
slice and another argument traps. Keep inputs stable throughout the
call. Neither operation prevents replay.

ChaCha20 reads its starting words again after the rounds. On 64-bit
targets it interleaves pairs of quarter rounds; on Cortex-M the block
keeps its sixteen working words in scalars, and RV32, Xtensa and
WebAssembly round in place. Poly1305 uses five 26-bit limbs on 64-bit targets and ten
13-bit limbs on 32-bit ones, where every product is one 32-bit
multiply: a wider product calls a helper that branches on its operands
on Cortex-M0, and the M3's `umull` takes time that depends on them.

AES expands the key once per call. The key schedule and single-block
path substitute four bytes together with field arithmetic. On x86-64
and arm64 the counter loop transposes four blocks into eight bit planes
and applies the Boyar–Peralta S-box circuit to all 64 bytes together.
GHASH multiplies full blocks in three pairs of half products, spacing
bits four places apart to keep carries out of the selected bits.
The last partial block and the length block use the bit loop there.
On the 32-bit targets, Cortex-M, RV32, Xtensa and WebAssembly, the same circuit runs
on eight 32-bit planes holding two blocks, the counters go in pairs,
and each round key is kept as four words of two planes each. Their
GHASH multiplies 32-bit words with bits four places apart, as BearSSL's
`ghash_ctmul32` does: Karatsuba over the halves, and the bit-reversed
operands for the product's high half. RV64 keeps the scalar path and
the bit loop for every block because its backend does not clear the
frame on return. A trial of the parallel GHASH
loop left a 16-byte copy of the hash key in that frame at `speed`.

No [CPU level](targets.md) currently guarantees AES-NI or the Arm
Crypto extension, so every level uses the portable code. The modules
wipe the working blocks, Poly1305 state, temporary tag and expanded
AES state; the 32-bit paths wipe their bit planes, GHASH operands and
products and ChaCha words a word at a time with volatile stores, and
Poly1305's setup keeps the clamped key only in state words it then
overwrites, since RV32, Xtensa and WebAssembly do not clear
a frame on return. The limits on erasing individual words and spills apply here too.

The runtime fixtures include [RFC 8439 section 2.8.2](https://www.rfc-editor.org/rfc/rfc8439#section-2.8.2)
and NIST CAVS 14.0 `gcmEncryptExtIV128.rsp` count zero with a 96-bit
IV, 128-bit tag and plaintext/AAD lengths of 408/384 and 0/0 bits.
They flip each tag byte separately and check the destination after
each refusal. Run the following in the development shell with
`WOLFSSL` set to the shared library path, `$wolf/libwolfssl.so` above,
on Linux.

```sh
python3 scripts/crypto/aead_flow.py "$REFINE"
LANDIN_REFINE="$REFINE" python3 scripts/script_tests.py test_crypto
work=$(mktemp -d)
vectors=compiler/tests/crypto/wycheproof
"$REFINE" compile --library=. --optimize=speed --emit=asm \
    scripts/crypto/aead.ldn -o "$work/aead.s"
cc -shared "$work/aead.s" -o "$work/aead.so"
python3 scripts/crypto/aead.py --wolfssl "$WOLFSSL" --candidate "$work/aead.so" --wycheproof "$vectors"
```

The IR check covers 22 kernels on the 64-bit targets, four additional
GCM helpers on x86-64 and arm64, the 32-bit targets' 22 (21 on
Cortex-M, whose ChaCha block holds its rounds), the nine routines
`gcm.encrypt_block` reaches through the 32-bit targets' own adapter or
the 64-bit cipher, compiled from `runtime/library-shared-aes-block`, and
both uses of the shared comparison on eleven targets at the default
level with none/off, size/off, size/auto and speed/auto. It shares the
hash checker's rules and checks the secret scalar signatures, including
the three extra word operations on x86-64 and arm64 and the two on
32-bit targets. It treats
word results as secret, including calls inside key expansion. A store
through an indexed reference to caller state cannot alias a local scalar.
The checker follows single-definition copies of that reference and
treats indirect reads as secret. Compiled controls exercise a renamed
operand, a field read, a module store, a branch on a tag byte, and
branches on the input block in `encrypt_block` and on the cipher's
output in the 32-bit `gcm_encrypt`.
The audit also checks the four `seal` and `open` wrappers: each calls
only its kernels and checks, and `open` discloses only the bit
`mem.equal_constant_time` returns for the whole tag. Calling conventions,
implicit checks and machine instructions are the
[emitted-code check](#check-the-emitted-code)'s.
Check multiplication timing on the intended processor.

On Linux x86-64 (AMD EPYC 7302), the speed build passed 513 Wycheproof
cases including 141 invalid cases. The other 128 cases use different
IV lengths. The adapter also checked 112 messages per algorithm against
wolfSSL 5.9.1, including decryption and rejection with unchanged output.
Median sealing rates include the wrappers and key setup, five samples
of 16 calls with 4 KiB messages and 13 bytes of associated data.

| Algorithm | Landin MiB/s | wolfSSL MiB/s |
|---|---:|---:|
| ChaCha20-Poly1305 | 31.135 | 225.822 |
| AES-128-GCM | 1.666 | 213.071 |
| AES-192-GCM | 1.391 | 213.399 |
| AES-256-GCM | 1.190 | 194.777 |

[Timing checks](#timing-checks) gives the classes and runs for both
AEADs.

## Curve25519

The [curve module](library.md#corecurve25519) implements
[X25519](https://www.rfc-editor.org/rfc/rfc7748#section-5) and
[pure Ed25519](https://www.rfc-editor.org/rfc/rfc8032#section-5.1).
Treat scalar and seed bytes, intermediate coordinates and signing
nonces as secret. Addresses and lengths are public. X25519 masks the
peer's top bit, reduces the coordinate and reveals whether the complete
result was zero. Its ladder takes 255 steps. Ed25519 uses complete
extended-coordinate addition, a fixed-base comb read under masks and
fixed-length scalar reduction. Signing derives the public key from the
seed itself. The public verification path checks S against the group
order and compares the encoded point [S]B − [k mod L]A with R, the
cofactorless equation with the challenge reduced (D7942). It rejects
small-order A and R. It does not require prime-subgroup membership.

Field elements occupy 40 bytes. A 64-bit target uses five 51-bit
digits and splits each product at bit 51 using both words of the
product. The multiplier consumes one digit at a time, folding the
coefficient of 2²⁵⁵ into the low digit with weight 19. Sums and
differences can wait for the next product to propagate carries.
The largest input digit is below six times the radix. Comparisons and
encoding require canonical digits.

A 32-bit target alternates 26-bit and 25-bit digits, and limb i
starts at bit ⌈25.5·i⌉. Its digits are weakly reduced: each is at most
its radix, 2²⁶ or 2²⁵, and only reduction gives the canonical digits.
Each operation ends with one carry pass that folds the carry out of
bit 255 back into the low digit with weight 19. Subtraction adds 2p
before that pass. A product of two odd positions is doubled, because
its weight is twice its column's. A product sums its rows into
columns in a scratch area its caller supplies and wipes once per
public operation. Squaring computes each product of two different
digits once, by doubling the upper five digits for the first five
rows.

RV32 keeps each column as a 64-bit low and high word. It forms each
row's high word from 16-bit halves, which the compiler turns into one
`mulhu`, and propagates the low word's carry with an unsigned
comparison. Multiplication and squaring call one routine, `fe_rows`,
for their full rows, ten and five, which saves about 400 bytes of each
image for 3% to 4% more instructions. The secret-flow audits allow that
comparison only in `fe_rows` and `fe_sq_rows`, converted to a word at once
and used once,
and they assume, as the machine audit's list of multiplies does, that
RV32's `mulhu` and `sltu` take the same time whatever their operands.
Before folding, it splits each column at its radix and passes the
quotient to the next column. Other 32-bit targets multiply
13-bit halves, so every partial product fits a native word. There the
high half of a product with an odd position starts one bit above its
column. On both, the columns from 2²⁵⁵ up fold into the low ten with
weight 19 after one carry pass of their own, and that pass's last
carry folds with weight 361 = 19². The 64-bit path squares by
multiplication.

`scripts/crypto/field_text.py` writes the unrolled 32-bit blocks of
`core/curve25519/field.ldn` between their `Generated by` comment lines.
`--write` regenerates them and `--check` compares them.

Ed25519 doubles with four squares and four multiplications on every
target. For a secret scalar and the fixed base, hosted targets take
128 steps of a two-column comb, each reading all three cached points
and selecting one of them or the identity with masks. Freestanding
targets take 64 steps of a signed four-tooth comb (D7944). An even
scalar has L added, so every bit gives a digit of −1 or 1. Each step
reads all eight affine entries under masks and negates the selected
one by mask before a mixed addition. The table tests reconstruct the
entries from the RFC 8032 base point using affine addition.

Verification is public and runs in variable time. It reduces the
challenge modulo L and computes [S]B − [k mod L]A as one joint
double-and-add over both 253-bit scalars, adding −A, B or B − A from a
table where the scalars' bits ask for it. The secret signing path
cannot call this verification routine.

The Z3 script matches the source text and pins the digest of each
generated block. It reads from the rows' statements which pair of
digits each column receives and with what factor, and checks the
following:
- every pair of digits is counted once, at its weight;
- a column is read only after it was zeroed or written;
- every column and partial product fits its words.

It then proves these integer identities and bounds:
- the halves and 16-bit-half products, the packed halves, the carry
  comparison and the column quotient;
- addition and biased subtraction;
- both folds and the multiplication by a small constant, each
  congruent modulo 2²⁵⁵ − 19;
- the carry pass from each caller's largest digits to weakly reduced
  ones;
- reduction to canonical digits.

It also checks byte packing and both inversion exponents. Two bounds
must produce counterexamples: a deliberately narrowed 29-bit product
bound, and the third 32-bit limb kept strictly below its radix. These
checks assume the language operations behave as specified and callers
respect the stated digit bounds. They do not prove the group formulas,
signature algorithm or generated machine code.

Run in the development shell with the same `REFINE` and `WOLFSSL` as
above. The long iteration test compares both words at every boundary
between 10,000-step segments of the million-step chain.

```sh
python3 scripts/crypto/field.py
python3 scripts/crypto/curve_flow.py "$REFINE"
LANDIN_REFINE="$REFINE" python3 scripts/script_tests.py test_crypto test_crypto_curve
work=$(mktemp -d)
vectors=compiler/tests/crypto/wycheproof
"$REFINE" compile --library=. --optimize=speed --emit=asm \
    scripts/crypto/curve.ldn -o "$work/curve.s"
cc -shared "$work/curve.s" -o "$work/curve.so"
python3 scripts/crypto/curve.py --candidate "$work/curve.so" --wolfssl "$WOLFSSL" --wycheproof "$vectors"
python3 scripts/crypto/curve.py --candidate "$work/curve.so" --wolfssl "$WOLFSSL" --million
```

On Linux x86-64 the speed build passed the two X25519 function vectors,
the key exchange and the iteration tests, and all five pure Ed25519
examples. All 518 Wycheproof X25519 outputs matched, including the 31
all-zero results refused by the API. Ed25519 accepted all 117 valid
cases and refused all 64 invalid cases. Of 29 marked acceptable,
the 21 under a mixed-order key met the verification policy above and
the eight under a small-order key were refused. Differential tests compared
112 cases per algorithm with wolfSSL 5.9.1.

Before the wider limbs, the following measurements recorded median
microseconds per call on a shared AMD EPYC
7302, five samples of 16 calls including wrappers. Signing and verification
used a 64-byte message. These are sample costs on that machine.

| Operation | Landin | wolfSSL |
|---|---:|---:|
| X25519 | 1895.65 | 46.87 |
| Ed25519 public key | 3317.53 | 27.46 |
| Ed25519 signing | 6955.68 | 47.86 |
| Ed25519 verification | 9761.07 | 62.10 |

[Timing checks](#timing-checks) gives the classes and runs for the
curve. Check in particular that the target's 32-bit multiply has
operand-independent timing.

Separate exchange, signing and verification examples target the 32 KiB
firmware profile even without optimization. Before the wider limbs,
signing at none/off used
3,504 of 4,096 stack bytes on Cortex-M0 and 3,408 on RV32IMC. Allow
space for your own callers and interrupts.

The IR audit checks the curve routines, the overlap check, the shared byte
comparison and the equality mask used in verification at four profiles
on eleven targets. Lowered parameter positions identify secret scalar
arguments. Slice addresses and lengths are public, and the audit follows
secret data through field loads and
stores. It rejects unresolved secret writes. The inputs to `ed_valid_key` and `ed_verify` are
public. The batch also checks `ed_valid_key` on five RFC 8032 keys,
a short key, two small-order points and a noncanonical encoding. The
checker separates the routines that branch on them from the signing and
exchange paths. X25519 releases a single status bit
after combining every byte. The module explicitly erases the clamped
scalar, expanded seed, private scalar buffers, working points and
field scratch. The limits on registers and compiler spills still apply.

## Portable record throughput

These are median microseconds per operation at `speed` on an AMD EPYC
7302 and an Arm Cortex-X925. The
[crypto driver](../compiler/tests/fixtures/runtime/measure-library-crypto/main.ldn)
seals or opens 64 KiB with 64 bytes of associated data. The reference
is BearSSL 0.6 with portable ChaCha20 and Poly1305 or AES `ct64` and
`ghash_ctmul64` ([D6917](decisions/D6917.md)).

| Operation | x86-64 | BearSSL | arm64 | BearSSL |
|---|---:|---:|---:|---:|
| ChaCha20-Poly1305 seal | 352.01 | 221.55 | 162.25 | 122.30 |
| ChaCha20-Poly1305 open | 352.72 | 219.23 | 162.32 | 122.21 |
| AES-128-GCM seal | 1,374.55 | 833.97 | 696.91 | 362.85 |
| AES-128-GCM open | 1,363.06 | 836.21 | 696.78 | 368.28 |

The [record driver](../compiler/tests/measure/library/records.ldn)
sends and receives a 16 KiB payload. Its raw pair calls `protect` and
`unprotect` with the same five header bytes, inner type, traffic keys
and sequence numbers. Both paths check every output byte. Dividing
raw time by stream time gives the fraction of throughput retained.

| Suite | x86-64 raw | TLS | Retained | arm64 raw | TLS | Retained |
|---|---:|---:|---:|---:|---:|---:|
| ChaCha20-Poly1305 | 189.25 | 198.52 | 95.3% | 89.55 | 91.25 | 98.1% |
| AES-128-GCM | 797.73 | 818.25 | 97.5% | 377.27 | 379.73 | 99.4% |

Run the images built by `scripts/library_costs.py run --part crypto`
with an operation name and repetition count. Pair `tls-chacha` with
`raw-chacha` and `tls-aes` with `raw-aes` on `landin-records`.
Each sample subtracts a zero-repetition run and divides elapsed time
by repetitions. The x86-64 measurements alternate order over 15 pairs.
The arm64 measurements take seven samples per operation. Each host
uses one pinned CPU. Host load varied, particularly on x86-64.

On both hosts `tls-memory` reported 99,744 bytes for two streams,
49,872 bytes per connection. The record path uses the stream buffers
and local storage, with no allocator. The x86-64 memory call counts
also stayed at zero per record. These figures exclude transport buffers
and handshake stack space. [D7418](decisions/D7418.md) records the
suite choice.

## Portable performance

The largest single improvement in Ed25519 signing came from reading
three cached points per step for multiplication by the fixed base.
Portable AES-256-GCM still takes far longer to seal a message
than wolfSSL's dispatched implementation.

These are median microseconds per call on Linux. Before uses the
library at `6d05d05d5652`. After uses the portable changes described
below. Each host used one compiler at `speed` with its default CPU
level for both builds, and wolfSSL 5.9.1 for comparison. The x86-64
host was an AMD EPYC 7302 and the arm64 host a Cortex-X925.

| Operation | x86-64 before | After | wolfSSL | arm64 before | After | wolfSSL |
|---|---:|---:|---:|---:|---:|---:|
| SHA-256 | 1,219.5 | 1,090.7 | 40.2 | 361.6 | 333.9 | 175.9 |
| SHA-512 | 1,225.5 | 1,040.1 | 159.1 | 322.0 | 274.1 | 76.2 |
| ChaCha20-Poly1305 | 2,445.5 | 2,291.5 | 44.1 | 794.2 | 748.0 | 104.8 |
| AES-256-GCM | 86,865.2 | 45,856.5 | 31.8 | 41,947.5 | 22,966.8 | 350.6 |
| X25519 | 1,818.6 | 1,497.6 | 33.8 | 850.9 | 677.9 | 45.8 |
| Ed25519 sign | 7,369.5 | 3,052.0 | 41.9 | 3,142.5 | 1,156.8 | 37.3 |
| Ed25519 verify | 15,145.9 | 10,668.1 | 66.1 | 4,589.7 | 3,147.9 | 42.2 |

The programs from `scripts/library_costs.py` used 64 KiB for each
hash and seal, with 64 bytes of associated data for sealing. Each
curve repetition made 16 calls, with a 256-byte message for signing
and verification. One repetition had to match the reference checksum.
Nine samples on one pinned CPU alternated the order of the builds.
Each sample subtracts a zero-repetition process's user CPU time from
the measured process's and divides by the call count. Host load varied,
especially on x86-64, where the original AES-256-GCM samples ranged
from 56 to 91 ms. Compare builds within a trial. The earlier measurements
above used different workloads or builds.

Each row gives the drop in time for the whole operation from adding
one change. The curve changes build on each other in the order shown.
The two X25519 changes were already present when measuring doubling.

| Change | x86-64 | arm64 |
|---|---:|---:|
| SHA-256 words | 10.6% | 7.6% |
| SHA-512 words | 15.1% | 14.9% |
| ChaCha20 words | 6.3% | 5.8% |
| AES S-box | 47.2% | 45.2% |
| Field squaring in X25519 | 7.6% | 13.0% |
| Inversion chain in X25519 | 10.9% | 8.4% |
| Point doubling in signing | 8.8% | 12.4% |
| Fixed-base comb in signing | 43.6% | 53.5% |
| Scalar reduction in signing | 8.3% | 4.4% |

SHA-512 assembles each word from two 32-bit halves. Shifting each
byte into a 64-bit word raised the x86-64 median from 645 to 887 µs
in a separate trial. AES already expanded its key once per call.
With the faster S-box in place, a four-bit GHASH product raised the
median seal time from 30,250 to 30,335 µs on x86-64 and from 22,962 to
23,634 µs on arm64. The original product remains.

### Wider field elements

With five 51-bit digits at `speed`, verification of a 256-byte message
took 731 µs on Linux x86-64 and 221 µs on Linux arm64. The same calls to
Monocypher 4.0.3 took 188 and 59 µs. Both peers of a TLS 1.3 handshake
together took 4,431 and 1,450 µs, against 887 and 398 µs for portable
wolfSSL. These are elapsed times on one pinned core. The x86-64 run used
the library cost runner. The arm64 run took the median of five samples
after subtracting the time for zero repetitions, with 1,600 verifications
or 200 handshakes per sample.

On arm64, passing the leaf and intermediate from the `x509-trust`
fixture to `x509.verify` with that fixture's trusted root, time and DNS
name took 456 µs per chain, about 2,195 chains per second. The root is
the trust anchor. The two signatures checked are the intermediate's and
the leaf's. This measurement excludes the handshake.

## Board peripherals

The application owns the register blocks exclusively, including the
shared clock and reset controls. Pass their base addresses to the
constructor for the board. Do this at startup with the other core and
interrupt users excluded. In particular, concurrent DPORT reads on the
original ESP32 require additional synchronization. No provider probes
for hardware. RP2040 imports no device provider.

| Board | Constructor | SHA-256 and caller-key HMAC | AES-128 block | 512 × 512 product | P-256 point | Dedicated HMAC |
| --- | --- | --- | --- | --- | --- | --- |
| RP2040 | `cryptoport.portable` | software | software | software | software | absent |
| RP2350 Hazard3 | `platform/riscv/crypto.rp2350` | SHA256 | software | software | software | absent |
| STM32H753 | `platform/cortex_m/crypto.stm32h753` | HASH | CRYP | software | software | absent |
| ESP32 | `platform/xtensa/crypto.esp32` | SHA | AES | RSA | software | absent |
| ESP32-S3 | `platform/xtensa/crypto.esp32s3` | SHA | AES | RSA | software | HMAC, key slot 5 |
| ESP32-C3 | `platform/riscv/crypto.esp32c3` | SHA | AES | RSA | software | HMAC, key slot 5 |
| ESP32-C5 | `platform/riscv/crypto.esp32c5` | SHA | AES | RSA | ECC | HMAC, key slot 5 |

Every listed path passed on the physical board. The RP2350 Arm
constructor is also available under `platform/cortex_m/crypto`.
The [vectors](../scripts/crypto/peripherals/vectors.ldn) check the
selected path as well as equality with software. SHA-256 covers 0, 3,
4, 55, 56, 64, 128 and 129 bytes. AES-192 and AES-256 take the software
path. A short digest, a bad AES key length, a short product, an altered
P-256 generator point and a short tag must be refused. The integer
product uses the RSA multiplier alone. Point validation verifies no
signature.

After success and after a zero polling budget forces failure, the
[AES check](../scripts/crypto/peripherals/residual.ldn) encrypts zero
without loading a key or resetting the engine. All five engines gave
the known zero-key ciphertext. Caller-key HMAC clears both scratch
buffers and resets SHA. A forced timeout followed by a fresh MAC gave
the expected tag. Forced timeouts of SHA-256, the integer product and
the C5's point check each reset their engine, and the next call gave
the right answer. On the C5 every reset waits for the engine's PCR
ready bit. These checks do not inspect hidden registers, spills
or timing leakage. The out-of-range slot 6 is refused before accessing the controller.
On the three ESP chips with HMAC, slot 0 had no assigned purpose. The
provider read its purpose metadata, refused it and left the tag intact.
The check stops if slot 0 is assigned. Neither refusal starts HMAC.

On these three chips `BLOCK_KEY5` holds a public test key with purpose
`HMAC_UP`: twenty `0x0b` bytes followed by twelve zero bytes, which is
RFC 4231 test case 1's key padded as HMAC pads it. The dedicated HMAC
engine read it through slot 5 and gave the RFC tag for "Hi There". It
also gave the software tag for messages of 0, 32 and 55 bytes. A
56-byte message was refused, as was a tag overlapping the data. A
zero polling budget forced a timeout. Metadata in RAM that claimed
slot 0 for `HMAC_UP` passed the provider's check, and the engine itself
then reported an error. Both failures left the tag intact, and the next
call gave the RFC tag. The result registers read zero after every
call. The board selections enable the DS and HMAC clocks, and on the C5
they select the eFuse key in the Key Manager. The key is not
read-protected. A board without it fails these vectors at status 805.

The provider leaves upstream mode by writing bit 0 of
`HMAC_SET_RESULT_FINISH`, as the C5's register description gives.
ESP-IDF's driver writes 2 on all three chips. A hand-written probe on
the S3 and C5 wrote bit 0 alone after a calculation. The result
registers then read zero, and after a reset of SHA alone the next
calculation gave the RFC tag.

With the maintainer's authorization, the key was burned once on each
rig board, after a `--virt` dry run and under the rig lock. It changed
only `BLOCK_KEY5`, `KEY_PURPOSE_5` and their two write-disable bits:

```sh
espefuse --chip esp32s3 -p PORT burn-key BLOCK_KEY5 key.bin HMAC_UP --no-read-protect
```

Afterwards espefuse leaves the chip in its download mode. From there
the ESP32-C5's SRAM run never reaches its stop. Reset the chip onto
its fixed image first, for example with
`esptool --chip esp32c5 -p PORT --after hard-reset read-mac`.

Build from the checkout root and run only in an authorized rig window.
The [board tool](../environments/boards/README.md) takes the common
lock per board. It expects the Pico 2 in its resting Hazard3 mode.
The following commands use new directories. The timing loader checks
the returned status, and a single run supplies functional evidence only.

```sh
python3 scripts/crypto/peripherals.py --refine "$REFINE" --output "$BUNDLE"
python3 environments/boards/timing.py remote --bundle "$BUNDLE" --output "$RESULTS" --repeat 1 \
    --board rp2040 --board rp2350_hazard3 --board stm32h753 \
    --board esp32 --board esp32s3 --board esp32c3 --board esp32c5
```

The [run record](../scripts/crypto/peripherals/results.json) names each
board's image digest, its result and the path of each operation for the
run of the committed sources. The vectors stay outside the board gate.
They need the test key in the rig boards' `BLOCK_KEY5`, which another
rig lacks, and they check functions rather than the fixed images the
gate keeps.

The [board sources](../scripts/crypto/peripherals/devices) list the register
bases. The register layouts follow the [RP2350 datasheet](https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf),
[STM32 RM0433](https://www.st.com/resource/en/reference_manual/rm0433-stm32h743-and-stm32h753-arm-cortex-m7-32bit-mcu.pdf)
and [ESP-IDF chip headers](https://github.com/espressif/esp-idf/tree/v6.0.1/components/soc).
