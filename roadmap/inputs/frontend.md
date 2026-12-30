# Comparing frontend stages

The [Landin source table](../../compiler/landin/sources/sources.ldn),
scanner, syntax table, imports, declaration headers, expressions,
bindings, routine bodies, recovery and diagnostics have direct comparisons
with Ada.
Ada still handles every file passed to `refine`.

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

Use the pinned Linux x86-64 shell. Every stage comparison accepts
`--native-only`. It compares the Linux x86-64 binary and the Linux
arm64 binary under QEMU against Ada. The historical Python translator
stops at the `listener` concept in `compiler/landin/modules/load.ldn`.
Without the switch the driver still requires both translations.
With it the driver skips translation, bytecode compilation and the
mutation controls that run inside the translated readers. Earlier
four-reader measurements below include the translations.

```sh
out=$(mktemp -d)
export LANDIN_BUILD_MODE=release
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only "$refine" "$out/ada/reference" "$out/pairs"
python3 compiler/trial/run.py "$out/stream" --refine "$refine"
```

The [comparison](../../compiler/landin/compare.py) keeps inputs, generated
programs and dumps in the new output directory. Each `.in` file
can be redirected into the matching program. For the wide frames
(`corpus-*`, `remaining-*`, `audit-*`, `recovery-*`, `damaged-*` and `truncations-*`),
use `ulimit -s 196608` in
a subshell for the x86-64 binary or `qemu-aarch64 -s 201326592` for
arm64. The script sets these limits for the corpus runs. Compare stdout
with the corresponding `.ada` file. The Ada program calls `Landin.Source.Sets`, `Landin.Source`
and `Landin.Tokens.Lexer` directly, plus the syntax forest and dump for
the tree inputs, the parser for imports and declarations, and lexical
reporting, repair and text rendering for the wide frames. These checks
are manual and separate from the shipping compiler build.

On a checkout that predates the listener, such as `35cfb1e98866`, the
following Python-only check runs the table controls with no fixture input.

```sh
python3 -I -B compiler/trial/translate.py compiler/landin/compare x86_64 > "$out/source.py"
printf '\000\000' | python3 -I -B "$out/source.py"
```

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
target. Its arena model is confined to the old probe. At this point the translator
trusted checked sources, erased origin annotations and used one global
scope for routine bodies. It refused duplicate routine and record names
across modules until the [scope comparison](semantics.md).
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
binary stdio and bounds each ordinary batch to 257 files, 65,535 bytes per string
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

## Syntax table and dump

At `e708c8aec` the [table](../../compiler/landin/syntax/table.ldn)
stores one descriptor per source, a postorder node array and a flat
array of child ids. Give the builder the three caller-owned workspaces
and the last published count. Start the next tree with its snapshot id
and byte length. Each append returns the new descriptor, with the new
node's id in `nodes`. Publish only after adding the program root.
Move the three used prefixes together between calls. A node id means
something only within its tree. Copying a tree to a new compilation
requires the corresponding snapshot and re-interns names in node order.
Transfer instead shares the backing arrays and invalidates the old slot.

The [dump](../../compiler/landin/syntax/dump.ldn) walks ids, never the
spelling index. The vocabulary generator reads all 128 node kinds and
the named subset from Ada. The caller supplies a byte slice and retries
with more space if necessary. The table stores the evidence for this
walk and comparison. Production-specific queries, mixed signature
indexes and line facts belong with the parser productions that use them.

In `trees.in`, two bytes of value 255 precede a normal batch.
[Six constructions](../../compiler/landin/compare/trees.ldn) use token
indices for anchors, names and delimiters. They cover an import and
binding, a foreign declaration with a caller parameter, an unchecked
block with a recovering call, a missing initializer, a comment-only
file and 512 atom declarations. Ada parses the same bytes. Neither
program receives the other's tree. Both discard tokens, copy in reverse
source order to a fresh name table and transfer the copies before
printing. The Landin controls also exhaust the descriptor, node, link
and dump buffers, relocate the first tree, replace the spelling index
and check that transferred slots are empty.

