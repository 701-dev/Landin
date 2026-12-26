# Feeding the Ada parser from Landin

The [bootstrap scanner](../../compiler/trial/front/parser.ldn) can supply
the production Ada parser for a subset of its inputs. Keep the Ada lexer
in the driver. Even a shift in the trial wrapper's own source exceeds the
subset. The largest avoidable cost in the first experiment came from
recomputing Ada spellings during import. Indexing them once per file
removed most of that overhead.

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
before resolution or code generation for the corpus. These are manual
checks. The gate neither builds the adapter nor runs the comparison.

## What crossed the boundary

The reference calls `Landin.Tokens.Lexer.Lex`. In its place the Landin
process reads stdin, calls `scan` and writes each token's tag, half-open
byte range and one-based byte coordinates to stdout. It uses
`core/text/locations` for line indexing and lookup. No new library
facility was needed for scanning. Like the bootstrap main, the wrapper
calls libc through `extern(c)` declarations for `getchar` and `putchar`.
It leaves read and write errors unchecked. A separate production process
would need checked buffered reads and writes through `core/io` with a
provider such as `hosted/system`, plus process launch, exit status and
temporary storage or pipes. An in-process scanner could instead borrow
the source bytes and fill caller-provided storage, reporting exhaustion.

Each token costs 13 bytes including EOF and each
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

The Ada token stream dies when the parse returns. The test dumps the tree and
renders the report, adds 256 snapshots and 256 names to the same tables,
then requires the old source identity, tree dump and diagnostic text to
survive unchanged. This tests Ada-side use after stream disposal. Adding
entries need not reallocate the tables. No sanitizer checked for stale
reads. The two processes share no memory, so a future in-process port
would still have to test the lifetime of borrowed slices across languages.
The compilation must keep snapshots and interned names alive through the
last tree and diagnostic use.

## Paired results

The compiler and corpus came from b403f26eb3fc with only the item status
and pointers changed for the initial build. On Linux x86-64, EPYC 7302,
13 inputs agreed byte for byte over 82,937 tokens including EOF, 42,036
syntax nodes and seven diagnostics. The comparison covers token kinds,
spans, starts, names, decimal bases and digit spans, spacing kinds and
spans, the canonical syntax dump including child links, primary diagnostic
spans and rendered reports. Eight inputs parsed cleanly and five had
syntax errors. The real-source sample comprises six selected valid files
totalling 14,929 bytes. The two negative fixtures and five generated
inputs are separate. We did not measure acceptance across the repository.

| Inputs | Files | Source bytes | Diagnostics |
|---|---:|---:|---:|
| Trial frontend, probe and seed, byte index and runtime byte positions | 6 | 14,929 | 0 |
| Missing colon and missing binding name fixtures | 2 | 188 | 2 |
| Comment layout, mixed line endings with recovery, unfinished call | 3 | 118 | 4 |
| 2,500 functions and the same file with one digit replaced by `)` | 2 | 238,340 | 1 |

With the debug compiler already built, compiling and linking the Landin
scanner took 452 ms (median of five builds), peaked at 28,112 KiB RSS
and produced 11,936 bytes. The separately linked debug Ada probe including
both paths was 11,219,752 bytes. The figures exclude building GNAT, the
Ada library and the probe.

| 119,170-byte snapshot | Ada ms | Trial ms | Ada KiB RSS | Trial KiB RSS | Transfer bytes |
|---|---:|---:|---:|---:|---:|
| Valid | 107.14 | 135.90 | 15,168 | 15,572 | 730,013 |
| One-byte edit | 185.11 | 219.53 | 19,696 | 19,784 | 730,026 |

### Where the time went

| Snapshot | Ada lex ms | Ada parse ms | Landin scanner ms | Record read ms | Ada import ms | Trial parse ms |
|---|---:|---:|---:|---:|---:|---:|
| Valid | 28.28 | 73.71 | 14.14 | 2.08 | 44.10 | 71.05 |
| One-byte edit | 26.01 | 154.22 | 14.05 | 2.08 | 46.18 | 152.64 |

The original importer searched the vocabulary for each word and sign,
repeatedly converting keyword names to their source spelling. With the
same timers at dd9614d06, import alone took 159.24 ms on valid input and
159.65 ms after the edit. The scanner process took 13.53 and 15.06 ms
respectively. Building a hash table once per import cut about 114 ms
while retaining the per-token coordinate check and the same record file.
The original slowdown therefore says little about the cost of running a
separate process.

Times are independent medians of six alternating fresh-process runs.
Python times the scanner from launch through exit, including reading stdin
and writing the records. The probe uses a monotonic clock around reading
the record file, constructing the stream (lex or import) and calling the
same Ada parser. Import includes validating coordinates, mapping spellings
and interning names. Total wall time includes startup, source loading,
reporting and teardown, so the component medians need not sum to it.
The timed runs omit dumps and table growth. They reparse the whole file
without an editor cache. RSS comes from a separate run, taking the larger
peak of the two sequential processes.

An in-process trial could avoid a launch, a second source read and a
temporary file about 6.1 times the input size. It would still need a native
build and link step and a way to construct the Ada stream. The scanner
timing includes useful work, so it cannot tell us how much time moving
in-process would save.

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
