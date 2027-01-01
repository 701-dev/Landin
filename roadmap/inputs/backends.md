# Comparing backend stages

Ada still builds every shipped command. The separate Landin reader
computes control flow, slot intervals and dominance. It can run the
[whole optimization pipeline](#optimization-pipeline-and-pass-reports)
through block layout or compare individual passes against Ada.
The [hosted C ABI planners](#hosted-c-abi-plans) compare argument and
result locations before instruction selection. The
[placement analysis](#hosted-placement-analysis) measures when slots and
values are live in the resulting block order. The
[x86-64](#hosted-x86-64-allocation-and-frames) and
[arm64](#hosted-arm64-allocation-and-frames) allocators assign registers
and frame homes and explain each choice. The
[hosted data writers](#hosted-symbols-static-data-and-relocations)
give routines and data their linker names and emit the static part of
the assembly. The [x86-64](#hosted-x86-64-routine-emission),
[arm64](#hosted-arm64-routine-emission) and
[RV64](#linux-rv64-programs) writers emit complete units for
comparison. The [firmware writer](#firmware-startup-and-placement)
emits startup code and linker scripts for Cortex-M, RV32 and
[Xtensa](#xtensa-and-esp-images). The [WebAssembly writer](#webassembly-modules)
builds freestanding, WASI and browser modules.
The production optimizer and emitters remain in Ada.

Use [the compiled readers](frontend.md#repeat-from-the-repository-root)
with `--native-only` for every `compare.py` mode, including `--debug-only`.
The historical four-reader runs below also checked two Python translations
and their mutation controls. The current module listener requires the
compiled readers.

## Comparison boundaries

At `769d4a92bb78`, counting lines including comments in tracked Ada
bodies and specifications gives the following boundaries. Paths are
under `compiler/ada/src` unless stated otherwise.

| Sources | Files | Lines |
|---|---:|---:|
| `checking/landin-ir-*`, excluding verifier and dump | 48 | 26,289 |
| `backend/` | 75 | 88,199 |
| `platform/` | 14 | 5,266 |
| `driver/` | 52 | 29,262 |
| `server/` | 19 | 5,747 |
| `compiler/ada/tests/src/` | 120 | 156,184 |

Control flow and liveness together occupy 517 lines of the first row.
They can be compared on the [verified units](semantics.md#verification-and-semantic-parity)
without depending on an instruction selector. In the backend row,
the x86-64 and arm64 families account for 18,488 and 12,024 lines.
RISC-V, Cortex-M and Xtensa account for 14,225, 12,923 and 9,945.
WebAssembly has 2,644. These counts group files by the family name
after `landin-backend-`. Shared code such as firmware startup, debug
information and the toolchain adapter is outside those family counts.

The [fixture launcher](../../compiler/tests/README.md#choosing-a-compiler)
covers external driver calls. Neither it nor a successful run of the
comparison reader replaces any of the 120 Ada test sources. In particular
the stage tests still own fake host effects, the IR suites construct
malformed units directly, and the native adapter tests exercise process
and filesystem failures. The [migration matrix](production-compiler.md#what-all-three-paths-must-preserve)
describes the evidence required before a switch.

## Slot intervals

In the pinned Linux x86-64 shell, run from the repository root.

```sh
out=$(mktemp -d)
export LANDIN_BUILD_MODE=release
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only --liveness-only "$refine" "$out/ada/reference" "$out/live"
python3 compiler/landin/compare.py --native-only --lowering-only "$refine" "$out/ada/reference" "$out/ir"
```

Tags 65,518 and 65,517 select Linux x86-64 and RV32 target facts.
The [reference](../../compiler/landin/reference.adb) runs Ada's
`Control_Flow.Make`, `Liveness.Loop_Depths` and `Liveness.Slot_Intervals`
after lowering. Each successful response gives the two successors
of every block, its depth and ordered predecessors, then the first
and last positions of each slot. Position zero denotes entry. The
[Landin analysis](../../compiler/landin/optimization/intervals.ldn)
uses one node per block, one interval per slot and one record per
block and slot that meet, including parameters at entry. It walks
backwards from reads that precede writes, charging one visit per
incoming edge against a shared budget of 32 times the sum of values,
blocks and one. If another edge would exceed that budget the slot
covers the entire routine.

At `63faad260` all four readers (both Python translations, Linux
x86-64 and Linux arm64 under QEMU) agreed with Ada on 319 groups at
both widths. Of 638 requests, 604 produced units and 34 produced the
expected refusals. The two targets gave different responses for 16
groups. The SHA-256 over Ada responses in driver order was
`a8b6edec102b96f22a653fa4d0674da05a7aa519151b714e9e36cc429f137270`.
Successful responses must repeat after storage exhaustion and exact
refill. The [translated controls](../../compiler/landin/liveness_cases.py)
also exercise three short workspaces, nested loops, two latches,
unreachable code and a self-loop. The 256-block chain gives 96 exact
intervals followed by 32 conservative ones.

## Bootstrap

The interval comparison imported 126 files (1,685,931 bytes) before the interval port
and 129 (1,697,894 bytes) after it, including the text library.
To reproduce the earlier translator's refusal of the array of records
with a Boolean field, use the new sources with the old translator.

```sh
git show 769d4a92bb78:compiler/trial/translate.py > "$out/before.py"
python3 -I -B "$out/before.py" compiler/landin/compare x86_64 > "$out/before-reader.py"
```

The translator now also replaces a field of an indexed record through
the backing view. The graph walk uses such writes while its working
stacks share the node array. The focused comparison at `86ab9fe48`
took 315 seconds with peak child RSS of 563 MiB on a shared Linux
host, including repeat translations and the two binary builds. The
[stream trial](../../compiler/trial/run.py) rebuilt identical binaries
for each architecture. Neither measurement establishes a native
bootstrap budget.

## Block layout

At `fd54d7c73894` the 48 files in the first row above still contained
26,289 lines. [Pipeline.Run_Passes](../../compiler/ada/src/checking/landin-ir-pipeline.adb)
calls eleven passes. These are counts of the corresponding Ada bodies
and specifications, grouped where the passes share an intermediate form.

| Packages | Lines |
|---|---:|
| Distinct scalars | 1,228 |
| Specialization and its policy | 1,009 |
| Inlining | 2,880 |
| Vector slots and scalar replacement | 1,961 |
| Simplification, bit casts and identities | 5,515 |
| If-conversion and hoisting | 3,310 |
| Loop and step vectors | 4,131 |
| In-place reads | 2,750 |
| Layout | 612 |
| Pipeline | 127 |
| Dominance, effects, origins, rewriting, scratch arrays and shape measurement | 2,249 |
| Control flow and liveness | 517 |

Layout runs last in the production pipeline. It can be compared first
because [Ada's standalone entry](../../compiler/ada/src/checking/landin-ir-layout.adb)
takes the same verified unit as the interval analysis. It needs no new
opcode or signature. Running it here does not change the order in which
the complete compiler must run the passes.

Using the shell and builds from [Slot intervals](#slot-intervals), run

```sh
python3 compiler/landin/compare.py --native-only --layout-only "$refine" "$out/ada/reference" "$out/layout"
```

The [reader](../../compiler/landin/compare/optimization.ldn) takes tags
65,516 and 65,515 for Linux x86-64 and RV32. It runs each of `none`,
`size` and `speed` twice, rebuilding in dirty storage and verifying
both input and output. The first run collects one decision per original
block, the second has no report buffer. Ada answers three separate
requests per accepted program. The original lowering is the control at
`none`. At `size` and `speed` the reference calls `Layout.Run` and
includes the qualified names used in build reports.

The [threading walk](../../compiler/landin/optimization/layout.ldn)
caches the end of each forwarding chain. A cycle ends at its first
repeated block. When both branch arms would reach the same block,
both keep their original destinations. Only a block containing a
single jump can become unreachable. Its removal discards no operand
or assembly descriptor. A retained operand and its user share a block,
so their value numbers decrease by the same amount.

[Placement](../../compiler/landin/optimization/loops.ldn) visits loop
heads in depth-first postorder. A predecessor inside the head's
depth-first subtree closes a loop. The backward walk from these
predecessors stops at the head. For a loop with a suitable step and
one exit from the test, the step and test follow the body. At hosted
`speed` a preheader can then move next to its predecessor across a
call. The block table changes order while the values keep theirs.

Each successful request leaves a `layout-CASE-WIDTH.json` report in
the output directory. Read it in symbol, item, original block and
objective order. A zero destination means the block disappeared.
The report gives threading and rotation decisions, the original and
retained block counts, the three-block minimum for loop placement
and whether a preheader moved. A generated item without a declaration
gets its item number. These reports belong to the comparison build.
The shipped driver's options are unchanged.

The [audit](../../compiler/landin/layout_cases.py) checks the block
permutation, both successor paths through forwarding blocks, operation
order and source origins. It compares each IR projection byte for byte
with Ada and compares all reports across the four readers. The scalar
cases also execute one copy of each identical projection against
machine code from Ada's complete pipeline at the same objective.
Linux trap locations are checked against the source. RV32 code runs
under QEMU. The [translated controls](../../compiler/landin/layout_cases.py)
exercise a forwarding cycle, coincident branch destinations, four
short buffers and a preheader separated by each call effect and by a
non-call. The preheader examples use synthetic graphs because the
isolated pass sees no hoisted computations from earlier passes.

At `2fe3fb082` the four readers agreed with Ada on 366 groups at two
widths, with 698 units, 34 refusals and 41 differences between widths.
Across the three objectives the reports covered 140,616 original
blocks. Threading changed 14,420 terminators and removed 11,184 blocks.
Placement rotated 376 loops. Of 282 executions, 219 returned and 63
trapped as expected. The SHA-256 over reader responses in request order
was `e64268d7ea20f70e0ddd666148c08aa4e0eea517d8bd016cd6a3569a1df83d15`.
The comparison took 407 seconds with peak child RSS of 564 MiB on a
shared Linux host. The interval digest remained unchanged. This measures
the comparison including translation and builds. Production timing,
size and scaling baselines remain with the
[migration matrix](production-compiler.md#what-all-three-paths-must-preserve).

The original interval run repeated at `fd54d7c73894` with the same
digest and 129 imported files (1,697,894 bytes). The layout reader
imports 131 files (1,715,097 bytes). Its graph, permutation, saved
blocks and decisions overran the semantic probe's 32 MiB stack on
the first Linux x86-64 case. The layout probe reserves 48 MiB.
The old translator stops at the conditional break in `resolve`.
To reproduce it, run

```sh
git show fd54d7c73894:compiler/trial/translate.py > "$out/before-layout.py"
python3 -I -B "$out/before-layout.py" compiler/landin/compare x86_64 > "$out/old-reader.py"
```

## Distinct scalar transport

Use the [same builds](#slot-intervals) to run the first pass by itself.

```sh
python3 compiler/landin/compare.py --native-only --transport-only "$refine" "$out/ada/reference" "$out/transport"
```

The [reader](../../compiler/landin/compare/optimization.ldn) takes tags
65,512 and 65,511. Each target starts with one verified unit. The
[pass](../../compiler/landin/optimization/transport.ldn) reads that
unit while writing new runs in separate storage, so even a recursive
call sees its original signature. Checker descriptors stay nominal.
A type-indexed table gives the IR carrier. An external Landin signature
or erased receiver bars a type across the unit. C calls keep their own
convention. Only a single infallible result can lose its destination.
When a call uses a generic callback, its checked prototype must be read
with the caller's instance substitutions in effect.

Each original home records its new carrier. If only field-one access
remains, the [cleanup](../../compiler/landin/optimization/homes.ldn)
uses the scalar alone and records it as the original slot's first piece.
Taking the address can keep both slots live. At `speed` a whole copy
from memory stays available to the later in-place pass unless the
address is known to name a frame slot. A source alias bars removal
even if no instruction reads the slot.

The Ada reader runs the pass on fresh input for `none`, `size` and
`speed`. The [comparison](../../compiler/landin/transport_cases.py)
checks the verified IR including ordered parameter slot ids, result
slots, first pieces, call operands and origins. It checks each objective
with and without notes. The JSON files identify the original slot by
its one-based position across the unit, with the carrier and piece
or a reason for keeping the old convention. The comparison reserves
64 MiB of stack for the two units and scratch. The integer and Boolean
witnesses execute the agreed projection and compare it with code
from the full Ada pipeline on Linux x86-64 and RV32 under QEMU.

The [rewriter](../../compiler/landin/optimization/rewriting.ldn)
uses one node per block and one mapping per original or inserted
value in the largest item. To insert instructions, leave extra room
for all additions and their operands at the ends of the two arrays.
The rewriter opens that much space at the front before compaction.
The translated controls check short buffers, invalid plans, unreachable
assembly runs and a chain of additions feeding an existing return.

At `7d1f736ef`, all four readers agreed with Ada on 325 groups at two
widths, with 616 verified units and 34 refusals. Across three objectives
234 parameters or results moved, 216 reduced to one piece and 18 kept
an addressable home. The speed projection differed from size for 20
units. The 12 evaluated returns agreed with machine code. The SHA-256
over responses in request order was
`9928ca5a00716de56545d3f4be0d23d1007a47045e5b73376655218feaa8e36a`.

## Specialization

Build `refine` and the Ada reference as in [Slot intervals](#slot-intervals).
Then run

```sh
python3 compiler/landin/compare.py --native-only --specialization-only "$refine" "$out/ada/reference" "$out/special"
```

The driver reserves 64 MiB of stack for the specialization reader.
The larger instruction and slot tables also brought the interval
reader to the limit of its 32 MiB stack on Linux x86-64. The interval
reader now uses 48 MiB, like layout. The driver restores the original
limits for the parser depth checks.

The [comparison](../../compiler/landin/specialization_cases.py) starts
from fresh, verified lowering for every request. Tags 65,506 through
65,489 pair Linux x86-64 and RV32 for each combination of `none`, `size`
and `speed` with `off`, `auto` and `all`. Every lowering case runs at
`speed` with `auto`. The evidence and cost witnesses run all nine ways.

Before the pass, row 6 gives the six effect bits and weight for each
opcode. Row 7 gives the reached count, path compression work, immediate
dominators, preorder intervals and inverse order. Row 8 identifies a
hidden binding by item, parameter and table, with the size and alignment
of the represented type in target bytes. [Measurement](../../compiler/landin/optimization/measurement.ldn)
uses the checked target layout when available and computes unplaced
record and array extents with unsigned 64-bit arithmetic.

After the pass, row 10 identifies the item, template and checker instance.
The two checkers number their private instances independently, so each
reader resolves the handle back to its item. The rest of the row gives
the action, reason, capped calls and depth, represented bytes, benefit,
growth, direct calls made and whether the evidence ABI and indirect
fallback remain. The verified IR follows, including parameter slot numbers,
operands and source origins. Both Python translations and both Linux
binaries (arm64 under QEMU) must match Ada byte for byte.

The [proof](../../compiler/landin/optimization/evidence.ldn) starts from
unexposed instances. A forwarded load makes the callee depend on the
caller. A failed proof propagates along those edges, including around
a cycle. An erased table cannot prove a static target. Costing counts
eligible instances of each template before deciding any of them.
The [rewrite](../../compiler/landin/optimization/drop_tables.ldn)
keeps the original frame slot numbers when a table leaves a signature.
An empty decision slice disables reporting. A short workspace leaves
the unit untouched. Discard the work buffer on `invalid_rewrite`.

The recursive witness calls itself through a fallible branch. A separate
control forwards its table around the cycle. Another witness saves a
callee across a `try` in an argument. Five nested loops and 33 calls
exercise all three score caps. The record in that test contains a
variant and occupies 172 bytes on RV32 and 184 on Linux x86-64.
The score stops at 1,296 while the enabled rewrite handles all 33 calls.

The source comparison covers six decision reasons. To exercise
unknown evidence and address exposure, the translated controls change
the incoming table and the exposure flag in separate trials. Ada does
not see those mutations. Row 8 compares extents with Ada. The record
and variant offset controls use expected byte positions.

A further control runs specialization on verified output from distinct
scalar transport. The generic has only a type parameter. When the last
table leaves the signature, the retired destination still occupies
the first frame slot. The verifier must allow the table slot that
follows it to be omitted.

At `19b320469`, all four readers matched Ada on 325 groups.
The 13 groups in the full matrix brought the total to 858 requests.
Of these, 824 produced verified units and 34 produced the expected
refusals. At each width the comparison covered 25,672 reached blocks,
167 binding extents and 315 decisions. The pass made 345 calls direct,
changed 91 signatures and left indirect calls in 103 instances per width.
The SHA-256 over Ada responses in request order was
`5c152020fba609719ef1a7aa22918c9a20c4465f27ac27e0a1f89ac7127e5b3c`.

## Inlining

Build `refine` and the Ada reference as in [Slot intervals](#slot-intervals), then run

```sh
python3 compiler/landin/compare.py --native-only --inlining-only "$refine" "$out/ada/reference" "$out/inline"
```

The [comparison](../../compiler/landin/inlining_cases.py) starts each
request with fresh lowering and verifies the unit before and after the
pass. Tags 65,488 through 65,483 pair Linux x86-64 and RV32 for each of
`none`, `size` and `speed`. Every lowering input runs at speed. Forty-eight
additional groups run all three ways. RV32 keeps every call. On Linux,
size and speed both redirect calls through simple forwarding routines.
Only speed copies bodies.

Row 10 gives the caller, callee, decision reason, weight, loop depth,
enclosing callee and call location. Row 11 records the inline site,
its parent and the scope at the call. Row 12 describes a source alias,
including its original alias or parameter, storage path and location.
Rows 13 and 14 map slots and blocks to sites. Each copied slot names its
original slot. The verified IR projection follows, including live parameter
numbers, operands, branch destinations and source spans.

The [planner](../../compiler/landin/optimization/planning.ldn) prefers
calls deeper in loops, then lighter bodies, then earlier calls. A body
of weight 64 fits and one of weight 65 stays a call. The budget for each caller
is the larger of 512 and its starting weight, shared across at most
three rounds.
A test with 100 straight-line calls followed by one in a loop copies 44,
including the last, and keeps 57. Copying an expanded callee imports its
existing inline sites under the new site.

The [rewrite](../../compiler/landin/optimization/cloning.ldn) preserves
the callee's frame and redirects reads to the caller's storage when the
argument stays unchanged. A copied generic slot uses its original type
bindings. A routine with several named results stays a call because
the result bundle has no nominal type. An `escaping into` parameter
can retain an argument, so the copy must respect that escape.
The comparison starts from fresh lowering. Ada also refuses to copy
a routine after an in-place parameter transformation has paired an
address parameter with a local fallback slot (`Home`). The Landin
reader has no such transformation or field. A scalar piece alone
does not prevent copying.

A sealed failure status and the ordinary atom bound by a recovery arm
occupy different slots. Two atom sets can have the same members and
still need separate storage. The [checker](../../compiler/landin/checking/discovery.ldn)
keeps each call's deduction until the error sets and call targets
have settled. It then traces the storage identity of shared atom
parameters and results through the resolved calls.

The checker first visits inferred locals in ordinary routines in
declaration order. When a generic call is ready, it visits the arguments
needed for deduction and enters the selected body before walking the
arguments' recovery arms. A block's final expression occupies its first
syntax slot. Lowering uses the order in which the checker first reached
these specializations to assign routine numbers.

An unresolved `try` call can keep the caller's inferred error set open.
The checker follows those edges and revisits the bodies as sets become
available. An independent call inside a recovery can proceed while
the error binding waits. A loop whose bound needs that binding has to
wait as a whole. The comparison checks which caller, site and slot
supply an argument read in place. It varies the order of recovery arms,
the number of rounds needed to settle a set and the position of a
competing call in an argument, a generic body or a local initializer.

The comparison asks when a call needs the providers for an `any`
value. Inferring an ordinary local checks its initializer, including
an `any` argument. A binding declared with an interface type, even
through an alias, needs its providers during discovery. So does
a constraint on a generic call.

For the remaining contextual arguments, the checker visits known
instances first, then ordinary bodies, then any instances those
checks introduced. One case places an inferred local in a generic
body and a second construction in its caller. The comparison checks
the evidence table in the initializer, its copy and the caller.

A test uses a type with two conformances. Requesting one must leave
a dynamic call through the other unanswered when no value of that
interface exists. Another test uses both and checks the order of the
evidence tables. The static constraint gets the first table even
though the contextual argument appears earlier in the source. This
case runs with and without atom sets. When two implementations of
one interface compete, the comparison also checks which table
witnesses the shape of the dynamic call. If the checked witness has
no table because its implementation went unused, lowering takes the
first available table in discovery order.

A fresh assembly output can be reloaded after a copy. The cleanup
stress case grows past 65,536 instructions. The driver
allows 96 MiB of stack for the two units and scratch during this comparison.
Discard both units on workspace exhaustion or an invalid rewrite.

The trap witness compares the checked byte addition and its span in the
original and both copies. Following the projected instructions in `main`
gives 250 at the first site and an overflow at the second, where the sum
would be 450. This checks IR. The separate runtime fixture executes code
from the Ada compiler.

Nine decision reasons occur in the source comparison. For the remaining
reason, a translated control moves an address definition ahead of an
intervening call and verifies the input. The call must stay in place
because the address cannot cross a copy. Both translations also exercise
short workspaces and corrupt site, slot, block and alias origins. Ada
does not see those mutations.

At `858644a19`, both Python translations, the Linux x86-64 binary
and the Linux arm64 binary under QEMU matched Ada byte for byte
on 926 requests in 367 groups. The reference returned 889 verified
units and 37 expected refusals. It reported 5,567 decisions to copy
and 507 to keep a call. Eight existing sites came along with their
enclosing bodies, giving 5,575 sites in all, 207 of them nested.
The comparison covers 15,176 copied slots, 7,999 copied blocks and
4,917 inline aliases. The SHA-256 over Ada responses in request
order was
`4ce3c36216f2589b98cab3805f04bf4d73b5c7dd4d00d0398ff8be7491345a35`.

A separate Linux x86-64 survey compared 750 single-file runtime
and positive fixtures and 15 probes at each objective. It found
eight differences at speed involving anonymous results, retention
and recovered atoms. All eight inputs now run in the comparison above.
After the fixes, 728 of 765 requests matched per objective. Three
gave different verified IR even with plain lowering on the starting
tree. The Ada reference did not finish seven requests. The Landin
reader exited with status 2 on 23, rejected three inputs Ada accepted
and gave a different refusal on one probe. SR-5170 records the
lowering differences and reader limits outside the comparison.

## Vector slots and scalar replacement

Run the [slot comparison](../../compiler/landin/slot_cases.py) with
the reference built above and a fresh output directory.

```sh
python3 compiler/landin/compare.py --native-only --slots-only "$refine" "$out/ada/reference" "$out/slots"
```

[The reader](../../compiler/landin/compare/homes.ldn) starts from verified
lowering. Tags 65482 through 65471 come in pairs, even for Linux x86-64
and odd for RV32. In descending order the pairs select `none`, `size`,
`speed`, speed with the full debugger's `Keep_Locals` setting, the
indexed-read revisit alone, and speed after inlining. Each pass has its
output verified before the next pass reads it. Rows 15 and 16 give the
vector mark and first piece of each slot before and after the requested
slot passes. The comparison includes parameter homes, source aliases,
inline origins, lane indices and indirect address slots.

[Vector marks](../../compiler/landin/optimization/vector_slots.ldn)
spread across copies and back through broadcasts from another array's
lane. The comparison checks both directions of an indirect copy and
the individual lane numbers in a four-element literal and its updates.
A variable index keeps its check. In the addressed literal fixture a
call or pointer can observe an earlier store, so both sequences keep
all four updates. RV32 starts and finishes without vector marks.

[Scalar replacement](../../compiler/landin/optimization/scalar_replacement.ldn)
gives a split local one consecutive scalar slot per part. Its declaration
still names the old slot. A copied parameter that reads the local in
place can use the same pieces, while pieces of a copied local carry the
copy's site. An erased pair's second piece can supply its parent table.
At size a declared variable keeps its home. At speed a parameter can
supply just the parts read on a cycle, copied once on entry.

Only hosted speed without `Keep_Locals` promotes a loop's result or
[caches fields of an inout record](../../compiler/landin/optimization/reference_slots.ldn).
The result keeps its ABI slot and receives its fields at every leave.
An inout field is first read on entry to the block that needs it.
Fields first read in the same block share a flag. If the block writes
one of them, that flag also guards the store at each exit. A loop
that runs zero times need never touch the record. The comparison
checks two exits, separate first visits, a possible trap, an unknown
write, a second record, a call and a write before the first read.
For a byte-packed C record, the cache would lose the field address
that tells the backend the access may be unaligned. The `packed-read`
and `packed-write` cases check that the indirect accesses survive.

The probe uses the inlining reader's 96 MiB stack allowance. The passes
alternate between two units with separate slot, instruction, operand,
block and item runs and separate cursors. They share unchanged pools
including paths and assembly operands. Scratch includes four part
records per slot. Both translations check short scratch, corrupt piece
and alias metadata and change a verified variable index into 0, 3, 4
and 100 for the indexed-read revisit. Only the first two become lane
extractions. These mutations run in the translations alone.

At `d85336e64`, both Python translations, the Linux x86-64 binary
and the Linux arm64 binary under QEMU matched Ada byte for byte
on 938 requests in 344 groups. The 319 lowering groups ran at speed.
The other 25 groups ran under all six settings. RV32 gave 449 verified
units and 20 expected refusals, Linux x86-64 455 and 14. Across both
targets the passes added 2,387 slots and split 1,155 homes. On Linux
x86-64 the vector mark spread to 12 slots and the output contained
52 lane extractions and 42 insertions. The SHA-256 over Ada responses
in request order was
`df4281e205c47e1512c6f7d8047ce0bcd7552e9074da209d6dd4fc6e4bd16e32`.

## Bit casts and identities

At `faf4609ed36e` the three Ada packages still occupied 5,515 lines
including specifications. [Simplification](../../compiler/ada/src/checking/landin-ir-simplification.adb)
accounted for 4,807. Its proof walk and supporting state occupied lines
2,440 through 4,618 of the body, between local store removal and the
final demand for live instructions. The two packages called after the
last compaction accounted for 325 and 383 lines. Each takes a verified
unit and needs no scratch retained from the proof walk.

Run the [comparison](../../compiler/landin/bit_cases.py) with the
[builds above](#slot-intervals) and a fresh output directory.

```sh
python3 compiler/landin/compare.py --native-only --bits-only "$refine" "$out/ada/reference" "$out/bits"
```

[The reader](../../compiler/landin/compare/bits.ldn) and the
[test-only Ada child](../../compiler/landin/landin-ir-compare_bits.adb)
use tags 65470 through 65457 in pairs, even for Linux x86-64 and odd for
RV32. The first three pairs run the passes on lowered IR at `none`,
`size` and `speed`. The next three use those same objectives on
synthetic inputs. The last prepares the inputs after the speed
inliner runs, then runs the two passes at speed. Both readers
verify the input and the result of each enabled pass. They compare
the instruction runs with their operands, checks and source spans,
along with the slots, blocks, aliases and inline sites.

Lowering saves the left operand of a binary expression before computing
the right one. This can hide even a pair of ANDs from the matcher. The
straight-line probes bypass these spills and the saved pointer binding,
mark word conversions unchecked and use constant left shifts to stand
for rotations. In the inlined caller the probe keeps the argument
stores and bypasses only spills within a block. It checks that the
new AND in the copied block shares the result's source span and
belongs to the inline site. The readers verify the constructed IR
before either pass runs. The comparison evaluates the same inputs at all three
objectives, using the disabled run as the reference for result bits and
overflow sites. This tests the final passes in isolation. It does not
test the earlier simplifier's forwarding or selection of rotations.

[Bit casts](../../compiler/landin/optimization/bit_casts.ldn) replace
one indirect read with a load and a cast at the read's source span.
On Linux x86-64 the address proof follows up to four unchecked word
conversions. A fifth conversion, a second read, a call or a write to
the addressed slot leaves the indirect load in place. RV32 keeps it
even for one read.

[Ada lowering](../../compiler/ada/src/stages/landin-stages-lowering.adb)
constructs a raw pointer by converting to `usize` and checking the
full nonzero range. The [Ada verifier](../../compiler/ada/src/checking/landin-ir-verifier.adb)
checks those bounds when the conversion introduces a new pointee.
The Landin verifier allows a narrower range there. Both translations
change the upper bound to 17 and check that the reader preserves the
potential trap. This mutation is outside the Ada comparison.

[Identities](../../compiler/landin/optimization/identities.ldn) factor
ANDs with a common input, replace a complemented choice and combine
rotations. The comparison checks reversed operands, a call between
loads, two insertions in one routine and insertions in successive
routines. The two passes reuse the same scratch after compaction.
The translator can now initialize a table of insertions, each containing
a complete instruction. Both translations exercise short scratch and
retry on fresh input. They also check two rotations that share one
count instruction. The rewrite tests whether the count is still in
use after it has moved the second rotation to the result.

At `70fe881ec635`, both Python translations, the Linux x86-64 binary
and the Linux arm64 binary under QEMU matched Ada byte for byte
on 814 requests in 348 groups. They gave 780 verified units and 34
expected refusals. The single-block evaluator recorded 16,212 returns
and 546 traps across all three objectives. The SHA-256 over Ada
responses in request order was
`68c5c4bba046683f7b5dc77bd1a495877dd9f57b6b4d3b58b4437b7afe832768`.

## Local simplification and value numbering

Run the [local comparison](../../compiler/landin/local_cases.py) with
the [builds above](#slot-intervals) and a fresh output directory.

```sh
python3 compiler/landin/compare.py --native-only --local-only "$refine" "$out/ada/reference" "$out/local"
```

[The reader](../../compiler/landin/compare/local.ldn) uses tags 65456
through 65447 in pairs for Linux x86-64 and RV32. It runs the slot
passes first. The five pairs select no optimization, size, speed,
speed with retained homes and speed after inlining. The
[Ada comparison driver](../../compiler/landin/local_reference.py)
builds a private copy of the current simplifier in the output
directory. It records each routine just before the proof walk and
returns after the first compaction. Production compilation still
uses the unmodified Ada package.

For each optimized routine, the readers compare the argument a
return implies and whether an indexed read needs another visit.
They compare each slot's eligibility, watch flag and store count,
then each instruction's alias, value class, proof and keep flags,
opcode and operands. This includes instructions on edges lost when
a branch folds. The comparison drivers compact at this point for testing.
Both readers verify the packed unit and compare it with its source
spans, inline sites and debugger homes. The [local pass](../../compiler/landin/optimization/local.ldn)
leaves the original instruction numbers available for proofs and
final demand.

The probes distinguish a single dominating initializer from stores
on both arms of a join. An intervening call blocks forwarding through
an address. Overwriting a local leaves its checked addition and
division at their original trap sites. The rotation and high product
probes check target width and operand order, including a product
with one wrong factor. Both translations exhaust each of twelve
scratch slices and retry from fresh input. They also reject a null
code address, a different parent table and a factory used in place
of the function it returned.

When inlining copies a local initialized from a nonzero module
constant, Ada retains the truth flag of the folded instruction.
Two multiplies then share a result if the second reads the same
module constant. Both survive if it uses an equal literal instead.
The comparison covers default target features. It leaves RISC-V
rotations with optional bit manipulation extensions untested.

At `44938c741016` both Python translations, the Linux x86-64 binary
and the Linux arm64 binary under QEMU matched Ada byte for byte
on 1,020 requests, with 986 verified units and 34 expected refusals.
Of 211,123 instruction decisions, 16,482 redirected a value and
37,269 cleared its keep flag. The two counts overlap. The SHA-256
over the Ada responses in request order was
`8439d0c573d22cacd05d15b0ef85faa2f0b234baa44f608b298aabd66adda7bd`.

## Check proofs and demand

Use the [slot comparison builds](#slot-intervals) and a fresh output
directory.

```sh
python3 compiler/landin/compare.py --native-only --proof-only "$refine" "$out/ada/reference" "$out/proofs"
```

[The simplifier](../../compiler/landin/optimization/simplification.ldn)
takes a verified unit after vector slot selection. Scalar replacement
and local rewrites run first. A folded branch may have removed an edge,
so the [proof walk](../../compiler/landin/optimization/proofs.ldn)
rebuilds the dominator tree. It groups stores by slot and records where
their effects can reach a descendant. A comparison can bound a slot
throughout a subtree only if those stores leave the fact intact.

A proof that depends on a loop counter waits until the walk confirms
that its step cannot wrap. Two probes use the same conditional increment
inside a counted loop. Adding 64 earlier loops exhausts the search for
a second counter that bounds the first. The increment then keeps its
check. An unchecked subtraction from a slice length gives no evidence
that the result indexes the slice. A waived array access likewise gives
no evidence for the next access.

[Demand](../../compiler/landin/optimization/demand.ldn) starts from
observable instructions, including possible traps. A needed load keeps
the remaining writers of its temporary slot. After compaction, a
constant index into a vector slot can become a lane read. Only routines
that requested this revisit run through the local rewrites, proofs and
demand again. A folded nonzero module constant keeps its truth flag
through both rounds, so it remains distinct from an equal literal during
value numbering. Bit casts and identities run last.

[The comparison](../../compiler/landin/proof_cases.py) uses tags 65446
through 65437 for the same five profile pairs as the local comparison.
It records the slot and value decisions after demand in each round,
including the unchecked and shift width flags. It compares the final
verified unit with its source spans, inline sites and debugger homes.
The [execution probes](../../compiler/landin/proof_behavior.py) check
that discarding a widened sum leaves a call's increment visible and
that an unused overflowing addition still traps at its source expression.

A generic routine reads the first element of a slice and adds one to
its length. The addition can overflow for a slice of bytes. For a slice
of eight-byte integers, the address space bounds the length tightly
enough to remove that check. The comparison checks both instances
and, on x86-64, both inlined copies. Both translations also exhaust
each of the five proof work arrays and verify a fresh run without
observations. The verifier rejects a shift width proof on a non-shift.

At `abc64527c135` the two Python translations, the Linux x86-64 binary
and the Linux arm64 binary under QEMU matched Ada byte for byte on
1,226 requests with default target features. The comparison counted
222,763 instruction decisions, 53,377 cleared keep flags and seven
routine revisits. The two execution probes returned ten times and
trapped ten times at the expected expression. The SHA-256 over the
Ada responses in request order was
`329f96b2a2a8a608878327cebc4fa04bf1f10dab6f86a7a96a2b24c5c521ef06`.

## Conditional selection and loop invariants

Use the [slot comparison builds](#slot-intervals) and a fresh output
directory.

```sh
python3 compiler/landin/compare.py --native-only --motion-only "$refine" "$out/ada/reference" "$out/motion"
```

[The comparison](../../compiler/landin/motion_cases.py) uses tags
65436 through 65427 for the five profile pairs of the simplifier.
Both readers start with simplified, verified IR. They verify and print
the unit after conditional selection, again after hoisting, and once
more after layout. The last step isolates the placement of the new
computations by going straight to layout. Each snapshot includes the
operands, effect masks, unchecked and shift width flags, source spans,
inline sites and debugger homes.

[Conditional selection](../../compiler/landin/optimization/selection.ldn)
leaves a checked sum or integer division in its guarded arm. For a
one-sided increment it chooses between one and zero before the checked
addition. The comparison checks the operands of that addition and
keeps the branch when the other arm overwrites the same slot. It also
checks a condition that depends on the selected slot, the six-operation
limit, a call and a pointer write.

[Hoisting](../../compiler/landin/optimization/hoisting.ldn) fills the
unique outside predecessor that jumps to the loop head. The pass
processes inner loops first and includes their writes and calls when
deciding what may move in an outer loop. A wrapping multiply moves
when its operands are invariant and a register is free. Replacing the
constant loop bound with a parameter uses the last of the four integer
registers budgeted on x86-64. The multiply then stays in the loop.
A checked multiply stays even with room, since a loop can run zero times.

One nested loop forms four element addresses before motion. After
inlining, the inner loop can reuse the outer index's address and share
a second address across straight-line blocks. Only two address
computations remain. A fresh slot for a value from the inlined body
retains its inline site without claiming an original slot in the callee.
Another probe makes a jump cross a call on an early return path. At
hosted speed the loop preheader holding a float constant moves next to
the jumping block, ahead of the call.

At `cc57ec77c5c3`, both Python translations, the Linux x86-64 binary
and the Linux arm64 binary under QEMU matched Ada byte for byte on
338 requests. The programs target Linux x86-64 and RV32 with default
features. The first snapshots contained 42 choices. Hoisting changed
21 units and layout changed 222. Both translations rejected each of
12 short scratch arrays and two invalid inline slot origins. The SHA-256
over the Ada responses in request order was
`ce3e9e3ea56ef344853df64853354fefa72ab1529eb39832f3b5330489ce7528`.

## Loop and step vectorization

Build both readers as in [Slot intervals](#slot-intervals) and choose a
fresh directory for the results.

```sh
python3 compiler/landin/compare.py --native-only --vectors-only "$refine" "$out/ada/reference" "$out/vectors"
```

[The comparison](../../compiler/landin/vector_cases.py) takes snapshots
after hoisting, after loop vectorization and after step vectorization.
Each reader verifies each unit before printing its instructions,
operands, effects, source locations and debugger homes. A change between
consecutive snapshots identifies the pass that rewrote the routine.
Tags 65426 through 65417 select x86-64-v1 through v4, v3-crypto,
Armv8-A, RV32IMC and three further x86-64-v3 profiles with optimization
off, size optimization or inlining before speed optimization. The level
override applies to the two vector passes. Earlier stages use the
target's default level. Fixed-array probes at that level check that
Armv8-A accepts a 16-byte vector of byte products and keeps an
eight-element array of 32-bit floats out of a single register.

[Loop vectorization](../../compiler/landin/optimization/loop_vectors.ldn)
makes a guarded copy of a counted loop. The probes distinguish the
directions of a one-element overlap. A load that would read a previous
lane's store keeps the loop scalar. A load ahead of the store can run on
lanes. A search always uses 16 bytes, even at levels with 32-byte
registers. If a lane matches, the scalar loop resumes at the start of
that vector to find the first match. A 64-bit equality test and a
32-bit lane multiply need SSE4.1 on x86-64. Only arm64 takes the
byte multiply.

[Step vectorization](../../compiler/landin/optimization/step_vectors.ldn)
can pack independent divisions even when a running sum keeps the whole
loop scalar. It tries groups in program order and drops a group if its
dependencies would form a cycle. One probe divides the running result
itself and stays scalar. Another has 223 instructions per step before
packing. Two copies fit the 512-instruction budget at x86-64-v2, while
four exceed it at v3. Arm64 keeps the divisions scalar at speed.

[A small interpreter](../../compiler/landin/vector_execution.py) runs
the common IR projection before and after the passes on selected inputs.
It compares the return value, memory and trap site, and counts executed
lane operations to distinguish the vector path from scalar fallback.
The cases include empty and short slices, whole vectors and tails,
element-aligned addresses offset from a vector boundary, overlapping
slices, a short source that traps after earlier writes, and checked
addition that overflows inside a group or in the tail. Each vector
transfer must use the exact byte address reached from the slice base.
This detects rounding an address to a register boundary. It does not
test the alignment requirements of emitted machine instructions.

Both Linux readers (native x86-64 and arm64 under QEMU) and both Python
translations matched Ada byte for byte on 380 requests. Loop
vectorization changed 152 responses and step vectorization changed 38.
Six responses changed at both stages. The interpreter compared 693
executions of rewritten IR with the scalar originals. Each translation
rejected 13 undersized scratch arrays, two packed loads with the wrong
lane type for the address slot and a whole-array transfer with the
wrong length. The SHA-256 over the Ada responses in request order was
`683b0e7632c811417d08492659041a6d26a80e478159af1fd91e9de9c463eb9e`.

## Aggregate origins and in-place reads

Build the readers as in [Slot intervals](#slot-intervals), then run

```sh
python3 compiler/landin/compare.py --native-only --aggregates-only "$refine" "$out/ada/reference" "$out/aggregates"
```

[These probes](../../compiler/landin/aggregate_cases.py) compare the
verified input and output of the parameter rewrite. Tags 65416 through
65411 pair x86-64 and RV32 at each objective, starting with optimization
off. Tag 65410 first inlines at speed on x86-64. One inlined source
binding moves from a frame slot to the address held in that slot.

On the input, both readers report which address parameters escape, which
frame slots stay private, the possible sources of each argument and
whether a write can reach it. A relay with sixteen distinct private
frame slots can pass any of them to a reader that writes a module variable.
A seventeenth source widens the set and the reader keeps its copy.
A cycle without an incoming argument supplies no proof of privacy,
even if another call to the same reader supplies a private slot.

The [rewrite](../../compiler/landin/optimization/in_place.ldn) forwards
temporary copies of arguments where intervening operations allow it.
At speed it recomputes origins on that unit. An address parameter
introduced by the rewrite still takes a by-value argument. Its new
anonymous home holds the cleared value if the caller passes zero.
The comparison includes all the home links, including absent ones.
The six objective and target combinations isolate parameters and
argument forwarding. The inline probes also run the speed rewrite of
whole copies into local variables.

The [interpreter](../../compiler/landin/aggregate_execution.py) executes
the common projection before and after the pass on the pair probes.
It compares the return value and writes through addresses. The foreign
call has a model that writes the first field. When the two arguments
overlap and a write comes first, the callee must read the old field
value from its copy. A write after the last read allows the callee to
read through the incoming address even with overlap.

Both compiled readers (Linux x86-64 and arm64 under QEMU) and both
Python translations matched Ada byte for byte on 201 requests. They
reported 80 new homes. The interpreter compared 110 pairs of executions,
including cases where the copy stayed. Each translation rejected nine
short scratch arrays, a slot arena without space for the homes and four
malformed home links. The SHA-256 of the concatenated responses was
`967f2357d50da53dd43d8d7d5dd0573076510e5142df513583efaa02c9a6cf2b`.

## Optimization pipeline and pass reports

Build the readers as in [Slot intervals](#slot-intervals). The comparison
also writes a small example whose branch costs one operation more than
the optimizer will speculate. To see the decision, run

```sh
python3 compiler/landin/compare.py --native-only --pipeline-only "$refine" "$out/ada/reference" "$out/pipeline"
python3 compiler/landin/pipeline.py --notes --profile speed --bits 64 \
    "$out/pipeline/x86_64" "$out/pipeline/arm-cost.ldn" > "$out/ir"
```

The [private command](../../compiler/landin/pipeline.py) accepts one
source file. Its standard output contains the input and final verified IR
projections, parameter homes and the scalar homes the emitter may omit.
With `--notes` it writes a report on standard error in symbol order.
A module and declaration name identify the routine. The job number
distinguishes instances. Within a routine the report follows pass order,
then site order. A site can be a source number and byte range, a slot,
a value or a block in that pass. The report gives the decision and its
reason, the quantity checked and the applicable limit. A dash means
there is no numerical cutoff. Conditional selection stops counting
operations or updates at the first excess. An arm costing seven or
more operations therefore shows `reason=arm-cost` and `cost=7 limit=6`.
The branch stays.

The [pipeline](../../compiler/landin/optimization/pipeline.ldn) verifies
its input and the unit after each of eleven passes, including those
disabled by the profile. It runs distinct scalar transport, specialization,
inlining, vector slots, simplification, conditional selection, hoisting,
loop vectors, step vectors, in-place reads and block layout. The caller
provides both IR buffers and all scratch and report storage. The
comparison reader reserves a 512 MiB stack for these probes.

At speed, after rehoming parameters, the
[local copy analysis](../../compiler/landin/optimization/local_copies.ldn)
can replace a whole copy with the address of a stable source. The analysis
tracks fills, reads and writes across blocks. When the product of tracked
slots and blocks exceeds a million it switches to a bounded walk using
dominance and write epochs. Inlining can leave a local in the caller and
its original in the callee with different representations. The verifier
checks the original kind and shape across that change. Four isolated
inline comparisons exercise this rewrite before simplification can
remove the copies.

The [comparison](../../compiler/landin/pipeline_cases.py) uses tags
65409 through 65386. Each of `none`, `size`, `speed`, `speed-off`,
`speed-all` and `speed-debug` runs on RV32 and Linux x86-64 target facts,
with and without notes. The last three vary specialization or retain
locals for debugging. Ada supplies the verified projections, inline
and specialization decisions, origins and home choices. The two
compiled readers and both Python translations must also agree on
every additional note. The command checks standard output and repeats
the report with different hash seeds.

Across 276 pairs of requests the four readers matched Ada on the IR,
home choices, specialization and inlining. The other pass notes have
no Ada counterpart. The tests check selected reasons and limits and
compare all the notes across the four readers. The reports
covered 636 items and recorded 283 inline copies, 228 refusals for lack
of copy budget, 20 specializations, 16 vectorizations and 107 scalar
homes eligible for omission. No debug run omitted a home. The
interpreters compared 444 pairs of executions and checked twelve scalar
returns and twelve overflow traps at the expected source spans.
Each translation rejected eight short work or report arrays, a forged
slot kind and a store to the failure slot between its load and test.
Forcing the epoch walk in both translations reproduced the rewritten
units from all four isolated inline comparisons. The SHA-256 of the Landin responses with notes
in request order was
`f0271eb724bb312ffc055b12096f5bae62234392570c4388dca9540bb9b7a778`.

The [aggregate comparison](#aggregate-origins-and-in-place-reads)
repeated before and after the pipeline change with the same digest.
Ada still emits the shipped programs. The production size, stack,
timing and scaling baselines in the
[migration matrix](production-compiler.md#what-all-three-paths-must-preserve)
remain the comparison for the emitter.

## Hosted C ABI plans

The separate compiler can now plan how a C argument or result crosses
a call. The [planner](../../compiler/landin/abi/plans.ldn) reads a
verified unit, the checked type identities and the target's C ABI.
A request identifies a routine and a value in it. Value zero selects
the entry signature. An indirect call skips its function operand,
and a call returning an aggregate skips the destination address in
the IR. The planner assigns the hidden result pointer itself when the
ABI requires one. The caller supplies space for the result followed
by one location per argument and a byte limit for the outgoing area.

At `b3d9c9ba84e7`, counting bodies and specifications including
comments under `compiler/ada/src/backend` gives these boundaries.

| Ada packages | Lines |
|---|---:|
| `C_ABI` and `AAPCS64_ABI` | 936 |
| `Placement` | 547 |
| `X86_64` and its children | 18,488 |
| `Arm64` and its children | 12,024 |
| `Debug_Locations`, `Dwarf` and `Codeview` | 5,004 |

The first two rows have independent comparisons. Ada still assigns
registers and emits code and debug information. For example, the ABI
places an argument in a register at entry, but the allocator decides
how long it can stay there.

Run from the root in the pinned Linux x86-64 environment.

```sh
out=$(mktemp -d)
export LANDIN_BUILD_MODE=release
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only --abi-only "$refine" "$out/ada/reference" "$out/abi"
```

The [comparison](../../compiler/landin/abi_cases.py) runs each source
on seven sets of target facts. Tags 65385 through 65379 select Linux,
FreeBSD and Windows on x86-64, then Linux, FreeBSD, Darwin and Windows
on arm64. The [Ada reader](../../compiler/landin/reference.adb) calls
the production signature and call planners. The two translated and
two compiled Landin readers repeat the request with one spelling
hash chain in place of 256, using tags 65378 through 65372. They
keep the input and instruction order fixed. The reader retries each
plan with one location missing, with one byte missing from a nonempty
stack area and with exactly enough of both.

The output includes each carrier's size, alignment, classes and
register numbers, the used prefix of each bank, aligned stack size,
stack offsets, indirect arguments, copy offsets and split arguments.
The tests cover System V rollback when only one bank is full, Win64
shadow space and copies, arm64 homogeneous floating aggregates,
Darwin's packed stack arguments and Microsoft's variadic split at x7.
A separate lowering comparison checks promoted operands and origins.
The checker used to reject every argument after the fixed prefix,
and lowering reserved space only for that prefix. An untyped floating
tail now takes `f64` context. A typed `f32` keeps its type until the
conversion at the call.

The base translator read 200 files (2,403,718 bytes) for x86-64 in
2.91 seconds with 25,672 KiB peak RSS. The first translation of the
planner stopped at `places[0..<count + 1]`. The translator now checks
this upper bound with the same view operation it uses for a named
bound. The native aggregate fixture also exceeded the reader's 4,096
tokens. The reader now supplies 8,192 tokens, spaces and line facts.

At `d263b1a1e` the translator read 204 files (2,424,800 bytes).
Both translations repeated byte for byte. The comparison took 219
seconds with peak child RSS of 943 MiB on a shared Linux host. The
[stream trial](../../compiler/trial/run.py) rebuilt identical binaries
for both architectures. These measurements do not establish native
bootstrap costs.

Across 133 requests, all four readers matched Ada on 1,344 entry
plans and 1,722 calls, including 2,435 stack arguments, two splits
and 186 caller copies. They also matched the 21 refusals for a label,
a missing fixed argument or an aggregate in the variadic tail.
The SHA-256 of the Ada responses in request order was
`cc1307ea1b90429744b55f64f51cb20f4cf965fcc0b91e112bd84678070b90de`.
All seven variadic lowering probes matched Ada before and after the
reader refilled its storage. The production compiler passed five C
peer fixtures on Linux x86-64 and five on Linux arm64 under QEMU.
Those executions check the reference implementation. The Landin
comparison ends at the ABI plans.

## Hosted placement analysis

After the optimizer lays out blocks, the fifth instruction emitted
can have a different identity from value five. The
[Landin analysis](../../compiler/landin/placement/measure.ldn)
records both directions of that mapping. A value's definition and
last use are positions, as is the next store in the same block after a
load. A prefix count gives the number of calls, assembly blocks and
stack switches between any two positions. A method call through
evidence keeps its receiver live until the self argument reads it.

For each slot, the analysis records register eligibility, parameter
number, uses, weight and live interval. At speed a use counts eight
times as much for each enclosing loop, up to four loops. The
[loop head search](../../compiler/landin/placement/heads.ldn) checks
incoming edges and loop depth. A backward jump that only rejoins an
earlier path does not start a loop. A conditional branch at the foot
can identify a head even when both incoming paths run inside the loop.

Run from the root in the pinned Linux x86-64 environment.

```sh
out=$(mktemp -d)
export LANDIN_BUILD_MODE=release
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only --placement-only "$refine" "$out/ada/reference" "$out/placement"
```

The [comparison](../../compiler/landin/placement_cases.py) uses tags
65371 through 65368 for Linux x86-64 and 65367 through 65364 for
Linux arm64. Each group selects none, size, speed and speed with
locals retained. The readers first compare verified IR after layout,
including source aliases. For each routine they then compare Ada's
`Placement.Measure` and `Find_Loop_Heads` with Landin. Row 39 names
the routine. Row 40 starts each of eight measurements. Rows 41 through
44 give the slots, values by identity, values in layout order with
the running call count, and loop heads with their fall-through flags.
The comparison uses the call count to test for a call strictly between
definition and last use. The arm64 allocator can include either endpoint
when its choice of instruction requires it. The x86-64 allocator has
its own usage analysis and shares the loop head search.

Each bit of the policy number enables one option. Bit zero extends a
declared slot's nonempty interval to the whole routine outside speed,
unless assembly stops the analysis early. Bit one allows a register for
an address carrier whose alias is not initialized on entry. In the
forwarding case an inlined binding moves onto such an address. Bit two
allows a register for a local vector. The comparison requires each
option to change at least one result on its own.

The five nested loops in `deep` put a use of the bound before the
outer test in layout order, even though the test has the earlier
value identity. A load in the innermost loop has weight 4,096.
The Landin reader also shortens the slot, loop, value, sequence,
call boundary and mention arrays one at a time when nonempty. It
checks each refusal and reuses the storage at exact fit.

The slice and field traversals exposed a lost alias before placement.
Scalar transport copied the number of source bindings into another
table without copying the bindings themselves. It now copies the
origin records just as the inliner does.

Across 168 requests, the two translated and two compiled readers
matched Ada on 328 routine instances, 2,012 slots, 6,158 values and
1,074 blocks. Of those values, 2,346 had a layout position different
from their identity and ten lived across a call. The comparison
included 354 widened debugger intervals, 32 inlined source bindings,
24 direct and eight indirect C calls, eight assembly blocks and
eight stack switches. Four carriers and four vectors became eligible
under their respective options. Four of the 120 loop heads followed
a block at least as deeply nested. The SHA-256 of the Ada responses
in order was
`02b8a6757409ff201dcf65edbb610abf32bd28b31c0df14fd39c8cc171863a73`.

## Hosted x86-64 allocation and frames

The [allocator](../../compiler/landin/x86/make.ldn) works on verified
IR in block layout order. It starts with the shared placement tables.
The x86-64 rules count references in the body, discounting the entry
and return uses added by the shared analysis. For a C call, the
[ABI plan](../../compiler/landin/abi/plans.ldn) identifies the arguments
whose addresses the caller needs. An ordinary scalar argument can stay
in a register.

The first pass [reserves registers](../../compiler/landin/x86/intervals.ldn)
for slots by decreasing weight, breaking ties by slot number. A parameter
tries its incoming register first. The [scan](../../compiler/landin/x86/scan.ldn)
can use the gaps between reservations. For example, it can compute a
value directly in the register of the slot whose first store consumes it.
It can also open a shorter interval at a store or reuse a spill home
after the last read of a value of the same width.

The [frame planner](../../compiler/landin/frames/frame.ldn) lays out
addressable slots, spill homes and saved registers in that order.
Offsets count bytes down from the frame pointer. The reader retries
every nonempty frame one byte short, checks the refusal and repeats
the layout at the exact limit.

Run from the root as for the [placement comparison](#hosted-placement-analysis).
Use a fresh output directory.

```sh
out=$(mktemp -d)
export LANDIN_BUILD_MODE=release
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only --allocation-only "$refine" "$out/ada/reference" "$out/plans"
```

To inspect a single source file, pass the compiled reader to
[allocation.py](../../compiler/landin/allocation.py). The default is
Linux at x86-64-v3 and speed. The optional report goes to standard
error. Standard output holds the verified IR and the numeric plan.

```sh
cat > "$out/call.ldn" <<'LANDIN'
extern(c) other: (x: f64) -> (r: f64)
public f: (x: f64, y: f64) -> (r: f64) =
    r = (x + y) + other(y)
end f
LANDIN
python3 compiler/landin/allocation.py "$out/plans/x86_64" "$out/call.ldn" --notes > "$out/plan"
```

The report lists slots and values by identity within each symbol.
Live intervals are inclusive positions in layout order. Zero means
entry. A value with no separate location can still have uses, as an
immediate or a forwarded memory operand does. In this example the
first sum lives from position three through six, across the call at
five. Its report reads

```text
/f#2 value=3 location=home#1(-24(%rbp)) live=3..6 rule=live-across-call
```

With unsigned 32-bit wrapping additions instead, the sum lives in
`%rbx`, which the callee preserves. A different case gives twenty
parameters overlapping intervals. Ten can take general registers or
thirteen can take vector registers. The remaining parameters stay in
the frame. The report distinguishes a slot pinned by a traversal
alias from one that lost a register to a competing interval.

The [comparison](../../compiler/landin/allocation_cases.py) requests
Linux, FreeBSD and Windows plans. Each system runs the copy loop at
x86-64-v1 through v4 and v3-crypto at none, size, speed and speed with
locals retained. The C boundary runs on all three systems too. These
are target plans produced on Linux. This comparison stops at the frame.

Tags 65363 through 65304 select system, level and profile. Subtract
60 to request the report. Row 45 contains the frame totals, offsets
of saved registers and the set of vector registers used. Rows 46
and 47 give the slots and values. Row 50 gives every record field
offset and the first two elements of each array where present, enough
to check the stride. Only the report adds symbols in row 31 and
intervals and deciding rules in rows 48 and 49. Removing those rows
must leave the entire Ada response byte for byte.

Both Python translations and both compiled readers (native Linux
x86-64 and Linux arm64 under QEMU) agreed with Ada on 188 requests
covering 276 routines, 2,520 slots and 8,963 values. The plans included
250 saved registers, 99 spill homes in optimized routines and 444 field
and array offsets. The four reports agreed and their plans remained
byte-identical to the ordinary requests. The SHA-256 of the concatenated
Ada responses in request order was
`6fa327efee58816f967785362c0b2599bc90703cdfa9a41b1778ce97edc8592f`.

## Hosted arm64 allocation and frames

The [arm64 allocator](../../compiler/landin/arm64/make.ldn) reserves
each eligible parameter's own argument register first. It offers the
remaining [slot intervals](../../compiler/landin/arm64/intervals.ldn)
registers in decreasing order of weight, breaking ties by slot number.
The scan can use gaps between reservations and give a slot the register
of the value first stored into it. If several slots can share an address,
the scan looks for a register free through the last use of all of them.

A folded address keeps its [base slot](../../compiler/landin/arm64/reach.ldn)
live through the indirect access. A fused vector product can read a
lane straight from its original vector. In that case the
[analysis](../../compiler/landin/arm64/analysis.ldn) extends the vector's
interval through the product and omits the broadcast and extract when
no other consumer needs them.

The [frame layout](../../compiler/landin/frames/frame.ldn) is shared with
x86-64. The unoptimized arm64 plan numbers only scalar homes, but its
frame also reserves 32 bytes for each vector. The report calls these
unnumbered cells `frame` and gives their offsets from `x29`. Optimized
vectors take 16 bytes each. A spill home becomes available for another
value of the same width after its last read.

Run the [allocation comparison](#hosted-x86-64-allocation-and-frames)
above for both architectures. The arm64 allocator is private to Ada's
emitter. [The observer](../../compiler/landin/arm_reference.py) builds
a copy of that package under a different name in the output directory.
It reads the result of `Allocate` and `Frame_For` and uses the original
emitter's `Frame_Is_Addressable` for preflight. Only the Landin reader
records the rule at each choice. The
[debugging guide](../../compiler/ada/README.md#finding-a-slot-or-value-after-allocation)
shows how to read the reports side by side.

Arm64 uses tags 65243 through 65180, with 16 positions per system in
Linux, FreeBSD, Darwin and Windows order. Each level has four profiles
in the same order as x86-64. All four systems support `armv8-a` and
`armv8.1-a`. Only Linux supports `armv8-a+crypto` and
`armv8-a+crypto+sha3`. Subtract 64 for notes. On either architecture,
subtract another 248 to force name collisions. The reports must agree
byte for byte and removing the notes must recover the Ada plan.

Arm64 row 45 adds the offsets of x19 through x28 and d8 through d15
to the frame totals, followed by 96 flags naming every register held.
The register key in rows 46 and 47 is one plus the register number for
x registers and 65 plus the number for v registers. Zero means no
register. Slot rows include the register's first and last instruction
identities and unused and omitted flags. Value rows include the address
requirement, indexed operand and omission flag. Row 51 identifies a
routine whose frame or call exceeds the address limit.

The 185 arm64 requests in the digest covered all ten supported system
and level pairs at four profiles. They compared 275 routines, 2,630 slots,
8,204 values, 236 saved registers, 111 optimized spill homes and 774
field and array offsets. With 28 live vector slots the pressure case
had no spills. With 30, the allocator found 29 registers and spilled.
An unoptimized byte array of 2,147,483,632 bytes fit. The next byte
forced the aligned frame over the limit, and both readers refused
that request and one for 2,147,483,648 bytes.

The SHA-256 of the concatenated arm64 Ada responses in request order was
`cc70615139703fc0b83900714c04984c4d5b72a0bf9e10b32c5161827e587a0f`.
The 188 x86-64 requests reproduced the digest above.

Outside the digests, the same three frame sizes exercise x86-64
preflight. An arm64 routine reading its ninth integer
argument twice has too little traffic to justify saving a register
(`save-threshold`). Eight invalid arm64 assembly blocks check L0330,
including a reserved register, an undeclared alias and a branch.

## Hosted symbols, static data and relocations

The [symbol allocator](../../compiler/landin/hosted/symbols.ldn) reserves
all source and external spellings before it qualifies a duplicate with
its module path. Each base remembers the first suffix still worth
trying. An import named `.L1_1` also forces a longer local label prefix
on ELF. On Windows the writer redirects such an import to its link
name in `.drectve`. The direction reverses for an export.

The [data writer](../../compiler/landin/hosted/data.ldn) reads verified
items in order. Arm64 keeps that order. On x86-64, constants precede
evidence tables, then come writable images and finally reservations
in increasing size order. References keep their item numbers until
the writer spells the target and byte offset. A view of two elements
starting at index two of a `u32` array emits an address plus eight
bytes followed by the length two. An immutable image that needs a
relocation still goes in writable data, as in Ada.

Run the [comparison](../../compiler/landin/static_cases.py) in the
pinned Linux shell.

```sh
out=$(mktemp -d)
export LANDIN_BUILD_MODE=release
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only --static-only "$refine" "$out/ada/reference" "$out/images"
```

Tags 64867 through 64861 select Linux, FreeBSD and Windows on x86-64,
then Linux, FreeBSD, Darwin and Windows on arm64. Subtract seven to
put every spelling on one hash chain. Both inputs keep declaration and
instruction order fixed. The native x86-64 reader, arm64 reader under
QEMU and both Python translations must return identical bytes.

The [Ada reference](../../compiler/landin/reference.adb) runs the
unoptimized pipeline and calls the production emitters directly.
The comparison checks the routine list, visibility, labels and imports
and compares the complete static region byte for byte. It assembles
each version with the same Ada routine text and trailer. GNU assemblers
accept explicit `.L` imports on ELF that LLVM treats as temporaries.
Clang assembles Mach-O and COFF. The two `llvm-objdump-19 -h -s -t -r`
outputs must agree after replacing the input paths. This checks section
contents, symbol tables and relocations before linking. It excludes
routine selection, startup code supplied by the driver and runtime
page permissions.

The 26 projects on seven targets gave 182 comparisons, covering 378
defined routines and 56 imports. The datum and evidence sections
contained 2,065 relocations. In particular, a repeated callback
produced 258 addresses, and the project with a callback, a subslice
and three text references produced five. The SHA-256 of the 4,828
lines of static assembly in request order was
`38cabe61c2f6c9fcd0d447178ca307646938ae0287b7552721ca66126302c17c`.

## Hosted x86-64 routine emission

The [routine writer](../../compiler/landin/routines/emit.ldn) reads
verified blocks in layout order. This comparison selects the reference
profile, with optimization, specialization and debug information off.
Each value with a result has a frame home. The writer takes the byte
offset from the frame plan and the argument and result locations at C
boundaries from the ABI plan. It restores the concrete types of a
generic instance before placing the frame. An inferred array or a
parameterized evidence table may still need its extent computed from
the fields.

The [call writer](../../compiler/landin/routines/calls.ldn) probes large
reservations a page at a time. Multiple returns share an epilogue.
Traps follow the exits in first-use order. A checked call can return
zero for success, but an error saved across cleanup after a direct
call must belong to the callee's set when reloaded.

Packed atom fields need a different check.
The [atom writer](../../compiler/landin/routines/atoms.ldn) maps between
unit ranks and field encodings by comparisons for up to four names
and by binary search above that. A packed array address retains its
bit offset and stride even when passed through a temporary.

Run the [comparison](../../compiler/landin/routine_cases.py) in the
pinned Linux x86-64 shell on a host with AVX2 and FMA. The command
checks both architectures. Use the release compiler to build the
readers within the comparison's time limit.

```sh
out=$(mktemp -d)
export LANDIN_BUILD_MODE=release
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only --routines-only "$refine" "$out/ada/reference" "$out/routines"
```

Tags 64853 through 64839 select Linux, FreeBSD and Windows in that
order. Within each system they select x86-64-v1, v2, v3, v4 and
v3-crypto. Each level exercises a vector sum, a variable shift, a
callback and a square root. The sum must change from `paddd` to
`vpaddd` at v3. Additional v3 cases cover inline assembly, atomics,
stack switching, packed fields, evidence, conversions and calls.
The x86-64 reader, arm64 reader under QEMU and both Python translations
must agree. The comparison checks the routine list against Ada and the
entire assembly byte for byte, including the static data, runtime
support and trailer. It compares sections, bytes, symbols and
relocations with the same assemblers and object dump as the
[static comparison](#hosted-symbols-static-data-and-relocations).

Only Linux objects are linked and run. The tests check exit status
and output, including nine programs linked with C peers for callbacks,
register banks, aggregates and variadic calls. The twenty-argument call
reserves 112 bytes and writes its last argument at `104(%rsp)`. It
exercises reference frame spills and reloads. The [integrated comparison](#integrated-hosted-emission)
also executes optimized spills and register evictions. Signed overflow must
end in `SIGILL`. Two programs switch between stacks and check the
order of execution after resuming. Preparing a stack of just 24 bytes
must trap even inside `unchecked`. The FreeBSD and Windows checks end
at the objects.

The 195 requests produced 136,990 lines of assembly and 2,439
relocations. All 53 Linux executions passed. The SHA-256 of the
assembly in request order was
`1a455e42f6c38a7461f1d529ae0bb0413364da7e9fb7a1e0353f7697039face3`.

## Hosted arm64 routine emission

The [arm64 writer](../../compiler/landin/aarch64/emit.ldn) uses the
same verified blocks and reference profile as the x86-64 writer.
The frame plan supplies slot offsets and spill locations. The ABI
plan assigns arguments and results at C boundaries. A twenty-argument
call reserves 96 bytes and stores the last argument at `[sp, #88]`.
The Darwin comparison includes variadic stack slots and the Windows
comparison includes a variadic argument split between registers and
the stack.

The [branch writer](../../compiler/landin/aarch64/branches.ldn)
measures distances assuming two instructions per conditional branch.
It keeps the direct form only when the target is in reach and no
inline assembly separates the branch from its label. In the
`across-assembly` case the overflow check precedes a single `nop`.
The writer cannot assume its size, so it emits `b.vc` over an
unconditional branch to the trap.

Run the [routine comparison](#hosted-x86-64-routine-emission) above.
Tags 64838 through 64823 reserve four levels each for Linux, FreeBSD,
Darwin and Windows, in that order. All four systems exercise
`armv8-a` and `armv8.1-a`. Linux also exercises `armv8-a+crypto` and
`armv8-a+crypto+sha3`. Each combination checks a vector sum, a shift,
a callback, a square root and an atomic compare and exchange. The sum
uses `add v16.4s, v16.4s, v17.4s`. The atomic operation uses `casal`
at `armv8.1-a` and an exclusive load and store at the other levels.

The four readers agreed on the complete assembly. As for x86-64,
the comparison checks the routine list and assembly against Ada,
then assembles both versions and compares the object dumps.

| System | Units | Relocations |
|---|---:|---:|
| Linux | 68 | 842 |
| FreeBSD | 58 | 836 |
| Darwin | 59 | 1,007 |
| Windows | 59 | 1,358 |

All 57 Linux executions under `qemu-aarch64` passed, including nine
C peers, register saves around inline assembly and two stack switches.
Signed overflow and a stack too small to prepare both raised `SIGTRAP`.
The variadic peer exercises both AAPCS64 register banks. The x86-64
peer reads `%al` and cannot assemble on arm64.

The 244 units contained 4,043 relocations. The SHA-256 of the 375,649
lines of assembly in request order was
`3ae11f80475c2f802bb938d92895afffabb909f13f3f07012e91c8e622633269`.

A separate check sent 316 existing lowering cases to the native
x86-64 reader targeting Linux `armv8-a`. Ada issued diagnostics for 15
and emitted assembly for 301. All 301 matched. The cleanup verifier
storage case alone produced 3,140,298 assembly bytes. The private
reader now reserves 4 MiB for assembly.

## Hosted debug locations and unwind records

Use the [routine comparison](#hosted-x86-64-routine-emission) commands
with `--debug-only` in place of `--routines-only` and a fresh output
directory. Tags 64822 through 64802 select Linux, FreeBSD and Windows
on x86-64-v3, then Linux, FreeBSD, Darwin and Windows on armv8-a.
Each target takes three consecutive tags for `none-off`, `size-auto`
and `speed-auto`, all with locals retained.

The [location analysis](../../compiler/landin/debug/locations.ldn)
intersects lexical visibility with definite initialization on the
paths into each block. A record written one field at a time becomes
available when all its fields are ready. A register may still hold a
local after its last use. The range ends at the first overwrite or
the block boundary. The two writers use these ranges for
[DWARF](../../compiler/landin/dwarf/sections.ldn) on ELF and Mach-O and
[CodeView](../../compiler/landin/codeview/sections.ldn) on COFF.
Separately declared atom sets with identical members need distinct
DWARF descriptors. The recovery case checks this for a parameter and
a caught error. The payload alias case also checks two arrays of the
same record type. Lowering gives their elements separate runs of fields,
so each array needs its own descriptor even though the records share
a nominal type.

The [comparison](../../compiler/landin/debug_cases.py) checks complete
assembly files at all three objectives. The request ends at the last
source file. Each writer chooses the instructions, labels, trap sites
and unwind directives and places its own source rows. An x86-64 return
without a result can start with an epilogue label and frame directives.
Its source row goes just before the first instruction. A fall-through
needs no row.

There are twelve cases per system and objective, plus a stack switch at
`none`. Two further Linux cases check inferred errors and a generic
provider. A copied failure can return through a store into its caller's
status slot. A separate copy saved across cleanup still needs the
original error set when reloaded. An indirect provider returning a record
initializes its hidden destination even when there is no signature key
on the call. The debugger must see that record on the success edge.

The two compiled readers and both translations agreed with Ada on
271 complete units, including section bytes, symbols and relocations.
The SHA-256 of the assembly in request order was
`2effc3c4d0bdcd05b01fef7c06f8eda6da6b66df7562235334248962a024ce26`.

Seven Linux GDB sessions per architecture run natively on x86-64 and
under QEMU on arm64. Three stop in `inc2`, find its caller and read
`y = 42`. The argument `n` is 40 at none and size and optimized out at
speed. One reads the twentieth argument at a call. Three stop at a
checked overflow. At none and size GDB recovers the caller's
`x = 2147483647`. At speed the failing addition is in `main`.

## Integrated hosted emission

Use the [routine comparison](#hosted-x86-64-routine-emission) build
commands above, then run these commands in the same shell.

```sh
python3 compiler/landin/compare.py --native-only --emission-only "$refine" "$out/ada/reference" "$out/emission"
python3 compiler/landin/emission_baseline.py "$out/ada/reference" "$out/emission"
```

The [reader](../../compiler/landin/compare/pipeline.ldn) verifies the
optimized unit before laying out frames. It passes the selected register
bank, spills, save offsets and loop heads to the routine writer. A
generic array copied into a caller still uses the callee's saved type
row. On x86-64 the writer can share private bodies with compatible
signatures and equal code after renaming local labels. It checks address
uses before choosing the first eligible body in item order.

The [comparison](../../compiler/landin/emission_cases.py) uses tags
64801 through 64554. In the routine target order, subtract eight per
system and processor pair, one for speed instead of size, two for debug
information and four for placement reports. Subtract another 248 to
repeat a request with every spelling on one hash chain. This changes
the lookup order independently of instruction order. The reply must
remain byte-identical, including the report. Unsupported processor
levels have reserved positions in the sequence.

Both compiled readers and both translations run with reports off and
on. The comparison checks the routine list and entire assembly against
Ada, then assembles both versions and compares section bytes, symbols
and relocations. The report gives the placement and reason for each
slot and value. The comparison checks each routine's stack depth,
frame size, spill count and bytes, save bytes and shared body against
Ada's build report. Turning the report on must preserve the code.
Each translated reader also rejects twelve mutations of an indirect
pair read and a failing call with an empty recovery arm.

The 376 cases covering all processor levels and the Linux routine
corpus passed, including 48 repeated requests with a single hash
chain. Of the 226 Linux executions, 36 linked the ABI fixtures with
their C peers. A further 90 comparisons assemble those fixtures for
the other five hosted targets at both objectives. The Windows x86-64
cases caught an extra `cst4.` or `cst8.` in the section name for a
pooled floating-point constant. COFF uses `.rdata$` followed directly
by the constant's name.

The pressure program computes twenty arguments from a mutable value.
On Linux x86-64-v3 its caller saves five registers and spills fifteen
values at both objectives. On Linux armv8-a it saves ten registers
and spills eleven values at size and ten at speed. In four GDB sessions
the callee's first and last arguments were 1 and 20. After unwinding,
GDB read 20 again at the last sum's reported spill offset. These were
440 and 432 bytes below `%rbp`, and 400 and 392 bytes below `x29`, at
size and speed respectively. At both size and speed, a nested
floating-point expression evicted four live x86-64 values in favour
of shorter intervals.

All 25 supported system and processor pairs exercise a vector addition
and a C entry at both objectives. The arm64 pairs also exercise atomic
selection. Each C peer checks a million calls against an unsigned C
recurrence. The Linux harness links the ELF objects directly. For the
relocation-free Mach-O and COFF leaf it copies the complete text section
to ELF and calls those bytes with the target calling convention.
This checks the code and argument registers without testing those
systems' loaders. Separate runs of the same assembly passed on macOS
arm64, FreeBSD amd64 and arm64 guests, and a Windows x86-64 guest.
Windows arm64 used the COFF comparison and the Linux QEMU peer only.

### Linux time, text and stack baselines

Both versions of the C entry used 87 text bytes and 80 stack bytes
on x86-64-v3, 92 and 64 on armv8-a. Each frame used 48 bytes including
one eight-byte spill. The four assembled objects for each target and
objective had identical dumps with reports off and on.

The [measurement](../../compiler/landin/emission_baseline.py) rotates
the four binaries after each pass. The table gives median elapsed
milliseconds for thirteen runs after one warm-up, including process
startup. Each cell gives Ada then Landin. The peer runs natively on
x86-64 and under QEMU on arm64. Both readers run on x86-64, processing
one source through assembly output. With reporting on, Ada prints
routine totals and Landin also prints individual placements.

| Target and goal | Peer off | Peer on | Reader off | Reader on |
|---|---:|---:|---:|---:|
| x86-64-v3 size | 7.14 / 6.80 | 7.16 / 7.25 | 11.14 / 283.47 | 10.85 / 283.33 |
| x86-64-v3 speed | 7.09 / 6.84 | 6.96 / 6.87 | 11.23 / 285.63 | 11.52 / 284.62 |
| armv8-a size | 54.77 / 55.37 | 54.38 / 54.05 | 11.46 / 285.43 | 11.15 / 281.90 |
| armv8-a speed | 55.07 / 54.18 | 54.58 / 55.86 | 10.97 / 286.33 | 11.35 / 286.58 |

The peer differences measure noise on identical code. The reader times
include allocating the private comparison tables and writing the reply.
They do not isolate instruction selection. The production compiler
continues to use Ada.

## RISC-V and Cortex-M C ABI plans

At `38b2de775876` the Ada bodies and specifications under
`compiler/ada/src/backend/` divide as follows.

| Packages | Lines |
|---|---:|
| `RiscV_ABI` and `Arm32_ABI` | 989 |
| `RiscV`, `RiscV_Compaction` and `RiscV_Instructions` | 13,792 |
| `Cortex_M` | 12,923 |
| `Firmware` | 1,970 |

The [Landin planners](../../compiler/landin/abi/target_plans.ldn)
read verified IR. A declaration gives the entry signature. A direct
call takes its callee's signature and an indirect call takes the
signature of its function value. Both skip the IR destination of
a record result before assigning arguments. The ABI decides whether
that destination consumes the first argument register.

Run from the root in the pinned Linux x86-64 environment.

```sh
out=$(mktemp -d)
LANDIN_BUILD_MODE=release ./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
LANDIN_BUILD_MODE=release REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --native-only --abi-only "$refine" "$out/ada/reference" "$out/abi"
```

The [comparison](../../compiler/landin/target_abi_cases.py) uses
tags 64305 through 64302 for Linux RV64, RV32, Cortex-M base and
Cortex-M VFP. Subtract four to put every spelling on one hash chain.
The Ada reader selects the Cortex-M7 FPv5-D16 profile for the VFP
plan. The Landin reader takes the VFP choice as an input. These
requests test transport before instruction selection and device
startup. The same command repeats the hosted x86-64 and arm64 checks.

The [RISC-V planner](../../compiler/landin/abi/riscv.ldn) assigns
individual carriers, including their scalar kinds and offsets in the
original object. A padded byte and double return in a0 and fa0 on
RV64. When all eight integer registers are taken, the same record
travels on the stack and the following double still gets fa0.
On RV32 an indirect argument whose copy needs eight-byte alignment
can take the four-byte pointer slot at offset four.

The [Cortex-M planner](../../compiler/landin/abi/arm32.ldn) records
the core register prefix and stack suffix separately. A single,
a double and a single take s0, d1 and s1. A four-double record then
fits in d2 through d5. The next such record goes to the stack and
closes the bank even for a single. All plans are retried with exact
storage after a refusal with one fewer location and, for a nonempty
stack area, one fewer byte.

At `78c2a461b`, both translated readers and the compiled x86-64 and
arm64 readers matched Ada with both hash layouts. The comparison
uses smaller `isize` and `usize` literals in the 32-bit scalar cases
so the arguments fit. A split counts one argument with both register
and stack words. A hidden result counts one destination address.
The six rejected requests exercise the fixed-signature requirement
and invalid variadic calls.

| Convention | Requests | Entries | Calls | Hidden results | Splits | Refusals |
|---|---:|---:|---:|---:|---:|---:|
| Linux RV64 LP64D | 22 | 198 | 249 | 34 | 6 | 3 |
| RV32 ilp32 | 12 | 165 | 208 | 84 | 6 | 1 |
| Cortex-M base | 12 | 165 | 208 | 136 | 65 | 1 |
| Cortex-M VFP | 12 | 165 | 208 | 88 | 39 | 1 |

The checker previously refused variadic C signatures on both
RISC-V targets. It now consults the C convention. The translator
also stopped on an assignment inside a nested plan record. It now
initializes nested records and rebuilds the path to the updated
field, leaving copies held in other locations intact.

## RISC-V native transport and frames

The [native planner](../../compiler/landin/riscv/transport.ldn)
assigns arguments in source order. The hidden result address takes a
place in the bank. The function address of an indirect call goes in
x30. A pair on RV32 cannot start in a7, so after seven single words a
double word goes at stack offset zero and the next argument at eight.
The same call on RV64 uses a7 for the double word. Both widths round
the outgoing area up to 16 bytes. Successful scalar results start in
a0, aggregate results go to the hidden destination and x31 carries
the error on failure.

The 16-byte record ends at the incoming stack pointer held in x8.
The previous x8 and return address occupy the last two words. Below
the record the [frame layout](../../compiler/landin/frames/frame.ldn)
uses target words for pointers and saved registers. The allocator
can share a register between a slot and its last read, reuse dead
spill homes and lend a register to an inner loop between a save
and restore. It checks writes again after placement and after
reducing the set of saves.

Run the build steps in [the C comparison](#risc-v-and-cortex-m-c-abi-plans)
above, then run this from the same shell.

```sh
LANDIN_BUILD_MODE=release python3 compiler/landin/compare.py --native-only --riscv-only \
    "$refine" "$out/ada/reference" "$out/native"
```

The [comparison](../../compiler/landin/rv_cases.py) runs the same
source request through a [private copy of the Ada emitter](../../compiler/landin/rv_reference.py)
and four Landin readers. The record of verified IR precedes the
placement decisions, so a difference in the optimizer is visible.
Tags 64297 down to 64271 select the six RV64 and three RV32 levels
in order, each at none, size and speed. Subtract 27 to put all
spellings on one hash chain.

The stack probes distinguish three questions. Can the compiler address
the frame up to the signed 32-bit offset limit? Does the reference
frame with its record fit a supplied 4,096-byte firmware budget? Does
a prepared stack need a runtime check? With the fixed saves, a local
byte array of 4,000 bytes on RV64 or 4,036 on RV32 exactly fills that
budget. One more byte exceeds it. An optimized unsigned 64-bit divide
fits in a small frame on both targets but needs a helper and therefore
a check on RV32. A call with twenty single words needs a separate
check for its 96 outgoing bytes.

At `8b0d9c951` both translated readers and both compiled readers
matched Ada on 339 requests. The six RV32 diagnostics cover square
root and fused multiply-add, which the private checker previously
refused on RV64 too. Nine requests exceeded the address limit.
The table counts native entries and calls, including 62 indirect
calls. Frames also include C routines. A spill here counts a value
that wanted a register and could not get one.

| Target | Requests | Frames | Entries | Calls | Saves | Spills |
|---|---:|---:|---:|---:|---:|---:|
| RV64 | 207 | 303 | 300 | 104 | 608 | 152 |
| RV32 | 132 | 195 | 192 | 81 | 417 | 259 |

The original comparison stopped at the plan. Ada supplied the
registers written at each position and the names used outside saves.
The same command now checks the rest of emission from source alone.

## RISC-V selection and compaction

The [selector](../../compiler/landin/rvemit/emit.ldn) records register
writes as it emits a routine. It tries placing values in registers,
checks that the new instructions respect those locations and drops
unused saves. Each retry starts at the same output position and
label number. The [compactor](../../compiler/landin/rvcompact/compact.ldn)
folds addresses, forwards copies and removes dead writes. Where it
can follow the control flow, it also removes unread stores and uses
stack-relative addresses. Inline assembly keeps the conservative
frame and bypasses compaction.

The comparison above needs the pinned RISC-V GNU assembler,
`readelf` and `objdump`. It compares the final assembly from each
reader with Ada, assembles the matching Landin and Ada texts
separately and checks their symbol tables, relocations, architecture
attributes and complete object bytes. Disassembly with zero runs
shown preserves the offsets of compressed `unimp` traps even at
the end of a section. Each accepted request leaves both objects
and their dumps beside the source request and the four outputs.

The processor level follows the program from checking through
selection. RV32IMC refuses compare-exchange. The two RV32IMAC
levels and all six RV64 levels emit a reservation loop. A shift
and add becomes `sh2add` with Zba or `th.addsl` with XTheadBa.
At size and speed the 32-bit rotate uses `roriw` on RV64 with Zkn
and `rori` on RV32 with Zbb and Zbkb. The 64-bit rotate uses
`rori` on RV64 with Zkn. RV32 keeps both shifts at every level.
Three inline blocks place 2,160 instructions between a conditional
transfer and its target, beyond 4 KiB even when every instruction
compresses. The branch skips a load of the destination into x26
and a jump through it.

The literal probes include a UTF-16 surrogate pair, a slice with
an eight-byte addend and function addresses. The aggregate probes
`bound-16` and `bound-17` now retain the addition of zero after a
call, just as Ada does. A call has a signature even when its
result is a plain integer. The Landin simplifier now checks the
operation as well as the result shape before applying an identity.

On RV32, `la t0, f1` and `la t0, fs0` produce relocations for the
named symbols. A fixed operand at `f8` requires a floating register
bank. On RV64, a template that names the preserved register `fs0`
must declare it. Both widths reject a data symbol starting with a
digit. A lowered 128-bit integer occupies two 64-bit fields aligned
to eight bytes. The identity routine places its two wide slots at
offsets 24 and 40 on both widths.

At `98044eb19` the two compiled readers and two translated readers
agreed with Ada on 713 requests. Nine frames exceeded the addressing
limit. Twelve RV64 and 24 RV32 requests produced the expected
diagnostics for floating-point operations, assembly constraints,
data symbols or compare-exchange. Each of the remaining 668
requests produced a byte-identical pair of relocatable objects.

| Target | Requests | Object pairs | Routine frames | Relocations | Trap sites |
|---|---:|---:|---:|---:|---:|
| RV64 | 442 | 424 | 588 | 1,475 | 598 |
| RV32 | 271 | 244 | 378 | 3,633 | 388 |

These are object comparisons for the private reader's verified
routines and data. The reader reserves 4 MiB for assembly and the
same amount for compacted text. One routine can use up to 131,072
lines in the compactor.

## Linux RV64 programs

Use the build steps in [the C comparison](#risc-v-and-cortex-m-c-abi-plans)
and give the comparison a new output directory.

```sh
LANDIN_BUILD_MODE=release python3 compiler/landin/compare.py --native-only --rv64-only \
    "$refine" "$out/ada/reference" "$out/rv64"
```

The [hosted comparison](../../compiler/landin/rv_hosted.py) starts
with the same source files for Ada and the four Landin readers.
Tags 64243 through 64196 select `rv64gc`, `rv64gc_zba`,
`rv64gc_xtheadba`, `rv64gc_zba_xtheadba`, `rv64gc_zkn` and
`rv64gcv_zvkn` in that order. Subtract eight per level, four for
full debug information and zero through three for the optimization
and specialization pairs `none/off`, `size/auto`, `speed/auto` and `size/off`.

Each reader must match Ada's verified IR, frame and register
decisions and final assembly. The comparison assembles and links
the two texts separately with the pinned GNU tools. The input
names within each directory are the same so the maps can be
compared byte for byte. Each pair retains the relocatable objects,
executables, maps, section sizes and per-routine stack reports.
With debug information it also retains the decoded DWARF types,
source lines, locations and unwind records.

The [entry code](../../compiler/landin/rvemit/startup.ldn) saves
the C runtime's argument count, argument vector and environment
across the processor check. A separate static executable starts
at a naked assembly routine and exits by system call. Its return
address is undefined and its frame takes no stack space.

The [default reporter](../../compiler/landin/rvemit/reporter.ldn)
reads a six-byte record after the call, writes the source position
and reason to standard error and traps. Checks cover all five
reasons and the location passed through a caller parameter.
A [selected handler](../../compiler/landin/rvemit/handler.ldn)
receives the atom code and source site instead. A recursive call,
a frame larger than the stack and a subtraction that wraps past
address zero all transfer to the handler before writing below the
stack. The handler resumes the original stack, where the program
checks the bytes below the fibre.

The [RV64 debugger tests](../../compiler/tests/rv64/check.py)
stop at source lines, inspect integer and floating-point values,
unwind to the caller and check backtraces across a stack switch.
The reader records the final register or frame home and any gap
when an inner loop borrows a register. The switch routine describes
its saves to GDB and the first frame on a new stack ends the trace.

At `f9ca958e0`, all four readers matched Ada on 584 linked
programs and 2,384 routine frames. Of the 584 programs, 248 carried
full debug information, 192 linked C peers, 144 produced the
expected default trap report and 72 recovered through a selected
handler. The 48 GDB sessions covered both workloads at every level
and profile. All 584 programs ran under QEMU user emulation.

The C peers and ordinary programs use the Linux LP64D C runtime.
The startup probes exercise the hook interface and a minimal
process entry. They do not build a replacement compiler driver.

## Cortex-M native transport and frames

The [native planner](../../compiler/landin/cortex/transport.ldn)
uses r0 for the address of a composite result. A native record
argument also travels by address. A C record passed by value can
straddle r3 and the first word on the stack. An indirect call keeps
the callee in r4. A failure returns its atom in r12.

The device description selects the float unit. Without one, a
double needs an even pair of core registers or an aligned stack
slot. With FPv5-D16, a single, a double and another single use s0,
d1 and s1 in that order. The second single fills the gap left by
the double. The caller rounds the stack arguments to eight bytes.

The [allocator](../../compiler/landin/cortex/make.ldn) checks the
registers written during each live interval. A deferred index or
widening keeps its input live until the access or conversion takes
place. The spill slots can serve different widths in different
blocks. Each keeps the largest size it needed. The
[frame](../../compiler/landin/cortex/frame.ldn) also accounts for
incoming core registers, the saved VFP range, the high register
pair and the deepest temporary use of the stack. A general packed
store pushes two pairs. A Thumb-2 bit-field insert needs neither.

Run the build steps in [the C comparison](#risc-v-and-cortex-m-c-abi-plans)
above, then run this from the same shell.

```sh
LANDIN_BUILD_MODE=release python3 compiler/landin/compare.py --native-only --cortex-only \
    "$refine" "$out/ada/reference" "$out/cortex"
```

The [comparison](../../compiler/landin/cortex_cases.py) selects
M0, M3, M7, M7 with FPv5-D16 and M33, each at none, size and
speed. Tags 64195 down to 64181 select those combinations in
order. Subtract 15 to put all spellings on one hash chain. The
reader takes the core and float choice directly from the request.

A [private copy of the Ada emitter](../../compiler/landin/cortex_reference.py)
records the verified IR, call locations, frame limits and every
placement attempt. To test the planner in isolation, this comparison
supplies the registers Ada writes at each position, which of r4
through r7 the body names and whether it makes a call. The reader
computes the assignments, saves and offsets independently.
Planner requests skip symbol allocation and the two 4 MiB
buffers reserved for assembly and scratch text.
The comparison retains the source request, the full trace with
these inputs and the expected and actual output for each reader.

A 4,072-byte local array plus the 24-byte record and saves exactly
fills the 4,096-byte firmware budget. One more byte fails that
check. A separate address check allows a frame up to 2³² − 64
bytes. A call with five word arguments needs eight bytes below
the frame, even when only one word goes on the stack. Both limits
are tested on either side of the boundary. An interrupt handler
also saves the old stack limit when the program prepares stacks.

At `7858863e5` both compiled readers and both Python translations
matched Ada on 435 planner requests. The 272 calls include 74
indirect calls. Twenty requests exceed the address limit. The
frame probes now straddle the firmware and address limits at
all three objectives. Fifteen naked entries have no frame.
The table counts a spill home once per final frame, even if
several values use it. Attempts include the initial frame with
all values in memory and each retry with registers assigned.

| Core | Requests | Frames | Calls | Attempts | Spill homes |
|---|---:|---:|---:|---:|---:|
| M0 | 108 | 162 | 76 | 250 | 405 |
| M3 | 72 | 93 | 40 | 137 | 270 |
| M7 | 72 | 93 | 40 | 137 | 270 |
| M7 with FPv5-D16 | 111 | 165 | 76 | 257 | 380 |
| M33 | 72 | 93 | 40 | 137 | 270 |

## Cortex-M instruction selection

The same `--cortex-only` command runs a second comparison. Tags
64165 down to 64151 select the same five profiles and three
objectives. The input ends after the source files. Subtract 15
to force spelling collisions. The [driver](../../compiler/landin/compare/cortex.ldn)
checks addressability and calls, then emits each routine, the
helpers it needs and the program's static data.

The [selector](../../compiler/landin/thumb/emit.ldn) observes its
own instructions. A first pass finds the calls and low registers
that determine the frame. The next emits with those saves and
records the registers written at each position. When allocation
is enabled, the planner can use these writes to keep values in
registers. Each retry restores the output position and label
counter. After three unsuccessful attempts the selector returns
to the layout with every value in memory. An inline assembly
routine keeps the conservative assignments. A naked routine
has no frame and ends with a trap if the assembly falls through.

In ordinary routines the selector drops a register move into
itself, a repeated move and a move that copies back the previous
one. It compares operand spellings and ignores intervening location
and unwind directives. For example, an inline `mov r2, r2` after
a load cost two bytes on M3 until the selector checked the move
independently of its predecessor. Naked routines keep every
instruction as written.

The [branch pass](../../compiler/landin/thumb/branches.ldn)
shortens transfers only when it can bound the distance across
the intervening instructions. Three inline blocks place 2,160
`nop` instructions between a test and its target. On M0 a load
of the target address with its Thumb bit set precedes `bx r7`.
Thumb-2 reaches the target with `beq`. A separate sequence of
44 constants forces an intermediate literal pool on M0. At speed
Thumb-2 aligns a loop head to four bytes when the preceding
transfer rules out fall-through.

A single-precision multiply calls `landin.fmul` on M0 and
`__aeabi_fmul` on the other software profiles. On M7 with
FPv5-D16 the selector emits `vmul.f32`. If a user defines
`landin.dmul`, the [M0 helper](../../compiler/landin/thumb/helpers.ldn)
and its callers use `landin._dmul`.

The atomic access probe uses each ordering a load or store
admits at widths of one, two and four bytes. M33 uses `lda`,
`stl` and their byte and halfword forms. The other cores emit
15 barriers in this probe, including one on each side of a
sequentially consistent store. The static data probes include a
function address, a slice with an eight-byte addend, a UTF-16
surrogate pair and two evidence symbols sharing one table.

The [comparison](../../compiler/landin/thumb_cases.py) checks
the verified IR, frame limits, call locations and assembly against
Ada for both compiled readers and both Python translations.
It assembles the matching Ada and Landin texts separately with
`arm-eabi-as --fatal-warnings`. It compares relocations, symbols
and architecture attributes with `arm-eabi-readelf`, the section,
offset and operand of every `udf` with `arm-eabi-objdump -drz`
and every byte of the two relocatable objects. The output
directory retains both objects, the dumps and the source request.
This comparison stops before firmware startup and linking.

A 4,073-byte local exceeds the firmware budget but still allows
the selector to emit the remaining routines, helpers and data.
With a local of 2³² − 63 bytes the frame exceeds the address
limit. All four readers must match the refusal and emit no assembly.

At `7858863e5` all four readers matched Ada on 1,164 requests.
Fifteen exceeded the address limit and 1,149 produced object pairs.
Each profile used the same 77 programs at none, size and speed.
M7 with FPv5-D16 also ran three programs for floating register
clobbers, VFP operations and square root with fused multiply-add.
The table counts each object once per pair. The last column
counts programs whose object bytes changed between size and speed.

| Core | Object pairs | Relocations | Trap sites | Object bytes | Size and speed differ |
|---|---:|---:|---:|---:|---:|
| M0 | 228 | 469 | 159 | 314,528 | 13 |
| M3 | 228 | 388 | 159 | 298,308 | 29 |
| M7 | 228 | 388 | 159 | 298,308 | 29 |
| M7 with FPv5-D16 | 237 | 262 | 159 | 299,284 | 29 |
| M33 | 228 | 388 | 159 | 299,104 | 29 |
| Total | 1,149 | 1,895 | 795 | 1,509,532 | 129 |

## Firmware startup and placement

On Linux x86-64, in the development shell after a debug build,
give the [comparison](../../compiler/landin/firmware_cases.py)
a fresh directory on a filesystem that permits execution.

```sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
python3 compiler/landin/firmware_cases.py "$refine" "$(mktemp -d)/firmware"
```

The [Landin writer](../../compiler/landin/firmware) takes the
regions and section assignments of a boot description, a handler
per bound slot, the item placements and the names of the entry and
runtime symbols. It chooses the executable region for an SRAM load
and derives the vector address, stack bounds and space available to
code, static data and the whole SRAM image. The same selection
drives the linker script and reset's copy and clear loops. Loading
into SRAM drops the RP2040 flash stage but preserves the reset
stages for power supplies and watchdogs.

On Cortex-M the writer selects the reserved, unhandled and bound
slots and emits reset with the selected cache and floating point
setup. On RV32 it writes the entry jump, trap frames, exception
recording, Hazard3 external dispatch and CLIC table. An out-of-range
jump to a naked handler needs a landing in the destination region
to restore the temporary register. With prepared stacks both cores
save and clear the interrupted limit and restore it on return.

The harness reads the literal directives in the shipped descriptions.
It gives the [probe](../../compiler/landin/firmware_probe/main.ldn)
the corresponding typed facts and the bindings of the small program
it writes. Both Linux executables and both Python translations must
agree before linking. Translating this closure exposed two missing
cases in the bootstrap. An assignment inside a linker-script string
is part of the argument to the writer. An array initialized with
repeated immutable records can replace one element independently
of the others.

The first build uses Ada throughout. In the second, a private adapter
compares and substitutes the Landin startup assembly, boot stage
directives, item sections and generated script before invoking the
same assembler and linker. For non-debug Cortex-M builds the separate
Thumb selector also compiles the interrupt routine from source.
The two builds share the Ada driver, description validation, remaining
routine and datum bodies, the description's naked stage body, object
sealing, ESP packaging and reports. The driver has no Landin dependency.

Compare the assembly, objects, scripts, ELF files, maps, symbol tables,
stack reports, firmware figures and ESP application images. Check the
Landin limits against the report and the linked stack symbols.
For a custom script retain the linker's output even if the driver
refuses to publish it. Landin checks the RP2040 checksum and the
RP2350 IMAGE_DEF words and location from the linked sections.
The last 20 bytes in the first 4 KiB fit exactly. Putting the
block at offset 4096 exposed a missing Hazard3 check in Ada.
The entry jump and the image block now receive separate checks.

At `8b93e6e9e` all four readers agreed on the 18 descriptions
in both layouts. The two references, seven device descriptions
and nine emulator descriptions produced 34 matching linked pairs.
The micro:bit and SiFive E descriptions with read-only data in
RAM both lack writable executable memory and refused an SRAM
load. The 34 images also matched the compiler at `c54aa5c27809`.

Including controls, 51 pairs matched and 16 requests were refused.
The controls vary the instruction level, debug lines, prepared
stacks, archives, named sections and custom scripts. They exhaust
flash and SRAM, overlap the stack, overflow SCRATCH_X by eight
bytes, shorten the reserved stack, corrupt boot2 and move or
change the architecture of either core's image block. The independent
ROM checks covered 13 linked sections, including the refused images.

## Firmware debugging and execution

On Linux x86-64 use the development shell, a release build and the
[pinned emulator tools](../../environments/cortex-m/README.md).
Give each comparison a fresh output directory on an executable filesystem.

```sh
out=$(mktemp -d)
LANDIN_BUILD_MODE=release ./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
python3 compiler/landin/firmware_cases.py "$refine" "$out/placement"
python3 compiler/landin/firmware_execution.py "$refine" "$out/run" \
    --tools "$HOME/.cache/landin/cortex-m"
```

The [execution comparison](../../compiler/landin/firmware_execution.py)
feeds the private compiler the application source. It checks the
optimized IR before selecting instructions. The separate firmware
writer takes description facts as in the placement comparison above.
For the M7 description the reader gets a blank line in place of
the import so the application's source coordinates stay fixed.
Tags 64120 through 64106 select Thumb line information, and 64105
through 64097 select RV32 line information. After the source request
come the compilation directory and the ordered description file names.
RV32 also takes the region lengths, including for the plain builds
at 64096 through 64088. They bound the reach of local jumps.

Each reader runs as a Linux x86-64 program, an arm64 program under
QEMU and two Python translations. The four results must agree.
The harness joins the preamble, reset and vector code, routines,
helpers, data and debug sections. It checks all that text against Ada
and supplies the Landin assembly and linker script to GCC. The driver
still supplies the source identity, runs the tools and reports the
result. Both builds use the same path. Compare the assembly, objects,
ELF images, maps, scripts, symbol tables, stack reports and firmware
figures byte for byte or, for the firmware figures, by JSON value.
Check selected frame and stack sizes and the margin against the
line build's stack report. Check limits against the linked symbols
and firmware report in both builds.

The matrix crosses five Thumb profiles and three RV32 levels with
none, size and speed, boot and SRAM, and plain and line builds.
The program calls a nine-argument C function that calls back into
Landin. A supervisor call or machine timer interrupt increments the
result. One version reads a slice inside a record, an atom and a
floating-point value. A second version on M0, hard-float M7 and
RV32IMAC prepares a stack and resumes the original stack from it.

QEMU runs the M0 boot image on the micro:bit and its SRAM counterpart
on the MPS2 M3, whose vector table can move. It runs the hard-float
image on the MPS2 M7 and all three RV32 builds on SiFive E. The
exercise uses instructions that machine implements. For SRAM the
debugger acts as loader and installs the entry state. GDB checks the
callback, interrupt cause and return, stack restoration, result and
faulting PC in both modes. With lines it also checks the source rows,
the call chain through C, the interrupt trampoline on RV32, and either
the bindings or the unwind to `landin.stack_start` on the new stack.

For Thumb the loaded bytes and layout must also agree with and without
lines. RV32 can retain loads across debug labels and stores to frame
slots, so the two modes can differ in size. Each mode must reproduce
Ada's image and both must give the same observations. These emulator
runs do not establish physical board behaviour.

At `339a8dd01` all 132 linked pairs matched Ada. Of 96 debugger
sessions, 48 ran from SRAM and 36 exercised the stack switch.
The 42 Thumb comparisons between plain and line builds had identical
loads. All 24 RV32 comparisons differed in loaded bytes. For example,
the RV32IMAC boot build of the bindings program at `none` used 3,388
bytes of code without lines and 3,492 with them. Both returned to
the trap with the result 63. The fibre program produced 61.

The placement comparison matched 55 linked pairs and 16 refusals.
Four new controls across the two reference profiles cover the call
to a panic handler on entry return, alignment, a shared read-only
section retained by one of its contributors and a named BSS section.

## Xtensa and ESP images

Use a fresh output directory and the same locked installation as the
[Xtensa emulator lanes](../../environments/xtensa/README.md). Run from
the repository root in the pinned Linux x86-64 environment after
building the debug compiler.

```sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr xtensa_reference.adb
python3 compiler/landin/xtmachine_cases.py --reference "$out/ada/xtensa_reference" \
  --refine "$refine" --output "$out/machine"
python3 compiler/landin/xtensa_cases.py "$refine" "$out/images" --tools "$TOOLS"
python3 scripts/compare_images.py "$out/images/ada" "$out/images/landin"
python3 compiler/landin/esp_cases.py "$refine" "$out/devices"
```

The machine comparison gives Ada and Landin the same logical words,
labels and home widths. Both compute the frame inputs and select native
instructions. It also exercises the full register bank directly.
The 26 cases cover cycles in argument and result transfers, values live
across a call, narrow spills, distant addresses, fallback, comparisons
folded into branches and the limits for short jumps. Native x86-64
and arm64 readers and their two Python translations must all agree.

The linked comparison starts with source. Landin emits checked and
wrapping word arithmetic, calls, branches, module data, line information
and the device's naked preparation stage. The profile supplies region
and interrupt facts separately. Landin emits the window vectors, reset,
dispatch, trap storage and linker script. The driver adapter checks
every byte of the replacement inputs before passing them to GCC.
Both builds use the Ada driver for linking, caller identity, contract
checks and reports. The selector independently reports frame and stack
bytes. The firmware writer computes capacities, stack addresses and the
vector base. Compare all of them with the linked symbols and reports.

The two reference maps and two device maps each run in boot and RAM
layouts at all three optimization objectives. The reference program
raises software interrupt seven through a windowed peer. Its handler
acknowledges the interrupt and increments 42 to 52. A second program
uses six register arguments and takes a different branch on each chip.
Its wrapping sum crosses the unsigned word boundary. A third computes
a signed product, quotient and remainder with negative operands.
Check the result, trap count and stack guard with QEMU. Four further
links retain Ada's stack intrinsic lowering and replace startup, the
window save and restore helpers and the linker script. Arbitrary IR
operations and inline assembly operands outside this comparison still
rely on the production backend.

The ESP comparison builds an application image from each boot ELF on
both reader architectures, compares the bytes and report with Ada and
reads the result back. Controls change the header, load addresses,
payload, padding, checksum and digest. The warm loader's offline check
accepts each device's RAM ELF only on its own map. The physical checks
of boot, warm entry, timing and ROM refusal belong to the batch.

All 40 pairs had identical assembly, linker scripts, ELFs, symbols
and stack reports. The eight application images matched too. The
ordinary boot images measured 4,560 bytes on ESP32 and 6,240 on
ESP32-S3. The prepared versions measured 5,488 and 7,184 bytes.
Both reference RAM layouts allowed 32,768 bytes of instruction SRAM
and 12,288 bytes of data SRAM. All 26 reference executions preserved
the stack guard with no trap. Twelve returned 52 after the interrupt
and the other fourteen returned 42.

The separate locked emulator lanes ran the production compiler on
the simulator memory map. Each chip accounted for 6,217 cases across
three shards, with 5,870 executions, 305 source refusals, 32 target
restrictions and ten image limits. All 17 control images on each
chip matched those from the starting compiler.

## WebAssembly modules

Build the debug compiler first. From the repository root in the pinned
Linux x86-64 environment, use a fresh output directory and install the
engine tools where the two Python runners and Node can find them.
The downloaded Node and Chrome binaries need a Linux ELF loader and
the browser's shared libraries. On a host that supplies these engines
itself, use its Node on `PATH` and set `CHROMIUM` to its browser.

```sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/wasm_cases.py "$refine" "$out"
python3 scripts/wasm_tools.py "$out/tools"
export PATH="$out/tools:$PATH" PYTHONPATH="$out/tools"
export CHROMIUM="$out/tools/chrome-headless-shell-linux64/chrome-headless-shell"
python3 compiler/tests/wasm.py "$refine" "$out/compile"
python3 compiler/tests/wasi.py "$refine" "$out/compile"
python3 compiler/tests/browser.py "$refine" "$out/compile"
```

The comparison builds a private copy of the Ada compiler with the body
in `compiler/landin/wasm_reference/`. Instead of emitting a module it
writes facts from the verified unit. Ada supplies the optimized blocks
and operands, frame offsets, type and storage layouts, initializer
values, atom ranks, address exposure, retained evidence and panic sites.
It still checks source restrictions and import signatures.

`compiler/landin/wasm/` assigns table slots in item order, places evidence
and static storage, groups nonzero bytes into segments and emits copies
for repeated data. It assigns imported functions before definitions and
interns signatures on first use, including those used only by indirect
calls. It allocates typed locals, selects instructions and assembles
the sections. A routine returning a callback returns one table index.
If it can fail, it returns a status and writes the index through a result
pointer on success.

Freestanding modules define fixed memory and export `landin_main` when
there is an entry. WASI commands export `_start` and pass the result to
`proc_exit`. Browser modules import shared memory, describe its initial
size in `landin.pages` and let the host initialize passive data once.
Workers enter with their own stack bounds and thread storage. The tests
use the existing host implementations.

The probe takes one trusted request per process. Its input and output
buffers each hold 64 MiB. Its fixed workspaces and private input format
belong to this comparison. The adapter implements the engine tests'
`compile -o` calls and compares refusal codes. It does not reproduce
diagnostic prose or build reports.

The native x86-64 writer, arm64 writer under QEMU and both Python
translations matched Ada on 45 modules. The 15 inputs at each of
three optimization settings include libraries without an entry,
callbacks with and without declared errors, packed data and a bounds
trap. Each translation repeated byte for byte. All four writers refused
truncated and trailing input and an image that overflows linear memory
once the stacks are reserved.

For the engine runs, the second compiler uses the x86-64 writer. Each
runner compares the complete module with Ada before it executes the
Landin output. This also checks the order of imports, exports and
sections.

Wasmtime and Node ran 1,332 freestanding fixtures. Both compilers
refused 304 as expected. The plan excludes two page protection tests.
Another 23 generated cases checked the decoder limits, ABI parameters,
repeated entry, trap markers and numeric boundaries. Wasmtime ran
1,461 WASI cases with 181 exclusions under the WASI plan.
Node and Chromium both passed all 18 browser cases, including
nested Workers, reuse, join order and the distinction between shadow
stack exhaustion and an engine stack trap.

## Toolchain plans

At `27ad676013eb`, the Ada bodies and specifications under
`compiler/ada/src/platform/` span 5,266 lines. The native tool runner
accounts for 1,172 of them. The 29,266 lines under `driver/` include
7,212 in `Landin.Driver` itself and 3,047 in the three
`Landin.Build_Reports` children. The toolchain package adds 1,262
lines under `backend/`. We can check its choices before a host
looks up an executable or opens an output file.

From the repository root in the pinned Linux x86-64 environment,
build the debug compiler and choose a new output directory.

```sh
./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/toolchain_cases.py "$refine" "$out/results"
```

The [Ada reader](../../compiler/landin/toolchain_reference.adb)
enumerates the feature levels for 14 targets. The
[Landin planner](../../compiler/landin/toolchain/selection.ldn)
takes a checked target and level, paths, flags and ordered library
and directory lists. It writes each argument into caller storage
with a terminating zero byte. The caller discards the vector on
failure. The [probe](../../compiler/landin/toolchain_probe/main.ldn)
adds one zero byte after each vector so the reader can distinguish
empty lists from missing results.

Both Python translations, the native x86-64 program and arm64 under
QEMU matched Ada on 244 requests across 43 target and level pairs.
The comparison covers candidate order, installation advice, child
settings, linked image names, library filenames, assembly, linking
and Darwin debug packaging arguments. WebAssembly has no candidate,
even with a named driver. The controls refuse a truncated field list,
an embedded zero, invalid static links and an output area one byte
short. An exact fit reproduces every byte.

The Linux and Windows links use Ada's assembly for the runtime fixture
`constant-return-exits-with-its-code`. Python invokes the tools twice
in the same directory, first with Ada's vectors and then with those
from the x86-64 Landin build. All ten pairs produced identical images.
Static and libc programs returned 42 with empty streams on Linux
x86-64 and under QEMU on arm64 and RV64. On Windows x86-64 and arm64
the two paths use MinGW and MSVC-target Clang. Both cross links use
LLD and MinGW import libraries. Execution and the Microsoft linker
with the Windows SDK still need native Windows tests.

Five firmware pairs reuse Ada's assembly and script. The raw objects,
maps and linked images matched for Cortex-M0, STM32H753 with hard
float, RV32IMAC, ESP32 and ESP32-S3. With no tools on the search
path, the ESP32-S3 diagnostic used to name the correct missing driver
but recommend installing the ESP32 driver. The advice now uses the
same level as candidate selection. Both Xtensa builds check that
refusal before running the tools.

The private comparison still relies on Python for process creation
and on Ada for program assembly and firmware inputs. It does not
exercise a Landin host adapter, publication transaction or complete
driver. Those comparisons remain prerequisites of the switch.

## Host files and snapshots

From a pinned Linux x86-64 shell, use the debug compiler and a fresh
output directory on a filesystem that permits execution.

```sh
./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/files_cases.py "$refine" "$out/results"
```

The [filesystem interface](../../compiler/landin/files/files.ldn)
takes byte strings and caller-owned output space. A snapshot read
returns the identity of the open file with its bytes. The loader
appends the name, text and line index to the source table and keeps
the identity at the same index. When the table fills, the loader
closes any lease it just obtained. A successful update read gives
the caller a lease to close after replacing the bytes or abandoning
the change.

The [overlay](../../compiler/landin/files/overlay.ldn) borrows the
editor's current buffers. An unsaved file can appear through an
alias of its parent directory. An edited buffer can hide an existing
file through a hard link. Neither read supplies a disk identity.
A read-only overlay now refuses replacing renames in Ada too.

The [native adapter](../../compiler/landin/native_files/native.ldn)
calls the same C platform primitives as Ada. The comparison tests
the two bindings and their callers. It cannot independently establish
the correctness of the shared primitives. The [fake](../../compiler/landin/files_probe/fake.ldn)
models the comparison tree in memory and injects read and write
failures. The Landin programs at `none`, `size` and `speed` matched the
[Ada probe](../../compiler/landin/files_reference.adb) on both hosts.
The runner retains each transcript in the output directory.

On Linux the runner checks the order of 306 names against a byte
sort. Two races change the file during an update. One writes new
bytes through a hard link. The other renames a different file with
the same bytes over the original. Both updates fail with the same
diagnostics as Ada. A signal interrupts a third replacement. The
runner checks the surviving files, modes and links and looks for
temporary files. The Landin probe compares open descriptors and heap
use before and after the operations, including short output buffers
and a full identity table. Process execution and the transaction
that publishes several outputs remain separate comparisons.

## Child processes and streams

From the pinned Linux x86-64 shell, use a fresh directory on a
filesystem that allows execution.

```sh
./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/process_cases.py "$refine" "$out/results"
```

The [runner](../../compiler/landin/processes/processes.ldn) asks the
toolchain planner for candidates and settings. It selects the first
available executable. A missing tool, a failed launch and an exit
with status 17 give three distinct results. The [native adapter](../../compiler/landin/native_processes/run.ldn)
pins the working directory, rewrites private arguments, supervises
the child and releases the captures. The caller supplies space for
the two streams. A short buffer reports exhaustion after cleanup.

The [comparison](../../compiler/landin/process_cases.py) ran 41 cases
against the [Ada runner](../../compiler/landin/process_reference.adb)
at `none`, `size` and `speed`. It retains both streams of each probe.
The probes share the bootstrap's C primitives for spawning, waiting,
cancellation, capture files, byte channels and resource counters.
The comparison covers the bindings and the policy above them.
It cannot detect a defect common to both uses of a primitive.

A child reports its arguments and environment, checks its private
working directory and leaves a file there for cleanup. Captures
include NUL bytes and a 70,001-byte write. Attached runs report
signal names and numbers. One sends termination to its parent and
waits for the forwarded signal. Timeout and cancellation runs leave
a lock held by both child and descendant until the group stops.
The probes check for surviving children, open descriptors and
temporary directories. The Landin probe also checks heap use.

The first SIGPIPE comparison found that Landin startup had ignored
a signal whose default the child needed. Startup now records when
it changed SIGPIPE or SIGCHLD. The adapter temporarily restores the
inherited policy, including refusal to start a child whose status
would be discarded. The cases exercise default and ignored signals.

Injected failures include a second capture refused, a failed wait
with and without ownership of the child, a read followed by a failed
close, two failed closes and refusals on every channel operation.
Resource tests check the units and field order with fixed samples
and compare monotonicity on live counters. Assembly, linking and
publication through this runner remain separate work.

## Assembly, linking and publication

The [link stage](../../compiler/landin/linking/build.ldn) takes a
checked plan, absolute input and search paths, and the caller's
protected snapshots. Firmware also needs its profile and derived
script. The [publication group](../../compiler/landin/publication/group.ldn)
keeps the previous files until every new output has passed validation
and installation. The native adapters share the Ada compiler's C
primitives. These comparisons test the bindings and the decisions
above those primitives. Ada still runs the production driver.

From the pinned Linux x86-64 environment, use a fresh output directory
on a filesystem that permits execution.

```sh
./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/toolchain_cases.py "$refine" "$out/plans"
python3 compiler/landin/link_cases.py "$refine" "$out/links"
```

The [comparison](../../compiler/landin/link_cases.py) runs the Landin
code at `none`, `size` and `speed`. Ada supplies assembly and the
reference plans. Static and libc links produced identical images
and returned 42 on Linux x86-64 and under QEMU on arm64 and RV64.
MinGW and MSVC-target Clang cross links matched on Windows x86-64
and arm64. A separate debug build matched the Ada driver's executable
and PDB. A failed MinGW link can leave a partial image with an extra
`.exe`. The stage moves it under the reservation before cleanup.

Cortex-M0, STM32H753, RV32IMAC, ESP32 and ESP32-S3 matched the Ada
driver on the object, linker script, map and ELF bytes. Both ESP
images also matched after readback. The [object and image checks](../../compiler/landin/linked_firmware_cases.py)
exercise the five contract fixtures, foreign sections, boot stage
checksum, image block and malformed inputs.

The [response reader](../../compiler/landin/responses/expand.ldn)
keeps the identities of the files it reads. The cases include nesting,
hard-link cycles, quotes, literal arguments and expansion limits.
Five simulated assembler failures compare the locations and messages
with the Ada driver. A numbered line that has no unique block leaves
the tool's output intact. The input checks cover nested assembly,
script and library aliases, driver lookup and 8,200 references to
one include. The scanner remembers the path and kind before reading
it again and the identity before following further references.

The planner accepts a narrower input domain than Ada's argument
builders. The driver requests static linking only on Linux and passes
an object only for Darwin debug packaging. It supplies nonempty
directory and library names. The comparison checks that the Landin
stage refuses static requests for Windows and firmware, object input
on Linux and empty list entries before starting a tool. These cases
test the stage boundary and make no claim of equal argument vectors
outside it.

For a group of four files the [Ada transaction](../../compiler/landin/publication_reference.adb)
and Landin both ran a successful publication and 32 interruptions.
Each output saw a refusal and a termination signal at preparation,
validation, capture and installation. The comparison checks the old
bytes, modes and file identities, and looks for surviving staging
directories. Four failures while discarding prior files left the
complete new set installed with the affected prior copy available
for recovery. Other cases include missing tool products, cancellation
during assembly and linking, and a concurrent edit to the destination.

### Native link comparisons

The [native runner](../../compiler/landin/link_native.py) packages
assembly and the two sets of arguments for another host.

```sh
python3 compiler/landin/link_native.py --prepare windows "$refine" \
    "$out/plans/reference/toolchain_reference" "$out/plans/x86_64" "$out/windows"
python3 compiler/landin/link_native.py --prepare darwin "$refine" \
    "$out/plans/reference/toolchain_reference" "$out/plans/x86_64" "$out/darwin"
"$refine" compile --target=darwin-arm64 --root=. --library=. --link=libc \
    --emit=asm compiler/landin/link_probe -o "$out/darwin/link.s"
cp compiler/ada/src/platform/landin_{file_identity,format_replace,executable,publication,tool_process,channel,resource_usage}.c \
    compiler/ada/src/platform/*.h compiler/landin/link_probe/inject.c "$out/darwin/"
```

On Windows x86-64 run `python link_native.py` in the copied Windows
directory. Supply the two Clang paths with `--mingw` and `--microsoft`.
Python launches both plans there. Each pair produced identical PE
files and returned 42 with llvm-mingw and with Microsoft's `link.exe`
and Windows SDK. This checks native links, without porting the POSIX
host adapters to Windows.

On an arm64 Mac run these commands in the copied Darwin directory.

```sh
/usr/bin/clang -O2 -Dlandin_publication_step=real_landin_publication_step \
    -Dlandin_publication_open=real_landin_publication_open -c landin_*.c
/usr/bin/clang link.s inject.c landin_*.o -o probe
python3 link_native.py --faults
```

The Landin adapter ran Apple Clang and `dsymutil`. The object bytes,
disassembly, DWARF information and line tables matched the Ada plan.
Each executable returned 42 and its UUID matched its verified bundle.
The raw executable records the object's timestamp and path, including
the private stage name, so its digest differs. Twelve interruptions
during capture and installation restored the prior executable,
object and dSYM tree.

## Build reports and source maps

The [native observer](../../compiler/landin/report_probe/main.ldn)
takes the verified unit from the Landin comparison reader. It reads
the optimizer's decisions in discovery order. The
[build report](../../compiler/landin/build_reports/evidence.ldn)
groups copies by caller and keeps each caller's decisions in order.
The [source rows](../../compiler/landin/build_reports/origins.ldn)
name generic instances by their templates and explain each dispatch
that still reads an evidence table, at the original call's line and
column even after inlining.

Run the comparisons from the pinned Linux x86-64 environment with
the cross tools available. Use a fresh directory on a filesystem that
permits execution.

```sh
./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/report_cases.py --refine "$refine" "$out/reports"
python3 compiler/landin/stage_reports_cases.py --refine "$refine"
python3 compiler/landin/stack_reports_cases.py --refine "$refine"
python3 compiler/landin/firmware_measure_cases.py --refine "$refine" "$out/firmware"
python3 compiler/landin/report_publication_cases.py --refine "$refine"
```

The [build comparison](../../compiler/landin/report_cases.py) keeps
the input, both outputs and the pipeline trace for each paired build.
Ada supplies the machine counts, nominal placements and emitted bytes
before the identity record. Landin derives the source digests, item
names and spans, specialization and copy rows, remaining evidence
calls and map. The two outputs matched byte for byte in 29 builds.
Seven use the same target-independent return of a constant with
different machine facts. The others exercise generic calls, erased
dispatch and callers in two files on Linux x86-64.

Another 16 [map comparisons](../../compiler/landin/build_reports/map.ldn)
cover all 14 targets, caller-only and debug selection, CRLF and
non-UTF-8 path bytes. A build ID binds the file rows to the original
emission. The assembly digest covers the published bytes, including
the native comment and any Mach-O, Windows or firmware identity
section. WebAssembly keeps the ID in the sidecar alone. The observer
also retries a short native write with the same digest cache.

The [stage comparison](../../compiler/landin/stage_reports_cases.py)
supplies events, counts and a deterministic meter. Nine reports matched
the Ada driver, including an early target refusal, a missing input,
a parse failure and a resolution failure. The
[stack comparison](../../compiler/landin/stack_reports_cases.py)
supplies call and address facts from each program and frame and stack
figures from the backend. It compares the graph's depths, openings
and paths on 14 targets and the panic handler's fit on prepared and
ordinary stacks. Both comparisons run the Landin code at all three
optimization settings.

The [firmware comparison](../../compiler/landin/firmware_measure_cases.py)
matches limits and linked measurements on 13 profiles in both boot
and RAM layouts. It runs the reader on x86-64 and under QEMU on arm64.
The reader accounts for load extents, boot records and archive members
and reports the first fault in a damaged image or map. A partial
section directory can still contain every field needed to measure
the boot stage. Measurement checks each field it reads independently
of the linker's stricter contract check.

The [publication comparison](../../compiler/landin/report_publication_cases.py)
uses disposable Linux files. It compares the status and the files
replaced or preserved in 21 cases and injects 25 failures, from
preparing a stage to removing the saved files. A failed compilation
can still publish its stage report. A failure installing that report
rolls back the other artifacts. The comparison also moves a source
after reading it to check that its identity still protects it.
Ada continues to drive production builds.

## Independent compiler driver

The [native entry](../../compiler/landin/native_driver/main.ldn)
passes arguments, stream buffers, a filesystem, a process runner, a
publication adapter, meter, byte channel and allocator to the [driver](../../compiler/landin/driver/arguments.ldn).
The Ada compiler builds the executable. Once started, it reads Landin
source and runs the Landin stages directly. Only the platform primitives
used by the host probes need a C archive. The test runner builds that
archive in the output directory.

Run this comparison from the root of a fresh, disposable checkout
in the development shell on Linux x86-64. The output directory must
be new. Some negative fixtures ask for assembly without an output
path. If the driver accepts one by mistake, it can leave `a.s` and
`a.s.sources.json` in the harness working directory, `compiler/ada/`.

```sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/driver_cases.py --refine "$refine" "$out/pairs"
```

The [runner](../../compiler/landin/driver_cases.py) also accepts
`--build-only` or `--driver PATH` to reuse an executable. Each case
keeps the expanded test inputs, original command arguments, both
streams, exit status, reports and products. The two invocations use
the same absolute working directory in turn so the debug information
can match byte for byte. The runner retains the original timing files
and replaces only processor time and peak memory in the comparison.
It checks that private run directories and publication stages disappear.

The 71 pairs matched on two Linux x86-64 hosts, one with the release
Ada compiler and one with the debug compiler. Cases include a root
and an imported module, a configuration override, response files,
syntax and name errors, partial stage reports, static startup, program
output, a trap, a C peer and dry runs. A substitute linker reads a
marker from the environment, writes a partial image and either exits
with status 17 or signals the driver. Both drivers preserved the prior
image. Other cases alias a source or response file, collide two output
paths or name a missing parent directory.

The [stack projection](../../compiler/landin/stack_projection/render.ldn)
walks the emitted program's IR. It uses the actual frame sizes and
deepest outgoing arguments. The pairs include indirect calls, recursion,
erased dispatch and a stack switch. Linux x86-64 and Arm64 assembly
and reports are compared with optimization off, for size and for speed.
The Arm64 comparisons check emitted bytes on x86-64. The
[source map writer](../../compiler/landin/build_reports/map.ldn) now
advances both output cursors only when the identity write succeeds.

The trial handles one source file or entry module per invocation.
Its workspace holds up to 257 source records, 4 MiB of source bytes,
262,144 syntax nodes, 2,048 IR items, 32,768 slots and 131,072 IR
instructions. The scanner reuses its 262,144 token slots between
files. The largest indexed frontend tables live outside the private
512 MiB stack. Other fixed limits can be reached first. A `syntax.no_room` failure alone does not say
which table or internal check stopped the build.

Four cases check a small program importing `core/text`, `core/io`,
`core/math` or `hosted/blocking`. Eleven run single files from the
runtime fixtures with just the library root. Matching the result
includes matching a failure when the file needs another import root,
link input or program argument. Additional pairs pass actual arguments
to the binary trees and hosted system programs. The Linux entry must
read the initial process stack before any frame is pushed. Other pairs
check L0326 before a trap with and without forced colour, and
the refusal of `check --emit=asm`. A fallthrough recovery of a call
whose value is needed must supply a value. A static link follows the
methods a reachable routine projects from its evidence table, leaving
an unused method's C import out of the link requirements.

### Shared fixtures with the independent driver

To run the [fixture launcher](../../scripts/fixture-compiler.sh) on
the same host, install the trial under a temporary prefix. This also
exercises library discovery relative to the executable. Run each
command separately so a failure in one comparison leaves the other
result available.

```sh
mkdir -p "$out/prefix/bin" "$out/prefix/lib"
ln -s "$PWD" "$out/prefix/lib/landin"
cp "$out/pairs/independent" "$out/prefix/bin/refine"
./scripts/fixture-compiler.sh "$refine" --all
./scripts/fixture-compiler.sh "$out/prefix/bin/refine" --all
```

The launcher uses fixture metadata, including extra source roots,
program arguments and C peers. Its `--all` scope is FILTERED to shared
fixtures on the native host. The internal compiler suites are separate.

The earlier Linux x86-64 runs used the debug Ada compiler at `98b131cfda2e`
and the separate Landin driver at `a1190e633bd1`. The shared fixtures,
harness and Ada sources were unchanged. The Ada run passed all four
groups with 37,617 checks. The Landin run failed all four with 32,953
checks. A compiler failure can prevent later checks from running.

| Launcher group | Ada | Landin |
| --- | ---: | ---: |
| Positive emission | 296 of 296 passed | 288 of 296 passed |
| Recorded expectations | 0 fixtures differed | 778 fixtures differed |
| Runtime and ABI execution | 1,616 of 1,616 runtime and 57 of 57 ABI passed | 1,268 of 1,616 runtime and 43 of 57 ABI passed |
| Other native negative fixtures | 0 of 758 differed | 158 of 758 differed |

The recorded differences include 724 negative, 14 positive and 40
end-to-end fixtures. Across both negative groups 116 fixtures returned
zero where rejection was required, including
`variant-match-array-binding-not-enabled` and `stack-handler-opens-its-graph`.
The pinned diagnostic codes differed for 406 negative fixtures. These
counts overlap. Some recorded commands also request unsupported targets.

The first Landin run at `8327b79ce` passed 287 positive, 895 runtime and
34 ABI fixtures. Failures then included unsupported lowering in
`declaration-text-operands`, a checker trap in `codec-cross` and workspace
or internal limit failures. The [later comparison](#independent-abi-execution-and-fixture-parity)
repeats all four groups after the fixes.

### Comparing all negative reports

With the Landin driver at `c85fd4e46`, the negative comparison on
Linux x86-64 covered 854 recorded and 758 unrecorded fixtures. Each
driver passed 10,526 checks in the FILTERED launcher run. The two
drivers produced the same status, ordered codes and combined output
bytes on all 1,612 inputs. This includes the 116 programs previously
accepted in error. All eight compilation refusals preserved prior
products, including `stack-handler-exceeds-margin` and
`stack-handler-opens-its-graph`. The 71 driver pairs also matched.

For the negative comparison alone, use the same prefix and select
every recorded negative and every other negative for Linux x86-64.
Use the same checkout for the harness and the library symlink.
Pointing the symlink at a second checkout can add L0016 even when
the files have identical contents. The commands below use Bash.
Give each comparison a fresh output directory.

```sh
mapfile -t selection < <(PYTHONPATH=compiler/tests python3 -c '
import fixture_meta
for m in fixture_meta.discover(["negative"]):
    if m.get("expect") or m.applies_to("linux-x86-64"):
        print("--fixture=" + m.label)')
./scripts/fixture-compiler.sh "$refine" "${selection[@]}"
./scripts/fixture-compiler.sh "$out/prefix/bin/refine" "${selection[@]}"
python3 compiler/landin/driver_cases.py --refine "$refine" \
    --driver "$out/prefix/bin/refine" --negative-products "$out/products"
python3 compiler/landin/driver_cases.py --refine "$refine" \
    --driver "$out/prefix/bin/refine" --negative-streams "$out/reports"
```

The report comparison installs each executable at the same path in
turn. It saves the arguments, status and combined output for each
fixture. It compares the reports using the harness's rule for line
numbers outside the fixture. The product check runs each rejected
compile twice per driver with an explicit destination. An empty
directory must stay empty. In the second run the prior output and
source map must keep their bytes and file identities.

### Positive emission and recorded commands

The Linux x86-64 comparison at `be9e222f0` selects 296 native positive
emissions, 14 recorded positive commands, 51 recorded end-to-end commands
and the 1,612 negatives above. Each driver passed all 12,426 checks
in the FILTERED launcher run. This includes recordings for other targets.
At `792ad39bda35` the independent driver failed five emissions and
disagreed with two positive and 35 end-to-end recordings.

The launcher requires fresh assembly and the fixture's ordered diagnostic
codes for a native positive. The separate product comparison saves both
drivers' arguments, status, streams and output trees. It also assembles
each native output with `cc`, compares the names and kinds of the external
symbols with `nm` and checks each caller map's file table and digests.
It counts identical assembly files separately. The recorded commands
test both refusals and successful plans, including which paths a link
would write or remove. None of the 65 commands left a product behind.

At `f927d975c` the independent driver matched one recording,
`end-to-end/link-library-directory-option-elsewhere`, by skipping
`--check` and rejecting `-L` whenever the command was `fmt`. The
revised parser checks values before command applicability. Thus
`fmt -L` needs a value, while `fmt -L dir` rejects the option before
looking up the directory. This recording tests option handling only.
At that point three separate cases checked that the independent driver
refused valid formatting requests without writing. The [formatting
comparison](#source-formatting-and-exact-fixes) now pairs those requests with Ada.
The `--identify` recording checks the fixed bootstrap identity. Its
target list includes backends the independent driver cannot emit for.

Run these commands after preparing the temporary prefix above. The
library and fixtures must belong to the same checkout.

```sh
mapfile -t selection < <(PYTHONPATH=compiler/tests python3 -c '
import fixture_meta
for m in fixture_meta.discover(["positive", "end-to-end", "negative"]):
    if m.get("expect") or m.applies_to("linux-x86-64"):
        print("--fixture=" + m.label)')
./scripts/fixture-compiler.sh "$refine" "${selection[@]}"
./scripts/fixture-compiler.sh "$out/prefix/bin/refine" "${selection[@]}"
python3 compiler/landin/driver_cases.py --refine "$refine" \
    --driver "$out/prefix/bin/refine" --positive-products "$out/positive"
```

All pairs agreed on status, streams, published paths and external symbols.
Of the 296 assemblies, 295 matched byte for byte. `positive/from-c`
uses different atom numbers, routine order and instruction sequences.
For example, the independent compiler's `source_operand` prefers an
immediate. In `host_alloc` it loads 16 again where Ada copies it from
`%rdi`. In `narrowing` the independent compiler emits a register copy
and a division separately. Ada's `Fused_Form` folds the copy into
`vdivsd` by reading the dividend directly from `%xmm0` instead of
copying it to `%xmm8` first.
The caller map lists the same files and source digests. Its assembly
digest and build identity reflect the respective assembly bytes.
As a separate check, linking each assembly with `cc -nostdlib -static
-Wl,--gc-sections -Wl,-e,_landin_start` discarded unused examples,
including one that requests Raylib. Both programs printed the usage
message and exited 2 with no arguments, then echoed one and two
arguments with exit 0. This exercises the entry point only.

The independent Cortex-M driver also linked the serial example using
the Arm toolchain. The micro:bit in QEMU printed `sum of squares: 385`.
Six links with the generated layouts succeeded again with those layouts
supplied as developer scripts. Eight deliberately failed links preserved
the prior assembly, object, script, map and executable. A separate pair
checks L0507 with two 2,304-byte locals in a 4 KiB stack reservation.
The entry tests compare assembly for a private entry and L0502 source
labels for missing and mistyped entries. Assembly without an explicit
entry and Cortex-M stack reports remain outside this coverage.

The [lowering comparison](#slot-intervals) now includes seven more
single-source positives. Both compiled readers matched Ada on 326
groups at both widths, with 618 units and 34 refusals. The reader
used to exit 2 after checking a module containing only type declarations.
A unit with no instructions now verifies again with zero capacity.
Only a nonempty unit can test a buffer one instruction short.

### Independent runtime execution

The [fixture launcher](../../scripts/fixture-compiler.sh) ran all 1,616
applicable runtime fixtures on Linux x86-64 with each driver. Each
passed 6,972 executions. The 1,404 standard fixtures use `none-off`,
`size-off`, `size-auto` and `speed-auto`. The 212 specialization
fixtures also use `none-all` and `speed-all`. In addition to the default
x86-64-v3 runs, 17 fixtures repeat at v1 and four of those at v2.
The harness checks the requested CPU level, diagnostics, output and
exit status or trap. It supplies the fixture's import roots, link
inputs, program arguments and files. For example, `c-library-directories`
needs the archives the harness builds before invoking the compiler.

Use the temporary [installation above](#shared-fixtures-with-the-independent-driver)
and the release build of the Ada driver. The measured Landin compiler
was built from `21f73830e`. The Ada sources, harness, libraries and
fixtures were unchanged from `9fc6174ee2db`. These runs are FILTERED
to exact selectors. The ABI group in the earlier comparison is separate.

```sh
mapfile -t selection < <(PYTHONPATH=compiler/tests python3 -c '
import fixture_meta
for m in fixture_meta.discover(["runtime"]):
    if m.applies_to("linux-x86-64"):
        print("--fixture=" + m.label)')
./scripts/fixture-compiler.sh "$refine" "${selection[@]}"
./scripts/fixture-compiler.sh "$out/prefix/bin/refine" "${selection[@]}"
```

Including the preceding 1,973 selectors, each driver passed 45,292
checks. The runtime fixtures accounted for 32,866 of them.
The independent runs split the runtime list across 24 isolated
checkouts and the earlier list across eight. Each fixture ran in one
checkout with all its profiles. Start the launcher with the normal
signal dispositions. A shell that ignores SIGINT for background jobs
can pass that disposition to the child in `posix-kill-child`, which
then returns 6 with either driver.

Several failures appeared only in particular profiles. Inlined array
slots could lose the element type of their generic instance. The
verifier, frame layout and measurement passes now use that instance
to recover the element and stride. The x86 emitter preserves both
multiplicands of a fused operation, respects the requested level for
vector instructions, dispatches traps to the selected handler and
clears the frames and outgoing arguments required by D7297.

A workspace refusal could also come from the last step of emission.
With optimization off, `measure-library-text` and `measure-library-linalg`
produced over 9.4 and 8.5 million bytes of assembly respectively. Both
exceeded the old 8 MiB buffer. The independent driver now reserves
16 MiB for assembly. Its syntax, flow and instruction tables also have
larger fixed bounds. These capacities describe the trial compiler.
Larger programs can still exhaust its workspace.

### Independent ABI execution and fixture parity

On Linux x86-64, both drivers passed all four groups of the
[fixture launcher](#shared-fixtures-with-the-independent-driver)
with `--all`. Each run made 37,617 checks. Both used the same release
harness and fixture tree at `7e6ff3193`. The Ada compiler at that
revision built the independent driver from `fafc15ada`. No fixture,
expectation or exclusion changed. These are FILTERED runs of the
shared fixtures on one host. The internal compiler suites and other
hosts remain separate.

| Group | Coverage per driver |
| --- | --- |
| Positive emission | 296 native assemblies |
| Recorded expectations | 854 negative, 14 positive and 51 end-to-end commands |
| Runtime and ABI execution | 6,972 runtime executions and 246 with C peers |
| Other native negatives | 758 refusals |

Of the 57 ABI fixtures, 48 run four profiles each and nine also run
`none-all` and `speed-all`. The harness compiles each to assembly,
links it with its C peers and checks the program's output when pinned
and its exit status or trap. Four fixtures expect a trap in each of
their four profiles.

Before the flow correction, only `r670-noreturn` still failed in the
ABI group. All six profiles stopped at L0343. In
[`deferred`](../../compiler/tests/fixtures/abi/r670-noreturn/program.ldn),
`return` starts the cleanups. They run in reverse order. The
[C peer](../../compiler/tests/fixtures/abi/r670-noreturn/peer.c) sees
`mark(7)` and exit status 42. The deferred call to `stop(42)` prevents
both `mark(99)` and the return to the caller. The checker now tests
for a normal exit only on paths that survive cleanup.
The [flow comparisons](semantics.md#flow-origins-and-escape-checks)
also cover a result left unassigned on such a path and a reachable
return before the cleanup is registered.

The recorded group also invokes `refine --target=synthetic-32 --wat`
directly. A list of individual fixture selectors misses this check.
At `9f4eafa73` the independent driver stopped at the first option
and reported its placement. It now remembers the misplaced option
and checks subsequent options before the command. Both drivers
report `unknown option: --wat` and exit 2. The
[driver pairs](../../compiler/landin/driver_cases.py) also check
invalid values, repeated options and warning controls in that position.

The retained products distinguish execution from byte identity.
All 246 pairs of linked ABI programs had the same global definitions
by name and kind (`nm -g --defined-only`). Of those pairs, 159 had
identical assemblies and executables. For example, in
`auxiliary-from-c` with `none-off`, the independent assembly has an
extra conversion check in `placeholder` and reserves 624 bytes for
`scalar_at` where Ada reserves 608.

Of the 6,972 runtime executable pairs, 3,788 matched byte for byte.
The independent driver also kept assembly and a source map for
`args-help` and `failure-words-every-phrase` in all four profiles.
Ada kept neither for those runs. Each extra map names three files
in `core/big/limbs` and its assembly digest matches the saved file.
The launcher checks the programs' behaviour. It leaves these product
differences for the whole-toolchain comparison.

### Selected fixtures with the independent driver

On the 20 selected fixtures both drivers passed all 346 checks. The
selection includes the eleven runtime inputs above, now with metadata.
The speed profile of `dense-lapack-symmetric-drivers-f64` exposed a
forwarded memory operand whose address needed the old value of the
destination register. An integer product now reads that operand before
writing the result. The size profiles also exercise AVX scalar moves
between two registers, which need a third operand to keep the upper lanes.

To reproduce the selection, pass these arguments in place of `--all`
to each invocation.

```sh
set -- --fixture=negative/r491-match-extra-paren \
    --fixture=negative/r491-public-import \
    --fixture=positive/r491-loop-assignment \
    --fixture=runtime/constant-return-exits-with-its-code \
    --fixture=runtime/add-exits-with-its-sum \
    --fixture=abi/link-symbol-exports \
    --fixture=runtime/core-text-search-everyday \
    --fixture=runtime/benchmark-game-binary-trees \
    --fixture=runtime/fractional-conversions \
    --fixture=runtime/complex-signs \
    --fixture=runtime/filter-fractional-q15 \
    --fixture=runtime/dense-lapack-symmetric-drivers-f64 \
    --fixture=runtime/encoding-utf-3 \
    --fixture=runtime/hosted-system-alone \
    --fixture=runtime/cstring-first-nul-validation \
    --fixture=runtime/any-aggregate-storage \
    --fixture=runtime/checked-negation-traps \
    --fixture=runtime/bitwise-identities \
    --fixture=runtime/hosted-assembly-reaches-no-evidence-entry \
    --fixture=negative/one-line-handler-without-value
./scripts/fixture-compiler.sh "$refine" "$@"
./scripts/fixture-compiler.sh "$out/prefix/bin/refine" "$@"
```

### Installed and contributed commands

At `1f232ae5a1c8`, the Ada units matching `driver/landin-commands*`
and the server, formatting, bindings, dap, devices and splits directories
under `compiler/ada/src` held 37,750 lines. The external command
package took 472. Its boundary is a process invocation. Holding the
tool fixed lets a comparison isolate what each driver looks up, runs
and passes to the tool.

The [independent build](../../compiler/landin/driver_cases.py) reads
the same [list](../../compiler/ada/split-commands.json) and description
format as the Ada build. It generates a Landin source file beside the
native entry with those values, the build identity and the catalogue
explanations and examples. The bootstrap digest checks compatibility
with the four split executables and the installed citations. Record
the Landin source revision and binary hash separately. Build both
executables from the same clean revision in the same pinned shell.
Use the build tree path below so the trial can identify the release mode.

From the checkout root in the pinned Linux x86-64 shell, with a built
Ada compiler and all four split executables beside it, run

```sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/driver_cases.py --refine "$refine" "$out/pairs"
python3 compiler/landin/command_cases.py --refine "$refine" \
    --driver "$out/pairs/independent" "$out/commands"
```

At `f3b478436e` the release Ada compiler built the independent driver
from its full import closure in 29.17 seconds with a peak child RSS of
2,821 MiB. Both builds used that revision in the pinned Linux x86-64
environment. These are observations on a shared host. No translation
or fixed point is claimed.

All 117 driver pairs matched. With `--target=synthetic-32` first,
`--identify` prints the identity, `compile` receives a placement error,
a source receives the missing command suggestion and
`--diagnostics=json compile` receives the placement error as JSON.
The [installation comparison](../../compiler/landin/command_cases.py)
ran 84 pairs through a symlink to one prefix containing spaces. It
compared status, both streams and the contributed tools' call records.
The cases cover exact names, PATH order, empty components, missing
and incompatible tools, code claims, quoting, cancellation, signals,
the ten-second deadline and lookup with each library root alone.
The first run exposed a missing space before a JSON fault offset and
a misleading hosted target requirement for an unscoped platform module.

Review found that the dispatcher guessed a reason from the cursor
when parsing failed. The JSON reader now supplies the reason and byte.
Nine malformed answers exercise both the direct L0695 refusal and the
incompatible listing in help. The comparison also covers 5,000 extra
members and a 1.1 MB answer. Above 2 MiB per answer or 8,192 keys in
simultaneously open objects the independent driver refuses the tool.
These are limits of the trial. The two comparison scripts run by hand.

A separate replay of the reviewer's 277 probes matched 265, up from
239. The twelve differences at that revision involved the built-in
help, explanation and version commands. For example, the trial then
called `help` unknown for `refine help help` and could not explain `L0002`.

A local `scripts/package.sh` archive held the independent driver,
the four Ada commands, the library and citations. Its Nix interpreter
limits where it runs. The extracted driver checked a program importing
`core/text` from a directory without library roots. Both dispatchers produced the same
five files from `devices/toy`, the same four from the ABI fixture
`r440-bindings-generated` and the same site lookup for file 1, line 1,
column 1 of the debugger program. The binding run used Clang's resource
include directory and the test suite's `STDLIB_H` with an empty sysroot.

With the same Ada-built program and adapter,
[the GDB session](../../compiler/tests/dap/session.py) passed 26 checks
and ten more for pause, disconnect, debugger loss and relaunch through
each dispatcher. The four transcripts matched after replacing only the
two session output directory names. These runs establish the boundary
with the existing tools. They do not measure a Landin implementation of
the tools, the language server or the project commands.

### Built-in commands and diagnostics

At `fcd89c3814da`, the two commands [above](#installed-and-contributed-commands)
matched 158 driver pairs and 226 command pairs on Linux x86-64.
The command cases compare status, both streams and tool calls through
one installed path. They cover both ways of asking for each command's
help, the reference, the 162 catalogue explanations, response files,
invalid requests and suggestions. They compare the completion definitions
for three shells and run the Bash function with a contribution, a word
containing a space and an empty final word.

Help and both version formats agree with all four tools installed,
all missing and all reporting another source digest. The version call
logs contain no contribution. The JSON comparison includes revision,
source digest, dirty state, build mode, host triplet and tool paths.
Separate installations exercise missing, unreadable, wrong-format,
mismatched and matching citations. The trial reads up to 8 MiB of
citation data. Short and JSON diagnostics share a limit of 16,384
labels per invocation and 4 MiB for their stored strings. Exceeding
either limit discards the report and returns `no_room`. Human output
does not use this storage.

The driver pairs cover human, short and JSON diagnostics, a verbose
source trace, warning policy order and exact edits for L0326 and L0349.
The driver and stack reports call `json.write_text_lossy`. A source
name containing byte `ff` yields `\ufffd` in the label's `path` and
the original byte in `path_hex`. The [stack report controls](../../compiler/landin/stack_reports_cases.py)
check replacement and escaping together in a routine name.
A denied warning leaves a prior assembly file intact and stops a run.
When the Linux startup library is missing, the driver reports L0500
and keeps the location of a following warning. These samples do not
establish agreement on every repair or external tool trace.

### Source formatting and exact fixes

At `969a8de40`, the independent driver and Ada matched on 161 driver
pairs, including plain `fmt`, `fmt --check` and `fmt --stdout`. The
[editing comparison](../../compiler/landin/format_cases.py) ran another
737 command pairs on Linux x86-64. After the [driver build](#installed-and-contributed-commands)
above, run this from the checkout root with `strace` on the path.

```sh
python3 compiler/landin/format_cases.py --refine "$refine" \
    --driver "$out/pairs/independent" "$out/editing"
```

The comparison copies the 5,360 tracked Landin sources into groups
of up to 64 and checks each directory, rewrites it and repeats the
rewrite. It also runs the 12 examples from the [layout guide](../../docs/format.md)
through standard output and in place. For 87 negative fixtures with
pinned repairs and eight more with exact edits, it compares both human
and JSON check reports before applying the repairs twice. It compares
exit status, both streams, paths, modes, link targets and file bytes.
It checks inode preservation within each tree. The second rewrite and
each report-only operation must leave the tree unchanged.

The remaining cases include overlapping directories, symbolic and
hard links, response inputs, read-only files, invalid bytes and literal
operands after `--`. The drivers update one inode at a time. An injected
I/O error while syncing the first file restores its bytes and allows
the second update. An interrupt at the same point leaves the second
file alone and returns 130. When the reread of a second source fails,
`fix` still writes the repairs from the first pass. With `--check` it keeps
the original report and adds the read failure.

The trial holds at most 257 files for repair. Names and originals
share 8 MiB. Each edited generation has another 8 MiB. A pass records
up to 32,768 edits and shares the diagnostic string and label limits
above. The comparison covers recorded repairs and selected damaged
inputs. [Other damaged inputs](../register/SR-4960.md) can still produce
different reports, recovered trees and edits to closing names.

### Projects and package resolution

At `62cbaa336` the [project comparison](../../compiler/landin/project_cases.py)
ran 89 command pairs on Linux x86-64. The commands agreed on exit
status, standard output and standard error. All nine program runs
matched, including the greeting printed by the program that `init`
wrote. Eight executables matched byte for byte. In the greeting
program, `nm -S` gives a different size for one symbol, `misused`.
It occupies 268 bytes in Ada's build and 256 in the independent
driver's. Both images define the same global symbols with the same
kinds.

A separate review compared 1,434 steps in 310 cases against Ada.
At `581ad8df1`, 143 cases differed. After repair the same probes
matched on exit status, both streams and the filesystem snapshots.
These results cover the inputs compared. The starter image difference
above remains open.

The checked-in comparison now includes a mapped root whose package
the importer never declared. Both drivers refuse it with L0704 and
write no executable. Offline, the marker identifies a vendor directory
that refine wrote. The current lock supplies the tree sums. An older
marker and a changed commit with the same tree both work. A wrong sum
fails, and `fetch --check` also detects a lock outside the canonical
form. A failed lookup of a repository or tag creates no cache
directories. A missing commit gets a report after Git tries the branches
and tags.

The manifest cases check several faults together. Human reports
follow source order. Short and JSON reports follow discovery order,
so a missing program discovered at the end follows the error in a bad
program line. Other cases check an unknown option, a missing entry
point and the usage error for a firmware layout on a hosted target.

Use the [driver build](#installed-and-contributed-commands) above,
then run this in the same pinned shell with Git, nm and strace.

```sh
python3 compiler/landin/project_cases.py --refine "$refine" \
    --driver "$out/pairs/independent" "$out/projects"
```

The two drivers use separate working directories and one set of tags.
Git redirects the example host to local repositories. Each step records
the streams, status and a tree listing with file modes, link targets and
SHA-256 sums. The comparison checks the bare repositories by reference
name and object identity because Git can pack the same objects in
different ways. It retains each program before running it and compares
the global definitions by name and kind. It reports byte differences
separately.

The local builds cover package roots, a cycle, a transitive import,
a nested package and a command-line override of a profile option.
The remote builds cover a fresh fetch, a cached rebuild, an update,
conflicting major versions and a local replacement. The last build
reads the vendor tree with the cache removed. Editing a vendored
source makes the next build fail verification.

An interrupt at the project lock returns 130. The comparison also
injects an I/O error at the lock and at each of three renames in
separate runs. After failure to move the old vendor tree aside,
install its replacement or publish the new lock, the old tree and
lock still agree. A failed `add` restores the manifest. The
[native CLI tests](../../scripts/tests/test_cli_native.py) also cover
an edit during that fetch, links through the staging directories,
simultaneous writers, SHA-256 repositories and a firmware profile.

The driver imports [core/text/paths](../../core/text/paths) for lexical
path joining. Keeping it separate leaves the four debugger workloads'
source inventories unchanged. The firmware check also found four flash
overflows for `runtime/codec-json-shared` at `none/off`. All four reproduced
with the library at `e2550c4e1922`. Sharing the UTF-8 scalar scanner and
keeping lossy quoting out of the strict writer brought the Cortex-M0
reference image from 34,616 to 32,250 bytes of flash. The other three
now use 31,674 bytes on esp32c3, 30,966 on mps2-an505 and 31,418 on
sifive-e. Each has 32,768 bytes available.

The [project loader](../../compiler/landin/projects/graph.ldn) uses the
driver's filesystem and process interfaces. A command has space for
256 packages, 65,536 manifest statements and 128 MiB of retained text
and paths. The implementation uses a separate 64 MiB buffer for file
contents while checking a fetched tree. The driver still uses the
bootstrap compiler to build itself for this comparison.

### Module and project tests

At `920b9e0bd3` the [test comparison](../../compiler/landin/testing_cases.py)
ran 66 pairs on Linux x86-64. The independent driver and Ada agreed on
exit status, standard output, standard error and the arguments each
runner received. The comparison checked the source tree and the contents
of the temporary directory after each command.

Use the [driver build](#installed-and-contributed-commands) above,
then run this in the same pinned shell with `qemu-aarch64` on the path.
Run as an ordinary user so mode 000 makes a source unreadable.

```sh
python3 compiler/landin/testing_cases.py --refine "$refine" \
    --driver "$out/pairs/independent" "$out/tests"
```

The list cases check file and declaration order, repeated filters,
modules named by a file or a mapped root, and a project containing a
nested package. A test module can call its private routines. A broken
test file in a module it imports stays out of the program. A link to a
package module preserves the package's import restrictions.

The runs include passing checks, two failures in one test, a declared
error, a stopped program and filters that match no test. Reports from
compilation precede discovery and runner errors. The comparison makes
a test file or an imported source unreadable and checks L0003. With a
missing module as well, both diagnostics survive and the status is 2.
The runner cases combine a missing executable with a missing module
and a syntax error. In JSON, the labels and suggested edits still
refer to the source of each error.

The comparison follows Ada's current directory selection. From
`p/a/sub`, `test --list ../..` looks for tests in `p/a` even though the
operand names `p`. The [operand finding](../register/SR-3914.md) records
the discrepancy.

The driver generates the test hook and entry point in memory. The runner
checks that its last argument is `./tests` and that its working directory
has mode 0700 under `TMPDIR`. Existing files with the hook's preferred
names survive. Interrupting the driver from the runner returns 130 and
leaves no private directory, for both a standalone module and a project.

A project profile runs a Linux Arm64 program under QEMU. Command-line
settings can override the profile's runner, target and options. For
Cortex-M0 the comparison builds the image and checks the reports for a
scripted runner exiting with status 0 or 3. It does not execute that
image on a board.

The independent driver has room for 32,768 selected tests per module.
For one run it captures up to 4 MiB of program output and has space for
131,072 messages. Its source map lookup uses the compiler's limit of
257 source snapshots. A map entry beyond that limit exhausts the
workspace. An unknown file number supplied by a runner still prints
as `file N`. Ada builds the independent driver and supplies the
installed `refine test`.

### Project documentation

At `974c0ade89ca` the [documentation comparison](../../compiler/landin/documentation_cases.py)
ran 75 pairs on Linux x86-64. The independent driver and Ada agreed on
status, both output streams and the project trees, including file modes,
link targets and file contents. For each successful command the comparison
also follows every link, checks that it stays in the output tree and
looks up each fragment in the destination page.

Use the [driver build](#installed-and-contributed-commands) above,
then run this as an ordinary user in the same shell with Git and strace.

```sh
python3 compiler/landin/documentation_cases.py --refine "$refine" \
    --driver "$out/pairs/independent" "$out/doc"
```

The comparison starts with local packages and a vendored project after
removing the cache and the Git repositories. It checks profiles, command
line overrides, nested packages, test files and a damaged vendor tree.
The [project option finding](../register/SR-3914.md) applies to both
drivers. A module that cannot reach the manifest's option or a library
without the profile's firmware entry point can stop the whole command.

The cases cover declaration headers, attached and detached comments,
summaries, lists, fenced examples, HTML escaping and source locations.
A name can resolve through an import but disappear when the destination
module is checked with its own roots and options. Both drivers refuse
that link. Other cases mix broken references with warnings and put syntax
errors in two modules. The comparison includes human, short and JSON
reports.

A signal during directory discovery returns 130 and leaves earlier pages
intact. The comparison also puts response files and links in the trees
that publication would replace. It injects I/O errors at directory creation
and at successive renames. When installation and rollback both fail,
`.landin/doc-old` holds the earlier pages. A retry restores them before
attempting another replacement.

The independent driver keeps up to 10,000 modules, 65,536 declarations
and 65,536 links to sections across a project. The project loader's
128 MiB of retained storage also holds the source snapshots needed to
report missing sections. Once offline verification finishes, the same
64 MiB buffer that held package contents holds rendered fragments and
pages. Ada builds the independent driver and supplies the installed
`refine doc`.

### Debug adapter

The [independent adapter](../../compiler/landin/dap/) shares its
[frame reader](../../compiler/landin/processes/framing.ldn) with the
language server. It reads up to 4096 bytes of headers and a 64 MiB
body, drains larger bodies and accepts 64 levels of JSON containers.
The [host binding](../../compiler/landin/native_processes/debugger.ldn)
uses the same process, pipe and relay primitives as Ada. GDB speaks
MI3. While a command waits for its token, the adapter drains program
output and queues stops. LLDB speaks DAP. The adapter numbers requests
in each direction independently so a private inquiry about a panic
cannot take the place of an editor request.

The [comparison](../../compiler/landin/dap_cases.py) stages each pair
of executables at the same installed paths. It runs both adapters
directly and through their respective drivers. On Linux x86-64 the
adapters matched on 27 command and channel comparisons and 26 pairs of
session transcripts. The [debugger checks](../../compiler/tests/dap/session.py)
cover stepping, variables, output and panic locations. GDB attaches
to QEMU over a Unix socket and LLDB to a local `lldb-server` over TCP.
A source map from a different build must leave a panic unresolved.

Both debuggers pause and resume a running program. The runner tracks
the descendants by process descriptor and checks that they exit when
the editor cancels the process. A DAP `cancel` request is refused over
GDB and forwarded to LLDB. A [scripted peer](../../compiler/landin/dap_peer.py)
checks interleaved MI records, a signal stop and exit, reverse requests,
a refused launch followed by another launch, and loss of the peer.
The comparisons check sequence numbers and
compare replies and events in separate streams because a debugger
event can race the reply. They substitute the stub address and process
and thread IDs, and compare the keys of LLDB's optional statistics.

Run from the checkout root in the pinned shell on Linux x86-64.

```sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/driver_cases.py --refine "$refine" --build-only "$out/pairs"
python3 compiler/landin/dap_cases.py --refine "$refine" --pairs "$out/pairs" "$out/test"
```

This comparison does not exercise macOS discovery or the Windows
relay under WSL. Ada still supplies the installed `refine dap`.

### Language server

Both drivers matched the 59 recorded sessions. They also agreed on
status and both output streams in 29 further comparisons, including
an open document over 1 MiB, shared and valid concept return sources,
untitled document order, malformed headers, invalid code action ranges
and channel failures. End of input between or within messages returns
1. Reading from a directory or writing to `/dev/full` returns 71.

The [JSON document reader](../../docs/library.md#corejson) rejects
repeated member names and enforces the server's 64-container limit.
It keeps number spellings, including `-0`, without rounding. A large
number in an ignored field is valid. In a request ID the same number
can make the request invalid. A separate probe keeps input open after
shutdown and waits for diagnostics on both an open and a change before
sending the exit notification.

The [native comparison](../../compiler/landin/server_cases.py) runs every
[recorded session](../../compiler/tests/server/) through both executables
over pipes. Each run gets a private workspace. The transcript fixes the
order and bytes of the replies, including diagnostic versions, edits,
locations and hover text, and the exit status. Only paths to the
workspace and checkout library are substituted. The runner stages the
independent executable in a temporary build directory so both drivers
find the same library beside their builds.

Run from the checkout root in the pinned shell on Linux x86-64.

```sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/driver_cases.py --refine "$refine" --build-only "$out/pairs"
python3 compiler/landin/server_cases.py --refine "$refine" --driver "$out/pairs/independent"
```

The [session](../../compiler/landin/driver/lsp_session.ldn) applies
incremental changes in order. A malformed range discards the entire
notification. Open buffers overlay the filesystem during module
discovery. A burst of changes publishes once input is idle. A request
finishes before the next message is read, so a late cancellation has no
pending work and a reused request ID is safe. For a syntax error confined
to a routine body, the server can check a copy with a loop in its place.
The original byte offsets and line breaks still locate subsequent errors.

The independent server keeps up to 256 open documents in 64 MiB shared
by their URIs, paths and text. It reserves three more 64 MiB buffers for
the incoming frame, JSON scratch space and decoded strings and numbers.
The JSON node table grows with the largest message seen in a session.
A compilation holds up to 257 sources
and 8 MiB of paths and text. The server packs live documents together
and rechecks a module for semantic queries. The comparison measures
neither edit cost nor the benefit of Ada's retained checked modules and
shared syntax cache. Ada still supplies the installed `refine lsp`.

### C bindings command

The [independent executable](../../compiler/landin/native_bindings/main.ldn)
uses the same host file, child process and publication interfaces as
the independent driver. Its [Clang adapter](../../compiler/landin/bindings/clang.ldn)
checks the target triple and ABI macros, preprocesses only under the
specified roots and reads the JSON syntax tree. A second query gives the
compatible C integer types of the selected enums. Line markers and the
dependency list from validating the adapters both contribute to the set
of files protected from replacement.

The [comparison](../../compiler/landin/bindings_cases.py) runs the Ada
and Landin split executables in the same directory. It compares exit
status, both output streams and the bytes of all four files, including
the hashes in the JSON manifest. It also checks diagnostic colour on a
pseudo-terminal with `TERM` unset, `xterm` or `dumb`, and with `NO_COLOR`
empty or nonempty. Short diagnostics stay plain on a terminal and
through a pipe even with `--color=always`.

The comparison compiles the new Landin declarations
with the fixture program and links that assembly with the new adapters
and C peer. The executable returns 42 without output. A malformed policy,
a stale selection, an output hard-linked to a transitive include, a child
that fails or dies by signal and cancellation during a Clang call all
leave the previous files intact.

Run the JSON depth test and comparisons manually from the checkout root
in the pinned shell on Linux x86-64. The gate runs the installed Ada command.
The [generator cases](../../bindings/test.py) also regenerate the two
Cortex-M fixtures from pinned headers.

```sh
./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
"$refine" test --root=. --library=. core/json
out=$(mktemp -d)
python3 compiler/landin/bindings_cases.py --refine "$refine" "$out/pairs"
python3 bindings/test.py --refine "$out/pairs/libexec/landin/refine-bindings"
```

The independent command runs once per process. Its fixed workspaces
include 128 MiB of Clang output, 4,194,304 JSON nodes shared by the
policy and Clang replies, 64 MiB of decoded text and 256 MiB for
retained input and generated text. It accepts up to 8,192 policy
declarations. Both commands limit policies to 64 open JSON containers
and Clang syntax trees to 2,000. The latter includes unselected header
declarations, with a container for each node and one for its children.
The fixed workspaces can fill before the reader reaches its depth
limit. With a 985-term sum in an inline function, the Landin command
exited 71 for exhausted host resources while Ada generated the files.
Ada still supplies the installed `refine-bindings`.

### Site lookup

The [Landin split](../../compiler/landin/native_site/main.ldn) reads
the arguments after `site`, including response files. Its
[resolver](../../compiler/landin/driver/site_tables.ldn) needs the
product and the source table. It returns path bytes separately from
the line, byte column and check name so a debugger can present them
itself. The source files can be absent.

The [image reader](../../compiler/landin/site_images/identity.ldn)
checks the SHA-256 of assembly, a firmware ELF's `.landin_id`, a
hosted ELF's GNU build ID, a PE image's `.landin` or a thin arm64
Mach-O executable's `__TEXT,__landin_id`. A separate dSYM must share
the executable's UUID. A panic site selects one file range, with
five checks per byte including the position at end of file. A caller
needs only a unique file number. Its line and column pass through.

Run the [comparison](../../compiler/landin/site_cases.py) from the
checkout root on Linux x86-64 with the pinned tools. The split uses
the independent driver's platform archive and build identity. The
temporary installation puts both Landin binaries under one prefix.

```sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/driver_cases.py --refine "$refine" --build-only "$out/pairs"
python3 compiler/landin/site_cases.py --refine "$refine" --driver "$out/pairs/independent"
```

The comparison uses assembly, Cortex-M firmware, Linux ELF with and
without symbols, Windows PE and thin arm64 Mach-O. LLVM's `ld64.lld`,
`dsymutil` and `llvm-strip` produce the Mac files on Linux. A second
link supplies a different build ID and UUID. All 154 pairs matched on
both output streams and the exit status. The tests remove the caller
sources and check the path bytes and coordinates of known calls.
They cover overlapping file ranges, malformed line offsets, missing
and corrupt tables, and absent, truncated and mismatched debug files.

Both readers require the whole section header table of an ELF or PE
image and the whole load command area of a Mach-O executable or dSYM.
Even when the identity is readable, a missing last byte of that table
or area gives L0689. A PE with zero sections carries no identity.
The Landin command now sizes the default map path from the operand.
A 70,000-byte program name reaches the file read and gives L0003.

A caller line of 2,147,483,648 used to end the Ada command with status
70 when it converted a valid `u32` to `Natural`. Both commands now print
the full coordinate range and report L0690 above it. The distributed
command remains Ada.

### SVD generation and installed commands

The [Landin command](../../compiler/landin/native_svd/main.ldn)
checks the policy and the SHA-256 of the vendor input before reading
the XML. The [reader](../../compiler/landin/svd/device.ldn) indexes
the events from `core/data/xml`. It reads colons as part of XML names
and uses the parser's fault reason and diagnostic position for L0525.
Each element has a contiguous range of children. The generator expands
selected registers, resolves inheritance and applies reviewed corrections.
It collects interrupts across the device, including peripherals outside
the register selection.
The output includes the register modules, interrupt declarations,
correspondence and a manifest of file hashes.

The [comparison](../../compiler/landin/svd_cases.py) checks status,
both streams and the generated files against Ada. The nine policies
over seven pinned SVDs also have to reproduce the checked-in files.
The toy device covers policy and input errors in human, short and JSON
form. It also checks both Xtensa CPU names without a policy override,
the list of supported CPUs, names with colons and conflicting output
paths. Non-ASCII SVD text, a correction source and a manifest key
exercise JSON escapes, including surrogate pairs. The malformed inputs
include invalid UTF-8 in text and markup, attribute errors, broken
references, comments, declarations, processing instructions and
incomplete tags. The reader checks the whole input for character
errors first. A bad byte later in the file takes precedence over an
earlier syntax error, as it does in Ada.

The split runner renders the human report with the input text.
With only source names, the short and JSON headers give line and
column 1. The JSON labels retain the original byte offsets.

The native adapter pins missing parent directories before the group
checks output separation. It checks for cancellation before each
transaction step so a signal during replacement retains the report
naming the destination. The tests inject I/O errors and SIGINT with
`strace`, during capture and after installation has begun. They check
that every previous file returns with its original bytes and inode,
including a file due for removal. Only the transaction nonce and
device and inode numbers in the two reports may differ.

The [installation comparison](../../compiler/landin/installed_cases.py)
builds the driver and all four tools with Ada, packages them with
`scripts/package.sh` and moves the extracted tree to a path containing
a space. It checks the files against the five binaries, five library
namespaces, citations and licences. The driver and each tool must
report the bootstrap digest and agree with Ada on the command
descriptions. `installation.json` records the build identity, a separate
digest of the Landin sources, the executable hashes and the archive
hash. Use `--build-only` to stop there.

Run from the checkout root on Linux x86-64 in the pinned shell.
The SVD comparison uses the input cache and fetches missing pins.

```sh
LANDIN_BUILD_MODE=release ./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/installed_cases.py --refine "$refine" "$out/pairs"
scripts/package.sh "$out/pairs/build/bin/refine" "$out/repeat.tar.gz"
cmp "$out/pairs/landin.tar.gz" "$out/repeat.tar.gz"
python3 compiler/landin/svd_cases.py --refine "$refine" \
    --prefix "$out/pairs/relocated installation" "$out/standalone"
python3 devices/test.py --refine "$out/pairs/relocated installation/bin/refine" \
    --offline ToyGoldens PublicationSafety Regeneration
python3 bindings/test.py --refine "$out/pairs/relocated installation/bin/refine"
```

The clean release build at `478e27908` verified all 495 files after
relocation on Linux x86-64. Both compilers reported the same revision
and source digest. The following pairs passed with the relocated tools.

| comparison | pairs |
|---|---:|
| driver, including emitted products and execution | 161 |
| installed and contributed commands | 229 |
| formatting and repairs | 743 |
| project commands | 89 |
| tests | 66 |
| documentation | 75 |
| bindings | 65 |
| SVD | 138 |
| site lookup | 154 |
| editor sessions and additional channel checks | 59 and 29 |
| debugger CLI and channels, then session transcripts | 27 and 26 |

Packaging that build twice gave identical archives with SHA-256
`ef766ccf740be481b262e20e9310a26cb10cf6d6cc6913b5d9018e987ed10f87`.
Running the SVD comparison separately also passed all 138 pairs.
Three separate review probes compared status, both streams and the
whole working tree. The first two found no differences in 969 and
98 pairs respectively. Of the third probe's 1,038 pairs, 964 agreed.
These included all cases of declaration errors, invalid bytes and
unclosed processing instructions.
The 74 differences fall into four groups.

- In 60 pairs Landin identified a disallowed code point at the start
  of or within a name. Ada accepts any non-ASCII byte in a name after
  validating UTF-8. Landin keeps the [XML 1.0 name rules](https://www.w3.org/TR/REC-xml/#NT-Name)
  even with namespace processing off. For instance, U+00B7 may follow
  a letter but cannot start a name. Ada accepted 48 inputs that Landin
  refused. Both refused the 12 entity references, where Ada reported
  an unknown entity.
- In six pairs Ada accepted `<?a+b?>` or `<?a!?>`. Neither `+` nor `!`
  belongs to the target name. Landin requires the
  [space before instruction data](https://www.w3.org/TR/REC-xml/#sec-pi)
  and points at the missing separator.
- In six mismatched end tags with CR-only or LF-CR line endings,
  the location of the opening tag in the message differed. Ada counts
  LF only. Landin counts a lone CR as a line end, CR-LF as one and
  LF-CR as two, consistent with the diagnostic header.
- Ada accepted two elements with 1,025 and 5,000 attributes. Landin
  has 1,024 attribute slots per start tag. Exceeding that limit reports
  host resource exhaustion and exits with status 71.

The checked-in SVD comparison runs as part of `installed_cases.py`
and is also available on its own. Both commands run manually.

The project comparison checks all nine executions and the global
definitions of the images. Eight images matched byte for byte. The
[starter](#projects-and-package-resolution) still differs. Among the
sized symbols only `misused` changes size, from 268 bytes to 256.
The comparison now checks those sizes and rejects any further change
in symbol names, kinds or sizes.

The installed library and a checkout supplied as a project root can
both contain a module. Only written imports receive L0016. The driver
keeps warnings on dependencies until after entry diagnostics, including
when checking fails. For a misspelt import directly below a root,
the directory lookup keeps the separator before the suggested name.

The installed commands also passed 8 device tests and 79 bindings
tests. The generated Cortex-M bindings check their calling convention
with `compiler.assert`. The driver now reads the imported description's
float unit before evaluating those assertions. Both compilers accepted
the base bindings without a float unit and the hardware floating-point
bindings with the AN500 description. Each refused the other pairing.

The SVD process serves one invocation. Its fixed workspaces include
256 MiB for retained input and generated text, 524,287 XML elements,
262,144 policy and manifest nodes, 32 MiB for one module and 64 MiB
for a metadata file. The transaction holds up to 4,096 destinations,
including stale files. The trial archive depends on the build shell's
Linux interpreter. Ada still supplies the distributed commands.

## Internal test oracles

The [map](../../compiler/tests/internal-oracles.tsv) retains all 1,411
Ada registrations at `e9408f19bdad`. It names the procedure for each
case, including the ten inlining cases that share `ir opt` with 47
other tests. The 15 newcomer tests register under `driver`. In all,
47 packages register 45 suite names. The ordinary listing has 1,410
cases. Only a fixture selection registers
`fixture execution/selected fixtures execute`. The harness's private
sample registries test the harness itself and supply no selectors.

Each row in the map retains an independent Ada test. Use this index
to find the related Landin comparisons. Those comparisons exercise
the named interfaces and do not establish that every assertion in
the corresponding suite has a Landin counterpart.

| Ada suites | Where to compare |
|---|---|
| `harness`, `fixtures`, `fixture execution`, `memory` | Ada owns selection, fixture validation and allocation accounting. The [fixture launcher](#shared-fixtures-with-the-independent-driver) can switch the external compiler. |
| `source`, `lexer`, `parser`, `mutation`, `catalogue`, `diagnostics`, `stages` | [Source, token, tree and diagnostic projections](frontend.md#where-to-compare) |
| `resolution`, `checking`, `frontend review`, `array layout`, `targets` | [Name lookup](semantics.md#lexical-resolution), [layout and constants](semantics.md#types-layout-and-constant-evaluation) and [target plans](#hosted-c-abi-plans) |
| `ir`, `lowering`, `verifier` | [Verified units](semantics.md#verification-and-semantic-parity) and the block mutations below |
| `ir opt`, `opt foundations`, `opt driver` | [Passes, reports and effects](#optimization-pipeline-and-pass-reports) |
| `backend`, `backend plans`, `backend scale`, `x86 opt`, `arm64 selection`, `debugging` | [Hosted emission](#integrated-hosted-emission), [debug information](#hosted-debug-locations-and-unwind-records) and [WebAssembly](#webassembly-modules). Ada retains scale limits. |
| `cortex ABI`, `rv32 firmware`, `xtensa backend` | [Firmware placement](#firmware-startup-and-placement) and [Xtensa images](#xtensa-and-esp-images) |
| `platform`, `toolchain`, `driver`, `host reports`, `stack report` | [Host files](#host-files-and-snapshots), [processes](#child-processes-and-streams), [toolchain and publication](#assembly-linking-and-publication), [reports](#build-reports-and-source-maps) |
| `commands`, `formatting`, `fixes`, `bindings`, `devices`, `server`, `dap`, `json`, `xml` | [Installed commands](#svd-generation-and-installed-commands), including editor and debugger sessions. JSON and XML run through their consumers. |

Run the [comparison](../../compiler/landin/internal_cases.py) from the
repository root in the pinned Linux x86-64 shell. The listing builds
the debug compiler. Use a fresh output directory on executable storage.

```sh
out=$(mktemp -d)
refine="compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
python3 compiler/landin/internal_cases.py "$refine" "$out/pairs"
```

The comparison checks the map against the live listing and runs a
filtered selection of Ada cases, including a positive fixture. It keeps
the requests and both readers' replies for each stage comparison. A
disagreement between readers, a wrong expected result or a control
that fails to detect its deliberate error stops the run.

| Contract | Independent check on each implementation | Deliberate disagreement |
|---|---|---|
| [Fake files](#host-files-and-snapshots) | A stale update and refused replacement leave the peer's bytes in the last snapshot. Cancellation changes from clear to set. The test directory stays empty. | Supply the peer's successful write status in place of the refusal and the earlier cancellation flag in place of the later one. |
| [Children](#child-processes-and-streams) | Read the exact environment and the report after stopping a running child. | Supply the empty environment result or the report from cancellation before launch. |
| [Publication](#build-reports-and-source-maps) | After the fifth injected transaction step fails, all five outputs keep their identities, modes and bytes. | Substitute the files changed by a successful publication. |
| [Layout](semantics.md#types-layout-and-constant-evaluation) | Check the word size, pointer field offset, record alignment and stride of an array of three records. | Swap the widths. Each false assertion must give L0324. The reader comparison must also reject the Ada success paired with the Landin refusal. |
| [Verification](semantics.md#verification-and-semantic-parity) | Check a lowered branch, remove the first instruction's block, assign another block and restore the owner. Only the original and restored units may pass. | Supply the two corrupted units' verdicts in place of the original and restored verdicts. |
| [Passes](#check-proofs-and-demand) | Execute the verified final instructions with the scalar interpreter. An unused sum must retain a counter increment or trap at the original addition. | Remove the increment or reduce the largest addend by one. The changed programs must return 0 and 7 respectively. |

The stage checks use x86-64 and RV32 target facts on one host. A
false scalar assertion fails during configuration. A field offset
needs the checked record, so its assertion runs later. Both paths
return the report count, code and spans. For a true record assertion
both readers also show the checked `usize` of the offset expression.

Tags 64081 and 64080 make both compiled readers corrupt their own units
after lowering. Ada also checks the kind and owner of the fault.
The optimizer checks compare instructions and decisions at `none`,
`size` and `speed` before executing the two projections independently.
The host checks use Ada and three native builds of each Landin probe.

These checks cover specific shared contracts. They leave the complete
Ada assertions in place, including the verifier's other corruptions,
private representation checks, resource limits and harness failures.
The comparison runs manually. The [fixture runs](#shared-fixtures-with-the-independent-driver)
and [installed command comparisons](#svd-generation-and-installed-commands)
exercise separate public interfaces.

## Whole-toolchain comparison and rollback

Use the [installation runner](../../compiler/landin/whole_cases.py)
in a clean checkout in the pinned Linux shell. Give it a new directory
on executable storage. The dynamic build lets the packaging script
use the host's loader. These archives belong to the comparison host.
Keep the whole directory, including the rejected installation.

```sh
export LANDIN_BUILD_MODE=release LANDIN_LINK=dynamic
./scripts/dev-build.sh
refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/release/bin/refine"
out=$(mktemp -d)
python3 compiler/landin/whole_cases.py --refine "$refine" "$out/pairs"
```

The test uses a private `current` link. It first selects a verified Ada
installation. It builds the Landin driver and all four commands with
that checkout's Ada compiler and verifies their separate installation.
Each directory holds the archive and `installation.json`. Both versions
report the same bootstrap digest for command compatibility. Use the
Ada build's `source-manifest.txt`, the Landin sources digest and the five
executable hashes to distinguish the builds.

One link replacement selects the other installation, including the
library, citations and split commands. The comparison checks the target
list against Ada and the [manifest targets](../../scripts/emit_manifest.py).
It compiles [an arithmetic program](../../compiler/tests/fixtures/runtime/add-exits-with-its-sum/main.ldn)
at every listed emission level with all nine optimization and
specialization pairs. Each level with source debugging gets one more
request. A separate Cortex-M program names its firmware entry and
branches on a global on all four levels. Its multiple jump destinations
exercise the label table during Thumb branch shortening. The
[`binary-trees` benchmark](../../compiler/tests/fixtures/runtime/benchmark-game-binary-trees/main.ldn)
adds a larger import graph at all three optimization settings for both
Linux targets with automatic specialization. The working directory and
source spellings stay fixed between runs. Under
`matrix/TARGET/LEVEL/PROFILE` the arguments, source, status, streams,
product and sidecars let a reader inspect each difference.
`matrix/results.json` indexes the files by digest. A refusal where Ada
emits counts as a difference.

A third build forces all interned names into one chain and all local
value numbers into one bucket. The [scanner](../../core/text/scanning)
assigns identities in insertion order. [Local numbering](../../compiler/landin/optimization/numbering.ldn)
checks the instruction before reusing a value. Moving unrelated entries
into the same chain must preserve both results. The control also puts
all [AArch64 labels](../../compiler/landin/aarch64/branches.ldn) in one
chain and starts every [Thumb label](../../compiler/landin/thumb/branches.ldn)
at slot zero, preserving the full linear probe range. It records all
four edits to a private copy and the changed executable digest.
The independent driver refuses the RISC-V and Xtensa requests before
their branch tables can run.

`matrix/differences.json` lists disagreements with Ada.
`matrix/collision-changes.json` separately lists changes to Landin
status, streams or products under forced collisions, even where Ada
already differs. After rollback, any such change fails the control.
The cross-host comparison checks it again from the saved products.

The native checks use the same six fixtures with each installation,
including C calls in both directions, a nonreturning C peer and a
negative report. The fixture prefix takes a byte-checked copy of each
driver and links its library to the fixture checkout. A separate physical
copy would add L0016 to `auxiliary-from-c` when the checkout also supplies
a root. GDB runs the installed driver on the stack-switch workload.
Linux x86-64 also runs the
[installed command comparisons](#svd-generation-and-installed-commands)
and arm64 replays the language server sessions. The performance directory
retains the size, instruction and board cycle baselines, noise studies,
workload and runner definitions, records and scaling checks. Copying
them preserves the reference. Only the [measurement lanes](../../docs/measurement.md)
can establish a performance result.

The runner restores Ada even if a comparison raises. After a difference
it builds Ada again with a fresh build tag, checks the relocated package
and selects that whole installation. It replays every differing target
request through the rebuilt `refine compile` against the saved Ada
result and repeats the native checks. The runner packages the four rebuilt
split commands and verifies their digests. Installed command comparisons run
again only if they failed on the candidate.
`rollback/repeated.json` records the successful compiler replays. The candidate
still exits the comparison with status 1. A traceback means the run
stopped before it established its verdict.

Compare two retained runs from different Linux hosts with the same
sources and compiler mode. This checks both compilers and the collision
control separately. It includes refusals and omits the debug requests
whose products contain the absolute working directory.

```sh
python3 compiler/landin/whole_cases.py compare-hosts "$x86/pairs" "$arm/pairs"
```

### Where the installed comparison stops

Keep Ada selected. Both installations report the same targets, including
ones that the independent driver cannot compile. The table covers the
427 arithmetic requests on both Linux hosts. An equal pair has the
same status, streams and complete output tree.

| Target | Equal | Different output | Refused by Landin |
|---|---:|---:|---:|
| Linux x86-64 | 45 | 5 | 0 |
| Linux arm64 | 36 | 4 | 0 |
| Darwin arm64 | 14 | 6 | 0 |
| FreeBSD x86-64 | 6 | 44 | 0 |
| FreeBSD arm64 | 12 | 8 | 0 |
| Windows x86-64 | 0 | 50 | 0 |
| Windows arm64 | 0 | 20 | 0 |
| Linux RV64 | 0 | 0 | 60 |
| Cortex-M | 0 | 0 | 40 |
| RV32 | 0 | 0 | 30 |
| Xtensa | 0 | 0 | 20 |
| wasm32 | 0 | 0 | 9 |
| wasm32-wasi | 0 | 0 | 9 |
| wasm32-browser | 0 | 0 | 9 |

The [argument reader](../../compiler/landin/driver/arguments.ldn)
rejects the three Wasm targets. The
[driver pipeline](../../compiler/landin/driver/pipeline.ldn) refuses
Linux RV64, RV32 and Xtensa emission. Cortex-M requires a firmware
entry even to write assembly. Ada accepts the arithmetic input without
one. The three microcontroller targets reject the listed `lines` debug
mode earlier, at option checking. On Cortex-M the suggested `full`
also fails with a valid firmware entry (SR-5170).

The [startup selection](../../compiler/landin/driver/front.ldn) loads
Linux or Windows support. On FreeBSD x86-64 above v1 the independent
driver omits Ada's call to `_landin_host_check_level` and the routine
itself. Even the optimized program that simply returns 42 differs.
FreeBSD debug output also lacks Ada's libc entry and CPU support
files and uses different scope labels.

Without a panic handler the [emitter](../../compiler/landin/driver/emission.ldn)
enables trap reporting only on Linux. For unoptimized arithmetic on
Darwin and FreeBSD, and even in optimized Windows startup code, Landin
branches to a local trap or emits `ud2` where Ada records the source
location and calls the reporter. This can change the observable result
of a trap. In Linux DWARF and Windows CodeView records, Landin names
the checkout where Ada uses `/landin-library`. The x86-64 line directives
also differ in placement around startup labels. The source maps reflect
the file tables and assembly digests.

With an explicit entry, all 36 Cortex-M assemblies matched. All six
`binary-trees` assemblies differed. For example, the
[Landin emitter](../../compiler/landin/hosted/atoms.ldn) assigns dense
ranks to the atoms in the lowered program. An arm64 error test compares
against 4 where Ada uses 16. At `speed`, five divisions by ten on each
architecture use `udiv` or `divq` in Landin. Ada uses the high half of
a multiply followed by a shift. At `size`, the arm64 output has three
fewer comparison and boolean materialization sequences and three more
pairs of branches.

With the earlier debug bootstrap the size runner for `binary-trees`
alone found the same arm64 `.text` size at `none`, 24 bytes less with
Landin at `size` and 32 more at `speed`, across all 36 level and
specialization combinations. All
36 image digests differed. On x86-64 the differences in `.text` were
zero, five bytes less and 64 bytes less respectively. All 45 image
digests differed. On each host the six baseline-level images with
automatic specialization printed the expected output at depth ten.

The release builds used the recipe above, including the branching
firmware and all four collision controls. On each host the forced
collisions changed none of the 469 results.
Of these, 177 were refusals. Only the six `binary-trees` requests
exercised the imported library graph.
The 429 non-debug requests agreed across hosts for each of the three
builds. Both performance inventories matched. The Ada and Landin
drivers and the clean Ada rebuild each passed 78 fixture checks on
arm64 and 82 on x86-64. All six passed the GDB switch checks at
`none-off`, `size-auto` and `size-all`. The two language servers matched
on 59 sessions and 29 channel exchanges on each host.

On Linux x86-64 the installed comparisons passed 138 SVD pairs, 161
driver cases, 229 installed and contributed command pairs, 743 formatting
pairs, 89 project pairs, 66 test pairs and 75 documentation pairs.
The bindings checks passed 65 comparisons and the generated C peer
exited 42. The site commands matched on 154 requests. The installed
debug adapters passed 13 command and channel pairs and 13 transcripts.
The [starter image](#svd-generation-and-installed-commands) still differs
in the size of `misused`, 268 bytes against 256.

On both hosts the runner rejected the candidate. The clean rebuild
reproduced the original Ada results for all 320 differing requests
through `refine compile`. The installed command checks had passed, so
the runner packaged the four rebuilt split commands and verified their
digests without repeating those comparisons. In the earlier debug run the five rebuilt executables
contain the fresh object paths. Removing debug information from copies
with `objcopy --strip-debug` made each identical to its original.
The evidence retains the unmodified packages.

The [earlier ABI and runtime comparisons](#independent-abi-execution-and-fixture-parity)
also found different code for `auxiliary-from-c` and extra maps for
`args-help` and `failure-words-every-phrase`. The focused fixture checks
here establish behaviour on their inputs. They cannot settle the product
differences across the corpus.

Under [Q-1974](../questions/Q-1974.md), R37.39 remains open. The
harness records the initial rejection and rollback. R37.39 still
requires parity on all 320 differing requests, the full
[execution matrix](production-compiler.md#what-all-three-paths-must-preserve),
physical boards, performance comparisons and a gate after rollback
before R37.40.

The emission refusals prevent paired
RV64, RV32 and Xtensa runs and all three Wasm engine checks.
Matching Cortex-M assembly for the small program leaves image and
stack limits, emulator execution, GDB and physical boards to check.
Cross-emission alone leaves Darwin and FreeBSD execution, both Windows
link routes, C peers, PDB and debugger sessions unverified. Keep the
reference gate and board checks. An Ada gate alone cannot qualify
the other installation.
