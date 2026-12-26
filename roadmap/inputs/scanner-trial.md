# Feeding the Ada parser from Landin

The [bootstrap scanner](../../compiler/trial/front/parser.ldn) can supply
the production Ada parser for a subset of its inputs. Keep the Ada lexer
in the driver. Even a shift in the trial wrapper's own source exceeds the
subset, and the extra process and token file more than doubled the time
to parse the large valid input on this host.

## Repeat on Linux amd64

From the repository root in the pinned shell, build the debug compiler
and its library once. The last command adds GNU time for peak RSS.

```sh
./scripts/dev-build.sh
export TRIAL_OUTPUT=$(mktemp -d)
gprbuild -p -P compiler/trial/stage/stage.gpr
nix shell --inputs-from . nixpkgs#time -c python3 compiler/trial/stage/compare.py \
    "compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    "$TRIAL_OUTPUT/landin-tokens-trial"
```

The [comparison](../../compiler/trial/stage/compare.py) builds a native
module from the original scanner and a new main with the current compiler.
The Python bootstrap already ran the structural frontend. Its stream
compiler cannot build this native module. The experiment ends at syntax,
before resolution or code generation for the corpus.

## What crossed the boundary

The reference calls `Landin.Tokens.Lexer.Lex`. In its place the Landin
process reads stdin, calls `scan` and writes each token's tag, half-open
byte range and one-based byte coordinates to stdout. It uses
`core/text/locations` for line indexing and lookup. No new library
facility was needed. Each token costs 13 bytes including EOF and each
piece of spacing costs seven. The Ada child of `Landin.Tokens` validates
contiguous coverage and coordinates against the same source, maps words
and signs through the Ada spelling table, interns identifiers and builds
the private stream. Both paths call the same lexical reporter and parser.

Sending token spans alone changed a real error. In
`binding-missing-its-name-is-reported-on-its-line` the parser treated
the last word on line two as the name before `:=` on line three.
It reported L0102 at 2:18 instead of L0100 at 3:5. Splitting skipped
bytes into blanks, line ends and comments restored the original tree
and diagnostic. A replacement must retain spacing even for parsing.

The stream dies when the parse returns. The test dumps the tree and
renders the report, adds 256 snapshots and 256 names to the same tables,
then requires the old source identity, tree dump and diagnostic text to
survive unchanged. A future in-process boundary can borrow a snapshot
for scanning. The compilation must own the snapshot and intern table
through later tree and diagnostic use. The temporary file format makes
no compatibility promise.

## Paired results

The compiler and corpus came from b403f26eb3fc with only the item status
and pointers changed for the initial build. On Linux x86-64, EPYC 7302,
13 inputs agreed byte for byte over 82,937 tokens including EOF, 42,036
syntax nodes and seven diagnostics. The comparison covers token kinds,
spans, starts, names, decimal bases and digit spans, spacing kinds and
spans, the canonical syntax dump including child links, primary diagnostic
spans and rendered reports. Eight inputs parsed cleanly and five had
syntax errors.

| Inputs | Files | Source bytes | Diagnostics |
|---|---:|---:|---:|
| Trial frontend, probe and seed, byte index and runtime byte positions | 6 | 14,929 | 0 |
| Missing colon and missing binding name fixtures | 2 | 188 | 2 |
| Comment layout, mixed line endings with recovery, unfinished call | 3 | 118 | 4 |
| 2,500 functions and the same file with one digit replaced by `)` | 2 | 238,340 | 1 |

With the debug compiler already built, compiling and linking the Landin
scanner took 454 ms (median of five builds), peaked at 28,340 KiB RSS
and produced 11,936 bytes. The separately linked debug Ada probe including
both paths was 11,031,424 bytes. The figures exclude building GNAT, the
Ada library and the probe.

| 119,170-byte snapshot | Ada ms | Trial ms | Ada KiB RSS | Trial KiB RSS | Transfer bytes |
|---|---:|---:|---:|---:|---:|
| Valid | 105.12 | 254.65 | 15,136 | 15,812 | 730,013 |
| One-byte edit | 189.39 | 340.40 | 19,636 | 20,112 | 730,026 |

Times are medians of six alternating fresh-process runs from source
through diagnostic rendering, excluding dumps and table growth. They
measure full reparsing after an edit. A warm editor cache may behave
differently. RSS comes from a separate run, taking the larger peak of
the two sequential processes. This design adds one executable, one
launch per snapshot and a temporary file about 6.1 times the input size.
An in-process trial would need a native build and link step for the
scanner, a way to pass byte slices and return records into caller storage,
and explicit exhaustion reporting. It could drop the second source read,
temporary file and process launch. These measurements do not separate
their costs from spelling lookup and coordinate validation.

## Limits

The script also checks a counterexample. In `v = 4 >> 1` Ada sees one
shift and the scanner returns two greater-than signs. The subset covers
decimal integers and simple quoted text. Full literal rules, block
comments, compound operators and lexical fault records still need work.
The paired errors exercise parser recovery on lexically valid input.
The wrapper refuses more than 524,288 bytes or 32,768 lines with status
2 before emitting records. Both refusals are tested. Production use
would also need checked transport errors and a workspace sized for the
actual snapshot.
