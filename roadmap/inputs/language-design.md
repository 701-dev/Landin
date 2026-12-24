# Which operations need language support?

These are candidates for R34.20 through R34.80. They change no accepted
source or ABI. The comparison starts at `50ea15b91f83`. Costs below count
operations or storage in the source. R34.90 measures the compiled programs.

Run `python3 roadmap/inputs/language-cases.py -v` for one test per section.
The [executable examples](language-cases.py) model results and refusals in
Python. An exception marks a refused input or a checked failure, as specified
below. They cannot establish that a compiler diagnoses a program. For the
current compiler, run these existing examples and counterexamples together.

```sh
./scripts/dev-test.sh \
  --fixture=runtime/bits-oracle \
  --fixture=negative/module-scalar-fold-overflow \
  --fixture=runtime/codec-cbor \
  --fixture=negative/float-literal-overflows-context \
  --fixture=runtime/fractional-arithmetic \
  --fixture=negative/distinct-compare-across-types \
  --fixture=runtime/math-fma-each \
  --fixture=negative/array-copy-length-mismatch \
  --fixture=runtime/dense-views-and-norms \
  --fixture=runtime/library-shared-pixels \
  --fixture=negative/core-text-frame-slice-escape \
  --fixture=runtime/variant-struct-payloads \
  --fixture=negative/variant-match-not-exhaustive \
  --fixture=runtime/pointer-unions \
  --fixture=negative/pointer-union-holds-one-atom
```

## Wide integers

[Decimal input](../../core/text/decimal.ldn) splits a product into two
`u64` results from `bits.multiply_wide`. Near a tie it takes a second
product. A pair still makes sense when only one half survives. With a
scalar, widening both factors **before** multiplication makes the full
product available to shifts and comparisons without manual carry handling.
A library pair cannot give a literal its range or check a folded expression.

Add contextual `u128` and `i128`, unsigned and two's complement respectively.
Keep the default literal type. Check the signed minimum after applying its
sign. Require written conversions and check the destination range. Extend
[0290]–[0320], including truncation toward zero, checked overflow and
explicit wrapping modulo 2¹²⁸. Refuse a known out-of-range initializer,
trap on checked runtime overflow. In `test_wide` the maximum plus one wraps
to zero only with `+%`. Narrowing the maximum to `u64` fails.

Use 16 bytes in target byte order, aligned like a target `u64`. Keep old
layouts and the two-result routine. Start with internal calls only. Refuse
a foreign signature on each target until its argument, return and aggregate
conventions have independent probes. On small targets compare helper code
size against the pair before migrating even a single call.

## Reduced precision

[CBOR widening](../../core/cbor/reader.ldn) works on bits to retain NaN
payloads. Keep that path for wire data. A `u16` wrapper costs the same two
bytes but cannot distinguish formats at a call unless it has a distinct
type. Give `f16` and `bf16` separate identities, the layout of `u16` and
respectively 5 and 8 exponent bits. A buffer of 256 samples then saves
512 bytes against `f32`, before any conversion workspace.

Start with storage and explicit conversions. Round once to nearest, ties
to even, preserve signed zero, subnormals and infinities, and refuse a
finite constant rounding to infinity. Trap on the analogous runtime
conversion. A numeric NaN conversion gives a quiet NaN, with canonical
destination bits. Raw copies keep all bits. Resolve SR-1895 before relying
on arithmetic NaN bits. In particular, do not implement a direct conversion
from `f64` by rounding twice through `f32`.

Write arithmetic as `f32(a) + f32(b)` and narrow explicitly. Refuse bare
half addition and mixed widths. Automatic promotion would change the type
of an intermediate, and rounding every sum to storage precision changes
accumulation. Keep existing generic floating implementations opt-in.
`test_reduced` uses exactly representable inputs, checks both tie directions
and the smallest subnormal of each format, and refuses 65536.0 as `f16`.
The exhaustive encoding and native comparisons belong to R34.30.

## Fixed point and decimal

[Fractional arithmetic](../../numeric/fractional/arithmetic.ldn) saturates
Q15 and Q31 and rounds ties upward. At −1.5 units that gives −1, whereas
nearest-even gives −2. Reusing the routine silently changes calibration.
Plain integer cents have the opposite problem, since adding mills succeeds.

Use a library type parameterized by radix (2 or 10) and nonnegative
fractional digit count. Store signed 64-bit units, value units divided by
radix to that power. Require identical types for addition and comparison.
Give multiplication and rescaling a written destination scale and rounding
mode. Compute the exact product in `i128`, check scale factors and any
further widening, round once and return a declared overflow error if the
intermediate or result cannot fit. Keep saturation a named operation and
leave Q15 and Q31 alone. This avoids new literal syntax and an implicit
choice of currency rounding. `test_scales` rounds −3/8 to −2 quarter
units and 1.005 to 100 cents, refuses cents plus mills and checks overflow.

## SIMD

