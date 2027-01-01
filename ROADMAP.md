# Landin roadmap

## Authority and scope

`spec.md` decides the language, `docs/decisions/` records every choice with
its alternative and pin (indexed in `docs/decisions.md`), and `tour.md`
explains it. This file is the sole authority for open work: its phases,
lanes, dependencies and gates. A work item cannot overrule the specification.
A semantic change updates `spec.md`, its decision under `docs/decisions/`,
the fixtures that pin it and this file together.

The first roadmap, R0 to R7, built the bootstrap compiler to a
feature-complete pre-v1 slice, last at commit `335b0814`. The second, R8 to
R16, took it to an editor, more hosted targets, the microcontrollers people
buy, a library split along the capability line, concurrency and the start of
measured optimization, last at commit `96806bc3e`. The third, R16 to R24,
rebuilt the project's process, split `refine` into commands, simplified the
language, reviewed and divided the standard library by subject (`core/*`,
`numeric/*`, `strings/*`), added Windows x86-64 and arm64, added install
routes and expanded the library with numerical methods, Unicode, encodings,
locales and regular expressions; its text stays in history at commit
`9fff88d0a` (0.2.12). Its continuous optimization lanes, R16 and R22,
continue here.

The fourth roadmap completed its serial work on project tooling, language
and ABI coverage, everyday libraries, cryptography and WebAssembly. Its
phase records stay here to preserve dependencies and gate evidence. The
fifth starts at R33. All four continuous lanes retain their identities.

The fifth roadmap expands the library and language, tests a Debian
source bootstrap and makes self-hosting conditional on a measured trial.
It then covers resource costs, deterministic replay, developer tools and
adoption. Compiler and library optimization, cryptographic optimization,
validation and hardening, and recurring documentation reviews continue
alongside the serial phases.

Start R35.10 alongside R33.10. Bring the decision on compiler ownership
forward before substantial new tooling work in Ada. Standalone applications
and experimental projects stay separate. No item authorizes a release,
version change, public registry launch or production claim.

The stated 32 TB hosted endpoint remains an unverified goal; what it measures
and what would prove it are still open, and nothing here claims it.

Work item, register and question identities are cited in this file, in the
register and question files, in the inputs under `roadmap/inputs/`, and
nowhere else, save the status pointer `README.md` and `handoff.md` carry.
`check.py` refuses such a citation anywhere else. `docs/capabilities.md` is
the capability inventory and `README.md` summarises it; `Done:` paragraphs
record evidence, not a second summary.

## Mechanics

**Identities.** Serial phases run from R25 in identity order without a gap,
and each ends in one gate; R16 and R22 carry forward as continuous lanes from
the third roadmap. A retired phase or item keeps only its heading, marked
`(retired)`, and a paragraph saying why: no status, dependency, promotion,
review or gate line. Items are spaced in tens (`R25.10`, `R25.20`, ...);
work inserted between two items takes a unit identity. Identities
are never reused or renumbered, the earlier roadmaps' included. Every live
item has one `Status:` line (`planned`, `active`, `blocked` with one
`Blocked because:` line, or `complete` with one `Done:` paragraph), one
`Depends on:` line (`none` or item/phase identities), optional `Promotion:
maintainer` and `Review: required` lines, and an `Exit evidence:` paragraph.
There are no dates, estimates or versions here.

**Lanes.** Work runs in the lanes the execution order declares. The serial
lane is one item at a time: the first in execution order that is `active`, or
`planned` with its dependencies complete, a blocked item passed over, and
`README.md` and `handoff.md` name it and no other. An item of a serial phase
whose dependencies are complete may start beside it. The continuous lanes
hold R16's compiler optimizations (`R16.87` onward), R22's library
optimizations including cryptographic workload baselines (`R22.110` onward), R29's continuous cryptographic optimization,
validation and hardening (once `R29.40` completes), and R32's repeatable
multi-provider documentation and prose improvement passes (once `R32.10`
completes); each may run beside anything and is never the next
item.

```text
Execution order: R25, R32.10, R26, R27, R28, R29.10, R29.20, R29.30, R29.40, R30, R31, R33.10, R33.20, R33.30, R33.40, R33.50, R33.60, R33.70, R33.80, R33.90, R33.100, R33.110, R33.115, R33.116, R33.117, R33.120, R33.130, R33.140, R33.150, R33.160, R33.165, R33.170, R33.180, R33.190, R33.200, R33.210, R33.341, R33.220, R33.230, R33.240, R33.250, R33.260, R33.270, R33.280, R33.290, R33.300, R33.310, R33.320, R33.330, R33.340, R33.342, R33.343, R33.344, R33.345, R33.346, R33.347, R33.348, R33.349, R33.350, R33.360, R34, R35, R36, R37.10, R37.11, R37.12, R37.15, R37.16, R37.17, R37.18, R37.13, R37.14, R37.20, R37.21, R37.22, R37.23, R37.24, R37.25, R37.26, R37.27, R37.28, R37.29, R37.30, R37.31, R37.310, R37.311, R37.312, R37.313, R37.314, R37.3140, R37.3141, R37.315, R37.316, R37.317, R37.318, R37.32, R37.320, R37.321, R37.322, R37.323, R37.324, R37.325, R37.326, R37.327, R37.33, R37.330, R37.331, R37.332, R37.333, R37.334, R37.335, R37.336, R37.34, R37.35, R37.36, R37.360, R37.361, R37.362, R37.363, R37.364, R37.365, R37.366, R37.367, R37.368, R37.37, R37.370, R37.371, R37.372, R37.373, R37.374, R37.375, R37.376, R37.377, R37.378, R37.379, R37.38, R37.39, R37.40, R38, R39, R40, R41, R42
Continuous: R16.87 onward, R22.110 onward, R29.50 onward, R32.20 onward
```

**Gates and reviews.** Process settings live in `process.toml` and host-local
model tiers, launch commands and SSH peers in the untracked
`process.local.toml`. Every completed item is checked locally with exact
selectors for what it touches plus `python3 check.py`, and receives a small,
diff-fitted cross-provider review before a batch takes it. Once `R25.10`
lands, a batch gates once on the lean batch gate while the full multi-OS
matrix, cross-host determinism manifests, full timing runs and physical
hardware boards run on the daily schedule, on dispatch, at phase gates and
before releases. A phase's gate cannot be claimed until all its serial items
have their exit evidence and the full matrix (including `records.py check
--fail-stale` where records apply) has passed on the tree.

**Authority.** An item's agent works on one host in its own worktree, reaches
the build worker and plain SSH peers (macOS, board rig) via
`scripts/build_host.py`, commits complete on its branch, and reports it for a
batch. The roadmap manager (`scripts/manager.py`) forms batches and names
each batch's integrator. A change under `process.toml`'s `gate.alone` paths
gates alone as a batch of one. `Promotion: maintainer` returns promotion to
the maintainer.

**The register.** Unchanged from the third roadmap: one file per open or
scheduled row under `roadmap/register/` (cap 60 open rows, age limit 10
completed items; deleted when settled).

**Questions.** A decision only the maintainer can take is a question, one
file under `roadmap/questions/`, Q-1 onward, with options, recommendation,
default in force, and what waits on the answer. Generated
`roadmap/register.md` and `docs/decisions.md` are never edited by hand.

## R16 — Optimization (continuous)

Measured first, and then only where the measurement says. The third roadmap
established the measurement contract (`docs/measurement.md`), runner table
and baselines and landed its first optimization rounds. Every later push
holds the size baselines, and scheduled and phase-gate runs hold the timing
and board-cycle baselines.

Open optimization rows activating at this roadmap's planning (`SR-2543`,
`SR-2756`, `SR-3070`, `SR-3302`, `SR-3452`, `SR-3453`, `SR-3773`, and
`SR-3783`'s compiler half for promoting named results across loops) are
triaged into continuous `R16`/`R22` items as their measured gains warrant.
While `R37` is in flight, open and new compiler-touching `R16` items wait
for `R37` to switch the production compiler so compiler work is not
implemented twice across Ada and Landin.
After `R37.40` switches to the Landin compiler, hint-only profile-guided
optimization (`--profile FILE` steering inlining, spill priority and block
layout without affecting IR semantics or verification) can also be triaged
here as measured workloads warrant.

### R16.87 — A named local's stores at `speed`

Status: complete
Depends on: none

Carried from the third roadmap, planned on Q-1043 (2026-12-10): unused stores
to a named local go at `speed` unless `--debug=full` asks for locals. Takes
`SR-3170`'s second clause. At `speed` a named local keeps every store to its
slot for the debugger, as at `none`, so a step written as its own binding
pays for a store nothing reads. Removing stores no load reads takes
Cortex-M0's fannkuch-redux 5.5% fewer instructions at `speed` and `size`, its
library-integer and fourier-q31 about 1%, and `.text` 0.5% over the eighteen
firmware workloads. A build with `--debug=full` keeps them so every named
local stays visible in the debugger. The rule is stated in `docs/ir.md` and
the optimization guide. Must preserve `R29.10`'s explicit-zeroing barrier
once `R29.10` lands.

Exit evidence: Cortex-M counts and firmware/hosted size baselines against the
base, including `core/big` Cortex-M0 counts; a debugging case showing what a
`speed` build keeps of such a local with and without `--debug=full`; boards
re-recorded under the rig's lock.

Done: D6632 drops unread stores to private named slots at size and speed.
Full debug keeps their homes, checked in assembly and with GDB. The
volatile wipe and compiler barrier survived on all eleven targets.
Against `69727ac064c0`, ARMv6-M speed/auto cut library-integer and
fourier-q31 instructions by 0.95% and 0.91%, all 22 big fixtures together
by 2.33% and the 18 workloads' text by 0.55%. Fannkuch saved only two
instructions because its swap already used register offsets. Text fell
in aggregate on all eight measured targets. This settles `SR-3170`.
`SR-4102` records larger frames and a 0.14% RV64 speed instruction increase.
Board records and cycles passed in batch-50 (gate `50018152986`, boards
`50018157632`).

### R16.91 — A routine weighed on its body after simplification (held for R16.92)

Status: planned
Depends on: R37

Carried from the third roadmap (`Q-1243` option 3, 2026-12-12): `R16.91`
(D6240, local branch `r16-91` at `dd7db5ce9`) is held unmerged and lands
together with `R16.92`, taking SR-3301, judged by one measurement.

Exit evidence: combined size and timing measurement with `R16.92` showing
net improvement against baselines with no regressions.

### R16.92 — Indexed-element and inlined-loop lowering

Status: planned
Depends on: R37

Takes SR-3301's indexed-element and inlined-loop lowering and lands together
with `R16.91` (`Q-1243` option 3), judged by one combined measurement.

Exit evidence: SR-3301 settled and deleted; combined measurement with
`R16.91` passing size and timing baselines across hosted and firmware
targets.

### R16.93 — Carry flags chained and wide multiplies scheduled

Status: complete
Depends on: none

Takes `SR-3664`. `core/big`'s `multiply_limb`, `add_multiply_limb` and
`subtract_multiply_limb` take 13, 18 and 20 instructions a limb on x86-64 and
11, 15 and 15 on arm64, against GMP's 3.75 and 4.5 to 6.5: each carry is
computed again by a compare after the addition that already set it, and the
loop's values move between blocks. Both backends take a wrapping sum's carry
and a difference's borrow from the flags of the instruction that made it
(`addq`/`adcq` and `subq`/`sbbq`, `adds`/`adcs` and `subs`/`sbcs`), first
within a block, and the carry stays in one register across the loop's back
edge. At `x86-64-v3` a high product and its low half are one BMI2 `mulx`,
which leaves the flags alone and names its own result registers, in place of
`mulq`; on arm64 `mul` and `umulh` are scheduled among the additions and
loads. A flag is used only where nothing between its maker and its reader
writes flags; checked arithmetic, aliased operands and targets without the
instructions keep what they do now. ADX's second carry chain is outside this
item, since `x86-64-v3` does not promise it.

Exit evidence: the three limb kernels' instructions a limb and time on x86-64
and arm64 against the item's base, at 1 to 5, 16, 28, 29 and 1,000 limbs with
no short length slower; backend cases for a chained carry, a chained borrow
and a clobbered flag that is not chained; `core/big`'s operations against GMP
(`library_costs.py --part numbers`) and `pidigits` against C timed again; the
integer oracle and the `big-*` fixtures passing unchanged; `SR-3664` deleted,
or reopened with what remains and why.

Done: at `97bbf7341` against `061970fc6`, taking the flags directly and
keeping the carry in its register cut the three loops from 14/18/20 to
10/12/13 instructions per limb on x86-64-v3 and from 11/15/15 to 9/12/12
on arm64. No short length lost on median paired time, though individual
x86-64 layouts varied. At 1,000 limbs the three took 77/78/83% and
67/76/70% of the original time. Multiply and divide went from 4.77/3.56
to 4.03/3.09 times GMP on x86-64 and from 4.72/3.54 to 3.98/2.97 on
arm64. Pidigits fell from 2.99 to 2.46 and 3.72 to 2.86 times C.
This settles `SR-3664`. The emission-order check now ignores Ada literals
that made it join unrelated calls. `SR-4051` records the scaling script's
assembler mismatch on arm64. Tier 2 gate run 49934263124 (batch-48) passed.

### R16.94 — Arm64's leaf vector registers and lane-indexed `fmla`

Status: complete
Depends on: none

The arm64 backend gives whole vectors fourteen registers, `v18` to `v31`,
which holds `numeric/dense`'s kernel to eight vector sums. In an interval no
call crosses, a vector may also take `v0` to `v6` and `v8` to `v15`, 29 in
all: the first seven where no argument, result or call transport uses them,
and the other eight with the routine saving their low halves, as the ABI
asks and as scalar floats already do. `v7`, `v16` and `v17` stay scratch. A
fused multiply-add whose factor is `Broadcast (Extract_Lane (b, k))`, `k`
constant, becomes one `fmla v.2d, v.2d, vb.d[k]` (`v.4s` and `vb.s[k]` for
`f32`) in place of a `dup` and a whole-vector `fmla`, with the same bits; the
lane form's limit of `v0` to `v15` applies only to 16-bit lanes, so either
pool serves.

Exit evidence: backend cases on Linux, macOS and Windows arm64 for a leaf
loop holding more than fourteen vectors with no spill, for `d8` to `d15`
saved and restored, for a vector live across a call kept out of the added
registers, and for the indexed `fmla` at both widths; a debugger case reading
a local held in an added register; the `numeric/dense` and `numeric/fourier`
workloads no slower and the size baselines held. The larger kernel these
registers allow is judged by `R22.113`.

Done: Arm64 now has 29 vector registers between calls. Linux, Darwin
and Windows selection cases keep 28 sums without spilling, check the
low-half saves and restores and read both lane widths with indexed
`fmla`. GDB and LLDB read both elements of a local in `v0`. Across 15
dense and Fourier workloads the median paired times on Linux arm64
were within 0.4% of the base. Of 612 Linux and Windows arm64 sizes,
12 fell by 432 bytes each and the rest held. SR-3050 stays open for
the missing explanation of allocation choices. Tier 2 gate run 49934263124
(batch-48) passed.

### R16.95 — x86-64 broadcasts and fused adds reading memory

Status: complete
Depends on: none

A broadcast of a loaded element is two instructions at `x86-64-v3`, a scalar
load and a `vbroadcastsd` from its register, so the twelve-sum kernel of
`numeric/dense` spends twelve instructions a step on six broadcasts. Where
the load has that one reader, in the same block with no store or call
between, the broadcast reads memory itself (`vbroadcastsd` and
`vbroadcastss`), which halves them. By the same rule `vfmadd231pd` and
`vfmadd231ps` take a factor from memory, freeing the register it was loaded
into: that is what a kernel of twelve rows by four columns lacks, since it
needs all sixteen registers and one is the backend's scratch (D5177).

Exit evidence: backend cases for both folds at both widths and for a load
left alone because a store lies between or a second reader exists; the dense
kernel's step counted at six broadcast instructions; a routine of twelve
sums by four columns compiled with no spill; `library_costs.py --part linalg`
and the 1000 by 1000 product timed against the item's base, none slower, with
results bit-identical.

Done: The base already reads all six broadcasts from memory in the dense
kernel. At both float widths a packed fused add now reads a single-use
vector factor through its address when no intervening instruction is
emitted. The twelve-row by four-column loop went from three spills to
none. Against `22ab3b6e53ba` the linalg and 1000 by 1000 product executables
were byte-identical. The latter took 63.08 and 62.40 ms respectively on
the base and candidate over 32 paired runs. SR-3050 stays open for an
explanation of placement choices beyond instruction selection. Gate run
49978149886 (batch-49) passed.

### R16.96 — Optimizing passes rewrite in place

Status: complete
Depends on: none

Takes SR-3453. The optimizing passes rebuild the whole program's code
vector by appending 320-byte instructions, and readers copy a record for
each element they look at: copying is 13% to 17% of a large compile's
samples at `speed` and vector growth another 8% to 18%, and
`Landin.IR.Origins`' `Fenced` sets, a vector of controlled vectors for
each value, 5.3% to 6.4%. `Rewriting`'s `Compact` moves the instructions
it keeps forward and truncates once; hoisting, distinct scalars,
if-conversion, `Loop_Vectors` and `Step_Vectors` rewrite in place or read
by reference; `Fenced` becomes a bounded set of the existing bound of 16
with its overflow cases kept. Inlining's own rebuild stays as it is and
is named as what remains. No emitted byte changes.

Exit evidence: refine's own user instructions and peak resident memory, a
release build compiling `measure-library-linalg`, regex-redux and
pidigits, against the item's base, each change alone and together, with
the shares of copying and vector growth before and after; cases for 0, 16
and 17 origins, a cyclic join and a compaction that removes nothing; the
determinism manifest and every size baseline byte-identical to the base
on every target; `SR-3453` deleted, or cut to the rebuilds left with
their measured cost.

Done: `Landin.IR.Origins.Fenced` uses a bounded 16-element value set with
overflow preserved and reused scratch buffers; `Landin.IR.Rewriting.Compact`
compacts `Code`, `Blocks` and `Assembly_Operands` in place and truncates
once when `Additions` is empty (pre-reserving when non-empty); `Hoisting`,
`Distinct_Scalars`, `If_Conversion`, `Loop_Vectors`, `Step_Vectors`,
`In_Place`, `Simplification` and `Scalar_Replacement` read instructions by
`Constant_Reference`, skip `If_Conversion`'s rebuild when no branches
convert, pre-reserve capacities, and reuse main-loop operand vectors
(`Distinct_Scalars.One` and `Hoisting.Remake` keep local operand scratch).
Release `refine compile --emit asm --optimize speed` user instructions vs
base `97f8cef0398b` (`measure-library-linalg` / `regex-redux` / `pidigits`):
base 17.66B / 9.78B / 3.76B (523.1 / 317.1 / 148.4 MiB RSS); `Origins` alone
-4.23% / -3.82% / -3.68%; `Compact` alone -3.01% / -2.21% / -2.09%; five
passes alone -2.97% / -2.43% / -2.40%; extra readers alone -2.90% / -2.37% /
-2.39%; all together 15.48B (-12.33%, 523.4 MiB) / 8.77B (-10.32%, 317.7
MiB) / 3.38B (-10.04%, 146.0 MiB). Self copying (`memmove`/`memcpy`) fell
21.65% / 17.20% / 17.56% to 15.25% / 11.73% / 12.53%; inclusive
`Code_Vectors.Insert__4` fell 2.00% / 1.62% / 1.23% to 0.58% / 0.50% /
0.55%. All 80,190 determinism manifest entries (310 fixtures, all targets)
are byte-identical (`sha256: 5477fa19...`); `modes` (38,620 requests) had 0
disagreements; 8-target `measure.py size` compared against `97f8cef0398b`
across 3,744 configurations (0 moves, 0 undeclared, 0 unrecorded; Darwin and
FreeBSD size lanes pending batch gate); `scaling.sh` passed. `ir opt` covers empty-set via unseeded cycle (`Fenced`
directly), 16/17 origins, seeded cycle and no-op compaction. `SR-3453` is
cut to `Inlining` (6.54% to 7.87% inclusive). Batch 56 gate: run `50497291916`.

### R16.97 — Cortex-M's 64-bit values in register pairs

Status: complete
Depends on: none
Review: required

Takes `SR-3452`. Cortex-M keeps a 64-bit value in frame slots and forms a
constant 64-bit rotate from two shifts stored, reloaded and joined:
`cmp-siphash-vectors` retires 5.21 times x86-64-v1's instructions on
armv7-m and 5.49 on armv6-m, `library-integer` 3.45 and 4.84, and at
armv7-m `speed/auto` 44.5% of `siphash`'s instructions are sp-relative
loads and stores. A 64-bit value is held in a register pair across its
operations where registers allow, and a constant rotate takes Thumb-2's
shifted-operand form, about four instructions where there are about 25.
The item first counts how many pairs armv6-m's low registers hold; if
armv6-m does not gain, the change stays with the Thumb-2 levels and the
item says so. The literal pool that lands on a loop's path at armv6-m
`size` is a second part, measured apart and kept only if no
configuration's count rises.

Exit evidence: `cmp-siphash-vectors`' and `library-integer`'s instruction
counts at armv6-m, armv7-m, armv7e-m and armv8-m.main against the item's
base, with no firmware workload's count up at any level and profile;
backend cases for a pair live across a block, a pair spilled under
pressure, rotates by 1, 13, 31, 32, 33 and 63 and the Thumb-1 fallback;
the SipHash and SHA-2 vectors and `core/big`'s Cortex-M0 fixtures
unchanged in output; every image within its flash limit and the firmware
workloads' `.text` not larger in aggregate; boards re-recorded under the
rig's lock; `SR-3452` deleted, or cut to the part left.

Done: at the Thumb-2 levels an eight-byte integer is held in r4:r5, r6:r7
or, at `speed`, r8:r10 (D6937), a constant rotation is one `ror` or two
shifted-operand `orr` (D6938), and a literal pool goes behind an
unconditional jump rather than behind a branch around it (D6939).
armv6-m keeps the homes: its two low pairs are the registers its loops
write, and holding them gained nothing. Against `97f8cef0398b`,
`cmp-siphash-vectors` fell 15.0% at armv6-m `size/auto` (282,753 to
240,352), 14.5% at `speed`, and 33.3% and 36.2% at the three Thumb-2
levels; `library-integer` fell 2.1% at armv6-m and 13.1% and 12.6% at
Thumb-2. Of the 648 Cortex-M0 configurations 456 fell and none rose; the
pool part alone, measured against the same compiler without it, lowered
417 and raised none, and moved SipHash's armv6-m pool out of its message
loop. Firmware `.text` fell in aggregate at every level and profile. A
pair read only by the next value takes no pair, which had cost
`fractional-sine-q31` 128 instructions. Three reviews found a slot's
registers given to its next value while the old one was still needed:
across another store into the slot (9 for 10), by a widening of the old
value (10 for 2) and by an element access's index (`data[10]` for
`data[2]`); the last two were already wrong at `speed` on the base,
through D2307's sharing of a word slot. Sharing now refuses all three.
A fourth review found a spilled pair given the frame home of an element
access's index before the access read it; frame homes now keep such an
index as registers do. Batch 58's gate found the first case wrong on
RV32 at `speed` too, through its own D2307 sharing, which missed another
store into the slot; it now refuses one. Backend cases and `runtime/u64-register-pairs`
pin rotations by 1, 13, 31, 32, 33 and 63, a pair across a loop, seven
pairs live at once and the five reviewed cases. The RP2040, RP2350 and STM32H753 boards were re-recorded
under the rig's lock, RAM and boot, the cached STM32H753 profile too. `SR-3452` is deleted; `SR-4277` holds
two costs left, `SR-4276` the measuring friction met. Batch 58 gate
`50568182271` (72 jobs) and boards `50568190015` (89 jobs) passed on
`c2f6b4d8b4aa`.

### R16.98 — Vectors built from scalars in one or two instructions

Status: complete
Depends on: none
Review: required

Takes `SR-3773` and `SR-4092`. `Landin.IR.Step_Vectors` builds each
vector from scalars by a broadcast and a chain of lane insertions, about
seven instructions a vector, extracts each lane again and moves values
through address slots, so `spectral-norm`'s vectorized loop retires
8,546,941 x86-64 instructions where its scalar base retired 7,710,941.
x86-64 packs a vector of W scalars in one or two instructions, or loads
it where the scalars are adjacent in memory, and extracts each half once.
Arm64 is measured again with the cheaper build and the pass is enabled
there only if time and instructions both gain. On arm64 a direct
`panel[pb]` load and a constant lane expression such as `lanes - 1`
select the indexed `fmla`, and `numeric/dense/products.ldn` loses its
redundant initializer and extra lane arguments.

Exit evidence: `spectral-norm`'s retired x86-64 instructions below its
scalar base with its time no worse than the item's base, and results
bit-identical on every hosted target; selection cases for the packed
build and the single extraction at both float widths, with distinct
lanes, a tail and signed zeros; arm64's decision recorded with its
figures; the dense kernel's emitted loop unchanged in instructions and
spills after the source cleanup, at both widths on Linux, macOS and
Windows arm64, and `dense-multiply-fused`'s bits unchanged;
`library_costs.py --part linalg` and the size baselines held; `SR-3773`
and `SR-4092` deleted.

Done: At `x86-64-v3` the loop builds two pairs and joins them, folds the
adjacent load and reads the high half once. Four separate doubles take
three instructions in total. Eight singles take seven. At order 100
`spectral-norm` retired 7,442,119 instructions against 7,706,119 scalar
and 8,542,119 before this change. At 5,500 its median fell from 2.041 s
to 1.824 s. Arm64 stays scalar because even a single `zip1` took 6,734,672
instructions against 6,502,672 with essentially the same time (D6160).
Direct panel loads and folded lane indices now select indexed `fmla`
without dummy copies or extra arguments. Both dense loops match their
original instructions on Linux, macOS and Windows arm64. Removed
`SR-3773` and `SR-4092`. Batch 58 gate `50568182271` (72 jobs) and boards
`50568190015` (89 jobs) passed on `c2f6b4d8b4aa`.

### R16.99 — Hosted frames without a cell for a slot nothing reads

Status: complete
Depends on: none
Review: required

Takes `SR-4102`. After `R16.87` drops an unread store its slot still
takes frame space: the `ct_eq` wrapper of
`compiler/tests/crypto/control.ldn` grew from 48 to 64 bytes on x86-64
and arm64 at `speed`, and RV64's 17 workloads retire 0.12% more
instructions at `speed/auto`, 268,534 of them in k-nucleotide. The item
first explains each byte of that frame and traces k-nucleotide's count
apart from the frame, then omits the cell of a private named slot with no
live interval. Result, address-taken and escaping slots, ABI homes,
`--debug=full` homes and the slots a wipe writes keep theirs.

Exit evidence: the wrapper's frame back at 48 bytes on x86-64 and arm64
with its full-debug locations unchanged, or the space shown to be
required; each of RV64's 17 workloads at or below its count before
`R16.87`, or k-nucleotide's cause stated; no new spill in any measured
workload; `R29.10`'s wipe and barrier controls passing on all eleven
native targets; `SR-4102` deleted, or cut to what is left.

Done: Hosted allocators omit unused private named scalar homes at size
and speed, including RV64's stack fallback. Both wrapper frames fell to
48 bytes with full debug unchanged. The earlier RV64 increase came from
longer stack addresses in `rehash`. All 17 original counts beat the old
baseline. Against this item's base, 12 of 19 fell and seven held steady.
Spills stayed unchanged on all three Linux architectures. The eleven
native wipe controls passed. This settles `SR-4102`. SR-4286 keeps the
unnamed slots and SR-3050 the missing placement report. Gate run
50627473025 passed (73 jobs).

### R16.100 — Named results and fields held in registers across a loop

Status: complete
Depends on: R16.99
Review: required

Takes from `SR-2543` its loop parts on the hosted backends. A scalar
named result written inside a loop costs no more than a local assigned at
the exit: `descriptive_sum`'s named-result form kept `sum` on its `fadd`
chain through the frame, which `R22.111` wrote around in the library. A
load through a reference parameter that no store in the loop reaches
moves before the loop, and a field the loop updates stays in a register
to the loop's exits. A trap or a call in the loop still sees the field in
memory, and `--debug=full` keeps both homes current at every stop, as
`R16.87` kept them. Once that holds, `strings/regex/dfa.ldn`'s copies of
its fields into locals go, if no slower.

Exit evidence: a fixture holding the named-result and the local form of
one loop, with no stack access an iteration for the result at `speed` on
x86-64 and arm64 and the two forms' times within noise; IR and backend
cases for each rule and each refusal (a store that may reach the field, a
call, a trap, an early and a second exit, a loop that does not run);
debugger cases reading the result and the field under `--debug=full`;
regex-redux, `library-text` and `library-methods` counted and timed
against the item's base with none slower, and RV64's total instructions
not up; `text-parse-f64` timed at two placements 32 bytes apart on arm64;
`SR-2543` cut to what is left, the `for` element alias, the copied body's
parameter slot and pressure-weighed placement.

Done: D7277 splits small named results and keeps direct fields of a
single `inout` record in scalars when the whole routine proves it safe.
A first-visit guard keeps skipped reads off zero-trip and early exits.
The named and local loops have no stack traffic per iteration and took
18.32 ms each on x86-64 and 10.28 ms each on arm64. The DFA reads its
scalar fields directly. All three workload counts fell on both targets
and the timings showed no clear slowdown. RV64 fell by 441,844
instructions. The two arm64 parse placements took 83.49 and 83.68 ms.
`SR-2543` retains loop-scoped field promotion, the element alias, copied
parameter and placement work. Gate run 50664249121 passed (72 jobs).

### R16.101 — Specialized instances without their tables

Status: complete
Depends on: none
Review: required

Takes `SR-4021`. A generic instance whose every evidence call
`--specialize` made direct still takes its tables as parameters, and its
callers still pass them: `runtime/data-serdes`'s generic read over
MessagePack spills an unused table pointer and is nine instructions
longer than the function naming the format. The item first measures
whether that parameter is the difference at all. If it is, an instance
whose tables are all proven and otherwise unread drops them, and its
direct callers stop passing them; if the 5% to 7% has another cause, the
item records the cause and stops.

Exit evidence: the fixture's generic MessagePack and JSON reads and
writes within noise of those naming the format at `speed` and `size`, on
x86-64 and arm64; `core/map`'s and `core/sort`'s workloads with equal or
fewer instructions and no larger `.text`; output byte-identical with
`--specialize=off`; the verifier, the C ABI fixtures and a `--debug=full`
session stepping through a specialized function unchanged; `SR-4021`
deleted, or rewritten to the cause found.

Done: on 97f8cef0398b the table parameter was the whole remaining
instruction difference at `speed` on x86-64. D6957 drops a table nothing
in a proven instance reads, and its argument at every call. At `speed` the
generic reads and writes now retire exactly the instructions of those
naming the format on x86-64, though x86-64 elapsed time was not
measured under control; arm64 timings are within 1%. The `size`
criterion is not met: there the table is not the cause, since D211's cost
weighing declines the generic's three instances, which stay indirect and
up to 3% slower on arm64; `SR-4287` records it. `core/map` and `core/sort`
retire up to 0.5% fewer instructions at `speed` (`sort-f64` 21%, a copy
D339's budget now admits), with smaller `.text`. With `--specialize=off`
the base and the change emit byte-identical assembly for every runtime
fixture they target, on x86-64 at `speed` and `size` and the
specialization fixtures on arm64, given each fixture's roots, link and sources:
3,163 comparisons. `SR-4021` is deleted; SR-4286 records the frame space the
unread slots keep. Batch 56 gate: run `50497291916`.

### R16.102 — X.509 within the 32 KiB reference, and TLS on firmware measured

Status: complete
Depends on: none
Review: required

`core/x509`'s DER parser and Ed25519 verifier, in
`runtime/library-shared-x509`, overflow the 32 KiB reference flash at
`size` and `speed` on the two RV32 lanes that
`compiler/tests/cortex-m/corpus.json` records: by 4,556 bytes at `size`
and 2,860 at `speed/auto` on `esp32c3`, and by 3,788 and 2,092 on
`sifive-e`. On the Cortex-M lanes the optimized profiles fit and only
`none/off` overflows, by 28,404 bytes on the default map and 26,340 on
`mps2-an505`. The RV32 cut is taken where the measurement puts it, in the
code the compiler emits or, with the library lane, in the parser and the
compact curve path, and the Cortex-M fit is held rather than recovered.
The item needs no host timing, so it waits for no library measurement.
TLS streams exceed the constrained firmware stack, so their flash is
only measured, on the 64 KiB-and-up class rather than the reference.

Exit evidence: the parser and verifier within the 32 KiB reference at
`size/auto` and `speed/auto` on `esp32c3` and `sifive-e`, their
optimized-profile limit entries removed; the same profiles still within
the reference on every Cortex-M map, held by a gated size baseline; the
peak stack of `verify` on Cortex-M0 stated; a TLS client with a minimal
profile built for a Cortex-M4 or M33 map and its flash recorded; no
other firmware image over its limit.

Done: Keeping Gregorian day arithmetic in 32 bits removed wide division
from X.509 validity checks. The unchanged certificate fixture ran at
`size/auto` and `speed/auto` in 32,625 and 30,961 bytes on esp32c3 and
32,369 and 30,705 on sifive-e. The corpus now enforces 32 KiB even
where an unoptimized limit could mask growth. The [measurements](docs/measurement.md#certificate-verification-and-tls-on-firmware)
include all three Cortex-M maps, the M0 verifier's observed stack peaks
and the 67,844-byte M33 TLS client link. SR-2746 retains the broader
image selection and reporting issues. Gate run 51084799576 passed.

### R16.103 — 128-bit arithmetic fast and out of line, on every target

Status: complete
Depends on: none
Review: required

Every `u128` and `i128` quotient and remainder is a branchless
128-iteration restoring loop that the lowering emits inline at each site,
its values in frame slots, with no short path for a zero high word or a
64-bit divisor; on arm64 it takes 84 to 166 times libgcc's time, and on
32-bit targets each 64-bit step expands again, which is `SR-4715`'s
flash. The product builds every 64-by-64 product from four 32-bit partial
products and relies on the simplifier to recognise a high multiply,
which the 9.4-times wide product suggests it does not. The product emits
the high multiply directly on x86-64, arm64 and RV64; the divide becomes
one shared routine a program, with a 64-by-64 path when both high words
are zero, a 128-by-64 path and normalized long division otherwise, called
out of line on every target, and on 32-bit targets the 128-bit multiply is
shared too. `SR-4735`'s lowering refusal of an `i128` assignment from a
narrower word is fixed with its fixtures. No constant-time caller may
rely on the old divide's accidental timing.

Exit evidence: on arm64 and x86-64, division and remainder within twice
libgcc's time, the wrapped and wide products within 1.5 times GCC's and
the checked `i128` product within 3 times; `SR-4735`'s fixtures passing;
on Cortex-M0, `quotient`'s flash halved or better and the three
`scaled-*` fixtures back on `cortex-m0` at `none/off`, `SR-4715`'s
limits removed and the row closed; board records re-recorded where they
move; every other size and time baseline held.

Done: Each program's quotients and remainders call one shared routine
per signedness: a 64-by-64 path, a 128-by-64 path and normalized long
division on 64-bit targets, a restoring loop of 128 passes on 32-bit
ones, where the products share a routine too; x86-64, arm64 and RV64
form the high word with their high multiply (D7901). Quotients run 20 to
37 times faster than before on arm64 and 9 to 14 times on x86-64, but
still take 2.1 to 5.4 and 2.9 to 8.2 times libgcc's time, and the
products 1.7 to 7.8 times GCC's: the ratios were not met, and as Q-1516's
default option, which the manager took while it waits for an answer,
what is left, the IR operations and flag-using selection, moved to
R16.105. On Cortex-M0, `quotient` fell from 6,038 to 2,772 bytes and the
three `scaled-*` fixtures run at every profile; RV32's lanes keep
D698 limits at `none/off`. `SR-4735` is deleted and `SR-4715` keeps only
R34.90's x86-64 carry; a compound update inside a fixed-parameter
routine now reaches its routine, and only `numeric/scaled` uses the wide types, so no constant-time caller
depended on the old loop. Fifteen board images moved and were
re-recorded; rp2040's records already differed from the base's images
and were left alone. Candidate gate `51767947568` passed.

### R16.104 — Hardware `f16`/`bf16` conversions, scalar and in loops

Status: complete
Depends on: none
Review: required

`numeric/reduced` widens `f16` by an integer decode with a normalizing
loop for subnormals and narrows through an encode from `f64`, so
narrowing takes 24.6 times and widening 5.0 times GCC's time on arm64,
and `bf16` 1.7 to 2.3 times. The compiler gains a conversion between
`f16` and `f32`, and from `f64` where the instruction set has one: arm64
`fcvt`, with `fcvtl`/`fcvtn` in vector loops, and x86-64-v3's F16C
`vcvtph2ps`/`vcvtps2ph`. Cortex-M0, RV32, RV64GC without Zfh and
x86-64-v1/v2 keep the software path. A widened NaN takes the hardware's
quieted value with its payload rather than the canonical positive quiet
NaN, as the maintainer approved, and the decision is recorded in
`spec.md`; narrowing still refuses an overflow the hardware would turn
into an infinity, and on x86-64 only a source known to be a widened
`f32` avoids double rounding. In the library, `bf16` narrows from `f32`
directly and its widening loops vectorize as shifts.

Exit evidence: the NaN decision in `spec.md`'s register with a fixture
that pins it; on arm64 and x86-64-v3, narrowing within twice GCC's time
and widening within 1.5 times, scalar and in a vector loop; the software
path's results unchanged on the targets that keep it; firmware sizes
unchanged and every other baseline held.

Done: D7981 adds `compiler.widen_half` and `compiler.narrow_half`, one
`fcvt` on arm64 and F16C's `vcvtph2ps`/`vcvtps2ph` at `x86-64-v3`, refused
as L0710 elsewhere, and D7982 records the widened NaN as the unit's,
quieted with its sign and payload, pinned by
`runtime/compiler-half-conversion` and `runtime/reduced-precision`.
`numeric/reduced` selects them where the unit converts; x86-64 narrows an
`f64` by rounding it to odd as an `f32` first, and no narrowing path calls
out of its loop. Against GCC, arm64 widening went from 5.03 to 2.59 times
and narrowing from 23.0 to 2.76, x86-64-v3 from 6.01 to 2.18 and 18.5 to
4.45; `bf16` is 0.10 to 2.24 times. The 1.5- and 2-times criteria and the
vector loops are not met: `Loop_Vectors` takes one lane type and refuses
conversions and the measurement's integer fold, which alone costs about
GCC's whole loop. The maintainer closed the item so (Q-1536), and
R16.106 takes `SR-4827`'s vector work. The software paths' results are unchanged, and so is their code: built
from the same fixtures, the base and the change give firmware images of
one size, differing only in a source line and the source hash.
`runtime/reduced-precision`'s own images grew with its new checks of the
widened NaNs, by 112 to 656 bytes on Cortex-M0, and every image fits.
Candidate gate `51767947568` passed.

### R16.105 — 128-bit division and products at libgcc's speed

Status: planned
Depends on: R16.103, R37
Review: required

R16.103's shared routines leave a divide at about 200 cycles on arm64
where libgcc's takes 45, though both take the same steps: values crossing
blocks pass through frame slots, every variable shift of the
normalization carries its test for a count of 64, each comparison goes
through a `setcc` and two zero-extensions, and there is no count of
leading zeros or x86-64 128-by-64 `divq` to select. The IR gains a count
of leading zeros (arm64 `clz`, x86-64 `lzcnt`, RISC-V Zbb `clz`) and a
128-by-64 divide that x86-64 selects as `divq` behind the quotient's
overflow test, and the backends branch on comparison flags without
materializing them, which also lets a 128-bit sum's carry be one `adc`
as `SR-4715` asks. The checked `i128` product's range checks of
constant zeros fold away. These change every program's code, so their
baselines move with them.

Exit evidence: on arm64 and x86-64, division and remainder within twice
libgcc's time, the wrapped and wide products within 1.5 times GCC's and
the checked `i128` product within 3 times, by `scripts/library_costs.py`;
the wide fixtures passing on every target; firmware images within their
limits and every size and time baseline that moves recorded.

### R16.106 — Conversions between `f16`, `bf16` and `f32` in vector loops

Status: planned
Depends on: R16.104, R37
Review: required

Takes `SR-4827`, planned on Q-1536 (2026-12-25). R16.104 made every
scalar conversion of a binary16 or bfloat16 one instruction or a few
integer operations on arm64 and at `x86-64-v3`, but no loop that converts
vectorizes: `Landin.IR.Loop_Vectors` takes one lane type a loop and
refuses a conversion, so a loop reading `u16` and writing `f32` stays
scalar where GCC uses `fcvtl`/`fcvtn` on arm64 and
`vcvtph2ps`/`vcvtps2ph` on `ymm` registers, and it refuses a carried
wrapping integer sum, which alone costs about GCC's whole conversion
loop. `Loop_Vectors` gains lanes that change width through a
conversion, both vector backends select the widening and narrowing
instructions on lanes, and a wrapping integer sum becomes a reduction.
On x86-64 the narrowing loop no longer carries its `f32` through a
general register and a frame slot to reach `vcvtps2ph`.

Exit evidence: in `measure-library-numerics`, widening within 1.5 times
GCC's time and narrowing within twice, scalar and in a vector loop, on
arm64 and x86-64-v3; `SR-4827` closed; every other size and time
baseline held.

### R16.107 — Self-hosted compiler throughput and editor latency at parity with Ada

Status: planned
Depends on: R37
Review: required

Close the post-switch gap between the `R37` switch tolerances and strict
parity (`<= 1.00x` Ada) for compiler execution speed. Profile the
self-hosted `refine` on itself, the compile-time benchmark programs and
large editor files, and optimize the measured compiler-workload hotspots
(including hash-table lookup, spelling interning and IR pass loops).

Exit evidence: paired comparisons against the last Ada release compiler
show median `refine compile` wall time (at `none`, `size` and `speed`),
clean Stage-2 self-rebuild time and median `refine check`/`fmt`/`lsp`
edit latency all `<= 1.00x` Ada, with scaling preserved and all size and
time baselines held.

### R16.108 — Self-hosted compiler peak memory and emitted-code parity with Ada

Status: planned
Depends on: R37
Review: required

Close any remaining post-switch gap from `R37`'s relaxed tolerances to
`<= 1.00x` Ada for compiler memory footprint, executable size and emitted
code quality. Profile arena and table peak RSS during large compiles and
self-rebuilds, tighten compiler allocation lifetimes and eliminate any
residual emitted size, instruction, cycle, stack or hosted wall-time
regressions left within `R37`'s switch band.

Exit evidence: paired measurements against the last Ada release compiler
show peak compile and self-rebuild RSS `<= 1.00x` Ada, stripped compiler
and split-command executable sizes `<= 1.00x` Ada, and emitted code size,
deterministic instruction/cycle counts, firmware stack and hosted wall
geometric mean all `<= 1.00x` Ada, with updated baselines recorded.

### R16 gate

Standing invariant: every supported target, CPU feature level and
optimization profile remains under the committed size and time regression
baselines (`docs/measurement.md`), with unchanged behavior, ABI and debugger
evidence.

## R22 — Library optimization (continuous)

Measured library performance against reference implementations
(`scripts/library_costs.py`). The third roadmap established the library
baselines and landed its first optimization rounds.

### R22.110 — `core/map`'s buckets in 16 bytes

Status: complete
Depends on: none

Carried from the third roadmap, planned on Q-1046 (2026-12-10): a map holds
at most `2^32` entries on every target. Changing a `core/map` bucket's dense
index and insertion-order links to `u32` halves each bucket from 32 bytes to
16 bytes, cutting last-level cache misses on `map-remove-u64` by ~38% and
wall time on `map-remove-u64` and `map-count-u64` by ~20-25%. Inserting past
`2^32` entries fails as running out of memory does, documented in `core/map`.

Exit evidence: `library_costs.py` showing the map operations lower than their
baselines and `k-nucleotide` timed; the `2^32` limit refused as documented;
every firmware image reaching `core/map` within its size limit; no other
workload regressed.

Done: D6653 keeps each bucket in 16 bytes, including the high bits
needed to link 2^33 slots. Module tests pin the 2^32 entry limit and
replacement at the limit. Paired x86-64 timings against 6658a73d9055 cut
map removal by 19%, integer counting by 8% and k-nucleotide by 9%.
The tour now describes the private fields. One 800-byte arena fixture
tests rollback on both word widths, and its RV32 limits no longer quote
stale sizes. SR-2746 and SR-3070 remain open. Gate `50052199607` passed.

### R22.111 — `numeric/statistics`'s `descriptive_sum` loop

Status: complete
Depends on: none

Carried from the third roadmap (planned on the maintainer's word of
2026-12-12 for the library half of `SR-3783`, split into `SR-3785`; the compiler
half — promoting named results to registers across a loop — stays open in
SR-2543). Bounded to `numeric/statistics/descriptive.ldn` (no compiler or
backend change): keep `sum`, `finite` and `same` in locals inside
`descriptive_sum` and assign the named results after the loop; hoist the
per-element scaled select (`value * factor`) out of the unscaled loop where
the code allows; and drop the per-element `math.is_finite(x)` test (a finite
final sum proves every element finite; rescan only on a non-finite sum).

Exit evidence: by `library_costs.py --part methods`, measured base against
change on one machine of each recorded kind (x86-64 and arm64),
`statistics-variance-f64` and `statistics-variance-f32` back to at most
their earlier times — or stating what remains for SR-2543's compiler work;
results bit-identical; non-finite and overflow-handling behaviour (D5743)
kept and pinned by `runtime/statistics-moments`; `SR-3785` deleted.

Done: The ordinary sum keeps its running values local and checks finiteness
after the loop. Only a non-finite result calls for a scan, and only overflow
of finite inputs calls for scaling. Moving that scan into the mean also
kept the unoptimized SiFive E image within flash. Paired variance times
(f64, f32) fell from 3.010, 2.984 to 2.025, 1.997 ms on arm64 and from
5.964, 5.328 to 2.854, 2.711 ms on x86-64. Both matched or beat the earlier
loop on each host. All 150 sampled result words per architecture matched
the base, including D5743's edges. Deleted `SR-3785`. SR-2543 records the
comparison and retains the compiler work. Gate `50052199607` passed.

### R22.112 — `numeric/dense`'s packing, first write and panels

Status: complete
Depends on: none

Against OpenBLAS on one core the product of two 1000 by 1000 `f64` matrices
takes 1.21 times as long on x86-64, but 256 by 256 takes 1.84 times (`f32`
2.35), and the factorizations, eigenvalues and singular values 1.9 to 3.8
times on the two hosts: the cost is around the kernel. Library work only, in
three parts:

- **Packing.** At `x86-64-v3` `choose_blocking` rounds `b`'s panel down to
  six columns, so 256 and 1,000 columns each leave four for a second panel,
  and all of `a` is packed again for them. Cut the blocks so that those
  columns share the panel, within `product_scratch`'s present length. Pack
  unit-stride operands by whole vectors, and walk column-major matrices down
  their columns in `elements.ldn`'s `fill_matrix`, `copy_matrix`,
  `scale_matrix` and `add_matrices`, which now walk along the rows.
- **First write.** With `beta == 0` the product clears `c` and reads the
  zeros back. Write `+0 + alpha * sum` directly on the first block of the
  depth, never reading `c`, with an empty depth, a zero `alpha` and signed
  zeros as now.
- **Level 1 and 2, and panels.** Give `trsm`, `trmm` and `syrk` blocked forms
  that send their rectangular parts through `multiply`, and use them in the
  LU, Cholesky and QR panels; Cholesky's diagonal blocks stop computing the
  half they discard. Vectorize unit-stride `gemv`, `symv` and `axpy`.

Vector forms sit under `library_kernels`, and firmware keeps the unblocked
routines. The product's bits stay D5177's. A `gemv` or `symv` form that would
add in another order than today's is a maintainer's question first.

Exit evidence: the time of packing, kernel, result write and panels measured
apart before and after; `a` packed once for 256 and 1,000 columns, shown by a
count; `library_costs.py --part linalg` against the item's base on x86-64 and
arm64, with both 256 by 256 products and LU, Cholesky and QR faster and no
operation slower; `dense-multiply-fused`, the `dense-blas-level-*` and LAPACK
fixtures passing with `library_kernels` true and false, with added cases for
`beta == 0` over a `c` holding NaN and for column counts either side of a
multiple of six; firmware images within their size limits.

Done: The padded panel fits the existing scratch and halves the counted
packing of `a` at 256 and 1,000 columns. The first write skips the read
even over NaN. Tests cover six-column boundaries and a one-row view whose
unused stride could overflow. Unit-stride vectors preserve the sum order,
and hosted factorizations use blocked updates. In nine paired runs against
the base, the 256-square products took 39% and 27% less time on x86-64
(`f64`, `f32`) and 9% and 13% less on arm64. LU, Cholesky and QR won
every pair on both hosts. No slowdown reproduced in follow-up runs.
All 63 dense fixtures passed with kernels on and off. Firmware keeps
the small fill loop to fit SiFive E flash. Removed stale
single-host figures and corrected the scratch reference (`SR-3828`).
Tier 2 gate run 49934263124 (batch-48) passed.

### R22.113 — Wider `numeric/dense` kernels

Status: complete
Depends on: R16.94, R16.95

The arm64 kernel keeps eight vector sums, too few to fill the fused units of
a wide core, and its 1000 by 1000 `f64` product takes 2.05 times OpenBLAS's
time. With `R16.94`'s registers it grows to eight rows by four or six columns
of `f64` (sixteen by four or six of `f32`), reading `b` as whole vectors whose
lanes feed the indexed `fmla`. At `x86-64-v3` `R16.95`'s folds let twelve rows
by four columns of `f64` (twenty-four by four of `f32`) run without a spill,
and four columns divide 256 evenly; it replaces eight by six only where it
measures faster. Each shape keeps D5177's rule, the depth cut the same on
every kernel and each sum fused in order of depth, so the bits do not move;
`row_block` stays a multiple of the kernel's rows and `product_scratch`'s
length still suffices.

Exit evidence: each candidate shape timed on packed operands on x86-64 and
arm64 with its spills counted, and the fastest kept on each; the 1000 by 1000
product and `library_costs.py --part linalg` against OpenBLAS and the item's
base, with arm64's products faster and no operation slower;
`dense-multiply-fused`'s recorded bits unchanged on every hosted target, at
every level and with `library_kernels` false; D5177 amended with the shapes
chosen and those rejected.

Done: Arm64 keeps sixteen sums without spills. The 1000 by 1000
`f64` product fell from 65.2 to 49.2 ms, 1.52 times OpenBLAS, and
the two 256 by 256 products took 26% and 30% less time. Six columns
spilled. At `x86-64-v3` the spill-free twelve by four lost to eight
by six. D5177 records the trials. The timing script now selects the
checkout's library even with another tree's compiler. `SR-4092` records
the extra copies and lane arguments needed for indexed `fmla`. Gate
`50018152986` passed.

### R22.114 — `core/big`'s base cases, GCD, decimal and quotients

Status: complete
Depends on: none

`core/big` takes 2.8 to 5.1 times GMP's time on the library's five integer
operations, and `pidigits` 3.6 to 3.7 times C's. `R16.93` takes the compiler's
share; this item takes the library's, each part measured on its own and kept
only if it pays:

- **Base cases.** A two-limb `add_multiply_2`, unrolled, for schoolbook
  products, and a two-limb Montgomery reduction, `redc_2`; squaring that
  fuses its doubling and diagonal into the rows; and `divide_by_reciprocal`
  written out in `estimate_limb`, as `divide_limb` already has it, since a
  routine of two results is not inlined.
- **GCD.** `lehmer_steps` caps its cofactors at 32 bits, so a batch removes
  about half a limb. A two-limb window with 64-bit cofactors, as GMP's
  `hgcd2`, removes about a whole one and halves the full-length passes.
- **Decimal.** Divide by the odd powers `5^k` and shift for the twos, so the
  divisors are about 30% shorter, and keep the fixed `10^19` divisor's
  reciprocal rather than computing it for every chunk.
- **Quotients.** A public `big.quotient_truncating` returns the quotient
  alone. A one-limb quotient comes from the leading limbs and reads the rest
  only when they do not decide it. `pidigits` uses it where the C program
  calls `mpz_tdiv_q`.

Cutoffs between methods are swept again afterwards, and again if `R16.93`
lands later. New code is hosted only where a firmware image would grow.
Higher Toom steps and transforms, which the gap above 65,536 bits needs, are
outside this item.

Exit evidence: `library_costs.py --part numbers`, the limb-size sweep of
`big_oracle.py time` and `pidigits` on x86-64 and arm64 against GMP and the
item's base, each part's own gain stated, `big-gcd`, `big-decimal`,
`big-power-modulo` and `pidigits` faster and no size slower; the integer
oracle passing with added cases for carries through both limbs, Fibonacci
and coprime GCDs, quotient estimates that need correcting and aliased
operands; `big.quotient_truncating` documented with a fixture; firmware
images within their size limits.

Done: Against `22ab3b6e53ba` on x86-64 and arm64 respectively, the wider
Lehmer window cut GCD time by 63% and 54%, decimal conversion took 23%
and 22% less time and fused squaring cut modular power time by 6% and 9%.
`pidigits` took 16% and 14% less time with `big.quotient_truncating`.
The two-row product and reduction lost on at least one host. Small
products skip the scratch calculation. The oracle covers carries,
Fibonacci pairs, corrected estimates and aliases. The timing sweep now
allows for intermediate lengths needing more scratch than its endpoint,
and the library guide distinguishes 32-bit and 64-bit limbs. Gate run
49978149886 (batch-49) passed.

### R22.115 — The library measured again, with parts for the new modules

Status: complete
Depends on: none

`library-costs.md`'s table of every operation predates `R22.110` to
`R22.114` and `R16.87` to `R16.95`, and the modules added since have no
part at all: `compiler/tests/measure/library/` holds `data`, `linalg`,
`methods`, `numbers` and `text` only. Two parts are added, each with
reference programs and its workload: `wire` for `core/json`,
`core/cbor`, `core/msgpack`, `core/csv`, `core/toml`, `core/data/xml`,
`strings/base64`, `strings/hex`, `strings/url` and `core/date`'s text,
against one widely used C or C++ library a format at the pinned nixpkgs
revision; and `crypto` for `core/sha2`, `core/sha3`, `core/blake3`,
`core/hmac`, `core/chacha`, `core/gcm` and `core/curve25519`, against a
portable C implementation built without hardware acceleration, with the
accelerated library beside it for information. Which references stand
for each format is recorded as a decision. Then one whole-library run on
each machine and `docs/benchmarks.md`'s programs measured again in the
same session. This item changes no library code.

Exit evidence: both whole-library runs kept, every operation's result
agreeing with its reference; the two new workloads' size, count and time
baselines recorded on every target their set runs on, with the seconds
they add to each lane stated; the table of every operation and the part
means regenerated, each new leader attributed to the library or the
compiler; `docs/benchmarks.md` and the performance page current.

Done: Added `wire` (23 operations, 10 modules) and `crypto` (15 operations,
7 modules, portable C primary and wolfSSL 5.9.1 / libblake3 second
references per maintainer decision) under `compiler/tests/measure/library/`
and `compiler/tests/fixtures/runtime/measure-library-{wire,crypto}`, with
reference choices recorded in `D6917` (noting the handwritten C++ RFC 4180
streaming-loop exception for CSV, as pinned nixpkgs's `rapidcsv` 8.99 is
DOM-only). Recorded 288 size baseline keys
across the five nix hosted targets (`linux-x86-64`, `linux-arm64`,
`linux-rv64`, `windows-x86-64`, `windows-arm64`; +44 s combined) and 72
`linux-rv64` instruction keys (+21 s); `library-wire` and `library-crypto`
`all 1` run in 0.45 s and 0.67 s (`pair_seconds` 6 and 8). Ran the full
7-part library comparison and Benchmarks Game on a rented Hetzner CCX33
(x86-64) and the Cortex-X925 arm64 workstation at `97f8cef0398b`
(`library-runs/2026-12-19-*`, `benchmarks-runs/2026-12-19-*`): 155 primary
rows (154 ratios, 153 checked agreements, `cache-clean-cacheless` unreferenced,
`text-format-f64` `compare: none`) and 21 agreeing second references, zero
disagreements; part geometric means x86-64/arm64 are `methods` 1.08/0.99,
`wire` 1.25/1.66, `linalg` 1.72/2.07, `text` 1.89/2.01, `numbers` 2.11/2.36,
`data` 2.29/2.26, `crypto` 10.85/12.53 portable C (52.12/16.85 vs wolfSSL
5.9.1 over 14 ops); Benchmarks Game geometric mean dropped to 1.23x C on
CCX33 and 1.15x C on Cortex-X925. Regenerated `library-costs.md` with all
new leaders attributed, updated `docs/benchmarks.md`, `docs/measurement.md`
and the performance dashboard. The 144 `darwin-arm64` (36), `freebsd-x86-64`
(72) and `freebsd-arm64` (36) size keys for `library-wire` and `library-crypto`
were recorded in `c8be8fe55` from gate 50591852344. No library code changed. Batch 56 gate: run `50497291916`.

### R22.116 — An exact high product in `trig_f32`

Status: complete
Depends on: none

Takes `SR-2756`'s `trig_f32` clause. `core/math`'s `multiply_high` drops
the low product and is not a product's high word, and on a Cortex-X925
the integer `trig_f32` takes 36% more cycles in a loop of `f32` cosines
than the reduction it replaced. `trig_f32` takes the carry-complete high
product at its square, polynomial and tangent sites, each measured apart,
keeping the small-target path where a target lacks the instruction and
importing nothing from `core/big`.

Exit evidence: the high product selected as one instruction on x86-64,
arm64 and RV64; `math_oracle.py`'s exhaustive check of sine, cosine and
tangent over every `f32` encoding passing with no bound weakened, the
changed results listed against the oracle; `math-sin-f32` and loops of
cosines and tangents timed against the item's base, faster on arm64 and
no slower on x86-64; Cortex-M0 and RV32 `.text` of the `f32`
trigonometry fixtures no larger, with no double soft float linked;
`SR-2756` cut to its `bits.read_u32`, hardware AES-GCM and Cortex-M0
`f32` clauses.

Done: D4155 now takes D4820's exact high word at all eight sites on
x86-64, arm64 and RV64. Loading the reciprocal slope whole prevented
early constant folding, and forming the sine argument first removed
two x86-64 spills. Sine, cosine and tangent took 7.7%, 8.3% and 35.5%
less time on arm64 and 3.2%, 2.0% and 60.4% less on x86-64. No result
changed over all `f32` inputs, and MPFR measured at most 0.5003 ulp.
Small targets retain the three products. D5900's conversion shrank the
`size/auto` probes by 36 bytes of text on Cortex-M0 and 96 on RV32IMAC,
with no double helper. Removed the trig clause of `SR-2756`. Batch 57 gate: run `50527893577`.

### R22.117 — `strings/regex`'s search, captures and compile

Status: complete
Depends on: none
Review: required

`regex-replace` takes 7.14 times PCRE2's time on x86-64,
`regex-captures` 6.60, `regex-level` 6.94, `regex-ip` 5.87 and
`regex-compile` 4.34 times RE2's, and regex-redux 1.88 times C's. The
item first measures where each spends its time, then takes what pays,
each part kept only if it measures faster: a literal or byte-class
prefilter ahead of the DFA for a pattern with a required literal;
captures found by running the DFA for the match's span and the capture
engine over that span alone; `replace` writing through one output
reservation; the DFA's forward search carrying a state's flags from one
test to the next where the emitted code reloads them; and compile
deferring the lazy DFA's cache and the one-pass tables to first use.

Exit evidence: each of the five operations faster than the item's base on
x86-64 and arm64, its own gain stated; `regex-variants` and regex-redux
no slower; identical spans, earliest matches, work budget and fallback
on `runtime/regex-engines-agree`, `regex-linear-time`,
`regex-prefilter-watch` and `regex-redux-patterns`, and the fuzz corpus
unchanged; firmware images that reach `strings/regex` within their
limits, a part that costs flash kept under `library_kernels`.

Done: The forward DFA caches row offsets and flags together. Searches
borrow the tables and accept one-byte prefixes after the watch counts
them. The compiler builds ASCII classes directly from sorted ranges,
and replacement appends a literal template in one call. Against
`9d0bb1d74024`, median wall time fell on x86-64 and arm64 respectively
by 22% and 46% for replace, 8% and 16% for captures, 8% and 20% for
level, 13% and 27% for IP and 7% and 8% for compile. Variants took 12%
and 27% less time and regex-redux 9% and 18% less. The seeded comparison
gave identical work and fallbacks with the kernels on and off, and the
56 firmware images met their limits. Batch 57 gate: run `50527893577`.

### R22.118 — `core/text`'s split and replace

Status: complete
Depends on: none

`text-split` takes 6.66 times a plain C loop's time on x86-64 and 3.72 on
arm64, and `text-replace` 2.27 and 3.68. A split on a single-byte
delimiter goes through the vector byte search and stops rechecking UTF-8
boundaries around an ASCII delimiter, and `replace` reserves its output
once where the count is known. Where what remains is the emitted code
and not the source, the item writes what the loop compiles to into a
register row and leaves the source.

Exit evidence: both operations' multiples before and after on x86-64 and
arm64, each faster than the item's base; `library_costs.py --part text`
with no other operation slower, reverse-complement and regex-redux
included; the `text-*` fixtures unchanged, with cases for an empty
field, a delimiter at either end and a multi-byte character beside the
delimiter; firmware images that reach `core/text` within their limits.

Done: A one-byte text separator goes straight to the vector search.
For patterns up to 16 bytes, replacement scans for the last byte first.
A growing builder reserves equal-width output once when no input
borrows its buffer. Against 9d0bb1d74024, split and replace fell from
8.37 and 2.90 times C to 5.38 and 1.59 on x86-64 (paired medians),
and from 3.71 and 3.40 to 2.06 and 2.08 on arm64. The other text
operations kept their instruction sequences. On x86-64, formatting
f64 and decoding Shift JIS took 9% longer in the combined image,
within 0.1% when linked at matching addresses. Both hosts kept
identical code for regex-redux and reverse-complement. SR-4366 records
the indirect calls left in the split loop. Batch 57 gate: run `50527893577`.

### R22.119 — The `numeric` leaders

Status: complete
Depends on: R22.115

The largest multiples left in `methods` at the last whole-library run,
to be confirmed by `R22.115`'s: `learn-kmeans-f64` (7.42 times a plain C
loop), `optimize-bfgs-f64` (4.48 times GSL on x86-64 and 5.85 on arm64),
`distribution-normal-below-f64` (5.19) and
`distribution-gamma-below-f64` (3.71), and `complex-exp-f64` (4.28).
Each is profiled and taken apart, and a change is kept only if it pays:
k-means' distance loop over a contiguous centroid layout within its
present scratch; BFGS's inverse-Hessian update without its redundant
passes, the stopping rule unchanged; the two distribution functions'
validation and branching on finite interior arguments. The item also
finds why `distribution-normal-below-f64` took 1.09 of its time after a
negation changed form, or records it as placement.

Exit evidence: each operation against the item's base on x86-64 and
arm64, each part's gain stated and no other `methods` operation slower;
results within each operation's stated error against its reference, and
bit-identical where the item claims no change; `math_oracle.py` passing
and the `numeric/learn`, `numeric/optimize` and `numeric/distribution`
fixtures converging as before; Cortex-M0 sizes of the float fixtures
within their limits.

Done: Against `9d0bb1d74024` on x86-64/arm64, reusing four contiguous
features across centres took 0.755/0.627 of the time, skipping the
standard normal's zero residual 0.947/0.892, computing just the requested
gamma tail 0.535/0.550 and multiplying directly in the normal range for
complex exp 0.884/0.777 at f64. Firmware retains the original distance
loop to fit the RV32 shared learning image. BFGS already vectorizes its
single update pass and explicit groups cost 3.47 times as much on arm64,
so it stands. `compiler/tests/measure/library-costs.md` records the
profiles, placement test for negation and comparison of all 25 methods.
The reference checks, convergence fixtures and 100,000 complex oracle
inputs per width passed. The Cortex-M0 float fixture used at most
16,272 of 32,768 flash bytes. Batch 58 gate `50568182271` (72 jobs) and
boards `50568190015` (89 jobs) passed on `c2f6b4d8b4aa`.

### R22.120 — The library measured again, with the application parts

Status: complete
Depends on: none

The library's comparison has no operation for `core/compress`,
`hosted/sqlite`, script properties, `core/x509` or TLS streams, and its
last whole-library run predates `R22.117` and `R29.130`. Operations are
added as `R22.115` added its parts, inputs generated in the program and
the outputs agreeing on both sides. `wire` gains DEFLATE encoding and
decoding of the regex operations' server log, a stored stream, a small
gzip body, and CRC-32 and Adler-32 timed alone over the same log, against zlib with fixed Huffman codes at level 1, its
default level beside it for the compressed size and miniz beside it for
the code size. `text` gains script matching against RE2 and PCRE2 and
script lookup and runs against ICU, and the size workloads gain a lean
and a default script-table pair. `crypto` gains chain verification,
parsing alone, refusal of malformed certificates and a trust-bundle
lookup, and the TLS handshake, bulk transfer over each suite and small
records with memory a connection, against a portable wolfSSL built
without assembly, added to `nix-packages` as the primary X.509 and TLS
reference, with the dispatched wolfSSL and
OpenSSL beside it. A new part `sql` times prepared inserts, point
selects and a scan against raw C over the same SQLite, in memory. Then
one whole-library run on each machine. The item changes no library code.

Exit evidence: both whole-library runs kept, every new operation's result
agreeing with its reference; the new workloads' size and count baselines
recorded on every target their set runs on, with the seconds they add to
each lane stated; `library-costs.md`'s table and part means regenerated
and the application libraries' leaders attributed; the performance page
showing them beside the earlier parts' means, unmixed.

Done: Both December 22 runs agree on all 20 new operations and their
17 alternate comparisons. The ranked table and performance page keep
five application means separate from the earlier seven. No library
changed. Portable wolfSSL came from `nix-packages` commit `124a3c7`,
now pinned in `flake.lock`. The comparison now preserves 64-bit
checksums and accepts relative output paths (SR-3795). The five
affected workloads took 425 s for FreeBSD size and 113 s for Darwin
size. Linux and Windows size took 112 s and 72 s in two passes, RV64
counts 44 s and 19 s, with crypto repeated in each second pass.
These are focused lane times including the existing work in changed
programs. The two new script probes add only hosted size entries.
Gate run 51084799576 passed.

### R22.121 — `core/compress`'s decoding and checksums

Status: complete
Depends on: R22.120

The decoder reads Huffman codes a bit at a time and writes each byte
through its window, the encoder bit-reverses every code it emits, and
gzip's CRC-32 runs a bit at a time. Decoding takes a primary table and
copies matches in bulk; CRC-32 reads a table, at most four bytes a step
at `size`, and Adler-32 sums whole blocks; the encoder keeps its codes
reversed in advance. The
decoder accepts the history the stream's header declares, so a stream
with a small window decodes in that much memory.

Exit evidence: against `R22.120`'s run on x86-64 and arm64, decoding
within 3 times zlib, both checksums at least 10 times faster and fixed
level-1 encoding within twice zlib, its output on the log within 15% of
zlib's size at the same strategy; a stream with a 1 KiB window decoded
on Cortex-M0 in about that much history; decoder and encoder bytes at
`size/auto` recorded on Cortex-M0 and RV32; every cross-read and refusal
fixture unchanged.

Done: Primary tables, bulk history copies, reversed fixed codes and
block checksums brought decoding within 2.75 times zlib and encoding
within 1.20 times on both hosts. Both checksums sped up at least
16 times. The log took 473698 bytes, 14.7% above fixed level 1.
The memory provider now moves disjoint blocks in bulk. The 1 KiB
window test ran on Cortex-M0 and RV32 at size/auto. The focused
timings, image sizes and none/off flash limits are in
`compiler/tests/measure/library-costs.md`. Gate run 51180372944 passed.

### R22.122 — `hosted/sqlite` without a copy or allocation a row

Status: complete
Depends on: R22.120

The driver copies each column through `sql.value` and its row buffer,
and its cost over the C it wraps is unmeasured until `R22.120`. The
copies and conversions the measurement shows go, and a prepared
statement steps without the allocator. A cost in the `extern(c)` call
sequence itself is taken to the compiler lane.

Exit evidence: inserts and the scan within 1.10 times raw C and point
selects within 1.20, on x86-64 and arm64; zero allocator calls a row or
step once a statement is prepared, from the heap counters; the linked
size of the Landin side without SQLite recorded; every driver fixture
unchanged.

Done: `sqlite.next_integer` reads the first column without constructing
a tagged value or copying a row. The generic driver fixtures are
unchanged. Inserts, scans and point selects each took less than 1.07 times
raw C on both hosts. The Landin heap counted no calls in any workload.
`compiler/tests/measure/library-costs.md` records the times and linked
sizes. SR-2543 (merged from SR-4543) tracks redundant x86-64 C call moves. SR-4471 remains
open for running the live inventory test in CI. Candidate gate run
51233966958 passed.

### R22.123 — Regex compile within twice RE2, and Unicode within twice ICU

Status: complete
Depends on: R22.120

At the last whole-library run compile, captures and the address search
stood above twice RE2 on x86-64, and compile and replacement on arm64;
normalization and case mapping stood above twice ICU. `R22.117` has
changed the regex engine since, so `R22.120`'s run sets which operations
remain above their targets, and it times script matching and lookup for
the first time. The
compiler's construction and the normalization and mapping loops are
profiled and taken apart, each change kept only if it pays, with the
script tables held to their size baseline.

Exit evidence: on x86-64 and arm64, every regex operation within twice
RE2 and the script operations within 1.5 times; NFC, NFD, lowercasing
and folding within twice ICU and script lookup within 1.5 times; the
script tables' bytes stated in `library-costs.md`; a script-filtering
caller with lean tables within the 32 KiB reference at `size/auto`;
every Unicode and regex conformance fixture unchanged.

Done: Direct scans of separated ASCII runs and shorter literal
construction brought compilation to 1.41 times RE2 on x86-64 and 1.87
on arm64. Buffered case mappings, direct mark classes and script run
masks brought all thirteen operations within their targets on both
hosts. The script arrays shrank by 407 bytes. The Cortex-M0 filter
links in 15,016 bytes at size/auto. The focused comparisons are in
[the library costs](compiler/tests/measure/library-costs.md#regex-and-unicode-on-december-23).
The conformance fixtures are unchanged. Gate run 51297489569 passed.

### R22.124 — `core/x509`'s parser and refusals

Status: complete
Depends on: R22.120
Review: required

Chain verification is dominated by the curve, which `R29.160` owns;
`R22.120`'s parse-only operation separates the parser's share. A
malformed certificate is the attacker's input, so refusing it is
measured and held, and a refused certificate never reaches the verifier.
The trust-bundle lookup is compared with OpenSSL's store for the
first time by `R22.120`; a scan of a pinned bundle is expected to beat
it, and the item records the comparison without setting a target.

Exit evidence: on x86-64 and arm64, the parser alone within twice
portable wolfSSL's parse; a malformed certificate refused within 1 µs,
with the verify count asserted zero; the trust-bundle lookup's multiple
against OpenSSL's stated; every path and refusal fixture unchanged.

Done: The existing parser took 0.37 times portable wolfSSL's time on
x86-64 and 0.24 on arm64. Refusal took 0.0525 and 0.0216 µs. The benchmark
now checks that every truncated prefix of the test leaf triggers
zero signature checks and the complete path triggers one. The PEM scan took 11.05 and
6.08 times OpenSSL's preloaded lookup. The library and fixtures are
unchanged. See [the focused comparison](compiler/tests/measure/library-costs.md#x509-parsing-and-refusals-on-december-23).
Gate run 51380810551 passed.

### R22.125 — `core/compress` dynamic-block inflate, CRC-32 and stored blocks; PNG's CRC

Status: complete
Depends on: none
Review: required

`core/compress`'s only fast loop is for fixed codes. Every dynamic block,
which is every real zlib stream, decodes a symbol at a time through an
8-bit primary table, a refill a byte at a time through results, a
bit-by-bit walk for codes longer than 8 bits and byte-at-a-time match
copies, so inflate takes 2.75 to 4.08 times zlib's time on the Silesia
files and 7 times libdeflate's. CRC-32 is one table read a byte, 14.4
times zlib's time; stored blocks are copied twice through the window; and
`core/png` keeps its own bitwise CRC rather than calling
`compress.crc32`. A dynamic-block loop takes a 64-bit bit buffer, an
11-bit primary table with subtables, length and distance in one table
read and word-wise match copies with an overlap case. CRC-32 is sliced
eight bytes at a time, and Arm's CRC32 instructions and x86-64's
carry-less folding go behind the library's CPU-level selection. Stored
blocks copy straight to the sink when the window allows. PNG calls
`compress.crc32`, unfilters a row at a time and copies no IDAT body when
there is only one. Firmware keeps its small tables.

Exit evidence: on x86-64 and arm64, inflate within twice zlib's time on
the Silesia files, `crc32` within twice zlib's portably and within 1.2
times with the instructions, stored blocks within 1.5 times and PNG
decode within 2.5 times libspng's; firmware decoder flash not grown; the
cross-read and refusal fixtures unchanged.

Done: Added hosted two-level Huffman tables (11-bit lit/len primary with
subtables, 9-bit dist primary with subtables) and a `fast_dynamic` loop
with a 64-bit branchless bit buffer, single-read length/distance entries,
ring-wrapped match handling and word-wise match copies in
`core/compress/inflate.ldn`, updated `fast_fixed` to the same bit buffer
and match copies, raised the hosted input buffer to 2048 bytes and
streamed stored blocks through an L1-sized prefix of the window when no
later block can reference them; added hosted 3-way braided CRC-32 (7 KiB
rodata), Armv8.1-A `crc32x` under `compiler.feature.crc32` and x86-64
AVX/PCLMULQDQ folding under `compiler.feature.pclmulqdq` in
`core/compress/stream.ldn`; vectorized `core/io/memory.ldn`'s
`memory_bulk` with AVX2 and Neon paired loads/stores; and switched
`core/png/png.ldn` to `compress.crc32`, single-IDAT zero-copy and
per-row unfiltering. Five-run `library_costs.py` ratios on x86-64 /
arm64: `inflate-dickens` 1.11× / 1.20× zlib, `inflate-xml` 1.07× / 1.11×,
`inflate-x-ray` 1.21× / 1.28×, `crc32` 1.77× / 1.94× portable and 0.34×
(`x86-64-v3-crypto`) / 0.69× (`armv8.1-a`) with instructions,
`deflate-stored` 1.40× on x86-64 (3.13× on arm64 through the two-copy
`io.reader`/`io.writer` stream boundary, filed as SR-4797 and Q-1521), and
`png-decode-{gray,rgb,rgba}` 1.51–1.77× / 1.22–1.53× libspng. Cortex-M0
`inflate` flash stayed at 16,748 bytes (+0 bytes), `firmware_limits.py`
passed on 3,416 images, and the compress (including a wrapped dynamic
match regression at distance 32764, length 9), PNG, ZIP and memory
runtime fixtures and `./highlight/test.sh --integration` passed.
Candidate gate `51730638145` passed.

### R22.126 — Curve25519 on 32-bit targets: field, squaring and verification

Status: complete
Depends on: none
Review: required

On Cortex-M0 and RV32, Ed25519 verification takes 30.4 and 102.7 times
Monocypher's instructions, signing 20.0 and 58.7 times and X25519 4.5 and
14.9 times, while flash is already within Monocypher's. The 32-bit field
multiply splits every limb into 13-bit halves, 400 multiplies a field
product, accumulates through an array and wipes its scratch on every
call; squaring is a multiply, and addition and subtraction reduce after
every operation. Firmware verification runs a constant-time 512-bit
ladder for `[k]A` beside a 256-bit one for `[S]B`. The field takes `u64`
accumulators of 32-bit limb products, keeping 16-bit halves on the M0
only where a product needs them, a dedicated squaring, lazy carries and
one wipe a scalar multiplication. Verification, whose inputs are public,
becomes a variable-time double-scalar multiplication with `k` reduced
mod L, as the maintainer approved; the result differs only for a
mixed-order public key, and that cofactor rule is recorded in
`spec.md`'s register. Signing on firmware takes a small comb within the
flash budget. `SR-4736` can follow once `R16.103` has landed.

Exit evidence: the cofactor decision in `spec.md`'s register with a
mixed-order key fixture; on Cortex-M0 and RV32, verification within 5 and
8 times Monocypher's instructions, signing within 4 and 6 times and
X25519 within 2 and 3 times, flash within 1.3 times Monocypher's per
primitive; signing and X25519 reviewed as constant-time; board records
re-recorded where they move; the hosted figures measured again and
stated.

Done: The 32-bit field keeps ten digits of 26 and 25 bits weakly
reduced, writes its rows, fold and carries out from
`scripts/crypto/field_text.py`, whose text the Z3 field proof matches,
squares by its own rows and takes a caller's scratch, wiped once per
operation (D7943). RV32 forms each high word with one `mulhu` (D7941)
and shares its full rows between product and square. Firmware signs
with a signed four-tooth comb (D7944). Verification checks the
cofactorless equation with `k mod L` by a variable-time joint
double-and-add (D7942), pinned by `runtime/crypto-ed25519-mixed-order`.
Against Monocypher, Cortex-M0 runs X25519, signing and verification at
1.97, 2.96 and 4.70 times its instructions and 1.22, 1.22 and 1.17
times its flash; RV32 at 2.72, 4.38 and 6.84, and 1.00, 1.26 and 1.22.
x86-64 runs 16% to 17% fewer instructions, 4.90, 8.09 and 5.44 times
Monocypher's. The IR secret-flow audit passes for signing and X25519
on the eleven native targets by four profiles at each one's default
level, and the machine-code audit on every target, level and profile,
the 32-bit field and comb routines included on WebAssembly, with
RV32's column carry allowed where it is used once. That audit now
reads SHA-2's start, update, finalization and digest store too, with a
hash state's counts public and a secret stored in them a finding, and
a compiled test requires the finding for a branch on `store_512`'s
digest word (D7946). The focused Darwin
check was not run; the gate's Darwin lanes carry it. The curve fixtures claim
firmware at `size` and `speed` (Q-1526's default), and on RV32 the
certificate example holds its 32 KiB ceiling at `speed` alone (D7945,
Q-1527). The crypto replay map is 256 KiB. No board program uses the
curve, so no board record moved. `SR-4736` is left to follow R16.103.
Candidate gate `51767947568` passed.

### R22.127 — `strings/regex` literal prefilters for UTF-8 and case-folded text

Status: complete
Depends on: none
Review: required

The regex prefilter skips to a literal's first byte. Every Cyrillic
letter starts with one of two bytes and `(?i)` gives the first byte two
cases, so on Russian and case-insensitive text the prefilter stops at
nearly every other byte, gives way, and the search runs at the DFA's
speed: 55.3 times Rust's time on a Russian literal, 17.7 to 19.2 on
case-insensitive ones and 13.3 on a pattern with only a literal suffix.
The prefilter takes each literal's rarest byte or pair by a byte
frequency rank, searches for it with the existing vector scanner and
verifies at its offset; a case-insensitive set uses a rare position with
two or three variant bytes, and a small literal set packed-pair matching
on the existing vector types. An inner or suffix literal is found first
and the existing backward DFA runs to the match start.

Exit evidence: on x86-64 and arm64, the literal and alternation rows
within twice Rust's time, the capture row within 3 times and the part's
geometric mean near twice Rust's, the mean against RE2 at 1.1 or better;
image size within 10 KiB more; every regex fixture unchanged.

Done: `strings/regex/literal.ldn`, `strings/regex/regex.ldn` and
`strings/regex/dfa.ldn` add masked case-folded literal extraction
(64-byte limit, 1-bit `0x20`/`0x01` scalar pairs, multi-scalar Unicode
folds kept sound), byte-frequency-ranked rare-byte and rare-pair
vectorizable scanners, per-literal high-nibble bucket scanning for
UTF-8 alternations, optimal 2-bucket 3-byte filtering for 3–5 literals,
and suffix literal prefiltering (trailing literal or alternation tails)
with disjoint-ASCII-prefix safety, reverse/forward DFA confirmation,
linear-time reverse-work guard and D2834's `literal_prefilter` watch
rule (D7961); `regex-prefilter-watch` checks UTF-8, case-folded,
multi-scalar fold, alternation, competing-start, overlapping-prefix,
capture-slot, forced-suffix and reverse-work-guard patterns against the
Pike VM. On arm64 (`library_costs.py`, 3 runs, measured before the compile-time
and suffix-boundary review fixes, which leave the runtime scanners
unchanged), the regex part geometric mean moved from 3.65× to 1.26×
Rust (1.11× to 0.39× RE2), with 7 of 8 literal/alternation rows at
0.54×–1.52× Rust (`rebar-alternation-casei-ru` 3.31×),
`rebar-capture-en` at 1.99× Rust, and `script-default` +9,664 B
(+9.44 KiB). On x86-64 (`library_costs.py`, 5 runs, same pre-review
scanners), the part geometric mean moved from 3.97× to 1.72× Rust
(1.39× to 0.59× RE2), with `rebar-literal-casei-en` 0.93×,
`rebar-literal-casei-ru` 1.24× and `rebar-alternation-ru` 1.06×, while
five AVX2-bounded rows exceed 2× (`rebar-literal-en` 3.96×,
`rebar-literal-ru` 2.83×, `rebar-alternation-en` 2.38×,
`rebar-alternation-casei-en` 2.99×, `rebar-alternation-casei-ru` 2.35×)
and `rebar-capture-en` is 3.25× against 3×; x86-64 `script-default`
allocated delta re-measured on the final tree is +9,503 B (+9.28 KiB). Proceeding
on [Q-1531](roadmap/questions/Q-1531.md) option 1 with remaining AVX2
exiting-loop (`D5159`), nibble-table alternation and inner-literal gaps
recorded in [SR-4817](roadmap/register/SR-4817.md). All
8 regex fixtures (160 checks), `check.py`, `./highlight/test.sh
--integration` and `firmware_limits.py --base=origin/main` pass.
Candidate gate `51730638145` passed.

### R22.128 — AEAD on 32-bit targets: bitsliced AES-CT32, CTMUL32 GHASH, ChaCha20-Poly1305

Status: complete
Depends on: none
Review: required

Off x86-64 and arm64, `core/gcm` computes each S-box by inversion and
multiplies GHASH a bit at a time, so AES-GCM takes 17.9 times BearSSL's
`aes_ct` instructions on Cortex-M0 and 17.3 times on RV32;
ChaCha20-Poly1305 takes 5.9 and 5.7 times Monocypher's instructions and
twice its flash. The bitsliced 64-bit path is ported to 32-bit planes,
two blocks at a time, and GHASH takes a constant-time 32-bit
multiplication. ChaCha20-Poly1305 is profiled on the M0, then keeps the
ChaCha state in scalars and uses 26-bit Poly1305 limbs with 32-by-32-bit
products. Hosted targets are unaffected.

Exit evidence: on Cortex-M0 and RV32, AES-GCM within 2.5 times BearSSL's
instructions and 1.3 times its flash, ChaCha20-Poly1305 within 2.5 times
Monocypher's instructions and 1.3 times its flash; both reviewed as
constant-time; the AEAD fixtures unchanged and board records re-recorded
where they move.

Done: On Cortex-M, RV32, Xtensa and WebAssembly AES runs two blocks in
32-bit bit planes through the Boyar–Peralta circuit and GHASH multiplies
masked 32-bit words as `ghash_ctmul32` does (D8001); Poly1305 keeps ten
13-bit limbs, since a 26-bit limb's product is a variable-time helper on
Cortex-M0 and `umull` on the M3 (D8002); the ChaCha block keeps its
words in scalars on Cortex-M and rounds in place elsewhere (D8003).
AES-GCM takes 2.20 and 1.97 times BearSSL's instructions on Cortex-M0
and RV32, ChaCha20-Poly1305 2.40 and 2.25 times Monocypher's; flash is
1.83, 1.71, 2.35 and 2.39 times, outside the 1.3 asked (Q-1541, SR-4837,
SR-4838). The IR, emitted-code, leak-control, erasure and Wycheproof
checks cover the 32-bit kernels and the one-block primitive they adapt,
Wycheproof and the erasure controls on a host copy compiled with their
arms. The AEAD fixtures are unchanged; the rig's per-secret cycle
counts and the board records wait for the batch's boards. Candidate gate
`51767947568` passed.

### R22.129 — `core/jpeg` transforms, Huffman and colour

Status: complete
Depends on: none
Review: required

JPEG decoding takes 13.6 to 13.8 times libjpeg-turbo's time without
SIMD, and encoding 9.1 times with output 1.65 times as large at the same
quantizer. The separable transform passes still multiply the full 8-by-8
basis in `i64`, 1,024 multiplications a block; Huffman codes decode a bit
at a time without a lookahead table; colour converts a pixel at a time
in 64-bit products; and the encoder uses its own fixed Huffman tables.
The item takes an integer IDCT and FDCT in 32-bit arithmetic, a 9-bit
Huffman lookahead table, colour conversion through 16-bit fixed-point
tables and the standard Huffman tables in the encoder. `R22.125` feeds
PNG; this item keeps to JPEG.

Exit evidence: on x86-64 and arm64, decoding within 3 times
libjpeg-turbo's time without SIMD and encoding within 3 times, encoded
bytes within 1.1 times at the same quantizer; pixel error against
`JDCT_ISLOW` within the bounds the fixtures check today.

Done: replaced the 64-bit full-matrix transforms in `core/jpeg/transform.ldn`
with 32-bit Loeffler-Ligtenberg-Moschytz (`JDCT_ISLOW`) integer IDCT (with
all-AC-zero column/row fast paths) and FDCT (with branchless `quant_step = 2`
quantization). Added prebuilt 9-bit Huffman lookahead tables, a 64-bit bit
buffer, DC-only block fast path, and 32-bit fixed-point YCbCr-to-RGB MCU
conversion in `core/jpeg/decode.ldn` (direct 32-bit arithmetic outperformed
bounds-checked lookup tables on both architectures). Switched
`core/jpeg/encode.ldn` to the ITU-T T.81 Annex K standard luma/chroma
Huffman tables, a 64-bit bit buffer with 4-byte `0xff`-free fast flush, and
single-pass 32-bit RGB-to-YCbCr conversion; updated `runtime/codec-jpeg`
(`djpeg -nosmooth` reference) and `measure-library-images` oracle. On 4
Kodak photographs (5 runs a side, vs libjpeg-turbo without SIMD): x86-64
`jpeg-decode-444` 2.23x (from 12.35x), `jpeg-decode-420` 2.37x (from
14.37x), `jpeg-encode-444` 1.43x (from 6.70x); arm64 `jpeg-decode-444`
2.67x (from 13.77x), `jpeg-decode-420` 2.93x (from 13.59x), `jpeg-encode-444`
2.68x (from 9.12x). Encoded bytes fell from 2,286,230 to 1,345,929 (0.973x
libjpeg-turbo's 1,382,993), and decoder MSE against `JDCT_ISLOW` fell to 0
on both 4:4:4 and 4:2:0. Filtered `dev-test.sh` (160/160 cases),
`test_library_docs` (58/58), `python3 check.py`, `./highlight/test.sh
--integration`, and `firmware_limits.py --base=origin/main` (56 images +
624 firmware programs) all passed. No register rows opened or closed.
Candidate gate `51730638145` passed.

### R22.130 — `core/mem` masked full-block fast path and `core/view` incremental iteration

Status: complete
Depends on: none
Review: required

`core/mem`'s `load_masked` and `store_masked` check the mask a lane at a
time and then load or store a lane at a time, even for a block wholly
inside the slice, and `core/view`'s `get` checks every coordinate and
multiplies every stride for every element; masked kernels take 11.2 to
13.5 times GCC's time at `-O2` and views 4.4 to 6.4 times the same loop
on a slice. A block wholly in range takes one range check and a plain
load or store, and the view's iteration helpers advance row offsets
incrementally. The compiler's half, hoisting invariant checks, reducing
strides and lowering a lane select to a blend, waits for what this
leaves.

Exit evidence: on x86-64 and arm64, the masked kernels within 3 times
GCC's `-O2` time and views within twice a slice's; a fixture for a
partial block at each slice edge; every view and masked fixture
unchanged.

Done: `core/mem`'s `load_masked` and `store_masked` now take a single
range check, a word-wide all-active mask check on x86-64 and arm64, and a
direct block load or store when all lanes are active and the block lies
wholly inside the slice, with the per-lane path out of line so the fast
path inlines; `core/view` adds incremental `rows`/`next_row`,
`axis_cursor`/`next`/`next_item`, `is_contiguous`/`as_slice` with their writable
counterparts (`writable_rows`, `next_writable_row`,
`writable_axis_cursor`, `put`, `next_at`, `is_writable_contiguous`,
`as_writable_slice`), plus read-only `is_reversed_contiguous` and
`as_reversed_slice`. Against `6d9d08534132`, `view-crop-read` moves from
10.36× to 0.43× slice on x86-64 (13,761 to 955 µs; 1.14× raw C) and
6.35× to 0.51× on arm64 (4,303 to 346 µs; 1.31× raw C);
`view-reversed-read` from 5.73× to 0.59× on x86-64 (8,962 to 1,351 µs)
and 5.66× to 0.63× on arm64 (4,618 to 508 µs); `view-transpose-copy`
from 8.22× to 1.38× on x86-64 (40,298 to 8,542 µs; 0.70× raw C) and
4.41× to 1.51× on arm64 (9,513 to 3,320 µs); `masked-invert-u8` from
7.84–8.86× to 2.83–2.95× GCC `-O2` on x86-64 (25.3/413/6,489 to
6.05/95.6/1,533 µs) and
12.52–13.45× to 1.83–2.00× on arm64 (9.24/149/2,365 to
4.41/69.5/1,118 µs). `masked-gain-f32` elapsed time drops from
89.9/1,585/21,829 to 55.8/1,044/16,660 µs on x86-64 (13.87–14.88× GCC
`-O2`) and 26.8/427/6,942 to 21.6/343/5,515 µs on arm64 (6.68–6.83×),
with its remaining gap in `mem.reduce_each`'s per-lane indirect call to
`add_f32` (`vzeroupper; call *%r12` on x86-64, `blr` on arm64), recorded
as SR-4857 and put to the maintainer in Q-1551 (proceeding on Option 1).
Added `runtime/vector-masked-edges` (including zero-width masks,
leading/trailing partial loads and stores, and past-the-slice guard
checks) and `runtime/view-iteration`; existing view and masked fixtures
are unchanged. Candidate gate `51767947568` passed.

### R22 gate

Standing invariant: library workloads hold their committed `library_costs.py`
and size baselines across hosted and firmware targets.

## R25 — Trimmed gate, standalone spec, ergonomics and C ABI completion

Trims CI/gate cost with cross-provider reviews, makes `spec.md` a standalone
human-readable language specification, clears the highest-friction usability
rows from real programs, and enables C ABI on RV32 and Xtensa.

### R25.10 — Trimmed three-tier gate and cross-provider review integration

Status: complete
Depends on: none

Reduce per-batch CI/gate and local check cost by moving to a three-tier
verification model and integrating `item.py review` (diff-fitted
cross-provider reviews from `project-template`) into Landin's `scripts/item.py`:
- **Tier 1 (per-item local + review):** exact `--suite`/`--case`/`--fixture`
  selectors + `python3 check.py` + diff-fitted cross-provider review via
  `item.py review`.
- **Tier 2 (lean batch gate on branch/batch pushes):** `documents`,
  `scripts`, `linux-debug-build` + `compiler`, `arm64-debug-build` +
  `arm64-compiler`, `bindings`, `editor-grammar`, `measure-size`, plus any
  target lane whose inputs changed.
- **Tier 3 (nightly schedule, manual `scope=full`, phase gates and
  releases):** full `macos-26`, `windows-2025` / `windows-11-arm`, FreeBSD
  VMs, RV64 QEMU, full `build-modes` and cross-host `determinism` manifests,
  `measure-time`, `scaling`, `outside-user-stock`, `flake`, and physical
  `board` legs on the rig.

Takes on the CI-scoped rows `SR-2990`, SR-2895, `SR-2694` and `SR-3663` (where
still applicable under the lean gate, settling or retiring each cleanly;
SR-2895 narrowed to its remaining non-aggregate clauses).
Gates alone as a batch of one since it touches `.github/workflows/gate.yml`.

Exit evidence: updated `.github/workflows/gate.yml`, `scripts/gate_inputs.py`,
`scripts/item.py` (`review` subcommand) and `docs/process.md`;
`test_gate_inputs.py` and `test_item.py` green; a passed lean push gate and
a passed full-scope dispatch verifying both tiers; `SR-2990`, `SR-2694` and
`SR-3663` settled/deleted and SR-2895 narrowed.

Done: implemented the three-tier gate in `.github/workflows/gate.yml`,
`scripts/gate_inputs.py`, `scripts/release.py`, `AGENTS.md`, `docs/process.md`
and `.agents/skills/landin-change/SKILL.md`; integrated diff-fitted
cross-provider `item.py review` (with stable `patch-id` tracking and
`process.toml` `[review]` enforcement in `batch add` and `promote`) into
`scripts/item.py`; settled and deleted `SR-2990` (`fixes` and `spec.md`
bindings rules, transitive library-to-runtime fixture selection, merge-base
date in `report()`, ignored `box-runs/` in `working_tree` + container run
test, extra selectors with `--base`), `SR-2694` (`documents` caches
`.scratch/check-grammar-corpus.json`, cutting `check.py` from ~88 s to 15–22 s
/ 48–58 s job total; `scope=boards` compiler-build rationale recorded in
`docs/process.md`; `item.py push --boards` skips explanatory-only changes),
and `SR-3663` (`fetch-http-error` matches `download.py` HTTP 403/408/429/5xx);
narrowed SR-2895 after settling its `noise.py` latest-attempt aggregate
clause; fixed `.github/workflows/release.yml` with `docker login ghcr.io`
before `attest-build-provenance` (`push-to-registry: true`). Verified by
`test_gate_inputs.py` (300), `test_item.py` (302), `check.py`, `actionlint.py`,
push gate `49127835337` (passed on `5651121e3149`) and `scope=full` dispatch
`49127848872` (passed on `5651121e3149`).

### R25.20 — Standalone, human-readable `spec.md`

Status: complete
Depends on: none

After the pre-R4 split moved the 1,682 decisions out into `docs/decisions/`,
finish turning `spec.md` into the formal, standalone, human-readable source
of truth for the Landin language with zero lost information:
- Move target, ABI and toolchain/driver contracts (`[1975]`, `[1990]`, and
  platform-specific paragraphs of `[1995]`/`[1996]`) into a normative target
  companion (`docs/targets.md` or `spec-targets.md`), keeping every `[NNNN]`
  anchor resolving.
- Strip rationale, historical tour-diff framing ("enabled kernel", "rules the
  tour left unsaid") and inline `D<N>`/`L####` clutter from `spec.md`'s
  normative prose, moving any unique rationale sentence into its
  `docs/decisions/D<N>.md` file so nothing is lost.
- Reorganize `spec.md` into ten clean chapters (lexical structure, grammar,
  names and scopes, types and layout, expressions and operators, statements
  and control flow, functions/errors/lifetimes, generics and concepts,
  modules and compile-time configuration, low-level and concurrency
  primitives), filling in any normative rule that previously lived only in
  `tour.md` while keeping every `[1740]`-`[2000]` anchor intact.

Exit evidence: `spec.md` self-contained and under 2,200 lines; every
`[1740]`-`[2000]` anchor and `refine explain` citation still resolving;
`python3 check.py` clean; cross-provider review confirming zero dropped
normative rules or semantic drift.

Done: `spec.md` is ten chapters by subject in 2,178 lines, each opening with
its subject's rules in brief, restated from `tour.md`, with all 31 numbered
paragraphs and the grammar's fences unchanged in heading and number. The
target, C ABI and toolchain text of `[1975]`, `[1990]`, `[1995]`, `[1996]`,
`[1980]` and `[1960]` moved whole into the normative companion
`spec-targets.md`, which defines no anchor; inline decision and diagnostic
citations became each paragraph's `Decisions:` and `Diagnostics:` lines, and
21 reason-only sentences moved to their decisions' files (D6280 records the
arrangement and holds the eleven with no decision of their own). `check.py`'s
`check_specification_shape` holds the line limit, the citation lines and the
companion's continued paragraphs. [1990] now states the memory operations and events
D227 decided, and [1810] `core/iter`'s `iterable` (D2048); `tour.md` [1080],
[0310] and [0540] were corrected to agree. Verified by `python3 check.py`, `refine explain` over every
anchor, the `driver`, `targets` and `bindings` suites, the script tests the
change selects, `actionlint.py` and `./highlight/test.sh --integration`,
with three independent read-throughs of old against new before the
cross-provider review, push gate `49148057058` on `r25-20` and `main` gate
`49153101876` (both passed on `95c7f3ae0`).

### R25.30 — Newcomer ergonomics pass

Status: complete
Depends on: none

Bundle the highest-friction usability register rows met writing real Landin
programs:
- `SR-2920`: reduce boilerplate at the start of hosted `main` (ergonomic
  host/allocator setup without hiding capabilities).
- `SR-2838`: make `compiler.summary` directly usable with `io.write` (or a
  clean byte-view helper) without manual `[]u8(...)` casts everywhere.
- `SR-2839`: allow calling fibre/thread `group_over` without spelling every
  static formal when the failure set is inferable or named cleanly.
- `SR-1407`: allow a function declared `noreturn` / always-failing to end an
  `else` block that owes a value.
- `SR-1979`: bidirectional/contextual type inference for `if` expression
  branches (so `if cond then 0 else j end if` with `j: usize` does not trap
  on `i32` vs `usize`).
- `SR-2183`: express mutually exclusive and co-required flags in `core/args`.

Exit evidence: each row settled and deleted from `roadmap/register/` with
runtime and negative fixtures pinning the new behavior, updated `spec.md` and
decisions under `docs/decisions/`, and the affected examples simplified.

Done: `hosted/app`'s `app.run(work, subject)` passes the blocking host and
heap to a hosted program's work and reports its failure (D6301);
`io.write_text` writes a `utf8` value such as `compiler.summary`'s (D6302);
a group's failure set is named after its positional arguments,
`fibre.group_over(runs, stacks, 2, failure_type: failures)` (D6305); a
`noreturn` helper with a declared failure set can end a recovery that owes a
value (D6304); a numeric `if` takes its width from a typed arm when the first
is an untyped literal (D6303); and `args.requires` and `args.conflicts`
declare co-required and exclusive rows (D6300). Each has runtime and negative
fixtures, `spec.md`, `tour.md` and the examples follow, and `SR-2920`,
`SR-2838`, `SR-2839`, `SR-1407`, `SR-2183` and `SR-1979` are deleted, the
unrelated refusals merged into `SR-1979` kept as `SR-3849`; Batch 36
candidate gate `49175474482` on `batch-36` and `main` gate `49185087488`
(both passed on `b22c5c72bb0b`).

### R25.40 — RV32 C ABI (`ilp32`)

Status: complete
Depends on: none

Enable `layout(c)` structs, C function types, `extern(c)` imports and
`public extern(c)` definitions on `--target=rv32` (`ilp32` soft-float ABI),
matching GCC's calling convention, aggregate passing/return and `platform/c`
aliases.

Exit evidence: freestanding C peers compiled with pinned RISC-V GCC and
linked with Landin programs executing on QEMU `sifive_e` and `esp32c3`,
covering every scalar width, 3-32 byte structs, callbacks, C data and archive
linking via `linker.library`; ABI negative fixtures refusing unsupported
forms cleanly.

Done: enabled the RV32 `ilp32` soft-float C ABI (`compiler.c_riscv_ilp32`,
D6320) across target capabilities, `platform/c` (ILP32 aliases with unsigned
`c_char`), module availability, checker notes, diagnostic explanations, and
`Backend.RiscV` (XLEN-32 word loads/stores and 32-bit narrow-integer
extension in `C_Chunk`, `C_Entry`, `C_Call`, `C_Result`), keeping variadic C
calls refused on `rv32` as on Cortex-M (D922). Added `abi/rv32-c-peer`
(scalars, unaligned and `a7`+stack split 64-bit pairs, soft-float `f32`/`f64`,
3-32 byte `layout(c)` structs both ways including `a7`+stack split and >8-byte
indirect returns via `a0`, callbacks, `.bss`/`.data` globals, and
`linker.library` archive linking via `refine_link_route`),
`positive/c-aliases-rv32-ilp32`, `negative/c-variadic-rv32`, and replaced the
retired RV32 no-C-ABI negative fixtures with `negative/xtensa-has-no-c-abi`
and `negative/library-platform-c-xtensa`; removed 108 stale RV32 C-ABI
refusal overrides from `compiler/tests/cortex-m/corpus.json` and verified all
55 changed corpus cases on QEMU `sifive_e` (`rv32imac`) and `esp32c3`
(`rv32imc`) plus `abi/rv32-c-peer` on `cortex-m0`. No register rows deleted or
filed; Batch 36 candidate gate `49175474482` on `batch-36` and `main` gate
`49185087488` (both passed on `b22c5c72bb0b`).

### R25.50 — Xtensa C ABI (windowed `call8`)

Status: complete
Depends on: R25.40

Enable `layout(c)`, `extern(c)` and `public extern(c)` on `--target=xtensa`
(windowed LX6/LX7 ABI, ILP32), closing the last target C-ABI gap.

Exit evidence: freestanding C peers compiled with pinned Xtensa GCC and
linked with Landin programs executing on Espressif QEMU (`xtensa-esp32` and
`xtensa-esp32s3`), covering scalars, structs, callbacks and C archives;
updated `docs/capabilities.md` and target contracts.

Done: D6321 enables fixed-arity windowed C calls, callbacks, records and
`platform/c` on both Xtensa levels. The archived `abi/xtensa-c-peer` returned
42 on both QEMU chips. Each passed 120 filtered corpus checks across 57
fixtures. The runners now resolve relative output paths before changing
directory. Decision tables now regenerate with `check.py --generate`, and
the specification identifies the toolchain details in the tour. Retired
`SR-3869` and `SR-3870`. No new rows. Candidate gate run `49211930486` passed.

### R25 gate

Three-tier gate and cross-provider reviews live, `spec.md` standalone and
reviewed, all six ergonomics rows settled, and C ABI enabled and passing
against GCC C peers on every target Landin supports (including RV32 and
Xtensa), with the full multi-OS/firmware matrix green. Includes a short
recorded note (`roadmap/inputs/provider-routing.md`) summarizing how the
different model providers performed across `R25`'s distinct task types and
cross-provider reviews, to tune `process.local.toml` role assignments for
`R26` onward.

Claimed after `R25.50` on `d12055f56cca`: all five `R25` items (`R25.10`,
`R25.20`, `R25.30`, `R25.40`, `R25.50`) have their exit evidence,
`roadmap/inputs/provider-routing.md` records the cross-provider rotation and
`process.local.toml` routing for `R26` onward, `python3 scripts/records.py
check --fail-stale` passed (`compiler/tests/records/math-f32-exhaustive.json`
fresh across 30 routines on `linux-x86-64`, `linux-arm64` and `linux-rv64`,
unchanged since `e6cbc601a08f`), full Tier 3 push gate `49225226607` passed
(92 succeeded, 10 skipped, 0 failed), and boards dispatch `49225230062` passed
(rebuilt board bundles bit-identical to `48938007617`, plus `measure-time-*`
and cross-host `determinism`).

## R26 — Built-in project tooling (`refine test`, `build`, `fetch`, `init`/`add`/`tree`, `doc`)

Gives Landin programs and external libraries a complete, cross-platform
(Linux, macOS and Windows) project workflow built directly into `refine`:
unit testing (`refine test`), declarative project manifests and builds
(`refine build`), remote package fetching, locking and vendoring
(`refine fetch`, `landin.lock`, `vendor/`), everyday project ergonomics
(`refine init`, `refine add`, `refine tree`), and static package
documentation (`refine doc`).

### R26.10 — Built-in test runner (`refine test`)

Status: complete
Depends on: R25.30

Takes on `SR-1410` (including its `refine version --json` library and tool
digest clause). Built into `refine` (Ada), define the module test convention
using sibling `*_test.ldn` files (no new language grammar; compiled only by
`refine test`) with `test_*` routines taking a `core/test` capability
(`caller: call_site` for file/line/message reporting, pairing cleanly with
`core/io/fake` and `core/fault`). Implement `refine test` with `--filter`,
target selection, native execution on hosted targets, and compile plus
optional runner command on firmware targets.

Exit evidence: `spec.md` / `docs/commands.md` documenting `refine test` and
the test convention; `refine test` running passing, failing and filtered
test suites natively on Linux, macOS and Windows and compiling (with
optional runner command) on firmware targets; `refine version --json`
reporting library and tool digests (or its documented rationale); `SR-1410`
deleted; at least one standard-library module exercised through
`refine test`.

Done: `refine test MODULE ...` compiles a module with its `*_test.ldn`
files, which no other command reads (D6362), and runs its `test_` routines,
each taking one `inout core/test.case` (D6363, L0701 for another shape).
`core/test` checks at the caller's line and goes on (D6364). The harness is
held in an overlay that passes writes through (D6365); `--filter`, `--list`,
`-v` and statuses 0/1/2 follow D6366, and firmware targets build and run only
under `--runner` (D6367). `refine test core/fault` runs four tests.
`SR-1410` deleted: its second clause is D6368, the build report's sources as
a build tool's cache key, written in `docs/commands.md`. New rows `SR-3902`
(the Companion tool family's record now), `SR-3903`, `SR-3904` and
`SR-3905`. Native Darwin arm64 passes; Windows images built on Linux pass,
fail and filter natively on a Windows 11 VM through `--runner`. Gate run
49253300246 passed.

### R26.20 — Project manifest (`landin.package`) and `refine build`

Status: complete
Depends on: R26.10

Built into `refine`, bring the core project manifest and build workflow into
mainline as `refine build`: keyword-first `landin.package`
(`package owner/name`, `kind`, `program`, declarative `profile` blocks for
targets, firmware and options, and forward-compatible `needs` starting with
local paths), mapped `--root owner/name=PATH` in `refine`, and
`Landin.Modules` phantom-import enforcement so multi-package and multi-repo
Landin projects build and test with `refine build` and `refine test` without
hand-assembled `--root` flags. Explicitly no `landin.recipe` DAG, no
POSIX-only symlinks, and no content-addressed XDG store.

Exit evidence: `landin.package` schema documented and validated with clear
diagnostics; mapped `--root owner/name=PATH` and `Landin.Modules`
phantom-import enforcement tested; `refine build` and `refine test` building
a multi-package project with local path dependencies, custom options and a
firmware profile end-to-end in the test suite on Linux, macOS and Windows.

Done: a package's `landin.package` is keyword-first data, bounded in bytes,
lines, words and counts, every line out of form refused at its word with
L0702 (D6369). `--root=owner/name=DIR` maps a package to its directory and
serves its imports alone, a nested package under it L0705 (D6370), and
`Landin.Modules` refuses a phantom import with L0704 (D6371). A project is
the named directory's package and every package its `needs` reach, `..`
read lexically, with L0703 for a need that reaches no package or a name
claimed twice (D6372). `refine build` is built in: programs into
`.landin/build/PROFILE/NAME`, `.exe` on Windows, libraries checked, options
package < profile < command line (D6373, superseding D1603); `refine test`
in a project's directory reads it (D6374). The commands suite pins the
form, refusals, mapped roots and phantom imports on every host; the native
CLI cases build a three-package project with options, a profile and a
Cortex-M0 firmware profile. After the cross-provider review, a build never
writes over a package's own sources or manifest, a needs path names no
hidden directory, a program line inside a nested package is L0705, a walk
past its bounds or into a directory it cannot list is L0703 rather than a
silent partial read, only a program
that compiled prints `built`, `-v` and `-vv` trace the build, repeatable
options such as `-L` reach the compiler each time, and the option bound
counts options alone; test operands resolve by identity and lexically,
package roots before a plain `--root`, so an absolute, `..`, linked,
`--root=.` or `--root=..` operand meets L0704 too, and an unfinished walk
refuses it with L0703 ("build regressions", "test
regressions"). The fixture `compiler/tests/projects/three` runs in the
Windows runtime lane (statuses 2 and 42, passed on a Windows 11 VM), in
NativeWindowsLink and in the Cortex-M job, which now requires an Arm GCC
for the firmware profile; `refine test` passed and failed on that VM
through a profile's runner. Native Darwin arm64 passed the commands and
driver suites and the project's CLI case before the review fixes. Gate
run 49337617758 passed on `b8c3e3b0b`, all 102 jobs.
`SR-3902` restated; new rows `SR-3914`-`SR-3919`.

### R26.30 — Package fetching, locking, and vendoring (`refine fetch`)

Status: complete
Depends on: R26.20

Built into `refine`, add remote Git/HTTPS `needs` (semver tags or exact
commits, using Go-style `host/owner/name` package identity so no central
registry is required on day 1), deterministic `landin.lock` with SHA-256
tree checksums enforcing Landin's one-version-per-package rule, `instead`
local/fork overrides, a cross-platform user cache, and offline `vendor/`
support (`--vendor`, `--check`, `--update`) feeding directly into
`R26.20`'s `--root` seam.

Exit evidence: `landin.lock` format and `refine fetch` (`--vendor`,
`--check`, `--update`) documented; deterministic lockfile generation,
SHA-256 tree checksum verification, one-version-per-package conflict
rejection, `instead` overrides, cross-platform user cache and offline
`vendor/` builds exercised end-to-end in the test suite on Linux, macOS and
Windows.

Done: a remote `needs` line names `HOST/OWNER/NAME` and a release tag or
commit; the host says where the package is kept and `OWNER/NAME`, which
its manifest must declare, what it is, so local `owner/name` packages and
remote ones share one name space and the one-version rule (D6389).
`refine fetch` chooses within one major as minimal version selection does,
keeping a lock's version while it serves, `--update` taking the newest
release, and refuses two majors, a tag and a commit, or two locations of
one name with L0703 (D6390). It writes `landin.lock` deterministically,
L0706 for a lock out of form (D6391), with each tree's SHA-256 over its
files' sums by path and non-portable trees refused (D6392), fetching with
the host's Git in a fixed environment into the user's cache, L0708 for a
failed fetch (D6393, D6394). `refine build` and `refine test` read the
lock alone, offline, from `vendor/` or the cache, verifying every tree,
L0707 for anything missing, out of date or changed (D6395); the root's
`instead` lines stand a checkout or fork in (D6396); fetched needs stay in
their trees and `vendor/` holds the lock's trees exactly (D6397). The
commands suite pins the forms, refusals, tampering, links, case collisions,
conflicts and a scripted Git fetch on fakes; the native CLI cases fetch,
lock, tamper, vendor, build offline, update and override with real Git,
and build the checked-in vendored project `compiler/tests/projects/fetched`,
which the Windows runtime lane also builds from `vendor/` and runs
(status 21 under Wine locally; NativeWindowsLink builds it for both Windows
targets). Native Darwin arm64 passed the commands and driver suites and
the native CLI cases. After the cross-provider review: `vendor/` is
refine's only when it holds `vendor/locked`, is staged in `.landin/` and
renamed into place, and no local package may lie in it; the lock is
renamed over, never written through another name; trees list every entry,
so a dangling link, a FIFO or an unlistable directory is refused; a round
forgets what an unchosen version needed; Git runs with no hook, monitor or
template and in the server's SHA-1 or SHA-256 format, an interrupted cache
repository made again; and a location's segments are no Windows device
names. On a Windows 11 VM, `refine` in WSL fetched, vendored and checked a
project, also on NTFS, with the Linux tree sum, and the vendored fixture's
`hello.exe` returned 21 natively. After the second review: a local package
is refused in `vendor/` or `.landin/` by its path and manifest, walked one
component at a time as the host resolves them, and so is a project whose
own manifest leads there;
`vendor/locked` opens with refine's own line, and any other refuses the
fetch; one fetch at a time holds `.landin/` from before it reads the lock and
`vendor/`, renaming `vendor/` before the lock and putting back what it renamed when a later rename fails; and a
round's floor sets where a package is read, not what it needs, so a
discarded version raises nothing of its major. Gate run 49404765063 passed
on `5b4dfbed6`, all 76 jobs. New rows `SR-3924`-`SR-3926`.

### R26.40 — Everyday project commands (`refine init`, `refine add`, `refine tree`)

Status: complete
Depends on: R26.30

Built into `refine`, add the everyday project commands: `refine init`
scaffolds `landin.package` plus a starter module and test, `refine add`
edits `needs` and updates `landin.lock`, and `refine tree` inspects the
resolved dependency graph, accompanied by a newcomer "Starting a project"
guide.

Exit evidence: `refine init`, `refine add` and `refine tree` documented and
tested end-to-end (including round-tripping an initialized project through
`refine add`, `refine tree`, `refine build` and `refine test`); newcomer
"Starting a project" guide added and passing `python3 check.py`.

Done: `refine init [--kind=program|library] OWNER/NAME [DIR]` writes a
package's `landin.package`, a module `greeting/` with a test and, for a
program, `cmd/NAME`, staged in `.landin/` and moved into place without
replacing anything; it writes nothing when a name it would write is
taken, a dangling link included, and takes back what it made when a move
fails (D6398). `refine add ../DIR` or `HOST/OWNER/NAME [VERSION]`, the
newest release when none is given, edits one `needs` line of the working
directory's or `--project=DIR`'s `landin.package`, keeping every other
byte, comments, layout, line endings and profiles; it stages the new and
old texts in `.landin/`, renames the new over the file, refusing a link
and leaving another hard link its bytes, fetches as `refine fetch` does
while holding `.landin/`, and renames the old text back when the fetch
fails (D6399). `refine tree [DIR]` reads the project as `refine build`
does and prints each package's needs beneath it as written, with
`(locked VERSION)`, `(instead ...)`, `(shown above)` and `(cycle)`
(D6400). `docs/starting.md` is the newcomer's "Starting a project"
guide, linked from README.md and tour.md. The commands suite's `project
commands` case pins the edit, refusals, rollback and tree on fakes; the
native CLI cases start a program and a library, add a local and two
remote packages with real Git, draw the tree, refuse a failed fetch with
the manifest and lock unchanged, and build, run and test the result.
Gate run 49445496070 passed on `11a77cb22`, all 76 jobs.
New row `SR-3936`; `SR-3926` restated, `SR-3905` met again.

### R26.50 — Project documentation generator (`refine doc`)

Status: complete
Depends on: R26.20

Built into `refine`, add a compiler-backed static HTML package documentation
generator from `landin.package`, public declarations, and doc comments
(matching Landin's clean zero-JS-bloat library reference style, emitted to
`.landin/doc/` with intra-doc link checking and dependency docs).

Exit evidence: `refine doc` documented and tested end-to-end on a
multi-package project, emitting static HTML under `.landin/doc/` for the
package and its dependencies with verified intra-doc links and clear
diagnostics on broken doc references.

Done: `refine doc [DIR]` reads the project as `refine build` does, from
its lock and offline, checks every module of its package and of each
package its needs reach through the driver, which now offers a visit of
an accepted compilation before emission, and writes static HTML into
`.landin/doc/`: an index, a page per package at its name and per module
at its import path, one stylesheet, no script, nothing fetched and the
same bytes on every host, made in `.landin/doc-next/` and renamed into
place whole, so a failed check writes nothing and a removed module leaves
no page (D6401). A page shows each public declaration as written, with
its doc comment in a small part of Markdown, its file and line, and
`fixed if` as the options and profile choose (D6402). A doc reference,
``[`name`]``, ``[`module.name`]`` or ``[`owner/name/module`]``, is
resolved through the resolution table as the declaration's file resolves
the name: linked when a page shows it, code for the library, and the new
L0709 at its brackets otherwise (D6403); `Landin.Stages.Naming` says
where each doc comment line is written. The commands suite's `project
documentation` case pins the pages, links, profile, refusals and fresh
runs on fakes; the native CLI case documents a project with a local and
two fetched packages, follows every link and anchor, compares a second
run's bytes and refuses a broken reference with the pages unchanged.
`docs/starting.md` and `docs/commands.md` describe it. `SR-3905` met
again. Candidate gate run `49475899066` passed.

### R26 gate

A multi-package Landin project (both hosted and firmware) is initialized,
wired with fetched, locked and vendored dependencies, built, tested, and
documented cleanly using only `refine` (`init`, `add`, `tree`, `fetch`,
`build`, `test`, `doc`), covering `R26.10`–`R26.50` end-to-end with the full
multi-OS/firmware matrix verification green.

Claimed after `R26.50` on `7501df02e624`: all five `R26` items (`R26.10`,
`R26.20`, `R26.30`, `R26.40`, `R26.50`) have their exit evidence, an
end-to-end multi-package hosted and firmware (`cortex-m0`) project using
only `refine` (`init`, `add`, `fetch --vendor`, `fetch --check --vendor`,
`tree`, `test`, hosted `build`, firmware `build --profile=firmware`, `doc`
with cross-package references, and `doc --target=cortex-m0`, offline from
`vendor/` with `LANDIN_CACHE` removed) succeeded cleanly, `python3
scripts/records.py check --fail-stale` passed
(`compiler/tests/records/math-f32-exhaustive.json` fresh across 30 routines
on `linux-x86-64`, `linux-arm64` and `linux-rv64`, unchanged since
`e6cbc601a08f`), and full Tier 3 + boards `scope=full` gate run
`49486256969` passed (113 succeeded, 8 skipped, 0 failed; rebuilt board
bundles bit-identical to `48938007617`, plus `measure-time-*` and cross-host
`determinism`).

## R27 — Everyday library: time, wire/web primitives and logging

Adds the everyday library modules queued on 2026-11-27, forming the foundation
for serdes, crypto and HTTP.

### R27.10 — Dates, calendars and time zones

Status: complete
Depends on: R26.10

Build civil dates, times, calendars, ISO-8601 / RFC 3339 parsing and
formatting, duration arithmetic, and IANA time-zone support over `core/time`
(with civil calendar math freestanding-friendly and TZ data loading explicit
via caller storage/I/O, never ambient globals).

Exit evidence: leap-year, calendar-edge, round-trip and IANA TZ transition
fixtures checked against Python `zoneinfo` / reference test vectors; firmware
probe compiling the freestanding civil-date slice within Cortex-M limits;
guide and reference sections updated.

Done: `core/date` holds the proleptic Gregorian calendar of years -999,999
to 999,999 by Howard Hinnant's day numbers, ISO weeks and days of the year,
times of day to the nanosecond, date-times, moments with their offset,
months added by clamping to the month's last day and ISO 8601 periods
applied months, then days, then time (D6424, D6425); it reads ISO 8601's
extended and basic forms, expanded years, week and ordinal dates
included, refusing text, then the date, the time and the offset in that
order, and writes the extended calendar form (D6426), and RFC 3339's one form strictly, with a fraction of
0 to 9 places (D6427). It is freestanding and allocates nothing. Its
submodule `core/date/tz` reads TZif versions 1 to 4 from bytes the caller
loaded, checking every count, order, offset, name and footer, and a POSIX
TZ rule from text (D6428, D6430); it says what a zone shows at an instant,
resolves a local time shown once, twice or never as PEP 495 does, chosen
earlier or later by the caller (D6429), and lists a zone's changes. The
generator `scripts/date_oracle.py` writes `date-calendar-oracle`, every day
of years 1 to 9999 against Python's `datetime`; `date-text-oracle`, 402
texts against `fromisoformat` with each difference named by its rule; and
`date-zone-oracle`, eleven IANA 2026c zones, a version-1 file, a file
whose one change follows 65 that change nothing, and nine POSIX rules against `zoneinfo` around every change from 1800 to 2100,
with 18 TZif files refused. Firmware runs both oracles' smaller variants
and `library-shared-date`, the probe of the freestanding slice, in under
31 KB of Cortex-M0 flash at every profile; the hand-written `date-arithmetic` and `date-zones`
show the guide's cases.
`docs/library.md` has both modules' sections. Python's `zoneinfo` reads a
zero-based `n` day one day early and `J59` in a leap year as February 29
(D6430). SR-2594 was met again and SR-2746 kept. Tier 2 gate run 49536733661 passed.

### R27.20 — Wire and web primitives (`base64`, `hex`, `uuid`, `url`)

Status: complete
Depends on: R26.10

Add freestanding-friendly encoding and identifier modules:
- `base64` (standard, URL-safe, padded and unpadded, strict RFC 4648) and
  `hex` (lower/upper encode, strict decode).
- `uuid` (v4 via caller random provider, v7 via caller clock + random
  provider, canonical parsing/formatting).
- `url` (RFC 3986 parsing, resolution, normalization and percent-encoding).

Exit evidence: RFC 4648, RFC 9562 and RFC 3986 / WHATWG conformance fixtures
passing on hosted and Cortex-M/RV32 targets; `refine test` suites and docs.

Done: `strings/base64`, `strings/hex`, `strings/uuid` and `strings/url`
ship with module tests and five shared fixtures. The RFC 3986 resolution
table runs separately so even unoptimized RV32 images fit. The library
inventory check now recognizes digits in names such as `base64`. Tier 2 gate
run 49572741639 passed.

### R27.30 — Structured logging

Status: complete
Depends on: R27.10

Add structured logging built over `core/diag` (Q-912), or record the decision
if a separate concept is cleaner. Supports log levels, key-value structured
fields, caller-supplied sinks (stream, buffer, fake/memory sink) and zero
ambient global state, usable on both hosted and firmware targets.

Exit evidence: hosted and freestanding fixtures exercising level filtering,
structured fields, custom sinks and zero-allocation firmware logging; guide
and reference sections updated.

Done: Added `core/log` (`core/log/log.ldn`, `format.ldn`, `sinks.ldn` and
`log_test.ldn`) over its own `log.handler` concept (`enabled`, `emit`) rather
than `core/diag.log`, recorded in D6484 (answering Q-912) with `core/diag`
kept for source-positioned diagnostics. Provides five ordered levels (`trace`
to `error`) plus `off` thresholds and ASCII case-insensitive parsing; typed
key-value fields (`str`, `utf8_str`, `int`, `uint`, `hex`, `flag`, `float`);
optional `time.wall_time` stamps formatted via `core/date` as UTC RFC 3339
truncated to milliseconds for years 0000-9999, expanded ISO 8601 outside
0000-9999 within `core/date`'s range, and decimal Unix seconds beyond it
(`emit_now` queries `time.wall_clock` only when enabled); `key_value` and
`json_lines` formatters with lazy float/timestamp linking and `\ufffd`
replacement of malformed or truncated UTF-8; caller-supplied `stream_sink`
(512-byte stack line cap), zero-allocation `buffer_sink` with rollback and
saturating counters, bounded `memory_sink` with saturating drop counter and
`discard`; and `filtered`, `scoped`, fail-fast `tee` and `erased` adapters
with zero ambient state. `runtime/library-shared-log` passes all 28 firmware
images (`firmware_limits.py`) and `freestanding.py --all-profiles`;
`runtime/log-structured` covers every public export including formatters,
edge cases and error paths; `refine test core/log` passes 4/4 tests. Updated
`docs/library.md`, `core/README.md` and `docs/capabilities.md`. Tier 2 gate
run 49572741639 passed. A follow-up fixed `SR-3989`. Discarding the result
of `log.parse_level("verbose")` now runs the handler and continues at
`none/off` without a dummy fallback or a `bad_conversion` trap.

### R27 gate

Dates/time zones, wire/web primitives and structured logging all have
conformance fixtures, firmware probes, guide sections and green full-matrix
evidence.

Claimed after `R27.30` on `9fb283f72f13`: all three `R27` items (`R27.10`,
`R27.20`, `R27.30`) are complete with their conformance fixtures, firmware
probes, guide sections and exit evidence, `python3 scripts/records.py check
--fail-stale` passed (`compiler/tests/records/math-f32-exhaustive.json` fresh
across 30 routines on `linux-x86-64`, `linux-arm64` and `linux-rv64`,
unchanged since `e6cbc601a08f`), and full Tier 3 + boards `scope=full` gate
run `49636961805` passed (113 succeeded, 8 skipped, 0 failed; attempt 2
reran `darwin-release-clean` after a 30-minute runner timeout; rebuilt board
bundles bit-identical to `48938007617`, plus `measure-time-*` and cross-host
`determinism`, following the AArch64 register-symbol quoting fix on
`9fb283f72f13` for the `v4`/`v7` failure caught by run `49589740341`).

## R28 — Serialization, deserialization and XML

Formalizes the immediate/retained serialization architecture: zero-cost
format concepts decoupled from immediate (streaming) and retained (DOM/tree)
modes, plus first-class XML as a clean layer on top.

### R28.10 — Serdes core (`data.reader` / `data.writer`, immediate and retained)

Status: complete
Depends on: R27.20

Establish the core serialization namespace and concepts (`data.reader`,
`data.writer`, and bidirectional visitor/archive helpers) where a format's
own public functions satisfy the concepts directly with zero table dispatch,
supporting both:
- **Immediate mode:** streaming read/write with zero node allocation (fits
  32 KB firmware).
- **Retained mode:** caller-allocated node tree in an arena or pool, allowing
  out-of-order key access, tree inspection and format-to-format conversion.

Exit evidence: generic read/write benchmark verifying zero dispatch overhead
against direct format calls, exact error position reporting, and both modes
running on hosted and Cortex-M targets.

Done: Added `core/data` (`data.ldn`, `tree.ldn`, `data_test.ldn`): the
`data.reader` and `data.writer` concepts, which a format satisfies with its
own functions so code written once over them compiles to the calls naming
the format would make (D6505); `data.copy` from any reader to any writer;
retained mode as a `data.tree` over node and byte slices the caller gives,
a writer itself, read by node, by key in any order (`data.member`) and
through `data.cursor`, a reader (D6506); and `data.position`, the byte,
line and column a refusing reader stays at (D6507). Making it met a
compiler defect, fixed here: an evidence call whose argument had its own
`try` was left indirect, every value call of `copy` among them (D6508,
`opt driver/a callee saved before a try argument is direct`).
`runtime/data-serdes` runs one set of generic functions over a JSON and a
MessagePack of its own in immediate mode and over a tree, byte for byte
the same as the functions naming each format, converts format to format
streamed and through a tree, and prints each refusal's line, column and
byte; on Cortex-M0 `runtime/library-shared-data` runs immediate mode,
a streamed copy and a refusal, and `runtime/library-shared-data-tree`
retained mode and a refusal into a tree, split so each fits 32 KiB
unoptimized. Its benchmark (`--option=bench=true`, x86-64, `speed`) wrote
MessagePack within 1% of the direct calls, read it and JSON up to 5%
slower and wrote JSON 7% slower (at `size`, MessagePack read 6% slower and the rest
within 3%) with no evidence call left indirect, filed as `SR-4021`; SR-4020 files the reader-first declaration
order that lent text forces. The docs checker no longer takes a
parameter's `data.rows` for `core/data`'s. Tier 2 gate run 49787685993
(batch-46) passed.

### R28.20 — JSON, CBOR and MessagePack

Status: complete
Depends on: R28.10

Implement spec-compliant **JSON** (RFC 8259: escapes, surrogate pairs, exact
float round-trip via `core/text`, strict UTF-8, error byte/line positions),
**CBOR** (RFC 8949) and **MessagePack** over the R28.10 concepts, both
immediate and retained.

Exit evidence: JSONTestSuite, RFC 8949 Appendix A CBOR vectors, and
MessagePack round-trip & cross-format (MessagePack <-> JSON <-> CBOR)
fixtures passing on hosted and firmware targets; size/speed baselines
recorded.

Done: `core/json`, `core/cbor` and `core/msgpack` implement both
`core/data` modes. The 283 mandatory JSONTestSuite inputs, 81 RFC 8949
Appendix A examples, MessagePack round trips and three-way conversion ran
on Linux x86-64, Darwin arm64 and the emulated Cortex-M7. The Cortex-M0
ran the smaller JSON inputs and optimized CBOR and MessagePack fixtures.
The freestanding probes now stage aliased imports by module path.
[The conversion baseline](docs/library.md)
records size and speed. Tier 2 gate run 49874604127 (batch-47) passed.

### R28.30 — TOML and CSV

Status: complete
Depends on: R28.20

Implement **TOML** (v1.0.0) and **CSV** (RFC 4180, configurable delimiter,
quoted fields, streaming row reader/writer) in immediate and retained modes.

Exit evidence: `toml-test` conformance suite and RFC 4180 edge-case fixtures
passing; `refine build`'s manifest reader able to parse through the library's
own TOML module.

Done: `core/toml` reads pull events and retained tables. Both writers
passed the 208 valid and 509 invalid TOML 1.0 cases of `toml-test`
at `96fd0884`, including typed value checks. `scripts/toml/check.sh`
also builds and runs a program through a TOML adapter. The bootstrap
driver's `landin.package` uses keyword statements, so the adapter
writes that syntax (Q-1269). `core/csv` streams configurable-delimiter
rows and retains them as `core/data` lists. The codec fixtures cover
quoting, empty and multiline fields, malformed input, scoped keys,
typed values and storage limits. The small consumers exercise doubled
quotes and Unicode escapes. D6566-D6569 record the CSV dialect, TOML
index and UTC leap-second checks and the retained cursor and writer
that `runtime/codec-toml-cross` uses to copy JSON both ways. The adapter
rejects digit-leading name segments before emitting the manifest. Tier 2
gate run 49934263124 (batch-48) passed.

### R28.40 — XML (immediate streaming + retained DOM layer)

Status: complete
Depends on: R28.10

Implement XML 1.0 as a dedicated module on top of the streaming/retained
foundation, faithfully modeling XML's own structure (elements, attributes,
namespaces, mixed content, ordered duplicate children, CDATA, character
references, processing instructions) with:
- an immediate pull-parser and streaming writer (zero DOM allocation),
- a retained arena-backed DOM tree, and
- an optional projection into the generic R28.10 serdes concepts for
  data-oriented XML.

Exit evidence: W3C XML conformance subset fixtures (well-formedness,
namespaces, invalid-input refusals), round-trip streaming and DOM tests, and
a fixture parsing a real CMSIS-SVD file cleanly; firmware probe passing.

Done: Added `core/data/xml` (`xml.ldn`, `parser.ldn`, `writer.ldn`, `dom.ldn`,
`data_bridge.ldn`, `xml_test.ldn`; D6565): an immediate XML 1.0 (Fifth Edition)
and Namespaces in XML 1.0 pull-parser (`xml.parse`, `xml.next`) and streaming
writer (`xml.write_over`, `xml.copy_events`) over caller-provided slices with
zero heap or DOM allocation and exact `data.position` error reporting (refusing
`<!DOCTYPE>`, custom DTD entities, colons in PI targets, non-ASCII under
`us-ascii`, duplicate/reserved attributes and unbound prefixes), a retained
caller-storage DOM tree (`xml.document_over`, `xml.read_document`,
`xml.write_document`, cleared on failure) preserving elements, attributes,
namespaces, mixed content, ordered duplicate children, CDATA, comments and
processing instructions, and an optional projection into `core/data`'s
`data.reader` and `data.writer` concepts (`xml.data_cursor`, `xml.data_writer`,
with `#text` for attribute-bearing text and mixed-content refusal).
`refine test --library=. core/data/xml` passed 7/7; `runtime/data-xml` passed
W3C well-formedness, 25/25 verified W3C `xmlts20130923` `not-wf` cases
(`not-wf-sa-*`, `rmt-ns10-*`) and 18/18 handwritten exact-position refusal
cases, writer refusals (including duplicate expanded attributes and atomic
validation), streaming and DOM round-trips, verbatim Raspberry Pi `RP2040.svd`
parsing in both modes (plus full 2.5 MB `RP2040.svd`: 37 peripherals, 1,015
registers, 5,249 fields, 32 interrupts, 117,372 DOM nodes), and `core/data`
projection;
`runtime/library-shared-xml` passed `firmware_limits.py` across all 28 images
and Cortex-M0 QEMU (`backend_corpus.py`), with `none/off` 32 KiB FLASH limits
recorded in `compiler/tests/cortex-m/corpus.json`. `./scripts/dev-test.sh
--base=origin/main --run` (160/160 cases, 57/57 `test_library_docs`,
`python3 check.py`, `./highlight/test.sh --integration`) passed. Tier 2 gate
run 49874604127 (batch-47) passed.

### R28 gate

All five format families (JSON, CBOR/MessagePack, TOML/CSV, XML) pass their
conformance suites in both immediate and retained modes across hosted and
firmware targets, with baselines recorded and the full matrix green.

Claimed after `R28.40` on `c70c05087cdf` (over `22ab3b6e53ba`): all four
`R28` items (`R28.10`, `R28.20`, `R28.30`, `R28.40`) are complete with their
conformance fixtures, firmware probes, guide sections and recorded baselines,
`python3 scripts/records.py check --fail-stale` passed
(`compiler/tests/records/math-f32-exhaustive.json` fresh across 30 routines
on `linux-x86-64`, `linux-arm64` and `linux-rv64`, unchanged since
`e6cbc601a08f`), and full Tier 3 + boards `scope=full` gate run
`49958755453` passed (113 succeeded, 8 skipped, 0 failed; rebuilt board
bundles bit-identical to `49828143034` on `7a931971cdec`, plus
`measure-time-*` and cross-host `determinism`, after recording the FreeBSD
amd64 and arm64 size baselines on `c70c05087cdf` from run `49946528330`).

## R29 — Pure-Landin cryptography, optimization, validation and hardening

Pure-Landin cryptography running identically on every target (32 KB firmware
through hosted servers) with zero C-dependency or licensing friction, backed
by compiler-enforced constant-time checks, automated SMT arithmetic proofs,
and a continuous validation/benchmarking lane against **wolfSSL**.

### R29.10 — Constant-time discipline and verification contract

Status: complete
Depends on: R27.20

Establish the compiler and testing foundation before writing any cipher:
- Add `mem.zero_explicit` (a barrier no optimization pass — including
  `R16.87` — may eliminate) and constant-time primitives (`ct_select`,
  `ct_eq`, constant-time comparisons/masks).
- Add a **static IR/backend constant-time check** (taint analysis verifying
  that values marked secret never drive a branch condition, division
  instruction, or memory-index lookup in the lowered IR/assembly).
- Write a plain-language verification contract (`docs/crypto-verification.md`)
  and set up the **wolfSSL reference harness** (differential testing +
  benchmarking), **Wycheproof/NIST test-vector runner**, **SMT limb-math
  checker** (Z3 script verifying overflow freedom and modular equivalence),
  and **`dudect`** statistical timing harness.

Exit evidence: `mem.zero_explicit` pinned by assembly inspection on every
backend at `--optimize=speed`; static CT check passing on constant-time
controls and failing on deliberately leaky branch/lookup controls; wolfSSL
harness and `dudect` smoke running cleanly; cross-provider review passed.

Done: `mem.zero_explicit` uses volatile byte stores and a compiler
barrier. The speed controls inspect all eleven native targets, including
an unread local, and check secret flow through the three `core/bits`
word operations and leaky controls. [The contract](docs/crypto-verification.md)
covers the wolfSSL, vector, Z3 and dudect harnesses and their limits.
Gate run 49978149886 (batch-49) passed.

### R29.20 — Cryptographic hashes and KDFs

Status: complete
Depends on: R29.10

Implement pure-Landin SHA-2 (SHA-256, SHA-512), SHA-3 / SHAKE, BLAKE3, HMAC
and HKDF, freestanding and streaming (incremental `update`/`finalize`).

Exit evidence: NIST CAVP/ACVP and RFC test vectors passing on all hosted and
firmware targets; differential test and speed/size benchmark against wolfSSL
recorded; zero static CT findings.

Done: Five freestanding modules stream the hashes, HMAC and HKDF with
caller-owned storage. In-place initialization fixed stack overruns in
BLAKE3 and HKDF-SHA-512 on constrained firmware. Eight runtime fixtures
cover all eleven targets. [Verification](docs/crypto-verification.md)
records the vectors, ten speed-IR checks per target and the SHA-256
comparison with wolfSSL. Gate `50018152986` passed.

### R29.30 — Authenticated encryption (AEAD)

Status: complete
Depends on: R29.20

Implement pure-Landin **ChaCha20-Poly1305** (RFC 8439) and **AES-GCM**
(bitsliced/table-free constant-time core for all targets, plus hardware
AES-NI / ARMv8-Crypto acceleration where `--level` admits it).

Exit evidence: RFC 8439, NIST GCM and Wycheproof AEAD test vectors passing;
static CT check clean on every target/profile; `dudect` timing run showing no
detectable leakage; differential and performance comparison against wolfSSL
recorded.

Done: Two freestanding modules authenticate before releasing plaintext.
Poly1305 uses 32-bit products to avoid a branching wide multiply helper.
Every current CPU level uses table-free AES. [Verification](docs/crypto-verification.md#authenticated-encryption)
covers the vectors, 22 kernels across eleven targets and four profiles,
dudect and wolfSSL. Both fixtures fit their firmware stacks. Gate
`50052199607` passed.

### R29.40 — Asymmetric primitives and SMT arithmetic proofs

Status: complete
Depends on: R29.30

Implement pure-Landin **Curve25519 key exchange** (RFC 7748) and **Ed25519**
(RFC 8032). Write an automated **Z3 SMT check** (inspired by Fiat-Crypto)
verifying that the Curve25519 field arithmetic (`fe25519` add/sub/mul/sq/reduce)
cannot overflow any limb and matches exact arithmetic modulo `2^255 - 19`.

Exit evidence: RFC 7748, RFC 8032 and Wycheproof Curve25519/Ed25519 test suites
passing; Z3 SMT proof script checking the field arithmetic with a
mutated-bound control that fails; static CT check and `dudect` clean; wolfSSL
differential & benchmark comparison recorded.

Done: `core/curve25519` implements key exchange and pure Ed25519. Splitting
the exchange, signing and verification examples kept all three within
32 KiB of flash at every profile. [Verification](docs/crypto-verification.md#curve25519)
covers source-linked Z3 checks and their failing bound, the RFC and
Wycheproof vectors, secret flow on eleven targets, native dudect samples
and the wolfSSL comparison. `SR-4134` recorded the citation check’s refusal
of the key exchange function name, which it now accepts. Tier 2 gate run 50092723280 (batch-52)
passed.

### Continuous crypto validation and hardening

Continuous items added after `R29.40` covering differential fuzzing against
wolfSSL, new Wycheproof vector drops, `dudect` regression runs on native
hosts and physical boards, and constant-time optimization toward wolfSSL
speeds.

### R29.50 — The cryptography's evidence run by the gate

Status: complete
Depends on: none
Review: required

Of `R29.10` to `R29.40`'s evidence the gate runs the word and wipe
controls alone. The three secret-flow audits (`hash_flow.py`,
`aead_flow.py`, `curve_flow.py`), the compiled leak controls, which skip
without a compiler, the Z3 field proof, the Wycheproof files and the
wolfSSL comparison are recipes in `docs/crypto-verification.md`, so an
optimizer change can put a secret branch into a kernel, or a library
edit break a limb bound, with every lane green. The audits over the
eleven native targets and four profiles, the compiled controls with
`LANDIN_REFINE` set, `field.py` and `limb_math.py` under a pinned Z3 and
the vector files, held in the tree by digest and read without a network,
run on every batch; the wolfSSL comparison from a pinned wolfSSL and the
million-step chain run with the scheduled lanes. Z3 and wolfSSL join the
development shell. A check that cannot run, a missing routine, a stale
input or a solver's `unknown` fails its lane; none is a skip.

Exit evidence: a gate run listing each check by name with its counts,
the ten hash kernels at `speed` on eleven targets, the 22 AEAD kernels
and the curve's inventory at eleven targets by four profiles, all ten
field groups and their failing bound, and no unexpected skip; three
seeded faults, each on a branch of its own and each failing the named
lane: a branch on the swap mask in the key exchange ladder, the 29-bit product
bound, one flipped Wycheproof expectation; a missing solver and a
skipped compiled control shown to fail; `docs/crypto-verification.md`
saying for each check whether every batch or the schedule runs it.

Done: D6817. `scripts/crypto/evidence.py` runs each check by name with
its counts. The new `crypto` job runs the batch checks on every batch,
and `crypto-schedule`, on a full gate only, the wolfSSL comparison and
the million-step chain. Z3
4.16.0 is in every shell, wolfSSL 5.9.1 in the Linux shells, and both
in nix-tools. nix-packages builds wolfSSL, published as Q-1296 answered.
On 8f11f80a6 with the debug compiler, all nine checks passed locally:
110, 968 and 1,408 audits, 29 compiled controls, ten field groups with
the 29-bit bound refuted, and 1,241 Wycheproof cases. The comparison
covered 113 SHA-256 messages, 448 AEAD cases and 112 curve cases per
algorithm. The chain matched at its 100 checkpoints. In gate run
50465994503 the `crypto` job listed the seven batch checks with the same
counts, Z3 from the cache, and the push gate 50474795199 kept it and
passed. Three seeded faults, each on its own branch, failed the `crypto`
job's named check and nothing else in it: the ladder's swap mask
(`curve-flow`, with the compiled curve control, run 50475398542), the
29-bit product bound (`field-proof`, 50476558185) and one flipped
Ed25519 expectation (`wycheproof`, 50477541929). `crypto-schedule`
first runs on the next full gate.
`scripts/tests/test_crypto_evidence.py` makes a missing solver and a
skipped control fail.

### R29.60 — Secret flow checked on emitted code, at every level and on WebAssembly

Status: complete
Depends on: R29.50
Review: required

The audits read the compiler's intermediate code at each target's
default level. Assembly records exist only for the small controls,
backends run passes of their own after the code the audits read, and no
WebAssembly target is in the controls' list, where the backend emits an
ordinary store for a volatile one and nothing for the barrier. A checker
of emitted assembly, or reviewed assembly records bound to the bodies'
digests, covers every kernel of the three inventories at every CPU level
`docs/targets.md` lists and the four profiles: no conditional branch,
memory operand, division, variable shift count, helper call or
variable-latency multiply fed by a secret. The audit also follows the
public wrappers, `seal`, `open`, signing and the exchange, through
checked conversions and to the one status each may disclose. The three
WebAssembly targets join the controls, with the wipe pinned in the
emitted module, and the document says what a WebAssembly engine does and
does not promise about time.

Exit evidence: the checker clean on every kernel by level and profile,
the matrix printed; every existing leaky control failing it, with one
control a backend alone can cause, a truth value made by a branch; an
unknown callee, an unproved narrowing and a status used before the
whole result is folded each refused; WebAssembly rows in the control
records for all three targets, the wipe's stores counted in the module;
a changed body invalidating its reviewed record.

Done: D6997, D6998, D7000. `scripts/crypto/machine_flow.py` interprets the
emitted code, assembly or module, of the 68 inventory routines. With
the item's debug compiler it cleared all 9,520
checks, 14 targets at 35 levels by four profiles, the matrix printed,
no reviewed record needed. `evidence.py` runs `machine-flow` (first
levels, 3,808 checks) and `machine-controls` on every batch and
`machine-matrix` on the schedule; the whole batch group passed. Of 13
controls on 14 targets, the branch, lookup, division, narrowing and
early-status leaks fail everywhere, an unknown callee is refused, and a
returned comparison fails on Cortex-M0 and Xtensa alone, where the
backend makes it by a branch; a secret negation is clean at machine
level everywhere. `aead_flow.py` audits the four wrappers, 1,144
audits. The three WebAssembly targets have control records, each wipe
one zero store. Xtensa truth values lost their branch (D6998); the Xtensa QEMU runs of seven
crypto fixtures passed on both chips. A changed body invalidating its
record is a unit test, as are the four soundness gaps the first review
found and the item closed: a carry chain's carry, a conditional
increment's range, an arithmetic shift's sign and two disclosures that
read alike. Rows `SR-4306`, SR-4307. Batch 58 gate `50568182271` (72 jobs)
and boards `50568190015` (89 jobs) passed on `c2f6b4d8b4aa`.

### R29.70 — Misuse refused at the call

Status: complete
Depends on: R29.50
Review: required

A finalized SHA-2, HMAC or BLAKE3 state stays usable and hashes from an
all-zero chaining value, so a reused HMAC state gives a tag that does
not depend on its key; SHA-3 already refuses. `core` has no
constant-time equality of byte slices and `core/hmac` no verification,
so a caller checking a tag writes the loop that leaks. The overlap rule
is a doc comment: a signature buffer that overlaps its message gives a
corrupt signature silently. SHA-256, SHA-512, HMAC and BLAKE3 stop the
program on an `update` or `finalize` of a finalized or never-initialized
state, with an entry in the breaking list; a public constant-time
equality of equal-length byte slices is added, the three private
comparisons use it, and `hmac.verify_256` and `hmac.verify_512` are
built on it; both AEADs, HKDF, Curve25519 key exchange and Ed25519 require that outputs
overlap no input; and the compressors' word reads stop the program
where they substitute zero today.

Exit evidence: a runtime fixture a module that stops on reuse of a
finalized and of a zeroed state, on every target; the comparison under
the flow audit and in the control assembly records, with a fixture that
accepts the tag and refuses every one-bit change of it; overlap fixtures
for each module; Wycheproof's HMAC-SHA-256 and HMAC-SHA-512 files run
through the new verification, their accepted and refused counts
recorded; every firmware fixture within its flash and stack limits.

Done: D7017. SHA-2, HMAC and BLAKE3 trap on zeroed and consumed states.
The compressors trap on a failed word read. AEAD, HKDF and curve
outputs check for overlap. Both HMAC verifiers and the three private
comparisons use `mem.equal_constant_time`, checked in IR and assembly.
Each pinned HMAC file gave 33 accepted and 54 refused full tags and
87 refused short tags. Sharing the initial SHA state between HMAC
pads kept HKDF-SHA-512 within the Cortex-M0 stack at 3,880 bytes.
All 924 images of the 33 crypto fixtures fit their limits. Batch 57 gate: run `50527893577`.

### R29.80 — Erasure complete and measured

Status: complete
Depends on: R29.50
Review: required

The wipes cover named arrays and states. `sha3`'s permutation leaves 40
bytes of sponge state in a local and `blake3` returns chaining words by
value into locals nothing clears; no streaming state has a public wipe,
though the guide tells a caller to wipe an abandoned one; and four wipes
name their struct's size as a literal. Those are fixed: the locals are
wiped, each streaming state gets a `wipe`, and the wipes take their
length from `sizeof`. Then what is left behind is measured: a harness
paints the stack below the caller, calls each public entry with a
recognisable key and searches the painted region and the returned state
for the key, the clamped scalar, round keys and chaining words, on each
target and profile. The guide states what stays unprotected: registers,
spilled values, a trap before cleanup.

Exit evidence: fixtures showing each new `wipe` and each added clear,
with untouched neighbours, at lengths zero, one, odd and full, after a
success, a refused `open`, a zero exchange and an HKDF refusal followed
by a retry; the scan's matches after every public entry on the hosted
Linux targets and the Cortex-M0, RV32 and Xtensa emulators at four
profiles, reported by entry and location, with a control whose wipe is
removed found by it; the scan in the gate; flash and deepest stack on
the constrained targets with no limit raised, HKDF-SHA-512's 40 spare
bytes on Cortex-M0 included.

Done: D7157 and D7158. Keccak's row and BLAKE3's four output blocks
are cleared where they fall; each streaming state of sha2, sha3, blake3,
hmac and hkdf has a public wipe; and every wipe and struct clear takes
its length from `sizeof`, which `ClearLengths` in
`scripts/tests/test_crypto_erasure.py` matches whole against each
binding's declared type. `crypto-wipe-hash-states`, `-kdf-states` and
`-sponge-states` check every wipe with guards beside it at lengths 0, 1,
odd and full, after one and two BLAKE3 chunks and after `too_long`.
`erasure.py` generates twelve `crypto-erasure-*` scans of each
secret-bearing entry and each `init` and `update` alone, after a
success, a refused `open` or tag, a zero exchange and an HKDF refusal,
alone, retried and wiped; `erasure-fixtures` and `erasure-control` join
the `crypto` job, the control removing each of the five added clears in
turn (found at 18 of 20 Linux x86-64 profile runs). On 7fb52da89 every
scan was clean: 76 images on the Cortex-M0, both RV32 lanes and Xtensa,
and the report on Linux x86-64, arm64 and rv64, with 144 of 144 controls
found and no 16-byte match, only 8- and 9-byte matches. No limit was
raised: on the M0 the Ed25519 signing scan needs 32,656 of 32,768 flash
bytes and HKDF-SHA-512 keeps 3,880 of 4,096 stack bytes (216 spare,
since R29.50), and the existing crypto fixtures moved by at most 524
flash and 48 stack bytes. Ed25519 signing at none/off on RV32 is a D698
lane limit (Q-1382), and firmware reports entries without depths
(Q-1381); SR-2145 and `SR-4386` hold what this met. Gate run 50627473025
passed (73 jobs).

### R29.90 — A function's frame and scratch registers cleared on return

Status: complete
Depends on: R29.80
Review: required

What `R29.80`'s scan still finds is in scalar locals, spilled values and
argument homes, which no library wipe reaches: SHA-2's working words,
the GHASH key's halves, the ladder's mask. The compiler owns its
backends, so a secret-bearing function can ask for its frame and scratch
registers to be cleared on every ordinary return. Whether that is an
attribute the compiler honours or a library discipline is a question
for the maintainer first, asked with the scan's figures. The mechanism
starts on x86-64, arm64 and Cortex-M and is applied to the entries the
scan names.

Exit evidence: the decision recorded; `R29.80`'s scan with no match
after every public entry on the targets the mechanism covers, at four
profiles, and the remaining targets' residue stated; assembly cases
showing the clears on each exit and after the last use; the secret-flow
checks, the wipe controls and every firmware flash and stack limit
passing, with the cost in instructions and bytes an entry recorded.

Done: D7297 applies Q-1416's decision to eight crypto modules and the
two byte writers that take SHA-512's chaining words. Returns clear
frames and scratch registers, including the saved low registers on
Thumb and the unused bits of narrow x86 results. Calls clear outgoing
stack arguments. Across four profiles the eight-byte scan went from
189 matches on Linux x86-64 and 188 on Linux arm64 to none on either.
Cortex-M0 and Thumb-2 (`armv8-m.main`) each returned 42 on all 48 runs.
The signing probe used 32,672 and 32,336 flash bytes respectively and
3,920 stack bytes on each at none/off. The scan detected all five
removed wipes outside the selected modules.
The assembly cases cover both exits and the last use, and
`docs/crypto-verification.md` records costs and the RV64, RV32 and
Xtensa residue. No firmware limit changed. Gate run 50664249121 passed
(72 jobs).

### R29.100 — Proofs for Poly1305 and Ed25519's scalar arithmetic

Status: complete
Depends on: R29.50
Review: required

The Z3 proof covers Curve25519's field. Poly1305's bound, 50 by 8196 by
8191 against 2^32, is the tightest arithmetic in the library, and it and
the scalar routines `ed_reduce`, `ed_mul_add` and `ed_borrow` rest on
comments and vectors, where a rare carry is what vectors miss. Models
linked to the source as `field.py` is prove, for Poly1305's block and
finish with a clamped `r`, that no word overflows across any sequence of
blocks and that the value is right modulo 2^130 - 5, the three carry
passes and the final subtraction included; and for the three scalar
routines that no word overflows and the result is the residue modulo the
group order in its canonical range.

Exit evidence: each model passing with no obligation unknown or timed
out; a control for each that yields a counterexample, a 14-bit Poly1305
limb, a dropped carry pass and an order with one byte changed; a changed
constant or loop bound in `core/chacha/chacha.ldn` or
`core/curve25519/scalar.ldn` failing the source match; compiled results
against an independent integer oracle at zero, either side of each
modulus, maximal digits and long carry chains; all of it run by
`R29.50`'s lanes.

Done: The batch crypto lane checks source-linked Poly1305 and scalar
proofs, four counterexamples and 111 compiled integer comparisons. The
third pass control needs independent first-pass carry and remainder.
The block bound proves that the second pass alone clears a reachable
carry. Both source pins reject constant and loop-bound edits. Batch 57 gate: run `50527893577`.

### R29.110 — Wider vectors, differential runs and chunked input

Status: complete
Depends on: R29.50, R29.70
Review: required

The wolfSSL comparison covers SHA-256, the AEADs and the curve at 112 or
113 fixed cases each; SHA-512, SHA-3, SHAKE, BLAKE3, HMAC and HKDF have
none, and nothing splits a streaming input at arbitrary points, where
streaming hashes break. Wycheproof's HKDF files join the pinned HMAC
files in the runner, each refresh reviewed case by case. The
comparison grows to every hash, HMAC and HKDF against wolfSSL, and
BLAKE3 against its reference vectors. A seeded differential run
exercises lengths around each block, rate and chunk boundary with random
`update` splits for every streaming module, and random AEAD and curve
inputs. One fixture runs a fixed pseudo-random corpus through every
primitive and compares a digest of the outputs on every target, the
firmware and WebAssembly targets included.

Exit evidence: counts by algorithm, file and disposition in
`docs/crypto-verification.md`, the 128 other-length AEAD cases and
Ed25519's accepted and refused policy cases kept apart; the seeded run
on the schedule with its case count stated, no unexplained difference,
failed authentication leaving the output unchanged, and a seeded fault,
one wrong padding byte, found by it; minimized failures replayed
deterministically; the cross-target digest identical on every lane.

Done: Both HKDF files add 169 cases. The 128 other IV lengths split
into 119 GCM and nine ChaCha20-Poly1305 cases. The scheduled 2,098
comparisons catch and reduce a padding fault to empty input. The digest
fixture runs on all seven firmware emulator configurations, with a second
map for the four where it exceeds 32 KiB. The corpus guide now names
the required D698 prefix for a lane limit. Gate run 50627473025 passed
(73 jobs).

### R29.120 — Timing checked at useful strength, on two hosts and the boards

Status: complete
Depends on: R29.50, R29.70
Review: required

The dudect runs are native Linux x86-64 alone, about 80,000 samples for
the AEADs and 12,000 a class for the curve, one pair of classes an
operation, and none for HMAC or HKDF. The runs move to dedicated cores
on x86-64 and arm64 with sample budgets, test orders and thresholds
declared before the run, and classes chosen for each routine: scalars of
extreme weight, field values at and beside the modulus, peers of low
order, a Poly1305 accumulator at and above its modulus, a tag differing
in each byte, `hmac.verify`'s first and last byte. On the boards an
exact cycle counter with interrupts masked counts Curve25519 key exchange, signing, both
seals and both refused opens over random secrets, at each board's level.

Exit evidence: for every class the statistic below its declared
threshold on both hosts across three independent runs, the delayed
control detected, and a noisy run reported as inconclusive; on each
board the cycle counts identical across the secrets tried for each
operation, or the difference explained, with a control holding one
secret branch showing differing counts; boards, clocks, interrupt
policy, binaries and class definitions recorded; the native runs on the
schedule.

Done: `scripts/crypto/timing.py` replaced the dudect smoke and runs
`timing_plan.json`'s 130 tests in 15 families from declared seeds, a
pinned sampler reading RDTSC or CNTVCT_EL0, with a delayed and a null
control in each family and an inconclusive family retried twice
(D7197). Runs 1 to 3 passed on a shared x86-64 EPYC 7302 and on an arm64
Cortex-X925: the largest test statistic was 3.82 against 4.5, and the
weakest delayed control 20.5 against 10. The x86-64 runs retried nine
attempts that the shared host made inconclusive. A `--noise` run was
inconclusive on arm64; on x86-64 it stretched every sample evenly and
passed with its controls holding. A full gate's `crypto-timing` job runs
the `schedule` seed on both GitHub hosts, so the item gates alone.
`scripts/crypto/boards.py` counted X25519, signing, both seals and both
refused opens on all eight board ports, with interrupts masked and every
answer checked against the host's. Every operation's count was exact on
five ports and positional on the ESP32-C5. On the RP2350's Arm port, and
for X25519 and signing on the STM32H753, the counts were noise with no
secret effect (`SR-4406`). Every control was found. The board counts
also showed that Xtensa decided comparison values, wide borrows among
them, with a branch, so AES-GCM and signing depended on the secret on
the ESP32 and the ESP32-S3. This item made the selector compute them
without a branch. R29.60 made the same change (D6998), and the merge
kept R29.60's form. `SR-2756` now holds `SR-4407`'s Xtensa constant-amount wide shifts.

### R29.130 — Portable speed, behind the checks

Status: complete
Depends on: R29.60, R29.100, R29.110, R29.120

Against wolfSSL on one machine SHA-256 runs at 46 MiB/s to 1,135,
AES-256-GCM at 1.2 to 195, Curve25519 key exchange in 1.9 ms to 0.05 and Ed25519
verification in 9.8 ms to 0.06. Checking a stranger's signatures at
about a hundred a second a core is a lever for denial of service. The
portable code is made faster with every check above unchanged and its
proofs moved in step: word loads inline in SHA-2's and ChaCha's inner
loops, taking `SR-2756`'s `bits.read_u32` clause where the library can;
the standard addition chain for the field inverse, a squaring of its own
and a doubling of its own on the curve; fixed-base multiplication from a
table selected in constant time and a word-wise scalar reduction; AES's
key schedule kept across blocks and a faster table-free S-box and GHASH
product. Each part is measured apart and kept only if it pays.

Exit evidence: throughput or time a call against wolfSSL before and
after on x86-64 and arm64, each part's gain stated; every vector, proof,
secret-flow, erasure and timing check of `R29.50` to `R29.120` passing
on the changed code, the field proof covering the new squaring; every
firmware example within 32 KiB and its stack limit; `SR-2756` cut to
what is left.

Done: [Paired measurements](docs/crypto-verification.md#portable-performance)
against `6d05d05d5652` and wolfSSL put Ed25519 signing at 3.05 ms
on x86-64 and 1.16 ms on arm64, down from 7.37 and 3.14 ms. Word
loads, the AES S-box, field squaring, inversion, doubling, fixed-base
selection and scalar reduction paid on both hosts. The four-bit GHASH
product did not. AES already expanded the key once. Compact freestanding
curve paths kept standalone examples within flash and stack limits.
The field proof covers both paths. The Thumb audit now recognizes a
counted fill across a literal pool. Batch and scheduled crypto checks
passed, as did all three native timing seeds on both hosts after
rerunning inconclusive x86-64 measurements. All 132 board images built
with host reference answers. Fresh cycle counts remain for the shared
rig. `SR-2756` retains the shared `bits.read_u32` cost, hardware
acceleration and complex arithmetic. Gate run 50675655767 passed (65
jobs).

### R29.140 — Cryptography and hashing with CPU instructions

Status: complete
Depends on: R29.130
Review: required

Takes `SR-2756`'s hardware AES-GCM clause and extends it to the other
cryptography and hash kernels. First confirm with the maintainer which
instructions each CPU level promises. Select accelerated code at compile
time only where `--level` admits every instruction it uses. Keep the
portable constant-time implementation everywhere else.

On x86-64 cover AES-NI and PCLMULQDQ for AES-GCM, SHA-NI for SHA-2,
and AVX2 and SSSE3 where they help GCM, SHA-2, ChaCha20, BLAKE3 or
Poly1305. On arm64 cover ARMv8 AES, PMULL, SHA-2, SHA-3 and NEON.
On RV64 use scalar and vector cryptography extensions where admitted.
On RV32 cover the bit operations that the selected Hazard3 level
admits from `Zbb` and `Zbkb`.

Exit evidence: the level decision recorded, with assembly checks for
each accelerated path and for the portable fallback on levels lacking
its instructions. Run the same vectors, differential comparisons,
secret-flow, erasure and timing checks on both paths. Record throughput
by level and against wolfSSL on both hosted architectures, and cycles
and image size on RV32. Remove the hardware AES-GCM clause of `SR-2756`.

Done: D7579 adds opt-in CPU levels without changing defaults. The
[instruction checks and measurements](docs/crypto-verification.md#cpu-levels-and-throughput)
cover AES-GCM, SHA-2, SHA-3 and ChaCha, including 12,568 machine checks,
hosted comparisons with wolfSSL and paired Hazard3 runs. ChaCha seal
saved 1,280 cycles and 28 text bytes on Hazard3. Both levels passed the
timing controls and the fixed boot image was restored. Removed the
hardware AES-GCM clause of `SR-2756`, which now also holds `SR-4407`'s
remaining Xtensa shift work. Gate run 51449536748 passed.

### R29.150 — Cryptography and hash peripherals on physical boards

Status: complete
Depends on: R29.140
Review: required

Add providers under `platform/*` that take the board's memory-mapped
peripheral registers as capabilities. Cover CRYP and HASH on STM32H753,
SHA-256 on RP2350, and the AES, SHA, HMAC, ECC and RSA peripherals
present on each of ESP32, ESP32-S3, ESP32-C3 and ESP32-C5. Record the
operations each chip supports. Callers supply the provider explicitly.
Keep the portable implementation for RP2040 and for operations without
a suitable peripheral.

Exit evidence: run the same vectors through the peripheral and portable
providers on each physical board under the rig lock. Record the board,
peripheral and operation with each result, including refused inputs.
Check that unsupported operations use the portable path, that RP2040
requires no peripheral and that the providers clear key material on
completion and failure.

Done: [Explicit providers](docs/crypto-verification.md#board-peripherals)
cover the listed engines, and RP2040 stays portable. All seven rig
boards returned 0 under the rig lock, as the
[run record](scripts/crypto/peripherals/results.json) lists by image
digest and operation path. The checks cover refusals, fallback, forced
timeouts with recovery, cleared keys and results. Q-1509 required a
provisioned key. Under Q-1510 the RFC 4231 test key was burned into
`BLOCK_KEY5` of the rig's ESP32-S3, C3 and C5 after a `--virt` dry run.
Their dedicated HMAC engines matched the RFC tag and software through
slot 5, and refused slot 0. The run stays outside the board gate,
because other rigs lack the key. R37.20 settled `SR-4644`. R37.30 settled
`SR-4645`. Candidate gate run 51577887338 passed.

### R29.160 — Curve25519 in wider limbs

Status: complete
Depends on: R22.120
Review: required

Ed25519 verification runs at about a hundred a second a core, one call
for each certificate of a chain, which makes a server checking client
certificates a target for denial of service and dominates the TLS
handshake with X25519 and signing. The field moves to 2^51 limbs on
64-bit targets and 2^25.5 on 32-bit ones, with extended coordinates on
the curve, behind every check `R29.130` kept.

Exit evidence: Ed25519 verification within 4 times Monocypher on x86-64
and arm64, and at least 1,500 three-certificate chains a second a core on
the arm64 host; TLS handshakes within 10 times portable wolfSSL's rate;
every vector, proof, secret-flow, erasure and timing check of `R29.50` to
`R29.120` passing on the new code, the field proof covering both limb
forms; every firmware example within 32 KiB and its stack limit.

Done: [Wider field elements](docs/crypto-verification.md#wider-field-elements)
and a joint public multiplication put verification at 3.88 times
Monocypher’s time on x86-64 and 3.73 on arm64. Three-certificate chains
reached 2,195 a second on arm64. TLS took 4.99 and 3.64 times portable
wolfSSL’s time. Paired arm64 stores clear the larger frames, and the
hosted curve scans now cover unoptimized products. The field proof
covers both widths. Batch and scheduled crypto checks passed, as did
all three native timing seeds on both hosts. The old cost table’s
radix is corrected. Firmware examples fit. The existing RV32 image limit
for the unoptimized signing erasure probe remains. Gate run 51180372944
passed.

### R29.170 — Portable ChaCha20-Poly1305 and AES-GCM at BearSSL's class

Status: complete
Depends on: R22.120
Review: required

TLS streams prefer ChaCha20-Poly1305 because portable AES-GCM runs at
about a thousandth of wolfSSL's speed on x86-64, which would make bulk
transfer unusable; ChaCha20-Poly1305 itself runs at about a fiftieth.
Both are brought to the class of BearSSL's portable code, constant time
kept, before HTTPS relies on them, and the record layer adds little to
the cipher beneath it.

Exit evidence: on x86-64 and arm64, ChaCha20-Poly1305 within twice
BearSSL's portable code and AES-128-GCM within 3 times its `ct64`;
TLS bulk transfer at 16 KiB records at least 90% of the raw AEAD's
throughput, with zero allocations a record and memory a connection
within the stated budget; every check of `R29.50` to `R29.120` passing
on the changed code; the streams' suite preference reconsidered and
recorded as a decision once AES-128-GCM meets its target.

Done: [Portable record throughput](docs/crypto-verification.md#portable-record-throughput)
on x86-64 and arm64 put ChaCha20-Poly1305 within 1.61 times BearSSL’s
time and AES-128-GCM within 1.93 times. TLS retained at least 95.3%
of raw throughput with no allocation per record and 49,872 bytes per
connection. ChaCha stays first (D7418). The GCM scan now covers the
larger unoptimized frame, and the erasure report checks this tree even
with another tree’s compiler. WebAssembly keeps the byte loop. Batch
and scheduled crypto checks and three timing seeds on both hosts
passed. Board images built for the batch’s physical runs. Candidate gate
run 51233966958 passed.

### R29 gate

`R29.10`-`R29.40` complete with all NIST/RFC/Wycheproof vectors, static CT
checks, Z3 arithmetic proofs, `dudect` runs and wolfSSL differential
comparisons passing across hosted and firmware targets.

Claimed after `R29.40` on `327c192c7220` (over `4c275ca44bc5`): all four
`R29` items (`R29.10`, `R29.20`, `R29.30`, `R29.40`) are complete with their
NIST/RFC/Wycheproof vectors, static CT checks across all eleven native
targets, source-linked Z3 field-arithmetic proofs, `dudect` timing runs and
wolfSSL differential and benchmark comparisons recorded in
`docs/crypto-verification.md`; `python3 scripts/records.py check --fail-stale`
passed (`compiler/tests/records/math-f32-exhaustive.json` renewed on
`463491d9ff2b` for `4c275ca44bc5` after re-hashing all 72 changed
`(routine, target)` digests bit-for-bit across all 30 routines on
`linux-x86-64`, `linux-arm64` and `linux-rv64`); and full Tier 3 + boards
`scope=full` gate run `50124334161` passed (113 succeeded, 8 skipped, 0
failed; rebuilt board bundles bit-identical to `50018157632` on
`e07e4d2459c4`, plus `measure-time-*` and cross-host `determinism`, with
every measured figure recorded after recording Darwin arm64 and FreeBSD
amd64/arm64 size baselines on `327c192c7220` from run `50106293228`).

## R30 — WebAssembly (`wasm32`) target

Adds a native Landin backend emitting WebAssembly (`wasm32`, preserving RP5:
no LLVM, no C codegen) across freestanding, WASI and browser platforms.
Compiling `refine` itself to WebAssembly stays outside and non-blocking.

### R30.10 — Wasm design and concurrency spike

Status: complete
Depends on: R26.20

Study recent Linux-on-Wasm prior art (**Unkernel**, **LinuxOnTab 2.0**, Joel
Severin's Linux-on-Wasm port) and benchmark two concurrency mechanisms
against Landin's stackful-fibre and thread model in `wasmtime` and V8:
1. **JSPI (`WebAssembly.Suspending` / `WebAssembly.promising`)** for
   stackful `core/fibre` switching without stackless coroutine coloring.
2. **Web Workers + `SharedArrayBuffer` + Wasm atomics** for `hosted/thread`.

Record the binary encoding strategy (direct `.wasm` emitter vs `.wat`),
linear memory layout, call/shadow-stack ABI, trap semantics, and host bridge
contract in `roadmap/inputs/wasm-design.md`.

Exit evidence: `roadmap/inputs/wasm-design.md` with measured JSPI switch and
Worker overhead in `wasmtime` and V8, ABI/memory layout contract, and
maintainer questions filed for any open target choices; cross-provider review
passed.

Done: [The proposal](roadmap/inputs/wasm-design.md) specifies direct binary
emission, memory, calls, traps and host adapters. The paired probes measure
JSPI and Workers in Chromium and the distinct native equivalents in
Wasmtime. Q-1290 confirms the separate engine stack limit. Batch 53 lean
gate run `50160639658` passed on `74dc0be55c2d`.

### R30.20 — `wasm32` freestanding backend

Status: complete
Depends on: R30.10

Implement `--target=wasm32` emitting WebAssembly modules directly from
Landin's verified IR: linear memory, shadow stack, traps, exports/imports,
running `core/*`, `numeric/*` and `strings/*` programs on `wasmtime` and
Node.

Exit evidence: freestanding runtime corpus passing on `wasmtime` and Node;
deterministic `.wasm` output verified; size baselines added to
`docs/measurement.md`.

Done: `refine compile --target=wasm32` writes freestanding modules directly
from verified IR (D6794). Repeated static data expands at instantiation
after the billion-byte fixtures exposed expansion in the compiler. Review caught
lost slice images, missing packed bounds and alignment checks, engine
limits on locals and parameters, and excessive nesting on Node. Wasmtime
and Node ran 1,198 fixtures with identical debug and release output.
Another 285 gave the expected refusals and two require page protection.
Both compilers agreed on 5,328 Wasm manifest requests. Sizes are in
`docs/measurement.md`. `SR-4204` recorded batch isolation for form edits, now SR-2534's.
Gate run `50233044131` passed on `42ca9ec92074`.

### R30.30 — `wasm32-wasi`

Status: complete
Depends on: R30.20

Add `platform/wasi` and hosted providers (`hosted/system`, `hosted/blocking`,
`hosted/heap`) over WASI so hosted Landin CLI programs run under `wasmtime`
and WASI runtimes. Supply cached Wasmtime and Node tools for the Linux
gate and run `compiler/tests/wasm.py` there alongside the hosted checks.

Exit evidence: hosted runtime corpus (excluding POSIX/socket-only fixtures)
passing under `wasmtime`; `docs/capabilities.md` updated.

Done: `wasm32-wasi` emits Preview 1 commands with synchronous providers
and a growable heap (D6795). The Linux gate caches both engines and runs
both corpora. Wasmtime ran 1,314 runtime fixtures and four probes with
identical debug and release module bytes. The runner records 174 exclusions
and adapts word-size and OS assumptions exposed by the run. The freestanding
check now expects the three new hosted fixtures to require a hosted target.
Gate 50272540111 passed.

### R30.40 — `wasm32-browser` and concurrency

Status: complete
Depends on: R30.30

Add the browser JS host bridge, `hosted/events` + stackful `core/fibre` over
JSPI (per `R30.10`), and `hosted/thread` over Web Workers +
`SharedArrayBuffer` + Wasm atomics.

Exit evidence: headless browser (Playwright/Chromium) and Node tests
executing fibres, event-loop I/O and worker threads, including Prototype 5's
concurrent workload; `docs/capabilities.md` updated.

Done: `wasm32-browser` runs the two Prototype 5 requests over
`hosted/events` on Node and headless Chromium. JSPI preserves fibre calls.
Workers share linear memory and use Wasm atomics. The browser runner
checks pending input, failure delivery, admission retry, thread storage,
stack reuse and a fatal child panic. It distinguishes a checked stack
trap from engine exhaustion. Q-1290 confirms separate limits
for caller backing and the engine stack (D6796). Preparing reused
backing now retires discarded JSPI resumptions. The browser runner
checks both limits on switched stacks. The `wasm` job runs the
browser corpus with both compiler builds and retains per-program results.
Push gate `50326542794` passed on `dcd5c4dcf8eb` after a rerun of the
FreeBSD arm64 runtime shard that timed out.

### R30 gate

Native `wasm32` freestanding, WASI and browser targets all executing their
corpora deterministically, with size baselines recorded and the full matrix
green.

Claimed on `8515b1605718`. The Tier 3 `scope=full` run `50396675377`
passed with 114 of 122 jobs successful, eight skipped and none failed.
The `wasm` job compared debug and release output and ran all 18 browser
programs on Node 24 and headless Chromium. All 14 timing shards, scaling,
flake and cross-host determinism (`agree` job `155536066189`) passed.
The strict `board-bundles` job `155488489497` matched the images and
board inputs of run `50018157632` and reused its physical evidence.
All seven ports passed and all 1,296 cycle configurations were within
tolerance. No measured figure was missing from the baselines.
`python3 scripts/records.py check --fail-stale` found
`compiler/tests/records/math-f32-exhaustive.json` fresh for all 30
routines on Linux x86-64, arm64 and RV64. `release.complete_pass`
accepted push gate `50396669578` for all 90 required jobs.

## R31 — HTTP and threaded linear algebra (late phase)

Optional/late phase building on R27-R29 and Q-768; may be trimmed or deferred
without blocking R25-R30.

### R31.10 — HTTP/1.1 client and server

Status: complete
Depends on: R27.20, R28.20

Implement an HTTP/1.1 client and server over `core/net`, `hosted/blocking` /
`hosted/events`, and R27's URL/header primitives (with clean pluggable
transport so TLS can wrap connections without changing HTTP code).

Exit evidence: client/server integration fixtures (pipelining, chunked
transfer, keep-alive, malformed-request refusals, concurrent fibre server)
passing on Linux, macOS and Windows.

Done: `hosted/http` reads and writes HTTP/1.1 over replaceable byte
streams. The client and server share framing checks and retire a stream
after failure. The two HTTP fixtures cover pipelined fibre exchanges,
blocking refusals, chunked bodies and short transfers on Linux, macOS
and Windows. Review found that a closing informational response left
no way to finish the exchange. Both directions now reject it, with
Linux checks for that refusal, exact errors and distinct fibre traffic.
SR-4184 records the remaining interoperability and buffering limits.
Batch 54 lean gate run `50183901866` passed on `e64edc350771`.

### R31.20 — Threaded `numeric/dense` level-3 routines

Status: complete
Depends on: R26.10

Planned on Q-768: add threaded forms of `numeric/dense`'s level-3 routines
(`gemm`, triangular solves, factorizations) taking a caller-supplied worker
provider, while keeping the single-threaded routines unchanged and default.

Exit evidence: numerical agreement with single-threaded routines within
existing ulp bounds, measured multi-core speedup on hosted Linux x86-64 and
arm64 via `library_costs.py`, and single-threaded/firmware builds unchanged.

Done: Opt-in worker teams share products, triangular solves and LU,
Cholesky and QR updates. The fixture checks both precisions element by
element, including QR's short final update and local fallback. Five
paired runs of `library_costs.py dense` with four participants and no
fallback gave 1.49–3.73× on Linux x86-64 and 2.32–3.93× on Linux arm64.
The serial product executable matched the base byte for byte and all 32
linked images in the focused firmware comparison loaded identically.
Batch 54 lean gate run `50183901866` passed on `e64edc350771`.

### R31 gate

HTTP/1.1 client/server and threaded `numeric/dense` passing their fixtures
and benchmarks on the full matrix.

Claimed after `R31.20` on `bca6aa37f3e2`: both `R31` items (`R31.10` and
`R31.20`) are complete with their HTTP/1.1 client/server fixtures passing on
Linux, macOS and Windows and threaded `numeric/dense` level-3 routines
verified numerically with measured multi-core speedups on Linux x86-64 and
arm64; `python3 scripts/records.py check --fail-stale` passed
(`compiler/tests/records/math-f32-exhaustive.json` fresh across all 30
routines on `linux-x86-64`, `linux-arm64` and `linux-rv64`, unchanged since
`4c275ca44bc5`); and full Tier 3 + boards `scope=full` gate run `50193615938`
passed (113 succeeded, 8 skipped, 0 failed; rebuilt board bundles bit-identical
to `50018157632` on `e07e4d2459c4`, plus `measure-time-*`, `measure-size` and
cross-host `determinism`, with `measure.py record --from-run 50193615938`
confirming all 6228 baseline keys unchanged).

## R32 — Documentation, prose and learnability (continuous)

Repeatable, multi-provider documentation and prose review and improvement
passes keeping Landin's human-facing documents simple, accessible,
learnable, well-structured, free of walls of text and slop, and easy to
navigate — without losing factual or normative accuracy.

### R32.10 — Multi-provider documentation review playbook and first newcomer pass

Status: complete
Depends on: R25.20

Establish a repeatable multi-provider review and rewrite procedure (extending
`.agents/skills/landin-docs-rewrite/`) and run the first pass across the
highest-traffic newcomer entry points (`README.md`, `tour.md`,
`examples.md`, `docs/from-c.md`, and the site landing/navigation):
- **Two-provider review before and after edits:** one provider audits from a
  newcomer's perspective (simplicity, learnability, breaking up walls of
  text, cutting slop/filler/archaeology, shortening navigation paths to 1-2
  clicks, spotting coverage gaps); a second provider audits factual accuracy
  against `spec.md`, the compiler and the fixtures so no meaning is dropped
  or softened.
- **Concrete rubric** recorded in `.agents/skills/landin-docs-rewrite/` so
  every later continuous pass runs the same disciplined loop on any
  scoped document set.

Exit evidence: updated `landin-docs-rewrite` playbook; recorded multi-provider
review findings; improved newcomer entry points with shorter navigation paths
and broken-up walls of text; `python3 check.py`, `docs/site/` build and link
checks clean; cross-provider accuracy review confirming zero lost meaning.

Done: `landin-docs-rewrite` holds the two-provider pass and its rubric
(path length, walls of text, slop, order, gaps, terms, accuracy), and
`docs/process.md` names it. The first pass, over `README.md`, the tour's
opening, `examples.md`, `docs/from-c.md` and the site's front page, ran a
Gemini newcomer audit and a GPT accuracy audit before and after the
rewrite: the README's first program and reading list now come before
the install routes' detail, the six audited destinations are within two
clicks or scrolls of the README and the front page, and over thirty stale
or wrong claims were corrected. Of the GPT re-check's sixteen findings
of lost or changed meaning, fifteen were repaired and one declined with
its reason; its
third re-read found the pages' meaning restored and two imprecisions in
the pass's own record, corrected after it.
`check.py` now lets the README group its commands in several tables.
`roadmap/inputs/docs-pass-2026-12-14.md` records the pass, and
`SR-3881` carries the findings it left open. Candidate gate run `49211930486`
passed.

### Repeatable documentation and prose passes

Continuous items added after `R32.10` — triggered after major feature/library
phases (`R26`-`R30`) or whenever an audit spots drift, walls of text, long
navigation paths or slop. Each pass names a scoped document surface (e.g.
`docs/library.md` and library doc comments, `docs/commands.md` and
`refine build`/`test`, `docs/targets.md` and firmware guides,
`docs/diagnostics.md`, `docs/server.md`, or a fresh newcomer pass over
`tour.md` and `README.md`), runs the multi-provider review rubric, applies
the rewrites, and verifies `python3 check.py` and zero lost meaning.

The six-wave prose overhaul under `R32.24` to `R32.29` rewrites reader-facing
prose only. It leaves `spec.md`, `spec-targets.md`, `docs/decisions.md`,
`ROADMAP.md`, the five `prototype-*.md` files and the tour's WHAT WAS TRIED
AND DROPPED section untouched: normative text, recorded decisions and
findings stay exactly as they are.

### R32.20 — Second newcomer pass, with the first pass's open findings

Status: complete
Depends on: none

Takes `SR-3881`. The surface is `README.md`, `tour.md`'s opening and its
map of sections, `examples.md`, `docs/from-c.md`, the site's front page
and cards, and the comment in `runtime/example-dice-and-cards`, which
changes only with its fixture. The pass works through every finding
under "Findings left open" in `roadmap/inputs/docs-pass-2026-12-14.md`:
the README's archive, trap, installer and attestation scope, its
narration of closed roadmaps, its install routes moved to a page of
their own behind a table, glosses where atoms, concepts and origin
checks first appear, and the `numeric` cell split; the tour's `defer`
sentence with its trap exception and a map that separates teaching from
reference; `docs/from-c.md`'s blanket claims; `examples.md`'s listed
findings. It also puts what has landed since where a newcomer looks for
it: the project commands, the data formats, dates, cryptography, HTTP
and WebAssembly, each within two clicks of the README.

Exit evidence: every item of the open list fixed or declined with its
reason in the pass's record, and `SR-3881` deleted; the dice listing no
longer denying widths, its fixture's output unchanged and
`./highlight/test.sh --integration` passing; the six newcomer
destinations and the new ones within two clicks or one scroll of the
README and the front page; the accuracy re-check finding no meaning lost
or softened; `python3 check.py`, the site build and its link checks
clean.

Done: the README's install routes moved to `docs/install.md`, a page of
the site's language group behind the README's table (Q-1301, so the item
gates alone), and the musl account to `compiler/ada/TOOLCHAIN.md`; the
README fell from 843 lines to 511. A table under "What to read
next" reaches projects, data formats, dates, cryptography, HTTP and
WebAssembly in one click, and a line under the front page's cards
reaches each of them in one too, except cryptography, whose link goes
to that table and its modules in a second; WebAssembly has its own
targets table. The dice listing writes `{:2}`
and `{:3}` with its output unchanged. Gemini's newcomer audits and GPT's
accuracy audit and three re-reads ran before and after; every open
finding is fixed or declined in
`roadmap/inputs/docs-pass-2026-12-19.md`, the last re-read found no
meaning lost, and `SR-3881` is deleted. `SR-4226` holds the n-body
comment.

### R32.21 — The project guide and the manual, walked through

Status: complete
Depends on: none

`docs/starting.md`, `docs/refine.md`'s "Projects and packages" and
`docs/commands.md` have had no reader's pass since the project commands
landed. The starting guide is walked from an empty directory on a clean
system, on Linux and macOS, every command run as written: `init`,
`build`, `test`, `add`, `fetch`, `tree` and `doc`, with a local package
and a pinned Git source, and the lock and `vendor/` checked on a fresh
copy. Each place where the reader must know something the page does not
say is fixed in the page or filed as a finding. "Projects and packages"
is split by task, with its reference tables after the tasks, and the
manual gets one table of exit statuses and one of environment variables.
What a package command and the editor each check, and where they differ,
is stated where a reader meets it.

Exit evidence: the walk-through's transcript in the pass's record; every
`refine` command's `--help` agreeing with its section, found by running
them; each command reachable within two clicks of the starting guide;
`check.py`'s hold of `docs/refine.md` to the command reference clean and
`docs/commands.md`'s example still run by the native CLI tests; the
accuracy re-check finding no flag, default or failure rule lost.

Done: `docs/starting.md` was walked from an empty directory with every
command as written, on Linux x86-64 with the base's compiler and on
macOS 26 arm64 with the published 0.2.14; both printed the same lines.
The walk found the guide's L0704 claim wrong (a missing `needs` line is
L0006), the emptied lock, the lower version a lock does not follow and
the editor's false L0006, and the guide now names the C toolchain, a
repository on disk through Git's `insteadOf`, the ignore line, a fresh
clone and CI. "Projects and packages" is split by task with the
manifest, lock and `vendor/` after, takes `docs/commands.md`'s `init`,
`add`, `tree` and `doc` sections, and states what the editor checks;
the manual has one exit-status table, per command, and one of
environment variables. Each project command's `--help` names exactly
the options its section gives, and each is one click from the guide.
A Gemini newcomer audit and GPT accuracy audits ran before and after;
of the re-checks' 17, 13, 4 and 3 items all were repaired but the
editor's case of a file directly under `/`, declined with its reason.
`roadmap/inputs/docs-pass-2026-12-19.md` records the pass and its
transcript; `SR-4236` carries the commands' wording, and `SR-3914` the
editor's. Gate run 50627473025 passed (73 jobs).

### R32.22 — The library guide: finding a module, and the new modules' prose

Status: complete
Depends on: none

`docs/library.md` is the largest page a reader meets, 105 sections in
one flat list in an order nobody can predict. The pass first gives it a
table of modules by task at the top, extends "Common tasks" to what has
been added (read JSON, read a CSV file, format a date, hash and encrypt,
make an HTTP request) and groups each namespace's sections. Then it
takes the prose and `---` doc comments of the modules added since the
last pass: dates, logging, the wire formats, `core/data` and its
formats, the cryptography modules, `hosted/http` and `hosted/workers`.
`hosted/http` opens with one request and one response before its
pipeline, with a table of who owns buffers and closing and which
failures retire a stream. It also takes `SR-1895`'s library half:
`core/math`'s section says that `min` and `max` drop a NaN and names the
comparison that keeps one. The pass edits a doc comment where the
comment is the source, and stays out of modules an open library item is
changing.

Exit evidence: the table of modules by task, every module within two
clicks of the README; no section over a stated length without subheads;
the count of modules with a compiled example before and after;
`test_library_docs` passing; the accuracy re-check against the modules'
sources finding no meaning lost, reviewers' predictions of an HTTP
stream's state after an informational response, a close, a truncation,
an idle end of input and an oversized body agreeing with the fixtures;
`SR-1895` cut to its normative half.

Done: `docs/library.md` opens with a table of modules by task, linking
all 106 modules, so each is two clicks from the README; "Common tasks"
gained a date in ISO 8601, a JSON document, a CSV file, SHA-256,
ChaCha20-Poly1305 and an HTTP GET. The sections are grouped by
namespace, each group under a heading with a paragraph naming its
subjects, which the site's library index shows. Runs of over 60 lines
without a subhead in module sections went from 27 to none; modules with
a compiled example inline went from 17 to 20, and all 106 link one.
`hosted/http` opens with one request and one response, compiled from a
new `exchange` in `runtime/http-events`, followed by tables of the
message's fields, of who owns what and of when a stream retires; the
re-check's predictions for an informational response, a close, a
truncation, an idle end of input and an oversized body agreed with the
sources and fixtures, `runtime/http-stream` now refusing an idle end of
input in both directions.
`core/log`, `core/data`, the formats, the cryptography modules,
`strings/base64`, `hex`, `uuid` and `url`, and `hosted/workers` were
rewritten from the audits, with doc comments of `hosted/http`,
`hosted/workers`, `core/toml` and `core/math`. `core/math` says that
`min` and `max` drop one NaN and that a comparison keeps it, and
`SR-1895` keeps only the normative half. `test_library_docs` counts the
opening of the site's library index as content.
`roadmap/inputs/library-pass-2026-12-19.md` records the pass, and
`SR-4246` carries the findings it left open.
The GPT accuracy re-check found fourteen places of lost meaning on its
first read and two on its second, all repaired, and none on its third.
The Codex review's two blocking findings, the untested idle end of input
and open findings not described in the record, were repaired. Gate run
50627473025 passed (73 jobs).

### R32.23 — Targets, firmware and WebAssembly guides

Status: complete
Depends on: none

Since the last read of `docs/targets.md` and `docs/target-matrix.md`,
RV32's and Xtensa's C ABIs and three WebAssembly targets have landed.
Each target family gets a first page that says what works, what a first
program is and how to run it, under QEMU, on a board, in Wasmtime or in
a browser, with the ABI tables after it. `docs/refine.md` gets a
three-row table for choosing between `wasm32`, `wasm32-wasi` and
`wasm32-browser` ahead of their recipes: `landin_main`; `_start` and
preopened directories; the JavaScript bridge, shared memory, Workers,
JSPI and the two stack limits. Describe the `wasm` gate job's
browser coverage on Node and headless Chromium and how to repeat it
locally. The board guide names RV32.

Exit evidence: each first-program recipe run as written with its
transcript kept, a missing preopened directory and a browser without
the needed features among them, with what was observed; each recipe
within two clicks of the target table; the target matrix agreeing with
what `refine` lists; every statement that the gate runs something
checked against the workflow; the accuracy re-check finding no ABI or
target rule lost; link checks clean.

Done: Cortex-M, RV32, Xtensa and WebAssembly each have a page,
`docs/target-cortex-m.md`, `docs/target-rv32.md`,
`docs/target-xtensa.md` and `docs/target-wasm.md`, that says what works,
runs a first program under QEMU, Wasmtime, Node or a browser, says how
to package it for a board and then carries the family's contracts,
moved from `docs/targets.md`, which fell from 1,735 lines to 925
and opens with a table of every target `refine targets` lists, one click
from each recipe. The site groups the pages with it and the target
matrix, so the item gates alone, as the board guide's edit already
does; the manual has the whole listing, the three-row WebAssembly table
and the firmware entry rule; the `wasm` job's runners and how to repeat
them are described against the workflow, and the board guide names its
ports by family. Every recipe ran as written, a missing preopened
directory, a Node without JSPI and a page without cross-origin isolation
among them, and the transcripts, the audits' dispositions and a local
repeat of the `wasm` job, with the debug compiler alone and a local
Chromium in place of the pinned one, are in
`roadmap/inputs/docs-pass-2026-12-20.md`.
Gemini's newcomer audit and GPT's accuracy audit ran before, GPT's
re-check four times after, the last finding no meaning lost. The board
guide's misstated tool defaults are fixed. `SR-4436` (a folded constant
read wrong in GDB), `SR-4437` (no `runtime/browser` or `devices/` in a
release archive), `SR-4438` (`hosted/blocking` refused inside the
library on `wasm32-browser`) record what the pass met, and `SR-4246`
now also carries the findings it left open and D681's wording, which
names only RISC-V.

### R32.24 — Wave 1 of the prose overhaul: the V2 skill and the front doors

Status: complete
Depends on: none

The first of six waves that overhaul Landin's reader-facing prose under
the V2 `landin-docs-rewrite` skill, alongside `R36.10`. The wave installs
that skill — Selection mode for a page's intro, Fidelity mode for
guides, and a cross-provider accuracy check on every diff — adds this
item and `R32.25` to `R32.29`, and rewrites the front-door documents:
`README.md` (Selection mode for the intro), `docs/starting.md`,
`docs/install.md` and `handoff.md` (Fidelity mode). Every fact, number,
code block, citation and warning stays; prose that is stiff,
repetitive, AI-heavy or unclear is rewritten from its facts, and prose
that is already clear is left alone.

Exit evidence: full `python3 check.py` and `./scripts/site.sh` clean;
the README's opening quote, status line, status pointer, first program
and command tables unchanged; no rule, warning, number or citation
dropped, which the manager's cross-provider accuracy check confirms on
the diff before the batch takes the item.

Done: the V2 skill is installed at
`.agents/skills/landin-docs-rewrite/SKILL.md`, the `.claude/skills`
alias still a symlink to it, and `R32.24` to `R32.29` are added here
with the untouched surfaces named in the R32 prose. `README.md`'s intro
was rewritten in Selection mode and `docs/starting.md`,
`docs/install.md` and `handoff.md` in Fidelity mode: AI-heavy and stiff
passages rewritten from their facts, clear prose left alone, every
code block, number, citation, warning, link and status pointer kept.
Full `python3 check.py` and `./scripts/site.sh` pass clean. Completing
the item aged `SR-2756` and `SR-3050` past ten completed items, so both
rows carry a `Kept:` line recording what the items since each row's
last review did and did not change — `SR-3050`'s own record already
marks R16.104's frame-placement investigation as met. The
cross-provider accuracy check on the diff passed before the batch, and
batch 84's lean push gate passed in run `52003097272`.

### R32.25 — Wave 2 of the prose overhaul: the tour

Status: complete
Depends on: none

Alongside `R36.20` to `R37.10`. The surface is `tour.md`, read top to
bottom as a teacher and entered anywhere through a `[NNNN]` link: stiff
and AI-heavy passages rewritten in Fidelity mode, every rule, edge case,
caveat, code block and citation kept. The `### [NNNN]` headings keep
their numbers and the WHAT WAS TRIED AND DROPPED section stays
untouched.

Exit evidence: `python3 check.py --generate` rebuilds `citations.txt`,
the tour's layout case passes, full `python3 check.py` and
`./scripts/site.sh` clean, and the cross-provider accuracy re-check
finds no meaning lost or softened.

Done: `tour.md` is rewritten in Fidelity mode, section group by section
group. The repeated templates go: the sixteen `The fine print:` and six
`Fine print:` lead-ins become context-specific transitions, and the
bold-leadin paragraphs and bullets (`**Label.** Sentence.`) that repeated
across the sections become ordinary prose, their sentences kept. The
AI-heavy idioms are rewritten from their facts (`one word says so`,
`minus the name nobody would read`, `The details, arm by arm:`, `Here is
all of it at once.`, `Three facts about...`), one broken sentence in
[1170] is completed, and the over-long and mid-phrase wraps are fixed.
Already-clear prose is left alone, and `Exact rules: spec [NNNN]` lines
stay as they are. Checked mechanically against the base commit: all 589
`[NNNN]` citations, 197 code fences, 215 table lines and every heading
are identical, and WHAT WAS TRIED AND DROPPED is byte-identical. No
heading title changed, so `constructs.matrix` is unchanged;
`python3 check.py --generate` rebuilt `citations.txt` (42 entry bodies
changed text in place, none moved). The tour's layout case passes
(FILTERED), and full `python3 check.py` and `./scripts/site.sh` are
clean. The first cross-provider accuracy check found three defects (an
invented one-name-per-line lead-in in [0100], `else none` called a
block in [1030], and the citation count in this paragraph); all three
are fixed in the follow-up commit, and the re-check runs with the
manager before the batch. Batch 86's push gate passed in run
`52073058327`.

### R32.26 — Wave 3 of the prose overhaul: the C guide, the examples and the command pages

Status: complete
Depends on: none

Alongside `R37.10` to `R37.20`. The surface is `docs/from-c.md`,
`examples.md`, `docs/refine.md`, `docs/commands.md`, `docs/format.md`
and `docs/server.md`, rewritten in Fidelity mode. Code blocks stay
verbatim: the C guide's blocks are held byte for byte to its fixture,
the examples run in the automated tests, and the manual and the command
page stay held to the command reference.

Exit evidence: full `python3 check.py` and `./scripts/site.sh` clean,
the fixture and example checks passing, and the cross-provider accuracy
re-check finding no rule, default or failure mode lost.

Done: the six pages are rewritten in Fidelity mode. Stiff passages were
rewritten from their facts — the manual's two bold-leadin paragraphs
became ordinary sentences, its locked-version fragment and the command
page's chosen-version fragment became sentences, the examples page lost
two synthetic signposts and a fragment opening, and the server page's
orphaned link sentence became a paragraph of its own — and wrap defects
were fixed across all six. Clear prose was left alone. Every code block
stays byte for byte, verified against the fixtures and the pages' held
examples, and every citation, decision number, diagnostic code, default
and failure mode is kept, the server guide's three held target-list
sentences keeping their openings. Full `python3 check.py` and
`./scripts/site.sh` pass clean. The cross-provider accuracy check on the
diff runs with the manager before the batch. Batch 87's push gate passed
in run `52082773759`.

### R32.27 — Wave 4 of the prose overhaul: the target, crypto, benchmark and IR guides

Status: complete
Depends on: none

Alongside `R37.20` to `R37.30`. The surface is `docs/targets.md`, the
`docs/target-*.md` family pages, `docs/crypto-verification.md`,
`docs/benchmarks.md` and `docs/ir.md`, rewritten in Fidelity mode.
Every ABI table, target rule, measured figure and stated limit stays
exact; no ranking or attribution of why a benchmark moved is invented.

Exit evidence: full `python3 check.py` and `./scripts/site.sh` clean,
the benchmark oracles and target lists unchanged, and the cross-provider
accuracy re-check finding no ABI rule, number or limit lost.

Done: the nine pages are rewritten in Fidelity mode. The three firmware
target pages lost their "What works" bold-leadin bullet walls, which
became ordinary prose paragraphs; the matrix page's cell-type list became
a table and its count-reading bullets became prose; the benchmarks page's
"What separates them" bullets, its eight-entry "Earlier runs"
bold-leadin wall and its "Earlier measurements" bullets all became prose
paragraphs; the crypto page's judge-sorts bold-leadin bullets became
prose and its six curly apostrophes became straight; wrap defects were
fixed across all nine pages and an orphaned fragment on the crypto page
was rejoined to its paragraph. Clear prose was left alone. Every ABI
table, target rule, measured figure, benchmark oracle, target list,
stated limit, code block, identifier and `[NNNN]` citation stays exact
and verbatim. Full `python3 check.py` and `./scripts/site.sh` pass clean.
The cross-provider accuracy check found three factual items — the
ten-program scope of the 12 and 19 December benchmark runs, the Zig
chronology in the earlier-measurements note, and the curly-apostrophe
count — all repaired in a follow-up commit on this branch. The
cross-provider accuracy re-check runs with the manager before the batch.
Batch 88's push gate passed in run `52108594386`.

### R32.28 — Wave 5 of the prose overhaul: the library, diagnostics and capabilities pages

Status: complete
Depends on: none

Alongside `R37.30` to `R37.40`. The surface is `docs/library.md`,
`docs/diagnostics.md` and `docs/capabilities.md`, rewritten in Fidelity
mode. `docs/diagnostics.md` is the editable source of the explanations:
`python3 check.py --catalogue` compiles it into
`landin-diagnostics-explanations.adb`, so a prose edit needs
`--catalogue` and a rebuild. The site's library reference pages are
written by `docs/site/library.py` from the `.ldn` sources' public
declarations and `---` doc comments, so those are edited at the source;
`docs/library.md` itself is edited directly, its examples held to
fixtures.

Exit evidence: full `python3 check.py` and `./scripts/site.sh` clean,
`test_library_docs` passing, and the cross-provider accuracy re-check
finding no module behaviour, diagnostic meaning or capability claim
lost or overstated.

Done: the three pages are rewritten in Fidelity mode. The capabilities
page's Targets section lost its fourteen-entry bold-leadin bullet wall,
which became ordinary prose paragraphs; its "Publishing outputs" and
"Cancelling a build" bold leadins became ordinary sentences, the inline
bold on "Windows arm64" and "C on RV32" was removed, and one curly
apostrophe became straight. The library page's five curly apostrophes
and six pairs of curly double quotes became straight ASCII, four inline
bold patterns were removed. The diagnostics page needed no prose change;
`python3 check.py --catalogue` regenerated
`landin-diagnostics-explanations.adb` and `./scripts/dev-build.sh`
rebuilt. Clear prose was left alone. Every code block, module name,
signature, diagnostic code `Lxxxx`, rule, example, target, count,
stated limit, identifier and `[NNNN]` citation stays exact and verbatim.
Full `python3 check.py` and `./scripts/site.sh` pass clean. The
cross-provider accuracy check found seven dropped subject labels in the
Targets conversion, a dropped "Generated artifacts" scope on the
publication guarantee, a dropped "Elsewhere" that broadened an
empty-module claim, a dropped "refused" on three L0696 forms, and
incorrect counts in this paragraph — all repaired in a follow-up commit
on this branch. The cross-provider accuracy re-check runs with the
manager before the batch. Batch 89's push gate passed in run
`52127157609`.

### R32.29 — Wave 6 of the prose overhaul: the contributor and process documents

Status: complete
Depends on: none

Alongside `R37.40`. The surface is `AGENTS.md`, `docs/process.md`,
`docs/documents.md`, `docs/measurement.md`, `docs/environments.md` and
`docs/harnesses.md`, rewritten in Fidelity mode for a person or agent
working in the checkout. Every rule, command, budget and limit stays;
`AGENTS.md` stays under its byte limit and `docs/process.md` within its
section budgets.

Exit evidence: full `python3 check.py` and `./scripts/site.sh` clean,
and the cross-provider accuracy re-check finding no rule, command or
limit lost.

Done: the six pages are rewritten in Fidelity mode. `AGENTS.md` lost its
unwrapped single-line paragraphs (up to 739 columns), now rewrapped, and
its stiff literalisms, and stays under its 24 KiB cap at 24,546 bytes.
`docs/process.md` kept every section within its byte budget and every
checked anchor: its tier list and three inline bold leadins became plain
text and 66 overlong prose lines were rewrapped. `docs/harnesses.md` lost
its fifteen-entry bold-leadin bullet wall, which became ordinary prose
paragraphs. `docs/documents.md`, `docs/measurement.md` and
`docs/environments.md` lost their synthetic signposts, stiff literalisms
and overlong prose lines; clear prose was left alone everywhere. Every
rule, command, flag, path, threshold, number, table, heading, link target
and citation stays exact and verbatim in the six pages, which gained no
roadmap, register or question identity; every code block keeps its
commands verbatim, the four shell fences in `docs/harnesses.md` that lost
their list indentation when their bullets became prose being the only
byte changes inside a fence. Full `python3 check.py`, `./scripts/site.sh`
and `./scripts/dev-test.sh --base=a46c749eb2d8 --run` (FILTERED to
`python3 check.py`) pass clean. Closing the item aged eight open register
rows (`SR-2145`, `SR-4807` to `SR-4809`, `SR-4811`, `SR-4837` to `SR-4839`)
past ten completed items; each activation was checked against the items
counted and the nearest cross-line commits, and three were met:
Q-1526's and Q-1527's answers (`bb7e310de`) and R22.128's recorded RV32
ratios. One `Kept:` line per row records why each row still waits, four
corrected in the follow-up commit after the cross-provider check found
misstated facts; the three rows whose activations were met may need the
maintainer's scheduling or retirement decision. The cross-provider
accuracy re-check on the diff runs with the manager before the batch.
Batch 89's push gate passed in run `52127157609`.

### R32 gate

When revisiting the R32.28 and R32.29 pages, point readers looking for
wrapping arithmetic in hashes and checksums to `+%`, `-%` and `*%` in
tour [0300]. [Signet's FNV-1a example](roadmap/inputs/signet-feedback.md)
shows why a reader might otherwise reach for assembly.

Standing invariant: human-facing documentation stays aligned with current
capabilities, passes `python3 check.py` and site link checks, and undergoes
periodic multi-provider readability and accuracy passes.

## R33 — Libraries for applications and devices

Use today's language throughout. Capture awkward calls, copies and storage
costs as runnable inputs to R34 as each consumer lands. Independent items
can start as soon as their own dependencies clear.

### R33.10 — Library boundaries and missing facilities

Status: complete
Depends on: none

Compare the programs below and a compiler workload with the generated
library reference. Assign each gap to a shared module, hosted or device
provider, or optional package. Give each a caller, storage budget, target
set and independent reference. Add general facilities the compiler
needs to the library before using them in the compiler.

Exit evidence: build representative hosted and firmware callers, record
baseline sizes, and map each missing operation to an implementation item.

Done: The [library comparison](roadmap/inputs/library-boundaries.md)
maps application and device gaps to their owners, callers, targets,
storage budgets and independent checks. It records linked sizes for
HTTP framing and a recovering parser on Linux and a serial server on
Cortex-M0. R35.20 takes the shared byte line index before frontend use.
Gate run 50814481206 passed (60 jobs).

### R33.20 — X.509 validation

Status: complete
Depends on: R33.10
Review: required

Read DER certificate chains with explicit roots, clock, purpose and peer name.
Add hosted system trust store adapters and test against controlled roots.

Exit evidence: run published path tests and reject expired, mismatched,
untrusted and unsupported chains with distinct errors.

Done: Bounded Ed25519 v3 paths use explicit roots, UTC seconds, TLS
purpose and DNS identities. Hosted adapters check plain system CA files.
The WebPKI client path and controlled OpenSSL server path pass. PKITS
4.1.1 and 4.1.3 refuse unsupported RSA. Tests distinguish time, name,
trust, usage, signature and encoding failures. Firmware limits record
the profiles that exceed flash. Batch 64 gate 50853103772 passed.

### R33.30 — TLS streams

Status: complete
Depends on: R33.20
Review: required

Implement TLS 1.3 client and server streams over the existing cryptography,
with supplied entropy, certificate validation and protocol negotiation.

Exit evidence: exchange fragmented records with two independent peers in
both roles, verify closure and failure handling, and pass applicable
continuous crypto checks.

Done: Client and server streams authenticate the server with Ed25519,
require ALPN and use caller entropy for X25519 and hello randoms.
Both prefer ChaCha20-Poly1305 over AES-128-GCM until portable AES-GCM
meets its R29 optimization target. Both suites passed with both peers.
OpenSSL and GnuTLS exchanged fragmented data in both roles and
distinguished close alerts from truncation. GnuTLS requested key
updates. The memory fixture checks alerts, expiry, negotiation, record limits
including padding, and tag failure. The crypto batch passed. The
stream exceeds the constrained firmware stack. Batch gate run 50914137991
passed.

### R33.40 — HTTPS

Status: complete
Depends on: R33.30

Connect hosted HTTP/1.1 to TLS with verified origin names.

Exit evidence: serve and fetch through both hosted providers against
independent peers. Check name refusal, truncation and connection reuse.

Done: `hosted/https` verifies the DNS name and checks each request's Host
against the original authority. Both hosted providers served and fetched
two messages per connection with OpenSSL and GnuTLS. The peers checked
wrong names, changed ports, truncated requests and the closing alert a
close-delimited response needs. The events peer uses a nonblocking socket
so writes can wait in the event loop. The peer checks the server alert
directly to avoid racing a write against socket closure on Darwin. Batch gate
run 50942301353 passed.

### R33.50 — HTTP/2

Status: complete
Depends on: R33.40

Add negotiated HTTP/2 with HPACK, stream multiplexing and flow control.

Exit evidence: interoperate in both roles, run protocol conformance cases
and show a stalled stream leaves others progressing within memory limits.

Done: `hosted/http2` negotiates h2 over TLS and multiplexes eight streams.
The duplex peer exchanged requests and responses with hyper-h2 in both
roles. With stream 1 stalled, stream 3 completed before stream 1 resumed
and finished. Both roles rejected malformed input across 35 peer cases.
Module tests cover RFC 7541 Huffman examples and table eviction. Review
fixed idle even-stream controls, request target validation, GOAWAY bounds,
status 205, HPACK size updates and retries after partial grants. SR-4492
records the synchronous write constraint, recovery and request limits.
Batch gate run 50972808324 passed.

### R33.60 — Routing and multipart bodies

Status: complete
Depends on: R33.10

Dispatch by method and path and stream multipart uploads to supplied sinks.

Exit evidence: check ambiguous routes, escaped separators, every split
of a boundary and cancellation midway through an oversized upload.

Done: `hosted/http` dispatches by method and raw path segment and streams
multipart requests to a writer per part. `runtime/http-upload` checks
ambiguous routes, escaped slashes, every boundary split, pipelined reuse
and cancellation on a byte limit or writer failure. SR-4184 retains the
remaining HTTP limits. Batch gate run 50914137991 passed.

### R33.70 — WebSockets and server-sent events

Status: complete
Depends on: R33.40

Add WebSocket upgrades and SSE event streams over HTTP/1.1.

Exit evidence: exchange fragmented messages and control frames with a browser.
Reconnect an SSE reader by event ID and bound queues for slow readers.

Done: `hosted/http` switches a GET to WebSocket framing without losing
buffered bytes. Firefox received fragmented text with an intervening
ping, returned a pong and completed the close handshake. EventSource
reconnected after ID 41 and received event 42. The runtime fixture
checks 64-bit lengths, rejects malformed controls before reading the
mask and verifies that a slow writer preserves events queued during a
flush by taking its own copy first. Batch gate run 50972808324 passed.

### R33.80 — Compression

Status: complete
Depends on: R33.10

Stream DEFLATE, zlib and gzip with caller-selected output limits.

Exit evidence: cross-read with zlib at short buffer sizes and reject
truncation, checksum errors and output beyond the limit.

Done: `core/compress` streams all three formats over readers and
writers. The encoder uses fixed Huffman codes and the decoder checks
stored, fixed and dynamic blocks with 32 KiB of caller history. Short
transfers cross-read with zlib. Tests reject truncated prefixes, corrupt
checksums, malformed trees and matches beyond history or the output
limit, shared across gzip members. SR-2746 records the firmware image
selection cost of adding a module. Batch 64 gate 50853103772 passed.

### R33.90 — Durable key-value storage

Status: complete
Depends on: R33.10

Define a block provider and implement a transactional KV store with recovery.

Exit evidence: interrupt each write and flush in a fake device, reopen
on disk, and observe only whole commits under the stated durability model.

Done: `core/io/kv` commits binary settings by flushing an alternate
snapshot before switching one selector byte. `hosted/disk` supplies file
blocks. The recovery fixture cut each of four writes and two flushes with
none, all or alternating pending bytes retained. Each of the 18 images
reopened in memory and on disk as one whole revision. Closing a file
with uncommitted edits preserved the last commit. Batch gate run
50914137991 passed.

### R33.100 — SQL interface and SQLite

Status: complete
Depends on: R33.10

Define statement, parameter, row lifetime and transaction contracts.
Supply an optional SQLite driver through the C boundary.

Exit evidence: exercise NULL, binary values, rollback, busy databases
and cleanup after early exit against a pinned SQLite build.

Done: `hosted/sql` defines statement, binding, row and transaction
lifetimes. The optional `hosted/sqlite` driver ran the inventory client
against pinned SQLite with NULL, empty and embedded-zero blobs, rollback,
a contending writer and early reader cleanup. A second client checked
the committed values. Review caught a lost implicit commit error after
`RETURNING` and silent cleanup on the wrong connection. Checked finish
now reports both. SR-4471 tracks live execution in CI. Batch 64 gate 50853103772 passed.

### R33.110 — PostgreSQL driver

Status: complete
Depends on: R33.30, R33.100

Implement the SQL contract over verified TLS.

Exit evidence: run shared driver cases against a local PostgreSQL instance
and check cancellation, disconnect and transaction recovery.

Done: `hosted/postgres` implements `hosted/sql` through libpq with TLS 1.3
and host verification. The inventory client rejected an unrelated root
and a wrong host, cancelled a query, recovered after a duplicate key
and reconnected after backend termination. It checked committed rows
against a second client. The driver refuses commit in an aborted
transaction because PostgreSQL would silently roll it back. Batch gate run
50942301353 passed.

### R33.115 — Database-independent SQL access through ODBC

Status: complete
Depends on: R33.100

Add an optional hosted driver for the shared SQL interface through an
ODBC driver manager. Let callers select the data source at runtime.
Expose driver capabilities and SQLSTATE diagnostics. Keep driver-specific
SQL and connection settings outside the shared interface.

Exit evidence: run the same client unchanged against two different database
engines through their ODBC drivers. Check bound parameters, NULL, Unicode,
binary data, rollback, unsupported operations and cleanup after errors.
Build and run a client using only the SQLite driver without ODBC installed.

Done: `hosted/odbc` exposes runtime connection strings, driver limits and
SQLSTATE. One client ran through unixODBC against SQLite and PostgreSQL.
It checked copied bindings, NULL, Unicode, binary data, rollback, unsupported
parameter counts and reuse after errors. Reading signed column types with
`SQLDescribeCol` fixed a mismatch between drivers. The SQLite-only client
built and ran with the ODBC libraries hidden. Review added checks for
embedded zeros in text, cleanup after SQLite rolls back automatically
and a failed autocommit reset after a successful commit. Batch gate run
50914137991 passed.

### R33.116 — CouchDB document client

Status: complete
Depends on: R33.40

Use the existing JSON and HTTP facilities for an optional hosted CouchDB
client. Support document creation, lookup, revision-aware updates and
deletion, plus paginated Mango queries. Return revision conflicts to the
caller without silently overwriting changes.

Exit evidence: against a pinned CouchDB instance, round-trip documents,
page through a query and show that a stale update leaves the newer
revision intact. Distinguish missing documents from connection failures.

Done: `hosted/couchdb` uses HTTP and JSON for named documents and Mango
queries. Against the locked CouchDB package, `compiler/tests/couchdb.sh`
reads back a replacement after a stale update and deletion both conflict,
follows bookmarks to an empty page and distinguishes a deleted document
from an unavailable server. Gate run 51084799576 passed.

### R33.117 — MongoDB document client

Status: complete
Depends on: R33.10

Wrap the MongoDB C driver in an optional hosted package. Leave the wire
protocol, TLS and server selection to the driver. Expose BSON documents,
CRUD operations and batched find cursors. Support direct connections and
access through a `mongos` router. Preserve BSON types and document buffer
lifetimes. Keep both document clients independent of the SQL interface.

Exit evidence: run the same client against a standalone MongoDB server
and a sharded collection through `mongos`. Round-trip ObjectIds, dates
and binary fields, verify duplicate-key errors and release cursors on
early exit. Check that unused clients add no driver dependencies.

Done: `hosted/mongodb` wraps libmongoc independently of SQL. The same
Linux x86-64 executable passed against standalone MongoDB and a sharded
collection through `mongos`. It preserved ObjectIds, dates and binary
subtypes across batches and short buffers, handled duplicate keys,
updated and deleted documents and sent `killCursors` on early exit.
A program without the import linked without either driver library.
Gate run 51084799576 passed.

### R33.120 — Additional data formats

Status: complete
Depends on: R33.10

Add a documented YAML subset over existing data events and a Protocol
Buffers wire reader and writer with unknown-field preservation.

Exit evidence: run upstream cases, check precise refusals outside the
subset and exchange messages across schema revisions with a reference codec.

Done: `core/yaml` streams plain block collections into a data writer.
`runtime/codec-yaml` checks YAML Test Suite FQ7F and 229Q, ten
refusal locations and the 1024-byte key limit. Longer keys now point
to the first excess byte. `core/protobuf` exposes complete wire fields.
`runtime/codec-protobuf` updates an older schema's field between two
protoc messages while preserving the newer fields byte for byte. Batch gate
run 50942301353 passed.

### R33.130 — Images

Status: complete
Depends on: R33.80

Read and write PNG over strided pixel buffers.

Exit evidence: compare decoded pixels with libpng and check corrupt chunks,
overflowing dimensions and row padding.

Done: `core/png` reads and writes non-interlaced 8-bit grayscale and RGB
with optional alpha. The codec fixture compares all five filters and
the encoded image against libpng, checks corrupt chunks and size limits,
and preserves padding. Moving its history off the stack kept the full
round trip within the Cortex-M7 stack budget. Cortex-M0 runs the header
and scanline sizing example. Batch gate run 50942301353 passed.

### R33.140 — Audio

Status: complete
Depends on: R33.10

Stream PCM WAV blocks through existing filters and add resampling.

Exit evidence: compare tones and impulses against reference samples within
published tolerances across block boundaries and reject truncated channels.

Done: `numeric/audio` reads integer PCM WAV blocks and resamples each
channel with linear interpolation. The shared fixture filters a stereo
tone and impulse across uneven blocks, matches SoX within `2^-22` of full
scale through the last input sample and rejects incomplete frames.
Gate run 51084799576 passed.

### R33.150 — Graphics

Status: complete
Depends on: R33.130

Rasterize clipped paths and composite layers into supplied image buffers.
Let a caller record paths, fills, clips, layers and images as a command list
in bounded storage it supplies, and replay the list through the rasterizer;
whether direct calls sit on the list or beside it is the item's choice. A
list that does not fit is refused, not grown. Composite a caller's 8-bit or
one-bit coverage mask in a given colour, and an image, under the current
clip at a fractional position. The rasterizer has no notion of text, and
text items, a retained scene graph, animation and GUI concepts stay out.

Exit evidence: compare golden PNGs and check untouched guard pixels at
fractional coordinates and empty clips. Record the reference scene once
and replay it into a full image and into strips with identical pixels.
Composite a mask and an image across a clip edge at a fractional position
with guard pixels untouched. Refuse a list one command short of the scene,
leaving the target unchanged or reporting how far it got.

Done: `core/graphics` replays bounded commands into strided RGBA8.
`runtime/graphics` compares a Cairo polygon PNG and a layered scene
PNG, checks fractional mask and image edges, padding and empty clips,
and matches full replay to four strips. A list one command short
reports its count and cannot replay the unfinished layer.
`runtime/library-shared-graphics` checks diagonal coverage on a triangle.
The module guide now names the exact example link label the site needs.
Batch gate run 50972808324 passed.

### R33.160 — Unicode text and regex

Status: complete
Depends on: R33.10

Generate script properties for Unicode text and expose script classes
in the existing regular expression engines.

Exit evidence: compare all scalars to pinned Unicode data, enable the
corresponding upstream regex cases and measure lean builds without tables.

Done: Script and Script_Extensions agree with the pinned database over
all 1,112,064 scalars. The regex crate's three Greek examples live in
its source, outside the 897 suite cases, and now run in `regex-api`.
Folding before negation keeps Greek iota out of a caseless complement.
The Unicode size report works again. On Linux x86-64 the linear-time
fixture has 196,010 text bytes with `lean`, 151,794 with `smallest`
and 256,357 with defaults. Only the default build references the
Unicode tables. Separate generated files keep the library source pages
under their size limit. Batch 64 gate 50853103772 passed.

### R33.165 — Interactive terminal line editing

Status: complete
Depends on: R33.10

Provide a reusable hosted line editor with prompts, cursor and word
movement, insertion and deletion, searchable history and caller-supplied
tab completion. Edit UTF-8 by grapheme cluster. Let callers disable history
per prompt. Read plain lines without prompts or escape sequences when
input is redirected.

Exit evidence: replay editing, search, completion and resize sessions
through a pseudo-terminal, including combining marks and wide characters.
Check that interrupted reads, EOF and errors restore terminal settings,
that excluded input stays out of history and that piped input works.

Done: [hosted/lineedit](docs/library.md#hostedlineedit) edits one row on
POSIX terminals and Windows consoles. Its pseudo-terminal replay checks
cluster and word edits, recall and exclusion, search, completion, resize,
plain pipe input and mode restoration after Ctrl-C, EOF, malformed input
and a failed read. Invalid UTF-8 lead bytes now fail immediately instead
of waiting for a continuation. A poll after restoring canonical mode
clears Darwin’s pending-input flag without discarding queued bytes.
Review added complete escape matching, a timeout for partial keys,
Home and End variants, draft preservation on ignored input and tests
for full-length CRLF lines on POSIX and Windows. Batch gate run 50942301353
passed.

### R33.170 — Sparse direct methods

Status: complete
Depends on: R33.10

Extend sparse matrices with sparse products and Cholesky factorization.

Exit evidence: compare residuals with SuiteSparse on pinned matrices,
report fill and workspace, and diagnose nonpositive pivots.

Done: `numeric/sparse` counts and forms sparse products and natural-order
Cholesky factors by columns. On three pinned HB matrices the largest
relative solve residual was 2.82e-15 against CXSparse's 2.82e-15.
`compiler/tests/sparse/README.md` records fill and workspace.
`runtime/sparse-direct` checks the counts, residuals and nonpositive pivots.
Gate run 51180372944 passed.

### R33.180 — Constrained optimization

Status: complete
Depends on: R33.10

Extend numeric optimization to smooth nonlinear inequality constraints.

Exit evidence: check objective, feasibility and stationarity on reference
problems and distinguish iteration limits from convergence.

Done: [numeric/optimize](docs/library.md#numericoptimize) accepts
smooth inequalities and returns the last point and its multipliers.
[HS12 and HS22](compiler/tests/optimize/README.md#smooth-inequalities)
check the objective, feasibility, stationarity and complementarity.
Separate runs exhaust zero and one iteration and keep an infeasible
stationary point from counting as convergence. Splitting the two widths
lets every optimized firmware image fit. Only the unoptimized f64
images on ESP32-C3 and SiFive E exceed 32 KiB of flash. Gate run
51180372944 passed.

### R33.190 — Statistics

Status: complete
Depends on: R33.10

Add weighted moments and unsorted quantiles.

Exit evidence: compare statistics with exact rational examples and check
zero weights, empty samples and tied observations.

Done: `numeric/statistics` computes weighted central sums through the
fourth power and sorts a copy in caller scratch for type-7 quantiles.
Both widths match Python fractions and independently sorted ranks,
including ties. The fixtures cover empty samples, zero and invalid
weights, a masked NaN and the scratch boundary. Batch gate run
50972808324 passed.

### R33.200 — Big integers

Status: complete
Depends on: R33.10

Extend bigint conversion with signed byte interchange for exact integer data.

Exit evidence: compare byte round trips with Python at sign boundaries on
both word widths, including short destinations and both byte orders.

Done: `core/big` reads and writes signed two's complement bytes in either
order. The same 54 Python vectors check both limb widths, sign extension
and short writes that leave the buffer unchanged. Reusing the decoded
integer keeps the table within its arena. All four Cortex-M0 profiles
execute and the 28 fixture images fit. SR-2746 and SR-3240 remain open.
Gate run 51180372944 passed.

### R33.210 — Dataframes

Status: complete
Depends on: R33.190

Build nullable typed columns, filters, joins and grouped summaries over
existing CSV input and SQL-compatible null semantics.

Exit evidence: compare duplicate keys, missing data and weighted summaries
with reference tables and record peak storage.

Done: `numeric/dataframe` reads nullable CSV numbers, filters rows and
joins integer keys. SQLite reference tables agree on duplicate matches,
unmatched rows, null groups, counts and weighted means. The seven-row
fixture checks a peak of 856 bytes of caller buffers on 64-bit targets
and rejects short storage. A separate filter fits the small shared probe.
Gate run 51084799576 passed.

### R33.220 — Plots

Status: complete
Depends on: R33.150, R33.210, R33.341

Render dataframe series as labelled line plots and histograms.

Exit evidence: pin tick positions, missing-value gaps, bin edges and
rendered output for empty, constant and mixed-sign series.

Done: `numeric/plots` draws labelled lines and histograms from nullable
real columns into caller storage. The shared fixture compares every byte
of both images for empty, all-null, constant and mixed-sign inputs,
including tick positions and a gap. It checks counts at both endpoints
and the interior edge. At none/off the fixture exceeds 32 KiB of flash
on Cortex-M0 and both RV32 maps. Its three optimized profiles fit. Gate
run 51180372944 passed.

### R33.230 — Python interoperability

Status: complete
Depends on: R33.210

Exchange column buffers with a Python process using an explicit schema,
lengths and error reports. Reserve the CPython extension for R41.20.

Exit evidence: round-trip nullable columns, preserve numeric widths and
report truncated input without publishing partial results.

Done: `hosted/python` exchanges nullable dataframe columns with a Python
process over pipes. A fixed byte vector and round trips preserve signed
64-bit integers and binary64 values. Every truncated prefix fails with
empty stdout and the destination cells unchanged. Gate run 51180372944
passed.

### R33.240 — Flash storage

Status: complete
Depends on: R33.90

Adapt the block contract to erase-before-write flash with wear accounting.

Exit evidence: replay interrupted updates on a flash model and verify
recovery and erase counts on a named board using reserved test storage.

Done: `core/io/kv` alternates NOR banks and counts erase attempts by
sector. The model reopened and reused 144 interrupted updates. On the
Pico H, Q-1458 reserved the last 8 KiB. Interrupting before and after
header publication recovered revisions one and two. SWD confirmed both
sectors, six adapter erases per sector plus one preparation erase each,
and an unchanged resident image ([record](environments/boards/rp2040/flash-test/evidence.json)).
Gate run 51028276996 and boards run 51028284073 passed.

### R33.250 — Embedded networking

Status: complete
Depends on: R33.10

Supply a bounded Ethernet, IPv4 and UDP provider for freestanding callers.

Exit evidence: exchange datagrams with a hosted peer on hardware and
replay loss, reordering and buffer exhaustion with a fake link.

Done: `core/net/ethernet` sends and receives unfragmented IPv4 UDP
datagrams between two fixed stations. A two-slot fake drops and reorders
packets and exhausts buffers. Pico RAM and boot runs exchanged Ethernet frames
over UART with an independent hosted peer that checked every reply byte.
SR-4493 records where a linked worktree looks for remote hosts.
Gate 51201697615 and boards 51201710499 passed.

### R33.260 — USB device support

Status: complete
Depends on: R33.10

Implement enumeration and a CDC serial device over a controller interface.

Exit evidence: replay control transfers and verify enumeration, traffic
and reconnect on a board and host.

Done: `core/cdc` handles enumeration and CDC ACM line controls. A replay
checks interrupted requests, per-direction halt recovery and descriptor
lengths across the packet boundary. The Pico discards stale completions on
reconfiguration. The RAM console ends full packets with a zero-length packet
so longer host reads finish. Linux enumerated it twice across a guarded
power cycle and echoed 1, 63, 64, 65 and 256 bytes each time.
Gate 51258966726 and boards 51258973252 passed.

### R33.270 — CAN

Status: complete
Depends on: R33.10

Expose CAN frames, filters and controller state through a device provider.

Exit evidence: compare simulated and two-node bus traces for arbitration,
filtering and recovery after bus-off.

Done: [`core/can`](docs/library.md#corecan) exposes Classical CAN
standard and extended frames, acceptance filters, controller state and
restart through a device provider. `runtime/library-shared-can` runs two
simulated nodes through simultaneous first attempts and retry, a frame
A's filter rejects, and recovery from an injected bus-off with the
pending frame held. It passed on Linux, on Darwin arm64 and in 28
firmware images. The maintainer closed the item on this software
evidence (Q-1504). No CAN bench exists, so SR-4634 holds the physical
two-node comparison until one is wired on rigpi. Candidate gate run
51577887338 passed.

### R33.280 — Bluetooth

Status: complete
Depends on: R33.10

Support Bluetooth Low Energy discovery and GATT notifications through
a supplied controller.

Exit evidence: replay controller events and interoperate with a second
device through disconnect, rediscovery and resubscription.

Done: `core/ble` selects connectable advertisers and subscribes by
16-bit UUID. Controller replay covers malformed reports, paged discovery
and stale handles. A [BlueZ software peripheral](compiler/tests/ble/README.md)
sent notifications before and after disconnect, with a different value
handle and subscription descriptor on reconnection. No radio was used.
Gate run 51449536748 passed.

### R33.290 — Distributed RPC and discovery

Status: complete
Depends on: R33.50, R33.120

Carry typed RPC over HTTP/2 with deadlines and cancellation. Supply
static and DNS service discovery.

Exit evidence: run two servers, change the discovered set, expire a call
and verify a non-idempotent request is never replayed implicitly.

Done: `hosted/rpc` carries typed unary Protocol Buffers calls on dedicated
HTTP/2 connections with client deadlines and cancellation. The server
waits for GOAWAY so closing cannot race the client's final credit update.
In `runtime/rpc-services` two loopback servers answer through DNS and
static discovery. Removing one, expiring an increment and cancelling
another leaves totals of 11 and 27, with neither increment replayed.
Review added absolute event waits across partial writes, graceful and
failed GOAWAY cases and a check for oversized resolver results. Candidate
gate run 51233966958 passed.

### R33.300 — Tracing and metrics

Status: complete
Depends on: R33.290

Propagate trace context across calls, correlate structured logs and
export counters, histograms and spans to an OpenTelemetry collector.

Exit evidence: reconstruct a multi-process call and check label limits,
loss accounting and bounded storage during collector downtime.

Done: `hosted/telemetry` propagates traceparent and correlates structured
logs. In `runtime/telemetry` a child process reports its caller's span ID.
An OpenTelemetry Collector decoded both spans, a counter delta of 7 and
histogram buckets of 2, 3 and 2. The fixture checks eight labels, a
single 8192-byte slot, 10,000 refused submissions while occupied and
loss counts after a missing reply, collector rejection and discard.
Gate run 51297489569 passed.

### R33.310 — Archive and compression formats

Status: complete
Depends on: R33.80

Add bounded Zstandard and LZ4 streams and ZIP archive reading and writing.

Exit evidence: cross-read archives with independent tools, check expansion
limits and handle truncated entries, duplicate names and empty files.

Done: `hosted/frames` bounds Zstandard and LZ4 output across frames.
Both codecs cross-read with the command-line tools. `core/zip` writes
stored ZIP32 files and reads stored and deflated entries in directory
order. Python's zipfile cross-reads cover repeated names and empty files.
Tests reject truncation, corrupt data and excess expansion. Candidate
gate run 51233966958 passed.

### R33.320 — More image formats and operations

Status: complete
Depends on: R33.130

Add JPEG, BMP and QOI codecs and crop, resize and pixel conversion.

Exit evidence: compare with independent decoders, use published tolerances
for lossy pixels and check malformed dimensions and padded rows.

Done: `core/jpeg` reads and writes baseline grayscale and color JPEG,
`core/bmp` handles both row orders of 24-bit BMP and `core/qoi` preserves
RGB and RGBA. The fixtures match ImageMagick and the QOI reference
exactly and libjpeg-turbo within one level per channel on the two JPEG
vectors. They check malformed dimensions and padding. `core/pixels`
crops, resizes by nearest neighbor and converts gray and RGB with optional
alpha. The JPEG round trip exceeds reference flash only at none/off.
Candidate gate run 51233966958 passed.

### R33.330 — Mixing and MIDI

Status: complete
Depends on: R33.140

Mix bounded streams and schedule MIDI events against the sample clock.

Exit evidence: check clipping, event ordering and sample positions across
block sizes with a reference track.

Done: `numeric/audio` mixes caller-supplied voices and schedules MIDI
channel messages by absolute sample frame. The shared reference track
checks both clipping limits, cancellation before clipping, simultaneous
note changes and exact offsets for block sizes one through eight.
Candidate gate run 51233966958 passed.

### R33.340 — Windows, surfaces and input

Status: complete
Depends on: R33.150

Present caller-owned software images through optional window and input
providers. Separate drawing, presentation and event delivery. Start with
a resizable window showing a clipped image and responding to a pointer,
keyboard and committed text input, focus changes, scroll with precise
deltas, pixel density changes and redraw requests. Keep the same scene
runnable without a display.

Leave two seams open so an out-of-tree GUI library builds on these
windows rather than around them. First, each window provider's own module
lets a caller reach the native window, surface or connection and observe
the platform messages the provider does not handle, for accessibility,
input composition, system text, menus and dialogs outside Landin. The item
chooses between handing out handles with a hook for unhandled messages and
adopting a caller-created window or view for presentation and input; as in
R33.348, portable callers name no native type. Second, one step delivers
pending events, lets the caller draw and presents, driven either by a
caller's loop or by a platform callback, as on AppKit and in the browser
with R33.344. A caller can request a redraw and wake the loop from another
thread or fibre. Accessibility, input composition, clipboard, menus,
dialogs, cursors and several windows stay out of this item.

Exit evidence: replay input and resize events at two pixel densities.
Compare the captured contents with headless rendering. On each window
provider, a test caller outside the provider's module obtains the native
window and observes one platform message the provider does not handle.
Run the reference scene once from a caller's loop and once from the
platform's loop on macOS and in the browser, with identical captures.
Build and run the headless program without any window system or GPU
library, and show that a portable caller that does not use the native
seam names no native type.

Done: `core/window` defines events and checks the caller’s RGBA8 storage.
The AppKit and Canvas providers adopt caller-owned windows and canvases.
Both expose the native object and leave unhandled messages observable.
Local runs of `examples/window` matched headless pixels at two densities
in caller and platform loops on macOS and Firefox. The shared
runtime fixture checks clipping, scalar input and a buffer one byte short.
Gate run 51297489569 passed.

### R33.341 — Precomputed glyph sets

Status: complete
Depends on: R33.150

Define a precomputed glyph set format, look up a scalar's glyph and draw
its coverage mask into a caller-supplied image or strip. Serve plot labels
in R33.220, small displays in R33.345 and deterministic headless captures.
Leave shaping, font fallback, font-file parsing and an evicting cache to the
GUI library, which uses each platform's text rendering; the host tool that
bakes a glyph set from a font file lives in the GUI repository.

Exit evidence: draw a fixed glyph set at integer scales into RGBA8, RGB565
and one-bit targets and compare each with a reference image. Check that a
missing scalar is reported or drawn as the set's declared replacement glyph.

Done: `core/glyphs` looks up scalar metrics by binary search and reports
`missing` for absent scalars. It clips scaled coverage masks to the supplied
rows. `runtime/library-shared-glyphs` compares full images and one-row strips
with fixed RGBA8, RGB565 and monochrome bytes at scales one and two, and
checks the last partial byte and rejection of a short mask.
Gate run 51084799576 passed.

### R33.342 — Portable GPU interface and provider trial

Status: complete
Depends on: R33.150
Review: required

Design an optional Landin interface that accepts a device from its caller.
Query features and limits separately for drawing, presentation and compute.
Make buffer and texture ownership, uploads, command submission, completion,
readback and release explicit. A device can render offscreen. Return an
unsupported operation or let the caller choose a software path.

Try wgpu-native through the C boundary first. Compare a small direct API
binding on the same host if packaging, memory use or missing features
warrant it. Use external shaders, starting with WGSL for WebGPU-compatible
providers. Leave compiling Landin kernels to a later compiler decision.

Exit evidence: render a textured quad offscreen and read it back. Report
dependencies, shader tools, cold start, memory and supported targets.
Record the provider choice and exercise limits, device loss and release
while commands are in flight with a fake provider.

Done: [The offscreen trial](examples/gpu/README.md) selects wgpu-native
through C with external WGSL. Five Linux x86-64 Vulkan runs on llvmpipe
matched all 64 RGBA bytes. The Landin fake checks independent capabilities,
limits, in-flight release and cleanup after device loss. Gate run
51297489569 passed.

### R33.343 — Native accelerated rendering

Status: complete
Depends on: R33.340, R33.342

Implement the selected provider for surfaces and offscreen images.
Target Vulkan on Linux, Metal on macOS and Direct3D 12 on Windows.
Try Vulkan on Windows and FreeBSD and OpenGL or OpenGL ES where useful
for older or smaller devices. Use the same Landin drawing calls across
providers and report the actual adapter, API and shader path.

Exit evidence: render the reference scene on Vulkan, Metal and Direct3D 12,
including a resized surface and an offscreen capture. Check clipping,
blending and texture updates against software with stated tolerances.
Exercise missing drivers and report software adapters separately.

Done: [The native tile](examples/gpu/README.md#native-surfaces) checked
surface acquisition and presentation. Offscreen captures matched software
exactly before and after resize and texture update
on Metal (Apple M1 Pro), Vulkan and OpenGL (llvmpipe) and Direct3D 12
(Microsoft Basic Render Driver). The bridge checks for missing adapters
before surface creation and releases partial allocations on failure.
A missing mapped range fails readback. The example handles wheel library names and
refuses noninteractive Windows sessions. Windows Vulkan was unavailable
and the FreeBSD sysroot lacked Xlib and wgpu-native. Gate run 51380810551
passed.

### R33.344 — Browser graphics from WebAssembly

Status: complete
Depends on: R33.340, R33.342

Connect the browser worker to WebGPU through the host adapter. Provide
a WebGL 2 drawing path for the common scene and a software presentation
path when neither API is available. Handle asynchronous setup, surface
resize and context loss without blocking the browser event loop.

Exit evidence: force each path in browser tests and compare captures,
input and recovery. Reject unavailable compute on the WebGL 2 path.
Keep freestanding Wasm and WASI independent of browser imports.

Done: [Worker graphics](examples/window/README.md#worker-graphics)
presents the Landin tile through WebGPU, WebGL 2 or Canvas 2D. Transferring
an offscreen bitmap fixed transparent WebGPU captures in Chromium.
All three paths matched the native input replay byte for byte at both
sizes and after provider replacement on SwiftShader or software. WebGL 2
refused compute. The local `./examples/window/test.sh --graphics` run also
checked loss during setup and valid resizes after oversized frames. No CI
lane runs that option. The freestanding and WASI builds have no browser imports.
Gate run 51380810551 passed.

### R33.345 — Small displays and hardware-assisted transfers

Status: complete
Depends on: R33.150

Render dirty regions in caller-sized strips to monochrome, grayscale
and RGB565 displays. The caller supplies the dirty regions as a bounded
set of rectangles; the renderer computes no damage, and a caller whose
changes exceed the bound redraws the full frame. Provide a software path on Cortex-M, RV32 and
Xtensa. Let a device provider accelerate a transfer, fill or blend
when hardware permits. Keep transfer completion and buffer reuse explicit.

Exit evidence: reproduce a full image with a 320 by 8 RGB565 strip in
5 KiB of pixel storage, and render a whole 128 by 64 one-bit frame without
strips in 1,024 bytes. Report total RAM, stack, flash and transferred
bytes separately for each. Given two separate dirty rectangles, transfer
only the strips that intersect them and reassemble a panel equal to the
full software image. Compare strip output on all three families with a
reference and capture a physical board transfer with and without hardware
assistance. Test reuse before completion and a partial final strip.

Done: `core/display` packs dirty rectangles directly into caller storage
and refuses reuse until completion. A device can fill or blend a solid
colour into a packed strip. The fixture checks accepted operations and
software fallback when the device declines. The [measurements](docs/library.md#coredisplay)
cover the 5 KiB RGB565 strip and 1 KiB monochrome frame. Both matched
reference pixels on Cortex-M0, RV32IMAC and Xtensa ESP32. Two rectangles
updated 19 bytes in four transfers including a short final strip.
The [RP2040 RAM run](environments/boards/rp2040/ram-record.json) under
Q-1474 captured the same eight grayscale bytes over UART by CPU and DMA.
Gate 51341878197 and boards 51341885506 passed.

### R33.346 — Portable compute dispatch

Status: complete
Depends on: R33.343, R33.344

Expose compute pipelines, storage buffers, workgroup limits and dispatch
independently of windows. Use external kernels and explicit synchronization.
Let the caller retain data on the device across calls or select a CPU
implementation. Never silently move a workload between devices.

Exit evidence: run a vector transform and reduction on a native GPU and
browser WebGPU. Compare with CPU results for empty and partial groups,
reject excessive dispatches and distinguish transfer from execution time.

Done: [Windowless compute](examples/gpu/README.md#windowless-compute)
kept one buffer across two WGSL dispatches. Metal on Apple M1 Pro,
Vulkan on llvmpipe and Chromium WebGPU on SwiftShader matched the Landin
CPU path for empty, full and partial groups and rejected excessive work.
Flushing deferred writes before the first wait separated upload from
execution and readback. Gate run 51449536748 passed.

### R33.347 — Accelerated numerical and image operations

Status: complete
Depends on: R33.320, R33.346

Offer opt-in GPU paths for a dense matrix product and image resizing.
Retain existing CPU defaults and document precision and layout constraints.

Exit evidence: compare numerical error and pixels with independent references
for odd dimensions, padded rows and edge cases. Measure end-to-end costs
including setup, upload and readback alongside repeated device-resident
calls. Report where the CPU wins as well as any speedups.

Done: [Optional native kernels](examples/gpu/README.md#matrix-products-and-image-resizing)
matched binary64 references on Metal and Vulkan (Mesa llvmpipe). Maximum
absolute product error was below 0.00001252 and pixels matched exactly.
The M1 Pro CPU won single calls. With data resident, the larger product
and resize took 1.076 and 0.712 ms against 3.055 and 1.991 ms on the CPU.
Gate run 51464198453 passed.

### R33.348 — Direct bindings and interoperability

Status: complete
Depends on: R33.343, R33.346

Expose optional platform bindings for a concrete operation outside the
portable interface. Specify who owns imported and exported resources,
which device can use them and how completion is communicated. Keep native
handles out of portable callers.

Exit evidence: exchange a texture or buffer with a native peer, verify
its contents and release it exactly once. Refuse incompatible devices
and unsupported sharing. Show the portable example still builds alone.

Done: The optional [Metal binding](examples/gpu/README.md#direct-metal-buffer-exchange)
retained a native buffer across a synchronous blit on Apple M1 Pro.
The peer verified all 64 bytes and observed deallocation. The trial refused
duplicate release, private storage and a simulated device mismatch.
The portable fake ran separately on Linux without GPU dependencies.
Gate run 51464198453 passed.

### R33.349 — Graphics and compute coverage across targets

Status: complete
Depends on: R33.341, R33.344, R33.345, R33.347, R33.348

Publish a matrix per target and provider. Include Linux x86-64, arm64
and RV64, both Windows and FreeBSD architectures, macOS arm64, all three
Wasm environments and the three firmware families. Separate compilation,
software execution and physical acceleration. Record untested combinations
and explicit refusals. WASI and freestanding Wasm require a supplied host
interface for any GPU access.

Exit evidence: retain driver and device identities, captures, error bounds,
memory and timing reports. Run deterministic software and fake-provider
checks in CI. Require hardware results for each claimed accelerated path.
Verify that ordinary compiler, library and firmware builds acquire no GPU
dependencies and that disabling acceleration preserves the software scene.

Done: The [provider matrix](examples/gpu/README.md#graphics-and-compute-coverage)
records five compilation probes on fourteen targets. The gate now checks
the fake, headless replay, three browser drawing paths and SwiftShader
compute. Disabling both GPU APIs preserved the tile. The previously
ungated Metal peer runs on Darwin when a device is present and matched
all 64 bytes on an M1 Pro. Both display images ran on all three emulated
firmware families without GPU libraries. Gate job durations from run
51317836685 replace stale estimates (`SR-4306`). The RPC fixture now
keeps one deadline across sends when Windows accepts a whole burst.
Candidate gate run 51495204202 passed.

### R33.350 — Line breaking and collation

Status: complete
Depends on: R33.160

Extend the existing normalization and segmentation support with line
breaking and locale-aware ordering.

Exit evidence: pass pinned conformance cases, compare selected locale
orderings with an independent implementation and measure table costs.

Done: `strings/unicode` walks optional and mandatory line breaks and
compares Latin text with Spanish, Swedish and Turkish tailorings. Both
line APIs pass all 19,346 Unicode 18 cases, including unassigned emoji
with implicit line class XX. Five locale lists match ICU across 8,444
pairs. The line trie takes 9,008 bytes and collation adds 67 bytes of
ranks beside normalization and locale data. SR-2268 retains broader
CLDR ordering. SR-2337, SR-2746 and SR-4246 retain their renderer,
firmware selection and documentation findings. Gate run 51297489569 passed.

### R33.360 — Address configuration and reliable streams

Status: complete
Depends on: R33.250

Add ARP, DHCP and TCP to the embedded provider with explicit buffer limits.

Exit evidence: acquire a lease and exchange a stream with a hosted peer,
replay lost packets and lease expiry, and measure board RAM and image size.

Done: `core/net/ethernet` acquires a DHCPv4 lease, resolves a neighbour
with ARP and opens a TCP stream with one 256-byte segment in flight.
A hosted Python peer checks 78 exchanges including loss, lease expiry,
shrinking and zero windows, stale ACKs and overlapping retransmissions
across sequence wrap. The Pico probe links in 11,756 bytes of flash and
2,212 bytes of static RAM. A separate Armv6-M replay observed 2,872 bytes
of stack including the harness. Gate run 51380810551 passed.

### R33 gate

Pass the full matrix with independent interoperability reports, board
traces, storage and image budgets, and runnable examples of remaining
language friction. Verify optional dependencies stay out of unused builds.

## R34 — Language evolution from library use

### R34.10 — Compare language and library designs

Status: complete
Depends on: R33.10

Start with available callers while R33 continues. Compare each proposal
with existing forms and revisit retained decisions against concrete costs.

Exit evidence: record candidate rules, alternatives, compatibility risks
and runnable acceptance and refusal cases for each feature family.

Done: The [design comparison](roadmap/inputs/language-design.md) pairs
seven candidate rule sets with existing callers, alternatives and migration
risks. The [executable examples](roadmap/inputs/language-cases.py) check
accepted and refused inputs for each. Fifteen existing fixtures pin the
current behavior. SR-2268 stays open for localized output. Language and
ABI rules remain unchanged. Gate run 51476949448 passed.

### R34.20 — Wide integers

Status: complete
Depends on: R34.10

Add `u128` and `i128` with literal, conversion, arithmetic and layout rules.

Exit evidence: compare boundary arithmetic with arbitrary precision,
check overflow diagnostics and test ABI support or explicit refusal per target.

Done: D7659 adds contextual 128-bit integers with checked conversions,
arithmetic and internal calls. Boundary products and quotients agree with
arbitrary precision. Fixtures check overflow, narrowing and the C boundary.
Compile-time alignment now agrees with stored values. Trimming trailing blank
lines in grammar blocks restored room for rules without rewrapping prose
(`SR-3916`). Candidate gate run 51529359848 passed.

### R34.30 — Reduced precision

Status: complete
Depends on: R34.10

Define `f16` and `bf16` storage, rounding, promotion and arithmetic.

Exit evidence: check every encoding against reference conversions and
compare native and software paths at ties, subnormals and NaNs.

Done: D7679 defines distinct two-byte storage in `numeric/reduced` and
explicit widening for arithmetic. Direct calls reject known finite overflow.
A manual run compared conversions from f32 with GCC. Hosted tests check
every encoding of both formats. Cortex-M0 checks a sample and the same
rounding boundaries. `roadmap/inputs/language-cases.py` now refuses finite
bfloat16 overflow and avoids double rounding. The checker accepts replacement
functions returning ordinary structs. L0304 points to the storage module.
Retired `SR-1895` by distinguishing target arithmetic NaNs from canonical
module results and storage conversions. Candidate gate run 51529359848 passed.

### R34.40 — Fixed point and decimal

Status: complete
Depends on: R34.20

Implement fixed-point and decimal arithmetic with explicit scales,
rounding and overflow behavior.

Exit evidence: compare sensor calibration and financial calculations with
exact rational references and reject incompatible scales.

Done: D7759 adds `numeric/scaled`, whose radix 2 or 10 and digit count are
fixed type parameters over 64-bit units. Deduction refuses cents plus
mills and a binary scale against a decimal one. Products, quotients and
rescaling name the destination and rounding mode, round the exact `i128`
result once and fail with a declared overflow. Calibration and invoice
fixtures match an exact rational reference in all seven modes. Q15 ties
differ from nearest-even only where the upper unit is odd. On Cortex-M0
the 128-bit code fits the optimized profiles only (`SR-4715`). Candidate
gate run 51604568315 passed.

### R34.50 — SIMD

Status: complete
Depends on: R34.10

Define portable lanes, masks, loads and reductions with scalar fallback.

Exit evidence: compare image and audio kernels across feature levels,
test partial vectors and inspect generated instructions and code size.

Done: `core/mem` adds masked loads and stores and a seeded left fold
over fixed arrays. `runtime/vector-masked` compares image and audio tails
with scalar loops, checks sparse and rejected stores and catches reordered
addition. At speed on x86-64, v1 and v2 used scalar subtraction and
`mulss` (8,428 and 11,180 bytes of text), v3 used `vpsubb` and `vmulps`
(11,564 bytes). Candidate gate run 51529359848 passed.

### R34.60 — Strided multidimensional views

Status: complete
Depends on: R34.10

Generalize slices to checked shapes and strides while preserving origins
and write permissions.

Exit evidence: transpose and crop without copying, check negative strides
and empty axes, and refuse escaping views and overflowing offsets.

Done: `core/view` checks signed element strides and fixed-rank shapes
over ordinary slices. The shared fixture transposes two and three axes,
reads a reversed crop, writes through a cropped transpose and checks
empty axes, zero strides and overflow. `negative/core-view` rejects a
frame escape and a writable view of immutable input. Candidate gate run
51529359848 passed.

### R34.70 — Destructuring and matching

Status: complete
Depends on: R34.10

Extend existing field bindings and variant matches to nested patterns.

Exit evidence: check single evaluation, exhaustive coverage, redundant
arms, payload mutation and consumption on each control-flow path.

Done: D7739 extends field bindings and case arms to nested patterns. The
fixtures check one evaluation, copies of mutable results, disjoint and
exhaustive tag paths, payload writes and consumption on each path. They
distinguish independent siblings from live aliases and preserve D134's
computed copy. A second match of the same subject cannot replace a live
element's array or hide a frame address written through another name.
The same writes through a slice or pointer are still missed, as before
(SR-1278). An immutable named result is bound without a copy. Repeated
fields and names are refused, and a binding that tests a case is sent to
`match`. A result binding named `from` now gets the keyword diagnostic
and a usable name (SR-3849). Candidate gate run 51577887338 passed.

### R34.80 — Variants and optional values

Status: complete
Depends on: R34.70

Express optional values with generic variants and matching. Decide
where shorthand improves on explicit cases and existing optional pointers.

Exit evidence: distinguish nested absence, null pointers and declared
errors in SQL rows and iterators. Pin layout and missing-case diagnostics.

Done: D7880 writes an optional value as a generic struct with a variant
part and adds no keyword, shorthand, built-in type or borrowed payload
bit. The fixtures pull SQL rows from a fake driver: the end is absent, a
NULL column is some absent, zero is some some zero, and a busy step stays
a declared error. An iterator's adapter keeps an absent item apart from a
present optional pointer holding its atom. Instances are laid out as the
structs written by hand at three depths on every target. A match
omitting `some((state: absent()))` is refused, and L0312's note and
explanation now say how to read the dotted path. D137 refused every
nested optional; D7879 accepts an instance from an expanding instance's
own actuals and still refuses a body that grows itself. The iterable and
SQL interfaces keep their entries. Candidate gate 51626925903.

### R34.90 — Recheck the library callers

Status: complete
Depends on: R33, R34.20, R34.30, R34.40, R34.50, R34.60, R34.80

Compare the complete library corpus with the language designs. Measure
changes in copying, allocation and image size on hosted and small targets.

Exit evidence: retain before and after results and regression fixtures
for each adopted change. Record rejected alternatives with their evidence.

Done: The [caller measurements](roadmap/inputs/library-recheck.md)
compile four trials both ways and screen the rest of the corpus by
reading. A `u128` product of two words stopped x86-64 emission and took
twice the pair's instructions. D7881 to D7883 fix the crash and fold known
words, so the product now beats `bits.multiply_wide` on every target, and
the linked `numeric/scaled` image at size shrinks by 5.0% on Cortex-M0,
5.6% on RV32 and 18.0% on x86-64. D7885 keeps the limbs, float digits,
dense tails and found flags: each measured trial grew images with no copy
or allocation saved, and the screened callers share their shape. CBOR keeps
NaN payloads (D7884). `SR-4715` takes the x86-64 carry and
`SR-3849` the misleading L0201 after a two-line call's `else`.
Candidate gate 51676983630.

### R34 gate

Replay the completed R33 caller corpus and document every adopted rule,
alternative and migration in the specification, decision records and tour.
Pass the full matrix including parser, editor, diagnostics, target ABI,
runtime and firmware size checks.

## R35 — A source bootstrap for Debian

### R35.10 — Define the offline build and measure the starting point

Status: complete
Depends on: none

Start alongside R33.10. Identify the Debian suites and architectures to
support, beginning with Linux amd64 and arm64. Inventory the actual build
inputs, including generated files, the assembler, linker and test tools.
Distinguish a Debian package build from reproducing the project's release
toolchain. Measure a clean Ada build where possible and record any missing
distribution dependencies. Agree a practical time and memory budget for a
one-off build on named hosts before comparing approaches.

Exit evidence: a clean, network-disabled build log or precise dependency
failures, a list of packages and licences, and a repeatable measurement
recipe. A downloaded compiler in a Debian container does not qualify.

Done: The [Debian baseline](roadmap/inputs/debian-bootstrap.md) records
the packages, licences, generated inputs and offline recipe for amd64
and arm64. Including the security archive resolved the libc header
mismatch. On amd64 the distribution Ada compiler rejected five
conversions before linking. The log measures that failure. Arm64 has
package evidence only. Q-1437 sets the trial budget. Gate
run 50814481206 passed (60 jobs).

### R35.20 — Translate only what the first native compiler needs

Status: complete
Depends on: R35.10

Try a Python standard-library translator from current Landin source to
temporary Python. Start with a scanner and parser that R36.10 can reuse.
Add and test a shared byte line index in the library before using it
for source locations, as [the compiler caller](roadmap/inputs/library-boundaries.md#compiler-caller)
describes. Run them over real compiler inputs. Include a small compiler that emits a
native executable, so the trial exercises output and linking as well.
Compare copies and aliases, slices, evaluation order, integer boundaries,
failure propagation, arena reuse and byte layout with native execution.
Trace the transitive source closure including target branches. Report
unsupported constructs at their source location.

Exit evidence: in a fresh Debian build without Ada, an older Landin,
network access or a binary seed, the translated program emits a working
native compiler for the trial language. That compiler rebuilds the trial
and passes positive and negative fixtures. Record time, peak memory and
the temporary files. If Python fails, retain a minimal reproducer and
the failed criterion for R35.30. This is feasibility evidence only.

Done: The [offline Python trial](roadmap/inputs/debian-bootstrap.md#python-trial)
rebuilt a stream compiler byte for byte on Debian amd64. Stripping the
linker's temporary object names made executable comparison repeatable.
The Landin frontend uses the new shared byte index. Native amd64 and
emulated arm64 agreed with translation on the frontend and probes.
Native arm64 bootstrap and the reference budgets remain unmeasured. Batch 64 gate 50853103772 passed.

### R35.30 — Choose the smallest sufficient bootstrap

Status: complete
Depends on: R35.20
Review: required

Stop at Python generating Python if it meets the agreed budget and
semantics. If the trial fails, retain the reproducer as R35.20 evidence
and test the failing operation first with Python generating temporary C,
then if needed with a small portable bytecode interpreter. A translation
to C here requires an explicit review against RP5. No product backend
changes. Ask the maintainer before falling back to an Ada seed. Avoid a
chain of historical releases. The translator serves one transient build,
with no public language, performance or backwards compatibility commitment.

Exit evidence: a working trial, cost and dependency report for the first
adequate route, or a documented blocker for the migration decision. A
failed trial closes R35.20 only with the reproducer and failed criterion.

Done: Keep Python generating Python for the trial. The seed used to
refuse arm64. Both stream compilers now rebuild byte for byte, on
native amd64 and emulated arm64. The [route comparison](roadmap/inputs/debian-bootstrap.md#bootstrap-choice)
records two clean offline Debian runs and the migration blocker.
Neither reference machine has a native measurement against Q-1437.
Batch gate run 50914137991 passed.

### R35 gate

Repeat the selected trial offline from the same source tree or demonstrate
why none qualifies. A negative result rules out migration on that route.

## R36 — Decide whether to self-host

### R36.10 — Replace one compiler stage experimentally

Status: complete
Depends on: R35.20

Reuse the trial frontend at a tested Ada boundary. If translation failed,
build the experiment with the existing compiler independently. If the
stage cannot run, isolate the blocker for R36.20 and retain a reproducible
case as the negative result. Compile real sources
with the experimental and reference paths. Compare tokens, syntax,
diagnostics and source locations on valid and malformed programs. Include
large inputs and measure build time, memory, output size and edit latency.
If the compiler needs a missing standard library facility, add and test it
in the library and use it immediately. No temporary compiler-local substitute.
This rule applies throughout the migration.

Exit evidence: paired corpus results or the isolated blocker, a list of
resolved library gaps and
a measured estimate of which stage boundaries, build changes and host
services the migration needs. Test shared table lifetimes at the boundary.
Keep experiments independent of the shipping
driver until the decision.

Done: The [scanner trial](roadmap/inputs/scanner-trial.md) matched the Ada
path on 13 inputs. Preserving spacing fixed recovery of a missing binding
name. Ada trees and diagnostics survived stream disposal and table additions.
Indexing spellings cut import from 160 to 46 ms after a one-byte edit.
The scanner took 14 ms and the full trial took 220 ms against Ada's 185 ms.
The trial still splits a right shift. The driver is unchanged. Batch 84's
lean push gate passed in run `52003097272`.

### R36.20 — Choose the production compiler path

Status: complete
Depends on: R33, R34, R35, R36.10
Promotion: maintainer
Review: required

Compare incremental replacement, a direct self-hosted build and continued
Ada development. Account for all targets, the test harness, CI and release
builds, bootstrap maintenance and the cost of duplicate tooling. Decide
whether build latency justifies moving part of R40 forward. Prefer full
self-hosting through incremental replacement if the evidence supports it.

Exit evidence: record the maintainer's choice, the production compiler
owner for each stage, rollback criteria and parity tests. If migration is
declined, retire the unused R37 items in this change, amend the R37 gate
and rewire downstream dependencies to the chosen path before tooling starts.

Done: In [Q-1552](roadmap/questions/Q-1552.md) the maintainer chose to
build a complete Landin compiler directly. Ada keeps every production
stage until a separate whole-toolchain switch decision. The
[comparison](roadmap/inputs/production-compiler.md) covers all 14 targets
and the cost of maintaining two compilers. Keep R40.30 in place. The
trial measured a full reparse with 46 ms of token import after an edit,
leaving the benefit of build reuse unknown. Batch 85's push gate passed
in run `52067197333`.

### R36 gate

The choice has evidence and an executable dependency order. A prototype
alone cannot authorize replacing the compiler.

## R37 — Self-host the production compiler

Build one complete Landin compiler alongside Ada. R37.10 through R37.39
are milestones in that separate build. No Landin stage enters the Ada
driver. Until the maintainer approves R37.40, Ada owns source handling,
scanning, parsing, syntax and diagnostics, resolution, typing, origins,
evidence, lowering, IR verification, optimization, every emitter, linking,
host adapters, the driver and all project, editor and split commands.
Keep Ada current for CI and distribution. At the switch Landin takes all
these responsibilities together. Keep the matching Ada build and commands
available for rollback.

Start with R35.30's Python translator. Extend it against the real frontend
closure first, retaining a reproducer for each unsupported construct.
Run the stream trial on both native Q-1437 hosts before relying on its
budget. A stream pass alone cannot qualify the compiler. If a library
facility is missing, add and test it in the standard library and use it
immediately. Every port must exercise its actual transitive sources, including library
imports and target branches, through the chosen bootstrap route. Record
unsupported constructs, peak memory and time before extending the port.
Resolve failures or return to the migration decision before proceeding.

Stop on a bootstrap failure, a missed resource budget, differing fixed
point builds, a failed lane or an unexplained parity difference. Preserve
the input, logs and toolchain identities. Keep Ada as default or, after a
switch, restore the matching Ada compiler and commands together, rebuild
from clean sources and rerun the failing comparison and full gate. Require
a reviewed explanation or fix and passing evidence before trying again.

**Switch goalposts and tolerances.** `R37.40` and the `R37` gate judge the
self-hosted compiler against the Ada reference by priority tier. **P0**
items are hard switch blockers; **P1** items are parity goalposts (any
miss requires a written explanation and explicit maintainer sign-off);
**P2** items are tracked guardrails. Relaxed self-hosted compiler runtime
tolerances reflect current Landin-vs-GNAT codegen (`docs/benchmarks.md`);
`R16.107` and `R16.108` close those gaps to `<= 1.00x` Ada after the
switch.

| Priority | Metric | What / how it is measured | Switch tolerance vs Ada (or ceiling) | Post-switch target | Enforced at |
| --- | --- | --- | --- | --- | --- |
| P0 | Correctness and corpus parity | Positive, negative, runtime, ABI, debugger (GDB/LLDB/PDB), Wasm/browser and board suites across all 14 targets; frontend and diagnostic byte-for-byte parity | 0 unexplained diffs (100% pass; exact diagnostic, span and dump parity) | Same | R37.10-R37.40 |
| P0 | Internal contract coverage | Fake-FS driver/stage tests, 32-bit target-width isolation, invalid-IR rejection, cancellation, child env, atomic publication | 100% of Ada internal contract cases accounted for | Same | R37.20, R37.30 |
| P0 | Determinism and fixed point | Stage-2 vs Stage-3 native rebuild of `refine` and split commands (`bindings`, `dap`, `site`, `svd`); cross-host determinism; debug vs release emission equality | 0 bytes diff (exact SHA-256 match); no hash-order dependence | Same | R37.30, R37.40 |
| P0 | Firmware hard ceilings | `library-shared-x509` flash on Cortex-M (size and speed) and RV32 (speed); `counterpart` on Cortex-M0 (size and speed) | <= 32 KiB flash (0 regression past existing ceilings) | Same | R37.30, R37.40 |
| P0 | Clean offline bootstrap budget | Full clean source bootstrap (Python translate, native rebuild, fixture checks) on Ryzen 5 5600 and Raspberry Pi 5 (Q-1437) | <= 60 min wall, <= 8 GiB cgroup peak RSS on each host | Same | R37.40 |
| P1 | Emitted code size (all targets) | `scripts/measure.py size` across all hosted and firmware workloads, CPU levels and 9 opt/spec profiles | <= 1.01x aggregate, <= +1% any workload (every diff declared and explained) | <= 1.00x (`R16.108`) | R37.30, R37.40 |
| P1 | Emitted code speed (deterministic) | QEMU instruction counts (RV64, Cortex-M) and physical board cycles (all 8 rig boards) | <= 1.01x instructions; board cycles <= +1% (or port noise floor) | <= 1.00x (`R16.108`) | R37.30, R37.40 |
| P1 | Emitted code speed (hosted wall) | Paired interleaved `measure.py` wall runs on Linux x86-64/arm64 and macOS arm64 | <= 1.03x geomean, no workload past runner noise tolerance | <= 1.00x (`R16.108`) | R37.30, R37.40 |
| P1 | Firmware stack usage | Build-report static stack estimates and board stack-paint peaks (`library-shared-x509`, `tls-client`, firmware corpus) | <= 1.02x (and no stack budget overflow) | <= 1.00x (`R16.108`) | R37.30, R37.40 |
| P1 | Compiler compile time (throughput) | Paired `refine compile` wall time across small, medium, large and self-build workloads at `none`, `size`, `speed`; `scaling` lane | <= 1.50x Ada wall time; scaling exponent preserved | <= 1.00x (`R16.107`) | R37.30, R37.40 |
| P1 | Compiler peak memory (RSS) | Peak cgroup/RSS of `refine compile` on large workloads and self-rebuild | <= 1.50x Ada peak RSS | <= 1.00x (`R16.108`) | R37.30, R37.40 |
| P1 | Interactive and LSP latency | `refine check`, `refine fmt` and `refine lsp` edit-to-diagnostic latency on large files | <= 1.50x Ada median latency | <= 1.00x (`R16.107`) | R37.30, R37.40 |
| P2 | Compiler executable size | Stripped release binary size of `refine` and split commands (`bindings`, `dap`, `site`, `svd`) across Linux/macOS/FreeBSD | <= 1.50x Ada binary size | <= 1.00x (`R16.108`) | R37.40 |
| P2 | Stage-2 self-rebuild time | Native Landin `refine` rebuilding itself from clean sources | <= 1.50x Ada `gprbuild`, within CI lane timeouts | <= 1.00x (`R16.107`) | R37.40 |

### R37.10 — Frontend and diagnostics, source snapshots

Status: complete
Depends on: R36.20

Start the separate frontend with source snapshots and their line maps.
Keep the reference path available for comparison. Add independently
reviewable items at the measured stage boundaries before each large port.
Avoid hash-table iteration order in emitted diagnostics or symbol tables.

Exit evidence: compare identities, source bytes, coordinates through EOF
and line spans against Ada across the positive, negative and diagnostic
fixture sources. Test malformed input, storage lifetime and exhaustion.

Done: The [source comparison](roadmap/inputs/frontend.md) matched Ada at
710,724 positions in 2,290 snapshots. The translator now handles the
borrowed snapshot result that stopped it and the full source table closure.
R37.11 through R37.14 carry the remaining frontend comparisons. Batch
87's push gate passed in run `52082773759`.

### R37.11 — Scanning and interned spellings

Status: complete
Depends on: R37.10

Build the token and spacing streams, name table and lexical faults over
the Landin source table. Preserve evidence for the parser and renderer.

Exit evidence: compare token kinds, spans, coordinates, spacing, interned
spellings and faults byte for byte against Ada across the positive,
negative and diagnostic corpora. Include shifts, malformed literals,
comments, repeated names and deterministic output after table growth.

Done: The [scanner comparison](roadmap/inputs/frontend.md#scanning-and-interning)
matched Ada across 2,560 snapshots, including all 95 token kinds and
eleven fault kinds. Restricting sign generation to punctuation fixed
three bracketed decimals misread as literals. The translator guards
runtime names and handles
remainder, negation and loop exit. The scanning library supplies UTF-8
recovery and stable spelling ids across index growth. Batch 88's push
gate passed in run `52108594386`.

### R37.12 — Syntax table and dump

Status: complete
Depends on: R37.11

Build the syntax table, forest and canonical dump. Measure the parser
subdivisions before porting them and insert smaller comparisons where
they can be reviewed independently.

Exit evidence: construct matching trees on both paths and compare dumps,
spans, links and names after token disposal and table growth.

Done: The [syntax comparison](roadmap/inputs/frontend.md#syntax-table-and-dump)
matched Ada on 544 nodes after relocation, copying and transfer. The
translator now handles zeroed word records, field updates and record
slices. The measured parser comparisons R37.15 through R37.18 precede
R37.13. The checker now explains how to order the dependencies of a
whole phase, settling `SR-4491`. Batch 89's push gate passed in run
`52127157609`.

### R37.13 — Parsing and recovery

Status: complete
Depends on: R37.18

Complete the parser with the full recovery and repair rules. Keep
diagnostic records for the renderer and preserve recovery across line
breaks. Exercise the combined parser on the whole fixture corpus.

Exit evidence: compare syntax dumps and ordered diagnostic records byte
for byte against Ada on the positive, negative and diagnostic corpora,
including malformed input, lexical faults, shifts and recovery.

Done: The [comparison](roadmap/inputs/frontend.md#parsing-and-recovery)
matched Ada on 3,793 fixture sources, 103 recovery probes and 1,463
prefixes. Wider frames removed the token refusal. The parser preserves
the next statement across a broken line and places a missing operand
before trailing blanks. The 2,033 required files agree on 86,165 nodes,
280 combined records and 35 line edits. Damaged conventions and a
missing `is` no longer abort the comparison. Written conversions keep
both argument lists across line breaks. Separate mutation and deletion
samples still differ on 491 of 18,000 comparisons (`SR-4950`). Ada still
runs every stage. Batch 90's push gate passed in run `52149227502`.

### R37.14 — Diagnostics and frontend parity

Status: complete
Depends on: R37.13

Build the diagnostic catalogue, reporting and rendering in Landin.
Exercise the whole frontend together against the Ada reference.
Include the damaged buffers in `SR-4950` in the adversarial audit.

Exit evidence: compare token kinds, spans, coordinates, spacing, interned
spellings, syntax dumps and rendered diagnostics byte for byte against Ada
on the positive, negative and diagnostic corpora. Include malformed input,
lexical faults, shifts, recovery, table lifetimes, deterministic output and
a targeted adversarial audit for silent frontend misparses or lookup
surprises.

Done: The [frontend comparison](roadmap/inputs/frontend.md#diagnostics-and-frontend-parity)
matches Ada on all 162 catalogue entries and 2,033 required files,
including rendered diagnostics. The parser now offers the missing edit
and suppresses the extra report in `SR-4950`. A struct's bare `end`
leaves the next declaration intact. Calls leave stray suffixes for
recovery. Damaged link annotations preserve following atoms and routines.
The translator keeps quoted `else` in messages. SR-4960 tracks differences
on damaged input. A late import after a quoted path now produces both
diagnostics and moves only when the prelude ends on a separate line.
Ada still runs every stage. Batch 90's push gate passed in run
`52149227502`.

### R37.15 — Token cursor and import prelude

Status: complete
Depends on: R37.12

Start the [parser comparisons](roadmap/inputs/frontend.md#parser-boundaries)
with lookahead, line and indentation facts, nesting limits, the import
prelude and the program root. Keep the token stream disposable.

Exit evidence: compare empty and import-only trees, path names, aliases,
selections, stopping tokens and malformed prelude reports against Ada.
Include comments, CRLF and a following declaration.

Done: The [import comparison](roadmap/inputs/frontend.md#token-cursor-and-import-prelude)
matched Ada on 43 files through the program root, including the stop
token and 34 ordered reports. Review exposed missed labels on foreign
spellings after an import. Another 33 fragments check those and keyword
suggestions using alignment distance in `core/text/scanning`. Short-buffer
retries exercise the translator's new support for parenthesized call
recovery. Ada still runs every stage. Batch 89's push gate passed in
run `52127157609`.

### R37.16 — Types and signatures

Status: complete
Depends on: R37.15

Build type and declaration headers, formals, fields, parameters and
returns. Start with complete declarations whose bounds and initializers
need only names or literals. Keep mixed signatures in source order.

Exit evidence: compare dumps, signature and shared-type links, spans
and ordered reports against Ada for type declarations, concepts,
conformances and external routines, including malformed headers.

Done: The [header comparison](roadmap/inputs/frontend.md#types-and-signatures)
matched Ada across 173 files, 1,879 nodes and 115 ordered reports.
Separate runtime and generic views preserve the written signature.
The comparison caught a field named like its struct losing the closer
to a supposed variant part, and a missing concept pointing both labels
at `any`. Review caught two silent acceptances, an invalid first union
member and a second link annotation. The translator now handles arrays
of local word records and Boolean arguments. Ada still runs every stage.
Batch 89's push gate passed in run `52127157609`.

### R37.17 — Expressions and bindings

Status: complete
Depends on: R37.16

Read expressions, places, calls and bindings. Connect expression bounds
and initializers to the type and declaration parser. Retain recovery
clauses beside the ordinary slots and the evidence for line decisions.

Exit evidence: compare trees, links and reports against Ada on complete
bindings with precedence, shifts, selectors, slices, literals, labelled
arguments, expression recovery and line continuations.

Done: The [expression comparison](roadmap/inputs/frontend.md#expressions-and-bindings)
matched Ada across 252 files, 8,481 nodes and 84 ordered reports. It
distinguishes a binding of type `concept` from a damaged declaration,
keeps routine heads out of linked and ordinary bindings, and preserves call closers on
depth refusal and labels on touching operators. The translator now
recognizes word records declared in later files and gives nested
labelled calls enough frames to reach the parser limit. Ada still runs
every stage. Batch 90's push gate passed in run `52149227502`.

### R37.18 — Routine bodies and module composition

Status: complete
Depends on: R37.17

Connect statements, patterns, control expressions, nested routines and
declaration dispatch. Close the recursive paths through blocks, fixed
conditionals, function values and call recovery.

Exit evidence: compare Ada dumps and ordered reports for whole modules,
including shared bindings, match arms, missing closers, misplaced
imports, nested recovery and a valid declaration after a damaged body.

Done: The [module comparison](roadmap/inputs/frontend.md#routine-bodies-and-modules)
matched Ada on 120 inputs, 11,046 nodes and 61 ordered reports. Blocks
now accept statements in named handlers. Reading grammatical bodies
first keeps a following control, recursive call or fixed arm separate
from a closer. An unnamed end leaves the next conformance or directive
intact. The translator now distinguishes `returns` from `return`.
Ada still runs every stage. R37.13 takes full recovery and repairs.
Batch 90's push gate passed in run `52149227502`.

### R37.20 — Semantic analysis and verified IR

Status: complete
Depends on: R37.14

Begin the semantic port with lexical resolution across the files of
one module. Take `SR-4644`, the direct unsigned byte reversal that fails
in lowering. Split the remaining work at the measured comparison
boundaries before porting the checker and IR.

Exit evidence: compare scopes, declaration identities, bound and
deferred references and ordered diagnostic sites against Ada. Audit
shadowing, forward references, duplicates and block boundaries. Run
the direct conditional byte reversal on RV32.

Done: The [scope comparison](roadmap/inputs/semantics.md) matched Ada
on 57 modules and 1,263 nodes. Separate translated module scopes removed
a collision between the parser and resolver. Review found the same
unchecked provider defect for imported structs as for scalars. The Ada
checker now follows the concept a direct call uses. Both arms of the
`u32.reverse_bytes` conditional and the struct call passed on RV32,
settling `SR-4644`. R37.21 through R37.29 carry the remaining comparisons.
Ada still runs every stage. Batch 91 gate run `52165670569`.

### R37.21 — Configuration, modules and imports

Status: complete
Depends on: R37.20

Build module selection and configuration over the Landin source and
syntax tables. Resolve active declarations, options, imports, aliases,
privacy and tool namespaces. Keep host effects behind the fake host
interface and derive target facts from the selected target.

Exit evidence: compare graphs, active nodes, identities and diagnostics
with Ada on multiple roots, sibling files, cycles, denied imports,
conflicting options and branches that differ between target widths.
Include the fake filesystem cases.

Done: The [rooted comparison](roadmap/inputs/semantics.md#configuration-and-imports)
matched Ada on 102 fake hosts at two target widths, including 87 import
edges, 990 inactive nodes and 154 diagnostics. The expanded cases
caught missing default CPU features, incorrect wide integer alignment
and unchecked linker arguments. Review caught a missing diagnostic
for moved and removed modules. Both translations and both Linux
binaries now agree. Ada still runs every stage. Batch 91 gate run
`52165670569`.

### R37.22 — Complete name resolution and application matching

Status: complete
Depends on: R37.21

Complete the scope walk for generics, concepts, patterns, loops, nested
routines, recovery, return sources and projections. Resolve qualified
names and classify calls, conversions and constructions.

Exit evidence: compare all resolution tables, refusals, suggestions and
fixes against Ada across accepted and rejected fixtures. Audit shadowing
across file and block boundaries, ambiguous labels and repeated uses
of refused imports. Check stable ordering after table growth.

Done: The [resolution comparison](roadmap/inputs/semantics.md#application-matching-and-repairs)
matched Ada on 95 module groups and 256 rooted requests, including
158 edits. It caught an extra unknown-name report for a wildcard.
Review found a missing suggestion when a concept reference spelled
an imported namespace. The resolver now supplies the full edits.
The probes cover nested function signatures and local function values,
shadowing, ambiguous labels, repeated refused imports and both file
orders after table growth. Ada still runs every stage. Batch 91 gate
run `52165670569`.

### R37.23 — Types, layout and constant evaluation

Status: complete
Depends on: R37.22

Build type identities and signatures, aliases, recursive types, aggregate
layout and folding. Keep target byte counts and alignment independent
of the host. Measure and subdivide the checker before large ports.

Exit evidence: compare normalized types, sizes, offsets, folded values
and diagnostics on 32-bit and 64-bit targets. Audit recursive aliases,
overflow, packed fields and C layout against Ada.

Done: The [declaration comparison](roadmap/inputs/semantics.md#types-layout-and-constant-evaluation)
matched Ada on 431 groups at both widths, including 977 diagnostics.
The cases cover signatures, recursive aliases, C and packed layout,
integer and Boolean folds, and the sites of overflow and cycle errors.
Review caught a wrong array element identity in the Ada dump and
differences between copying a distinct value and reading its scalar.
Array identities keep the full count even when only a pointer fits
on RV32. The translator now preserves wide record fields. A failed scalar load
in Ada lowering led to copying both limbs of nested wide fields. Both
translations and both Linux binaries agree on the comparison. Ada
runs every stage. Batch 92 gate run `52290060304`.

### R37.24 — Expression and routine checking

Status: complete
Depends on: R37.23

Port inference, contextual typing, conversions, calls, assignments,
control flow and routine checking. Take `SR-5001`, a valid wide integer
used as an out-of-range array count. Preserve the boundaries between
checking declarations and checking reached bodies. Compare the
[secondary diagnostics](roadmap/inputs/semantics.md#types-layout-and-constant-evaluation)
for failed conversions, arithmetic and measurements through aliases.

Exit evidence: compare typed expressions, calls, inferred bindings and
ordered refusals with Ada. Include adversarial literal boundaries,
ambiguous constructions, cycles and unreachable imported bodies.

Done: The [rooted comparison](roadmap/inputs/semantics.md#expression-and-routine-checking)
checks inferred types, calls, assignments, control flow and reached
bodies against Ada on both target widths. The declaration comparison
now covers the 22 secondary diagnostic differences. For `SR-5001`,
Ada now reports L0300 at the count name instead of accepting an
unplaced field and failing on a later offset query. This holds
through forward and inferred bindings too. The count walk avoids
starting inference on an unfinished array declaration. Both checkers
reject runtime locals and field copies as counts before lowering.
A narrow initializer still checks each intermediate. Rooted checks
now include unused module initializers even in imports, while only
reached routines need body checks. Nested array products now take
their shape from either operand. The comparisons cover invalid
`zeroed` operands, whole-array conversions, comparisons and field
paths in measurements. The declaration probe folds an array field’s
length inside arithmetic too. Batch 92 gate run `52290060304`.

### R37.25 — Generic instances and evidence

Status: complete
Depends on: R37.24

Port deduction, constraints, conformance registration, provider selection,
specialized views and erased dispatch. Close the instance and error-set
worklists together. Include direct calls through type names.

Exit evidence: compare instance keys, selected providers, evidence
tables and failures with Ada. Audit conflicting and missing providers,
recursive deduction and the imported scalar byte reversal.

Done: The [instance comparison](roadmap/inputs/semantics.md#generic-instances-and-evidence)
checks actuals, provider choices, hidden tables, erased slots and
ordered refusals against Ada. A key that needs its own unfinished
error set gets L0340. The imported scalar byte reversal reaches
its provider. Ada missed fallible calls through a type name and
closed a generic caller before its recovery found another instance.
The checker now reports L0329 before lowering and infers the
recovered call’s errors. The comparison caught malformed families,
missing binder constraints, provider conflicts, incorrect inherited
slots and lost diagnostics. Mixed entry calls keep their positional
arguments. Slice loans stop at the parameter. Incomplete tables
supply no direct entry. Diagnostics point to the mismatched provider
parameter or scalar receiver. The comparison distinguishes reports
that name different scalar types at the same site, and counts the
shared pointer error once. Only the semantic probes need a larger
stack. `SR-5020` records Ada’s acceptance of an undeclared family head.
`SR-5021` records differences in tied diagnostics and in expression
checks outside the comparison groups. Batch 92 gate run `52290060304`.

### R37.26 — Flow, origins and escape checks

Status: complete
Depends on: R37.25

Complete definite assignment, failure and cleanup flow, origin tracking,
reference permissions and escape analysis. Preserve the fake host tests.

Exit evidence: compare acceptance, inferred effects, origin sets and
diagnostics across the checker corpus. Audit aliases, returned slices,
held arguments, switch points, recovery and escapes against Ada.

Done: The [flow comparison](roadmap/inputs/semantics.md#flow-origins-and-escape-checks)
checks assignment, cleanup, effects, reference permissions and
escapes against Ada in 657 groups at both widths. The Landin checker
joins labelled breaks, follows nested control and recovery arms,
and tracks each destructured result and lent literal. A final
control can leave an assigned result intact when no arm supplies
a value. An empty arm points to the gap between its delimiters.
Multiple returns violate a single `noreturn` contract. Generic
calls preserve it through recovery. A diverging call can end an
arm, including a concept call, but cannot supply an operand.
Wrong argument counts still allow an unhandled failure report.
Copies and joins of multiple results keep each field’s possible
origins separate. Flat patterns check even unused fields.
Multiple results cannot supply an inferred array element type.
A computed index cannot establish a whole array. Named results
keep their write permission through views. A failed instance
leaves no body to check.
`SR-5021` records further diagnostic differences outside these groups.
`SR-5090` records reader limits and differences on nested patterns
and destructuring a struct construction.
`SR-5091` records Ada accepting a read after a nested element was sunk.
Batch 92 gate run `52290060304`.

### R37.27 — IR construction and scalar lowering

Status: complete
Depends on: R37.26

Build the IR tables and lower scalar expressions, places, calls and
branches. Sort emitted items and symbols by stable definition identity.
Measure further lowering boundaries before extending this subset.

Exit evidence: compare the IR and behaviour of scalar programs with Ada
on both target widths. Audit evaluation order, traps, branches, source
attribution and deterministic output under changes in table capacity.

Done: The [scalar comparison](roadmap/inputs/semantics.md#ir-construction-and-scalar-lowering)
checks the Landin IR against Ada in 62 groups at both widths. Item
symbols follow definition order. Calls evaluate arguments in written
order, then pass them in formal order. The comparison checks source
spans, branch destinations and retry after storage exhaustion. It
reads images only for emitted data and covers omitted and explicit
zero initializers. The evaluator and Ada builds agree on 90 executions
including 19 traps. Wide integer pairs use array slots and remain
with aggregate lowering. Batch 93 gate run `52350616175`.

### R37.28 — Complete lowering

Status: complete
Depends on: R37.27

Lower aggregates, references, instances, evidence, erased calls, errors,
cleanup, foreign interfaces, target operations and all remaining forms.
Keep layout target-specific and definition order stable.

Exit evidence: compare lowered programs and diagnostic sites against
Ada across target widths. Audit overlapping places, recovery and cleanup
edges, indirect calls and target-specific layouts.

Done: The [two-width comparison](roadmap/inputs/semantics.md#lowering-across-target-widths)
matches Ada on 602 units and 34 refusals across 318 groups. The
audit fixed snapshots of overlapping places, computed callees,
recovery and cleanup edges, instance order, packed widths, slice
layout and a temporary allocation for a repeated zero. Wide integers
use pairs of limbs, including for comparisons and flag updates
on distinct types. The audit also fixed indirect flag stores and
module conversions. The wider runtime survey agrees on 608 of 653
Ada replies at 64 bits and 606 of 651 at 32 bits. All pairs of
lowered projections in that survey agree. `SR-5111` records 45 earlier
differences per width. The four named `SR-5090` cases reach their
diagnostics. `SR-5110` records Ada's failure on a diverging collection
operand. Batch 93 gate run `52350616175`.

### R37.29 — IR verification and semantic parity

Status: complete
Depends on: R37.28

Port the verifier. Exercise the entire semantic path from the source
snapshot to the verified program, including the independent fake host
and malformed IR tests. Retain the Ada comparison path. Take `SR-5020`
in the resolution audit so an undeclared conformance family head
cannot pass silently. Take `SR-5021` in the typing audit for tied
diagnostics and the aggregate and slice cases. Take `SR-5090` in the
origin and escape audit for unsupported inputs, nested patterns
and the sources of destructuring bindings.
Take `SR-5091` in the sink-path comparison for nested array elements.
Take `SR-5110` in the lowering audit so both readers handle a
diverging collection operand before requesting its storage.
Take `SR-5111` in the semantic parity audit. Repeat the runtime
survey and account for every missing or different response.

Exit evidence: compare accepted and rejected programs, diagnostics and
verified IR behaviour across target widths. Rejected IR stays rejected.
Repeat the adversarial audits of resolution, typing, origin and escape
checks and lowering against Ada. Account for every difference before
backend work starts.

Done: The [Landin verifier and two-width audits](roadmap/inputs/semantics.md#verification-and-semantic-parity)
check ordinary and exact-fit units and reject 35 corruptions per
width. Both readers agree on all 654 and 652 runtime replies and
1,702 of 1,712 substitutions. The other ten have no Ada reply.
The audit fixed missing family and aggregate diagnostics, tied
report order, named results, nested patterns and sink paths,
diverging traversals, distinct conversions, target checks and
the lost limbs of wide variant payloads. A refused slice sink no
longer marks its enclosing record dead. Reads and restoring writes
respect loop back edges even before the first report. Refusing
a write leaves the consumed place unavailable. The reader now
distinguishes exhausted tables from unsupported lowering. Batch 93
gate run `52350616175`.

### R37.30 — Native backends, tools and test infrastructure

Status: complete
Depends on: R37.29

Start the backend port at control flow, loop depth and slot liveness.
Take `SR-4645`, an ESP in ROM download mode that the SRAM helper tries
to run. Make the independent fixture suite runnable against either
driver. Split the remaining port at measured comparison boundaries.

Exit evidence: compare graph edges, loop depths and intervals against
Ada on both widths. Exercise the work limit and exhausted storage.
Demonstrate a failing fixture comparison and return to Ada. Check the
ESP refusal before loading and exclude stale trap counts on timeout.

Done: The [backend comparison](roadmap/inputs/backends.md) matched Ada
on 604 units and 34 refusals. The translator now handles indexed field
writes and Boolean fields in record arrays. A private launcher isolates
fixture outputs from the chosen compiler's installation. It caught an
injected failure and passed again with Ada. The ESP helper checks the
halted PC and trap base before cleanup and reads trap counts only at
the expected stop, settling `SR-4645`. As Q-1688 decided, R37.31
through R37.39 carry the remaining comparisons. Ada remains in use.
Gate run 52370476088 and boards run 52464328007 passed.

### R37.31 — Optimization and pass decisions

Status: complete
Depends on: R37.30

Port block layout as the first independently comparable rewrite.
Verify the unit before and after the pass. Report decisions by symbol
and block on request. Split the remaining work at the
[measured pass boundaries](roadmap/inputs/backends.md#block-layout).

Exit evidence: compare the laid-out IR, origins and behaviour with Ada
at every objective on both widths. Check reporting on and off, ordering,
forwarding cycles, multiple exits, preheader placement and short storage.

Done: The [layout comparison](roadmap/inputs/backends.md#block-layout)
matched Ada on 698 units and 34 refusals. All 219 returns and 63 traps
agreed with machine code. Synthetic graphs exercised hosted preheader
placement. The translator now accepts conditional breaks and the private
probe has room for both the graph and the decisions. R37.310 through
R37.318 carry the remaining passes and their combined evidence before
emission. Ada still runs the production pipeline.
Gate run 52495153388 passed.

### R37.310 — Distinct scalar transport and general rewriting

Status: complete
Depends on: R37.31

Port general IR compaction and insertion, then the pipeline's first
pass. Rewrite signatures, arguments, results and homes together. Extend
the verifier to the resulting IR. Keep it at each pass boundary through
R37.318. Carry opt-in decisions and bailouts through each pass.

Exit evidence: compare verified units, calling conventions and behaviour
against Ada at every objective. Exercise address escapes, foreign and
erased signatures, fallible results and short scratch space.

Done: The [transport comparison](roadmap/inputs/backends.md#distinct-scalar-transport)
matched Ada on 616 verified units and 34 refusals across both widths.
All 12 evaluated returns agreed with machine code. Generic callbacks
now use their caller's substitutions and source aliases keep their
homes. The verifier checks the new parameter and result slots. Insertion
and compaction controls cover unreachable assembly, invalid operands
and short scratch. Production compilation still uses Ada.
Gate run 52495153388 passed.

### R37.311 — Specialization and its analyses

Status: complete
Depends on: R37.310

Port dominance, effects, target shape measurement, specialization policy
and the specialization rewrite.

Exit evidence: compare trees, effects, target extents, decisions and
verified IR against Ada. Exercise recursive calls, evidence, each
specialization mode and exhausted budgets on both widths.

Done: The [specialization comparison](roadmap/inputs/backends.md#specialization)
matched Ada on 824 verified units and 34 refusals across both widths.
It checks dominance, all 81 opcode effects and weights, target extents
and 630 decisions. Controls cover recursive evidence, all nine policy
combinations, score caps and short scratch. The verifier counts a
retired result address when the last table leaves a signature after
scalar transport. The larger IR exhausted the interval reader's stack,
so it now uses the layout reader's allowance.
Production compilation still uses Ada.
Gate run 52495153388 passed.

### R37.312 — Inlining

Status: complete
Depends on: R37.311

Port call selection, cloning, argument and result transport and inline
site provenance.

Exit evidence: compare retained and inlined calls, reasons, growth
limits, verified IR, traps and inline origins against Ada across profiles.

Done: The [inlining comparison](roadmap/inputs/backends.md#inlining)
matched Ada on 889 verified units and 37 refusals. It checks 6,074
decisions, growth limits, the trapping addition and 5,575 inline sites.
Anonymous result bundles stay calls. Copies respect `escaping into`.
The checker tracks when a recovery binding acquires its type, including
when a generic call delays error propagation. Lowering uses the same
order to number specializations. The comparison checks which recovery
supplies a shared instance's atom set and which caller slots it can read.
Tests check provider order for `any` arguments in ordinary and generic
initializers and the choice of evidence table when a conformance goes
unused. They cover aliases and generic calls with and without atom sets.
Copied generic slots now use their original instance. Scalar forwarding
distinguishes sealed failure codes and reloads fresh assembly outputs.
The comparison reserves space for the expanded cleanup stress case.
SR-5170 records earlier lowering differences and the Ada compiler
failure on a recovery in a traversal bound (merged SR-5171).
Production compilation still uses Ada.
Gate run 52495153388 passed.

### R37.313 — Vector slots and scalar replacement

Status: complete
Depends on: R37.312

Port whole vector operations on slots and scalar replacement of small
aggregates, including the debugger's pieces and homes.

Exit evidence: compare verified IR and decisions on both widths with Ada.
Vary lane indices, partial, escaping and aliased writes, parameter and
result slots, optimization and debug settings.

Done: The [slot comparison](roadmap/inputs/backends.md#vector-slots-and-scalar-replacement)
matched Ada on 904 verified units and 34 refusals across both widths.
It checks lane numbers, observable stores, guarded inout updates and
debugger homes after inlining. The inout cache skips byte-packed fields to
preserve unaligned accesses. The verifier now accepts a parent table
read from the second piece of an `any` pair and rejects a stray piece
after a gap.
Gate run 52495153388 passed.

### R37.314 — Simplification and proofs

Status: complete
Depends on: R37.313

Port bit casts and identities. Preserve checked operations, observable
effects and origins. Split the simplifier at the
[measured boundaries](roadmap/inputs/backends.md#bit-casts-and-identities).

Exit evidence: compare verified IR, decisions and behaviour against Ada
across profiles, including trap sites and the address proof budget.

Done: The [two final passes](roadmap/inputs/backends.md#bit-casts-and-identities)
matched Ada on 780 verified units and 34 refusals. The reader
keeps narrower address checks and stops after four word conversions.
A rotation count shared by both inputs survives the rewrite. The
translator now initializes arrays of insertions containing whole
instructions. R37.3140 and R37.3141 carry the earlier rewrites and
proofs before conditional selection. Production compilation still uses Ada.
Gate run 52495153388 passed.

### R37.3140 — Local simplification and value numbering

Status: complete
Depends on: R37.314

Port the simplifier through its local rewrites and store decisions.
Include constant and initializer evaluation, checked arithmetic, forwarding,
value numbering, branch folding, rotations and high products. Keep the
inputs the proof walk and final demand need, including retained homes.

Exit evidence: compare the local decisions and their operands and origins
against Ada across profiles and widths. Check joins, dead branches,
overwritten stores, intervening effects, retained locals and trap sites.
Verify the unit after compaction and exercise short storage.

Done: The [local comparison](roadmap/inputs/backends.md#local-simplification-and-value-numbering)
matched Ada on 986 verified units and 34 refusals. The pass pins
call failure slots and records literal stores before propagation so
one replacement cannot seed another. Inlined copies keep the value
class of a folded module constant. The verifier follows forwarded
function values and parent tables. R37.3141 takes the proof and
demand inputs before compaction.
Gate run 52495153388 passed.

### R37.3141 — Check proofs and demand

Status: complete
Depends on: R37.3140

Port the dominator walk, range and induction proofs and final demand.
Connect scalar replacement, local rewrites, proofs, compaction, the
indexed-read revisit, bit casts and identities in Ada's order.

Exit evidence: compare the complete simplifier's verified IR, decisions
and behaviour against Ada across profiles and widths. Include trap sites,
joins, dead code, retained locals, observable effects, inline origins
and exhausted proof budgets. Check that a waived check proves nothing.

Done: The [simplifier comparison](roadmap/inputs/backends.md#check-proofs-and-demand)
matched Ada on 1,226 requests across five profiles and two widths.
A folded constant keeps its truth flag when an indexed read triggers
another pass. Slice bounds use the element size of the generic
instance, including after inlining. A waived check supplies no proof,
and a loop that exhausts the search for a second counter keeps its
increment check.
Gate run 52495153388 passed.

### R37.315 — Conditional selection and loop invariants

Status: complete
Depends on: R37.3141

Port if-conversion and hoisting, including the creation of preheaders.

Exit evidence: compare decisions, effects, origins and verified IR against
Ada. Exercise speculative traps, nested loops, conflicting memory effects
and layout of preheaders across calls.

Done: The [selection and hoisting comparison](roadmap/inputs/backends.md#conditional-selection-and-loop-invariants)
matched Ada on 338 requests through layout. A checked increment selects
its addend before it can trap. Fresh slots for inlined invariants retain
the inline site without claiming a slot in the callee. The probes check
nested loops, conflicting writes and a preheader that moves across a call.
Gate run 52495153388 passed.

### R37.316 — Loop and step vectorization

Status: complete
Depends on: R37.315

Port both vector rewrites and their target feature checks.

Exit evidence: compare verified IR, decisions and behaviour against Ada
on supported and unsupported levels, including tails, overlap, alignment,
traps and exhausted budgets.

Done: The [vector comparison](roadmap/inputs/backends.md#loop-and-step-vectorization)
matched Ada on 380 requests. Both passes keep the scalar loop for
tails. Packed loads retain the address slot of the first scalar lane,
and inlined generic slices resolve their element type in the original
instance. Whole-array transfers through address slots must agree with
the array length. The interpreter compared 693 runs of rewritten IR
with the scalar originals, checking overlap, exact byte addresses and
traps after partial writes.
Gate run 52495153388 passed.

### R37.317 — Aggregate origins and in-place reads

Status: complete
Depends on: R37.316

Port whole-program origins and the in-place parameter rewrite.

Exit evidence: compare alias and retention facts, homes, decisions and
verified behaviour against Ada for recursive, direct, indirect and
foreign calls, overlapping arguments and writes before the last read.

Done: The [aggregate comparison](roadmap/inputs/backends.md#aggregate-origins-and-in-place-reads)
matched Ada on 201 requests. The Landin optimizer follows retained
addresses and private frame slots through recursive calls. It keeps
a copy when a write may reach the argument before the last read.
Inlined bindings follow the incoming address, and each rewritten
parameter has a home for a zero argument. The interpreter compared
110 pairs of executions, including calls with overlapping arguments.
Gate run 52495153388 passed.

### R37.318 — Optimization pipeline and pass reports

Status: complete
Depends on: R37.317

Run all passes in Ada's order through block layout. Complete any remaining
analyses and rewrites. Keep verification at pass boundaries. Expose
opt-in pass and bailout reporting through `--notes` or build reports.
Name each routine and site, decision, reason, metric and limit by symbol.

Exit evidence: compare optimized IR and behaviour against Ada across
profiles, including traps, origins, inlining, specialization, vectors
and exhausted budgets. Compare decisions, deterministic symbol order
and output with reporting on and off. Carry the performance baselines.

Done: The [Landin pipeline](roadmap/inputs/backends.md#optimization-pipeline-and-pass-reports)
verifies all eleven passes through layout. It now substitutes stable
local copies after rehoming, checks cloned slots and selected failure
arms, and keeps debugger-visible scalar stores. Across six profiles
on two targets, the readers matched Ada on 276 comparisons. Opt-in
notes name decisions and exhausted budgets without changing the IR.
Gate run 52495153388 passed.

### R37.32 — Hosted x86-64 and arm64 emission

Status: complete
Depends on: R37.318

Port the C ABI planners shared by routine entry, calls and results
on hosted x86-64 and arm64. Split the remaining work at the
[measured emitter boundaries](roadmap/inputs/backends.md#hosted-c-abi-plans)
under Q-1688 and Q-1753. Keep both emitters, SR-3050's allocation
reports and all integrated comparisons before R37.33.

Exit evidence: compare classifications, registers, stack offsets,
caller copies and hidden results with Ada on every supported hosted
x86-64 and arm64 system. Exercise direct and indirect calls, variadic
promotions, bank exhaustion, short storage and different hash orders.

Done: The [hosted C ABI comparison](roadmap/inputs/backends.md#hosted-c-abi-plans)
matched Ada on 1,344 entries and 1,722 calls under two hash layouts.
The checker and lowering now preserve variadic tails, settling
`r440-c-signatures` in SR-5170. The translator accepts the result
slot in a slice bound and the reader has room for the aggregate
fixture. R37.320 through R37.327 carry placement, both emitters,
debug data and the integrated evidence. Ada still emits every program.
Gate run 52514758095 passed.

### R37.320 — Hosted placement analysis

Status: complete
Depends on: R37.32

Port shared placement analysis over verified, optimized IR. Preserve
layout order separately from value identities.

Exit evidence: compare slot eligibility, uses, weights and intervals,
value definitions and last uses, call crossings, address requirements
and loop heads with Ada. Include debug homes, inline aliases, C calls,
assembly and exhausted scratch space.

Done: The [placement comparison](roadmap/inputs/backends.md#hosted-placement-analysis)
matched Ada on 328 routine instances for Linux x86-64 and arm64.
Of 6,158 values, 2,346 had a layout position different from their
identity. The readers checked all eight policy combinations, including
an inlined alias carried by an address, and retried with exact scratch
space after refusals. Scalar transport now copies source bindings with their counts,
so traversal aliases survive verification in a fresh table.
Gate run 52514758095 passed.

### R37.321 — Hosted x86-64 allocation and frames

Status: complete
Depends on: R37.320

Port x86-64 allocation and frame layout. Take the x86-64 part of
SR-3050's opt-in allocation report. Give each slot and value its
location, live interval and the rule that selected the location.

Exit evidence: compare placements, saved registers, frame offsets and
sizes against Ada across processor levels, systems and profiles.
Exercise spills, pinned aliases, competing intervals and call crossings.
Check that requesting the report leaves placement unchanged.

Done: The [allocation comparison](roadmap/inputs/backends.md#hosted-x86-64-allocation-and-frames)
matched Ada on 276 routines across three systems, five processor
levels and four profiles. The opt-in x86-64 report requested by
SR-3050 explains each of 2,520 slots and 8,963 values, including
pinned aliases, competing intervals and spills across calls. Asking
for the report left every plan byte unchanged.
Gate run 52514758095 passed.

### R37.322 — Hosted arm64 allocation and frames

Status: complete
Depends on: R37.321

Port arm64 allocation and frame layout. Complete SR-3050's hosted
allocation reports and describe them in the debugging guide. Include
the location, live interval and deciding rule for each slot and value.

Exit evidence: compare with Ada across processor levels, systems and
profiles. Exercise spills, saved registers, addressability limits,
call crossings and vector pressure. Check both reports in symbol
order with different hash orders, with placement unchanged.

Done: The [arm64 comparison](roadmap/inputs/backends.md#hosted-arm64-allocation-and-frames)
matched Ada on 275 routines and two frame refusals. It caught the
private reader treating arm64 assembly operands as x86-64 registers
and counting unoptimized vector cells as scalar homes. Both hosted
reports now explain every slot and value in symbol order, with
identical plans under different name hashes. The debugging guide
completes SR-3050's allocation request. Its other requests remain open.
Gate run 52514758095 passed.

### R37.323 — Hosted symbols, static data and relocations

Status: complete
Depends on: R37.322

Port symbol allocation, section selection and static images for both
emitters. Include external names, imports, repeated and nested images,
relocatable references and zero storage.

Exit evidence: compare assembly, section contents, symbol tables and
relocations with Ada for ELF, Mach-O and COFF. Vary hash order while
holding declaration and instruction order fixed.

Done: The [hosted writers](roadmap/inputs/backends.md#hosted-symbols-static-data-and-relocations)
matched Ada's static assembly and objects on seven targets, including
imports, evidence tables and nested relocations. The comparison caught
lost text view addresses and lengths, declaration numbers in place of
atom codes and incorrect COFF evidence flags. Forcing all spellings
onto one hash chain left the symbols and assembly unchanged.
Gate run 52549891167 passed.

### R37.324 — Hosted x86-64 routine emission

Status: complete
Depends on: R37.323

Port x86-64 routine entry, return, calls, instruction selection and
assembly output. Connect the ABI and frame plans. Include vector and
machine operations, inline assembly, traps and runtime support.

Exit evidence: compare assembly and relocations with Ada across
processor levels and systems. Run C peers, direct and indirect calls,
variadic and aggregate transport, spills, traps and vector workloads.

Done: The [x86-64 writer](roadmap/inputs/backends.md#hosted-x86-64-routine-emission)
matched Ada on 195 unoptimized units for Linux, FreeBSD and Windows.
The 53 Linux runs included nine C peers and exposed missing limit
checks on prepared stacks. The comparison also caught lost packed
array offsets, unmeasured generic and inferred layouts and a saved
error checked against the caller's wider set. The trial translator
now handles nested calls with byte literals.
Gate run 52549891167 passed.

### R37.325 — Hosted arm64 routine emission

Status: complete
Depends on: R37.324

Port arm64 routine entry, return, calls, instruction selection and
assembly output. Connect the ABI and frame plans. Include vector and
machine operations, inline assembly, traps and runtime support.

Exit evidence: compare assembly and relocations with Ada across
processor levels and systems. Run C peers, direct and indirect calls,
variadic and aggregate transport, spills, traps and vector workloads.

Done: The [arm64 writer](roadmap/inputs/backends.md#hosted-arm64-routine-emission)
matched Ada on 244 unoptimized units for Linux, FreeBSD, Darwin and
Windows. The 57 Linux runs included nine C peers. The variadic test
now uses an AAPCS64 peer because the x86-64 peer reads `%al`. Branches
across inline assembly use the long form. A cleanup case exceeded
the reader's 2 MiB assembly buffer, now 4 MiB.
Gate run 52549891167 passed.

### R37.326 — Hosted debug locations and unwind records

Status: complete
Depends on: R37.325

Port shared debug locations, line tables, DWARF, CodeView and unwind
emission. Connect both emitters and account for saved registers,
inlined scopes and changes of location.

Exit evidence: compare unwind and debug data against Ada across hosted
formats and profiles. Run debugger sessions through calls, traps,
spills and optimized locations on both architectures.

Done: The [debug comparison](roadmap/inputs/backends.md#hosted-debug-locations-and-unwind-records)
matched Ada on 245 units and ran ten Linux GDB sessions. Size and
speed hold the machine instructions fixed. A result-free x86-64
return takes its line row after the frame directives. Equal atom
sets declared separately keep distinct DWARF types. Arrays with
separate record layouts retain their own descriptors in both formats.
Gate run 52549891167 passed.

### R37.327 — Integrated hosted emission

Status: complete
Depends on: R37.326

Complete both hosted emitters and their shared support. Run them
from the verified Landin pipeline. Keep Ada in production.

Exit evidence: compare assembly, relocations, unwind and debug data,
ABI peers and execution across all supported systems and processor
levels. Exercise placement reports and spills. Vary hash order
independently of instruction order. Compare size, stack and timing
baselines against Ada with reports off and on.

Done: The [hosted writers](roadmap/inputs/backends.md#integrated-hosted-emission)
now place their own instructions, traps and debug rows at size and
speed. The comparison covers real spills and evictions, saved registers
and all 25 system and processor pairs. Inlined arrays retain their
instance layout and saved errors retain the callee's set. The verifier
accepts indirect pair reads and empty recovery arms. Indirect results
have debug locations and COFF constants use the target section names.
Ada remains in production.
Gate run 52549891167 passed.

### R37.33 — RISC-V and Cortex-M emission

Status: complete
Depends on: R37.327

Port the C entry, call and result planners for Linux RV64,
RV32 and Cortex-M. Split the remaining emission and firmware
comparisons at the [backend boundaries](roadmap/inputs/backends.md#risc-v-and-cortex-m-c-abi-plans)
under Q-1798. Keep Ada in production.

Exit evidence: compare verified signatures and direct and indirect
calls with Ada under LP64D, ilp32 and both AAPCS32 variants. Cover
aggregate splits, hidden results, register exhaustion, variadic
calls and refusals, different hash orders and short storage.

Done: The [C plans](roadmap/inputs/backends.md#risc-v-and-cortex-m-c-abi-plans)
matched Ada on 693 entries and 873 calls, including 116 split
arguments. The checker now accepts variadic calls on RV64 and
refuses them on RV32 and Cortex-M. The translator preserves nested
carrier records through field updates. R37.330 through R37.336
carry native transport, emission, firmware and execution evidence.
Gate run 52586168300 passed.

### R37.330 — RISC-V native transport and frames

Status: complete
Depends on: R37.33

Port Landin routine entry, calls, results and frame layout at both
word widths. Preserve placement, callee saves and the frame chain.

Exit evidence: compare register and stack assignments, spills,
outgoing areas and stack limits with Ada at every RV64 and RV32
processor level. Include error results, aliases and large frames.

Done: The [native plans](roadmap/inputs/backends.md#risc-v-native-transport-and-frames)
matched Ada on 498 frames at all nine processor levels, including
register pairs, spills, saves and both sides of the stack limits.
The private checker now admits square root and fused multiply-add
on RV64. R37.331 replaces the selector observations supplied by Ada.
Gate run 52586168300 passed.

### R37.331 — RISC-V selection and compaction

Status: complete
Depends on: R37.330

Port instruction selection, routine and static data emission and
compaction for RV64 and RV32. Preserve the processor level and the
target's assembly constraints.

Exit evidence: compare assembly, relocations, symbols, trap sites
and object bytes with Ada at each level and optimization objective.
Exercise long branches, literal data and inline assembly.

Done: The [RISC-V selector and compactor](roadmap/inputs/backends.md#risc-v-selection-and-compaction)
matched Ada on 668 object pairs across nine levels and three
objectives. The reader now derives its own register effects, keeps
the selected level through checking and retains the zero addition
after a call at both aggregate thresholds. Review probes caught
errors in rotate width, assembly names, data symbols and the
alignment of 128-bit slots.
Gate run 52586168300 passed.

### R37.332 — Linux RV64 integration and debugging

Status: complete
Depends on: R37.331

Emit complete hosted RV64 programs from verified Landin IR. Include
source locations, unwind information, startup and trap handling.

Exit evidence: compare linked images, maps, debug information, size
and stack reports with Ada. Run the RV64 emulator workloads, C ABI
peers and GDB across processor levels and profiles.

Done: The [Linux RV64 comparison](roadmap/inputs/backends.md#linux-rv64-programs)
matched Ada on 584 linked images and 2,384 routine frames across
six processor levels and four profiles. QEMU ran the programs and
GDB passed 48 sessions. The reader now preserves arguments across
startup hooks, gives each slice check its own trap site, expands
long copy branches and dispatches to a selected panic handler.
Explicit bounds and record types keep both translations working.
Gate run 52586168300 passed.

### R37.333 — Cortex-M native transport and frames

Status: complete
Depends on: R37.332

Port native calls, results, placement and frame layout for Cortex-M,
including the description's choice of float unit.

Exit evidence: compare register and stack assignments, alignment,
spills, saved registers and frame limits with Ada for base and VFP
calls. Include split arguments, errors, interrupts and large frames.

Done: The [Cortex-M planner](roadmap/inputs/backends.md#cortex-m-native-transport-and-frames)
matched Ada on 576 frames and 272 calls across four processor
levels, including M7 with and without VFP. Spill homes retain
the widest occupant. A packed store can push two pairs even
without a call. The fifth word of a call needs eight bytes of
stack space at the address limit. Ada supplies register writes,
low register use and call presence until the Landin selector
takes over.

### R37.334 — Cortex-M instruction selection

Status: complete
Depends on: R37.333

Port Thumb and Thumb-2 routine and static data emission. Preserve
each core's instruction set, float operations and runtime helpers.

Exit evidence: compare assembly, relocations, symbols, traps and
object bytes with Ada across levels and profiles. Exercise literal
pools, branch ranges, soft float, VFP and inline assembly.

Done: The [Thumb and Thumb-2 selector](roadmap/inputs/backends.md#cortex-m-instruction-selection)
derives register writes from its own emission. Four readers matched
Ada on 1,149 object pairs and 15 address refusals across five
profiles and three objectives, including 1,895 relocations and
795 trap sites. The comparison caught a redundant move from r10,
repeated validation of a packed atom and missing sizes on shared
evidence symbols. Review found a self-move after a load. The
selector now drops it and preserves naked assembly verbatim.
The probes cover literal pools, long branches, software helpers,
VFP and all permitted atomic load and store orderings.

### R37.335 — RV32 and Cortex-M firmware startup and placement

Status: complete
Depends on: R37.334

Port shared firmware emission and both targets' startup, vectors,
interrupts, memory regions and linker scripts. Preserve the supported
device descriptions, boot stages and SRAM placement.

Exit evidence: compare linked images, maps, symbols, stack and size
limits with Ada for each affected description in boot and SRAM modes.
Exercise region overflow, custom scripts and image refusals.

Done: The [firmware writer](roadmap/inputs/backends.md#firmware-startup-and-placement)
matched Ada across 18 descriptions in boot and SRAM modes. With
controls, four readers agreed on 51 linked pairs and 16 refusals.
Thumb now saves and restores the interrupted stack limit. A custom
script exposed a skipped Hazard3 ROM check in Ada. Both RP2350
cores now check the image type and window. The translator handles
assignments inside strings and repeated records with slice fields.

### R37.336 — RV32 and Cortex-M debugging and execution

Status: complete
Depends on: R37.335

Complete firmware debug and unwind emission and run both targets
from the verified Landin pipeline. Retain all supported processor
levels and descriptions. Keep Ada in production.

Exit evidence: compare ABI peers, traps, linked images, maps, size
and stack limits with Ada. Run RV32 and Cortex-M emulator workloads,
GDB and all affected boards in boot and SRAM modes. Check interrupt
entry, source locations and debug transparency.

Done: Four readers matched Ada on 132 [linked firmware pairs](roadmap/inputs/backends.md#firmware-debugging-and-execution).
The 96 QEMU and GDB sessions checked C callbacks, interrupts, source
locations, stack switches and traps in boot and SRAM layouts. Thumb
loads stayed identical with lines. RV32 can retain extra memory
operations. The guide now explains how a discarded constant can
read as the initial stack pointer (`SR-4436`). Ada remains in
production. Physical board evidence belongs to the batch.

### R37.34 — Xtensa and ESP images

Status: complete
Depends on: R37.336

Port Xtensa emission and ESP image construction. Preserve application
images, startup, interrupt handlers, warm loading and debug information.

Exit evidence: compare Xtensa assembly, image bytes, symbols, stack and
size limits with Ada. Run both Xtensa emulator lanes and compare boot,
warm and timing behaviour on the ESP boards, including ROM refusal.

Done: Landin matched Ada on 40 [Xtensa links](roadmap/inputs/backends.md#xtensa-and-esp-images)
and eight ESP boot images. Both emulator lanes passed. We fixed
unsupported frame directives, missing instruction SRAM in the RAM
check, unsigned immediate spelling and relative helper paths. The
boot diagnostic and D681 now name both ESP families (SR-4246).
Ada remains in production. The batch checks physical boot, warm
entry, timing and ROM refusal.

### R37.35 — WebAssembly emission and execution

Status: complete
Depends on: R37.34

Port WebAssembly emission and the freestanding, WASI and browser host
contracts. Keep section, import, export and symbol order deterministic.

Exit evidence: compare modules, validation, execution, traps and ABI
against Ada in the existing engines, including browser Worker tests.

Done: The [WebAssembly writer](roadmap/inputs/backends.md#webassembly-modules)
matched Ada across 45 bootstrap samples. Seven fixtures exposed a
callback result misclassified as an aggregate. With that fixed, the
engine comparisons passed on 1,332 freestanding fixtures, 23 boundary
cases, 1,461 WASI cases and 18 browser cases including nested Workers.
Ada remains in production.

### R37.36 — Toolchain selection, assembly and link plans

Status: complete
Depends on: R37.35

Port driver selection, assembly and link arguments and child settings
to Landin. Split host effects, reports and the integrated driver at
the [measured boundaries](roadmap/inputs/backends.md#toolchain-plans)
under Q-1878. Keep every comparison before R37.37.

Exit evidence: compare candidates, installation advice and argument
order across targets and levels. Replay system and cross links,
including both Windows command lines, and compare the products.

Done: All four Landin builds matched Ada on 244 requests. Fifteen
paired links matched on Linux, Windows and firmware targets. Both
Windows paths used LLD. The missing ESP32-S3 driver diagnostic now
recommends its own GCC. The board trigger and cached profile text
in SR-4246 is corrected. R37.360 through R37.364 carry the native
adapters, publication, reports and independent driver comparisons.
Gate 52702914325 passed. Ada remains in production.

### R37.360 — Host files, identities and snapshots

Status: complete
Depends on: R37.36

Port the filesystem, overlay and environment interfaces. Keep host
effects behind testable seams. Connect source loading to the Landin
snapshot table and retain file identities through updates.

Exit evidence: compare directory order, aliases, overlapping paths,
links, reads, replacements, locks and cancellation against Ada on
fake and native hosts. Inject failures and verify diagnostics and
cleanup, including a file changed between observation and update.

Done: The [file and overlay comparison](roadmap/inputs/backends.md#host-files-and-snapshots)
matched Ada on fake and native Linux hosts at all three optimization
settings. Both adapters refused stale updates after a change of bytes
or identity. Ada now checks the overlay write switch before renaming
a file. The Landin adapter handles exact-fit temporary names and
distinguishes invalid source and destination names on moves. SR-5170
records a separate lowering failure for an unused atom provider.
Gate 52702914325 passed. Ada remains in production.

### R37.361 — Child processes, streams and cancellation

Status: complete
Depends on: R37.360

Port tool lookup, the process runner, channels and resource sampling.
Use the compared candidate lists and environment settings. Preserve
the distinction between a missing tool and one that ran and failed.

Exit evidence: compare child environments, working directories,
captured and attached streams, status, signals, timeouts, cancellation
and cleanup with Ada under injected failures and on native hosts.

Done: All 41 [child and stream cases](roadmap/inputs/backends.md#child-processes-and-streams)
matched Ada on Linux at all three optimization settings. The Landin
runner distinguishes lookup and launch failures from a child's exit
and releases captures and process groups on cancellation. Startup
had changed how a child handled SIGPIPE. The adapter now respects
the inherited SIGPIPE and SIGCHLD dispositions. The startup and C
lookup bindings passed on Linux and Darwin. Gate 52702914325 passed.
Ada remains in production.

### R37.362 — Assembly, linking and file publication

Status: complete
Depends on: R37.361

Run the assembly and link plans through the Landin adapters. Port
response files, library searches, assembly diagnostics, debug bundles,
firmware post-link checks and publication. Protect inputs and roll
back partial output sets.

Exit evidence: compare system and cross linkers against Ada, including
native Windows MinGW and Microsoft links and Darwin debug packaging.
Compare diagnostics, file publication, prior outputs and cleanup on
native hosts and with failures and cancellation at each output step.

Done: The [link and publication comparisons](roadmap/inputs/backends.md#assembly-linking-and-publication)
matched hosted and firmware products at all three optimization settings.
Native Windows links matched with MinGW and Microsoft tools. Darwin
debug bundles passed verification and rollback. Repeated includes now
reuse the first scan, and cleanup covers a failed MinGW link's extra
`.exe`. The shared plan reader works in both trial translations.
Gate 52727436335 passed. Ada remains in production.

### R37.363 — Build reports and source maps

Status: complete
Depends on: R37.362

Port build, stage and stack reports, source digests and maps, including
the target-specific identity records and firmware measurements.

Exit evidence: compare report contents, ordering, build identities
and source coordinates with Ada across targets. Include partial and
failed builds, input aliases and failed report publication.

Done: The [report comparisons](roadmap/inputs/backends.md#build-reports-and-source-maps)
matched Ada on build decisions, source coordinates, identities, stage
timings, stack depths and firmware measurements. A short identity
write leaves the original assembly length intact for retry. Boot
measurements check each symbol field they read. Failed builds can
publish stage reports while input aliases and failed installations
preserve prior outputs. Gate 52727436335 passed. Ada remains in production.

### R37.364 — Independent compiler driver

Status: complete
Depends on: R37.363

Port the core driver and connect the separate Landin stages in their
own executable, from arguments, configuration and source loading to
execution and reporting. Keep all host effects injectable.

Exit evidence: run the independent fixtures against both drivers.
Compare diagnostics, output streams, status, cancellation, child
environments, file publication and cleanup under injected failures
and on native hosts. Retain the paired inputs and products.

Done: The [independent driver](roadmap/inputs/backends.md#independent-compiler-driver)
matched 71 pairs on two Linux x86-64 hosts, including library imports,
warnings, cancellation and reports from the IR. A failed map write
preserves both cursors. Every `compare.py` mode accepts `--native-only`
to run both compiled readers without translating the module listener.
Both drivers passed the 20 selected fixtures after fixes to startup
and register use. The full launcher passed
all four groups with Ada and failed all four with Landin, which
accepted 116 negative fixtures. Under [Q-1908](roadmap/questions/Q-1908.md),
R37.365 through R37.368 must close every difference before R37.37.
Gate 52727436335 passed. Ada remains in production.

### R37.365 — Independent negative checks and diagnostics

Status: complete
Depends on: R37.364

Match Ada's refusals, warnings, source labels, notes and repairs for
both recorded and unrecorded negative fixtures. Start with the 116
false acceptances in the [driver comparison](roadmap/inputs/backends.md#shared-fixtures-with-the-independent-driver).
A refused compilation must leave prior products intact.

Exit evidence: run the negative fixtures through
`scripts/fixture-compiler.sh` against both drivers. Match every pinned
status, code and recorded stream. Check the output directory after
failed compilations, including the stack handler refusals. Retain the
paired results.

Done: Both drivers passed all 10,526 launcher checks on the
[1,612 negative fixtures](roadmap/inputs/backends.md#comparing-all-negative-reports).
The independent driver now refuses the 116 programs it accepted
in error. Reports matched byte for byte, including 758 without
recordings. All eight failed compilations preserved prior products.
The comparison uses one checkout to avoid spurious library shadow
warnings. Both private reader widths now refuse passing a byte-packed
field inout and accept direct reads and writes. Gate 52756922237 passed.

### R37.366 — Independent positive emission and recorded commands

Status: complete
Depends on: R37.365

Close the positive emission differences and the remaining recorded
positive and end-to-end command differences. Include target selection,
static link checks, diagnostics and the products the commands publish.

Exit evidence: run `scripts/fixture-compiler.sh` against both drivers.
Pass positive emission and all recorded expectations, including the
commands for other targets. Keep the negative checks passing and retain
the paired streams, statuses and artifacts.

Done: Each driver passed 12,426 checks on the same
[1,973 fixtures](roadmap/inputs/backends.md#positive-emission-and-recorded-commands).
The independent driver now emits all 296 native positives and matches
65 positive and end-to-end recordings, including target selection,
static link refusals and firmware publication. The `fmt` recording
checks an option refusal. The driver now validates option values and
command applicability. It cannot format source yet. All 1,612 negative
reports still match. All assembly pairs agree on external symbols.
Only `from-c` differs in assembly bytes. Cortex-M checks the full frame
against the stack reservation, including multiple locals. Assembly
for that target still requires a firmware entry. Both private readers
now accept type-only modules and retain the whole discarded `try`
expression in a temporary's span. Gate 52756922237 passed.

### R37.367 — Independent runtime execution

Status: complete
Depends on: R37.366

Close the runtime differences across every fixture profile. Trace
checker traps, unsupported lowering, exhausted workspaces and wrong
code to their producing stages. Use each fixture's roots, program
arguments, input files and link settings.

Exit evidence: run every applicable runtime fixture through
`scripts/fixture-compiler.sh` against both drivers. Match the expected
output, exit or trap in every profile and retain the paired results.
Keep the preceding fixture comparisons passing.

Done: Both drivers passed all [6,972 runtime executions](roadmap/inputs/backends.md#independent-runtime-execution)
on Linux x86-64 and the preceding 1,973 fixture comparisons. The
independent checker now distinguishes copied references from loans
into a record, follows erased calls and checks discarded recoveries
in context. It reports a missing conformance at the written parameter
without trapping. Lowering follows qualified concept parents and
preserves generic array elements after inlining. Larger workspaces
hold the dense kernels and unoptimized benchmark assemblies. The x86
emitter now handles the requested vector levels, fused arithmetic,
panic dispatch and frame clearing. The ABI comparison remains separate.
Gate 52793787166 passed.

### R37.368 — Independent ABI execution and fixture parity

Status: complete
Depends on: R37.367

Close the remaining ABI differences with the fixtures' C peers.
Verify the whole independent comparison together before porting the
remaining commands.

Exit evidence: run `scripts/fixture-compiler.sh DRIVER --all` once
with Ada and once with the independent Landin driver on the same host
and fixture tree. Both must pass all four groups, including runtime
and ABI execution, with no exclusions added to obtain parity. Retain
both logs, the paired products and the compared revisions.

Done: Ada and the independent Landin driver each passed all
[four shared fixture groups](roadmap/inputs/backends.md#independent-abi-execution-and-fixture-parity)
on Linux x86-64. Each run passed 37,617 checks, including 6,972
runtime executions and 246 executions with C peers across 57 ABI
fixtures. No exclusions changed. A deferred `noreturn` call now
ends the return path without a spurious L0343. A misplaced option
no longer hides a later unknown option before the command. Gate
52815664588 passed.

### R37.37 — Project, editor and split commands

Status: complete
Depends on: R37.368

Port the remaining commands in independently reviewable parts under
[Q-1953](roadmap/questions/Q-1953.md). Start with command discovery,
dispatch, packaging and installed library lookup. Keep all command
bodies and their comparisons in R37.370 through R37.379 before R37.38.

Exit evidence: compare CLI contracts, artifacts, session transcripts,
cancellation, debugger sessions and failures with the Ada tools.
Exercise installed and contributed commands. Distinguish testing a
dispatcher with the current tools from testing their replacements.

Done: The [independent dispatcher](roadmap/inputs/backends.md#installed-and-contributed-commands)
matched 117 driver and 84 installed and contributed command pairs.
It fixes four placement errors, validates targets for `--identify`,
rejects empty help operands and forwards explanations with `--full`.
Malformed descriptions now report the reason and byte from `core/json`.
Oversized answers receive a named refusal. Installed lookup recognizes
numeric and strings alone and explains an unscoped platform module.
Both dispatchers produced identical bindings,
SVD and site results and matched four GDB transcripts with the same Ada
split tools. The command bodies remain prerequisites of R37.38.
Ada remains in production. Gate 52815664588 passed.

### R37.370 — Built-in help, information and CLI contracts

Status: complete
Depends on: R37.37

Finish the command catalogue, help and reference, version and targets,
completion and explanations, including installed citations. Compare
remaining shared option handling, warning controls and diagnostic styles
on the independent driver. Keep the four shipped names and discovery
protocol in sync with the build.

Exit evidence: compare CLI contracts with Ada, including machine-readable
output, invalid requests, responses, suggestions, source and toolchain
identity, missing or mismatched installations and completion of
contributed commands. Compare help and version with all four split tools
present, missing and incompatible. Check that version runs no contribution.

Done: The [independent driver](roadmap/inputs/backends.md#built-in-commands-and-diagnostics)
matched Ada on 158 driver and 226 command pairs. Help and version
agree with all four split tools present, missing or incompatible.
Version runs no contribution. The driver now checks misplaced emission
options for `--identify`, handles `--full` and literal operands in
`explain`, and reports a missing Linux startup library on `run`.
Denied warnings prevent publication. The driver and stack reports
now use `core/json` for short escapes and bytewise replacement of
malformed UTF-8. Ada remains in production. Gate 52815664588 passed.

### R37.371 — Source formatting and exact fixes

Status: complete
Depends on: R37.370

Port fmt and fix, including directory selection, layout, exact repairs,
report-only modes and replacement of a group of files.

Exit evidence: compare output bytes, idempotence, diagnostics, status
and filesystem effects with Ada on the format and repair corpora. Test
aliases, malformed sources, cancellation and failed publication. Replace
the independent driver's three explicit formatter refusals with pairs.

Done: The [independent driver](roadmap/inputs/backends.md#source-formatting-and-exact-fixes)
now formats and repairs sources. The three formatter refusals became
pairs with Ada. The editing comparison covers 5,360 sources, 12 layout
examples and 95 repair fixtures, including repeated writes. It caught
lost diagnostics, duplicate inputs through aliases, misidentified
entry points and missing inherited providers. A write failure restores
the file and cancellation stops the group. A late read failure preserves
earlier repairs. Labelled loops keep their own closing names. Both
examples in SR-4960 now match. Ada remains in production. Gate 52828740759 passed.

### R37.372 — Projects and package resolution

Status: complete
Depends on: R37.371

Port init, add, tree, fetch and build, including manifests, mapped roots,
profiles, dependency resolution, locks, vendoring and cache decisions.
Keep host effects injectable.

Exit evidence: compare the project CLI, filesystem trees, reports, built
products and their execution with Ada. Exercise local and remote fixtures,
fresh and cached builds, conflicting versions, cancellation and failed
fetch, lock and publication operations.

Done: The [independent driver](roadmap/inputs/backends.md#projects-and-package-resolution)
runs all five project commands. Fixes cover undeclared mapped imports,
older vendor markers, failed fetches leaving directories, reports and
status. All 89 project pairs, 1,434 review steps and nine executions
matched Ada. The starter differs in bytes. The port fixed two stale
implicit discards, an erased call that crashed lowering and a dependency
crossing vendor/ through a link. Separating path joining restored the
debugger inventories. Sharing UTF-8 checks and separating strict and
lossy JSON quoting fixed four flash overflows. Ada remains in production.
Gate 52895868074 passed.

### R37.373 — Module and project tests

Status: complete
Depends on: R37.372

Port test, including discovery, generated entry points, filters, profiles,
cross runners and private program directories.

Exit evidence: compare listed tests and their order, results, diagnostics,
status, runner arguments and cleanup against Ada for standalone modules
and projects, including no matches, failed tests and cancellation.

Done: The [independent driver](roadmap/inputs/backends.md#module-and-project-tests)
lists and runs standalone and project tests. It keeps generated sources
in memory, excludes virtual paths from native publication checks and
resolves test operands before checking compiler roots. Compilation
reports keep their labels and edits. Unreadable sources no longer
discard other diagnostics or their status. Runner failures follow
compilation reports. The driver uses tested `core/text/paths` operations
and matches Ada's parent selection. All 66 pairs matched Ada, including
profiles, filters, failures, runner arguments and cleanup after
cancellation. Linux Arm64 ran under QEMU.
The Cortex-M0 runner was scripted. Ada remains in production.
Gate 52913981966 passed.

### R37.374 — Project documentation

Status: complete
Depends on: R37.373

Port doc using the project's module selection and configuration.
Preserve documentation comments, references, examples and publication.

Exit evidence: compare generated trees and links, diagnostics, status
and prior output after invalid input, cancellation or failed publication
with the Ada command.

Done: The [independent driver](roadmap/inputs/backends.md#project-documentation)
checks each module, resolves comments and publishes linked pages.
It uses tested `core/text/html` escaping and reuses the package buffer
to fit the linker's address range. Nested pages keep relative source
paths. Checks now give option hints, validate firmware entry points,
keep earlier syntax reports and order broken references with warnings.
All 75 pairs matched Ada, including cancellation, rollback and recovery.
Ada remains in production. Gate 52928141104 passed.

### R37.375 — Language server

Status: complete
Depends on: R37.374

Port lsp, including transport, editor snapshots, project loading,
incremental requests, diagnostics, formatting and cancellation.

Exit evidence: replay the recorded server sessions against both drivers.
Compare transcripts, edits and locations, including malformed messages,
unsaved changes, cancellations, shutdown and channel failures.

Done: The [independent server](roadmap/inputs/backends.md#language-server)
matched Ada on 59 sessions and 29 additional comparisons. Heap buffers
leave stack space for handler analysis. Discovery reuses snapshot space
for large documents. Checks now report invalid concept return sources
once and flag reserved vector slots. Hover keeps known types after an
unresolved call and omits untyped bindings. Refused channel reads and
writes return 71. The JSON reader now rejects duplicate names, bounds
nesting and keeps numeric IDs exact. Invalid action ranges yield an
empty list and edits after shutdown still publish when idle. Ada still
supplies the installed server. Gate 52950969738 passed.

### R37.376 — C bindings command

Status: complete
Depends on: R37.375

Port the bindings executable and its Clang adapter. Preserve the split
command protocol and atomic generation.

Exit evidence: compare CLI results, generated declarations, adapters,
headers and metadata with Ada. Compile and run the generated peers and
check bad policies, dependency protection, child failures and cancellation.

Done: The [independent command](roadmap/inputs/backends.md#c-bindings-command)
matched Ada in 65 comparisons and passed 79 generator tests. Short
diagnostics stay plain even with `--color=always`. Terminal colour honours
an empty `NO_COLOR`, and `--hlp` suggests `--help`. The JSON reader limits
policies to 64 open containers and Clang syntax trees to 2,000 within
the command's fixed workspaces.
Qualified C tags retain their selected layout. The shared JSON writer
indents metadata, and duplicate key diagnostics quote the policy spelling.
The generated peer returned 42. A failed or cancelled Clang call leaves
the four outputs intact. Ada still supplies the installed command. Gate
52987318807 passed.

### R37.377 — Site lookup

Status: complete
Depends on: R37.376

Port the site executable for panic sites and caller coordinates.
Keep the source table tied to the image it describes.

Exit evidence: compare CLI output, locations and failures with the Ada
command for assembly, firmware, hosted and stripped products, including
missing, corrupt and mismatched maps and debug files.

Done: The [independent site command](roadmap/inputs/backends.md#site-lookup)
resolves panic sites and caller coordinates against the matching build and
checks any dSYM UUID. All 154 comparisons matched Ada. Both readers reject
incomplete section tables and Mach-O command areas, report missing identity
for zero-section PE files and give L0003 for unreadable long paths. Ada now
preserves full u32 coordinates without exiting 70. Ada remains in production.
Gate 52987318807 passed.

### R37.378 — Debug adapter

Status: complete
Depends on: R37.377

Port dap, including debugger selection, launch, attach, stops, panic
resolution, cancellation and disconnect.

Exit evidence: compare session transcripts and debugger results with the
Ada adapter over GDB and LLDB. Exercise remote sessions, pause while
running, failed launch, debugger loss and cleanup through both the
installed dispatcher and the direct executable.

Done: The [independent adapter](roadmap/inputs/backends.md#debug-adapter)
matched Ada over GDB and LLDB directly and through the installed dispatcher.
It shares framing with the language server and checks panic maps against the
executable. The comparison handles LLDB events racing their replies. Ada still
supplies the installed command. Gate 52987318807 passed.

### R37.379 — SVD generation and installed command parity

Status: complete
Depends on: R37.378

Port the SVD command, then package the independent compiler, library,
citations and all four independent tools together. Repeat the command
comparisons with the complete installation.

Exit evidence: compare register modules, interrupt declarations, metadata,
policy failures, cancellation and rollback with Ada. Verify the packaged
contents and identities, installed library lookup and contributed commands
after relocation. Require passing CLI, artifact, editor and debugger
session comparisons for all command ports before R37.38.

Done: The [relocated installation](roadmap/inputs/backends.md#svd-generation-and-installed-commands)
contains the Landin driver and all four Landin tools. The installed
comparisons passed on Linux x86-64, including 138 SVD pairs. SVD now
recognises both Xtensa CPUs, escapes non-ASCII JSON and names conflicting
paths in Ada's order. It reports invalid bytes before syntax errors and
distinguishes declaration and instruction faults. The comparison notes
record stricter XML names and instruction spacing, line counting and
the attribute limit. New output directories pass separation checks
and cancellation retains its report through rollback.
Import suggestions retain the root separator.
Dependency warnings follow entry diagnostics and skip implicit startup. Binding
guards now see the device's float unit. The known starter image
difference remains. Ada still supplies the distributed commands.

### R37.38 — Internal test and oracle parity

Status: complete
Depends on: R37.379

Account for every Ada-only internal test, including fake filesystems,
target-width layout, invalid IR and pass oracles. Keep the Ada tests
until equivalent checks run on the Landin implementation.

Exit evidence: map each suite and case to its replacement or retained
independent oracle. Exercise their failure paths and show that deliberate
disagreements fail the corresponding checks on both compilers.

Done: The [map and paired checks](roadmap/inputs/backends.md#internal-test-oracles)
retain all 1,411 Ada cases in 45 suites. The selector check now reads
split names in full and excludes private sample registries. Both native
readers report early assertion failures, and Landin keeps the checked
type of a deferred field offset. Both implementations detected deliberate
disagreements in host effects, target layout, invalid IR and pass results
on Linux x86-64.

### R37.39 — Whole-toolchain comparison and rollback

Status: active
Depends on: R37.38
Review: required

Compare the complete compiler and tools with Ada across the
[host and target matrix](roadmap/inputs/production-compiler.md#what-all-three-paths-must-preserve).
Keep paired artifacts and toolchain identities and carry all performance
baselines. Keep the matching Ada compiler and commands together.

Exit evidence: full matrix, boards, ABI, determinism, debugger and tooling
comparisons against the reference, with every difference explained and
reviewed. Check independence from hash-table order. Demonstrate rollback
on a failing comparison with a clean rebuild, repeat comparison and gate.

### R37.40 — Rebuild from source and switch the default

Status: planned
Depends on: R37.39
Promotion: maintainer
Review: required

Build the actual compiler and split commands offline from a clean source
archive by the selected route. Remove temporary translator outputs. Have the first
native compiler rebuild the same sources twice in succession under the
same settings. Compare the second and third native outputs byte for byte, checking
reproducibility for that build and removing any hash-order dependence found
in optimized output. Run the resulting compiler through the normal gates and rehearse a
clean distribution build. Compare the complete tools against Ada using the
R37.10 to R37.39 checks and the [host and target matrix](roadmap/inputs/production-compiler.md#what-all-three-paths-must-preserve).
Require a separate maintainer decision on that evidence before switching.
If declined, keep Ada and revisit the downstream dependencies.

Exit evidence: record the switch decision, the completed switch-goalpost
table above against Ada and clean Debian logs on the
Ryzen 5 5600 and Raspberry Pi 5. On each, show dependencies and compliance
with Q-1437 (60 minutes and 8 GiB from generation through rebuild and
fixture checks), fixed-point comparison, independent fixture results and
a tested fallback. Exercise the clean bootstrap continuously. Switching the
default does not authorize publishing a release.

### R37 gate

A fresh host builds the production compiler from the current sources, the
rebuilt compiler passes every supported lane within existing budgets,
every P0 goalpost in the switch table above is met, every P1 goalpost is
within its tolerance (or explicitly signed off by the maintainer) and
every P2 guardrail is measured and recorded against Ada.

## R38 — Resource costs a programmer can trace to source

### R38.10 — Compare the cost of two builds

Status: planned
Depends on: R37

Build `refine cost` on the existing build and stack reports and linked-image
measurements. Define stable source and instance identities, units and
target/profile provenance. Show flash, static RAM, code and stack changes in
`refine cost diff`, including unattributed bytes and non-comparable inputs.

Exit evidence: Golden diffs for a hosted program and firmware reconcile
linked totals, survive a checkout move and diagnose a mismatched comparison.

### R38.20 — Explain a cost and its stack path

Status: planned
Depends on: R38.10

Make `refine cost why` trace changes through reachability, generic
instances, inlining, frame slots, spills and alignment using compiler
provenance. Walk specialized instances rather than uninstantiated generics,
show the call path behind a closed stack estimate and the edges that leave
one open, and support a whole-cycle recursion manifest (listing every
routine in each cycle with its bound and rationale) that fails if cycle
membership changes. Distinguish fibre reservations, interrupt allowance and
observed high-water marks.

Exit evidence: Fixtures explain independently induced increases, indirect
calls, an open recursive or foreign edge and a whole-cycle manifest that
fails when another routine joins the cycle. A firmware report matches the
map and board measurement where each applies.

### R38.30 — Follow allocations through an arena's lifetime

Status: planned
Depends on: R38.10

Add opt-in tracing through allocator capabilities. Attribute requests,
growth, failures, releases and arena resets to source, tracking requested
and reserved bytes and peaks. Provide bounded capture with explicit loss and
a timeline that can answer which operation raised the peak and what still
holds the backing blocks.

Exit evidence: Reconstruct an oracle's peaks through nested arenas, reuse,
resize and reset. Measure observer cost and verify ordinary builds carry no
tracing cost.

### R38 gate

Run the full matrix and reconcile a hosted and a 32 KiB firmware workload
with linked totals and runtime measurements. Retain the report,
changed-source explanation and capture-overhead record.

## R39 — Deterministic recording and replay

### R39.10 — Record a hosted program at its capability boundary

Status: planned
Depends on: R38

Record observable inputs and results through the existing I/O providers,
including clocks and read completions. Refuse sensitive inputs by default
and use synthetic entropy in tests. Replay with a versioned trace tied to
build identity. Define payload controls, limits and failure diagnostics for
incomplete recordings, divergence and unsupported external effects.
Evaluate a fault-injecting crash-sweep I/O provider that replays power loss
before and after mutating filesystem operations against the same provider
boundary.

Exit evidence: Replay reproduces output and a failure after the original
inputs change. Wrong-build, truncated and divergent recordings fail at a
named boundary.

### R39.20 — Replay concurrent execution and show its ordering

Status: planned
Depends on: R39.10

Record scheduler decisions and completion order for the stackful fibre
provider. Show creation, wait, wake, switch and join on a source-linked
timeline with critical-path attribution (the longest chain across waits and
joins, wall share versus alone time, and spawned work charged to its group)
and optional Trace Event JSON export. Establish the replay boundary for
threads and foreign code, and characterize what firmware capture can observe
within its memory budget.

Exit evidence: The two-request server replays its recorded interleaving
under changed host timing. An alternate schedule and an unsupported effect
have fixtures. The timeline and its critical-path chain agree with the
event oracle.

### R39 gate

Run the full matrix plus repeated hosted record/replay trials with perturbed
schedules and a corrupted-trace control. Publish the tested boundary and
capture costs in the manual.

## R40 — Everyday development and learning tools

### R40.10 — Playground and compiler explorer

Status: planned
Depends on: R39

Build a browser workspace for checking and running examples with bounded
execution. Show diagnostics, IR, assembly or Wasm and the relevant cost
report for a selected target/profile, using the existing pipeline and
browser target where each applies.

Exit evidence: Headless tests edit, check, run, cancel and inspect known
examples. Outputs agree with the corresponding CLI artifacts and a timeout
leaves the next run usable.

### R40.20 — REPL and notebook sessions

Status: planned
Depends on: R40.10

Use the R33.165 line editor for interactive terminal input. Share one
evaluation model between the terminal REPL and notebook cells. Specify
binding lifetime, capability inputs, redefinition, failed cells and reset.
Let users rerun a notebook from a fresh session with ordered inputs and
expected results.

Exit evidence: Terminal and notebook sessions share state and recovery
fixtures. A clean notebook run reproduces saved results.

### R40.30 — Measure and shorten edit-to-build time

Status: planned
Depends on: R40.10

Measure clean and edited builds at several project sizes. Reuse verified
work at the existing compiler boundaries where it pays, including
evaluating body-only edits that reuse caller type-checking and rerun only
affected tests, with invalidation
for source, dependency, option, target and native tool changes. Evaluate
mixed-tier shared-ABI builds (precompiled `speed` standard-library objects
linked with fast-tier or fuel-bounded user code under the same
evidence-table ABI; `SR-4808` remains separate for `--optimize=none`
frame-slot reuse) and
separate compilation against remaining costs, cross-module optimization and
interface compatibility. Proceed with interfaces only if measured benefit
clears agreed thresholds.

Exit evidence: Cold and warm measurements cover representative edit
patterns. Clean and incremental builds agree across negative invalidation
fixtures covering interrupted writes, moved files, renamed modules, changed
import order, changed target/profile/CPU-level flags, changed compiler
identity and stale cache directories. The separate-compilation and
mixed-tier decisions record their evidence.

### R40.40 — Debug a recorded failure from an editor

Status: planned
Depends on: R40.20

Extend the existing DAP and debugger paths to navigate recorded stops and
logical fibre stacks. Evaluate stepping back by replay to a prior stop using
the replay contract.

Exit evidence: A scripted editor session locates a failure, inspects the
fibre and resumes or replays to an earlier stop. Unsupported sessions report
their available operations.

### R40.50 — Generative tests for projects

Status: planned
Depends on: R40.40

Extend `refine test` with seeded generation and bounded shrinking. Report
the seed and minimized input so a project can replay a failure and retain it
as an ordinary test case. Evaluate a shared choice-tape and replay-token
codec with identity-locked shrinking, explicit verdict distinctions
(separating exhaustive proofs from bounded, sampled and inconclusive runs),
reachability checks that catch vacuous passes, fail-first mutation gates,
and whether a small zero-allocation BFS state-space explorer over
caller-owned buffers belongs in the same verification library.

Exit evidence: A seeded run finds and shrinks a planted defect, reproduces
it through the documented command and handles a generator that exhausts its
budget.

### R40.60 — Runnable documentation examples

Status: planned
Depends on: R40.50

Connect marked examples in `refine doc` and project guides to the same test
and playground paths. Declare the profile, inputs and expected result,
including expected diagnostics, beside the snippet. Evaluate lightweight
CLI signature and guide lookup alongside `refine explain` so both humans
and tools can query library contracts without leaving the terminal.

Exit evidence: A clean build executes the examples, links them to the
playground and rejects an example whose promised result has drifted.

### R40 gate

Run the full matrix with browser and native editor sessions and the
clean-build equivalence checks. Walk a project from a doc example to a
minimized failing test and reproduce the failure from its editor.

## R41 — Use Landin in existing projects

### R41.10 — Export a C-facing library

Status: planned
Depends on: R40

Emit static and shared libraries on supported hosted targets with generated
C headers for representable exports. Specify layout, ownership, errors,
initialization and export visibility. Build bidirectional examples using
existing `refine bindings` and Make or CMake dependency tracking.

Exit evidence: Independent C and Landin builds call across the boundary in
both directions. Fixtures cover callbacks, aggregate layout and rebuilds
after a header edit, backed by a targeted adversarial audit of the C ABI
boundary.

### R41.20 — Interoperate with Python, Rust and JavaScript

Status: planned
Depends on: R41.10

Build the CPython extension for R33.230 over the shared library, test buffer
lifetimes and error conversion, and provide recipes for a Cargo project and
JavaScript and TypeScript consumers of a Wasm library. Reuse the C ABI for
native integration and demonstrate ownership, error translation and artifact
discovery.

Exit evidence: Clean fixtures build with each ecosystem's ordinary tools and
verify a successful call, a failed call and buffer lifetime, backed by a
targeted adversarial audit of foreign-boundary lifetime and error handling.

### R41.30 — Discover packages and decide publishing authority

Status: planned
Depends on: R41.20
Promotion: maintainer

Trial a read-only index over existing Git-backed packages. Keep selection
tied to fetched revisions and the existing lock and offline build. Bring
naming, ownership transfers, moderation, provenance and publication
authorization to a maintainer decision before enabling writes.

Exit evidence: Discovery reaches a pinned offline build, including after an
index entry changes. Record the publishing decision and test the selected
policy on a private fixture index.

### R41.40 — Templates and newcomer trials

Status: planned
Depends on: R41.30

Extend `refine init` with templates for a hosted tool, firmware and a
library consumed by another language. Observe newcomers and agents
completing install, build, dependency discovery, test and integration from
the public guides and `skills/landin/SKILL.md`.

Exit evidence: Clean templates run under the gate, and trial records give
completed tasks, blocking findings and the corresponding fixes or register
entries.

### R41.50 — Debian packaging

Status: planned
Depends on: R41.40
Promotion: maintainer

Turn the bootstrap evidence into a Debian source and binary package recipe
using the supported build chain. Record source and license inputs, build
dependencies and policy findings. Stage installation evidence without
requiring archive acceptance.

Exit evidence: Clean amd64 and arm64 environments build, install, upgrade
and remove the package. An installed compiler builds and tests a project,
and the source package records the bootstrap route.

### R41 gate

Run the full matrix, independently built consumer fixtures, offline lock
checks and clean Debian package trials. Record newcomer outcomes and the
maintainer's distribution decision before any public publication.

## R42 — Freestanding images and hosted programs on Signet

[Signet's feedback](roadmap/inputs/signet-feedback.md) follows the path
from a root task on seL4 to an application using hosted services. Keep
the image builder and ELF reader usable independently of Signet.

### R42.10 — Build freestanding arm64 images with section placement

Status: planned
Depends on: R37

Give `refine build` a freestanding arm64 target with package inputs, a
linker script and a caller-selected entry. Specify the startup contract
and extend `link(section: ..., align: ..., keep)` to this target. Leave
the linker script in charge of mapping sections to segments.

Exit evidence: Build a package entering at `_sel4_start` without hosted
startup or runtime dependencies. Inspect a linked application to show
that a manifest declared in its main source survives section collection
at eight-byte alignment in `.signet.caps` under `PT_SIGNET_CAPS`. Check
that the same placement on `linux-arm64` still draws L0347.

### R42.20 — Inspect ELF32 and ELF64 with `core/elf`

Status: planned
Depends on: R37

Read file, program and section headers from caller-supplied bytes on
hosted and freestanding targets. Check offsets, counts and sizes before
slicing. Preserve unknown segment types so the caller can interpret
OS-specific data and find a manifest even without a section table.

Exit evidence: Hosted and freestanding fixtures agree on ELF32 and ELF64
header fields and segment bytes, including `PT_LOAD` and a custom segment.
Cover absent sections, truncated tables, overflowing ranges and payloads
past the end of the input with explicit results.

### R42.30 — Express the x86-64 seL4 syscall ABI in Landin

Status: planned
Depends on: R37

Compare a constrained `assembler.block` form that restores `%rsp` across
`syscall` with typed `extern(naked)` parameters and results. Specify and
implement the chosen contract for register clobbers, stack restoration
and compiler spills. Remove the need to declare one symbol twice.

Exit evidence: A typed call fixture checks arguments, results, live
registers and the stack pointer across the seL4 boundary. Compare emitted
calls and returns with the trampoline. Negative fixtures retain L0330
and L0345 for uses outside the chosen contract.

### R42.40 — Provide hosted capabilities through `platform/signet`

Status: planned
Depends on: R42.10, R42.20

Add a hosted Signet target with startup, allocation and adapters for
console, filesystem and process operations. Use Signet's capability IPC
and the image manifest. Define how missing grants and service failures
reach the caller through the hosted interfaces.

Exit evidence: Run the same hosted source on an existing host and on
arm64 Signet. Check console and file I/O, listing and metadata, allocation,
spawn and wait, and denial of a missing grant. Inspect the Signet image
and execution trace for dependencies on Linux startup or system calls.

### R42 gate

Run the full matrix and a reproducible seL4 trial. Build the arm64 image,
read its manifest with `core/elf` and run the hosted program with and
without a required grant. Exercise the x86-64 syscall contract separately.

## Successor families

These families own register rows until a concrete item meets the trigger.
Naming a topic in this roadmap does not settle a row.

- **Scale and self-hosting:** larger workloads and stage boundaries beyond
  the measured migration and build decisions.
- **Companion tool and ecosystem:** registry operations, publishing and
  generator orchestration beyond the approved project tools.
- **Broader standard library:** further domains and target coverage.
- **Competitive optimization:** optimization beyond the continuous lanes.
- **Language evolution:** proposals waiting for evidence from programs.
- **Release readiness:** distribution beyond R23's routes, production claims
  and every release or version decision.
- **Usability:** what a person meets using Landin from its documentation
  alone. `AGENTS.md` makes recording it everyone's job.

## The concurrency execution model

Carried from the first roadmap, because a settled position written nowhere
reads as an open question and gets reopened.

Concurrency is not a property of a function. It is a capability — an Io the
caller hands down, an ordinary parameter like an allocator, commonly minted
at the entry point [1660]. Code using only that Io blocks or does not
according to the provider it was given. No keyword, second calling convention
or colored function type is used to say it.

- **Two Io providers share one interface.** `hosted/blocking` blocks the
  thread while it waits and `hosted/events` lets other fibres run; `core`
  code written against the interface runs over either.
- **Stackless coroutines are a non-goal.** Cutting functions into state
  machines puts the property into every function type that reaches one. This
  is a refusal, not a park.
- **Stackful fibres are the route, and backends keep them reachable on
  purpose.** Native backends preserve frame pointers and explicit
  callee-saved discipline; on WebAssembly (`R30`), JSPI stack switching
  preserves the same uncolored stackful model.

## Retained positions

Six positions an outside review challenged and the project kept (RP1 to RP6).
Reopen one only with new evidence that answers its rationale.

| Position | What was kept, and why |
| --- | --- |
| RP1 | Integer indexing of UTF-8 text by codepoint ordinal, linear, for ergonomics [0610]; reopen only with program or measurement evidence. |
| RP2 | No weak conformances and no orphan rule: a collision is an error, answered with `distinct` or an explicit function [1280]; reopen on ecosystem-scale evidence. |
| RP3 | No compile-time execution and no macros; generated source comes from programs the build runs [1540]. |
| RP4 | `escaping` and `from` are written, not inferred, to keep checking local and because an allocator is a counterexample to inferred `from` [0790] [0900]. |
| RP5 | Landin's own backends emitting assembly/bytecode; not LLVM and not C [1550]. |
| RP6 | One version of a package name per program: 32 KB of flash, nominal types and one conformance register [1470]. |