Each tree starts with its new source id, root and import count. Each
node contributes the enclosing id, the link beside its slots, any name
id and spelling, and for integers the radix tag and digit span. Then
comes the unmodified canonical dump with extents, anchors and slots,
including absent children. All four paths matched Ada across 544 nodes.
The 42,214 bytes of `trees.ada` had SHA-256
`05c15806b5d6acb6f722f711e2bd346c5fdeabe1f6556c4d1f2c406db7faee83`.
The source and scanner digest above matched before and after the port.
Only those earlier stages run on the full corpus here.

### Bootstrapping syntax

The closure has 14 files, 103,028 bytes, with no target conditional.
Repeat the x86-64 translation above with
`git show 03d76228caf5:compiler/trial/translate.py > "$out/before.py"`
as the earlier translator. It stopped at `t = zeroed` in `start_tree`
after 0.13 s at 13,592 KiB peak RSS. The extended translator took
0.23 s at 13,960 KiB. These are single GNU time observations with
Python 3.14.7 on Linux x86-64. The stream trial still yields identical
first and rebuilt binaries on each target. Neither native budget is
established.

| Previously unsupported construct | Executable reproducer |
|---|---|
| Zeroed local or result record of word fields | `start_tree` initializes its descriptor |
| Field assignment with value semantics | `include_span` modifies a copy and `copy_tree` re-interns a copied name |
| Slices of record arrays | `build_one` reads a token prefix and `compare_trees` publishes through bounded node and descriptor slices |

## Parser boundaries

Physical lines at `03d76228caf5` include comments and declarations.
The ranges partition `compiler/ada/src/syntax/landin-syntax-parser.adb`.

| Lines | Count | Work |
|---|---:|---|
| 1–3,805 | 3,805 | State, cursor, lookahead, nodes, diagnostics and recovery fences |
| 3,806–5,345 | 1,540 | Program, imports, declaration dispatch, names and selectors |
| 5,346–7,944 | 2,599 | Places, types, formals, concepts, conformances and structs |
| 7,945–9,186 | 1,242 | Bindings, conditions, patterns, parameters, returns and errors |
| 9,187–9,872 | 686 | Bodies, named and anonymous functions |
| 9,873–12,633 | 2,761 | Blocks, statements, loops and match |
| 12,634–14,962 | 2,329 | Expressions, conversions, literals and calls |
| 14,963–15,031 | 69 | Finalization |

Add the parser spec (68), precedence (190) and repairs (1,985) to
recover the 17,274 lines above. These routines call across the ranges.
For instance a type can contain an expression bound and a call can
contain a recovery block. Compare complete inputs of increasing reach.
R37.15 starts with imports, R37.16 adds types and signatures, R37.17
expressions and bindings, and R37.18 bodies and modules. R37.13 then
compares recovery across the full corpus before R37.14 renders reports.

## Token cursor and import prelude

At `1d4e6f304` the [cursor](../../compiler/landin/parser/cursor.ldn)
uses zero-based indices into the scanned prefix including EOF. Compute
line starts and indentation once, in token order. Only a separate line
end in the leading space begins another line. A block comment spanning
two lines does not. Count the bytes in the last run of blanks before
the line's first token. The other tokens inherit that indentation.

Pass a fresh tree and scratch slots to
[prelude](../../compiler/landin/parser/imports.ldn). It returns the
unpublished tree, the next token position and the number of reports.
Keep the first `imports` slots for the program, append subsequent
declarations and call `finish_program` before publishing. The
[comparison](../../compiler/landin/compare/preludes.ldn) handles just
one possible suffix, an atom declaration. It checks the stopping token
before consuming that suffix. The tree and reports survive disposal of
the tokens, spacing, faults, line facts and scratch slots.

A header of 65,534 selects `preludes.in`. Ada parses every file in full.
Its last import slot can hold an error declaration. The first token at
or beyond that slot's end is the stop, or the first token of the file
when there are no imports. The reference checks line facts through
`Tokens.Leading`. Each comparison includes the import count, one-based
stop index, kind and span, ordered report codes with primary and
secondary spans, and the canonical dump. Full recovery and diagnostic
rendering remain separate comparisons.