[Scaled addition](../../numeric/dense/elements.ldn) casts two addresses
to array pointers in an unchecked block and runs a separate tail loop.
A second vector type would duplicate [0590] and require conversions at
both loads. Keep fixed arrays, scalar broadcast and array layout. Add
library operations over a same-length bool array, with compiler support
where it removes work. A masked load reads only true lanes and fills the
others with zero. A masked store leaves inactive destinations untouched.
Check every active index before writing. Require only element alignment.

Reduce in increasing index order from a written seed with the scalar
operator's checks. A tree reduction or contraction can change a float
answer or hide intermediate overflow. Keep fused multiply-add explicit.
The scalar loop defines every feature level, including widths without a
native instruction. In `test_lanes` two samples fill four lanes and sum to
9. Enabling the third access fails bounds checking. A two-bit mask for
four lanes fails shape checking. Compare the tail against the existing
loop on image rows and audio blocks before replacing it.

## Strided multidimensional views

[Dense matrices](../../numeric/dense/dense.ldn) already transpose by
changing steps. [Pixel crop](../../core/pixels/pixels.ldn) copies each
output byte. A 16 by 16 RGBA subimage takes 1,024 copied bytes when the
consumer could read the parent directly. Keep the copying API for an
independent image. Try a library descriptor with fixed rank, backing
slice, base element index, `usize` extents and signed `isize` element
strides. Each extra axis costs two target words. This changes neither
ordinary slice indexing nor collection layout [0620].

Validate rank and component widths first. For any empty axis allow a base
through one past the end and form no address. Otherwise start both extrema
at the base. For each axis add the negative part of (extent − 1) × stride
to the minimum and the positive part to the maximum. Check every product
and sum in target `isize`, then require both indices inside the slice.
Check coordinates independently before indexing. A constructor returns a
declared error on bad geometry. Transpose permutes axis pairs. Crop adjusts
the base and extents and revalidates. Keep the source's explicit `from`
and permission. Refuse a frame escape or writable view of immutable input.
Do not infer disjointness from bounds, since even zero stride can be valid
for reads. Require independent destinations for bulk writes.

`test_views` transposes six elements and walks a reversed crop at indices
5, 4, 2, 1. It accepts an empty axis without evaluating an overflowing
span, rejects that span on a nonempty axis and catches a negative minimum.

## Destructuring and matching

[Tree nodes](../../core/tree/tree.ldn) need only positional branch
bindings. Keep those short. In the [struct payload fixture](../../compiler/tests/fixtures/runtime/variant-struct-payloads/main.ldn)
the arm binds a point only to read `at.x` and `at.y`. Try
`spot((x: a, y: b), weight)` there. Recurse through named fields in
bindings and positional payloads in arms. Outside a match require an
irrefutable pattern. Reject duplicate fields and names. A library helper
can return the coordinates but cannot check coverage of an inner tag.

Evaluate the subject once, retaining a temporary for a computed value.
Test tags outside in before binding. Allow two arms for one outer case
only when their inner paths are disjoint. Require every reachable path
exactly once, with no variant wildcard. Report a missing path and point
at the earlier arm for overlap. In `test_patterns`, a whole branch covers
both children, so adding its left child duplicates coverage. Naming only
the left child misses the right one.

Preserve [1220] aliases. An `inout` leaf requires writable storage and
updates the original. Reject replacing either enclosing case before its
last use. Keep consumption explicit through `sink`. If one arm consumes
a place, a read after the join requires reinitialization on every consumed
path that reaches it. The model supplies one subject, writes 1 + 3 back
to its point and refuses a read when only the left child restores a
consumed place. Compare with two nested matches before adoption.

## Variants and optional values

[SQL](../../hosted/sql/sql.ldn) separates a false step, a missing column
value and a failed step. [Iterable](../../core/iter/iter.ldn) separates
`at_end` from `item`. Keep both interfaces. For a pull adapter try a
generic struct with a variant part, `absent` or `some(value: T)`. Use the
ordinary tag, payload alignment and trailing padding of that explicit
struct at every nesting depth. Compare size and offsets against the
expanded struct. Do not steal a payload bit or add a new keyword.

In `test_optional`, end is absent, a row containing SQL NULL is some
absent, and a row containing zero is some some zero. Busy stays a declared
error. An iterator yielding optional items needs the same two levels.
Refuse a match omitting some absent. An optional pointer [0480] already
uses one word with zero for its atom. A plain pointer has no null value.
Wrapping that union adds a tag but distinguishes an absent item from a
present item carrying the zero encoding. Flattening loses that distinction.
Keep explicit cases until callers show a saving beyond two shorter names.
Neither a multi-atom pointer union nor a new fallible loop is needed.

## Replaying the comparison

Keep RP1–RP6. No text indexing, conformance collision or package version
changes follow from these callers. Fixed parameters suffice without
compile-time execution, written origins survive adapters, and scalar
fallbacks work with the existing backends. For R34.90 run old and new
callers on the same inputs and target settings. Check outputs, refusals
and failure paths first, then count copied bytes, allocator calls and
linked image bytes on hosted and small targets. Retain the old path when
a saving on one target costs another its image budget.
