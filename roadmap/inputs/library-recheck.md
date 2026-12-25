# The library's callers measured against the new forms

[The design comparison](language-design.md) paired each R34 feature with
the library callers it might replace and asked R34.90 to compile old and
new callers on the same inputs. This page records what that found, on
the tree of `8020e1a8f4a0` and the item's own. Each trial kept its
results first: a trial whose output, refusal or failure path differed was
not measured further. No trial did.

The library changed in none of them. Four compiler changes came of it,
D7881 to D7883 and a fixture each for them and for CBOR (D7884). D7885
records why each library caller kept its form.

## How it was measured

Sizes are linked image bytes, a hosted image's `.text` (`size -A`) or
loaded bytes and a firmware image's flash, each table naming which, or a
routine's instructions counted from `--emit asm`, labelled as such. The compiler is a debug build of
each tree; the code it emits does not depend on the build mode, which
the build-modes comparison checks. A library trial compiles one program
twice with one compiler, `refine compile --library DIR`, DIR the
library as written and a copy with the trial's change.
The trial programs, the copies and the counting script are host-local.
The figures below are what the tree reproduces with these commands.

Four trials were compiled both ways: `core/big`'s limb products,
`core/text/shortest`'s 128-bit values, `numeric/dense`'s scaled
addition with its tail, and a lookup of the `(found, value)` form. The rest of the
corpus was screened by reading, not compiled: the other scalar tails and
found flags have the shape of the one measured, and its verdict is
carried to them by that likeness, and the fixed-point, view and
destructuring scans found no caller to compile. Each section says which
it did.

## Wide integers

The comparison's first question was whether one `u128` product can replace
`bits.multiply_wide`'s pair. At `8020e1a8f4a0` it could not. At size or
speed on x86-64, `u128(x) *% u128(y)` stopped emission with an internal
defect (D7881). The checked product compiled to more than twice the pair's
instructions on every target.

The program has three routines: `pair` returns
`bits.multiply_wide(x, y)`'s halves, `wide` returns
`u64((u128(x) * u128(y)) >> 64)` and
`u64(p & 0xffffffffffffffff)`, and `wrapped` does the same with `*%`.
Instructions at speed, the pair's including the `multiply_wide` and
`multiply_wide_u64` it calls:

| target | pair | `wide` before | `wide` after |
|---|---|---|---|
| linux-x86-64 | 74 | 161 | 23 |
| linux-arm64 | 77 | 137 | 19 |
| linux-rv64 | 103 | 161 | 33 |
| cortex-m0 | 273 | 630 | 166 |
| rv32 | 363 | 849 | 257 |
| xtensa | 395 | 860 | 252 |

At size the same order holds: x86-64 32 against 82, Cortex-M0 180
against 273. The lowering formed the low word from the four partial
products the high word needs, and no backend selected it as one multiply.
Neither a zero upper word nor a known comparison was folded, so `>> 64` ran
the general word shift. Lowering now makes the low word one wrapping
product after the high one, and simplification folds a zero factor or
mask, a full mask, a known comparison's integer and a shift at or past the
width (D7882, D7883).

The existing `i128` caller, `numeric/scaled`, shrinks with it. Each
program below was linked by each tree's compiler from its own library,
at the same target settings, before and after. A hosted figure is the
image's loaded bytes, `size`'s text plus data; a firmware figure is the
flash `scripts/firmware_limits.py` reports for the image at `size/auto`,
`speed/auto` and `none/off`, including the bytes past a lane's 32 KiB
where the image does not fit there:

| program | target | size | speed | none |
|---|---|---|---|---|
| `runtime/library-shared-scaled` | linux-x86-64 | 18,114 → 14,861 (−18.0%) | 18,424 → 15,224 (−17.4%) | 59,823 → 58,368 (−2.4%) |
|  | linux-arm64 | 12,426 → 11,226 (−9.7%) | 11,138 → 9,662 (−13.3%) | 77,343 → 75,363 (−2.6%) |
|  | Cortex-M0 reference | 16,252 → 15,440 (−5.0%) | 15,968 → 15,172 (−5.0%) | 30,120 → 28,860 (−4.2%) |
|  | RV32, `sifive-e` | 26,122 → 24,658 (−5.6%) | 25,326 → 23,874 (−5.7%) | 34,630 → 34,006 (−1.8%) |
| `runtime/scaled-finance` | linux-x86-64 | 27,940 → 23,475 (−16.0%) | 28,480 → 24,064 (−15.5%) | 94,744 → 92,707 (−2.2%) |
|  | linux-arm64 | 20,587 → 19,075 (−7.3%) | 19,151 → 17,315 (−9.6%) | 125,531 → 122,759 (−2.2%) |
|  | Cortex-M0 reference | 28,452 → 27,528 (−3.2%) | 28,164 → 27,256 (−3.2%) | 53,036 → 51,268 (−3.3%) |
|  | RV32, `sifive-e` | 45,376 → 43,664 (−3.8%) | 44,436 → 42,736 (−3.8%) | 60,540 → 59,668 (−1.4%) |