The 43 files cover empty input, comments, CRLF, aliases, selections,
malformed paths, repeated keywords, 256 segments or selections and
128 successive imports. Missing names at EOF retain the EOF anchor but
report on the preceding token. A missing closer can instead report on
the following token on the same line. Touching `//` and `/*` can move a
single name report over both signs. The controls retry short slot and
report buffers. Imports do not recurse, so a separate control descends
to Ada's limit of 128, unwinds and re-enters, then checks one refusal
with the outer opener and persistent EOF on further descent.

A second batch, `fragments.in` with header 65,533, removes the restriction
on what may follow the import. Each file has one damaged header. Compare
its nodes through the last prefix slot and its single report, the first
in Ada's list. Exclude the root and any later reports from the suffix.
These 33 cases exercise touching and separated operators, including
`!=`, `&&`, `||` and line-final `++`, comment openers and a line starting
with `fn`. A misspelt declaration keyword at the start of a line can
move both labels. The parser uses the
[library distance routine](../../core/text/scanning/scanning.ldn)
to recognize these spellings. A foreign spelling takes precedence.

### Bootstrapping the import parser

The 17 files total 130,298 bytes and have no target conditional.
To repeat the translator refusal use
`git show b511ecf047a9:compiler/trial/translate.py > "$out/before.py"`
in the recipe above and run that translator on the extended sources.
Inside an `if` arm, a bare `else` divides the branch. The short-buffer
checks in `parse_one` retain the parenthesized call with an integer
fallback that the previous translator could not read. Single GNU time
observations with Python 3.14.7 on Linux x86-64 gave 0.17 s and
13,640 KiB peak RSS to the refusal, then 0.19 s and 13,848 KiB for
the successful x86-64 translation.

Both Python translations, native Linux x86-64 and Linux arm64 under
QEMU matched Ada across 184 prefix slots, 1,231 nodes and 34 reports.
The 69,623 bytes of `preludes.ada` had SHA-256
`a140165e17b86ce570416fc1065e2bab9fffc2f300b6fc43b7548c4e4c02fb90`.
The four paths also matched the 5,985 bytes of `fragments.ada` with
SHA-256 `f30a456ec66aded8a7ad55fc54c2f04f9edf441ac3d730c7629ff2765b748600`.
The earlier scanner and syntax digests matched before and after the
port. The stream trial rebuilt identical binaries per target. Neither
native machine's budget is established. Rerun the comparison before
extending the closure to types and signatures.

## Types and signatures

After [the prelude](../../compiler/landin/parser/imports.ldn), pass its
result and the same workspaces to
[`headers`](../../compiler/landin/parser/headers.ldn). Each production
keeps its children on the unused tail of the declaration slots while it
builds the tree in postorder. The header parser adds the program root.
Publish the returned tree only on success. A short workspace can be
replaced and the parse retried from the prelude. The comparison exhausts
the routine's fixed slots this way, including after an import.

A [signature](../../compiler/landin/parser/signatures.ldn) reserves the
return and error slots, then the body slot for a routine declaration.
The remaining slots preserve the written order of parameters and
formals. Use [`signature_run`](../../compiler/landin/syntax/table.ldn)
with caller storage to collect either the runtime parameters or the
type and fixed formals in one pass. Each shared name has its own anchor,
the group's extent and the same child ids, including any `from` sources,
`escaping into` target or field bit positions.

The [declarations](../../compiler/landin/parser/declarations.ldn) cover
atoms, aliases, distinct types, encoded and ordinary unions, structs,
variants, concepts, conformances and bodyless C routines. The
[type parser](../../compiler/landin/parser/types.ldn) also reads function
types, including machine conventions. The header corpus uses
names or literals for bounds and values. The expression corpus below
exercises the same entry point with compound expressions.

