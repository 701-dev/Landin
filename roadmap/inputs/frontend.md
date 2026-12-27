# The first frontend comparison

The [Landin source table](../../compiler/landin/sources/sources.ldn) now
has a direct comparison with Ada. It holds the bytes and positions a
scanner will read. Ada still handles every file passed to `refine`.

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
`.ada` file. The Ada program calls `Landin.Source.Sets` and `Landin.Source`
directly. The other four programs translate the same Landin closure to
Python for each architecture or compile it with the Ada-built compiler
for Linux x86-64 and arm64. QEMU runs the arm64 binary. These checks are
manual and separate from the shipping compiler build.

## Bootstrap surface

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

The closure includes both comparison files, the source table and the
actual [line index](../../core/text/locations/index.ldn), 11,398 bytes
in all. It has no target conditional. The separate stream trial exercises
both architecture branches and still rebuilds identical binaries per
target. Its arena model is confined to the old probe. The translator
trusts checked sources, erases origin annotations and uses one global
scope for routine bodies. It refuses duplicate routine and record names.
It cannot check lifetimes or bootstrap the full compiler. Neither native
reference machine has a budget result.

## What agreed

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
This measures source handling only. Lexical interpretation, syntax and
diagnostic text still need their own comparisons.

The caller supplies slot, byte and line storage. Only successful appends
advance the published count. Keep the three prefixes unchanged while
views exist and reacquire by id after moving storage. The
[controls](../../compiler/landin/compare/controls.ldn) reuse the input,
exhaust each workspace, retry, relocate the prefixes, read through another
append and reject bad ids, offsets, lines and spans. The test main uses
binary stdio and bounds each batch to 257 files, 65,535 bytes per string
and 131,072 slots each for bytes and line starts. These limits belong to
the test transport. The table takes slices sized by its caller.