Every lane the firmware judge builds moved the same way: on Cortex-M0
the shared `numeric/scaled` program is 5.0% smaller at size, on RV32
5.6%, on x86-64 18.0% and on arm64 9.7%. Counted in instructions instead,
from `--emit asm` at size, the shared program went from 7,656 to 7,207 on
Cortex-M0 and from 9,916 to 9,271 on RV32, and its `quotient` and
`settle` routines from 2,579 and 2,498 to 2,520 and 2,408 (D7882).
`runtime/scaled-q15-ties` now fits `mps2-an505`'s 32 KiB at none/off,
32,040 bytes where it needed 33,208, and its limit there is removed.

`runtime/wide-products-of-widened-words` holds both products and the
constant shifts up to 127, and `runtime/wide-products-by-constants` the
products by a constant that keep a nonzero immediate beside the high
multiply now that D7882 folds a zero upper word.
`runtime/wide-shift-counts-past-the-width` shifts by 128, 129 and amounts
with a nonzero upper word, written and read from storage, and
`runtime/zero-factors-keep-their-producers` and
`runtime/zero-factor-keeps-its-trap` pin that a dropped operand still
runs its calls and its overflow check. `runtime/library-shared-scaled`
still needs more than the RV32 lanes' 32 KiB at none/off, so `SR-4715`'s
limits stand.

Then two callers were tried in `u128`, after the change:

- `core/big`'s 64-bit `multiply_limb`, `add_multiply_limb`,
  `subtract_multiply_limb` and `high_product`. The results were
  unchanged. A limb took 33 instructions at speed on x86-64 where the
  written form takes 24: the carry out of the sum's low word is `setb`
  and two zero-extensions, where `if sum < low then upper +% 1` is one
  `adc` (D4500). `runtime/benchmark-game-pidigits` grew 384 bytes at speed
  on x86-64, 320 on arm64 and 200 on RV64. Every hosted x86-64 program grew
  1,682 bytes at none, since the exact float path reaches the limbs.
- `core/text/shortest`'s 128-bit values. The digits were unchanged on
  `runtime/float-text-shortest`, `float-text-single` and
  `float-text-rust-suite`. The x86-64 images grew by 256 to 384 bytes at
  speed, 31 to 973 at size and 1,703 to 23,020 at none.

Both keep their form. `SR-4715` holds the carry.

## Reduced precision

`core/cbor`'s reader widens a binary16 or binary32 to binary64 on bits and
keeps a NaN's payload. `numeric/reduced`'s `widen` gives the quiet NaN, and
`core` imports nothing from `numeric`. `runtime/cbor-half-nan-payload`
pins that `f9 7e 01` copies to `fb 7f f8 04 00 00 00 00 00` (D7884). No
other library code decodes either format.

## Fixed point and decimal

No library caller writes cents, mills or a binary scale beyond
`numeric/fractional`, which keeps Q15 and Q31. Luma weights such as
`(299r + 587g + 114b + 500) / 1000` in `core/pixels` and `core/display`
are one integer ratio each, which `numeric/scaled` would only widen.

## SIMD

`numeric/dense`'s scaled addition, given a masked tail through
`core/mem`'s `load_masked` and `store_masked` in place of its scalar tail
loop, kept its results on 37 elements and grew. The x86-64 image:

| level, objective | scalar tail | masked tail |
|---|---|---|
| x86-64-v3, speed | 10,057 | 12,809 |
| x86-64-v1, speed | 6,806 | 9,730 |
| x86-64-v3, size | 8,654 | 12,053 |
| x86-64-v1, size | 6,340 | 9,850 |

The masked operations check each lane and loop over it, so they add the
checks and loops a tail of up to seven elements does not need. The other
tails the scan found, in `vector_products`, `symmetric`, `core/chacha` and
`core/io/memory`, have the same shape. They were screened by reading and
left without a trial of their own.

## Strided views

`core/pixels`' `crop` is the only copy the scan found where a reader
could read the parent, and no library code calls it.
`numeric/dense`'s transposes and blocks and `numeric/sparse`'s transpose
already change steps, and `numeric/fourier`'s packed rows are copied
because their consumers need contiguous data.

## Destructuring and matching

No library `match` arm binds a payload only to read its fields or matches
an inner variant again.

## Variants and optional values

The scan found ten `(found, value)` pairs and sentinels. Examples are
`core/date/tz`'s `next_change`, `core/log`'s `has_time` and
`platform/linux/vdso`'s lookups. A lookup returning an optional struct
of the D7880 form, matched by its caller, kept its result. At speed
`find` grew from 47 to 52 instructions on x86-64 and from 72 to 75 on
Cortex-M0, its caller from 39 to 68 and from 112 to 115. The ten library
pairs were screened by reading against that trial, not compiled one by
one. The library has no optional template of its own. Each module would
write one, as D7880 leaves to them, for two shorter names and no copy or
allocation saved.

## Allocation and copying

None of the trials allocates. The wide, SIMD and optional trials copy the
same bytes in both forms. Their values are registers or the same result
words. The only copy a new form could remove is `core/pixels`' crop,
1,024 bytes for a 16 by 16 RGBA crop, and no library code makes it.