A header of 65,532 selects `headers.in`. After the prelude facts and
ordered reports, each node contributes one line before the canonical
dump. The [Ada reference](../../compiler/landin/reference.adb) queries
both signature runs, declared types, shared flags, conventions, link
attributes, layout, parameter modes, origins and integer evidence.
[Landin](../../compiler/landin/compare/signatures.ldn) reads its tree
after releasing the token and scratch buffers. The dump also checks
each original slot, omitted children, spelling, anchor and extent.
Reports compare codes and primary and secondary spans in emission order.

The 173 files include 1,879 nodes and 115 reports. The longest mixed
signature interleaves 60 runtime parameters with 120 formals. Other
inputs distinguish a field of type `variant` from a variant part, check
which names after `from` begin another return, and nest pointers just
below, at and beyond the limit. The 108,777 bytes of `headers.ada` had
SHA-256 `133694508fd7e306ee8b132ab16e90ef0710601a788ec59f9d732ee5413f44d2`.

The agreement on damaged headers covers the inputs in
[`headers()`](../../compiler/landin/compare.py). They include invalid
first union members, duplicate link annotations, missing values, shared
formals, misplaced modes, mismatched closers and a declaration after an
unfinished bound. Other token deletions and substitutions can still
change the first report or the recovered tree. See the [corpus
comparison](#parsing-and-recovery) for wider coverage. The binding comparison below includes bare names without
`is` and bounds containing measurements and subtraction.

### Bootstrapping the headers

Before extending the closure, the comparison reproduced the scanner,
tree, prelude and fragment digests above. The new closure at `d02d5527b`
has 22 files and 194,644 bytes, including the scanning and line-index
libraries. It has no target conditional. To reproduce the first refusal
in the recipe above, use
`git show 0d9635362a17:compiler/trial/translate.py > "$out/before.py"`
and run that translator on the extended sources. The zeroed array of
local cursor records in `headers` needs the same value semantics as an
array of imported records. The translator also recognizes Boolean
literals inside calls, exercised by `show_run` with both selectors.
Single GNU time observations with Python 3.14.7 on Linux x86-64 gave
0.19 s and 13,920 KiB peak RSS to the refusal, then 0.27 s and
14,204 KiB for the successful translation.

Both Python translations, native Linux x86-64 and Linux arm64 under
QEMU matched Ada on the headers and all earlier comparisons. The stream
trial rebuilt identical binaries per target. Neither native machine's
budget is established. Build Ada before the reference project in a new checkout.

## Expressions and bindings

The [binding parser](../../compiler/landin/parser/bindings.ldn) writes a
type slot and a value slot. Either can be absent. In `x: concept` the
type is named `concept`. A following `(` instead starts recovery for a
concept declaration missing `type =`. At module scope a signature after
`name:` can be a binding when the initializer is a name ending its line,
possibly qualified, and the next line does not start with `end`.
Other routine heads enter the [body parser](#routine-bodies-and-modules).

The [expression parser](../../compiler/landin/parser/expressions.ldn)
climbs the binary precedence levels. An encoded union starts above
bitwise OR so that `|` separates members. Parentheses restart the climb
at the lowest level. A leading minus can continue the previous line.
The resulting node retains the operator span. Calls and element indices
retain a leading opener the same way. A slice does not.

A [call](../../compiler/landin/parser/calls.ldn) keeps its callee and
arguments in ordinary slots. The first label causes earlier positional
arguments to acquire wrappers too. Each wrapper points to one right-hand
side. The [two projections](../../compiler/landin/syntax/arguments.ldn)
say which of the expression and type readings remain possible. A
recovery clause has a separate link on both forms of call. Its block
holds the fallback value or an empty slot for `else none`. The expression
batch includes empty named handlers and handlers with a final expression.
The module batch adds statements and the choice between a handler and
an enclosing arm.

The comparison uses the same 65,532 header as the declarations. It
compares public and mutable flags, shared types, binding values, link
attributes, argument ids, fills, both projections, operand directions,
recovery links and bodies, and continuation spans after releasing the
scanner storage. The short-workspace control retries a call with room
for its arguments after exhausting the slots at the callee.

| Batch | Files | Nodes | Reports | Bytes | SHA-256 of the Ada output |
|---|---:|---:|---:|---:|---|
| `expressions` | 219 | 1,482 | 74 | 77,416 | `84639e367cb503df983dbe5c9cb07ebb20ed2aa0f87bce349d7e2c3f2b92a35c` |
| `nest-127` | 11 | 2,319 | 0 | 124,480 | `9a09cb0362eeab75524c16c4547a05c5a06ec91f027d03cadf01ead58c6f0711` |
| `nest-128` | 11 | 2,337 | 0 | 125,489 | `207977a79a4828d30046bcfd8f561c4a781be47b519da86e942c5d59995db7a9` |
| `nest-129` | 11 | 2,343 | 10 | 136,516 | `2140a1e1ffd972560bbc926bb998b4699759f9ba9eeae2157dee737619cd189e` |

The nesting batches repeat each shape below, at and above 128. Ada
does not count the value in `ptr(value)` as another descent. The
parallel parser bounds conversion nesting separately at 256 and returns
`no_room` beyond that. A refused nested call can still have a known
closing parenthesis. Using that position on the way out fixed the
extents of all its enclosing calls. The damaged inputs here exercise
specific recoveries. Other mutations, including a scanner fault with
additional damage, can still give different reports or trees. The
[recovery comparison](#parsing-and-recovery) includes combined faults.

### Bootstrapping expressions

The comparison reproduced all five earlier digests before extending
the closure. At `b530e2cf8` the translator reads 30 files totalling
247,668 bytes, with no target conditional. Use
`git show 316bec4a45e0:compiler/trial/translate.py > "$out/before.py"`
in the recipe above to reproduce the refusal. In `argument_rhs`,
`c.argument = 1` updates a record declared in a later file. The
translator now collects record shapes throughout the module before
translating routine bodies. Nested labelled calls in `expression_limits`
also exhausted Python's recursion limit before reaching Landin's.
The generated program allows 4,096 Python frames. Single GNU time
observations with Python 3.14.7 on Linux x86-64 gave 0.16 s and
13,820 KiB peak RSS to the refusal, then 0.35 s and 14,108 KiB to
translate the closure.

Both translations, native Linux x86-64 and Linux arm64 under QEMU
matched Ada. The stream trial rebuilt identical binaries per target.
Neither native machine's budget is established. Before the extension
to routine bodies, the comparison at `c88e46aeb0c3` reproduced the
digests above.

## Routine bodies and modules

A [routine](../../compiler/landin/parser/routines.ldn) with a result
can hold a single expression directly in its body slot. In a
[block](../../compiler/landin/parser/blocks.ldn) the first slot is
the optional final value. Statements follow it in source order. The
parser looks for a value in any arm of an `if` or `match` when deciding
which slot gets a final control expression. The checker decides whether
the other arms agree. A match arm takes one item, which can itself be
a block. The [pattern parser](../../compiler/landin/parser/patterns.ldn)
shares the field list between destructuring and match payloads.

Inside an `if` arm, the `else` in `then f() else g()` divides the arms.
Parentheses around the call and its recovery, a named handler, or
`else none` can keep the clause with the call. The comparison checks
the span left on a call that gave up its `else` and the flag on a
recovery written in that context. It also checks assignment operators,
inclusive traversal bounds and the convention and mutability of match
bindings. These properties supplement the dump and ordered reports.

A bare `end` can precede a call to the enclosing routine. The same
routine name can also occur in another arm of a module-level `fixed if`.
Searching for `end name` before reading the body mistook both for
closers. A damaged named body can now rewind its unpublished slots,
nodes and reports and try again with a closing position. The depth
tests include a following declaration that must survive a refusal.

The five new batches use the 65,532 header. The files in `body-files`
are complete positive, negative and runtime fixture sources. The other
batches supply small modules and repeat eight shapes at each depth.

| Batch | Files | Nodes | Reports | Bytes | SHA-256 of the Ada output |
|---|---:|---:|---:|---:|---|
| `modules` | 70 | 774 | 32 | 41,570 | `17dd47e24cfb08e34566a4fb8bc640f4d432c900998c43604812216e1dc556fb` |
| `body-files` | 26 | 2,128 | 17 | 128,195 | `1a3693fe324291d87f69f34c8222169e7f640bbed1415a9686d3674d447f9328` |
| `body-127` | 8 | 2,703 | 1 | 147,599 | `4e53cb1494ced1a2b6f4175309513ff2189435fed85d48fb43e25cbac3395bab` |
| `body-128` | 8 | 2,721 | 3 | 150,612 | `f9c97462090123329d567b087c9548686b0b16a2a9678c22cbf2dc4a203c95f7` |
| `body-129` | 8 | 2,720 | 8 | 162,818 | `5163a6e93f97c2f4662faf519e9fea7d06a85e1dc7fe978e5be6ef097fb54414` |

### Bootstrapping module comparisons

At `37c85bf3f` the translator reads 36 files totalling 303,705 bytes.
The translator from `c88e46aeb0c3` generates Python successfully on
these sources but treats the local `returns` in `anonymous_value` as a
control statement. Its program exits 2 on `modules.in`. The updated
translator recognizes a whole keyword. To reproduce the difference
after the recipe above, run these commands from the repository root.

```sh
git show c88e46aeb0c3:compiler/trial/translate.py > "$out/before.py"
python3 -I -B "$out/before.py" compiler/landin/compare x86_64 > "$out/old.py"
python3 -I -B "$out/old.py" < "$out/pairs/modules.in"
```

Both Python translations, Linux x86-64 and Linux arm64 under QEMU
matched Ada. The stream trial rebuilt identical binaries per target.
The ordinary module frames allow 2,048 tokens per file.
No native machine budget has been established.

## Parsing and recovery

At `b3babe8a2a75` the comparison above passed. Sending whole fixture
files through its module frame one at a time found 1,991 matches,
41 differences and one refusal. The outgoing-area fixture exceeded
the token workspace. The other fixtures also exposed a valid match
subject that selects a field after a call. A call in that position
does not by itself start a new statement.

The [comparison driver](../../compiler/landin/compare.py) now sends
a wide frame with tag 65,531, a 16-bit file count and pairs of a
16-bit name length and name, then a 32-bit source length and source.
All integers are big-endian. Each batch holds up to 257 files and
524,288 bytes of names and sources. The largest fixture has 381,511
source bytes. The wide workspace allows 196,608 tokens and spacing
pieces per source and 196,608 syntax nodes per batch. Only the wide
frames use the larger test stack. The original nesting controls at
127, 128 and 129 still run with the normal stack. These are comparison
limits, independent of the shipping compiler. The trial translator
updates an incremented or decremented field of a local word record by
replacing the record, as for assignment. This keeps copies independent
when the parser appends its final report.

For each file the driver checks line starts and indentation, the cursor
after the prelude, the parser's reports in order, extra node properties
and the canonical syntax dump. A second list, marked `D`, holds the
records after combining lexical faults and parser reports and trying
repairs. Both lists compare the code, primary half-open byte span,
label count and label spans in order. The original tree stays intact.
The [repair search](../../compiler/landin/parser/repairs.ldn) checks a
candidate line in isolation and again in its enclosing routine. When
a new statement follows an unfinished operand, the routine decides
whether completing the previous line works. Earlier repairs are
retained for later trials. The search considers at most 40 tokens on
a line and 16 refused lines per routine.

For a restated line, `F` records compare the ordered alternatives,
applicability, trimmed edit spans and replacement bytes. Only a sole
alternative removing a duplicate other than a bracket can be exact.
All alternatives of a multiple choice are likely. For a movable
late import, `M` records compare the insertion point, removed span
and inserted bytes, including the line ending. The renderer can use
the retained reasons, wanted tokens and edit positions. R37.14 covers
messages, notes, other production-specific fixes and rendered text.

The 356 positive files and 1,644 negative files overlap the 1,694 files
named by the diagnostic matrix, which adds 33 more. The resulting
2,033 files have 86,165 nodes, 247 parser reports and 280 combined
records. Repairs changed eight primary locations. The line search
offered 35 edits on 27 reports, ten exact. Both Python translations
and both Linux binaries compare these files, 75 recovery probes and
28 further cases of damaged declarations and line breaks.
The probes include malformed bytes, adjacent shifts, incomplete
expressions, CRLF and lone CR, imports with comments and both search
limits. The two binaries also compare every remaining fixture source
and all 1,463 nonempty proper prefixes cut after whitespace runs,
ASCII identifiers, decimal runs or single remaining bytes in six
positive fixtures. At `d3de9b269`, 124 of those prefixes differed.
The parser now leaves a closer on the next line for the enclosing
block and reports open constructs after missing delimiters. A missing
operand at the end of the buffer stands before any trailing blanks.

A stray name before a conformance can put the next declaration's
`is` in view. The parser now keeps the incomplete type and leaves
the next declaration for the program loop. Another failure came from
the comparison itself. It tested a deliberately short workspace on
`extern(c[ F:`, assuming the colon guaranteed a routine signature.
The test now checks the convention and name first. The parser recovers
the damaged annotation at the name. A stray `end` used as an assignment
target no longer hides the following statements before a named closer.

A direct call statement and a written conversion can start with the
same name and parenthesised list. A second list, even on the next
line, makes the first part of the type in `g(1)(2)`. A destructuring
binding such as `(a, b) := pair()` instead begins a new statement.
An isolated `[2]` on the following line has its own error node.

Other malformed inputs can still differ in their recovered trees,
reports or repairs. A separate x86-64 check used the 75 recovery
probes and a sample of 150 negative fixtures smaller than 600 bytes
per seed, shuffled from sorted paths with Python's `random.Random`.
One or two deletions, insertions, swaps, replacements or truncations
per input produced 1,500 distinct buffers per seed. The first three
samples informed the fixes. Seed 1 went from 112 differences at
`d3de9b269` to 32 at `50a57ea00`. Seeds 2 and 3 had exposed three
refusals at `cc5d23bec`. All eight samples completed at `50a57ea00`,
with 32, 44, 40, 42, 39, 40, 33 and 53 differences for seeds 1
through 6, 11 and 12 respectively.

A separate check deleted one piece at a time using the prefix
splitting rule, drawing from 200 positive fixtures smaller than
500 bytes per seed. Seed 8 exposed the written conversion regression.
Of 1,500 distinct buffers per seed, 39, 44, 45 and 40 differed for
seeds 7 through 10 respectively. Both parsers reported errors on
every differing input in the twelve samples at `50a57ea00`.
The [frontend audit](#diagnostics-and-frontend-parity) repeats these samples.

Hashes cover each group's Ada output in batch order from the repository root.

| Group | Files | Source bytes | Output bytes | SHA-256 |
|---|---:|---:|---:|---|
| Recovery | 75 | 3,842 | 40,696 | `9f3d37538fece64f934e5d22995b1db8fdfeee4470ad3abc66bed674f224b101` |
| Damaged declarations and line breaks | 28 | 1,199 | 13,033 | `0ddf5023fc5e16097a7729f9e09db2fa3109528c66955e19b5febf2ed1712955` |
| Prefixes | 1,463 | 1,125,661 | 8,445,487 | `fefb1c34736cc6c0b31b613c07da3b41689c48385fa54599231459d0a4c8ed3d` |
| Positive, negative and diagnostic | 2,033 | 674,734 | 5,143,343 | `7052bf63e428b0cb2a4382a272dd18b87f843d192d8d6ace9f3cdb013e1d0c05` |
| Remaining fixtures | 1,760 | 12,173,619 | 105,122,130 | `95c82ce487916ea68428cd71f54f71bf1ef6de1c927cef132fe548c2768d7599` |

## Diagnostics and frontend parity

At `46742217a`, run the [comparison above](#repeat-from-the-repository-root).
The two-byte tag 65,530 requests the [catalogue](../../compiler/landin/diagnostics/catalogue.ldn).
The generator reads the Ada table. Both programs list known codes
from 1 through 9,999. Landin also probes zero as an unknown code.
The comparison covers all 162 rows, including retired codes, their
reporting constraints and rule text.
Run `python3 compiler/landin/vocabulary.py` after changing the Ada table.

The parser records which production reported an error. For example, a
missing arrow in a concept entry and one in a function signature have
the same code but different explanations. The [renderer](../../compiler/landin/diagnostics/report.ldn)
uses the retained source, tokens, faults, tree and committed edits.
It orders indices into the reports so the repair choices stay with
their original reports. Each wide frame now includes two length-prefixed
strings after each file's combined records. The first uses the normal
output limit and the second allows only 128 bytes, including any
truncation notice. This also exercises a second read of the same tables.
The trial translator now distinguishes `else` in a quoted message from
a fallback after a call.

Both Python translations and both Linux binaries compare the scanner's
2,560 snapshots and 742,177 positions, including token kinds, spans,
coordinates, spacing and interned spellings. The [table checks](#scanning-and-interning)
exercise growth and reuse. All four programs also agree with Ada on the
wide frames for the 2,033 required files, 75 recovery probes, 28 damaged
declarations and line breaks and 33 further audit inputs. The binaries
also agree on 1,463 prefixes and 1,760 remaining fixture files.

The [audit inputs](../../compiler/landin/compare.py) reuse one path with
a tab, an escape byte and Unicode text for different snapshots. They
include malformed bytes, adjacent and separated shift signs, upper-case
C names, long lines, missing loop bindings and incomplete annotations.
For `words[1:=]`, both parsers now offer to remove `:=`. After
`++foo(1,,2)` and a line containing only `keep` at EOF, neither reports a
third error at the end of the name. A call statement followed by `[2]`
on the same line leaves the suffix for an error statement. The dumps
also check the extent of a match arm before `[b]: keep(v)`, the block
around `g(1)` followed by `(2) else 3` and the next declaration after
an unfinished alternative. After a duplicate attribute in `link(keep, keep)`,
both parsers keep the following `ok: atom` as an atom declaration.

Review found that a struct ending in a bare `end` could consume the
first name of the next declaration and report a mismatched closer.
The parser now uses the same lookahead as a routine at its closing
`end`. The comparison checks `other := 1` on the same line, after a
newline and after a comment, as well as a conformance beginning with
`other is` and a genuinely mismatched closer.

A separate x86-64 run repeated the [twelve samples](#parsing-and-recovery)
at `2a52b386888d` and after these changes. The first two columns of
differences compare the same records and trees. The last also compares
both renderings. Each seed contributes 1,500 distinct inputs. A buffer
can recur across seeds.

| Sample | Before | After | Including text |
|---|---:|---:|---:|
| Mutations, seeds 1–6, 11 and 12 | 323 | 276 | 326 |
| Deletions, seeds 7–10 | 168 | 159 | 180 |

The 435 differences before rendering are a subset of the original 491.
In 71 further comparisons only the text differs. Both parsers emitted
errors in all 506 comparisons.

Five further samples from review used mutation seeds 101–103 and
deletion seeds 104–105. Seed 102 exposed the bare `end` problem.
After the fix, 7,499 of the 7,500 buffers produced both outputs.
They differed 215 times, always with errors on both sides. On the
remaining input, a late import after a damaged prelude, the Ada
reference failed a postcondition before rendering. The comparison now includes a quoted path
before a late import, both alone and between valid imports. It also
checks that a declaration sharing the damaged path’s line prevents a move.

A separate check varied nine call and assignment forms, three separators
and sixteen continuations before a following statement and routine. Of
431 distinct buffers, 67 differed before the changes and 31 afterwards.
All 31 differed before as well, and both parsers reported errors on each.
For example, after `g(1) else match x` followed by `keep()` and `end f`,
both report a missing payload name. Landin also reports an unclosed
routine.

[SR-4960](../register/SR-4960.md) records the remaining differences.
