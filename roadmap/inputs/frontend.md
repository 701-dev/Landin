# Comparing frontend stages

The [Landin source table](../../compiler/landin/sources/sources.ldn)
and scanner have direct comparisons with Ada. Ada still handles every
file passed to `refine`.

## Where to compare

At `37877121f5a3` the Ada snapshot and set occupy 440 lines. The following
boundaries have different consumers and much larger implementations.
Counts include comments and declarations, using `wc -l` on the matching
Ada sources under `compiler/ada/src`.

| Boundary | Files | Lines | What the next stage sees |
|---|---|---:|---|
| Source | `source/landin-source` and `-sets` | 440 | Ids, names, bytes, positions and lines |
| Scanner | `syntax/landin-tokens*` and `source/landin-source-names` | 2,859 | Tokens, spacing, spellings and faults |
| Syntax table | `syntax/landin-syntax`, `-dump` and `-forest` | 3,367 | Nodes, links, spans and stable dumps |
| Parser | Remaining `syntax/landin-syntax*` | 17,274 | Trees, recovery and diagnostic records |
| Diagnostics | `diagnostics/landin-diagnostics*` | 10,622 | Reports, fixes and explanations |

The parser body alone has 15,031 lines. Before porting it, measure its
subdivisions against the syntax dump and split further where a smaller
comparison can stand on its own.

## Repeat from the repository root

Use the pinned Linux x86-64 shell. The first translation needs only
Python. A zero count runs the table controls without any fixture input.

```sh
out=$(mktemp -d)
python3 -I -B compiler/trial/translate.py compiler/landin/compare x86_64 > "$out/source.py"
printf '\000\000' | python3 -I -B "$out/source.py"
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py "$refine" "$out/ada/reference" "$out/pairs"
python3 compiler/trial/run.py "$out/stream" --refine "$refine"
```

The [comparison](../../compiler/landin/compare.py) keeps inputs, generated
programs and dumps in the new output directory. Each numbered `.in` file
can be redirected into any program. Compare stdout with the corresponding
`.ada` file. The Ada program calls `Landin.Source.Sets`, `Landin.Source`
and `Landin.Tokens.Lexer` directly. The four comparison runs translate
the same Landin closure to Python for each architecture or compile it
with the Ada-built compiler
for Linux x86-64 and arm64. QEMU runs the arm64 binary. These checks are
manual and separate from the shipping compiler build.

## Source-only bootstrap at `e2a7e7090`

The first translation stopped at `get` returning a snapshot borrowed from
two arguments. Repeating with the original translator on the final sources
took 0.04 s and 12,928 KiB peak RSS up to that refusal. The extended
translator took 0.05 s and 13,276 KiB to generate the x86-64 Python program.
Both are single GNU time observations with Python 3.14.7 on Linux x86-64
(EPYC 7302). To reproduce the refusal, substitute the following script
for the translator in the first command.

```sh
git show 37877121f5a3:compiler/trial/translate.py > "$out/before.py"
```

The executable sources at `e2a7e7090` retain the examples that require
the extensions.

| Construct | Reproducer |
|---|---|
| Borrowed results and slices with field endpoints | `get` and `slice` in the source table |
| Qualified result type and library calls | `position` returning `locations.location` |
| Qualified construction and field lengths | `show` in [the comparison main](../../compiler/landin/compare/main.ldn) |
| Zeroed arrays of word records and a fallible procedure call | `batch` creating the slots and calling `try show(item)` |

That closure included both comparison files, the source table and the
actual [line index](../../core/text/locations/index.ldn), 11,398 bytes
in all. It has no target conditional. The separate stream trial exercises
both architecture branches and still rebuilds identical binaries per
target. Its arena model is confined to the old probe. The translator
trusts checked sources, erases origin annotations and uses one global
scope for routine bodies. It refuses duplicate routine and record names.
It cannot check lifetimes or bootstrap the full compiler. Neither native
reference machine has a budget result.

## Source-only results

Two runs gave the same output. Each compared 356 positive and 1,644
negative source files plus every fixture source named through
`compiler/tests/diagnostics.matrix` (1,694 files, 33 additional). Unit
cases with no source file contribute no bytes. Another 257 snapshots
share one name and include all byte values, mixed terminators, malformed
input, a shift and 32,769 consecutive newlines. Across 708,434 input
bytes, every path agreed at all 710,724 positions including EOF. The
SHA-256 of the concatenated Ada dumps in batch order was
`00c7ac43e84609e0209469ae59094081b5ef8dccfbaf6063882eac2f14380274`.

Each dump includes identities, names, complete bytes, line counts,
one-based byte coordinates, half-open full and trimmed line spans and
line text. The comparison took 20.48 s and peaked at 38,936,576 bytes
in its logged scope including translation, both native builds and all
comparisons. It excludes building the Ada compiler and reference program.
This first run measured source handling only.

The caller supplies slot, byte and line storage. Only successful appends
advance the published count. Keep the three prefixes unchanged while
views exist and reacquire by id after moving storage. The
[controls](../../compiler/landin/compare/controls.ldn) reuse the input,
exhaust each workspace, retry, relocate the prefixes, read through another
append and reject bad ids, offsets, lines and spans. The test main uses
binary stdio and bounds each batch to 257 files, 65,535 bytes per string
and 131,072 slots each for bytes and line starts. These limits belong to
the test transport. The table takes slices sized by its caller.

## Scanning and interning

At `031b138f4` the [scanner](../../compiler/landin/scanner/stream.ldn)
reads a snapshot and fills three caller-owned slices. A stream identifies
the snapshot and the three populated prefixes. The last token is EOF.
Token and spacing spans together cover the original bytes. Keep the
snapshot and spelling table alive when reusing the slices. Copy the
spans, ids and fault records a later stage needs before that reuse.

Each source dump now has a header with the source id and four counts
(tokens, spacing, faults and names so far in the batch). The records
follow in stream order. Each span includes both offsets and both
one-based byte coordinates, including EOF.

| Record | Evidence after the kind and span |
|---|---|
| T | Identifier id and bytes, integer base and digit span, or assignment operation |
| S | The kind distinguishes blanks, line ends and the three comment forms |
| F | Where applicable, initial byte, capitalised id and spelling, import flag, missing point and its position, opener span and refused literal kind |

The [reference](../../compiler/landin/reference.adb) reads the public Ada
token, space and fault queries. It uses the current identity-valued
`Names.Hash` to print opaque ids. Both scanners issue ids on first
appearance. The [library table](../../core/text/scanning/scanning.ldn)
keeps the spelling bytes separately from the index. No dump walks the
buckets. The second snapshot of each multi-file batch grows the index
from 256 to 16,384 buckets and rebuilds it in id order. One batch
inserts 1,500 distinct numbered names and reads them all in reverse
after growth, alongside repeated names differing in case.

The [comparison main](../../compiler/landin/compare/lexical.ldn) reserves
16,384 tokens, 32,769 spacing records and 16,384 faults per snapshot.
A batch has 32,768 spelling slots and 131,072 spelling bytes. These are
test limits. On a short output buffer discard all three stream prefixes
and retry. Names issued before exhaustion remain valid. The zero-input
controls exhaust each stream separately, including a missing EOF slot,
and retry with the same spelling table. The
[library fixture](../../compiler/tests/fixtures/runtime/core-text-scanning/main.ldn)
also checks collisions, input reuse, byte exhaustion and malformed UTF-8.

The comparison checks the committed vocabulary against the Ada
enumerations and punctuation tables. Regenerate it with
`python3 compiler/landin/vocabulary.py`. The first extraction also
picked up documentation references from `Construct`. That made
`a[0250]` look like a name followed by a character literal. The
[generator](../../compiler/landin/vocabulary.py) now reads signs from
`Sign_Spelling` and `Compound_At` alone. A regression input exercises
all three bracketed references as decimal runs between brackets.

### Bootstrap and results

Before adding the scanner, the source-only run reproduced the digest
above. The translator now reserves its runtime globals, imports and
builtins, including names used by the probe. The stream trial checks
collision refusals and still rebuilds identical binaries per target.
The scanner has no target conditional. Both Python translations were
identical. The other executions were native Linux x86-64 and Linux arm64
under QEMU.

The ten files reported by the translator total 58,177 bytes, including
the real source table, line index, scanning library and comparison code.
To repeat the first refusal on this closure, use
`git show d1829dd2f7fd:compiler/trial/translate.py > "$out/before.py"`
and run that script in place of the translator above. Single GNU time
observations with Python 3.14.7 on Linux x86-64 gave 0.05 s and
13,084 KiB peak RSS to the refusal at remainder, then 0.11 s and
13,752 KiB for the successful translation with all three extensions.

| Previously unsupported construct | Executable reproducer |
|---|---|
| Nonnegative integer remainder | `bucket` in the scanning library |
| Boolean negation | `run_end` in [numbers](../../compiler/landin/scanner/numbers.ldn) |
| Exit from a loop | `quoted` in [literals](../../compiler/landin/scanner/literals.ldn) |

Two runs agreed over 2,560 snapshots and 739,617 bytes. The earlier
corpus and controls gained 256 isolated byte cases, three growth inputs
and eleven lexical probes. These include `>>`, compound assignments,
malformed integers, floats and escapes, nested comments, bidirectional
controls and raw indentation. All 95 token kinds, five spacing kinds
and eleven fault kinds occurred among 161,779 tokens, 145,197 spacing
records and 542 faults. The 15,119,096 bytes of Ada output in batch
order had SHA-256
`fb575cc5ec581eccfb9bc9aea9dec457d33b4cb9081353d3d0f0dbea674c7e82`.
The repeat took 48.74 s and peaked at 49,012,736 bytes in the logged
scope, including translation, both Landin builds and comparisons, with
the Ada compiler and reference already built. These observations do
not establish either native machine's budget. Rerun the comparison
before extending the closure to syntax, recovery or rendering.
