# Landin roadmap

## Authority and scope

`spec.md` decides the language and `tour.md` explains it. This file is the
sole authority for open work: its phases, lanes, dependencies and gates. A
work item cannot overrule the specification. A semantic change updates
`tour.md` or `spec.md`, the fixtures that pin it and this file together.

The first roadmap, R0 to R7, built the bootstrap compiler to a
feature-complete pre-v1 slice, last at commit `335b0814`. The second, R8 to
R16, took it to an editor, more hosted targets, the microcontrollers people
buy, a library split along the capability line, concurrency and the start
of measured optimization; its text is in the history, last at commit
`96806bc3e`. Its R16 continues here. Its R15,
Windows, was never started; its three items are retired and its content is
rewritten as R21 for today's library, second Io and threads.

This roadmap makes the language smaller and the tools around it ordinary:
the project's own process first, then `refine` split into commands, a
breaking simplification of the language, a review of the standard library,
Windows, the library a newcomer expects to find, the install routes
that make a release quick to reach, and a library divided by subject
once `core/*` had grown past what its name says. Optimization runs beside
all of it.

Outside it, and staying outside: a build tool and package manager, the
Companion tool and ecosystem family's; self-hosting and separate
compilation, Scale and self-hosting's; a browser or WebAssembly target;
dates and times in the library, which the Broader standard library
family below takes first; and every release or version decision, each
of which needs an explicit decision of its own. Landin does not assume
SemVer.

The stated 32 TB hosted endpoint remains an unverified goal; what it
measures and what would prove it are still open, and nothing here claims it.

Work item, register and question identities are cited in this file, in the
register and question files, in the inputs under `roadmap/inputs/`, and
nowhere else, save the status pointer
`README.md` and `handoff.md` carry. `check.py` refuses such a citation
anywhere else. `docs/capabilities.md` is the capability inventory and
`README.md` summarises it; `Done:` paragraphs record evidence, not a second
summary.

## Mechanics

**Identities.** Phases run from R15, where the second roadmap's numbering
left off, in identity order without a gap, and each ends in one gate. A
phase retired before it started, as R15 was, keeps only its heading,
marked `(retired)`, and a paragraph saying why: no item and no gate. An
item that will not be done is retired the same way, as R22.25 was: its
heading kept, its title marked `(retired)`, and a paragraph saying why,
with no status, dependency or promotion line; it is in no lane, nothing
depends on it, and `check.py` refuses an item heading `origin/main` holds
that is gone without that form.
Items are `R19.10`, `R19.20` and so on, spaced in tens; work found between
two items takes a unit identity, the earlier item's number plus one, so 21
after 20. Identities are never reused or renumbered, the earlier
roadmaps' included. Every item has
one status line, one dependency line and its exit evidence:

```text
Status: planned
Depends on: R17.10

```

A status is `planned`, `active`, `blocked` or `complete`; `blocked` carries
one `Blocked because:` line, which no other status keeps. Any item whose
dependencies are complete may be `active`, several at once, and a complete
item's dependencies are complete. There are no dates, estimates or
versions here.

**Lanes.** Work runs in the lanes the execution order declares. The serial
lane is one item at a time. Its item is the first in execution order that
is `active`, or `planned` with its dependencies complete, a blocked item
passed over, and `README.md` and `handoff.md` name it and no other: as
current work while it is active, as the next item while it is planned. An
item of a serial phase whose dependencies are complete may start beside
it, as R17.50, which depends on nothing, ran beside R17.10 to R17.30; it
is `active` while it runs, and the pointers keep naming the serial lane's
item. The site's front page shows that item first and every other active
item beside it. The continuous lane holds R16's and R22's continuous
items. Each of the two phases has a basis in the serial lane, R16.10 and
R22.80; its continuous items take the next ten after the last basis item
and count up by one, R16.20 onward and R22.90 onward. Each depends only on
its phase's basis, may run beside anything, and is never the next item;
any number of them may be active. A phase that declares a
breaking window (R19, then R20) keeps its serial items on one integration
branch and promotes them once, at its gate; a continuous item lands on
main meanwhile and the branch takes it. The phase declares it in one line
of its opening paragraphs, `Window: r20-integration`, naming the branch;
`scripts/item.py` starts the phase's items from it, and a batch formed on
it lands them there in place of main, after the batch's push gate and
without boards, which the window's one promotion dispatches on the
integrated tree.

```text
Execution order: R17, R16.10, R18, R19, R20, R21, R22.10, R22.11, R22.13, R22.20, R22.21, R22.22, R22.23, R22.24, R22.26, R22.27, R22.28, R22.29, R22.30, R22.31, R22.32, R22.33, R22.34, R22.35, R22.36, R22.37, R22.38, R22.39, R22.46, R22.47, R22.48, R22.49, R22.51, R22.52, R22.40, R22.41, R22.42, R22.43, R22.44, R22.45, R22.50, R22.53, R22.60, R22.61, R22.62, R22.63, R22.12, R22.14, R22.15, R22.16, R22.17, R22.18, R22.19, R22.70, R22.71, R22.72, R22.73, R22.74, R22.75, R22.76, R22.80, R22.81, R22.82, R22.83, R22.84, R22.85, R22.86, R22.87, R22.88, R22.89, R23, R24
Continuous: R16.20 onward, R22.90 onward
```

**Gates.** A phase's gate cannot be claimed until all its items have their
exit evidence, its continuous items apart. R16's gate is different: once
its basis is complete it is a standing invariant every later push must
keep, not a milestone; R22's is claimed with its serial items and then
holds the library's baselines in the same way. The complete gate belongs
to a batch, a phase gate or the day, not to an item. An item is complete
when its exit evidence exists: the complete gate and boards of the batch
that lands it passed on the batch's merged tree, which holds the
completing commit, a job its fix push kept counting by the earlier run
of the batch's branch it was kept from (D4318), the target's gate
following on it, and, for a claim about a host the gate does not run, a
named run recorded in the item. It
then gets a short `Done:` paragraph naming the batch's runs; the reasoning
goes in the commits and in `spec.md`'s register of decisions.
A check too long for any gate is a record under `compiler/tests/records/`
instead (D2874): a phase's gate whose items' evidence cites one is claimed
only on a commit where `python3 scripts/records.py check --fail-stale`
passes on it, R22's on R22.10's.

**Authority.** An item's agent checks its item with the exact selectors
for what it touches, commits it complete on its branch, its closing commit
included, and removes its worktrees and branches once it has landed,
without asking again; it does not push or gate alone. The session that
runs the roadmap forms batches of such branches, `item.py batch`, and
names each batch's integrator, which may push, gate and promote the batch
as one tree on its own gate and boards (`docs/process.md`, "A batch"). A
change to the toolchain, CI or the rig gates alone, as a batch of one,
which its own agent may push and promote. An item opts out with one line,
`Promotion: maintainer`, which returns promotion of any batch holding it
to the maintainer, whose own word for that candidate, relayed verbatim,
lets its integrator run `item.py promote --maintainer`; `check.py`
refuses any other spelling. Releases and
versions are never covered.

**The register.** A row is only for what outlives the item that met it
and waits for a trigger. A finding the item fixes is named in its commit
message and its `Done:` paragraph, not filed. Each row is one file,
`roadmap/register/`, its identity the file name: a front matter
block of `key: value` lines, then a body of a few lines at most saying
what stands and what would complete it. The keys are `kind` (`limit`,
`watch`, `defect`, `proposal` or `usability`), `family`, `status` (`open`,
or `scheduled` with the items that take it on), `opened` (a date),
`activation`, and `effort` and `impact`, each `S`, `M` or `L`. `check.py`
validates them. `roadmap/register.md` is generated from the files and is
never edited.

A row moved from the second roadmap keeps its identity, SR-n, R551-n or
another. A new row takes the next SR number from the allocation script
R17.10 provides; two branches that take the same number collide as an
add/add conflict on the file, which is the detection, and the integrator
renumbers the later one. The script is `scripts/register_next.py`;
`--file` writes the row with its keys to fill in. A retired or completed
row has no file: it is deleted in the commit that says why, and the
history keeps it; `register_next.py --delete` removes the file, puts the
row's citations here in code spans and regenerates the page. There is no
departures list, and the second roadmap's
retired rows were not migrated.

A moved row's `opened` is the date it first appeared, which the migration
script takes from the history.

An item's agent may delete a row its change fixed, or one that duplicates
another, naming the evidence in the commit. Retiring a row as not worth
doing, and anything a row asks the maintainer to choose, is a question and
waits for the maintainer. An item that meets a row without triggering its
activation leaves the row as it is: its activation names what triggers
it, not the items that did not.

The register holds at most 60 open rows; a scheduled row does not count,
and a row may be scheduled only on an item whose text names it. A row that has stood through ten
completed items without being scheduled is reviewed at the next item's
close: scheduled, retired, or kept with one sentence saying why, a body
line beginning `Kept:`, which restarts its count. At the cap,
an item cannot close until it has brought the count under it.

For a moved row the ten completed items count from the exchange, since the
sweep before it has just reviewed every live row; for a new row, from its
filing. Only an item completed after the filing or the `Kept:` line on
its own line of history, or after the merge that joined the two, counts,
so a window's branch taking main, or main taking the window, ages no row
by the merge alone; a `Kept:` line written in resolving a merge restarts
the count as one in an ordinary commit does.

**Questions.** A decision only the maintainer can take is a question, one
file under `roadmap/questions/`, Q-1 onward, never a register row and never
a question asked only in a report or a chat. The file begins with the
question as its heading, `# Q-7 — ...?`, and the line `Asked by R17.50 on
2026-11-17.`, or for work that is no item what the work is, `Asked by the
register sweep of 2026-11-21 on 2026-11-21.`, then what the maintainer
needs to decide it, and four
paragraphs each opening with its label in bold: `Options:`, a list
numbered from 1 with at least two; `Recommendation:`; `Default until
answered:`, which says what the default is in words and not by its option
number alone; and `What waits on the answer:`, the work it holds up or
`nothing`. The asker carries on with the default and with everything the
answer cannot change. A question closes with one paragraph,
`**Answer (YYYY-MM-DD, the maintainer):**`, and, where the answer is a
rule, a decision in `spec.md`; a decision reopened is a new question.
`check.py` refuses a file without these parts, a question cited that has
no file, and a question's identity outside the roadmap's files, and the
generated `roadmap/register.md` lists the open ones with their defaults
and what waits, the table a report to the maintainer quotes. A decision an
item's text gives to its own run, as R18.10 answers the command
inventory's questions, becomes questions when that item starts.

The gate is a safety net rather than a verdict: green says a tree passed
there, and no item claims more.

## R15 — Windows (retired)

Never started. Its three items are retired unused; their content is R21's,
and nothing cites them. This phase has no gate; it is the one
phase the gate rule exempts.

## R16 — Optimization

Measured first, and then only where the measurement says. R16.10 is the
basis and runs in the serial lane right after R17; R16.20 onward are
continuous.

### R16.10 — Measure generated code

Status: complete
Depends on: R17

Record the size and time of the same workloads for every supported target,
each CPU feature level `Landin.Targets.Levels` gives it (`refine targets`
lists them), and all nine combinations of `--optimize=none|size|speed` and
`--specialize=off|auto|all`, and hold every later change to them in the gate.
The level list is read from the compiler, never written out here.

The first deliverable is the measurement contract, reviewed before any
baseline is recorded:

- **Workloads.** A hosted set, the five ports of `docs/benchmarks.md` and a
  fibre and a thread program, which pay the prologue's stack check; and a
  firmware set that fits the 32 KiB reference, with prototype 5's
  counterpart on the firmware profile it fits. Each keeps the oracle its
  fixture already has, and a target runs the set its kind allows.
- **Size** is the exact bytes of each section of the linked image, read from
  the image: the build report gives a firmware image's totals, and its
  routine counters count emission sites, not bytes. Emission is deterministic, so size has no tolerance: growth
  fails unless the commit declares the new baseline.
- **Time** depends on where the code runs. On a native runner it is the
  median wall time over several fresh copies of each executable, since
  placement alone was found moving it by up to 50%. On the rig's boards
  it is the core's cycle counter over a RAM run where it has one (DWT CYCCNT on
  the M7 and M33, `mcycle` or the vendor's counter on RISC-V, CCOUNT on
  Xtensa), and a SysTick or timer count where it does not, as on the
  RP2040's M0+; the runner table names each board's.
  Under emulation alone (RV64, FreeBSD arm64 and the QEMU firmware lanes) it
  is a deterministic instruction count, or the target records size alone;
  an emulator's wall time does not measure the code. Each class's tolerance
  comes from a noise study recorded on its runner before the gate enforces
  it.
- **Runners.** A table names the runner and the class of every
  target/level pair. A level no runner executes, `x86-64-v4` if the hosted
  runners lack AVX-512, is a `limit` row with its activation, never a
  skipped measurement or a lower level in its place.
- **Baselines** are committed data keyed by target, level, firmware profile
  where there is one, optimization profile, workload and runner class, with the runner's CPU model and image. A candidate is
  compared with its base commit's baselines, never its own; a commit that
  changes one names each key it changes, and a changed runner class
  re-baselines rather than fails.
- **Cost.** Configurations whose emitted bytes are identical are measured
  once and cite the identity. Size runs on every push; time runs on the
  schedule and on dispatch: the schedule and a `scope=boards` dispatch run
  the boards, documents and scripts but no software lanes today, and this
  item adds the timing jobs to them. A pilot over the whole matrix records its minutes, its
  jobs against the account's concurrent-job limits and its noise before the
  thresholds are enforced.

The build report (D791) and `scripts/quality.sh` are the starting point; the
new parts are time, the matrix and the baselines. A report format change here
also says where a program's compile time goes among its sources, and gives
the build and depth reports one name for each frame quantity. A measured code-quality cost attributable to
assembly's fixed memory effect is recorded against `SR-09` before any narrower
effect is proposed. Its ranked list answers the activations of `SR-231`,
`SR-387`, `SR-596`, `SR-869` and `SR-1023`, and measures x86-64's two-instruction
reach of a thread instance. This takes on `SR-996` and `SR-275`, and carries the
fresh-copy requirement. The instruction count under emulation is the
per-routine cost report `SR-1267` asked for.

Exit evidence: the contract, the runner table and committed baselines for the
whole matrix; the gate failing a deliberately larger image and a deliberately
slower one in each execution class and passing an unchanged one; the pilot's
recorded cost; and a ranked list of each backend's largest measured costs,
from which R16.20 takes its scope.

Done: `docs/measurement.md` is the contract, reviewed twice by an
independent agent before any baseline (D1375-D1382), with its runner table
as `compiler/tests/measure/runners.json`, which `measure.py runners` holds
to `refine targets --json`, now giving each level's features (D1377).
Every push holds each allocated section of 1,566 configurations' images,
every target, level and profile, to committed baselines exactly, and the
instructions of 468 under QEMU, RV64's and Cortex-M's; the schedule and
any dispatch time the hosted workloads in pairs on one processor and the
firmware set by each board's counter. The candidate `47ab0511b` passed its
[gate](https://github.com/701-dev/Landin/actions/runs/44255590398) and
[boards](https://github.com/701-dev/Landin/actions/runs/44259826354),
timing included, and
[main's gate](https://github.com/701-dev/Landin/actions/runs/44265284174);
two never-promoted branches cut from it failed: a larger image
([run](https://github.com/701-dev/Landin/actions/runs/44265298161)) on every
size key of Linux, firmware and FreeBSD and every instruction count, and a
slower one ([run](https://github.com/701-dev/Landin/actions/runs/44265297675),
[dispatch](https://github.com/701-dev/Landin/actions/runs/44265301923)) on
the same and on wall time, 126 of 126 pairs on x86-64, 84 of 84 on arm64 and
62 of 66 on Darwin. Its board legs never ran, since `board-bundles` refuses
a changed image on record drift first; a named rig run timed it on the
ESP32 and STM32H753, 108 of 108 configurations failing by 1.26 to 12.1
times where `658f60630` passed all 108. On the demonstration branches
Darwin's host suite fails before its size step. `compiler/tests/measure/
pilot.json` records the cost, three jobs a push and three a timed run, and
the noise studies are under `compiler/tests/measure/noise/`: none in size
and instructions once RV64 runs in a reserved address space, per port in
cycles, and up to 1.085 in an A/A wall run, so a pair past its tolerance is
timed again. `compiler/tests/measure/findings.md` is the ranked list:
arm64's allocator unused at `size`, RV64's far jumps, Cortex-M's homes
addressed through r6, then allocation. `SR-09` and `SR-1267` are settled;
`SR-596`, `SR-869`, `SR-231`, `SR-996`, `SR-577`, `SR-583` and `SR-1268` are R16.20's;
`SR-275`, `SR-387` and `SR-1023` are restated with their figures, and `SR-1302`
records the Xtensa reference's boot layout. Findings fixed on the way: the
stack report names its frame quantities as the build report does (D1380),
the stage report gives each source's scanning and parsing (D1381), and an
RV64 count no longer depends on its environment.

### R16.20 — Register allocation

Status: complete
Depends on: R16.10

Keep values in registers where R16.10's ranked costs show stack traffic
leading. R16.10's ranked list (`compiler/tests/measure/findings.md`) orders
the work by measured gain: arm64's existing allocator at `size`, RV64's near
jumps within a routine and then its allocation, Cortex-M's stack homes
addressed from `sp` and then allocation through r0 to r7, then RV32 and
Xtensa. Whether one allocator over `Landin.IR.Liveness` serves every backend
is decided first. This item then takes the two costs that change no
firmware image: arm64's allocator at `size`, on Linux, Darwin and FreeBSD
alike, and RV64's near jumps. The rest is split by backend into R16.21 to
R16.24, each with its backend's rows, so that the board records are made
again only by the items that change a firmware image.

Exit evidence: a direct test of `Landin.IR.Liveness`'s intervals, its
conservative whole-routine fallback included, before any allocator change that
relies on it; measured improvement for affected target/level/profile
combinations against their matching R16.10 baselines, with unchanged behavior,
ABI and debugger evidence. Every supported combination remains under the same
size and time regression gate, including unaffected levels and profiles.

Done: D1403 keeps `Landin.IR.Liveness` the one analysis and placement each
backend's own; `ir opt/slot intervals`, `slot interval fallback` and `loop
depths` test it directly, committed before the allocator change. arm64 runs
its allocator at `size` (D1404): over the seven hosted workloads at
`size-auto` `.text` falls about a third on Linux, Darwin and FreeBSD
(497,380 to 327,272 bytes at Linux armv8-a), and under QEMU mandelbrot
executes 0.30 of its instructions, fannkuch-redux 0.37, fasta 0.38 and
binary-trees 0.66. RV64 jumps near within a routine provably inside JAL's
reach (D1405): `.text` 19.9% smaller at `speed`, counted instructions 9.5%
to 20% fewer. No firmware, x86-64 or arm64 `speed` image changed; the build
modes agree and the scaling bound holds. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/44407003576) and
[boards](https://github.com/701-dev/Landin/actions/runs/44413857908).
R16.21 to R16.24 took the other backends and their rows, `SR-586` and
`SR-1302` among them. Findings fixed on the way: LLDB's `GetValueAsSigned`
read a zero-extended `i32` in a register whole, so the Darwin sessions read
integers at their type's width; a failed Darwin LLDB session keeps its
transcripts; a wall pair whose candidate image is the base's is no longer
timed, and each timed image runs once untimed first, since macOS's vetting
of a program's first launch failed two pairs on a single sample;
`measure.py plugin` names a program for a user-mode QEMU; and
`measure_costs.py routines` takes `--library`.

### R16.21 — RISC-V register allocation

Status: complete
Depends on: R16.10

RV64 and RV32 keep every value in a stack home: R16.10 measured a report
share of 37.8% at rv64gc and 53.9% at rv32imc, speed-auto, and RV64
executing five to seven times arm64's instructions on the same runs. Keep
their values in registers over `Landin.IR.Liveness`, as D1403 has each
backend place its own, and with them RV32's 64-bit values, copied through a
scratch home pair before every store to their own home. Its placement is the
first written since D1403: where it agrees with arm64's it is shared rather
than written again, which answers `R551-16`'s activation for the backends'
shared code, and the row stays open for the stage closures. RV32 changes the
firmware images of three boards, whose records are made again.

Exit evidence: RV64's instructions and both targets' sizes measured lower
than their R16.10 baselines, RV32's cycles on the boards no slower, with
unchanged behavior, ABI and debugger evidence and the board records made
again.

Done: D1503 holds RISC-V's slots and values in registers at `size` and
`speed`. Selection names nearly every integer register as scratch, so a
routine is emitted once with every value in its home while what each
position writes is recorded; locations take x10-x17, x9, x18, x19 or x22
only where nothing writes them over their intervals, with arm64's placement,
and the second emission is checked against the plan, keeping the first if
any write meets a held register. RV32 holds eight-byte values in register
pairs, and held operands are read in place. The usage both allocators read
is `Landin.Backend.Placement`, which answered `R551-16`'s activation for the
backends' shared code; arm64's output is byte-identical. Over the seven
hosted workloads RV64's `.text` falls 15.8% at `size` and 19.4% at `speed`,
and under QEMU speed-auto executes 0.55 of mandelbrot's instructions, 0.67
of fasta's, 0.72 of fannkuch-redux's and 0.82 of binary-trees'; RV32's
firmware `.text` falls 17.5% at `size` and 18.4% at `speed`. On the
ESP32-C3, ESP32-C5 and Pico 2's Hazard3 no configuration is slower: at
speed-auto their cycles fall to 0.56-0.82 of R16.10's for the integer
workloads, 0.87-0.93 for SipHash and 0.97-0.98 for mandelbrot, whose
soft-float helpers dominate. Their six records were made again on the rig.
The RV64 GDB sessions, the RV32 lanes and RV64's fixtures pass, the build
modes agree and the scaling bound holds on the host and on RV64. The
candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/44452396582) and
[boards](https://github.com/701-dev/Landin/actions/runs/44459720484).
Findings fixed on the way: the RV64 GDB session's source still assumed a
dead argument stays readable, and is now the LLDB lanes' source, whose
argument is read after the call; `runtime/directory-memory` now fits the
RV32 lanes' 32 KiB and at `size` overruns their 4 KiB stack, recorded as a
D698 lane limit. `SR-1363` files what remains largest, selection's flag
emulation, 22% of RV64's instructions.

### R16.22 — Cortex-M register allocation

Status: complete
Depends on: R16.10

Cortex-M keeps every value in a stack home and forms each home's address in
r6 first: at armv6-m speed-auto 35.2% of the firmware set's instructions are
stack loads and stores and 30.5% form their addresses, and the Thumb-2
levels select Thumb-1. First the homes are addressed from `sp` directly,
then values are allocated through r0 to r7, then at the Thumb-2 levels the
high registers and Thumb-2's forms. This takes on `SR-581`, `SR-582`, `SR-583`
and `SR-584` at the Thumb-2 levels; `SR-596`'s float selection in VFP
registers, measured on `runtime/firmware-mandelbrot` with the AN500
description; `SR-869`'s short `u64` routines on armv6-m; `SR-231`'s atom `match`
arms; `SR-996`'s counterpart against 32 KiB; `SR-577`'s float saves beside an
assembly block; and `SR-586`'s local labels, since every Cortex-M board record
is made again here once.

Exit evidence: the firmware set's size and instructions measured lower than
their R16.10 baselines at every level, the cycles on the boards no slower,
with unchanged behavior, ABI and debugger evidence and the board records
made again.

Done: Cortex-M reaches its homes from sp, a value's home a word written
zero-extended (D1563); at the Thumb-2 levels it branches with one B and
makes constants with MOVW and MOVT (D1564, `SR-584`); a call loads its
scalar register arguments directly (D1565); a comparison only its branch
reads sets that branch's flags (D1566); and at `size` and `speed` it holds
slots and values in r4-r7, r3 and r1 where its first emission writes none of
them over their intervals, over `Landin.Backend.Placement`'s usage, checking
the second emission against the plan (D1567). A kept comparison at the
Thumb-2 levels is an IT block (D1568, part of `SR-582`); code labels are
assembler-local (D1569, `SR-586`), held by the firmware lane's
`unused-import` case, which the starting compiler fails; a routine saves
only the run of d8-d15 its blocks declare (D1570, `SR-577`); and a far
Thumb-1 branch to a trap is a BL (D1571). The firmware set's `.text` falls
to 0.71 of R16.10's at armv6-m `size` and `speed` and 0.57 at the Thumb-2
levels, `none` falling too, and under QEMU speed-auto executes 0.28 to 0.88
of its instructions, size-auto 0.29 to 0.95 and none 0.56 to 0.95. On the
boards no configuration is slower: at speed-auto the RP2040 runs 0.27 to
0.96 of R16.10's cycles, the RP2350's M33 0.29 to 0.89 and the STM32H753
0.23 to 0.83. Prototype 5's counterpart links within the constrained
reference's 32 KiB at `size`, 32,080 bytes, and `speed` (`SR-996`), and
twelve runtime fixtures whose images did not fit it run on Cortex-M0 at
every profile. The seven Cortex-M board records were made again on the rig.
The programs and corpus lanes, the unit suites and the fixtures pass, the
build modes agree and the scaling bound holds. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/44578956148) and
[boards](https://github.com/701-dev/Landin/actions/runs/44584549572). R16.27
takes what is left: `SR-581`, `SR-582`'s CBZ, `SR-583`, `SR-596`, `SR-869` and `SR-231`,
each with today's figures. Findings fixed on the way: the devices lane's
cached consumer read a register's address only from literal words; and
`runtime/directory-memory`, which now fits the reference at every profile,
overruns its 4 KiB stack at `none`, which the reference's own
`profile_limit` row could not record, so D698 is amended to let it; the RV32
lanes keep limits at `none` for ten of the twelve, whose RV32 code this item
does not change.

### R16.23 — Xtensa selection

Status: complete
Depends on: R16.10

Xtensa's backend writes RISC-V-form words that its machine layer keeps in
memory (`docs/targets.md`): 414 of the firmware mandelbrot's 545
instructions in `in_set` are `l32i` and `s32i` through the frame, and the
report share is 53.5% at xtensa-esp32. An allocator over the RISC-V form
does not remove that class. This item either selects natively from the IR,
placing values as D1403 says, or records why Xtensa is left out. It takes on
`SR-1024`'s frame budget, `SR-1178`'s test of the outgoing area D1110
counts and `SR-1302`'s boot layout of the reference description.

Exit evidence: the ESP32 and ESP32-S3 images measured smaller than their
R16.10 baselines and their cycles no slower, with unchanged behavior and the
board records made again; or the reason Xtensa is left out recorded with its
measurement.

Done: Xtensa places the words of every routine without an assembly block
over the routine's own text (D1627). The emitter keeps its walk of the IR
and its RISC-V-form words and gives each scalar value and each slot no
address reaches a word of its own; the machine layer computes the words'
liveness, joins their definitions into webs and places them by linear scan
in a2-a6, which a call preserves, and a10-a15, the rest in their homes.
Before placing it folds a word set once to a number into the `mul`, `add`,
`divu` or `remu` that reads it, so a division or remainder by a power of
two is a shift or a mask, which takes the Xtensa half of `SR-1429`, now
restated for RISC-V alone; it drops what nothing reads and makes a flag
and its zero test one branch; and a comparison only its branch reads is
that branch (D1628). A routine of more than 150,000 lines, or whose text
the analysis cannot follow, is selected word by word as before. Over the
firmware set every image is smaller at every profile and both levels,
`.text` 0.37 to 0.76 of R16.10's; the report share of stack loads and
stores at xtensa-esp32 speed-auto is 11.1% against 53.5%, and the firmware
mandelbrot's `in_set` 121 instructions against 545, 30 of them stack loads
and stores against 414. On the boards every configuration runs faster: the
ESP32 0.18 to 0.68 of R16.10's cycles and the ESP32-S3 0.17 to 0.67,
mandelbrot, whose doubles are libgcc's, gaining least. The ESP32's and
ESP32-S3's RAM and boot records were made again on the rig, and both chips'
complete corpus lanes, native controls, boundaries and ABI peers pass.
`SR-1024`: the frame budget counts no saves, the window making them, and
the RISC-V save set is gone. `SR-1178`: a unit case holds a prepared
stack's check to the outgoing area, and a negative fixture a firmware entry
whose area alone exceeds the reference's stack. `SR-1302`: the measurement
reads an Xtensa image as its loader writes it, as D1359 has it, so the
reference's boot layout is measured, and an image it cannot measure is
refused naming the segment, symbol or line it met (D1629). `SR-1433` files
the frame placement leaves: a bank and a home for every word. Findings
fixed on the way: a lane's relative `--refine` was run from another
directory, so `measure.py size` failed with a traceback; it is now made
absolute where it is given; and the parser suite gave its one-file host
the firmware library only for Cortex-M. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/44846399913) and
[boards](https://github.com/701-dev/Landin/actions/runs/44849434198).

### R16.24 — The hosted backends' remaining costs

Status: complete
Depends on: R16.10

R16.10 ranked x86-64's costs as mostly not register allocation's: floats
moved through a stack slot inside loops and constants rebuilt in each
iteration, a loop's shape and the bounds check an indexed increment keeps,
`size` giving up the hot loops' registers, and the allocators' treatment of
a routine with an assembly block, which on x86-64 takes no caller-saved
register and whole-routine spans and on arm64 no slot in a register. This
takes on `SR-1268`'s SipHash round state and `R551-12`, whose atomic and barrier
lowering is taken or recorded with its measurement, and `SR-387`'s heap lock
path, which with no thread started still makes two out-of-line calls an
allocation and free.

Exit evidence: each cost taken measured lower against its R16.10 baseline,
with unchanged behavior, ABI and debugger evidence.

Done: lowering no longer marks every `public` routine exposed, which D415
had ruled out and the routine filling still did, so D339 copies and
specialization reach the library's public routines; the heap reads its
lock flag with the builtin, one load and a branch in `host_alloc` and
`host_free`, and aligns a power-of-two unit with a mask rather than two
divisions (`SR-387`): on x86-64 binary-trees 15 at speed-auto runs in 0.37
s against 0.44 and 0.927 of the instructions. Shifts that rotate are
`rol` and `ror` on x86-64 and arm64 (D1624), and SipHash-1-3 of 16 bytes
takes 730 instructions against 1,041, its round 15, all in registers;
Cortex-M divides by a constant power of two with shifts (D1626); the two
take `SR-1268`. x86-64 keeps floats in XMM registers at `size`, and loads
a float element, field, pointee or datum straight into one (D1625): at
size-auto mandelbrot executes 0.435 of its instructions and fasta and
binary-trees 0.92, and fasta 0.968 at speed-auto. Compiling the hosted set
at speed takes no longer. What stays is filed with its measurement:
`SR-1422` the nine registers x86-64 offers, `SR-1423` the assembly block's
rule, `SR-1424` float constants made in each block, `SR-1425` a loop's two
jumps, `SR-1426` the order D339 copies in, and `R551-12` keeps the bounds
check a loop's end does not name and the calls of `core/atomic`'s cells;
`SR-1427`, `SR-1428` and `SR-1429` record what the work met, and `SR-1430` the
STM32H753's binary-search, 9.7% slower at size where the RP2040 and
RP2350 run every configuration faster. Findings fixed on
the way: the public exposure above, and a dead shift kept as if it could
trap. The STM32H753's cached profile's RAM record was made again on the rig.
The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/44751439289) and
[boards](https://github.com/701-dev/Landin/actions/runs/44756840002), timing
included.

### R16.25 — RISC-V's remaining costs

Status: complete
Depends on: R16.10

After R16.21's allocation (D1503) the largest RISC-V cost is selection's
emulation of Arm's condition flags, `SR-1363`: copies into x20 and x21 before
every comparison and a carry and overflow computed for every addition, 22%
of RV64's instructions over four hosted workloads, and five registers kept
from the allocator. This takes on `SR-1363` and `SR-637`, RV32's frames
reserving a home for every scratch register a routine might save, which
R16.21 left as it was.

Exit evidence: RV64's instructions and both targets' sizes measured lower
than their R16.21 baselines, RV32's frames no larger than their saves need,
with unchanged behavior, ABI and debugger evidence and the board records
made again.

Done: D1687 copies no comparison: the branches after a check read its
operands where they are, a comparison's result is `slt`, `sltu`, `seqz`
or one float comparison, and a carry or overflow is computed only for a
checked sum, into x30, so x20, x21 and x23-x25 are offered to the
allocator. D1688 lays a routine's frame out again for the callee-saved
registers its text names, at both XLENs, which takes `SR-637` and stops
RV64 saving ten registers a routine. `SR-1429`, whose activation was this
item's start, is D1689: an unsigned division by a constant power of two
is a shift or a mask, and a remainder `rem` or `remu`. Against the base,
RV64's `.text` falls 20.5% at `none`, 26.3% at `size` and 24.3% at
`speed`, RV32's 5.9-6.2%, 9.3-10.1% and 9.9-10.8%, and RV64 executes 0.73
of its instructions at `speed`, 0.68 at `size` (fasta 0.56,
fannkuch-redux 0.59, mandelbrot 0.71, binary-trees 0.75 at `speed`); the
lines naming the old flag registers fall from 22% to 1.1-1.4%, now held
values. On the ESP32-C3, ESP32-C5 and Pico 2's Hazard3 all 162 timed
configurations are faster, the integer workloads by 25-34% at
speed-auto, SipHash by 15% and mandelbrot by 2%, and their six records
were made again. The RV64 fixtures under QEMU, the RV32 lanes and the
stack report pass; three corpus programs now fit the RV32 lanes at
`none`, and their D698 limits are removed. Found on the way and fixed: a
first draft computed a checked sum's carry into the register the sum was
held in, which `Holds` cannot see, since a write after an operation's
own result at its position looks like the result's; the measurement's
oracles caught it, and selection's temporaries are now never offered.
Filed: `SR-1468`, an `if`'s comparison computed into a register before its
branch; `SR-1465`-`SR-1467` record the friction met.

### R16.26 — The library's costs

Status: complete
Depends on: R16.10

R16.10 measured costs the library imposes rather than code generation: a
`list` grown by allocate and copy where the text builder grows by `resize`
(`SR-275`), and on Cortex-M0 `text.format` against `text.append` and
`core/mem`'s byte loops (`SR-1023`), with the erased table, `diag.stream`
and `core/README.md`'s Cortex-M size rows not yet measured. This takes on
`SR-275` and `SR-1023`.

Exit evidence: each cost measured, and either lowered against its R16.10
baseline or recorded with its measurement, with the counter fixtures it
changes re-decided.

Done: D1727 grows a storage that holds a block through one call to the
provider's `resize`, so `hosted/heap` moves a large list's pages rather
than copying its bytes: R16.10's 4,000 appends of 64 KiB on x86-64 take
190 ms through `vec.append_bytes` against 383 ms at the base, with 12
`mremap` calls instead of 12 `mremap`, 13 `mmap` and 13 `munmap`, and the
growing builder's 163 ms; an append of the list's own bytes reads them at
the same offset in the grown block (D1122 amended), so no image links two
ways of growing; this takes `SR-275`. A growth through
`core/fault`'s injector is now one attempt and one success, and the
fourteen fixtures and the derived containers' workload that pinned its
counters were rewritten for it; one fixture's provider, which only moved
on `resize`, now grows in place first, as the concept now says a provider
that can should. `SR-1023`'s costs, measured again at its
configurations after the register allocation work, had already fallen:
the format line is 7,020 bytes and 3,889 instructions against 4,480 and
2,259 through `append`, and the byte loops execute 35 instructions a byte
at speed-auto, not 118. Word loops would take 10 instructions a byte on a
4 KiB copy at 1.8 KB more flash, but a program copying short text runs 17%
more instructions with them, so firmware keeps its byte loops, recorded
with these figures in `core/mem/blocks.ldn`. An erased table links only
the entries something projects, and `diag.stream` adds 3.2 KB and 1,000
instructions to the four writes of one note, most of it the decimal
position; recorded. Every Cortex-M size in `core/README.md` was measured
again and corrected, about half what it said, and so were the corpus
records of `runtime/network-addresses`, which now fits at size/auto, and
`runtime/library-map-reserve-rollback`, which fits at size/auto and runs;
this takes `SR-1023`. The k-nucleotide shape's map probe, 2.5 M 12-mers
counted in a `u64` map, takes 2.45 s on x86-64, 39% in `rehash`, 27% in
`locate` and 8% in SipHash, `locate`'s time on the loads after its bucket
and key misses: the map's layout rather than its instructions, recorded in
`compiler/tests/measure/findings.md` for the port. Found on the way and
fixed: the Cortex-M lane's "unreviewed counterpart change" now says how a
counterpart case is made from its hosted fixture.

### R16.27 — Cortex-M's remaining selection

Status: complete
Depends on: R16.10

R16.22 left where its allocation found them the Cortex-M values it does not
hold, eight-byte integers and the floats a unit computes, and the Thumb-2
levels' own registers and forms: SipHash and mandelbrot still spend about
two fifths of their instructions on homes, and r8, r10 and r12 hold nothing.
This takes on `SR-581`'s high registers, `SR-582`'s CBZ and CBNZ, `SR-583`'s
bitfield instructions, `SR-596`'s float selection in VFP registers, `SR-869`'s
short `u64` routines on armv6-m and `SR-231`'s atom `match` arms, and `SR-1430`, the STM32H753's binary-search and merge-sort running
more cycles after R16.24 while the M33 ran them faster: the cause found and
the configurations no slower than R16.22's figures, or the cause recorded
with its measurement.

Exit evidence: each cost taken measured lower than its R16.10 baseline and
R16.22's figures, the cycles on the boards no slower, with unchanged
behavior, ABI and debugger evidence.

Done: with a float unit Cortex-M holds floats in d0-d15 (D1771), which
takes `SR-596`: on the AN500 description the firmware mandelbrot at
speed executes 649,506 instructions under QEMU against 4,117,064, and on
the STM32H753 runs in 1,775,748 cycles against 9,119,914. The Thumb-2
levels' speed holds values in r12, r8 and r10 (D1772, `SR-581`), a test
against zero is CBZ or CBNZ (D1768, `SR-582`) and a packed field UBFX and
BFI (D1773, `SR-583`). At every level a word constant is made where it is
read, as an immediate where the operation has one (D1767), a frame part
and a slot are read and written in place (D1769), integer conversions
within a word take one comparison (D1770) and moves that change nothing
go (D1774). Over the firmware set the executed instructions fall to 0.851
of the base at armv7-m speed and 0.857 at size, 0.897 and 0.863 at
armv6-m, and `.text` 7.5-9.0% and 5.6-6.1%. On the boards every `size`
and `speed` configuration is faster, the RP2040's by 0.918 and 0.894 at
the geometric mean, the RP2350's 0.847 and 0.844, and the STM32H753's
binary-search 2,067 cycles at speed and 2,496 at size, merge-sort 6,440,
all below R16.22's figures. `SR-1430`'s cause was found on that board:
from uncached AXI SRAM the M7 times a home's load by its distance from
the store before it, so `none`'s mandelbrot ran 15.6% slower with its
float homes read straight from sp and 2.2% faster than the base with the
two address instructions between them that D1771 keeps at `none`;
`SR-1430` is taken. That spacing leaves binary-search and SipHash at
`none` on the STM32H753 4.9% and 0.9% slower, recorded as `SR-1508`. `SR-869`'s
`divisor` is 924 bytes and `frame_bits` 210, still the eight-byte pairs,
and `SR-231`'s `failure.words` 1,132 bytes; both are kept with these
figures, and `compiler/tests/measure/findings.md` lists what is left with
what each measured. The RP2040, RP2350 (Arm) and STM32H753 records were
made again on the rig. Found on the way and fixed: a leaf saving d8-d15
had no restore, which no routine needed before. `SR-1505`-`SR-1507` record
the friction met: no command builds and counts one Cortex-M fixture,
`measure.py size`'s unexplained `--environment`, and a silent fallback
of the recorded-writes allocation. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/44925345364) and
[boards](https://github.com/701-dev/Landin/actions/runs/44928110636),
timing included.

### R16.28 — x86-64's code from R16.24's list

Status: complete
Depends on: R16.10

What R16.24 measured on x86-64 and left: `SR-1422`'s nine allocatable
registers, `SR-1424`'s float constants made again in every block, `SR-1425`'s
two jumps a loop iteration and the unreachable `jmp` after a branch,
`SR-1426`'s D339 copying no routine that received a copy, and `SR-1427`'s
build report that does not say which calls `--optimize speed` copied and
why the rest stayed calls.
Exit evidence: each cost taken measured lower than its R16.10 and R16.24
figures, no other combination over its own, and the build report naming
the copies.

Done: x86-64 offers `%r10` and `%r11` where selection does not write them
(D2088, `SR-1422`) and reads float constants from a read-only pool (D2092,
`SR-1424`); every hosted target lays a loop out tested at its foot and
emits no block that only jumps on (D2096, `SR-1425`); D339 weighs a routine
without loop as it will run, its scalar slots' loads and stores free, and
a routine with a loop as before (D2100, `SR-1426`), so the heap's
`align_up` carries its mask and is copied; and the build report's `copies`
names every call the inliner considered and the rule that copied or kept
it (D2101, `SR-1427`), which found that the weight, not a received copy,
kept `align_up` a call. Against the base, x86-64 at speed executes 10.2%
fewer instructions on fannkuch-redux, 12.1% on mandelbrot, 12.2% on fasta,
7.5% on reverse-complement, 3.9% on binary-trees, 6.5% on the fibre
switches, 4.5% on a SHA-256 of 64 MiB (8.50 G against gcc's 4.56 G) and
11.4% on SipHash-1-3, and at size 1.0% to 14.6% fewer. Every image's
`.text` is smaller at size; at speed, where more is copied,
fannkuch-redux's, reverse-complement's and binary-trees' grow 0.1% to 0.3%. On arm64 the loop
layout runs SipHash, SHA-256 and fannkuch-redux 3% to 5% fewer. Copying
every small routine with a loop cost fannkuch-redux 3% to 7% more cycles
for fewer instructions, which is why loops keep D339's weight. What stays
is filed: `SR-1650` the slot placement that leaves SHA-256's words in the
frame, `SR-1654` the gain the loop rule gives up, `SR-1655` loop-invariant
values, and `SR-1651` to `SR-1653` what the work met. The candidate passed
its [gate](https://github.com/701-dev/Landin/actions/runs/45078465564) on
the window's branch; it reaches main with the window.

### R16.29 — The small targets' remaining code

Status: complete
Depends on: R16.10

What the Cortex-M, RISC-V and Xtensa items left: `SR-231`'s atom `match`
re-testing its subject at every arm, `SR-869`'s short `u64` routines on
armv6-m, `SR-1433`'s Xtensa frame still reserving the logical-word bank,
`SR-1468`'s `slt` then `bnez` where one `blt` would do, `R551-12`'s bounds
checks and `core/atomic`'s cell calls, and `SR-1578`'s lost backend case for
a Cortex-M `Range_Check` with a bound at one edge; with the tools those
items lacked, `SR-1505`'s command that builds one Cortex-M fixture at a
chosen level and description and counts it, and `SR-1507`'s report of a
routine that kept its first emission.
Exit evidence: each cost taken measured lower than its R16.10 baseline and
the last item's figures, the cycles on the boards no slower, the backend
case restored, and the two tools documented where the measurement recipe
is.

Done: Cortex-M makes an eight-byte constant or widening in the pair that
reads it (D2120), tests nothing a constant or an earlier test settled
(D2121), keeps a value a register still holds rather than reloading it
(D2122) and reads a framed routine's parameters from sp (D2123): SipHash
at armv6-m size executes 31% fewer instructions, the firmware set's
`.text` at size is 6.0% smaller at armv6-m and 9.1% at the Thumb-2
levels, and `runtime/core-text-format` now runs in the 32 KiB reference.
`SR-869`'s `divisor` is 548 bytes and `frame_bits` 178, short of its
completion; it is kept with what remains, a held pair saving only the
stores it removes on Thumb-1. The Xtensa frame is laid out after
placement (D2116, `SR-1433`): the deepest call chain at esp32 speed falls
from 800 to 384 bytes up to 2,240 to 752, every image smaller. RISC-V
branches on a comparison's operands and RISC-V and Xtensa fall through
to a branch's next block (D2112, D2113, `SR-1468`): RV64 executes 3.4%
fewer instructions and its `.text` is 2.0% smaller, RV32's 1.8% and
Xtensa's 0.55%. A refused recorded-writes allocation is allocated again
over every emission's writes and the build report names any that keeps
its homes (D2108, `SR-1507`), placing the twelve corpus routines that
fell back on r6. A loop's end that is a length less one bounds its index
(D2109): fasta on x86-64 executes 9.9% fewer instructions; `R551-12` is
kept for `core/atomic`'s cell calls, which follow how D339 copies.
`SR-1578`'s case returns built from IR, and `measure.py count` builds and
counts a fixture at a chosen level, objective and description
(`SR-1505`), documented in `docs/measurement.md`. `SR-231` is retired as
not worth an IR terminator, which the maintainer confirmed on 2026-11-25:
the atom `match` chain tests its subject once and spends 6 bytes an arm, a table about 4, about 56 bytes over
`failure.words`. `compiler/tests/measure/findings.md` has each figure.
Fixed on the way: `measure.py compare` takes the directory `size` writes
(met by two streams). `SR-1660` files a copied `refine` that cannot
find its library, which two streams met. What is left on these targets
is `SR-869`'s pairs and frame record, forwarding blocks on RISC-V and
Xtensa, and the `match` table of constant results: none measured large
enough for another item of its own. Every board's records were made
again on the rig, and the boards are faster: the geometric mean of the
cycles that moved is 0.890 on the RP2040, 0.893 on the RP2350 and 0.921
on its Hazard3, 0.896 on the STM32H753, 0.925 and 0.934 on the ESP32-C3
and C5 and 0.895 and 0.900 on the ESP32 and S3, SipHash at speed down to
0.601. Twelve configurations on the STM32H753 are slower, the sieve at
speed by 14.5%, where one routine's shorter entry moves the unchanged
loops after it; `SR-1661` records it. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45088026461), and
the window's head that holds it its
[gate](https://github.com/701-dev/Landin/actions/runs/45096482875) and
[boards](https://github.com/701-dev/Landin/actions/runs/45096506024),
every port and its cycles.

### R16.30 — Loops that keep their values in registers

Status: complete
Depends on: R16.10

What R16.28 left on the hosted targets, the largest cost measured there:
`SR-1650`'s x86-64 slot placement that ignores the pressure inside an
interval, so SHA-256's round keeps two of its eight words and its bound in
the frame (8.50 G instructions against gcc's 4.56 G), and `SR-1655`'s
loop-invariant values remade every iteration, mandelbrot's `4.0` among
them; with the tool those measurements lacked, `SR-1652`'s `measure.py
count` for the hosted Linux targets.
Exit evidence: SHA-256 and mandelbrot measured lower than R16.28's
figures on x86-64 and arm64, no other combination over its own, and the
counting documented in `docs/measurement.md`.

Done: x86-64 reads a value without a register where its one use lies
(D2156), makes a stored value in its slot's register (D2157), adds into
a third register with `lea` (D2158) and gives float slots XMM1-XMM7 over
call-free intervals (D2159); arm64 makes a stored value in its slot's
register (D2164) and complements a 32-bit value in its `w` view (D2165);
a slot's one constant store reaches the loads it dominates (D2148), and
on hosted targets a loop's float constants, invariant arithmetic and the
addresses of arrays it indexes are made once before it, within a budget
of registers (D2149, D2150, `SR-1655`). Against the item's base, at
speed, x86-64 executes 8.7% fewer instructions on SHA-256 of 64 MiB
(8.50 G to 7.76 G; gcc's 4.56 G), whose round fell from 58 to 48
instructions, 8.1% on mandelbrot, 11.4% on reverse-complement and 0.3%
to 3.9% on the rest; at size 0.4% to 13.4% fewer. arm64 under QEMU
executes 23.0% fewer on mandelbrot, 11.7% on SHA-256, 13.0% on fasta,
12.0% on SipHash-1-3, 9.5% on fannkuch-redux and 0.7% to 4.8% on the
rest; RV64's measured workloads 1.75% fewer at speed. Every hosted image's
`.text` is smaller; firmware moves by a few bytes, every board's records were made again on the rig, and the boards' cycles hold but for the STM32H753's SipHash, 4.1% slower at speed and 6.7% faster at size for the same instructions, where a shorter `main` moves its loop (`SR-1661`). `measure.py count`
counts `linux-x86-64` and `linux-arm64` programs and builds hosted
fixtures, with `--library` for a copied compiler (`SR-1652`), and
`debug.sh --help` and `dev-test.sh --help` say which runs a debugger
(`SR-1651`). `SR-1650`'s pressure-weighing placement measured no gain
once its cost was taken this way; Q-204 asks whether to retire it.
`SR-1680` files the checks SHA-256's schedule and load loops still spend
on their own index, the largest cost left against gcc, and `SR-1681`
D2164 for RISC-V and Cortex-M, whose recorded-writes plan refused a
direct port. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45151343160) and
[boards](https://github.com/701-dev/Landin/actions/runs/45156048985).

### R16.31 — A loop's index proves its own checks

Status: complete
Depends on: R16.10

What R16.30 left as the largest cost against gcc on the hosted targets:
`SR-1680`'s checks on a loop's own index, which its head's comparison
already bounds. SHA-256's message schedule subtracts constants from `t`
and indexes with the results, its load loop indexes `4 * t + k`, and each
subtraction, multiplication, addition and bounds check is still made:
960 + 2,112 of about 7,400 x86-64 instructions a block, 7.76 G on 64 MiB
against gcc's 4.56 G.
Exit evidence: SHA-256's schedule and load loops measured without the
checks their index's range proves, its instructions lower than R16.30's
figures on x86-64 and arm64, and no other combination over its own.

Done: a checked `x + k`, `x - k` or `x * k` for a constant carries its
operand's bounds, a multiplication by a constant is proved when both
moved bounds fit, and a counted slot, stored with a first value and
stepped by its own content plus a constant, is never below the first
value, the proofs resting on it applied once the walk has seen that the
step cannot wrap (D2207, `SR-1680`); x86-64 selects a product so proved
as `imul` rather than `mul` (D2208). SHA-256's schedule keeps no check,
31 x86-64 instructions an iteration where it spent 44, and its load loop
none but the slice's own length, which is dynamic. Against the item's
base, at speed, x86-64 executes 11.0% fewer instructions on SHA-256 of
64 MiB (7.76 G to 6.90 G; gcc's 4.56 G) and 9.1% at size; arm64 under
QEMU 12.0% fewer at speed and 8.8% at size; binary-trees 0.3% fewer on
both, reverse-complement 0.2% on x86-64, every other hosted program the
same, every image's `.text` smaller and every output the same. What
SHA-256 still spends against gcc is selection rather than checks: `SR-1704`
files the index offsets x86-64 makes in registers rather than in the
address's displacement and the four products of one `4 * t`. Q-204 is
answered: `SR-1650` stays open until it is solved. Firmware moved only on
the STM32H753 and the ESP32-C3 and C5; every board's records were made
again on the rig, and all 432 board configurations' cycles stayed within
tolerance. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45184619163) and
[boards](https://github.com/701-dev/Landin/actions/runs/45192092129).

### R16.32 — Time the STM32H753 from its tightly coupled memories

Status: complete
Depends on: R16.10

`SR-1661`'s slowdowns, measured to their cause: the timing image's RAM
layout puts the STM32H753's text, data and stack in uncached AXI SRAM,
where the same code moved 2 bytes at a time runs the sieve at speed in
7,317 to 10,652 cycles and SipHash in 510,115 to 541,009, with a period
of 32 bytes, and a load soon after a store to the stack stalls. With
text in ITCM, where the board's own description boots it, and data, BSS
and stack in DTCM, the range falls under 0.6% and nine of the ten
recorded slowdowns are gains or equal, the tenth +0.45%. The maintainer
chose this layout for the board's timing runs on 2026-11-23.
Exit evidence: the STM32H753's timing images placed in ITCM and DTCM,
its cycle baselines recorded again on the rig, its sieve and
binary-search at speed no slower than their R16.27 figures, and why this
port's placement differs from the RAM layout's default said in
`docs/measurement.md`.

Done: `timing.py build` links the STM32H753's timing images with
refine's derived RAM script, text and read-only data moved to the ITCM
past its first eight bytes and data, BSS and stack to the DTCM, the
vectors left where D546's contract fixes them (D2227); `timing.py
noise` keeps the boards a study does not cover, and `timing.py images`
bundles hand-made ELF files for the rig (`SR-1715`). Recorded again on the
rig, every one of the board's 54 configurations is faster: at speed by
46.0% to 52.7% but mandelbrot's 2.1%, the sieve 10,646 to 5,261 cycles
and binary-search 1,787 to 918, against R16.27's 9,295 and 1,737; at
size by 42.5% to 51.2% but mandelbrot's 2.9%; at `none` by 23.3% to
42.3%. Its noise study, made again from the TCMs, keeps the port's
tolerance of 0.5% and 40 cycles. `SR-1661` and `SR-1715` are taken, and
`SR-1714`, kept, comes from the measurement that found the cause; `SR-1716` files
the contract's acceptance of text at address zero, met on the way. The
candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45211342807) and
[boards](https://github.com/701-dev/Landin/actions/runs/45217192089).

### R16.33 — Element addresses and products by a constant

Status: complete
Depends on: R16.10

What R16.31 left as SHA-256's largest cost against gcc on the hosted
targets, now selection rather than checks: `SR-1704`'s index offsets
made in registers of their own rather than in the address's
displacement, the same `4 * t` made four times in one block, and a
multiplication by a power of two made as a product rather than a shift
or a scaled index. The schedule spends 31 x86-64 instructions an
iteration where about 23 would do, the load loop more; 6.90 G on 64 MiB
against gcc's 4.56 G.
Exit evidence: SHA-256's schedule and load loops measured with each
constant offset in the address and each `4 * t` made once and scaled or
shifted, its instructions lower than R16.31's figures on x86-64 and
arm64, and no other combination over its own.

Done: the simplifier moves a constant left operand of a commutative
integer operation to the right (D2247) and numbers equal integer
constants as one class without replacing them (D2248), so SHA-256's four
`4 * t` are one product. x86-64 puts an index's constant offset in the
access's displacement (D2252), as it now does a field behind an address
slot in its home (D2254), compares and scales a slice edge where it
lives (D2250) and does not widen a byte it loaded again (D2249); a proved
product by a power of two is `shl` or `lea` on x86-64 and `lsl` on arm64
(D2251), and arm64 makes a conversion in the register its operand dies
in (D2253). arm64 has no address with both a register index and a
displacement, so its schedule keeps a `sub` before each load (`SR-1704`).
SHA-256's schedule is 23 x86-64 instructions an iteration where it was
31, and its load loop 25 where it was 52. Against the item's base, at
speed, x86-64 executes 12.7% fewer instructions on SHA-256 of 64 MiB
(6.90 G to 6.03 G; gcc's 4.56 G), 9.7% on reverse-complement, 8.0% on
SipHash-1-3, 6.2% on fasta, 2.3% on fibres, 1.3% on fannkuch-redux and
0.03% to 0.15% on the rest; arm64 under QEMU 3.7% on reverse-complement,
3.5% on SHA-256, 2.8% on SipHash-1-3, 1.8% on binary-trees, 1.6% on
fibres and up to 0.1% on the rest. At size x86-64 executes 0.03% to
10.6% fewer and arm64 up to 2.5%. Every hosted image's `.text` is
smaller and every output the same; RV64 executes fewer instructions on
every workload, and Cortex-M0's one firmware workload 0.6% fewer. Every
board's records were made again on the rig. Of the boards' 432 cycle
configurations, 390 held within tolerance and 36 ran faster, fannkuch-redux
by 0.25% to 2.4%. At speed it ran 0.64% slower on the RP2350's M33 and
0.63% on its Hazard3 with two fewer instructions: its flip loop's 32-bit
head and call moved to halfword addresses. `SR-1726` files that alignment.
The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45252688704) and
[boards](https://github.com/701-dev/Landin/actions/runs/45259337256).

### R16.34 — Stored values in their slots' registers on RISC-V and Cortex-M

Status: complete
Depends on: R16.10

What R16.33 named as the next cost on the firmware and RISC-V targets:
`SR-1681`'s stored value, which arm64 (D2164) and x86-64 (D2157) make in
its slot's register and RISC-V and Cortex-M still make in a register of
its own and move. On arm64 the rule alone took 5.5% to 14% off every
hosted workload at speed; a direct port to RISC-V's recorded-writes
allocator made RV64 execute 7% to 110% more instructions, because the
plan's check refused the value's write inside the slot's interval and
the routine fell back to its homes (D1503, D2108). Beside it, since
every board's records are made again either way, `SR-1726`'s placement:
on the RP2350, whose M33 and Hazard3 fetch from SRAM without a cache,
R16.33's two fewer instructions moved fannkuch-redux's flip loop's 32-bit
head and call to halfword addresses and it ran 0.64% and 0.63% slower at
speed.
Exit evidence: RV64, RV32 and Cortex-M make a stored value in its slot's
register with the plan's check accepting it, RV64's instructions at speed
and the boards' cycles lower than R16.33's figures; at speed on Thumb-2
and compressed RV32 a loop's head at a word address, padded only where
the padding is not executed, the RP2350's fannkuch-redux no slower than
before R16.33; and no other combination over its own.

Done: at speed RISC-V, at either XLEN, and Cortex-M make a value whose
last use stores it into a slot held in a register in that register, and
the recorded-writes check takes the value's own write as the slot's new
contents, and lets it meet a value dying there, refusing every other write
(D2307, `SR-1681`). At speed Thumb-2 and RV32 start a loop's head on a
word where the instruction before it does not fall through, the padding
never executed (D2308, `SR-1726`), with x86-64's loop-head finder now
shared from `Landin.Backend.Placement`; and RV32 settles its jumps per
routine as RV64 does where the firmware profile does not bound them
(D2309), which every RV32 board's profile does not. Against the item's
base, at speed, RV64 under QEMU executes 6.4% fewer instructions on
SipHash-1-3, 6.1% on mandelbrot, 4.5% on fasta, 3.3% on fannkuch-redux,
1.3% on SHA-256 and 0.2% to 0.8% on the rest, every output the same; the
Cortex-M lanes 0.2% to 6.3% fewer at Thumb-2 levels, 12.2% on mandelbrot
with a float unit and up to 5.1% at Armv6-M; `size` and `none` are
unchanged, and every speed image's `.text` 0.1% to 1.4% smaller. Every
board's records were made again on the rig. Of the boards' 432 cycle
configurations, 110 ran faster and one slower: the Hazard3 14.6% to 26.0%
on binary-search, merge-sort, the sieve and fannkuch-redux at every
objective, 2.8% to 5.8% on SipHash and 0.3% to 0.8% on mandelbrot; the
ESP32-C3 and C5 0.4% to 4.1%; the
RP2040 0.4% to 4.0%; the RP2350's M33 0.5% to 4.4%, fannkuch-redux 3.1%,
below its figure before R16.33; and the STM32H753 1.5% to 8.8% but for
SipHash, 1.29% slower for fewer instructions, which placement alone moves
by 1.2% from the TCMs (`SR-1758`). `SR-1757` files firmware's block
order, which leaves most firmware loop heads fallen into. The merged
candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45335016031) and
[boards](https://github.com/701-dev/Landin/actions/runs/45338343665).

### R16.35 — What SHA-256 still costs on x86-64

Status: complete
Depends on: R16.10

What R16.33 left as SHA-256's largest cost against gcc on x86-64, and
what R16.34 did not touch: SHA-256 of 64 MiB executes 6.03 G instructions
at speed against gcc 16.1 `-O2`'s 4.56 G. `SR-1650` names the
compression round, which keeps the word `h` in the frame because slot
placement gives a slot a register over its whole interval without
counting the registers the values inside it still need; R16.30 found
that a register for `h` alone saves two memory accesses a round and no
instruction (Q-204). Measured first, then taken where the instructions
are: the round, the message schedule and load loops, and the program's
own work on each byte.
Exit evidence: SHA-256 at speed on x86-64 executing more than 5% fewer
instructions than at the item's base, each cost it takes measured, the
round's against `SR-1650`'s completion, and no other combination over
its own.

Done: SHA-256's round already executes 48 x86-64 instructions, gcc's
own count; the rest of what the program spent over gcc was its schedule
and load loops, which gcc vectorizes, and its own work on each byte. A
checked integer conversion is proved when its operand's bounds lie in
the result's range (D2367), so `u8(x & 0xff)` converts unchecked; a load
of a slot stored once from another slot stored once stands for that
slot (D2368), so `for i in usize(0)..<lenof bytes` bounds `bytes[i]`
when scalar replacement split the slice from a call's result; and
x86-64 narrows an unchecked integer in its own register (D2369). The
program's byte loop fell from 14 x86-64 instructions to 8. Against the
item's base, at speed, x86-64 executes 6.7% fewer instructions on
SHA-256 of 64 MiB (6.03 G to 5.63 G; gcc's 4.56 G) and 0.7% on
SipHash-1-3, arm64 under QEMU 6.0% and 0.5%, and the rest within
0.001%; at size SHA-256 3.5% on x86-64 and 2.5% on arm64. Every hosted
image's `.text` is smaller and every output the same. `SR-1650` stays
open: its `h` needs a twelfth register, the round holding nine slots and
three temporaries at once where x86-64 offers eleven, and giving every
u32 slot `%r8` and `%r9` made SHA-256 23% worse. `SR-1787` files the
round's majority and choice identities, gcc's, which need the
simplification to make an instruction of its own, and `SR-1788` a slice
element's address not folded into its store; `SR-1789` the Windows
debugger session's stall, met once in the item's gate. The STM32H753's, the
ESP32-C3's, the ESP32-C5's, the ESP32's and the ESP32-S3's records were
made again on the rig. Of the boards' 432 cycle configurations, 78 ran
changed images, all within tolerance: 75 ran 0.01% to 0.76% faster,
binary-search most, and the ESP32-C5's SipHash at size 0.08% slower; the
ESP32-C3's SipHash, which its RAM layout cannot time, keeps that limit
with an instruction segment 16 to 24 bytes smaller.
The merged candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45400339063) and
[boards](https://github.com/701-dev/Landin/actions/runs/45406894479).

### R16.36 — Firmware loops tested at their foot

Status: complete
Depends on: R16.10

`SR-1757`: Cortex-M, RV32 and Xtensa keep lowering's block order, since
D2096 runs `Landin.IR.Layout` for hosted targets alone, so each iteration
of a firmware loop jumps to its step and the step jumps back to the test
at its head, and D2308's word alignment, which pads only a head nothing
falls into, reaches few firmware loops. On x86-64 the hosted layout took
0.5% to 8.9% off every workload at speed. The item lays firmware loops
out tested at their foot where that pays, at `size` and `speed`, and
measures it over the Cortex-M lanes' instructions, every board's cycles
and every firmware image's size.
Exit evidence: a benchmark program executing more than 5% fewer
instructions on a Cortex-M lane, or taking more than 5% fewer cycles on a
board, than at the item's base; every program's instructions, cycles and
image size reported against that base; and no other combination over its
own.

Done: `Landin.IR.Layout` lays out every target's blocks at `size` and
`speed` (D2408), so Cortex-M, RV32 and Xtensa test a loop at its foot and
emit no block that only jumps on, and D2308 puts the head a foot test
branches back to on a word. ARMv6-M's images grew by up to 1.3% at `size`
until an edge within B's reach took B over the inverted branch in place
of a long jump through r7 (D2407). Against the item's base, at `speed`,
the Cortex-M lanes execute 9.6% fewer instructions on the sieve at
ARMv7-M, 4.5% on binary search, 1.9% on merge sort, 1.2% on
fannkuch-redux, 0.3% on SipHash and 0.2% on mandelbrot (4.7% with the
double-precision unit), and ARMv6-M 6.7%, 3.2%, 2.1%, 1.2%, 0.2% and
0.0%; every firmware image at `size` and `speed` is smaller, Thumb-2 by
0.6% to 5.0%, ARMv6-M 0.6% to 5.4%, RV32 0.2% to 1.9% and Xtensa 0.4% to
1.1%, and `none` is unchanged but for ARMv6-M's B. Of the boards' 432
cycle configurations 240 moved: at `speed` the sieve takes 6.7% to 18.7%
fewer cycles, the ESP32's most, binary search 3.0% to 16.3%, merge sort
2.5% to 11.1% but on the STM32H753, fannkuch-redux up to 3.7% and SipHash
up to 2.6% fewer.
21 are slower: the ESP32's and ESP32-S3's fannkuch-redux by 1.1%, which
`SR-1807` files, the STM32H753's SipHash at `speed` by 1.3%, the
placement `SR-1758` keeps, and the ESP32-C3's and the Hazard3's
mandelbrot at `size` by 0.3%. Every board's RAM and boot records were made
again on the rig, and the cycle, size and instruction baselines recorded.
The smaller images run `runtime/map-seed-spreads-chosen-keys` on Cortex-M0
at every profile and on RV32 at `size` and `speed`, where it had
overflowed. `SR-1757` is taken. The merged candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45466768478) and
[boards](https://github.com/701-dev/Landin/actions/runs/45472956351).

### R16.37 — Identities that make an instruction

Status: complete
Depends on: R16.10

`SR-1787`: SHA-256's round on x86-64 executes 48 instructions, gcc 16.1
`-O2`'s count, but gcc writes the majority `(a & b) ^ (a & c) ^ (b & c)`
as `(a & (b ^ c)) ^ (b & c)` and could write the choice `(e & f) ^ (~e &
g)` as `(e & (f ^ g)) ^ g`, about 6.8% of SHA-256 of 64 MiB at speed.
Both identities need a value the source never computed, and
`Landin.IR.Simplification` only rewrites an instruction in place. The
item lets the simplification make an instruction where an identity needs
one, applies the two identities on every target, and measures every
benchmark program against its base.
Exit evidence: SHA-256 at speed on x86-64 executing more than 5% fewer
instructions than at the item's base, its round measured against gcc's;
every program's instructions and image size reported against that base;
and no other combination over its own.

Done: `Landin.IR.Identities`, simplification's last step, rewrites
`(x & y) ^ (x & z)`, and the same with `|`, as `x & (y ^ z)`, and the
choice `(x & y) ^ (~x & z)` as `(x & (y ^ z)) ^ z`, on every target; the
choice's new AND is inserted by the arena rebuild, which now takes
instructions to place before those it keeps (D2447). Those two took 4.8%
off SHA-256 at speed, four instructions a round where `SR-1787`
estimated six, so two rotations joined by a bitwise operation now turn
one chain, `rotl(rotl(a, m - n) op b, n)`, which x86-64's two-address
code copies once where it copied three times (D2448). Against the
item's base, at speed, SHA-256 of 64 MiB executes 11.3% fewer x86-64
instructions (5.63 G to 4.99 G; gcc 16.1 `-O2` 4.56 G) and 2.6% fewer
on arm64 under QEMU, at size 7.7% and 1.7%; its round is 40 x86-64
instructions to gcc's 48. Every other benchmark program executes within
0.001% of its base, and every output is the same. No measured hosted or
firmware image changed, so no size, instruction or cycle baseline and no
board record was made again. `SR-1787` is taken; `SR-1827` and
`SR-1828` file what R16.36 met timing boards by hand, one run where the
gate takes three and the RP2350's boot check needed first. The
candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45496244601) and
[boards](https://github.com/701-dev/Landin/actions/runs/45502295184).

### R16.38 — A growing arena for binary-trees

Status: complete
Depends on: R16.10

`SR-1432`: binary-trees at depth 21 takes 2.4 times C's time on x86-64
at speed, and the cost is its allocator, not code generation. A
`core/region` asks the heap for every node, writes a ledger record of it
and frees each node back at `release`. At depth 18 the port executes
46.4 G instructions in 11.7 G cycles; the same program with each tree
in a `core/arena` over one heap block sized for its depth executes
20.6 G in 5.1 G cycles, with the same output. No allocator in the
library both grows and bump-allocates (`SR-1412`), and a port that sizes
each tree's block from its depth knows more than a program usually
does. The item adds an allocator that bump-allocates from blocks it
takes from a parent, grows by taking another, and gives them back when
it is released through its handle. It puts the port on that allocator
and measures every benchmark program against its base.
Exit evidence: binary-trees at speed on x86-64 executing more than 5%
fewer instructions than at the item's base, measured on arm64 as well;
`docs/benchmarks.md`'s binary-trees figures measured again; every
program's instructions and image size reported against that base; and
no other combination over its own.

Done: `core/zone` (D2449) takes blocks from a parent, each twice as
large as the one before from 1024 bytes less the parent's two-word
header, or just large enough when the request is larger or the parent
refuses the next, and hands out the newest block's bytes in order;
`zone.reset` gives every allocation back through the handle and every
block but the newest to the parent, and `zone.release` gives every block
back. binary-trees takes its stretch tree, its long-lived tree and its
rounds each from a zone over the heap, resetting the rounds' zone after
each tree. Against the item's base it executes 54.8% fewer x86-64
instructions at speed at depth 15 and 58.6% at size, 56.7% and 62.6% on
arm64 under QEMU, and 61.6% and 65.7% on RV64; at depth 21 it runs in
12.8 seconds against 32.4, 0.85 of C's time where it took 2.18, at 128
MB peak against 385. Its image is 0.6% to 1.6% larger, no other
workload's image changed, and every output is the same.
`docs/benchmarks.md` measures it again. `SR-1432` is taken; `SR-1412`
keeps the region's silent single free; Q-274 asks whether the module's
name is `core/zone`, `SR-1829` files the formatting case no
step for a new module names, and `SR-1830` the Debian packages the
embedded tools fetch from a pool that drops superseded versions. The
merged candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45543519666) and
[boards](https://github.com/701-dev/Landin/actions/runs/45547023934).

### R16.39 — An index counted down proves its own checks

Status: complete
Depends on: R16.10

reverse-complement spends 70% of its x86-64 instructions at speed in
`write_reversed`, which walks a sequence from its end, `while at > 0 do
dec at` reading `sequence[at]` from `at = lenof sequence`: 7.10 G on
fasta 25,000,000's output against C's 2.10 G. D2207's counted slot
bounds only an index that counts up, so each byte still pays a bounds
check and a reload of the length it compares with, three of the loop's
sixteen instructions. No open row names the cost. The item proves an
index counted down from a length below that length, and leaves unloaded
a length no remaining check reads.
Exit evidence: reverse-complement at speed on x86-64 executing more than
5% fewer instructions than at the item's base, measured on arm64 as
well; every benchmark program's instructions and image size reported
against that base; and no other combination over its own.

Done: a slot stored with a first value and stepped by its own load less
a constant counts down and is never above that first value, so a
checked `x - k` of its load is below a length the first value names,
the proof waiting for the walk to see the step, as D2207's do (D2491);
x86-64 makes no load of a length only proved checks name (D2492).
reverse-complement keeps no check in its byte loop: against the item's
base under QEMU it executes 12.4% fewer x86-64 instructions at speed
and 12.7% at size, 7.0% and 5.5% on arm64, and 2.5% and 2.0% on RV64;
fasta 4.1% fewer at x86-64 size, every other hosted program within
0.2%, every output the same. Every image's code and data are the same
size or smaller; FreeBSD's reverse-complement at speed is 28 and 16
bytes larger in all, its RELRO padding growing by more than its text
shrinks. Choosing the subject, nested copies of the allocator chain gave
binary-trees under 3%, and a call's failure status, sealed and its test
fused into the branch, 3.9%; `SR-1861` files the second. The merged
candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45708189957) and
[boards](https://github.com/701-dev/Landin/actions/runs/45714601151).

### R16.40 — An element address reaches every access through it

Status: complete
Depends on: R16.10

fannkuch-redux spends 62% of its x86-64 instructions at speed in
`reverse_prefix`, which swaps `values[left]` and `values[right]` in an
`inout [16]u8`. Each element's address reaches its load and its store
through compiler temporaries, so the address is formed once with
`leaq (%rdi,%rsi), %r9` and both accesses read through `%r9`: two of
the loop's fourteen instructions, and on arm64 two `add`s and a copy of
fifteen. The existing fold reaches only an access right after its
address (`SR-1788`). With the two addresses folded by hand into the
four accesses, fannkuch-redux 10 executed 1.631 G instructions against
1.515 G, 7.1% fewer, with the same output. The item reaches every
access an element address is carried to later in its block, through
the registers the address names while they hold.
Exit evidence: fannkuch-redux at speed on x86-64 executing more than 5%
fewer instructions than at the item's base, measured on arm64 as well;
every benchmark program's instructions and image size reported against
that base; and no other combination over its own.

Done: an element address of an array or a slice whose every use is,
later in its block, an indirect access through it or a load of a
temporary carrying it is not formed on x86-64 or arm64 while the
registers its memory operand names hold through the last access; each
access reads through that operand, and the temporaries' stores and loads
move nothing (D2573). A temporary a debugger binding is described
through, as a loop's element is, keeps its address. `reverse_prefix`'s
loop falls from fourteen x86-64 instructions to twelve and from fifteen
arm64 instructions to twelve: against the item's base under QEMU
fannkuch-redux executes 7.1% fewer x86-64 instructions at speed and 6.8%
at size, 10.0% and 7.9% on arm64; reverse-complement 1.2% to 1.9% fewer
on both, every other hosted program within 0.3%, every output the same.
Every image's code is the same size or smaller; 33 FreeBSD arm64 images
are 8 bytes larger in all, their RELRO padding growing by more than
their text shrinks. `SR-1788`'s slice store, SHA-256's byte loop, is folded
as well, and the row is taken. The merged candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45760688726) and
[boards](https://github.com/701-dev/Landin/actions/runs/45760702435).

### R16.41 — A float element is compared where it lies

Status: complete
Depends on: R16.10

fasta spends two thirds of its x86-64 instructions at speed in
`select_symbol`, which counts the cumulative probabilities a random
number reaches: if-conversion makes `if random >= cumulative[at] then
inc index end if` a comparison whose flag is added to the count, ten
instructions a step. Two of them move nothing: the element is loaded
into a register with `movsd` before `ucomisd` reads it, which can read
it from memory, and the flag's zero extension is made in `%eax` and
copied to the register the addition reads. With both left out, ten
instructions become eight, and fasta 2,500,000 executes 2.857 G
instructions against 3.142 G, 9.1% fewer, with the same output. The
item compares a float that only its comparison or arithmetic reads
where it lies, and extends a counted flag into its own register.
Exit evidence: fasta at speed on x86-64 executing more than 5% fewer
instructions than at the item's base; every benchmark program's
instructions and image size reported against that base, arm64 as well;
and no other combination over its own.

Done: at size and speed x86-64 does not make a float load whose one use
is a float comparison, addition, subtraction, multiplication or
division, when only constants with an immediate and loads of a slot
already in its register lie between them; the operation reads the
load's memory operand, and a counted one or zero is extended straight
into its own register (D2574). `select_symbol`'s loop falls from ten
x86-64 instructions to eight: against the item's base under QEMU fasta
executes 9.1% fewer x86-64 instructions at speed and 7.9% at size,
mandelbrot 0.2% fewer and the switch measurements 0.07%, every other
program and every arm64 figure the same, every output the same. Cycles
on a Zen 2 host did not move: about 10.0 G at fasta 25,000,000 either
way. Four workloads' x86-64 images are 31 bytes smaller in all a
configuration on Linux and Windows; FreeBSD's keep their totals, RELRO
padding taking up what the text gives back. Putting if-conversion's
copies before the load as well changed STM32H753 firmware for no gain
and was undone. `SR-1918` records the count's overflow check the loop
keeps, `SR-1919` the refusal `item.py start` met. The candidate passed
its [gate](https://github.com/701-dev/Landin/actions/runs/45795175499)
and [boards](https://github.com/701-dev/Landin/actions/runs/45795196472).

### R16.42 — A byte is loaded into the register it is kept in

Status: complete
Depends on: R16.10

reverse-complement spends seven tenths of its x86-64 instructions at
speed in `write_reversed`, whose loop turns each byte of a line around
through a table of complements. Two of its fifteen instructions a byte
move nothing: the byte is loaded into a register of its own and copied
with `movzbl` into the register its variable `base` is kept in, since
that variable's interval opens only at the store, and widening it to
index the table extends it again into a third register, though every
value `base` ever holds is a loaded byte already zero-extended. With
both left out, reverse-complement executes 1.359 G instructions against
1.488 G, 8.7% fewer, and about 11% fewer cycles on a Zen 2 host, with
the same output. The item makes a value in its slot's register when the
slot's interval opens at the value's store, and widens a byte or
halfword where it lies when its slot holds only zero-extended values.
Exit evidence: reverse-complement at speed on x86-64 executing more than
5% fewer instructions than at the item's base, cycles reported beside
them; every benchmark program's instructions and image size reported
against that base, arm64 as well; and no other combination over its own.

Done: at size and speed x86-64 makes a value in the register of the slot
its first store writes when that slot's interval opens at the store and
nothing holds the register before it, and widens a byte or halfword
slot whose every store leaves its register zero-extended there, with no
move; an unsigned widening may take the register of a variable it reads
for the last time (D2654). `write_reversed`'s loop falls from fifteen
x86-64 instructions a byte to thirteen: against the item's base under
QEMU at speed reverse-complement executes 8.7% fewer instructions,
binary-trees 3.2%, fasta and the switch measurements 0.8% to 0.9%,
every other x86-64 figure within 0.03% and every arm64 figure the same,
every output the same. On a Zen 2 host reverse-complement runs 11.0%
fewer cycles and binary-trees 18 1.4% fewer, the others within 0.2%.
168 x86-64 images on each of Linux and Windows are 24 to 512 bytes
smaller; FreeBSD's keep their totals, RELRO padding taking up what the
text gives back. binary-trees' `aligned_offset`, whose copy into `room` by
hand saved 8.1% of its instructions, stays a call: it weighs 85,
its call recovers with `else`, and copies are one level deep. `SR-1958`
records arm64's three copies in the same loop, 11.4% of
reverse-complement there by a hand patch, and `SR-1959` the overflow
check of the increment after the line's bounds check, 4.0% on x86-64.
The merged candidate, with `gate-watcher` riding it, passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45855807406),
after `freebsd-host-release` was run again over a mirror's refusal, and
its [boards](https://github.com/701-dev/Landin/actions/runs/45855853447).

### R16.43 — A value read after its store is made in its slot's register on arm64

Status: complete
Depends on: R16.10

arm64 makes a value in the register of the slot it is stored into only
when the store is the value's last use (D2164), so a value read again
after its store is made in a register of its own and copied:
reverse-complement's `write_reversed` copies `at - 1` into `at`, the
loaded byte into `base` and `width + 1` into `width`, three `mov`s of
its eighteen instructions a byte. Removed by hand they leave 1.415 G
instructions under QEMU against 1.597 G, 11.4% fewer, with the same
output (`SR-1958`). The item makes such a value in its slot's register
at speed when the slot holds that register over the value's span or
opens it at the store, as x86-64's D2157 and D2654 do.
Exit evidence: reverse-complement at speed on arm64 executing more than
5% fewer instructions than at the item's base, its time on an arm64
host reported beside them; every benchmark program's instructions and
image size reported against that base, x86-64 as well; and no other
combination over its own.

Done: at speed arm64 makes a value read again after its first store in
the register of the slot that store writes when the slot holds that
register over the value's span, or its interval opens at the store,
and nothing else stores the slot inside the span; an indirect load may
take the register of what it reads for the last time (D2714). The
three copies of `write_reversed`'s loop and mandelbrot's two float
moves go. Against the item's base under QEMU at armv8-a speed
mandelbrot executes 12.0% fewer instructions, reverse-complement
11.7%, the switch measurements 1.9%, fasta 1.8% and binary-trees 1.4%;
fannkuch-redux, every size figure and every x86-64 figure are the
same, every output the same. Timed on one 3.9 GHz big core of an arm64 host, where no
cycle counter is open to an unprivileged user, mandelbrot runs 16.1%
faster and reverse-complement 15.5%, the others within 1%. arm64
images at speed are 24 to 2,332 bytes smaller over seven workloads a
configuration; none grew. `SR-1958`, which measured the copies by
hand, is completed and deleted. The register sweep had planned this
work as R16.44 and the increment checks as R16.43; the increment item
is R16.44 now. The merged candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45907130369),
after `windows-arm64-debugger` was run again over `SR-1940`'s step
through the stack switch, and its
[boards](https://github.com/701-dev/Landin/actions/runs/45907141173).

### R16.44 — An increment proved by the check before it

Status: complete
Depends on: R16.10

Two increments keep an overflow check that cannot fail. `SR-1959`'s index,
checked below a constant bound by the bounds check just before it in the
same block, then incremented: reverse-complement's `write_reversed`,
4.0% of its x86-64 instructions at speed by a hand patch. `SR-1918`'s
count, incremented at most once a step of a counted loop from zero:
fasta's `select_symbol`, 5.0% on x86-64 and 5.4% on arm64 by its step
count. The first needs only the fact the block's own check leaves; the
second needs the count's bound related to the loop's, an invariant the
simplifier does not keep. Scheduled by the register sweep of 2026-11-26.
Exit evidence: each check proved and removed on every target, the two
programs' instructions measured against the item's base, and no other
combination over its own.

Done: an index a block's bounds check has passed is at most the
length less one for the rest of that block, so `write_reversed`'s `inc
width` after `line[width]` keeps no check (D2816); and of two slots
counted up from one block, one is at most the other before its own step
when it starts no higher, steps no further and cannot step again before
the other has, so fasta's `inc index` inside its `for` keeps none either
and on arm64 is one `cinc` (D2817). Both are proved in the target-neutral
IR, and the checks are gone on x86-64, arm64, rv64, rv32, Cortex-M and
Xtensa. Against the item's base under QEMU at speed fasta executes 5.0%
fewer x86-64 instructions and 11.0% fewer arm64 ones, reverse-complement
4.4% and 4.3%, the switch measurements about 0.5%, the others the same,
every output the same. Counted in user cycles, fasta takes 6.4% fewer on
an EPYC 7302 and 22.2% fewer on a big arm64 core, reverse-complement
1.9% fewer on the EPYC and 1.6% more on the arm64 core, where the one
instruction removed moved its loop's head (`SR-2042`). Sizes are 24 to
152 bytes smaller a configuration on every hosted target; FreeBSD's
relro padding grows only as far as its text shrank. `SR-1918` and
`SR-1959` are completed and deleted; the flag-add tests that pinned the
count's check now pin its absence. The candidate passed its
[gate](https://github.com/701-dev/Landin/actions/runs/45953123499).
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R16.45 — A call's failure tested once

Status: complete
Depends on: R16.10

`SR-1861`: every call that can fail costs x86-64 about eleven instructions
on its succeeding way where two would do, its status stored, loaded back,
validated against its atom set and tested through a byte. R16.39
measured sealing the call's failure slot and fusing the test into its
branch at about 5% of binary-trees' cycles. Sealing changes every
backend's validation, so firmware images and board records move with
it. Scheduled by the register sweep of 2026-11-26. Exit evidence: a
call's succeeding way testing its status once, in a register, on every
target, binary-trees measured against the item's base, and no other
combination over its own.

Done: lowering seals every call's failure slot, so no backend checks the
status it loads against the callee's errors, which the verifier already
holds it to (D3176); and at `size` and `speed` the failure test after a
call is the branch after it on every backend, reading the status in the
register the call left it in, with no load, when only the store of the
call's result lies between (D3175): `call; movl %r10d, slot; testl
%r10d, %r10d; je` on x86-64, `cbz w8` on arm64, `beq x31, zero` on
RISC-V, `cmp r12, #0` on Thumb-2 and `beqz` on Xtensa, the store kept
for the failed way. Against the item's base under QEMU at speed
binary-trees executes 4.7% fewer x86-64 instructions, 4.6% arm64 and
2.4% RV64 (5.0%, 4.9% and 3.1% at size), reverse-complement about 1%,
fasta about 0.2%, the others the same, every output the same and no
configuration over its own; every hosted benchmark's `.text` is 2.8 to
5.6 KB smaller. In user cycles binary-trees takes 3.0% fewer on an EPYC
7302 and 1.0% fewer on a Cortex-X925 core, no workload 5% or more on
x86-64. The shorter calls moved reverse-complement's foot-tested loop on
arm64 and it took 16% more cycles, which `SR-2042` had seen at 1.6%, so
the item took that row: at `speed` arm64 starts a loop head nothing
falls into on a 32-byte line (D3177), and reverse-complement takes 17.0%
fewer cycles than at the base and fannkuch-redux 1.9% fewer. `SR-1861`
and `SR-2042` are completed and deleted; `SR-2223` (the arm64 cross
lane's `events-network-limits` under QEMU) and `SR-2224`
(`assemble_targets.py` without a fixture's `--firmware-entry`), both met
at the base as well, are filed.
Landed in batch-3, with the caseless-scalars split and the register
sweep of 2026-11-28, on gate 46134308490 and boards 46134323359. The
batch's gate found llvm-mingw refusing D3177's aligned loop heads in SEH
unwind info, so COFF aligns none, and the RV32 and M0 corpus rows the
shorter calls brought under their limits.

### R16.46 — A square root is its instruction

Status: complete
Depends on: R16.10

`SR-2092`: `math.sqrt` of an `f64` is a call to `sqrt_f64`, whose
`assembler.block` around one `sqrtsd` or `fsqrt` is never copied into
its caller. n-body's `advance` takes one for each of its pairs a step:
at speed on x86-64 `sqrt_f64` is 22.4% of the program's 1.53 G
instructions for 1,000,000 steps by `perf record`, and the call's
set-up in `advance` a few more each pair, where the frame-routed float
stores `SR-1978` records are about 8%. D2551 left a builtin open for when a
measurement shows the block's cost. Scheduled by R16.45's close at the
roadmap manager's request, as the largest measured cost among the open
rows on the benchmark ports. Exit evidence: a square root in a hot loop
costing its one instruction on every target with a float unit, n-body
measured in instructions and cycles against the item's base on x86-64
and arm64, and no other combination over its own.

Done: `compiler.square_root` (D3195) is one float operation that every
backend selects as its unit's instruction, refused as L0698 where there
is none, and `core/math`'s `sqrt` uses it. At `speed` a routine whose
address is taken is copied (D3196), and a call of a routine that only
forwards is a call of the routine it forwards to (D3197), so `math.sqrt`
of an `f64` in a loop is the instruction. n-body at `speed` against the
item's base: 27.2% fewer cycles and 15.7% fewer instructions on x86-64
(EPYC 7302), 36.3% fewer cycles and 16.9% fewer instructions on a
Cortex-X925 core, 19.8% fewer instructions on RV64 under QEMU, and 3.2%
to 9.9% fewer instructions at `size`; k-nucleotide 1.4% to 7.0% fewer
instructions. No other workload moved past its noise: at most 0.16% more
instructions, and x86-64's thread switches 1.3% more cycles on the same
instructions, inside their 2.9% spread. Cortex-M's `sqrt_f64` is a
frameless `vsqrt` and its return, still called, since firmware copies
nothing (D339). Fixed on the way: a copy of a compiler-made thunk gave
its unnamed parameter a debugger alias with no declaration, which the
verifier refused; the debugger programs that kept their calls because
D339 never copied a routine whose address is taken now call through
function values. `SR-2092` is completed and deleted.
Landed in batch-4, with q-411-windows-root's Windows argument root,
on gate 46188805491 and boards 46188817793. The batch's gate found the
square-root fixture's M0 refusal row applied to every Cortex-M corpus
lane, so it now executes on the M7 lane, whose unit has `vsqrt`.

### R16.47 — The inliner's weights from measurement

Status: complete
Depends on: R16.10

Two rows wait on `Landin.IR.Inlining`'s weights. `SR-1654`: D2100 never
copies a routine with a loop, which avoids fannkuch-redux's 3% to 7%
more cycles from `reverse_prefix` and gives up fasta's 12% fewer from
`select_symbol` and `make_cumulative`; k-nucleotide's loop over
`core/map`'s `at` and spectral-norm's looping products meet the same
rule. `SR-1739`: the size profile keeps a routine that only forwards to
another as a call, which cost every hosted Linux image about 200 bytes
after R21.20 and about 300 more above x86-64-v1 after R21.70. Scheduled
by Q-471's answer. Exit evidence: the size profile copying a forwarding
routine into its callers and the declared growth given back; a loop
rule that tells fannkuch-redux's case from fasta's by trip count or
nesting, fasta, fannkuch-redux, k-nucleotide and spectral-norm measured
in cycles on x86-64 and arm64 against the item's base; and no other
combination over its own.

Done: `SR-1654`'s two cases were not cases of a rule. Copying fasta's
`select_symbol` lost because the copy read its slice through the address
slot lowering kept, so the slice stayed in memory and its loop reloaded
and range-checked it on every pass; a copy now reads the slot itself and
drops the address it no longer takes (D3215), and a copied parameter's
debugger alias is described by the pieces of the split slot (D3217,
DWARF and CodeView, with a GDB and LLDB stop in `registers.ldn`). With
that, a routine with a loop is weighed as one without (D3216): against
R16.46 at `speed`, fasta runs 15.6% fewer cycles on x86-64 (EPYC 7302)
and 5.5% on a Cortex-X925, fannkuch-redux 4.8% and 7.4%, mandelbrot
3.8% and 2.4%, regex-redux 3.3% fewer on arm64 and k-nucleotide 3.0%
fewer on x86-64; spectral-norm's nested products are copied and run as
before. No workload runs more cycles past its noise; x86-64's
regex-redux, at 2.3% fewer instructions, has a median up to 2.4% above
its base's and the same least cycles. At `size` D3197's retargeting
runs alone, and a forwarder may return nothing (D3218): hosted Linux
images lose 100 to 240 bytes, binary-trees 102 on x86-64, about half the
growth R21.20 declared; `hosted/heap`'s `release_pages`, which handles
its unmap's failure and so forwards nothing, stays a call, filed as
`SR-2248`. A debugger at
`size` no longer shows a forwarder's frame, so the derived-containers
example's `evidence_less`, which its sessions stop in, asks its ordering
both ways. The batch's gate records the baselines. `SR-1654` is
completed and deleted, and `SR-1739` deleted with its remainder in
`SR-2248`.
Landed in batch-5 on gate 46204219065 and boards 46204223768, whose
figures the batch recorded.

### R16.48 — A slot gives up its register across a loop that does not use it

Status: complete
Depends on: R16.10

Since R16.47, RV64 mandelbrot runs 34% more instructions at speed, the
rv64gc speed-off count 46,972,891 becoming 63,078,093 in all twelve RV64
speed configurations. D3216 copies `in_set`'s loop into `pack_row`'s
inner loop, and the RISC-V allocator places each of `pack_row`'s slots
in a register over its whole interval before values take what is left:
x19 to x25 stay held across the copied loop, which uses one of them, so
the copy's temporaries go to the frame and each round runs 61
instructions where `in_set`'s own loop ran 43. A slot placed in a
register then gives it up across a loop that does not use the slot,
saved before the loop and restored after it, so the values in that loop
can have it. This is the first of the continuous items taken next.
It takes `SR-2360`'s first route, as Q-527's answer has it.

Exit evidence: RV64 mandelbrot at speed at or below 47.0M instructions
with D3216's copy kept; no other recorded instruction count, size or
cycle figure above its base's.

Done: at `speed` a RISC-V slot held over its interval gives its register
up across a loop whose values went to the frame and which uses no part of
it, stored at the block before the loop and loaded back at the one way
out, when placing the routine again that way costs less frame traffic
(D3535). RV64 mandelbrot at `speed` runs 45,621,561 instructions at
rv64gc speed-off, from 63,078,093, in all twelve `speed`
configurations, its `.text` 48 bytes smaller; D3216's copy is kept, and
no other RV64 instruction count or size, nor any RV32 size, moved. A
first cost model, which weighed a gap's save and reload where they run,
cost n-body 16 instructions through `energy`'s short inner loop; a gap
is now weighed as if it ran every round of its loop. `SR-2360`'s
completion, mandelbrot at or below its 46,972,891 of before R16.47 with
`in_set` copied, is met, and the row is deleted.
Landed in batch-7 on gate 46337339644 and boards 46337347489, which recorded the figures it
moved, the RV32 boards' `fractional-f32` cycles, 0.8% to 1.7% fewer
on the ESP32-C3, the ESP32-C5 and the RP2350's Hazard3.

### R16.49 — `f64` values in rv64gc's float registers

Status: complete
Depends on: R16.10

The RISC-V backend holds every value, `f64` included, in the seventeen
integer registers D1503 offers, and moves each operand to a float
register for the operation and back: three of each operation's four
instructions in mandelbrot's loop are `fmv.d.x` and `fmv.x.d`, and float
values compete with integers for the integer file. Where the target has
the D extension, `f64` and `f32` values are allocated in its float
registers, which touches selection, allocation, the calling
convention's float arguments and results, and the debug descriptions of
a value held there: `SR-2360`'s second route, which Q-527's answer makes
an item of its own. Taken after R16.48.

Exit evidence: rv64gc's float workloads, mandelbrot, n-body and
spectral-norm among them, measured in instructions against the item's
base and lower; RV32's images unchanged where they have no D extension;
a GDB stop showing an `f64` held in a float register; no other
combination over its own.

Done: at XLEN 64 a float slot or value is offered ft0-ft11 and fa0-fa5
before the integer registers, D1503's record and check covering both
files in one set, and a float operation reads and writes its operands
where they are held; loads and stores of a held float are `fld` and
`fsd`, a call's arguments and results keep their integer carriers, and
a float slot in a register is described with `DW_OP_regx` (D3696).
RV64's float hoisting budget rises from 8 to 16. At rv64gc speed-off
mandelbrot runs 19,119,156 instructions, from 45,621,561, n-body
2,584,938, from 3,566,211, and spectral-norm 17,200,218, from
22,002,464; no RV64 instruction count or `.text` rose, and RV32's
emission is byte for byte the base's. The RV64 GDB session stops in a
leaf at `speed` and finds its `f64` in `$ft2`. R16.48's test of a slot
giving its register up needed the float loop's pressure, which float
registers removed, and now holds a fixed-point copy of the loop; the
stale register lists of `docs/ir.md`, RISC-V's offered registers since
D1687 and x86-64's float budget since D2159, are corrected. `SR-1895` is
kept, `SR-2223` records the lane command's missing suite, and `SR-2523`
the address forming left in n-body's `advance`.
Landed in batch-8 on gate 46371853999 and boards 46371866128, which recorded the
360 figures it moved, every one falling and all on `linux-rv64`:
rv64gc's `speed-auto` mandelbrot 45.62M to 19.12M instructions.

### R16.50 — x86-64 floats kept in their registers

Status: complete
Depends on: R16.10

`SR-1978`'s scalar costs on x86-64 at speed: `core/dense`'s `kernel` in
`products.ldn` stores each element it loads from the packed operands to
its frame slot though nothing reads it there, and writes a product to a
frame temporary and adds from it, about twelve needless stores and loads
in each round of eight multiply-adds; and an `f64` stored through a
pointer goes through the frame and a general register, as n-body's
`advance` writes each velocity, about 8% of its instructions at speed,
where arm64 stores the float register directly. Vector instructions are
not this item's. Taken after R16.49.

Exit evidence: the kernel's round keeping its loads and products in
registers, the product timed with `scripts/dense_timing.py` before and
after; an `f64` stored from its float register, n-body's and
spectral-norm's instructions measured before and after; no other
combination over its own.

Done: at `size` and `speed` a float stored to an element, a field, a
datum or through a pointer keeps its XMM register and is written with
one `movsd` from it (D3736); a float value may take XMM1 to XMM7 where
no call lies through its last use (D3737); and a float slot stored once
takes its value's XMM register, as an integer one does (D3738).
`core/dense`'s kernel round reads and writes no frame cell at `speed`,
and the product at n=1000 takes 0.316 s, from 0.402 s, 6.6 times
OpenBLAS's time rather than 8.3. At x86-64-v1 speed-off n-body runs
1,220,020,942 instructions, from 1,495,021,099, and spectral-norm
1,441,125,850, from 1,441,211,851, whose sum is stored once a row; no
x86-64 instruction count or `.text` rose. `SR-1978` keeps the vector
instructions, `SR-1650` is kept, `SR-2523` gains x86-64's address
forming, and `SR-2543` records the inlined square root's argument that
still passes through the frame.
Landed in batch-9 on gate 46412540247 and boards 46412555779, which
recorded the 252 size figures it moved, all on x86-64 and `.text`
falling: n-body's `speed-off` by 768 bytes on Linux.

### R16.51 — A field at a constant offset is reached from its base

Status: complete
Depends on: R16.10

After R16.49 and R16.50 the floats of n-body's `advance` are in
registers on RV64 and x86-64, and what is left there is integer address
forming, `SR-2523`. On RV64, 128 of `advance`'s 270 instructions at
`speed` are `mv`: each field access copies the body's base through four
to six registers before its `fld` or `fsd`, as `mv x16, x12; mv x5, x16;
addi x5, x5, 8; mv x9, x5; mv x16, x9; mv x6, x16; fld f1, 0(x6)` where
`fld f1, 8(x12)` would do. `Part_Address` forms the address in a fixed
scratch register and adds the offset there, the address is held as a
value of its own, and `Memory` copies it into the register it takes. On
x86-64 each velocity is reached as `movq %rbx, %r12; addq $24, %r12;
movsd (%r12), %xmm13` and stored back through `(%r12)`, where `24(%rbx)`
would serve both. A field or element at a constant offset from a held
base is reached with the offset in the load or store itself, on both
backends; a base and offset shared by a load and a store are not held as
an address value for that alone. RV32 shares the RISC-V selection and
takes the same change. If the copies prove to be the allocator's rather
than selection's, the item records that in `SR-2523` and splits the
allocator's part off as an item of its own.

Exit evidence: `advance`'s `mv` count on RV64 and its instruction count
on x86-64 at `speed` read before and after; RV64 n-body and
spectral-norm instruction counts at rv64gc speed-off and speed-auto
below the item's base, and n-body's x86-64-v1 speed-off instructions
measured before and after, from 1,220,020,942; RV64 and RV32 `.text`
not above the base; a GDB stop in `advance` on each backend showing a
field read at its offset; no other combination over its own.

Done: at `size` and `speed` RISC-V no longer forms an address slot's
address plus a field's offset when every use of it is an aligned access
later in its block: each access takes the offset from the slot's
register, the temporaries carrying the address move nothing, and the
slot's interval reaches its last access; x86-64 lets a field's load and
the store after it share the slot's register and displacement, and
forms the address with one `leaq` where they cannot (D4097). At `speed`
RV64 `advance` falls from 262 instructions to 156 and its `mv` from 128
to 39, and x86-64 `advance` from 132 instructions to 116. At rv64gc
n-body runs 1,684,285 instructions at `speed-off`, from 2,584,938, and
1,227,714 at `speed-auto`, from 2,128,367; spectral-norm 17,194,191 and
17,194,114, from 17,200,218 and 17,200,141. At x86-64-v1 n-body runs
1,085,020,860 instructions at `speed-off`, from 1,220,020,942, and
892,020,457 at `speed-auto`, from 1,027,020,539. No RV64 instruction
count rose, nor any RV64, RV32 or x86-64 `.text`. A GDB stop in
`advance` at `bodies[i].vx -= dx * pull_on_i` shows `movsd
0x18(%rbx),%xmm13` on x86-64 and `fld ft3,24(a4)` on RV64 reading
`bodies[0].vx` at its address. The 39 `mv` left are mostly the
allocator's: one element address copied into the further address slots
the lowering stores it in, which R16.52 takes. `SR-2523` is settled.

Landed in batch-14 on gate 46841804730 and boards 46849848842, its third
push, beside the register sweep of 2026-12-01c and the answers to Q-662
and Q-678. The batch's boards moved three RV32 boards' images, whose
hardware records were taken again on the rig (aeffa2bf7), and its smaller
image brought `library-map-reserve-after-removal` at `size-off` under
sifive-e's 32 KiB, where its stack passes 4 KiB, a limit the corpus now
records (8f966fe9f); the batch recorded the FreeBSD x86-64 sizes and the
RV32 boards' cycles from those runs.

### R16.52 — An address slot that copies a value holds its register

Status: complete
Depends on: R16.10

After R16.51, 39 of RV64 `advance`'s 156 instructions at `speed` are
still `mv`, most of them one element's address copied into the further
address slots the lowering stores it in: `bodies[i]`'s address is stored
into a slot for each field the statement names, and each store is `mv
x16, x11` though the value stored already holds x11 and outlives the
slot. RV64's placement gives such a slot a register of its own over its
interval before any value is placed, so the store moves the address; a
slot stored once from a value whose register holds it through the slot's
last use could hold that register too, as an x86-64 float slot holds its
value's (D3738). Taken from R16.51, which found these copies the
allocator's rather than selection's.

Exit evidence: `advance`'s `mv` count on RV64 at `speed` read before and
after, from 39; RV64 n-body instruction counts at rv64gc speed-off and
speed-auto below the item's base; RV64 and RV32 `.text` not above the
base; no other combination over its own.

Done: at `speed` RISC-V gives a slot of one block that is stored once,
whose value outlives it or is stored into another such slot too, the
value's register at the store instead of placing it in a register of its
own over its interval first, and offers the value the registers clear
through those slots' last uses (D4098). RV64 `advance` at `speed` falls
from 39 `mv` to 19 and from 155 instructions to 131, by its lines of
text, the 19 left the scratch moves of address and index forming. At
rv64gc n-body runs 1,504,226 instructions at `speed-off`, from
1,684,285, and 1,053,675 at `speed-auto`, from 1,227,714; spectral-norm
17,192,539 and 17,192,466, from 17,194,191 and 17,194,114. Of the 612
RV64 instruction counts 204 fell and none rose; of the `.text` sizes 204
of 612 RV64 and 90 of 324 RV32 fell and none rose, all at `speed`, and
every RV32 image at `none` and `size` is unchanged, so no board's
hardware record moves; the RV32 boards' cycles at `speed` do. The
`slli`/`add` pair RISC-V selection forms an indexed address with now
indents its second line as every other line of text.

Landed in batch-15 on gate 46926133985 and boards 46926143025, its first
push, beside the register sweep of 2026-12-02. The batch recorded the
RV64 instruction counts and RV64 and RV32 sizes from the gate and the 70
RV32 boards' cycle figures at `speed` from the boards (842a31c8d), none up.

### R16.53 — Register-sized arrays in vector registers

Status: complete
Depends on: R16.10

The maintainer decided on 2026-12-05 that the backends vectorize
ordinary code and that the language can use vector instructions
explicitly (Q-765); a fixed array `[n]T` with its element-wise
arithmetic is already the language's vector type (D209, D240), and
Q-766 asks what the library adds to it. No backend keeps one in a vector register
today: D209's arithmetic is a scalar loop, and `--level x86-64-v3` is
accepted and changes no instruction, though `refine compile --help`
says the level chooses the instructions used. A value of an array type
whose size is a vector register's, 16 bytes at x86-64-v1 and on arm64,
32 at x86-64-v3, becomes an IR value of its own, held in XMM or YMM
registers on x86-64 and in V registers on arm64, its element-wise float
and wrapping integer operations, broadcast, and load and store at an
address selected as one vector instruction each; checked integer
operations stay scalar. Lanes are computed in ascending order with
scalar rounding, so the results are those of the scalar loop ([0590]).
Every other target keeps D209's loop. A slot of such a type stays in a
register across blocks, so a loop's sums need no frame. Measured on
refine's own `core/dense` product at n=1000 (x86-64, EPYC 7302, the
4 by 2 kernel's sums in vector registers by hand): 37.5% fewer
instructions at x86-64-v1, 60% fewer and 58% less time at x86-64-v3
without fused multiply-add, the product bit for bit the same; a 12 by 4
shape with fused multiply-add at x86-64-v3 took 0.057 s against
OpenBLAS's 0.049 s; NEON 51% to 77% fewer instructions under QEMU.
It takes `SR-1978`'s vector half; the library's kernels written on it
are R22's.

Exit evidence: the IR, verifier, both allocators and selections with a
vector value class, a `--level` that changes x86-64's instructions, and
`--help` saying what the level does; `core/dense`'s product timed with
`scripts/dense_timing.py` at x86-64-v1 and x86-64-v3 before and after;
runtime fixtures of the element-wise operations at both x86-64 levels
and on arm64, and a GDB stop showing an array held in a vector
register; every other target's emission byte for byte the base's; no
other combination over its own.

Done: on x86-64 an array of 2 to 32 lanes of one fixed-width integer or
float type whose size is a vector register's, 16 bytes at every level and
32 from x86-64-v3, is one IR value of its own (D4560): lowering gives
[0590]'s float arithmetic and its `+%`, `-%` and `*%` on it as whole loads
of vector slots, broadcasts, one lanewise operation and a whole store,
checked integer operations keeping D209's loop; `Landin.IR.Vector_Slots`
says a vector slot's copies, clears, fills, constant-position elements and
whole literals whole; the verifier holds every vector to its lanes; the
allocator holds vector values and slots in XMM and YMM registers as it
holds floats, across blocks and not across calls; and selection writes the
SSE2 forms below v3 and the VEX forms at v3, clearing the upper halves
before each call and return. `--level` now changes x86-64's instructions,
and `refine compile --help` says what it selects, which it had claimed
before it was true. Every lane is the scalar loop's to the bit: the runtime
fixture `vector-lanes-in-registers` returns 42 on every hosted target and
at x86-64-v1, v2 and v3 at none, size and speed, and the GDB stop
`lanes-ready` reads a `[2]f64` from its XMM register. Of the positive and
runtime corpus's 111,780 emissions at `none-off`, `size-auto` and
`speed-auto` in both build modes on every target, 36 changed, all on
Linux, FreeBSD and Windows x86-64 and in two fixtures,
`r450-array-arithmetic-source` and `runtime/r450-array-float-order`;
every other target's are the base's byte for byte, and no section of any
Linux x86-64 measurement workload moved at any level or profile. The
debug and release compilers emit alike. The 4 by 2 kernel of
`core/dense`'s product written with `[2]f64` sums runs 641.8 M
instructions at x86-64-v1, from the scalar kernel's 721.6 M (11.1% fewer),
and 501.7 M at x86-64-v3 (30.5% fewer), checksums equal; with `[4]f64`
column sums, 521.8 M at v3, its four-element literal costing more to
assemble than the loads would. `core/dense`'s own kernel keeps scalar
sums, so its product is the base's and was not timed: R22's kernels are
written on this, and `scripts/dense_timing.py` takes `--level` for them.
`scripts/emit_manifest.py emit` kept every entry's assembly until the
manifest was written, 17 GB at a third of the corpus, and filled the disk
it ran on; it drops each once hashed. arm64's half is R16.72.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.54 — Copies and clearing by the reached shape's alignment

Status: complete
Depends on: R16.10

The RISC-V backend copies every record and array a byte at a time, six
instructions a byte, at all four of its copy sites, and clears storage
the same way; the Cortex-M backend copies through a runtime address by
bytes. D410 lets a copy go by the alignment of the shape it reaches,
and the inliner's copies of by-value aggregate arguments make it the
largest cost on RV64 at `speed`: regex-redux copies 424 bytes a call.
Measured by a prototype kept off any branch, every output compared, at
`speed-auto` in RV64 instructions: k-nucleotide 66.0% fewer,
regex-redux 51.0%, the library-data workload 48.9%, binary-trees
31.7%, and 3% to 34% fewer at `size`; on Cortex-M fourier-q31 13.8%
fewer on armv6-m and 29.2% on armv7-m. Clearing by words between
aligned roots takes RV64 reverse-complement 38.4% further (hand
patch). Every `.text` shrinks. The Cortex-M `Clear_Alignment` comment
and `docs/ir.md` disagree about a runtime address's alignment; the
item makes them say the same.

Exit evidence: RV64 instruction counts and RV32, RV64 and Cortex-M
`.text` below the item's base for the four RV64 workloads above and
fourier-q31 on both Cortex-M levels; a runtime fixture copying and
clearing records of each alignment, odd sizes included, on RV64, RV32
and Cortex-M; no other combination over its own.

Done: a copy or a clear moves by the alignment of the part it reaches,
in every storage, a runtime address included, D410's byte-packed record
and everything inside it at alignment one (D4460). RISC-V takes, of a
unit the alignment allows with the remainder in narrower units, unrolled
or in a loop, and the byte loop, the shortest form, or at `speed` the
fastest no longer than the byte loop; Cortex-M copies a runtime address's
words by `ldmia`/`stmia` and clears them by words. On both, a slot's
array or record home of at least a word starts on a word and a whole
home moves by the alignment its offset gives it (D4461); the shared frame
layout takes that as a parameter the other backends leave at one, so
their images do not move. Cortex-M's `Clear_Alignment` comment and
docs/ir.md now say the same. At rv64gc `speed-auto` k-nucleotide runs
94,817,053 instructions, from 261,526,870 (-63.7%), regex-redux
64,451,504 from 143,992,886 (-55.2%), library-data 80,643,806 from
152,757,099 (-47.2%), binary-trees 55,083,611 from 80,658,008 (-31.7%)
and reverse-complement 730,793 from 1,198,293 (-39.0%); fourier-q31
6,192,800 from 7,187,307 on armv6-m (-13.8%) and 2,408,496 from
3,401,464 on armv7-m (-29.2%), and fannkuch-redux 13.5% and 15.6% fewer
there, its byte arrays now in word-aligned homes. All 612
RV64 counts fell, 348 of 648 Cortex-M counts fell and none rose; every
RV64 `.text` fell (612), RV32's 246 of 324 and Cortex-M's 276 of 648, and
none rose. Unrolling up to four units whatever their length ran
k-nucleotide in 68.5% fewer instructions but grew 28 RV64 and 48 RV32
images, so the length rule was kept. `runtime/copies-and-clears-by-alignment` copies and
clears records of alignment one to eight, odd extents included, through
pointers, into array elements beside neighbours, as arguments, results
and variant payloads, and a packed record through an odd address, on
every target and the Cortex-M0, M33, M7, ESP32-C3 and SiFive E corpus
lanes; `backend/copies move by the
reached alignment` holds the RV64, RV32 and Cortex-M text, since QEMU's
user emulation hides a misaligned RV64 access. A variant payload is now
cleared at the alignment its offset leaves on Cortex-M too, where a word
clear at a payload offset that is no multiple of four could have faulted.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.55 — A checked 64-bit product on Cortex-M without a division

Status: complete
Depends on: R16.10

`SR-2756`'s Cortex-M part (its merged `SR-2342`): a checked `u64` or
`i64` product divides the type's limit by the right operand with
`__aeabi_uldivmod` before every multiply, 52% of `firmware-fourier-q31`
on the Cortex-M0. Six instructions before the division decide the
common case where both operands are sign-extended words, whose product
cannot overflow, and multiply with `smull`; the division stays for the
rest. Measured by hand-patched assembly over all eighteen firmware
workloads at both levels, only fourier-q31 moving: 50.3% fewer
instructions on armv6-m, 17.7% on armv7-m. A proof from the operands'
ranges that removes the check altogether is R16.63's.

Exit evidence: fourier-q31's Cortex-M instruction counts at both levels
below the base; a runtime fixture that traps on each overflowing case,
signed and unsigned, and multiplies the fast path's edge cases; no other
combination over its own.

Done: before D605's division, a checked `i64` product of two
sign-extended words, or a checked `u64` product of two zero high words,
goes straight to its product, `smull` or `umull` at a Thumb-2 level and
`__aeabi_lmul` at `armv6-m`; every other operand reaches the division
as before (D4600). fourier-q31 at `speed/auto` runs 2,565,755
instructions on `armv6-m`, from 6,192,800 at R16.54 (-58.6%), and
1,772,274 on `armv7-m`, from 2,408,496 (-26.4%), down at every level and
profile; of the 648 Cortex-M counts only fourier-q31's 36 moved, and none
rose. `runtime/checked-wide-products-of-words` holds products at the
edges of the case and just past it and traps one overflow to the panic
handler; four `traps` fixtures overflow with an operand past a word on
either side, signed and unsigned, one an unsigned operand whose high word
is all ones. SR-2756 keeps the partial-products completion, for R16.66.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.56 — refine's static links without the Nix wrapper's rpath scan

Status: complete
Depends on: R16.10

Inside the pinned environment `ld` is Nix's wrapper, which scans every
library directory to add run paths even for refine's static
`-nostdlib` links that need none: 0.15 to 0.2 seconds of every
compile to an executable, in every lane, harness run and recorded
compile time. Setting `NIX_DONT_SET_RPATH` for refine's own static links
gave, CPU seconds on one pinned core of the EPYC 7302, fasta 0.514 to
0.359 (30.1%), `math-sqrt` 0.319 to 0.165 (48.1%), a `core/dense`
program 0.860 to 0.712 (17.3%) and regex-redux 2.538 to 2.395 (5.6%),
each image identical. It must not apply to dynamic links built in the
environment, as the C benchmarks against GMP and PCRE2 are. Either the
toolchain adapter sets it for its static links, or the flake gives the
packaged `refine` a wrapper that does; the item says which and why. A
change to the flake gates alone.

Exit evidence: the four compiles timed before and after on a quiet
core; a static image byte for byte the base's and a dynamic program
built in the environment still finding its libraries; no other
combination over its own.

Done: the toolchain adapter, not the flake, since the lanes, the harness
and `benchmarks.py` run the shell's own build of `refine`, which a wrapper
around the packaged one does not reach (D4680). `Link_Settings` gives a
static Linux link `NIX_DONT_SET_RPATH_MACHINE_unknown_linux_gnu=1`, and
the driver runs the link through the tool runner's new
`Run_With_Settings`, the caller's environment with the settings over it;
a `--link=libc` link and the shell keep the wrapper's run paths. On
83740e082's release compiler against this one, 7 interleaved rounds on
one pinned core of a host at load 40 to 44 of 32 threads, not a quiet
one: fasta 0.731 to 0.520 CPU seconds (28.9%), `math-sqrt` 0.452 to 0.243
(46.2%), `dense-blas-level-1` 1.241 to 1.039 (16.3%) and regex-redux 3.652
to 3.430 (6.1%), each image the same bytes; with children, 0.25G fewer
instructions in each, refine's own unchanged. A `--link=libc` program
built in the shell keeps its run path to glibc and runs. Closing met a
false activation, SR-1979's builtin `compiler` read as the directory;
the row was restated and the tool's reading is `SR-2950`.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.57 — The IR verified once a pipeline

Status: complete
Depends on: R16.10

Measured in refine's own instructions, release compiler, the emitted
assembly of all 1,350 linux-x86-64 runtime fixtures identical: the IR
is verified after each of seven passes, 30.2% of regex-redux's compile
and 39.5% of `runtime/regex-api`'s; the assembly text check reads the
error state once a byte (3.7% to 7.0%); lowering searches array shapes
linearly (2.9% to 3.7% on the regex programs); checking's preparation
appends one node at a time (1% to 3%). Together, release verifying once
after the pipeline and the three others: the corpus 17.0% fewer
instructions, the median fixture 10.1%, the regex family 38.0%,
`core/dense`'s 18.1%. The debug compiler, about nine tenths of every
build-modes request, keeps verifying after each pass, as the test
lanes do, so a pass's defect is still named; release names the
pipeline. In the debug compiler the checker's conformance lookup is
cubic: memoizing `Expected_Name` takes `math-sqrt`'s debug compile 39.7%
and a `core/dense` program's 14.9%, which is `SR-2292`'s measured growth,
where checking only the declarations a program reaches would save at
most 5% to 6% of a release compile. The stage report's `emission`, which
holds the pipeline, the verifier, the backend and the text check, is
split so a profile is not needed to see them, and
`compiler/ada/README.md`'s profiling recipe and `docs/process.md` say
which build a measurement uses.

Exit evidence: the whole runtime corpus's compile counted in refine's
instructions before and after with the emitted assembly identical,
the regex, `core/dense` and `math-sqrt` programs named; the debug
compiler's `math-sqrt` before and after; `docs/ir.md` saying where
verification runs; `SR-2292` measured again and closed or kept with the
figure.

Done: the release compiler verifies the IR after lowering and once
after the passes, when one changed the unit, and refuses a fault there
"after the optimization pipeline"; the debug compiler verifies each
pass's output as before (D4480). The diagnostic list counts its errors
as they are added, so the assembly text check's per-byte `Failed` is a
read; `Make_Array_Shape` finds a shape's run through a hashed index;
checking's preparation appends each per-node and per-declaration vector
in one call; the conformance check fetches each expected and each given
entry's name once. The stage report's `emission` row carries `steps`,
optimization, verification, backend, text check and writing and
toolchain (D4481); `docs/ir.md`, `docs/measurement.md`,
`compiler/ada/README.md`'s profiling recipe and `docs/process.md` say
where verification runs and which build a measurement uses. Counted in
the release compiler's own instructions over the 1,353 linux-x86-64
runtime fixtures at speed, every emitted assembly identical: the corpus
1,732.0G to 1,428.8G (-17.5%), the median fixture -10.6% (-4.1% to
-45.9%), the regex family -37.6%, `regex-api` -45.9% and
`benchmark-game-regex-redux` -35.8%, the dense family -18.5% and
`dense-blas-level-1` -15.8%, `math-sqrt` -8.6%. The debug compiler,
which keeps verifying each pass: `math-sqrt` 13.38G to 7.55G (-43.5%,
checking 1,684 to 885 ms), `dense-blas-level-1` -16.8%, the regex
programs -3% to -4%. `SR-2292` is retired: the cost it recorded was
mostly the debug compiler's cubic conformance loop, now gone, and
checking only the declarations a program reaches would save at most 5%
to 6% of a release compile, too little for a row of its own while the
register is at its cap; the next module that grows large meets the
build-modes shard check (D3997) first.
Pinned by `verifier/release verifies the pipeline once` and `opt
driver/stage reports measure each stage`.

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R16.58 — A static image without the C library's start-up

Status: complete
Depends on: R16.10

`platform/posix`'s `system_adopt_start`, which only a program linked
with `--link=libc` needs, is linked into every static Linux image:
1,516 bytes of `.text` and 980 of `.rodata` in each, 4.6% of
fannkuch-redux's `.text` and 7.0% of fasta's at `size/auto` on x86-64,
measured on fourteen workloads with a patched copy of the library,
every output unchanged; `--link=libc` still runs it. `SR-2248`'s
`release_pages`, a call at `size`, is 78 bytes of binary-trees, which a
size rule copying a routine called once would give back too; the item
takes it if that rule costs nothing elsewhere and records why not
otherwise.

Exit evidence: every static Linux image's `.text` and `.rodata` below
the base by about those bytes, x86-64, arm64 and RV64 measured; a
`--link=libc` program still starting; no other combination over its own.

Done: `platform/posix`'s Linux `system_adopt_start` calls `adopt_start`
only when `compiler.c_runtime` is true and is empty otherwise (D4620), so
a static Linux image links neither. Measured with `measure.py size` on
x86-64, arm64 and RV64 Linux, every workload and profile, on the item's
base and its head, every static image's
`.text` and `.rodata` fell and no section of any image rose: at
`size/auto` 1,516 and 980 bytes on x86-64 (fasta's `.text` 7.0%,
fannkuch-redux's 4.6%), 1,488 and 980 on arm64 and 2,040 and 980 on RV64,
fibre and thread a little more, and the unoptimized profiles 6,048 to
10,332 bytes of `.text`. `runtime/linux-process-entry-libc` and
`abi/auxiliary-from-c` still start under `--link=libc` with the tables
adopted. The Darwin, FreeBSD and Windows branches are untouched, firmware
does not import `platform/posix`, and no board image moves. `SR-2248` stays open: a size rule that copies a
routine called once would give every such routine at `size` a copy's
debugger description, beside R16.61's inliner, for 78 bytes of one image;
its row says why.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.59 — x86-64 counts a comparison into a register

Status: complete
Depends on: R16.10

fasta's `select_symbol` counts the probabilities below a draw with a
flag added as a set byte, moved and extended; after `ucomisd`, `sbb
$-1` adds it in one instruction, as arm64's `cinc` already does (D2574).
Measured by hand patch: fasta 13.0% fewer instructions and 14.9% fewer
cycles on x86-64.

Exit evidence: fasta's x86-64 instructions and cycles before and after;
no other combination over its own.

Done: a choice of one or zero that a comparison's carry alone decides,
whose one use is an addition that cannot trap right after it, is that
addition as one `sbb $-1` or `adc $0` into the sum's register on x86-64
(D4500), as arm64's `cinc`; a float `>=` or `<=` and an unsigned `<` or
`>=` qualify, every other condition keeps D2574's `set` and extension.
fasta 2500000 at speed, built by the starting compiler and by this one on
the same host: 2,187.1 M to 1,902.1 M instructions (-13.0%), 739.5 M to
629.0 M cycles (-14.9%, median of seven interleaved runs, spread 1.0%),
output identical; the instruction sequence it replaces is strictly
longer, so no other program's count grows.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.60 — arm64 reaches a field from its base

Status: complete
Depends on: R16.10

D4097 and D4098 took the offset into the access and let an address slot
hold its value's register on RISC-V and x86-64 (R16.51, R16.52); arm64
still forms each field's address in a scratch register and copies it,
which leaves n-body's `advance` the largest of arm64's multiples of C,
2.91 on 2026-11-28. Measured by a hand-written `advance` under QEMU:
n-body 42.3% fewer instructions on arm64. arm64's frame cells addressed
from `sp` rather than the frame pointer saved only 4.8% of regex-redux's
instructions in the two routines rewritten, and stay out of it.

Exit evidence: `advance`'s arm64 instructions read before and after, and
arm64 n-body and spectral-norm counted and timed on the arm64 host
against the base; a GDB stop in `advance` showing a field read at its
offset; no other combination over its own.

Done: at `size` and `speed` arm64 reads and writes a field of the
element an address slot holds at its offset from the slot's register,
`ldr d19, [x2, #8]`, rather than forming the field's address, when the
register holds through the last access and the offset fits the scaled
immediate; and at `speed` a slot of one block stored once from a value
that outlives it takes the value's register at the store (D4520, D4097's
and D4098's arm64 form). `advance` at `speed` falls from 178
instructions to 110 and its register `mov` from 50 to none; the
prototype's 42.3% was this and two cleanups outside the item, a
constant built twice and float copies around the square root. n-body at
`armv8-a` `speed` runs 833,024,121 instructions for a million steps,
from 1,395,024,417 (-40.3%), spectral-norm at 1000 961,019,086 from
961,055,270 (no change: its loops reach no field through an address
slot). Timed on the arm64 host, one Cortex-X925 core, five
interleaved runs each, perf's user-space counters: n-body at
50,000,000 steps from 10,680,798,993 cycles to 8,308,171,432 (-22.2%,
2.744 s to 2.134 s, spread under 0.05%) and from 69.75 G instructions
to 41.65 G; spectral-norm at 5500 6.451 G cycles at the base and 6.453 G
with the change, within the runs' 0.2% spread. On an Apple M-series Mac,
informative only, n-body fell from 2.87 s to 2.71 s and spectral-norm
stayed 1.91 s. Of the 17 hosted workloads'
`size` and `speed` arm64 counts at their fixtures' own arguments all 34
fell and none rose, binary-trees 7.4% and the fibre and thread switches
8.1% at `speed`. Of the 306 Linux and the 306 Windows arm64 images'
`.text` 204 fell, every one at `size` or `speed`, and none rose: 0.36%
and 0.38% over all of them; at `none` the assembly is unchanged and no
section moved. The arm64 size baselines move and are recorded from the
batch's gate. An LLDB stop in `advance` at
`main.ldn:97` is `ldr d19, [x2, #0x8]` reading `bodies[0].y` with x2
`&bodies[0]`, the same variables visible as at the base; the GDB
sessions of `scripts/debug.sh --target=linux-arm64` passed. arm64's
images at `none` emit what they did.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.61 — A copy's own leaf calls copied too

Status: complete
Depends on: R16.10

The inliner copies one level: a body it copies keeps its own calls to
leaves of a few instructions, such as `mem.length`, so they stay calls,
and an `inout` field's address is not taken as a carrier. On
k-nucleotide, whose `core/map` lookup is most of its 7.3 times C's time
on x86-64, copying them took 19.8% of instructions on x86-64 and 17.6%
on arm64, and cycles 35% at a 2,500,000-line input (hand patch, spread
at most 3.2%); on the library's workloads random-next 19.4%,
bits-ones-u64 21.9% and the map operations 7% to 12%. Constant folding
after the copies and a rotate recognised as `rol`/`ror` then take
random-next to 48.0% fewer on x86-64 and 33.0% on arm64. A copied body
nested in another must still be described to the debugger as its
chain, and `--build-report`, which says why a call was not copied but
never lists a call inside a copied body, lists them.

Exit evidence: k-nucleotide and random-next counted on x86-64 and arm64
and timed on both hosts against the base; the build report naming a
nested copy; a GDB and an LLDB stop inside a copy within a copy; no
other combination over its own.

Done: at `speed` the inliner copies in up to three rounds, each after the
first considering only the calls inside the copies the round before made,
by the same rules and within the caller's one growth bound, a routine
with copies of its own copied with them and no recursion unrolled; each
copy made inside another names it as its parent, so DWARF nests the
inlined subroutine and CodeView's inline site is `within` the outer copy
(D4540). The build report's `copies` rows now include the calls inside
copies, each naming in `within` the routine whose copy it stands in
(D4541): the stream's finding that `--build-report` never listed such a
call is fixed by it. A routine that writes nothing but its own frame reads
a by-value argument where its call was handed it, through an `inout`
parameter's address or an address slot of the copy's own for a field;
for any other routine such a call stays a call (D4542). Simplification
carries a copy's parameter that its fold makes constant into the next copy
(D4543), so `random.next`'s rotations become `rol`/`ror` through D1624
with no change to a backend. On x86-64 at `speed` k-nucleotide falls from
8,607.7 to 6,638.1 million instructions (−22.9%, cycles −13% to −15% on
a loaded host), `random-next` from 175.0 to 69.0 million a rep (−60.6%,
cycles −63%), `bits-ones-u64` from 128.0 to 88.0 million and the map
operations by 9.5% to 15.1%; on arm64 under QEMU k-nucleotide from 884.9
to 683.9 million (−22.7%), `random-next` from 212.0 to 118.0 million
(−44.3%) and the map operations by 9.9% to 14.6%; timed on one of an
arm64 host's big cores, medians of seven interleaved runs, k-nucleotide's
cycles at the 2,500,000-line input fall 16.0% and `random-next`'s 50.7%. Of RV64's 612
instruction counts 204 fall and none rises; Cortex-M0's 648 and every
firmware image are unchanged, as are every image at `none` and `size`, so
no board's hardware record moves. Hosted images at `speed` grow, x86-64's
text by 3.3% for the library's data workloads and 4.5% for k-nucleotide,
and compiling at `speed` takes 11% more instructions. GDB and LLDB stop
inside `registers.ldn`'s `nested_leaf`, copied within `nested_middle`'s
copy in `nested_outer`, and show all three frames with their variables.
Found on the way: `activations.py` reading a backticked `compiler` as the
directory, the defect `SR-2950` records, and `--emit ir` naming
specialized routines `-`, merged into `SR-3051`.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.62 — A trap site in a few bytes

Status: complete
Depends on: R16.10

Each check's failure path in a hosted image is about twenty bytes of
code and its own message string: 335 identical sequences are 19% of
fannkuch-redux's `.text` on x86-64 at `size/auto` and their strings 94%
of its `.rodata`. A site that calls one shared reporter followed by a
6-byte record of line, column, file and kind, from which the reporter
writes the same message, takes `.text` and `.rodata` together 27.3%
smaller over the seventeen x86-64 workloads (20.6% to 38.5% each);
`.text` alone, the call and an offset to the message, 7.7% on x86-64,
10.4% on arm64 and 8.8% on RV64's fannkuch-redux (assembly rewrites,
each workload's output and two trap fixtures' messages and signals
unchanged). The debugger's backtrace and the panic map still find the
site, from the return address. Darwin, FreeBSD and Windows take the
same form.

Exit evidence: every hosted size baseline's `.text` and `.rodata` below
the base; the trap fixtures' messages and statuses unchanged on every
hosted target; a GDB and an LLDB backtrace from a trap naming its source
line; no other combination over its own.

Done: a failed check in a hosted image calls the default report's writer
and six bytes follow the call, LINE*4096+COLUMN and FILE+KIND*8192, FILE an
entry of one table of kinds' endings and file names; the writer forms
D361's line, byte for byte, in 128 bytes of its stack, and a site that does
not fit the record keeps its whole line in the table (D5020). `measure.py
size` over the seventeen hosted workloads at `size/auto`, against the
base's baselines: `.text` and `.rodata` together 27.0% smaller on Linux
x86-64, 27.6% on arm64, 24.4% on RV64, 26.7% on Windows x86-64 and 27.6% on
Windows arm64, and no workload's `.text` or `.rodata` larger at any profile
on any of them; every firmware configuration's sections are unchanged. The
thirteen `trap_report:` runtime fixtures write their lines with the same
statuses on Linux x86-64, arm64 and RV64 at three profiles, the GDB lane's
new trap stage and the Linux LLDB lane's new trap session name the check's
line in the frame above the writer, and FreeBSD's lane runs that session
too. Two findings fixed: x86-64's Linux writer kept no frame record, so
LLDB showed the failed check's caller in place of its frame (D361 said it
kept one); and at `speed` with `--debug=full` a copied routine's scope
that held only a copy made inside it named an abstract DWARF block nobody
defined, so `runtime/caller-site-trap`'s assembly did not assemble on any
target, now a plain lexical block (`debugging` case `nested copies name
defined scopes`). `scripts/records.py` drops a record's position and does
not follow the table, so a digest still ignores where a check is;
`compiler/tests/records/math-f32-exhaustive.json` read stale at the base
already and still does.
Batch 22's arm64 timing found a defect of the item's own: arm64's emitter
read a check's comment and record lines as unknown, ending a branch-reach
region at each, so every check after a routine's first report site took
the long form, and fannkuch-redux, regex-redux, fibre, thread and
library-methods ran 7% to 13% slower at `speed` (measure-time 47903256464);
the lines are now sized, and the `driver` case `report sites are reached
directly` holds it.

Landed in batch-22 with three other items, the roadmap text and the
register sweep of 2026-12-07, on gate 47932822101 and boards 47932841416
on 94c9778aa, over main e570a64cb. Its first gate, 47904318544 on
3be7195b1, failed in R16.62's `stack report` tests alone, which still
held the default report's old figure, fixed in 784dfc5ca; its
`cortex-m-corpus` timed out two M7 programs on a runner slower in every
lane, with images identical to batch 21's. Boards 47903256464 on that
head passed every leg but timed `linux-arm64` 7% to 13% slower in five
workloads, R16.62's far branch forms, fixed in 94c9778aa and timed back
to the base on an arm64 core before the gate's figure. Before the first
push, R16.62's D5020 began a line with a number and was rendered as a
list, fixed in 0b9a9be4b, and the rig re-recorded R16.68's six moved
board images, rp2350_hazard3, esp32c3 and esp32c5 in both layouts, in
1db12ebd6; every other image matched its record. The gate's sizes and
counts are recorded in 8450f98d9 and the boards' cycles in 6e2c439cb.

### R16.63 — A check the operands' ranges prove is removed

Status: complete
Depends on: R16.10

Checks that facts the IR already has prove: an index sum that cannot
overflow because a slice's length is at most the largest count of its
elements (spectral-norm), a range check after a guard on the same
length and an atom validated twice (k-nucleotide), a shift whose count
is below the width keeping its `>= width` guard (`core/big`'s limb
shifts), a SWAR sum that cannot overflow (`bits.ones`), and a checked
product of operands within 2^31 in magnitude. Measured by hand patches:
spectral-norm 19.2% fewer instructions on x86-64 beyond R16.65's
copies, k-nucleotide 11.9% beyond R16.61 and R16.64, pidigits 19.4% on
x86-64 and 20.2% on arm64 from the shift guard, bits-ones-u64 10%, and
fourier-q31 on Cortex-M 6% beyond R16.55. It meets the indexed checks of
`R551-12` and leaves the row open for its other parts.

Exit evidence: each named workload counted before and after on the
targets above; runtime fixtures that still trap at each check's edge;
no other combination over its own.

Done: at `size` and `speed` the simplifier bounds a slice's length by the
largest count of its elements (D4740), adds, subtracts and multiplies two
varying operands' bounds and proves the operation when they fit, through
a conversion, a negation and a division by a constant (D4743); a slot
holds the bounds of everything stored into it, an `if` expression's arms
among them (D4741); an unsigned value less a part of itself cannot borrow
(D4742); and after a call of a routine that returns only when one bool
argument is true, `panic.require`, that argument's comparison holds,
through an `and` too (D4745). A shift whose amount is so proved below
the width is marked, and x86-64, arm64, RISC-V, Xtensa and Cortex-M's
word shifts leave out the width test; x86-64 and arm64 shift where the
result lives (D4744). Counted at speed against R16.61's 736b6b2cb,
outputs identical: on x86-64 (perf `instructions:u`) spectral-norm 1000
falls 13.9% (1,440,988,602 to 1,240,948,552), pidigits 2000 12.2%
(2,286,998,523 to 2,006,896,613) and `bits-ones-u64` 18.2% a repetition
(88,000,160 to 72,000,129); on arm64 (QEMU's count) 16.6%, 15.2% (pidigits
1000) and 20.3%; fourier-q31 on Cortex-M 53.7% at armv6-m (7,187,307 to
3,324,640) and 21.0% at armv7-m (3,401,464 to 2,686,874), its four
products proved. pidigits falls less than the stream's 19.4%, which also
hoisted `32 - count` and the element addresses out of the loop.
k-nucleotide does not move (6,638,118,519 to 6,638,023,756): its guard
then range check on one length and its atom validated at each
comparison are not taken, and are SR-3070; the indexed checks of
`R551-12` are met in its spectral-norm and q31 forms and the row stays
open for its other parts. On the base's tree every `size` and `speed`
image of every target shrinks, by 0.9% to 1.7% of their code and data
(0.02% to 0.06% on Windows), no configuration grows, and no RV64
configuration counts more instructions, spectral-norm 18.8% fewer at
speed; every size and instruction baseline but `none`'s moves. The
runtime fixtures `ranged-sum-past-its-bounds-traps`,
`ranged-product-past-its-bounds-traps`,
`ranged-difference-past-its-bounds-traps` and
`required-bound-past-its-edge-traps` trap at each check's edge, and
`ranged-checks-at-their-edges` runs every proof at its limit.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.64 — An aggregate read where it lies

Status: complete
Depends on: R16.10

A copied call's aggregate result is copied out before it is read, and a
key or seed is copied for every probe; a by-value aggregate parameter
that the callee never writes is copied in its prologue, `core/regex`'s
`expand` and `next_match` 2,152 bytes a call. Read in place: after
R16.61, k-nucleotide 30.2% fewer instructions on x86-64 (hand-written
probe loop), and with R16.61 and R16.63 50.7% fewer on x86-64, 47.8% on
arm64, and 45.8% fewer cycles at a 2,500,000-line input; regex-redux
9.1% fewer cycles on x86-64 and 19.7% fewer instructions on arm64. A
parameter may be read in place only where no store in the callee
reaches the argument's origin. It takes `SR-2543`'s part about a copied
body's argument. Taken after R16.61.

Exit evidence: k-nucleotide and regex-redux counted on x86-64 and arm64
and timed on both hosts against the base; a fixture whose callee writes
through another path to its argument's origin, still correct; no other
combination over its own.

Done: at `speed` a local aggregate only ever filled by whole copies and
otherwise only read is read where its copy read from while no write that
could reach those bytes comes between, on every path (D4760): the
bucket `core/map`'s probe copied twice and its key copied for each
comparison, and the 2,152-byte `regex` `next_match`'s copy of
`found_span` copied to read one field, are now read in place. A by-value
parameter is read where its caller keeps it, whatever its routine
writes, when `Landin.IR.Origins`, a whole-program analysis of where each
argument may lie, finds every call's argument in private frame slots
that no `inout` argument or result destination of the same call may
reach (D4761), so `expand`'s entry no longer copies the `regex`. On
x86-64 k-nucleotide falls from 6,638.1 to 4,711.3 million instructions
(−29.0%) and regex-redux from 4,420.2 to 4,345.5 million (−1.7%, each
2,152-byte `rep movsb` one instruction); on arm64 under QEMU
k-nucleotide from 683.9 to 580.1 million (−15.2%) and regex-redux from
5,942.5 to 4,266.9 million (−28.2%). Cycles on the arm64 host, on one
of its fast cores: k-nucleotide at the 2,500,000-line input 8.50 to 6.22
billion (−26.8%), regex-redux 1.25 to 0.83 billion (−34.0%), spread at
most 4.1%; on the loaded x86-64 host k-nucleotide −33% to −37% (spread
up to 61%) and regex-redux −26% to −29% (spread at most 4.4%). Of RV64's
612 instruction counts the 204 at `speed` fall, k-nucleotide by 49.4%,
and none rises; of Cortex-M0's 648 the 96 at `speed` fall, by 2.2% to
18.2%, and none rises. Every image at `speed` shrinks, x86-64's text by
0.9% to 6.0%, arm64's by 0.3% to 3.4%, Cortex-M0's, RV32's and Xtensa's
where they change by up to 4.8%, 4.3% and 36.3%; nothing at `none` or
`size` moves, and every board image is the same bytes, so no hardware
record moves. Compiling at `speed` takes 4% to 6% more instructions.
`runtime/aggregates-read-in-place-keep-their-bytes` holds the copies'
bytes against writes through an `inout` place, a pointer, places passed
on, an element store, a writing call and a callee writing the storage its
argument was copied from. A review found three cases the first version
did not guard, none of them reached by a program here: a local read in
place passed to a parameter the analysis had fenced on the local's own
storage, an indexed address formed through a view, and a call's result
destination; each is guarded. `SR-2543`'s part about a copied body's
argument is taken for aggregates; n-body's scalar square-root operand
stays with R16.65. `dfa_forward`, reached through the engine table,
still copies its `literal_set`, its callers unknown. Filed: `SR-3080`,
a run's summary naming no failed case.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates. Origins now answers every parameter's retention and every
slot's privacy in one backward walk, and In_Place judges a large
routine's locals by epochs and dominance past a bound of a million
block-candidate pairs, the block walk unchanged below it.

### R16.65 — Values kept out of the frame on the hosted backends

Status: complete
Depends on: R16.10

The rest of `SR-2543` and the copies the hosted allocators leave:
spectral-norm copies each value it moves between its routines' slots
(27.8% of its instructions on x86-64, 16.6% on arm64, cycles 18% on
x86-64), n-body's `advance` forms an address it already holds and passes
the square root's operand through the frame (21.3% of instructions),
fasta reloads its seed and copies floats (3.7% to 10.0%), and
`core/big`'s limb loops zero-extend what is already extended, mask
before a store that truncates and keep invariants in the frame (pidigits
22.1% on x86-64, 16.6% on arm64; R22's measurement of
`add_multiply_limb` puts it at 15 instructions a limb against gcc's
10). Each figure is a hand patch measured alone; together they are not
measured. Takes `SR-2543`.

Exit evidence: spectral-norm, n-body, fasta and pidigits counted on
x86-64 and arm64 and timed on both hosts against the base; n-body's
`sqrtsd` reading its register; no other combination over its own.

Done: a copy reads a scalar argument it only reads in its caller's
slot, looking through lowering's temporaries, and an unchanged variable
is loaded again after a copy rather than carried in a slot (D4700,
D4701, D4709); the copied parameter's alias is described through that
slot's register (D4702), and a `for` element's carrier may hold one
(D4718). x86-64 makes a float quotient in its own register and its
square root reads its operand's (D4706, D4710), gives floats D2654's
and D2157's registers (D4712), holds a short-lived slot of several
blocks over a span (D4703), lets a rewrite chain pass a commutative
right operand and end at a store read after (D4716), narrows and widens
in place (D4705, D4714, D4715), converts a register-held integer where
it is (D4707) and divides by a power of two in place (D4708); arm64
makes a float in a dying operand's register (D4711); hosted
simplification narrows `x & mask` without the mask and forwards a store
through an address to the next load (D4704, D4717), and hoisting moves
widening conversions (D4713). Instructions at speed, base 369fdbe13 with
R16.60 merged: spectral-norm 1000 1,441.1 M to 1,121.1 M on x86-64
(-22.2%) and 961.0 M to 801.0 M on arm64 (-16.6%); n-body 1,000,000
892.0 M to 772.0 M (-13.5%) and 833.0 M to 773.0 M (-7.2%); fasta
2,500,000 1,902.1 M to 1,818.7 M (-4.4%) and 1,979.4 M to 1,917.5 M
(-3.1%); pidigits 2,290.5 M to 1,915.6 M at 2000 (-16.4%) and 453.0 M to
420.3 M at 1000 (-7.2%). Cycles, medians of interleaved runs on one
core: on a Cortex-X925 spectral-norm 3000 -41.5%, n-body 5,000,000
-8.3%, fasta 10,000,000 -3.2% and pidigits 4000 +0.7% (spreads at most
0.4%); on an EPYC 7302 at load 40, spectral-norm -19.2%, n-body -20.0%,
fasta -8.5% and pidigits -9.6% (spreads up to 6%). n-body's `sqrtsd`
reads `%xmm12`. Every output is identical. Of the other hosted
workloads' 60 counts at size and speed on both targets, all fall or
hold but four x86-64 `speed` ones: k-nucleotide +0.3%, `library-text`
+0.3% and the fibre and thread switch counts +0.4%. Left of `SR-2543`:
loads through a reference parameter moved before a loop, a field the
loop updates kept in a register, `core/regex`'s DFA locals,
`text-parse-f64` at two placements, and a `for` element described
through its carrier.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.66 — The high half of a product as one instruction

Status: complete
Depends on: R16.10

`SR-2756`'s high product: `bits.multiply_wide_u64` and `math`'s
`multiply_high` are built from four 32-bit products on every target,
where x86-64 has `mul` and `mulx`, arm64 `umulh` and RV64 `mulhu`. An IR
operation for it, lowered on 32-bit targets as today: the
bits-multiply-wide workload 28.6% fewer instructions on x86-64 (hand
patch). It is what lets `core/big` use 64-bit limbs on 64-bit targets:
R22's measurement of such kernels, hand-written with `mulx` and `adc`,
found divide 86%, power-modulo 70% and multiply 47% fewer instructions,
which R22's own items take on. A float's bits as a register move, `fma`
and `sqrt` inline, and RISC-V's constant 64-bit shifts, the row's other
parts, are taken if measured cheap here and left in the row otherwise.

Exit evidence: the IR operation selected on x86-64, arm64 and RV64 and
lowered on every 32-bit target, a runtime fixture of its edge cases on
each; the bits-multiply-wide workload counted before and after; no
other combination over its own.

Done: at `size` and `speed` on x86-64, arm64 and RV64, simplification
turns the high word of a `u64` product written as four products of
32-bit halves, in any order, checked or wrapping, into the new IR
operation `Multiply_High`, selected as `mulq`, `umulh` and `mulhu`; the
32-bit targets keep the products, which is how they multiply, so no
firmware image moves (D4820). The replaced sums and products go once
nothing reads them, and `bits.multiply_wide_u64` is one expression, since
a named step keeps its store for the debugger and with it every product.
`bits-multiply-wide-u64` a million products: x86-64 105.0 M instructions
to 81.0 M (-22.9%; the round's 28.6% was measured before its products
were proved), arm64 90.0 M to 75.0 M (-16.7%), RV64 205.0 M to 147.0 M
(-28.3%), checksums unchanged. `runtime/high-product` checks the edges on
every hosted target and Cortex-M0 at every profile. The row's other
parts were not measured here and stay in `SR-2756` (Q-865).

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R16.67 — RV32 code as dense as Thumb's

Status: complete
Depends on: R16.10

`SR-2390`: rv32imc's `.text` is 1.68 times armv6-m's over the eighteen
firmware workloads at `size/auto`, integer code as much as float.
Measured by assembly rewrites, each image run to its status 42: the
RISC-V backend's `.option norelax` keeps every call at eight bytes
(2.2%); a 64-bit value passes through fixed registers and scratch slots
and is copied back and forth (3.3%); frame slots addressed below `x8`
have no compressed form, where from `sp` they would (the rest with the
next); an address formed in a scratch register is folded into the
access. Together: `.text` 10.3% smaller at `size/auto`, 7.7% at
`speed/auto`, 26.0% at `none/off`, the ratio 1.68 to 1.52 and
`inverse4`'s 1.84 to 1.40; `geometry-matrices-f32` and five other
fixtures come under their RV32 lanes' 32 KiB at one or more profiles,
both `log_gamma` fixtures at `speed/auto`. The row's 1.3 is not reached;
what is left in `inverse4` is calls and argument moves, which the item
measures and records.

Exit evidence: every RV32 size baseline below the base at each profile;
the fixtures above executed on their RV32 lanes, their `limit`s lowered
in `compiler/tests/cortex-m/corpus.json`; the RV32 boards' cycles from
the batch's boards; no other combination over its own.

Done: once a routine is written, RV32 folds an address formed in a
scratch register into its one access, forwards a word reloaded from an
x8 home from the register it was stored from, drops a copy written over
before it is read and, without debug output, a store no load reads where
no frame address leaves the routine, and reaches a home from sp wherever
sp's depth below x8 is one on every way in, which the compressed forms
then take (D4660); the linker relaxes RV32's calls and addresses, the
firmware entry and vectors keeping `norelax` (D4661). Over the eighteen
firmware workloads rv32imc's `.text` falls from 156,800 to 138,122 bytes
at `size/auto` (-11.9%), from 146,792 to 133,366 at `speed/auto` (-9.1%)
and from 258,944 to 187,122 at `none/off` (-27.7%), every image returning
42 on QEMU's `sifive_e`, and its ratio to Cortex-M0's from 1.68 to 1.48,
1.58 to 1.43 and 1.57 to 1.14; all 324 RV32 sizes fell, rv32imac's by
9.5% to 29.2%, and no other section moved. `geometry-matrices-f32`'s `inverse4` is
2,568 bytes against Thumb's 2,010, 1.28 times where it was 1.84; `minors`
1.37 where it was 2.12, what remains being a 368-byte frame whose homes
past 252 bytes from sp have no compressed form, and calls with their
argument moves. On the RV32 lanes 33 fixtures' esp32c3 limits and 47
fixtures' sifive-e limits are gone, every profile now fitting and
executing; `math-log-gamma` and `math-log-gamma-f32` execute again, on
sifive-e at size/off, size/auto and speed/auto and on esp32c3 at
speed/auto, as do `special-exponential-integral`, `complex-atanh-f32`,
`complex-arctangent-f32` and `sparse-poisson-cg` at those profiles on
sifive-e; the limits left record their new figures, and
`library-map-reserve-after-removal`'s size/off image, which now fits
esp32c3's flash, records the stack overrun sifive-e already did; both
lanes then run their 5,187 programs with no limit stale, 3,796 and 3,860
executed. The pass costs a few percent of an ordinary RV32 compile, and
27% of a 5.1 s release compile of `r450-review-backend-large-routine`'s
1.27-million-line routine at none, with 0.2 GiB of memory more; the
debug and release compilers emit the same RV32 assembly for all 5,736
requests of the corpus. The three RV32 boards' images move, the Arm
and Xtensa ones are byte for byte the base's. Friction filed as
`SR-3030`: the corpus runs one program at a time unless
`LANDIN_CORTEX_JOBS` is set, which `--help` does not say, and keeps 28
GB of images.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.68 — RISC-V reaches an element from its address

Status: complete
Depends on: R16.10

fannkuch-redux's swap loop on RISC-V takes 33 instructions a round where
12 do: the element's address is not folded into the access (x86-64's
D2573), a loaded byte is extended again (arm64's D2654) and steps are
not immediates. A rewritten loop: fannkuch-redux 24.4% fewer RV64
instructions. Taken after R16.54, whose copies sit in the same routine.

Exit evidence: fannkuch-redux's RV64 instructions and the RV32 boards'
cycles against the base; no other combination over its own.

Done: at `size` and `speed` RISC-V forms an element's address once, and
each access the temporaries carrying it reach reads or writes at offset
zero from the register it is held in, the temporaries moving nothing
(D5040, D2573's RISC-V form); a load is made in its result's register
and not extended again, and an access, a store and an element's address
read a held address, value, index or base where it is held (D5041,
D2654's); a constant of at most 2047 that one unchecked addition or
subtraction reads is its `addi` immediate (D5042). The swap loop falls
from 33 RV64 instructions a round to 13, one bound's `li` more than the
prototype's. At rv64gc `speed-auto` fannkuch-redux runs 1,666,963
instructions, from 2,655,676 (-37.2%; the prototype rewrote the loop
alone), n-body 17.0% fewer, reverse-complement 16.9%, spectral-norm
12.8%, fasta 12.6% and the other twelve workloads 3.6% to 11.0% fewer;
at `size-auto` 2.9% to 34.2%. All 408 RV64 counts at `size` and `speed`
fell, every RV64 `.text` there 2.5% to 5.2% and every RV32 one 0.4% to
10.3% (216); none rose, and `none` emits what it did. The three RV32
boards' images move, rp2350_hazard3, esp32c3 and esp32c5 in both
layouts, and every Arm and Xtensa image still matches its hardware
record (`environments/boards/build.py --mode both`).
`backend/RISC-V reaches an element from its address` holds the loop's
text at `size` and `speed`.

Landed in batch-22 with three other items, the roadmap text and the
register sweep of 2026-12-07, on gate 47932822101 and boards 47932841416
on 94c9778aa, over main e570a64cb. Its first gate, 47904318544 on
3be7195b1, failed in R16.62's `stack report` tests alone, which still
held the default report's old figure, fixed in 784dfc5ca; its
`cortex-m-corpus` timed out two M7 programs on a runner slower in every
lane, with images identical to batch 21's. Boards 47903256464 on that
head passed every leg but timed `linux-arm64` 7% to 13% slower in five
workloads, R16.62's far branch forms, fixed in 94c9778aa and timed back
to the base on an arm64 core before the gate's figure. Before the first
push, R16.62's D5020 began a line with a number and was rendered as a
list, fixed in 0b9a9be4b, and the rig re-recorded R16.68's six moved
board images, rp2350_hazard3, esp32c3 and esp32c5 in both layouts, in
1db12ebd6; every other image matched its record. The gate's sizes and
counts are recorded in 8450f98d9 and the boards' cycles in 6e2c439cb.

### R16.69 — Xtensa places a routine whose scratch finds no register

Status: complete
Depends on: R16.10

At `speed` the Xtensa backend gives up placement for a whole routine
when one scratch web finds no register: `firmware-fourier-q31`'s
`passes_q31` then runs from the frame, 12,707,355 cycles on the ESP32
at `speed-auto` against 5,237,142 at `size-auto`, whose code differs
only by that routine (the boards' baselines, found by a diagnostic patch
kept off any branch). Spilling that one web instead is worth up to 59%
on both ESP32 boards; it is a bound, since Espressif's QEMU counts no
instructions.

Exit evidence: fourier-q31's ESP32 and ESP32-S3 cycles from the batch's
boards against the base; no other combination over its own.

Done: at every profile Xtensa's placement keeps a scratch word's web
that finds no register in a home laid out for it, where it gave up the
whole routine (D4640). `firmware-fourier-q31`'s `passes_q31` is placed at
`none` and `speed` too, 1,238 lines at xtensa-esp32 `speed-auto` where it
was 3,983. Over the measured set only fourier-q31's twelve Xtensa
configurations change, `.text` 31% to 41% smaller (16,936 to 11,112 bytes
at xtensa-esp32 `speed-auto`, 18,612 to 12,788 at xtensa-esp32s3). The
refusal was commoner than the workloads showed: 114 runtime fixtures hold
a routine now placed, mostly at `none`, among them `core/line`'s
`divisor`, which the boards' serial ports call, so the ESP32 and ESP32-S3
board images move and their hardware records are to be recorded again. The
boards' fourier-q31 cycles come from the batch's boards.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.70 — A distinct scalar passed as its base

Status: complete
Depends on: R16.10

`SR-2340`: a `distinct` scalar crosses every call as an aggregate,
passed by address and copied in byte loops; `fractional.multiply` of two
q15 values runs 229 instructions on the Cortex-M0 where its body is
about ten. Copying two-byte shapes by halfwords alone, a lower bound,
took fourier-q15 17.7% fewer instructions with R16.54's copies and
fractional-q15 7.7% (hand patches). Passed, returned and held as its
base, its C transport and debug description unchanged.

Exit evidence: `fractional.multiply` of two q15 values costing what
`i16` arithmetic does, fourier-q15 and fractional-q15 counted on both
Cortex-M levels; no other combination over its own.

Done: a `distinct` type over a plain scalar crosses a Landin call as its
base (D4840). `Landin.IR.Distinct_Scalars`, the pipeline's first pass at
every objective, rewrites each signature that names one, has each caller
read the value and store a returned one, carries the routine's parameter
and result in the scalar, describing the declared slot by that scalar as
its one piece, and makes a whole copy or clear of the value one load and
store (at `speed`, only a copy out of a frame slot, so D4760 still reads a
local filled from memory in place). An erased receiver, a C, external,
linked, machine-convention or variadic signature, and a result that can
fail keep their transport; `runtime/distinct-scalar-transport` holds each.
`multiply_q15` is now the routine written on `i16`, instruction for
instruction, and a call of `fractional.multiply` on two q15 values on the
Cortex-M0 at `speed/auto` 131 instructions, from 212; the rest is the
generic routine's evidence call. Counted by `measure.py instructions`
against the item's base, fourier-q15 runs 11.8% fewer at armv6-m
`speed-auto`, 18.3% at `size-auto`, 15.3% and 22.5% at armv7-m;
fractional-q15 3.9% and 15.8%, 5.2% and 20.3%; the other q15 and q31
workloads 1.2% to 11.1% fewer, and every other Cortex-M configuration
unchanged, none over its own. RV64 runs fewer instructions in all 612
configurations, k-nucleotide 2.4% to 4.5% fewer, the rest under 0.2%.
The inliner renumbers a copied slot's piece, which only scalar
replacement had named before. The debug description is unchanged: a
moved parameter is still a formal parameter of its distinct type, and
DWARF and CodeView find it through its piece, available from entry; at
`size` and `speed` it is `<optimized out>` once its register is reused,
as a scalar parameter's is. `SR-2340` is settled and deleted; its other
half, `map.at_or_insert` dearer than `map.at` and `insert` with the
crossing gone, is merged into SR-3070, the same lookup's row.
Measuring met `SR-2880` again (a relative `measure_count.py --output`, no
`--library` for `measure.py instructions`), recorded there.

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R16.71 — Counted loops over slices vectorized

Status: complete
Depends on: R16.10

After R16.53, a counted unit-stride loop over slices with no
loop-carried value but its index, such as an `axpy`, a fill, a copy, a
wrapping integer map or `core/big`'s limb shifts, runs its body on a
vector register's lanes with a scalar tail; slices that may overlap are
tested at run time with the scalar loop as the fallback, and a search
that exits early leaves at the first lane that matches. A reduction is
not reordered ([0590]) and no product and sum are fused. Measured:
pidigits' two limb-shift loops, 40% of its run, take 33% less time with
SSE2 by hand; a C reference of the same loops, an upper bound, gives
`axpy` 44% fewer instructions at x86-64-v1 and 71% at x86-64-v3 and a
byte search 55%. Taken after R16.53.

Exit evidence: pidigits and a `numeric/dense` matrix-vector product timed
at both x86-64 levels and on arm64 against the base; runtime fixtures of
overlapping slices, tails and early exits; no other combination over
its own.

Done: a counted loop over slices runs on a vector register's lanes at
`speed` on hosted x86-64 and arm64 (D4780): `Landin.IR.Loop_Vectors`
puts a copy of the loop in front of it, which runs whole vectors of
iterations behind run-time guards, and the loop itself runs the tail and,
when a guard fails, everything. Lanes cover float arithmetic, wrapping,
bitwise and complemented integers, unsigned shifts by one amount, fills
and copies, a body that branches on a condition the loop never changes,
counting down as `core/big`'s `shift_left` does, `usize` indices stepped
beside the counter, and searches that leave for the scalar loop when any
lane matches, so it stops at the first. Slices that may overlap are
tested at run time, or refused when one slice and one index say so at
compile time; a field of storage whose address is taken, as `numeric/dense`
reads its parameters', is guarded against the store (D4781). Nothing
carried from one iteration to the next is vectorized, so no reduction is
reordered and nothing is fused. The IR gained a vector `Load_Indirect`
and `Store_Indirect`, bitwise, complement, shift and equality lanes and
`Any_Lane`, which both backends select (D4782). Measured base `4234d9e41`
against this: pidigits 4,000 takes 30.7% fewer instructions at
`x86-64-v1`, 33.6% at `x86-64-v3` and 29.7% on arm64 (QEMU), and 34% less
time at `x86-64-v3` (0.675 to 0.445 s) and 19.5% on arm64's Cortex-X925
(0.383 to 0.308 s); `numeric/dense`'s `multiply_vector` of a 1,000 by 1,000
matrix laid out by columns takes 57.5% fewer instructions at `x86-64-v1`,
79.3% at `x86-64-v3` and 62.1% on arm64, and 71% less time at
`x86-64-v3` (3.46 to 1.02 s) and 59% on arm64 (1.62 to 0.67 s). A
matrix laid out by rows takes the dot-product path, a carried sum, and is
unchanged. The x86-64 times are medians of seven interleaved runs pinned
to one core of a loaded host, the arm64 ones of a quiet one; the
`x86-64-v1` times were too noisy there to state. `runtime/counted-loops-on-lanes`
checks every shape against a loop that stays scalar, at every profile
and at `x86-64-v1` to `v3` and arm64. Speed images grow: `numeric/dense`'s
workload's text by 6.5% to 7.1%, pidigits' by 3.9% to 5.4%. Nothing says
yet which loops ran on lanes or why one stayed scalar: `SR-3090`.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates. Loop_Vectors now makes a loop's tables only after its head
and latch tests pass; a routine with many loops still costs loops times
its size, which no scaling family measures.

### R16.72 — arm64 holds register-sized arrays in V registers

Status: complete
Depends on: R16.53

R16.53 held an array of a vector register's size in XMM and YMM registers
on x86-64 (D4560); arm64 keeps D209's element loop, though every arm64
level has NEON's 32 V registers of 16 bytes. `Landin.Targets.Levels`'
vector size for `armv8-a` and `armv8.1-a` becomes 16 bytes, and the arm64
backend takes D4560's vector values and slots: Q-register moves, loads and
stores, `dup` for a broadcast, `ins` and `umov` or `mov` for a lane, and
`fadd`, `fsub`, `fmul`, `fdiv`, `fneg`, `add`, `sub` and `mul` on `.2d`,
`.4s`, `.8h` and `.16b` arrangements, a 64-bit lane's wrapping multiply
keeping the loop. AAPCS64 keeps only the low halves of v8 to v15 across a
call, so no vector interval crosses one in a V register. Measured by hand
on `core/dense`'s 4 by 2 kernel under QEMU, NEON with multiply and add
took 51% fewer instructions.

Exit evidence: `runtime/vector-lanes-in-registers` on linux-arm64,
darwin-arm64, freebsd-arm64 and windows-arm64 with its vector
instructions read from the image; the R16.53 kernel's arm64 instructions
before and after; a GDB and an LLDB stop showing a `[2]f64` in a V
register; no other combination over its own.

Done: arm64 holds an array of 16 bytes, of one fixed-width integer or
float type, whole in a NEON V register (D4720): `armv8-a` and
`armv8.1-a` now have a vector size of 16 bytes, so D4560's lowering and
`Landin.IR.Vector_Slots` apply on every arm64 target, and which lane
multiplies a level has is `Landin.Targets.Levels.Multiplies_Lanes`'s,
8- to 32-bit lanes on arm64. The allocator holds vector values and slots
in v18 to v31 as it holds floats, never across a call or an assembly
block and never in v8 to v15, whose upper halves AAPCS64 does not keep;
a lanewise operation or a lane written takes over a vector operand that
dies at it, which keeps an array literal's insertions in one register.
Selection writes `ldr q` and `str q`, `dup`, the `.2d`, `.4s`, `.8h` and
`.16b` forms of `fadd`, `fsub`, `fmul`, `fdiv`, `fneg`, `add`, `sub` and
`mul`, `umov` and `mov` of an element, every lane the loop's to the bit:
`runtime/vector-lanes-in-registers` returns 42 on linux-arm64 under QEMU
at none, size and speed, and its linux-arm64 and windows-arm64 images,
and the darwin-arm64 and freebsd-arm64 assembly, carry 47 NEON lane
instructions at size and 49 at speed. The GDB stop `lanes-ready` reads
the `[2]f64` from `$v18` on linux-arm64, as it does from `$xmm8` on
x86-64, and the stop's values are now written as the floats 3.0 and 6.0
and compared as the debugger prints them, which settles `SR-2980`; the
darwin-arm64 LLDB session reads them from `v18` as well on a Mac
(`registers-speed-auto`, 34 checks), and reads an indexed path.
D4560's 4 by 2 kernel with `[2]f64` sums runs 581.4 M instructions at
`armv8-a` `speed`, from 4,521.5 M with D209's loops (87.1% fewer), and
981.7 M at `size`, from 9,922.6 M (90.1% fewer), 6.4% under the scalar
kernel's 621.4 M; checksums equal. No size workload's image moved on
linux-arm64 or windows-arm64 at any level or profile, and every board
image matches its hardware record.
Of the positive and runtime corpus's 111,852 emissions at `none-off`,
`size-auto` and `speed-auto` in both build modes on every target, 72
changed, all on the four arm64 targets and in three fixtures,
`r450-array-arithmetic-source`, `runtime/r450-array-float-order` and
`runtime/vector-lanes-in-registers`, both runtime ones returning their
status on linux-arm64; every other target's are the base's byte for
byte, and the debug and release compilers emit alike.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R16.73 — A float's bits, a fused product, a square root and a wide shift in their instructions

Status: complete
Depends on: R16.10

The backend parts of `SR-2756` that R16.66 left, planned on the
maintainer's answer to Q-865. A float's bits, read as
`ptr(usize(addr x)).val` at 27 sites of `core`, are a store, a reload and
a null check where x86-64 has `movd`, arm64 `fmov` and RV64 `fmv`;
`math.fma` and `math.sqrt` reach the float unit through a routine holding
an `assembler.block` (D2551), which the inliner leaves a call whose
operands pass through memory; RISC-V shifts a 64-bit value by a constant
count with the variable-count sequence, where D4149 gives Cortex-M one to
four instructions; and Cortex-M still decides a checked 64-bit product
whose operands are wider than a word by dividing the type's limit with
`__aeabi_uldivmod`, where RV32 decides it from the high words of the
32-bit partial products. Measured: R22.90's `f32` cosine loop on arm64
took 5% fewer cycles with an `fmov` for its bit cast; a `complex.multiply`
by `fma` at `x86-64-v3` took 2,121 µs where Dekker's product inline took
1,720; and the checked product was 52% of `firmware-fourier-q31` on
Cortex-M0 at `speed/auto` before R16.55 took the case of operands within
a word, from 6,192,800 instructions to 2,565,755. The library's parts of
the row, `bits.read_u32`, `f32` programs on Cortex-M0 without double soft
float and `trig_f32` with the exact product, stay in `SR-2756` for an R22
item.

Exit evidence: a float's bits selected as a register move on x86-64,
arm64 and RV64, and `math.fma` and `math.sqrt` emitted inline where the
target and level have the instruction, each read from the image, with a
runtime fixture of their edge cases, NaNs, infinities and signed zeros
among them, on each hosted target and Cortex-M at every profile; RISC-V's
constant 64-bit shifts on RV32 and RV64 in a few instructions, a runtime
fixture shifting by every count from 0 to 63; Cortex-M's checked `u64`
and `i64` product decided from its partial products with no division, a
runtime fixture trapping on each overflowing case, signed and unsigned,
and the q31 sine's and fourier-q31's Cortex-M instruction counts with `*`
and with `*%` before and after; no other combination over its own.

Done: `compiler.fused_multiply_add` is the float unit's fused multiply-add
where the target and level have it, refused elsewhere with L0700, and
`core/math`'s `fma` uses it in place of its assembly blocks (D5140), so on
the hosted targets `math.fma` is one `vfmadd231`, `fmadd` or `fmadd.d`
copied into its caller; `math.sqrt` already was (D3195). On Cortex-M,
whose firmware is never inlined, `vfma` and `vsqrt` stand inline in
`fma_f64` and `sqrt_f64`. A float's bits read through its own address are
`Bit_Cast` at `size` and `speed` on x86-64, arm64 and RV64, one `movq`,
`fmov` or `fmv` with no address, check or store (D5141). RISC-V shifts by
a constant count with immediates, one instruction on RV64 and one to four
on RV32 (D5150), and Cortex-M decides a checked 64-bit product from its
partial products with no division (D5153). `runtime/math-fma-edges-f64`,
`runtime/math-sqrt-edges-f64` and `runtime/math-fma-sqrt-edges-f32` hold `fma` and `sqrt` to their bits at signed zeros,
infinities, NaNs, single rounding, overflow and subnormals on every hosted
target, at `x86-64-v3` too, and on Cortex-M0, M33 and M7 at every corpus
profile; `runtime/constant-wide-shifts` shifts by every count 0 to 63;
nine `runtime/checked-*-traps` fixtures trap one overflow class each,
signed and unsigned, and `runtime/checked-wide-products-at-the-edges`
holds products at the edges. On the arm64 workstation's Cortex-X925 cores at `speed`,
`library-numbers` fell from 157.5 M cycles to 149.9 M (-4.8%) and 642.4 M
instructions to 577.7 M (-10.1%), `n-body` unchanged; RV64's instructions
fell 4.2% at `speed`, and RV32's `.text` 8.1% at `size`. Cortex-M's
fourier-q31 at `none/off` fell from 5,384,891 instructions to 5,144,104
on `armv6-m` (-4.5%) and 4,575,316 to 4,537,434 on `armv7-m`, `*%`
5,177,676 to 5,094,732 and 4,522,866 to 4,512,882; at `size` and `speed`
its checks are already proved away, so `*` and `*%` count alike, and the
library's q31 sine has no 64-bit product. `SR-2756` keeps its library
parts, open.

Landed in batch-23 with R16.73 and R22.97, the roadmap text of
2026-12-08 and the register sweep of 2026-12-08, on gate 48008150162 and
boards 48008163756 on c46c1524d, over main 6341c88bc. Its first gate,
47983467127 on 7b920e0e1, failed in the harness suite alone, which still
named the switch case by R22.97's old name, fixed in 784af0b3e; gate
47990114924 on 77e420078 found seven corpus image limits R16.73's code had
made stale on RV32 and Cortex-M0, removed in ec3b155c0, and gate
48000392643 found complex-sqrt-f64 still over flash on the RV32 lanes,
whose limits c46c1524d keeps; that gate's `cortex-m-corpus` passed the two
M7 programs an earlier attempt timed out on a runner slower in every lane.
Boards 47990125774 timed `library-linalg` on x86-64 up to twice as slow at
`none` and 12% slower at `size`: R22.97's kernel snapshots its vector
operands with `rep movsb` there, and ab61058ae copies whole 16- and
32-byte array slots through `%xmm0` instead, which brought `size` within
the tolerance and `none` to 1.16 to 1.21 times the base. The maintainer
accepted that cost at `none` in Q-960, so boards 48008163756, every leg of
which passed, failed only in those pairs and one pair its runner moved.
Before the first push the batch's merge left no register row the check
controls could take, fixed in ed8b09d52 and 7b920e0e1, and the rig
re-recorded the thirteen moved board images, every board but esp32 and
esp32s3, in 4d19e8b3b; arm64 timed on a Cortex-X925 core at 0.95 to 1.006
of the base. The gate's sizes and counts are recorded in 2aef501f7 and
the boards' cycles in f8bf64fd2.

### R16.74 — `x86-64-v3` the default level of a hosted x86-64 build

Status: complete
Depends on: R16.10

The maintainer answered Q-905, on what the fused product may
cost where there is no fused multiply-add on 2026-12-07: a hosted x86-64
build, on Linux, FreeBSD and Windows, gets `x86-64-v3` unless it names
another level, so the default has AVX2's fused multiply-add and 32-byte
vectors, and the baseline, `x86-64-v1`, is a level a build asks for with
`--level=x86-64-v1` or the language server's `level` option. The item is
planned on that answer, as R16.73 was on Q-865's, not on a measured gain.
D255 made each family's default the level its backend emitted for before
levels existed; x86-64 becomes the exception, written as a decision in
`spec.md` with the baseline as its alternative, and every other family's
default stays. It is taken after R22.97, whose VEX forms of every SSE
instruction at the AVX levels keep a default build from mixing the two
encodings; R22.99, which fuses `numeric/dense`'s product on every target
alike, does so whatever the default is and does not wait for this one.

What breaks: a default build no longer runs on a processor without the
level, Intel's before Haswell (2013) and its Atom, Pentium and Celeron
cores without AVX2, AMD's before Excavator (2015), and a virtual machine
whose processor model hides AVX2, as QEMU's default `qemu64` does. No
program's text changes and nothing refuses to compile. A libc-linked
Linux executable carries `-z x86-64-v3` and glibc's loader refuses it; a
static Linux executable and every Windows image check the processor
before `main` and end with status 127 (D284, D2475); FreeBSD x86-64 has
neither the loader note nor the check today, so its entry takes the same
check, and no default build on the three dies on an illegal instruction
without a word. The entry's line names `--level=x86-64-v1` as the build
for such a processor. There is no window: like R24's moves it lands on
main, and the capabilities, the target contracts, `refine targets`,
`refine help`'s text for `--level`, the language server's reference and
the tour, which says a level defaults to the oldest processor of the
architecture, say the new default and how to ask for the baseline.

The gate keeps the baseline executed. The x86-64 corpus runs at the
default, now `x86-64-v3`, and one lane runs at `--level=x86-64-v1` at
least every fixture whose code differs by level, the vector arrays,
counted loops on lanes, variable shifts, `math.fma` and assembly at its
level among them, so the baseline's exact emulation of the fused product
stays run. Every place an x86-64 program runs must offer the level:
GitHub's runners and the FreeBSD guests, booted with `-cpu host`, do,
and Wine and the Windows VM take their host's; the debugging lane's
QEMU transport runs `qemu-x86_64` with its default processor, which has
no AVX2, and takes `-cpu max` as `scripts/measure_count.py` does; Windows
on Arm's emulation of x86-64 is checked before a lane relies on it.

Re-recorded once, at the new default: the size baselines of
`linux-x86-64`, `freebsd-x86-64` and `windows-x86-64`, the x86-64
instruction counts, the boards dispatch's x86-64 wall-time references,
`docs/benchmarks.md`, the library's measured costs, the emitted
manifest's and the determinism manifests' x86-64 digests, and the
performance page; and the fixtures and cases that state the default:
`end-to-end/feature-level-default-lacks-bmi2`, which becomes the
baseline's, the driver's case that a build naming its family's default
is the build naming none, which now carries the linker note, the
x86-64 optimization suite's default forms, and the level checks, which
now run at the default. A record measured at the baseline on purpose
keeps it and says so. No board image changes, since no board is x86-64,
and the toolchain's pins do not: only the arguments `refine` gives the
pinned assembler and linker at the default do. Gated alone, as a batch
of one, since the baseline lane and the jobs that name a level change
`.github/`.

The default must not be slower than the baseline it replaces. The
library runs of 2026-12-06, timed at both levels for R22.96's blocks and
not for this, have `sparse-cg-f64` at 1.9 and `sparse-gmres-f64` at 1.5
times the baseline's time at `x86-64-v3`; the item times every recorded
workload at both levels on its own tree before the default moves.

Exit evidence: `x86-64-v3` the default of the three hosted x86-64
targets, a build naming it the build naming none, byte for byte, and a
build naming `x86-64-v1` the build the default was; the decision in
`spec.md` and the documents above saying it; a default build on a
processor without the level refused on Linux, libc-linked and static,
on FreeBSD and on Windows, the entry's line naming the baseline's
`--level`, pinned under an emulated processor without AVX2; the corpus
at the default and the baseline's lane in the gate; every recorded
workload's time and instructions at the default against the baseline's
on the same tree, none slower beyond the runs' drift, or each fixed or
stated; every record above recorded once; no other combination over
its own.

Done: a hosted x86-64 build on Linux, FreeBSD and Windows assumes
`x86-64-v3` unless it names another level, and `x86-64-v1` is the
family's baseline, `Landin.Targets.Levels.Baseline_Level` (D5154). A
build naming `x86-64-v3` is the build naming none, and one naming
`x86-64-v1` the build the default was, byte for byte (FreeBSD's
assembly compared). The default carries `-z x86-64-v3`; FreeBSD, whose C
runtime calls `main` and whose loader reads no note, got the entry check
it lacked: refine's `main` calls `_landin_host_check_level` first, which
`platform/libc/entry` defines above the baseline by FreeBSD's system calls
and refine links into every FreeBSD program (D5155), on all three hosted
backends, held by L0347; linked first as all of `platform/libc`, it
refused `positive/c-packed-records`'s own `send`, which the manifest
found. Every
entry's refusal now ends `a build with --level=x86-64-v1 runs on it`
(D5156). Findings fixed: the checks themselves faulted on a processor
without AVX, a slice copy written as `vmovdqu` at `--optimize none` and a
Windows entry saving XMM6 to XMM15 in VEX form before its check, which
only a FreeBSD guest on QEMU's Nehalem under KVM showed, since QEMU's user
emulation runs AVX whatever processor it emulates: the checks keep no text
in a local and a C routine that never returns saves no callee register,
and `scripts/level_refusal.py`, in the gate's first `rv64-qemu` shard,
reads each system's assembly from its entry to its check at every
objective and refuses any instruction above the baseline, beside running
the static and libc builds under Nehalem (D5157); a thread-storage operand
`%fs:x@tpoff` was taken for a register by D4983's VEX rewriting, so
`runtime/thread-storage-*` did not assemble at `x86-64-v3`; and the
x86-optimization suite's `Emitted` ignored its compilation's level.
Timed on one Zen 2 core of the tree, both levels interleaved: `text-split`
took 1.24 times the baseline's cycles at v3 from a `vzeroupper` before
each call and return of a routine that wrote a YMM register, now made
only at a boundary to code refine did not write (D5158), and
`text-find-byte` 1.19 times, from a search loop rescanning a 32-byte
vector, which now takes 16-byte lanes at every level (D5159); after both
the median operation of the library's 123 is the baseline's, 17 are more
than 10% faster, the dense and sparse solvers 11% to 46%, and none is
slower beyond the runs' drift: `ode-rodas-f64` takes 4% more cycles for
the same instructions, the VEX forms' placement, stated. On a rented
CCX33 (EPYC Milan) the Benchmarks Game's ten took 0.99 of the baseline's
time, geometric mean, and the library's median operation the baseline's;
its two map operations over 1.5 times swing as much at a fixed level and
run the same instructions at both (`library-costs.md`, 2026-12-08). The fixtures that
named `x86-64-v3` name `x86-64-v1`, so every x86-64 lane runs them at the
baseline beside the default; `end-to-end/feature-level-default-lacks-bmi2`
became `feature-level-baseline-lacks-bmi2`; the debugging lane's QEMU
takes `-cpu max`. The FreeBSD amd64 lane passed the level fixtures on the
host's processor (28 of 28, local), and a default FreeBSD build on the
Nehalem guest wrote D5156's line and ended with 127 while the baseline's
ran. Not emulated: a Windows processor without AVX2, which no lane has;
its entry is held by `level_refusal.py`'s reading. Windows on Arm runs no
x86-64 image in any lane. No register row settled or filed; the rows the
activations matched (SR-1118, SR-1895, SR-2145, SR-2223, SR-2337, SR-3050,
`SR-3290`) are about other parts of the files this changed. Gate
48125858666 and boards 48125880567 passed on `9da3b6149`, the sizes it
reported recorded from it; the gate before, 48109371172, found the
script, debugging-lane, scaling and FreeBSD-host failures that commit
fixed, the scaling one a visit of every address exposure for each
routine, which made emission quadratic.

### R16.75 — x86-64's AVX forms write their own destination

Status: complete
Depends on: R16.10

At `x86-64-v3` the backend still selects a float operation as SSE's
two-operand form does: it copies the first operand into the destination
with `vmovapd` and then operates in place, `vmovapd %xmm9, %xmm12; vdivsd
%xmm11, %xmm12, %xmm12`, where the AVX form `vdivsd %xmm11, %xmm9, %xmm12`
takes both operands and writes a third register. The copy is exact to
drop, since its 128 bits are the operation's first source. A rewrite of
that pattern across whole images, each program relinked and its output
unchanged, retired 29.0% fewer instructions on mandelbrot, 11.0% on
n-body, 7.8% on `complex-multiply-f64` and 4.5% on spectral-norm (the
planning round of 2026-12-10, on main `b097f4094`). It is one reason
`x86-64-v3` and `x86-64-v1` retire the same instructions on nine of the
ten Benchmarks Game programs. Zen 2 removes most register moves at
rename, so cycles moved about 1% on the shared host, and on a rented CCX33's EPYC
Milan mandelbrot and n-body took the same time with and without the copies
(0.1% and 0.4%, five interleaved rounds): the gain is in instructions,
code size and the front end. `x86-64-v1` keeps the two-operand form, its
only one. Size S.

Exit evidence: mandelbrot's, n-body's and spectral-norm's x86-64
instructions at `x86-64-v3` against the base; the x86-64 size baselines
re-recorded smaller; no other combination over its own.

Done: D5397. Emission holds a copy of one whole XMM register into another
at a level with AVX until the next instruction is known, and writes an
operation that merges into the copy's destination in its VEX form with the
copy's source as its first source, the copy dropped; anything else, a
label, directive, datum or assembly block's text included, writes the copy
first. Counted under QEMU on the fixtures' own arguments at `x86-64-v3`
`speed`, against the base: mandelbrot 20,650,349 to 14,686,608
instructions (−28.9%), n-body 790,535 to 705,525 (−10.8%), spectral-norm
8,914,480 to 8,514,480 (−4.5%), `complex-multiply-f64` 211,174 to 209,760;
at `x86-64-v1` every one of them unchanged. Not timed again: the planning
round's EPYC Milan runs already found the copies cost no time there.
`x86 opt/AVX forms write their own destination` pins it, and `x86
opt/float registers` finds its whole-register copies at the baseline,
since the default level has none left there. No register row settled or
filed; the activations matched none. The x86-64 size baselines shrink at
`x86-64-v3` and above, recorded from the batch's gate.
- **The batch.** Batch 30's gate 48630081391 passed on 9b5e6af04, its
  figures recorded in 7da4bc30c (gate 48642943775), and its boards run
  48651734709 passed every leg and every timing pair; boards 48630089453
  had passed them too and failed only its count of retried timing parts
  (SR-2895).

### R16.76 — RV64's text compacted as RV32's is

Status: complete
Depends on: R16.10

R16.67's post-pass over RISC-V's text (D4660), which drops copies written
over, stores nothing reads and reloads of a value still in its register,
and folds addresses into their accesses, returns at once unless the target
is RV32. Run on RV64 as well, it took every hosted workload's RV64
instructions down at `speed`: `library-linalg` 17.3%, binary-trees 15.0%,
k-nucleotide 14.4%, pidigits 14.2%, `library-numbers` 12.8%,
`library-data` 12.2%, fibre and thread 11.3%, reverse-complement 10.8%,
fasta 9.5%, spectral-norm 7.4%, and n-body, fannkuch-redux and mandelbrot
by less than 1%; `.text` fell 6.4% to 8.6% on all seventeen. Every output
was unchanged. The prototype forwarded a word reloaded by `lw` from the
register `sw` stored it from, which is exact at XLEN 32 but not at 64,
where `lw` sign-extends and the register may hold a wider value. The item
forwards `ld` after `sd` and treats `lw` after `sw` as `sext.w`, so its
own figures may be a little smaller. The compressed stack forms reach 504
bytes on RV64 (`c.ldsp`, `c.sdsp`). Size S-M.

Exit evidence: the seventeen hosted workloads' RV64 instructions and the
RV64 size baselines at `size` and `speed` against the base, and a fixture
that holds a 32-bit value reloaded after a store of a wider register; no
other combination over its own.

Done: `Landin.Backend.RiscV_Compaction` runs at XLEN 64 as well, told
the width, and knows what a home's register holds of it: `ld` after `sd`
becomes a move, `lw` after `sw` or `sd` becomes `sext.w` and a move only
after `lw`, `ld` takes nothing from a word's store or a doubleword part
of which a later store wrote, and `ld` and `sd` reach homes from sp up to
504 bytes (D5417). Over the seventeen hosted workloads RV64's
instructions at `speed/auto` fall 17.5% (`library-linalg`), 15.0%
(binary-trees), 14.6% (pidigits), 14.4% (k-nucleotide), 13.0%
(`library-numbers`), 12.7% (`library-data`), 11.3% (fibre, thread),
11.1% (reverse-complement), 10.1% (`library-methods`), 9.6% (fasta),
9.1% (`library-text`), 8.4% (regex-redux), 7.4% (spectral-norm) and
under 1% on n-body, fannkuch-redux and mandelbrot; `.text` falls 7.8% to
11.2% at `speed/auto`, 9.2% to 16.4% at `size/auto` and 8.7% to 21.4% at
`none/off`, no other section and no RV32 image moving. The 612 RV64 size
and 612 instruction baselines are recorded from that measurement. RV64's
selection reloads word homes with `lwu` and copies words through x5 and
x6, so no source program yet reaches `lw` after a wider store:
`backend/RV64 text is compacted` holds it, as `backend/RV32 text is
compacted` holds RV32's, whose results are unchanged. The RV64 corpus
under QEMU passed but for `runtime/system-preferred-locale`, which starts
itself again and needs a binfmt_misc handler the measuring host lacked
(`SR-3483`); RV64's GDB sessions and DAP session passed. Rows filed:
`SR-3482`, `SR-3483`.
- **The batch.** Batch 30's gate 48630081391 passed on 9b5e6af04, its
  figures recorded in 7da4bc30c (gate 48642943775), and its boards run
  48651734709 passed every leg and every timing pair; boards 48630089453
  had passed them too and failed only its count of retried timing parts
  (SR-2895). Its first pre-push check found two RISC-V backend cases
  still looking for homes through `x8` alone; the batch's fix reads them
  through `sp` too.

### R16.77 — Soft float's subtraction, multiplication and 64-bit conversions in the firmware runtime

Status: complete
Depends on: R16.10

Firmware without a float unit links libgcc's soft float, whose
subtraction on armv6-m and RV32 is a routine of its own beside addition
and whose multiplication handles every case on one path. Three routines
of the project's own, linked ahead of libgcc, each checked bit for bit
against the host's arithmetic over hundreds of millions of operand pairs:

- Subtraction as addition of the negated operand, a few instructions
  before a tail call of libgcc's addition: every program that subtracts
  floats saves 1,196 (f32) and 2,080 (f64) bytes on Cortex-M0 and 1,700
  and 2,816 on RV32. mandelbrot's `.text` falls 21.0% on Cortex-M0 at
  `size/auto` and 23.2% on rv32imc; fractional-angle-f32 17.1% and 18.7%,
  fractional-f32 12.1% and 14.1%, library-float 11.3% and 12.9%. A NaN's
  sign bit from subtraction may differ from libgcc's, which no fixture
  pins.
- A multiply whose normal operands give a normal product takes a short
  path, four 16-bit partial products a word on armv6-m and `mul` with
  `mulhu` on RV32, and every other case calls libgcc's routine: mandelbrot
  18.7% fewer instructions on Cortex-M0 and 34.7% on rv32imc, the
  `f32` workloads 7.5% to 16.5%. The slow routine stays, so `.text` grows
  by 170 to 492 bytes, which subtraction more than gives back. mandelbrot
  is 75% to 80% of the RP2040's, ESP32-C3's, ESP32-C5's and RP2350
  Hazard3's summed board cycles. The same try on addition was slower than
  libgcc's and is left out.
- `f32(u64)` and `f32(i64)` rounded directly, without double: a test
  program's text fell from 6,272 to 2,492 bytes on Cortex-M0 and its
  instructions 76%. This is `SR-2756`'s conversion clause.

The routines are written in assembly or in Landin and live in the
firmware runtime, chosen by the target's float unit; Thumb-2 levels, whose
libgcc already falls through, and targets with the instructions do not
change. No result's bits change. Size M.

Exit evidence: the firmware size baselines and Cortex-M0 counts against
the base at every profile, rv32imc counts of mandelbrot and the `f32`
workloads, a fixture converting 64-bit integers to `f32` at the rounding
edges on Cortex-M0 and RV32, the boards re-recorded under the rig's lock;
no other combination over its own.

Done: at `armv6-m` and both RV32 levels the backend emits, after the
program's routines and only those a routine calls, `landin.fsub` and
`landin.dsub`, the right operand's sign flipped and libgcc's addition;
`landin.fmul` and `landin.dmul`, a normal product of normal operands
rounded from 16-bit partial products on `armv6-m` and from `mul` and
`mulhu` on RV32, every other pair libgcc's routine with its operands;
and `landin.l2f` and `landin.ul2f`, rounded once with no f64 between
(D5900, `Landin.Backend.Soft_Float`). Thumb-2 levels, the float unit and
Xtensa keep libgcc. The routines' text, with and without its CFI, was
held bit for bit to libgcc's routines and to the host's arithmetic over
320 million operand sets on each architecture under QEMU's user mode, a
quarter of them exact ties or products at the normal range's ends, with
no difference. Against the base, 97816f0de, only the four float
workloads move, only at `armv6-m`, `rv32imc` and `rv32imac`, smaller at
every profile: Cortex-M0's counts at `speed/auto` mandelbrot 45,756,628
to 32,727,500 (-28.5%), fractional-f32 -11.1%, fractional-angle-f32
-11.6%, library-float -12.8%, at `none` -6.4% to -26.8%; `rv32imc`'s,
counted with the planning round's `qemu-riscv32` recipe (`SR-3050`),
mandelbrot 28,441,993 to 18,745,662 (-34.1%), fractional-f32 -15.0%,
fractional-angle-f32 -19.5%, library-float -18.0%, every image's
checksum right; `.text` at `size/auto` mandelbrot 9,832 to 8,088 bytes
on Cortex-M0 (-17.7%) and 12,216 to 9,616 on `rv32imc` (-21.3%), the
`f32` workloads -9.9% to -17.8%. Measured on 108 size and 36 count keys
of 972 and 648; no other key moved. `runtime/integer-to-f32-rounding-edges`
holds both conversions at their paths' edges and a sweep against an
integer oracle of its own on every target, executing on the M0,
`esp32c3` and `sifive-e` lanes at every profile; at Cortex-M0
`size/auto` its `.text` fell from 6,316 to 2,320 bytes, `SR-2756`'s
conversion clause. Smaller images lifted 26 recorded limits:
`complex-log-f32`, `math-arctangent` and `math-pow-f64` now fit
Cortex-M0 at every profile and name it, and 23 RV32 lane limits went,
found by `firmware_limits.py --base` (`SR-2746`). The rv32 control
`test_an_rv32_claim_must_be_a_run_that_is_made` counted every complaint
on an emptied corpus, so the first runtime fixture naming `rv32` failed
it; it counts the fixtures it alters now. The boards' cycles are the
batch's to record.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R16.78 — A lookup's checks made once

Status: complete
Depends on: R16.10

Takes `SR-3070`'s checks and `SR-3170`'s first clause. k-nucleotide's
probe still checks twice what one check proves: `core/mem`'s `get` fails
when `index >= length(store)` and then indexes `store.prefix[index]`, a
range check against the same length, each with a dead load of the slice's
base before it, twice a probe; `record.state`, an atom of `{14..16}`, is
validated four times a probe, reloaded at each comparison. Measured again
on main `b097f4094` after R16.61 and R16.64 changed the lookup: the
dominated check and its loads removed and the atom validated once a load
take k-nucleotide 14.9% fewer instructions on x86-64 and 13.7% on arm64.
With the values nothing reads that copies and specialization leave behind
removed too, a routine's or an evidence table's address formed in a
register and the callee-saved registers saved only for them, and a
`sete; movzbl; cmpb; jne` folded into `je`, x86-64 falls 18.1%. The same
removal takes `random-next` 35.3% fewer instructions, whose "quarter of
its time" in `library-costs.md` was these leftovers and not calls. The
removal is one pass after inlining and specialization, into which R16.66's
own removal of the products it replaced folds. Size M.

The row's other part, counting through `map.at_or_insert` at no more
than `at` and `insert`, is not taken: moving the new-key path into a
routine of its own brings it from 19.6% over to 7.9%, and the rest needs
the inliner to weigh a routine on its common path (`SR-3301`).

Exit evidence: k-nucleotide's x86-64 and arm64 instructions and
`library-data`'s against the base; runtime fixtures that still trap at
each check's edge; no other combination over its own.

Done: one demand after every rewrite of simplification keeps only what a
kept instruction reads, on every target: a compiler temporary's stores go
with its last load, a field read from memory nothing uses goes unless its
code is an atom's, a check proved or waived leaves nothing to keep, and
an atom's and a function value's slot forward their stored value, so a
loaded atom is checked once (D5920); D4820's replaced steps are marked
proved and go with it. A field read stored in a slot is that slot where a
block on one way on reads it again, and a value a block stored last names
its slot on the edges out, so `mem.get`'s guard proves the range check of
`store.prefix[index]` (D5921). The planning round's `sete; movzbl;
cmpb` before `locate`'s branch is the copied `same_frame`'s named `yes`,
a declared slot whose store stays for the debugger, and `random-next`'s
other leftovers are the stores of its copies' named parameters: both are
`SR-3170`'s second clause, R16.87's. Counted at `speed`, base 97816f0de
against the item, every output the same: k-nucleotide (input ×300)
4,202.4 M to 3,573.9 M x86-64 instructions (-15.0%) and (×30) 441.4 M
to 372.0 M on arm64 (-15.7%); `library-data` 29.65 M to 28.67 M on
x86-64 (-3.3%) and 27.40 M to 26.36 M on arm64 (-3.8%), `random-next`
680.0 M to 540.0 M per 10 repetitions (-20.6%); binary-trees -1.5% and
-2.1%, the other library parts -0.8% to -2.0%, and no other Benchmarks
Game program rises on either. A read in the store's own block is not
replaced: that stretched the first read across code with no register
left for it, and Cortex-M0's `cmp-siphash-vectors` rose 0.7% at
`speed`. Of the 648 Cortex-M0 configurations counted, 353 fall, 292 hold
and three rise, `cmp-siphash-vectors` at armv6-m `size` by 0.72%: one
unused load gone, a long jump loses its trampoline and the literal pool
it carried lands in the message loop's test behind a `b`, which is
merged into `SR-3452`; every one of RV64's 612 falls or holds. Since this moves every firmware image, it
takes `SR-3052` too: D4704's narrowing, D4717's forwarding and its
address-slot load, and D4718's free carrier now hold on Cortex-M, RV32
and Xtensa (amended by D5920), and every board image moves, all seventeen
of `environments/boards/build.py --mode both`, which the item's batch
re-records under the rig's lock. `ir opt/values nothing reads` and three
cases of `ir opt/proved checks` hold the rules;
`runtime/guarded-reads-at-their-edges`,
`runtime/guarded-read-past-a-changed-length-traps` and
`runtime/atom-out-of-its-set-traps` hold each check's edge.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair. Its first gate, 48924205992, found the FreeBSD amd64 DAP session
stalled: D5920 had moved an x86-64 line row that emits no code into
LLDB's prologue window, and D5922 fixed it (4548caaa6).

### R16.79 — RV64 forms a slice element's address and a comparison's value in registers

Status: complete
Depends on: R16.10

fasta takes 2.53 times x86-64's instructions on RV64, most of it in
`write_random`. Each element's address is formed by `li` and `mul` with
copies through the frame, a multiply by one for bytes, and a float
comparison's `bool` from `fle.d` makes two round trips through the frame
before it is added. With the offset formed by a shift and the copies
dropped, and the `bool` added from its register, fasta's RV64
instructions fall 33.8% (21.5% and 12.3% apart). The same `li; mul`
address is in reverse-complement's hot loop, and it is a 3- to 5-cycle
`mul` on the boards' in-order RISC-V cores. Taken after R16.76, which
takes 9.5% of fasta by removing some of the same copies. Size M.

Exit evidence: fasta's and reverse-complement's RV64 instructions and the
RV32 boards' cycles against the base; no other combination over its own.

Done: RISC-V forms a slice element's address from its operands where they
are held and writes it where it is held, by a shift, Zba's `sh3add` or
XTheadBa's `th.addsl`, or a plain add for bytes, multiplying only an
element whose size is no power of two (D5940); a choice of one or zero
makes neither constant, reads its condition where it is held and may
take over its register, so a comparison's `bool` is added from the
register `fle.d` wrote (D5941). fasta's `select_symbol` loop is five
instructions where it was fourteen. Over the seventeen hosted workloads
none of RV64's 612 instruction counts rose against the base; at
`speed/auto` fasta's fell 37.2% at `rv64gc` and 40.8% at `rv64gc_zba`,
reverse-complement's 14.4% and 15.3%, spectral-norm's 16.0% and 20.0%,
`library-linalg`'s 13.4% and 17.0%, and `library-data`'s,
`library-methods`'s and pidigits' 10% to 14.5%. No section of any of
RV64's 612 or RV32's 324 measured images grew: RV64's `.text` falls 2.6%
to 5.4% at `speed/auto`, RV32's by up to 10.2%. The baselines are left to
the batch, which records them from its gate. `runtime/big-integer-gcd` on
sifive-e and `runtime/core-text-builder` on esp32c3 now fit those lanes'
32 KiB at `none/off` and execute there, so their lane limits are gone
from `compiler/tests/cortex-m/corpus.json`. `backend/RISC-V slice
elements and choices are formed in registers` pins both decisions.
`scripts/scaling.sh` passed on a rented server for the head and for the
base, each measuring `lent fields at speed` again at 16,000 declarations.
x18 left free where an address is formed moved one unmeasured routine's
placement the wrong way, `runtime/library-map-reserve-after-removal`'s
`main` at RV32 `size/auto`, which SR-2543 now records for RISC-V.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R16.80 — Cortex-M reaches an element through a register offset

Status: complete
Depends on: R16.10

fannkuch-redux's swap loop on Cortex-M forms each element's address by
an addition and three copies before a zero-offset access, and on armv6-m
stores each loaded byte to a frame slot and reloads and extends it: 22
instructions a round on armv7e-m and 28 on armv6-m, where 12 and 10 do
with the register-offset forms `ldrb r6, [ip, r3]` and `strb r8, [ip, r3]`,
both checks kept. Hand-patched in that one loop of `reverse_prefix`,
fannkuch-redux falls 16.4% on armv7e-m (the STM32H753's level, where it
is a quarter of the board's cycles) and 22.2% on armv6-m. This is what
R16.40 (D2573) did on x86-64 and R16.68 on RISC-V. fannkuch's own loop and
the fourier fixtures' butterflies likely pay the same and were not
patched. Size M.

Exit evidence: the Cortex-M counts and size baselines against the base,
the boards re-recorded under the rig's lock; no other combination over
its own.

Done: at `size` and `speed` Cortex-M forms no element address an
address slot's array reaches when every use is an aligned access of a
word or less later in its block, directly or through the temporaries
carrying it: its bounds check stays, each access reads or writes at
`[base, index]`, or `[base, index, lsl #n]` at the Thumb-2 levels, from
the slot's register, the temporaries move nothing, and placement keeps
the index and the slot live through the last access (D5437). An element
operation on a frame or module array reaches its element at a register
offset from the array's address in r2 the same way, its value made in or
stored from its own register. `reverse_prefix`'s loop falls from 22
instructions a round to 12 at ARMv7E-M and from 28 to 12 at ARMv6-M.
Against the base, fannkuch-redux executes 25.4% fewer instructions at
every Thumb-2 level at `speed` (2,177,707 to 1,623,700 at
armv7e-m+fpv5-d16) and 25.5% at `size`, 27.5% and 26.7% at ARMv6-M; the
ten other workloads that move, the fourier, fractional,
`cmp-siphash-vectors` and `library-integer` ones, fall 0.05% to 1.5%, and
none of the 648 counted configurations rises. No firmware workload's
image grows, fannkuch-redux's `.text` 72 bytes smaller at ARMv6-M, and
`none` emits what it did. The Arm boards' images move, rp2040,
rp2350 and stm32h753 in both layouts and stm32h753_cached, which the
item's batch re-records under the rig's lock; every RV32 and Xtensa image
matches its record (`environments/boards/build.py --mode both`).
`cortex ABI/elements use register offsets` holds the forms
at both levels and objectives. `SR-3052`, which this activates, keeps a
`Kept:` line: its rules would move every RV32 and Xtensa image too.

**The batch.** Batch 31's gate 48676073848 passed on ab54015f9, its
figures recorded in cdeef7501 (gate 48690880694), and its boards run
48676079553 passed every leg and timing pair, its cycles recorded in
2cd068934. The seven Arm records this item moves were re-recorded on the
rig at a7a25af6f, the batch's tree (49629ca6f). Its first gate also
failed compiler-checks' fuzz run on a defect older than the batch, a
name naming nothing in a generic routine's function-typed parameter
reaching lowering; the batch's fix refuses it with L0201 (ab54015f9).

### R16.81 — x86-64 keeps a loop's straight path straight

Status: complete
Depends on: R16.10

spectral-norm's inner step on x86-64 takes a `jmp` every iteration,
because the unsigned conversion's rare path for the denominator is laid
between the step and its join, and executes a `nopl` every iteration,
because the loop test's label is aligned by `.p2align 4,,10` inside the
loop where control falls through to it; fasta's and n-body's loops have
the same padding. With the rare path out of line and the alignment
before the loop, on top of R16.75's forms, spectral-norm retires 14.3%
fewer instructions (721 M against 841 M; the alignment alone is 4.5% of
the base). The step stays bound by the divider, so its time on a CCX33
did not move (1.7% more, within the runs' spread); R16.89 takes that.
Taken after R16.75. Size S.

Exit evidence: spectral-norm's, fasta's and n-body's x86-64 instructions
against the base; no other combination over its own.

Done: D6060, D6061. At `speed`, x86-64 writes no padding before a loop
head that the block laid before it falls into from within its loop, where
it ran every iteration; a head only a jump reaches keeps its 32-byte
alignment and one fallen into from before its loop its bounded padding.
The `u64` conversion's upper half is laid out after the body at `speed`,
so the common half falls through to the join. Counted under QEMU on the
fixtures' own arguments at `speed` against the base `3293b631c`:
spectral-norm 8,514,949 to 7,710,941 instructions at `x86-64-v3` (−9.4%)
and 8,914,171 to 8,110,168 at `x86-64-v1` (−9.0%), fasta 726,157 to
717,304 (−1.2%), n-body 706,239 to 706,215; the item's own figure was at
a larger order. Not timed: the planning round's CCX33 runs found the step
bound by the divider, which R16.89 takes. `x86 opt/straight loop paths`
pins both.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R16.82 — The release compiler without the containers' own checks

Status: complete
Depends on: R16.10

Planned on the maintainer's answer to Q-1042 (2026-12-10): a release
refine suppresses both `Tampering_Check` and `Container_Checks`. Ada's
containers count a "busy" and a "lock" on
every `Element`, `Constant_Reference`, iteration and `Find`, by atomic
increments and controlled objects, to detect a container changed while a
cursor into it is live; the release build keeps every such check. With
`pragma Suppress (Tampering_Check)` in a release-only configuration file,
refine retires 6.0% to 12.6% fewer instructions over twenty compiles at
`speed`, 10.6% on average: fasta 8.0%, pidigits 10.0%, regex-redux 10.6%,
`measure-library-linalg` 12.6%; at `none` every Benchmarks Game program
5.4% to 6.2%. Suppressing `Container_Checks` too gives 13.4% on average,
and drops the containers' own range message; the index check inside
`Element` stays either way. Every emitted assembly file was identical.
Timed on a rented CCX33, seven interleaved rounds, the compile's
processor time fell more than its instructions, the counts being atomic:
regex-redux 1.60 to 1.31 s, `measure-library-linalg` 2.84 to 2.23 s,
`measure-library-text` 2.48 to 2.02 s, pidigits 16% and fasta 11% less;
`Container_Checks` suppressed as well took no further time off.
Debug builds keep every check, so the lanes and the build-modes comparison
still detect tampering and a container's index out of its range. The
item puts both pragmas in a release-only configuration file and records
them in `TOOLCHAIN.md`'s warning and check policy, with the range message
a release refine no longer gives. Size S.

Exit evidence: refine's instructions on the ten
Benchmarks Game programs and the library fixtures against the base, the
build-modes comparison byte-identical, and `scripts/scaling.sh` within its
bound.

Done: a release build compiles every unit under
`compiler/ada/landin_release.adc`, which `landin_common.gpr` names in
place of `landin.adc` and which repeats its restrictions and suppresses
`Tampering_Check` and `Container_Checks`; `TOOLCHAIN.md` records the file
and what a release refine no longer checks or says, and a debug build
keeps every check (D5477). `harness/a release build drops the
containers' checks` runs in both builds: the debug one refuses tampering,
the release one does not, and both refuse an element read past a
vector's storage. Counted with `perf stat` against the base's release
refine, the ten Benchmarks Game programs and the five library-cost
fixtures retire 11.1% to 15.1% fewer of refine's own instructions at
`speed`, 13.6% over the fifteen, and 8.0% to 9.5% at `none`, every
emitted assembly file identical; the build-modes comparison of the
item's debug and release compilers agreed on all 37,028 requests.
`scripts/scaling.sh` needs a quiet host, which no host of the item had,
and is left to the batch's gate. The remote build of the release compiler
was killed at its run's memory cap, because `scripts/build.sh` read the
root cgroup's `memory.max` and ran 64 jobs in a scope of 18 GiB; it now
takes the lowest limit on its own cgroup's path, so a detached run's cap
sets its job count.
- **The batch.** Batch 30's gate 48630081391 passed on 9b5e6af04, its
  figures recorded in 7da4bc30c (gate 48642943775), and its boards run
  48651734709 passed every leg and every timing pair; boards 48630089453
  had passed them too and failed only its count of retried timing parts
  (SR-2895). Its first gate timed out the release builds: a
  configuration file named by `-gnatec=` beside
  `Local_Configuration_Pragmas` had GPRBuild compile every unit three
  times; one file per mode compiles each once, a clean release build 319
  s against the base's 348 s.

### R16.83 — Loads no store reaches leave the loop

Status: complete
Depends on: R16.10

Takes the part of `SR-2543` left after R16.65: loads that no store in the
loop reaches are not moved out of it, and a value the loop reads every
iteration stays in the frame. In fasta's `write_random`, the copied
`select_symbol`'s slice parameters, four 8-byte homes, and `lenof
cumulative - 1` with its overflow check are reloaded and recomputed every
symbol, and the line's bound and the divisor 139968.0 come from the
frame. Moved to each line, x86-64 fasta retires 8.6% fewer instructions;
with the bound and divisor in registers 11.9%. `Landin.IR.Hoisting` moves
loads of private slots, but a copied body's parameter homes come back each
iteration. `numeric/sparse`'s product by a vector reloads six slice fields
for each stored element; loaded once a row into free registers, its
instructions fall 15.3% (27.8% with the library's contiguous path of
R22.104). Size M.

Exit evidence: fasta's x86-64 and arm64 instructions and
`library-linalg`'s against the base; no other combination over its own.

Done: a field read of a slot nothing names but its whole and field
accesses, which the loop does not write, is a loop invariant, a place
address only read through leaving it one, and equal field reads share a
slot (D6081); in a loop without a call, a slot the loop stores once with
a load of what it does not write, read only in the loop after that
store, is stored before the loop instead, which takes an inlined copy's
parameter homes (D6080); and a preheader laid out past a call after the
block that jumps to it follows that block (D6082), which put fasta's
line bound and divisor 139968.0 in registers. Counted under QEMU at
`speed`, base 3293b631c, each output the same: fasta 250,000 182.43 M to
168.46 M instructions on x86-64 (-7.7%) and 191.62 M to 181.62 M on
arm64 (-5.2%); `library-linalg`'s workload 8.05 M to 7.79 M on arm64
(-3.2%) and 9.80 M to 9.75 M on x86-64 (-0.5%); its `all 1` run
2,602.9 M to 2,561.9 M on arm64 (-1.6%). The sparse product by a vector
fell only 1.5% on arm64 and 0.3% on x86-64, not the planned 15.3%:
x86-64's budget of four integer slots keeps `a`'s fields in the inner
loop, and eight slots measured worse; `SR-2543` keeps it. Of the 153
hosted counts (17 workloads, x86-64 v1 and v3 and arm64, three
specializations), library-methods falls 1.5% to 1.8% on arm64 and every
other count but library-data's on x86-64-v1 moves by at most 0.01%;
library-data x86-64-v1 rises 0.04% to 0.15%. Instruction counts were
taken on a shared machine and are exact; no time was measured.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R16.84 — arm64's compares, branches and moves

Status: complete
Depends on: R16.10

arm64 retires 23% more instructions than x86-64 on k-nucleotide. Its atom
checks compare through a constant in a register, `movz x14, #14; cmp x1,
x14`, where `cmp x1, #14` does; a conditional branch jumps over an
unconditional one to every trap, and `cset` with `cbnz` stands for
`b.eq`; moves come in pairs that undo each other, `mov x5, x6; mov x6,
x5`; and the probe stores dead loads to a frame cell it never reads.
Rewritten across whole images, the compares, branches and moves take
k-nucleotide 7.0% fewer instructions and binary-trees 1.7%; with the dead
frame stores of k-nucleotide's probe too, its lookup's share falls by more
(R16.78's figure on arm64, 29.8% with both). Size S.

Exit evidence: the arm64 instructions of the ten Benchmarks Game programs
and the arm64 size baselines against the base; no other combination over
its own.

Done: arm64 checks a loaded atom against `cmp`'s immediate, a run of
codes in one unsigned test of the code less its low bound, and its last
test branches to the trap rather than over a `b` to it (D5457); a 64-bit
`mov` that undoes or repeats the one before it is not written (D5458); a
search's lane verdict whose one use is the branch after it is `cbnz` on
the greatest byte (D5459); and at `size` and `speed` a value no operand
reads is not stored to its frame home, which takes the probe's dead
stores (D5460). Counted under QEMU's plugin at `armv8-a` `speed`, base
53d2bb281 against the item, each program's output the same: k-nucleotide
(input ×30) 516.2 M to 441.3 M instructions (-14.5%), binary-trees 15
1,550.5 M to 1,518.4 M (-2.1%), pidigits 500 -1.4%, reverse-complement
-1.2%, regex-redux -1.1%, fasta -0.3%, and fannkuch-redux, mandelbrot,
n-body and spectral-norm within 0.01%. linux-arm64's `.text` over the
17 workloads falls 5.35% at `speed`, 2.72% at `size` and 0.44% at
`none`, and every one of its 306 size keys is smaller, recorded here;
the other arm64 targets' baselines are the batch's gate's to record.
- **The batch.** Batch 30's gate 48630081391 passed on 9b5e6af04, its
  figures recorded in 7da4bc30c (gate 48642943775), and its boards run
  48651734709 passed every leg and every timing pair; boards 48630089453
  had passed them too and failed only its count of retried timing parts
  (SR-2895). `reverse-complement` at `size` on arm64 measured 1.06 on a
  native host, its loop moved 16 bytes by the code shrunk before it,
  unaligned at `size` (D3177); the gate's pairs passed it.

### R16.85 — An element's address formed once

Status: complete
Depends on: R16.10

n-body's `advance` on arm64 forms each body's address by `movz x14, #56;
mul; add` four times a pair, where body i's address does not change in
the inner loop and body j's is needed once. Hoisted and formed once with
`madd`, arm64's instructions fall 7.8%; x86-64's `imulq $56; leaq`
likewise, a further 2.9% after R16.75. This is address reuse within a
block and an invariant index product moved out of a loop, which R16.40
and R16.68 did for a single access. Size M.

Exit evidence: n-body's arm64 and x86-64 instructions against the base;
no other combination over its own.

Done: at `speed` on a hosted target, `Landin.IR.Hoisting` moves an
unchecked element address whose index and base a loop leaves alone to
the loop's preheader, reads one a straight run of blocks made before
from a slot rather than forming it again, and reads the compiler's
address temporaries such an address fills as that slot (D6100); arm64
forms an element address whose stride no shift makes, from an array
address a register holds, as one `madd` (D6101). n-body's pair loop
makes body i's address once for each i and body j's once an iteration,
where it made each twice. Against the base, n-body at the fixture's
argument executes 10.7% fewer arm64 instructions at `speed` (797,867 to
712,867) and 2.2% fewer at `size` (1,153,045 to 1,128,045), 3.5% fewer
at x86-64-v3 `speed` (706,239 to 681,239) and 3.2% at x86-64-v1, and
RV64 at `speed` 7.9% (822,181 to 757,181); x86-64 at `size` executes
what it did. n-body's image is 12 to 32 bytes smaller on arm64 and RV64,
no x86-64 image moves, and no other workload moves on any target or
profile. A loop that calls keeps its element addresses, and no address
is carried across a call: with `--specialize off`, where `math.sqrt` is
a call, the first form had cost RV64's n-body 1.5% more instructions. `ir opt/element addresses made once`
and `arm64 selection/a stride no shift makes is one madd` hold the
forms. `SR-3050` keeps a `Kept:` line.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R16.86 — Branch reach measured by the lines that hold code

Status: complete
Depends on: R16.10

Takes `SR-3290`, a defect. arm64's `Put` tests each line's prefix at
position 1 of a line that still has its leading tab, so `.cfi_`, `.loc`,
`.cv_loc` and the other directives never match and each ends a
branch-reach region as an unknown instruction would; R16.62 fixed its own
two prefixes. A compiler with every prefix matched past the tab emits the
same text for an ordinary image, whose directives lie outside the regions
that matter, but at `--debug=full` it leaves 90% fewer far branch forms:
`.text` falls 5.6% to 6.7% and instructions 2.6% to 8.6% on k-nucleotide,
n-body, spectral-norm and fasta, so that a debug image retires what the
ordinary one does. The COFF test then drops `.cfi_` lines on Windows arm64
as it was written to. Cortex-M's branch shortening bounds every line as
four bytes; bounded by each line's own bytes, 193 of armv6-m's 493 long
conditional forms over the eighteen firmware workloads become short,
`.text` 0.9% smaller (merge-sort 2.7%) and sieve-of-eratosthenes 2.6%
fewer instructions. Size S.

Exit evidence: a driver case that a `.loc` and a `.cfi_` line end no
region; arm64 `--debug=full` sizes and instructions of the four programs,
and the Cortex-M0 size baselines and counts, against the base; the
boards re-recorded under the rig's lock; no other combination over its
own.

Done: arm64's `Put` matches every prefix past the line's leading tab, so a
debugger's line ends no branch-reach region; the COFF test that would
have dropped `.cfi_` goes instead, since LLDB unwinds Windows arm64 by
those lines and lost a frame at the stack switch in batch 33's gate
48924205992 when they went (D6121); Cortex-M's branch shortening
counts each ARMv6-M line's own bytes, the Thumb-2 levels four a line as
before (D6120). `SR-3290` is settled by both and its row deleted. Measured
on the base 3293b631c and the item's tree with the debug compiler: arm64
images without `--debug=full` are byte-identical on Linux and Windows
(612 configurations); at `--debug=full` linux-arm64 `.text` is 2.9%
smaller over 306 configurations, none larger, 8.0% to 8.7% at
`speed/auto` on k-nucleotide, n-body, spectral-norm and fasta, which
execute 3.1%, 2.7%, 5.9% and 8.5% fewer instructions with the same output.
Cortex-M0: 162 of 648 size configurations changed, all ARMv6-M, `.text`
0.9% smaller there and none larger; 153 instruction counts fell, none
rose, sieve-of-eratosthenes 2.6% at `speed`. `cortex ABI/local branches`
took a 1000-line body for its edge past B's reach, which 400 lines no
longer are. Of the boards only rp2040's boot and RAM images move, the one
ARMv6-M port; its records are re-recorded on the batch's merged tree under
the rig's lock, as the batch's sizes and counts are recorded from its
gate. The new driver case failed on the base compiler. Two ARMv6-M images
now fit the reference's 32 KiB at every profile, so
`runtime/map-firmware-seed` and `runtime/r420-small-real-exhaustion` lose
their stale `profile_limit` and name `cortex-m0`; the first keeps lane
limits on esp32c3 and sifive-e, where RV32 at `none/off` still overflows
(`firmware_limits.py`, its two cases on 56 images).

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair. Its first gate, 48924205992, found the Windows arm64 switch
sessions unwinding wrongly: COFF objects had lost their DWARF call frame
information, which 1ab72dc70 restores.

### R16.87 — A named local's stores at `speed`

Status: planned
Depends on: R16.10

Planned on the maintainer's answer to Q-1043 (2026-12-10): the stores go
unless `--debug=full` asks for locals. Takes `SR-3170`'s second clause. At `speed` a named
local keeps every store to its slot for the debugger, as at `none`, so a
step written as its own binding pays for a store nothing reads. Removing
the stores no load reads, as a temporary's are, takes Cortex-M0's
fannkuch-redux 5.5% fewer instructions at `speed` and `size`, its
library-integer and fourier-q31 about 1%, and `.text` 0.5% over the
eighteen firmware workloads (Thumb-2 0.6%, RV32 up to 0.4%). It gives up
the debugger's view of such a local at `speed` where its value is kept
nowhere else, so a build with `--debug=full` keeps them and every named
local stays visible there. The rule is stated in `docs/ir.md` and the
guide that explains optimization, which the row also asks for. Size S.

Exit evidence: the Cortex-M counts and the firmware
and hosted size baselines against the base; a debugging case naming what
a `speed` build shows of such a local with and without `--debug=full`;
the boards re-recorded under the
rig's lock.

### R16.88 — Another system's files not compiled

Status: complete
Depends on: R16.10

Planned on the maintainer's answer to Q-1044 (2026-12-10): a file whose
top level is one `fixed if` arm the target makes false is scanned only to
that arm's end and contributes no declarations. A hosted Linux compile reads, scans, parses,
configures and resolves twenty library files, 283 KB and a fifth of its
source, that are wholly one `fixed if compiler.os == windows`, `darwin` or
`freebsd` arm after their imports. Compiled against a library without
them, refine retires 9.9% fewer instructions on the first program, 8.5%
on fasta, 7.5% on fannkuch-redux, 6.5% on reverse-complement, 6.0% on
mandelbrot, 5.7% on binary-trees and 3.6% to 4.6% on the larger
programs, the emitted code the same but for the source table. Scanning a
skipped file to its arm's end keeps about 1.5 points of that bound. A
syntax error in another system's file is then no longer reported on this
one, though that system's own check still reports it; the item records
the rule as a decision beside D139's. Size M.

Exit evidence: refine's instructions on the first
program and the ten Benchmarks Game programs against the base, emitted
code unchanged; `commands/every library module checks whole` still
reporting a fault in each system's files on its own target.

Done: the syntax stage reads an imported file's scan with
`Landin.Configuration.Files` and parses a file whose top level after its
imports is one `fixed if` arm, with no other arm, on a `compiler.os` or
`compiler.arch` condition the target makes false, as an empty file: it
keeps its place among the sources and gives no declaration, import or
fault (D6140, beside D139, which it amends). The reading decides only that
shape, keeps a recovery `else` and an `if` beginning a line after a bare
`end` apart from the arm's own, and matches the library's layout on every
file for Linux, Windows, Darwin, FreeBSD and Cortex-M0. first-program's
Linux compile read 21 other-system files; it now reads 19, no longer
reaching `platform/windows/sockets`, which only skipped files import, and
parses 18 of them as empty, `platform/windows`'s `windows.ldn` kept for the
`compiler.assert` before its arm. The lowering record and the debugger
workloads' source closures were regenerated for the same reason, the IR
differing only in its scope numbers. Release refine
against the base, `instructions:u` median of three compiling to assembly
at `--optimize=speed`: first-program -5.6%, fasta -4.9%, fannkuch-redux
-4.4%, reverse-complement -3.9%, mandelbrot -3.5%, binary-trees -3.2%,
n-body -2.6%, spectral-norm -2.4%, k-nucleotide -2.0%, pidigits -2.0%,
regex-redux -0.7%, every assembly byte-identical to the base's. The bound
on this tree, the base against a library without the skipped files, is
-9.0% on first-program: scanning them keeps 3.4 points, not the estimated
1.5. A fault put into `hosted/system/windows.ldn` is reported by `refine
check --target=windows-x86-64` and not by the Linux one, as the driver
case `another system's file is not compiled` pins with a fake library.
Deciding in the loader, before the scan, read every file's header twice
and gained 1.7% at most; the tour's `compiler.os` row gained `windows`,
which it lacked.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R16.89 — Independent divisions in one instruction

Status: complete
Depends on: R16.10

spectral-norm's step is bound by the scalar divider, one `vdivsd` an
element, where C's compiler divides four at once. Four steps' divisions
made one `vdivpd`, the sum still added in source order and the bits
unchanged, retire 27.2% fewer instructions than the base and 11.1% fewer
than R16.81's layout, and took 27.6% less time on a rented CCX33 (1.026 s
against 1.418 s at 5,500, five interleaved rounds). The same image with
the integer-to-float conversion still writing into the register the last
division wrote, a false dependency the base has too, took 78% more time,
so the item clears the conversion's destination first. This is straight-line
vectorization of independent operations within a loop's unrolled steps,
beside R16.71's counted loops (`Landin.IR.Loop_Vectors`). Taken after
R16.81. Size M-L.

Exit evidence: spectral-norm's x86-64 instructions and its time on a
rented CCX33 against the base; results bit for bit; no other combination
over its own.

Done: D6160, D6161. At `speed` on hosted x86-64, `Landin.IR.Step_Vectors`
runs a vector's worth of a counted loop's steps as one block in front of
it, their float divisions one `Lanewise` division and the float operations
those feed packed with them, every lane rounded as the scalar step and the
sum added in the steps' order; a conversion of an integer to a float
clears its destination first. On a rented CCX33 at 5,500, five
interleaved rounds against the base (R16.81's layout), spectral-norm took
1.082 s against 1.450 s (−25.4%), its output identical, and fasta 1.230 s
against 1.232 s. Counted under QEMU at `speed` it retires more
instructions than the base, 8,546,941 against 7,710,941 at `x86-64-v3`
(+10.8%) and 9,150,168 against 8,110,168 at `x86-64-v1`: making and
unmaking the vectors costs more than the divisions save, where the
planning round's image retired 27.2% fewer. fasta retires 1.1% more and
the library programs at most 0.16% more, the clearing; no other program
moved. arm64 is not taken: there spectral-norm retired 6.6% more and took
0.763 s against 0.762 s on the arm64 host's fastest core. SR-3453 kept, its
line naming the pass. `runtime/steps-divide-together`,
`runtime/steps-divide-together-overflow-traps` and
`x86 opt/steps divide together` pin it. Gate `48966378411` and boards
`48967007209` passed on `batch-34` (`44da3e289`).

### R16.90 — x86-64 copies a fixed aggregate past 64 bytes by moves

Status: complete
Depends on: R16.10

At `speed` x86-64 unrolls a copy of known length only up to 64 bytes
(`Speed_Transfer`) and copies anything longer with `rep movsb`, whose
start-up costs tens of cycles and which waits on the stores that just made
its source. `numeric/geometry`'s 72- and 128-byte matrices, the methods
part's records and the by-value parameters copied at a routine's entry
pay it. With fixed copies up to 256 bytes unrolled into moves, retiring
1.4% to 1.8% more instructions, `library-methods` took 10.8% less time
and `library-linalg` 7.5% less on a rented CCX33's EPYC Milan, which has
the fast short `rep movsb`, five interleaved rounds, outputs identical.
regex-redux's `dfa_forward` copies a 328-byte and an 80-byte parameter at
its entry, about 8% of its cycles by profile, which the item measures
with its bound. The x86-64 size baselines grow; the item states the bound
it takes and why. Copying each piece no wider than the stores that made
it (`SR-3432`) halved `geometry-rotate-f32`'s time but made
`library-linalg` 3% slower when applied to every copy. On the
maintainer's answer to Q-1193 (2026-12-11) the item takes `SR-3432`'s
copy width too: it measures fixed copies split at the shape's alignment,
as R16.54's are on RISC-V and Cortex-M, and keeps that form if
`geometry-rotate-f32` gains and `library-linalg` does not lose. Taken
after R16.75. Size S.

Exit evidence: `library-methods`' and `library-linalg`'s time on a
rented CCX33 against the base, and regex-redux's; `geometry-rotate-f32`'s
time with copies split at the shape's alignment and without; the x86-64
size baselines re-recorded with the growth stated; no other combination
over its own.

Done: raised x86-64's `Speed_Transfer` bound to 384 bytes (D6200; on base
`0a5bfca6687b` `regex-redux`'s `dfa_forward` parameter is 336 bytes
beside its 80-byte parameter, grown from the 328 bytes measured on the
earlier planning tree above), split `speed` fixed copies at the copied
shape's alignment (D6201: `Part_Alignment` and `Copy_Max_Width`: 8/4
bytes for any extent, 2 through 64 bytes, 1 through 8), and switched
`Emit_Small_Clear` past 8 bytes to `xorl %eax, %eax` plus register
stores (D6202; `%rax` and flags are already clobbered in both
`Clear_Array` and `Select_Variant`'s adjacent `rep stosb` branch, and
`Return_Value`'s `Part_Alignment` only reaches `Reached_Shape` for
`Fixed_Array` slots, which carry `Whole_Slot_Array_Shape`). Added
`backend/x86-64 speed copies unroll at shape alignment` (pinning 384 vs
385, 336, 64-byte align-4, exact 64 vs 66 at align 2 and 8 vs 9 at
align 1, `xorl` clears on `Clear_Array` and `Select_Variant`, and a
`[4]f32` return) and updated `x86 opt/speed unrolls small transfers`.
Measured on `0a5bfca6687b` on a rented CCX33 (AMD EPYC Milan, 5
interleaved rounds on vCPU 2, outputs identical; raw runs were not
retained in `compiler/tests/measure/`, which holds full-suite publication
runs): `library-methods all 1` 0.2121 to 0.1934 s (-8.82%;
`all 10` 1.3210 to 1.2737 s, -3.59%), `library-linalg all 1` 0.1893 to
0.1714 s (-9.45%, against 0.1719 s without alignment split; `all 10`
0.9621 to 0.8580 s, -10.82%), `geometry-rotate-f32` 20 reps 0.1058 to
0.0704 s (-33.48%, against 0.1074 s without split; 100 reps 0.5245 to
0.3288 s, -37.30%), and `regex-redux` (5M FASTA) 4.6958 to 4.5284 s
(-3.57%, against 4.7041 s at 256 B). Re-recorded `linux-x86-64` and
`windows-x86-64` size baselines off-gate via `measure.py size` and
`record` (`none` and `size` unchanged across all 1,224 keys; at
`x86-64-v3/speed-auto` total `.text` grew by +75,840 B on Linux and
+86,240 B on Windows, led by `library-text` +26,560/+28,608 B and
`regex-redux` +19,648/+21,088 B); the batch's gate verifies and
re-records baselines via `record --from-run`, including `freebsd-x86-64`,
and runs paired `measure-time` across all other combinations (non-x86-64
targets are untouched, checked by `emit_manifest.py modes`/`emit` and
target suites; Windows runtime checked on the four affected fixtures,
16/16 outcomes). Settled and deleted `SR-3432`. Gate `48966378411` and
boards `48967007209` passed on `batch-34` (`44da3e289`).

### R16.91 — A routine weighed on its body after simplification

Status: planned
Depends on: R16.10

Takes `SR-3301`'s weighing. At `speed` the inliner weighs a routine again
in each round on its current body (`Landin.IR.Inlining`, D4540), before
simplification has removed a generic's branch for the width it is not
instantiated at or folded a bit read's pointer chain into one move (D5141),
so whether a call is copied depends on the round that reaches it. Measured
on main `97816f0de` at `x86-64-v3` and `-v1` in `measure-library-numbers`:
`numeric/complex`'s `outside` weighs 40 where its compiled body is 16
instructions, `all_ordinary`, which calls it four times, is copied into
`multiply` at 59, and `multiply`, kept at 48 in `multiply_f64` for its
array-element argument, is weighed past the bound of 64 in `run`, the
round after `multiply_f64` was copied there; `complex-multiply-f64` retires
163 instructions a product at `-v3` and 275 at `-v1`, against C's 20.
R22.100 copied `multiply` there by a sound rule for reading such an
argument in place, and its `all_ordinary` was then refused at 65. Keeping
a routine that was within the bound as written eligible in later rounds
took `-v3`'s product from 178.8 to 154.8 instructions, 13.4% fewer, but
made its divide and both operations at `-v1` larger, since the dead
branches still counted against the caller's budget (branch
`r22-100-complex-inline-wip`, not merged). The item weighs each callee on its body after simplification, or
orders the rounds so a callee's own copies are made before its callers
copy it, and states which it took and why. `SR-3301`'s array-element
carrier waits for it. Taken after R16.78, which changes the simplification
after inlining. Size M.

Exit evidence: the build report weighing `outside`, `all_ordinary` and
`multiply` alike in every round; `measure-library-numbers`' complex
operations and every library workload's instructions on x86-64 and arm64
against the base; `scaling.sh` and the size baselines with any growth
stated; no other combination over its own.

### The continuous items

Numbered on from R16.20, each is added when it is taken up, or planned when
an item splits it off as R16.20 split R16.21 to R16.24, with its own status
and a dependency on R16.10. Each takes one cost from R16.10's
ranked list, a further backend's register allocation among them.
Exit evidence: the cost measured lower against its R16.10 baseline, and no
other combination over its own.

R16.53 to R16.71 are the round planned on 2026-12-05 from measurements
of main at `994044ea4`, ranked by measured gain against effort: R16.54,
R16.55, R16.56, R16.57, R16.58, R16.59, R16.60, R16.61, R16.62, R16.63,
R16.64, R16.65, R16.66, R16.67, R16.68, R16.69, R16.70, R16.53, R16.71.
R16.53 is numbered first because R22's kernels and R16.71 depend on it.
Items on different files run side by side: R16.56 (the flake or the
toolchain adapter), R16.57 (the IR pipeline, the checker and the
driver), R16.58 (`platform/posix`), R16.69 (Xtensa) and R16.53 beside
one item a backend at a time, RISC-V and Cortex-M from R16.54, x86-64
from R16.59, arm64 from R16.60 and the inliner from R16.61; an item
whose text says it is taken after another waits for that one.

R16.75 to R16.90 are the round planned on 2026-12-10 from measurements
of main at `b097f4094`, every candidate of the register, of the round of
2026-12-05's leftovers and of a fresh profile of every backend and of
refine's own compile measured again; ranked by measured gain against
effort: R16.82, R16.76, R16.90, R16.77, R16.75, R16.89, R16.78, R16.79,
R16.80, R16.81, R16.86, R16.84, R16.87, R16.83, R16.88, R16.85; where
only time could show a gain, it was timed on a rented CCX33. R16.82,
R16.87 and R16.88 are planned on the maintainer's answers to Q-1042,
Q-1043 and Q-1044. Items on
different files run side by side: R16.77 (the firmware runtime), R16.82
(the release build's configuration), R16.88 (loading and syntax), R16.83
(`Landin.IR.Hoisting`) and R16.78 (the simplification and a pass after
inlining), beside one item a backend at a time, x86-64 from R16.75 then
R16.90, R16.81 and R16.89, RISC-V from R16.76 then R16.79, Cortex-M R16.80, and
arm64 R16.84; R16.85 and R16.86 touch two backends each and wait for
the items before them on both, and R16.87 waits for R16.78.

An item is planned only for a measured gain of at least 5% on one
recorded workload's instructions, cycles or time, or on one size
baseline, of some target and profile (Q-750); a round that finds none
ends the lane's planning until a new measurement, a new target or a
library item gives one.

### R16 gate
The standing invariant: every supported target, level and optimization
combination within its committed baselines on every push.

## R17 — Process, register and skills

The move's own debt; first in the serial lane.

### R17.10 — The register reviewed and typed

Status: complete
Depends on: none

The first item, on a tree `check.py` already accepts: the exchange has moved
every live row into its file. R17.10 reviews each moved row against
"outlives its item", gives it its `kind`, `effort` and `impact`, deletes
those its authority covers and puts the rest it would retire to the
maintainer as questions. It provides the SR allocation script and files the
rows-to-be in `roadmap/inputs/rows-to-be.md`. The rows that describe R22's
additions (`SR-96` math, `SR-97` float text, `SR-98` locale and Unicode, `SR-100`
regular expressions, `SR-285` format width and radix) become `scheduled` on
the R22 items that take them.
Exit evidence: every row typed and under the cap; the allocation script and
its control; the cap and age rule refused in a control.

Done: every moved row typed, the rows-to-be filed as `SR-1282` to `SR-1298`,
`scripts/register_next.py` with its controls, and `check.py` refusing a
register over its cap or a row past its age in controls. The maintainer's
answers to Q-1 to Q-5 retired 43 rows and scheduled `SR-195` and `SR-768` on
R17.50, `SR-1178` on R16.20, `SR-1237` on R19.10 and C3 on R20.10; a rig fix
rooting the GPIO shell retired one more, leaving 57 open with R17.50's
fixes merged. The retired rows' standing facts moved to
`docs/capabilities.md`, `docs/targets.md` and `devices/README.md`.

### R17.20 — The question queue

Status: complete
Depends on: R17.10

`roadmap/questions/`, its checks and the open maintainer decisions moved
into it.
Exit evidence: every open maintainer decision a `Q-n` file; `check.py`
refusing a question without options, default or what waits on it.

Done: the Mechanics give a question its form, and `check.py` refuses a
question without its heading, asker, options, recommendation, default,
what waits on it or a well-formed answer, a default given by its option
number alone, a `TODO`, a question cited without its file, and a question
identity outside the roadmap's files, each in a control.
`roadmap/register.md` lists the open questions with their defaults and
what waits. `scripts/register_next.py --question --file` allocates and
writes the next one. Q-1 to Q-6 gained their `What waits on the answer:`
paragraphs, and the one open decision held outside the queue, the Darwin
determinism manifests' compiler, is Q-7.

### R17.30 — Lanes and standing authority in the checks

Status: complete
Depends on: R17.10

`check.py`, the site's progress track and the status pointers read lanes,
continuous items and the promotion opt-out. It takes three rows-to-be:
the phase rule the Mechanics do not state (`SR-1282`), the progress track
that fails on a second active item (`SR-1283`), and a reference before a
full stop that is never resolved (`SR-1295`). It also lets any item whose
dependencies are complete be active, several at once, where `check.py`
allowed one, so that R17.50 said `planned` while it ran; states in the
Mechanics that an item of a serial phase may start beside the serial
lane's item, as R17.50 did, which is neither lane; and makes a real
`Status: blocked` item one the checks and their controls accept, which
the first R17.50 session found they did not.
Exit evidence: the front page showing the serial item beside two active
continuous items in a control; the pointers naming the serial lane's
item, with an item of a serial phase active beside it and with a blocked
item, each in a control.

Done: one reader in `roadmap_order.py`, `roadmap_items` and `lane_state`,
serves `check.py` and the site. The serial lane's item is the first in
execution order that is active, or planned and ready; the pointers name it
alone, and the front page shows it with every other active item beside
it, where it had refused a second active item (`SR-1283`). `check.py`
accepts several active items and refuses one whose dependencies are not
complete, a `Blocked because:` line on an item not blocked, and a
promotion line other than `Promotion: maintainer`; it resolves an
identity before a full stop (`SR-1295`), which found the Mechanics' unit
example naming an item that does not exist. A blocked item's reason no
longer hides its dependencies from the site, and the controls that broke
on a real blocked item, found when the first R17.50 session tried the
status, no longer assume none exists. The Mechanics state the phase rule
(`SR-1282`), that several items may be active, and that an item of a serial
phase may start beside the serial lane's item. The controls show the
serial item beside two active continuous items on the front page, and
the pointers holding to the serial item with an early item active beside
it and with a blocked item.

### R17.40 — The item skill rebuilt

Status: complete
Depends on: R17.30

`landin-change` for the new mechanics; scripts for every step that needs
no agent (starting an item with its worktree, brief and reserved
identities; closing it with its clean-up; promotion; a check for a stalled
agent); reopen-safe session state on disk; and the report form that ends
with what the maintainer must answer, each with the default taken. Fixes
from a review run between items, never across a running one.
Exit evidence: the skill and its scripts used to run the next item start
to finish, and a session reopened in mid-item resuming from
its state on disk.

Done: `scripts/item.py` runs every step that needs no agent: `start`
(worktree and branch from `origin/main`, the item made active and the
pointer moved, reserved decision, row and question numbers that
`register_next.py` gives out first, and the brief), `resume`, `note` and
`run` for a session's state on disk, `gate`, `boards`, `promote`, which
pushes only on the promotion rule's evidence, `finish`, which removes the
worktree and branches once main's gate passed, `status`, `stalled` and
`report`. The state lives under the clone's common Git directory, which
every worktree shares. `landin-change` is rebuilt around those steps, with
the report form beside it, its question section last, and a part for a
session that dispatches items; `docs/process.md` has "Running an item".
This item was taken on with `start --adopt` once the script existed and
ran from there under it: its gate (run 44158296103), its boards (run
44163378136), its promotion, main's gate and its clean-up go through the
script. Closing it met two defects the script's controls had not: `run`
refused its documented form, on the gate's Python 3.12 after a first fix
under the shell's 3.14, and promotion while a boards run was going said to
dispatch one; both are fixed, and the Python the gate's script jobs run,
which nothing names, is `SR-1301`. A fresh session with no context resumed it from
disk with `item.py resume` while the gate ran; it said what the next step
was, but not what came after the wait, nor what to do with an
uncommitted file, which `resume` now says. Whether that run is this
item's exit evidence, with the start-to-finish run left to R16.10 and the
R17 gate, is Q-8; the R17 gate is not claimed until R16.10 has run start
to finish under the scripts. The manager's finding that `agent_hook.py
--check` sees only its own checkout is `SR-1300`.

### R17.50 — Gate wall time

Status: complete
Depends on: none

The gate's wall time cut: Xtensa shards, release build and queueing,
against a measured baseline. It takes on `SR-775`, the stock-user job's
unbounded package downloads, and `SR-1276`, `emit_manifest.py modes` printing
no progress, each a gate-time failure it meets, and two rows-to-be of
`roadmap/inputs/rows-to-be.md`:

- The release-build cache mostly misses (`SR-1296`). Its key names the runner image
  version, and GitHub serves two image versions within one run, so a job
  restores an entry only when it shares an image with the job that saved
  it: on run 44030898347 main's entry was saved on image 20261111.127.1,
  `linux-release-build` ran on 20261111.370.1, found none and took as long
  as the clean build. The key names what the C adapters compile against,
  the C library headers' and the C compiler's versions, instead.
- The cached Darwin release build (`SR-1297`), prepared on the local branch
  `ci-darwin-cached-release`: whole-file identity through `ZERO_AR_DATE=1`,
  a modelled Darwin end of 25 to 30 minutes by kind of change. It is
  rebased onto main, given the cache key's brace fix its Linux sibling
  got, and waits for the key decision above.

It also takes on `SR-195`, the Cortex-M shared-GDB session's failures on a
loaded host, and `SR-768`, the Xtensa corpus's heavy fixture timing out.

The baseline: the gate ended 44 to 51 minutes after its creation before
the second roadmap's last CI rework and 31.1 minutes on run 44030898347
after it, with `flake` (31.0) and the last Darwin job (28.3) last.
Exit evidence: the baseline and the new wall time of the complete gate,
each over several runs.

Done: the gate alone ends 30.3 to 30.5 minutes after its creation (runs
44076856511 and 44082338698, both complete passes; the latter on the
promoted tree, with boards dispatch 44087207692), against 31.1 on both
baseline runs, 44030898347 and 44052328931. Its Linux lanes now end about
21 minutes in rather than 26 to 31, and its end is the account's five
macOS runners, about 115 job-minutes of Darwin work; Q-6 asks about more
macOS capacity. Beside another item's gate the cap is shared: run
44062808053 took 51 minutes. The cache key names the C headers and
compiler (`SR-1296`), and the cache now saves time when it hits: GPRbuild
recompiled every unit whose source's time stamp a checkout had renewed, so
a restored tree saved nothing, and the sources' times now travel with it;
the cached Linux and Darwin builds take 1.6 and 2.1 minutes against 8 and
12 from clean. The Darwin cached build is on main (`SR-1297`), with
main's own entry and its release lanes ordered after the comparison. The
determinism manifests and `modes` deal requests to shards by key digest
(D1374), and `modes` reports progress (`SR-1276`); the flake builds in
three jobs; the stock-user downloads are bounded with an official-mirror
fallback (`SR-775`); and the `documents` job reads full history for the
register's age rule (`SR-1299`).

`SR-195`'s cause: GDB waits `remotetimeout`, two seconds by default, three
times for each reply and then carries on as if it were empty, so an
emulator stalled past that on a loaded host had its late `vCont?` reply
read as the answer to `vMustReplyEmpty`. The shared GDB server now sets
`remotetimeout` to each session's own limit, and the `cpu` lane holds it to
a stub that stalls `vCont?` seven seconds, failing under the default and
passing as served. `SR-768`'s: the Xtensa oracle judged a guest by wall time,
and the heaviest fixture, which needs 11 CPU seconds alone and 16 beside
two or four busy threads per hardware thread, took 32 and 70 wall seconds
there. A guest's 20 seconds are now the wall time less the time Linux kept
QEMU waiting to run; it passed with 16 of them at four threads per
hardware thread, a `nonterminating-control` guest that spins still ends at
its limit, and a host that starves a guest for ten times its limit is named.

### R17 gate
The third roadmap's checks pass on the live file; one item run start to
finish under the new mechanics.

Claimed at R16.10's close, Q-8's default: R16.10 ran under `scripts/item.py`
from `start` through its gates, boards dispatches, two promotions and
main's gates, five parallel streams in their own worktrees, and its
`finish` follows this commit; what in the scripts misled is in its report.

## R18 — refine's commands

`refine` becomes a dispatcher in cargo's manner: the compiler's own commands
stay built in, and a command that links little of the compiler, or is a tool
beside it, becomes its own executable `refine-NAME`. Its input is
`roadmap/inputs/command-inventory.md`: the thirteen commands, what each
links, the rules a command is held to, and eight questions with a default
each. Nothing in it is decided until R18.10 decides it. The items after
R18.10 are written as the inventory's defaults would shape them, and R18.10
may regroup them.

### R18.10 — Decide the commands

Status: complete
Depends on: R17

The maintainer answers the inventory's questions: lockstep linking of
shipped split commands, the discovery rule, what a contributed tool is
released from, the diagnostics a split or contributed tool emits, `lsp`
built in or split, how help and completion list external commands, and
whether cutting the edge from `Driver.Library` to `Driver.Loading` comes
first; and with them whether `dap` is built in or external. Retiring the
bare-source form, the inventory's third question, is already decided and is
not reopened. The output is each answer recorded as a decision in `spec.md`,
the classification of every command as built in or split, and the items
below confirmed or regrouped here.
Exit evidence: the decisions in `spec.md`; this phase's items match them.
Done: the maintainer answered Q-9 to Q-13 on 2026-11-18, each option 1,
and `spec.md` records them as D1383-D1387. `check`, `compile`, `run`,
`fmt`, `explain`, `lsp`, `version`, `help`, `completion` and `targets` stay
built in; `svd`, `bindings`, `site` and the new `dap` are split commands in
lockstep with the compiler's library (D1383). A shipped name is found
beside `refine` alone and any other on PATH (D1384). A contributed tool is
held to nothing and its codes never enter the catalogue; `refine explain`
forwards a code to the one tool claiming its prefix (D1385). The loading
edge is cut first (D1386). On Q-11's condition `refine` refuses an
incompatible `refine-NAME`, judged by a description each prints and, for a
shipped one, its source digest (D1387). R18.20 measures `Source_Maps` too,
R18.50 takes the check and the forwarding, and R18.60 is the split
`refine-dap`; `SR-1277`, `SR-1196` and `SR-1224` with `SR-1275` are scheduled on
R18.40, R18.50 and R18.70. Found on the way: the cut shrinks no executable
shipped today, since `fmt`, `explain` and `version` stay inside `refine`;
it matters for `refine-dap`, which reaches `Driver.Library` through
`Source_Maps`.

### R18.20 — Cut the loading edge

Status: complete
Depends on: R18.10

`Driver.Library`'s body withs `Driver.Loading` for one path helper, which
links the whole front end into `fmt`, `explain` and `version`, and into
`Landin.Source_Maps`, which `refine-dap` reads. The helper moves below
both, so each links what it uses (D1386).
Exit evidence: the release text of `explain`, `version` and `fmt`
measured before and after, near the inventory's 0.5, 0.6 and 1.9 MB, and
`Source_Maps`' closure without the front end.
Done: the helpers became the pure `Landin.Paths`, and `Driver.Library`
became `Landin.Library`, outside `Landin.Driver`, whose body every child
linked with the whole compiler (D1423). Release text of each command's
code closure, before and after: `explain` 6.79 to 0.49 MB, `version` 7.01
to 0.71 MB, `fmt` 7.02 to 1.86 MB; finding the library, 4 units and
0.09 MB. A program withing only the library linked 24.35 MB of text and
now links 0.36 MB. `Source_Maps` went from 7.26 to 6.55 MB and keeps the
front end, since it writes the map from a compilation (Q-19);
`scripts/tests/test_unit_closure.py` holds the library's closure, and
`scripts/unit_closure.py` measures any unit's.

### R18.30 — The docs agree with the tool

Status: complete
Depends on: R18.10

The disagreements the inventory found, each fixed on whichever side is
wrong: `refine targets --identify` against `docs/capabilities.md`
(`SR-1289`); L0004, L0009 and `docs/targets.md` sending the reader to
`refine --identify` (`SR-1290`); README's command table missing `targets`,
`completion` and `help` (`SR-1291`); the `Explain_Command` and
`Format_Command` comments (`SR-1292`, `SR-1293`); and a check that holds
`refine help reference` to the documents, which nothing outside the
`commands` suite does today (`SR-1294`).
Exit evidence: each row-to-be of `roadmap/inputs/rows-to-be.md` it names
closed; the new check refuses a command or flag the documents do not name.

Done: `docs/capabilities.md` says `refine targets --identify` is refused
and only the bare compatibility spelling prints the older summary; L0004,
L0009 and `docs/targets.md` send the reader to `refine targets`, which
lists the targets and their levels both promise. README's command table
has rows for `targets`, `completion` and `help` and both forms of `site`.
The `Explain_Command` comment names `citations.txt`, and the
`Format_Command` comment a directory operand. `refine help reference` is
recorded in `compiler/tests/commands.reference`: a commands-suite case
holds the record to the catalogue, and `check.py` holds README's command
table and `docs/capabilities.md` to the record, refusing a command or
option they do not name, with controls in
`scripts/tests/test_check_inventories.py`. The check found what the
inventory had called clean: `-h`, `--output`, `--option`, `--build-mode`,
`--toolchain`, `--linker`, `--define`, `--system-include-dir` and
`--stdio` were named nowhere in either document, and `--define` and `-h`
in no document at all; each is now named where its command is described.
The first gate (run 44324479031) found the cached release build's
`landin_tests` unequal to the clean build's in its line tables: GNAT's
checksum leaves out comments, so GPRbuild's checksum mode recompiled no
dependent of `landin-driver.ads` after a comment moved its lines.
`scripts/build.sh` now compiles again every unit whose ALI file names a
changed source, and says which file changed without calling it one the
compiler is not built from.

### R18.40 — Retire the bare-source form

Status: complete
Depends on: R18.10

`refine NAME` with an unknown NAME is read today as `refine check NAME`.
That form is refused, naming `refine check NAME`, so an unknown NAME can
name a command. A break of its own, promoted on its own, not held for
R19's window. Every command line `refine` prints for its reader is read
again with it, the closing hint "run it with `refine run ...`" included,
which a recorded report holds with the recording host's target
(`SR-1277`).
Exit evidence: the refusal and its explanation in the catalogue; every
fixture, script and document that used the form rewritten; no recorded
report holds a line that depends on the recording host.
Done: a request with an operand and no command is refused with L0002,
status 2, writing the request again after `check` or after the command
its options belong to, and a first word that is neither a source nor a
path is told that `refine help` lists the commands (D1463). The closing
line went with the form, so `SR-1277` is settled: the 24 reports that
held it are re-recorded and none names a target its fixture does not. A
fixture's `args` are `check`'s unless they name a command (D1464); the
test program, every lane, script and the release smoke test, and the
documents name their command. Found on the way: parallel compiles into
one directory refuse each other with L0005 (`SR-1343`); `SR-1287` fixed
at [1230].

### R18.50 — The dispatcher

Status: complete
Depends on: R18.40

`refine NAME` runs a built-in command; else, for a split command it was
built with, `libexec/landin/refine-NAME` beside the executable, found
through `Landin.Platform` as the library is, and nowhere else; else
`refine-NAME` on PATH (D1384). It refuses an incompatible one, with a
diagnostic that says what to do: each answers `refine-NAME --describe`,
and a shipped one's source digest must be `refine`'s own (D1387). Help
lists external commands under their own heading; completion delegates to
`refine-NAME --complete`; `refine explain` forwards a code outside the
catalogue to the one contributed tool claiming its prefix, and refuses
when none or several do (D1385). `refine version`
describes the installation it runs from: the split commands it finds, and
the `citations.txt` `refine explain` reads and whether it can (`SR-1196`).
The release archive, the flake and the release smoke test ship and run
every split command.
Exit evidence: the dispatch order pinned by fake-filesystem driver cases;
a shipped command of another digest, one without a description and a
contributed one claiming `L` each refused; a contributed test tool found
on PATH and its code forwarded in a native case; the archive and flake
carry `libexec/landin`.
Done: `refine NAME` dispatches its first word alone when it could name
a command and names no built-in one, and passes every word after it as
written (D1484). A split command is looked for at
`libexec/landin/refine-NAME` under the executable's prefix and nowhere
else, refused with L0694 when missing; any other name is the first
`refine-NAME` on PATH. Each is asked `--describe` within ten seconds and
refused with L0695 when its answer does not hold (D1387), and runs with
`LANDIN_REFINE` naming the refine that dispatched it (D1486). `--describe`,
`--help` and `--complete` are a split's whole contract (D1485): help lists
external commands under their own heading and `refine help NAME` runs the
command's own help (D1488), the bash, zsh and fish scripts hand an
external command's words to it, and `refine explain` forwards a code of
another prefix to the one contributed command claiming it (D1385).
`refine version` names the citations file and whether it can be read and
each split command (D1487), settling `SR-1196`. One list,
`compiler/ada/split-commands.json`, names the split commands; the digest's
inputs, the generated built-with list, `build.sh`, `package.sh`, the
flake, the release smoke test and `check.py` read it, and a case holds
that editing a split's own source changes the digest (D1483). It is
empty: the archive and the flake carry an empty `libexec/landin` until
R18.60 and R18.70 add to it. Lockstep is worded without the implementation
language, D1383 and D1385 amended, on the maintainer's answer of
2026-11-18, and Q-19 is answered. Pinned by the commands suite's `the
dispatcher` on the fake host and `scripts/tests/test_cli_native.py`'s
contributed tool on PATH. Found on the way: `item.py run` runs only in the
item's worktree (`SR-1353`), and `unit_closure.py --cut` reports closures no
link can have (`SR-1354`, scheduled on R18.70).

### R18.60 — `refine dap`

Status: complete
Depends on: R18.20, R18.50

The first new command: a Debug Adapter Protocol server over the GDB and
LLDB sessions the targets already script, the split command `refine-dap`
(D1383), in lockstep with `refine` (D1383), shipped in the archive
and the flake and run as `refine dap`, written to the split's rules from
its start.
It reads source maps without `Landin.Source_Maps`, which writes them from
a compilation and keeps the front end (D1423).
Exit evidence: `refine-dap` linked without the front end; scripted DAP sessions in the gate over GDB and LLDB, the
debuggers the targets script today, on every hosted target the debugging
suites run. A further debugger is its own adapter backend.
Done: `refine-dap` is the split command `refine dap` runs, listed in
`compiler/ada/split-commands.json` and so built, digested, packaged and
shipped as every split is. It frames the protocol as the language server
does and reaches a debugger through `Landin.Platform.Debugger_Session`:
GDB over GDB/MI, every request answered from GDB's records, and LLDB
through LLDB's own adapter, `lldb-dap`, relayed and renumbered, the
debugger chosen from the program's format (D1523). A launched program's
output reaches the editor through pipes GDB's shell redirects to, and
`attach` reaches a QEMU or `lldb-server` stub (D1524); library files map
one namespace at a time, since a checkout's library is the whole checkout
(D1525); a stop in `panic_handler` is an exception at the source of its
site (D1526); D1527 lists what is answered over GDB. Source tables are
read through `Landin.Site_Tables`, which `refine site` now shares and
which takes no compilation, so `refine-dap` links 18 units of the
compiler's sources and no front end, pinned in
`scripts/tests/test_unit_closure.py`. The dap suite holds it on the fake
host; `compiler/tests/dap/session.py` scripts a session through `refine
dap` over GDB in the `release` and `arm64-release` jobs and on RV64 under
QEMU's stub, and over LLDB in `darwin-host-release-2` and both FreeBSD
debugger jobs, the guest's `lldb-server` reached from the runner's
`lldb-dap`. Found on the way: the FreeBSD arm64 lane's refusal for a
missing UEFI firmware now says where it looked and what to install, and
looks beside the QEMU on the search path; a program or dispatched command
a closed pipe ends no longer reports itself as a failure (D1528); and the
gate's `measure-time` jobs take `refine`, not the last executable the build
names.

### R18.70 — The existing splits

Status: complete
Depends on: R18.50

`svd`, `bindings` and `site` become `refine-svd`, `refine-bindings` and
`refine-site`, each in lockstep with `refine` (D1383) and each
keeping its suites and its black-box "destroys nothing" and determinism
controls. Those controls take the command they test as an argument, so the
lanes' shared `--refine` becomes one helper (`SR-1224`), and
`compiler/tests/test_compile_publication.py` reports every selected
control's failure rather than the first (`SR-1275`).
Each moves out from under `Landin.Commands`, whose body withs the whole
compiler, and stops withing `Landin.Driver` for `Outcome`. Its own main
parses its own arguments and response files and answers `--help`,
`--describe` and `--complete`, the process surface that is its whole
contract with `refine`, and it enters `compiler/ada/split-commands.json`.
A closure pin for each main in `scripts/tests/test_unit_closure.py` holds
it without the front end, as D1423 pinned `Landin.Library`, and
`scripts/unit_closure.py` refuses or reports a cut parent a real link
would bring back (`SR-1354`). `svd` gains
toy-SVD goldens that run offline through the executable: the output
bytes, and the report and exit status of each fault code. The `SR-1224`
helper takes an executable path, so one suite runs `refine svd` or
`refine-svd`.
Exit evidence: each split linked without the front end; its black-box
suites, and every invocation of the old form, pass through the
dispatcher.
Done: `svd`, `bindings` and `site` are `refine-svd`, `refine-bindings` and
`refine-site`, entered in `compiler/ada/split-commands.json` and built,
packaged and shipped from it. Each is `Landin.Splits.Svd`, `.Bindings` or
`.Site` under `Landin.Splits`, which reads a split's own options and
response files, keeps `refine`'s shared presentation options and answers
`--help`, `--describe` and `--complete` (D1544); none withs `Landin.Driver`
or `Landin.Commands`, since a command's outcome, its presentation and
response files moved out to `Landin.Outcomes`, `Landin.Presentation` and
`Landin.Response_Files` (D1543). A closure pin per main in
`scripts/tests/test_unit_closure.py` holds `refine-svd` to 35 units,
`refine-bindings` to 33 and `refine-site` to 25, where `refine` links 155,
and `scripts/unit_closure.py` refuses a cut a link cannot honour
(`SR-1354`). An option written before a split's name is told its form, the
name first (D1545). Every lane takes `--refine` from
`scripts/lane_refine.py`, which runs `refine NAME` or `refine-NAME` by the
path it is given and judges a split by its description (`SR-1224`, D1307
amended); `test_compile_publication.py` runs every selected control and
lists the failures together (`SR-1275`); `devices/test.py`'s `ToyGoldens`
hold the toy device's output bytes and each fault code's report and
status offline through the executable. The fake-host suites call each
split's entry; the devices, bindings and publication controls pass
through `refine` and through each split directly.

### R18.71 — Concurrent compiles into one directory

Status: complete
Depends on: R18.50

Two `refine compile` runs that publish into one output directory at once,
as `make -j` starts them, can refuse each other with L0005, "another
process holds its lock": each inspects the other's live
`.refine-publication-` workspace and waits two seconds for its lock
(D1049). The refusal reads as a stale lock, and nothing says outputs that
share a directory cannot be built in parallel. It failed R18.10's
concurrent measuring builds, and the harness's own runtime fixtures, which
compile into one `bin` directory at once: `runtime/r420-vec-large-list`
failed `compiler-3` in gate run 44424959169's first attempt. This takes on `SR-1343` so that items and builds can work in
parallel.

Exit evidence: concurrent compiles of different outputs into one
directory succeeding, under a control that starts them together on every
hosted target the publication controls run; a workspace that is truly
abandoned still recovered or refused as D1049 says.
Done: builds of different outputs into one directory run at once. A
build syncs its workspace directory after releasing the workspace's lock
rather than while holding it, so the lock covers a rename or a removal
alone, and an inspector that has waited two seconds for a lock asks
whether the workspace's destination record carries its producer's live
write lease; while it does, it waits on for up to a minute, and a lock no
running build holds is refused after two seconds in words that say so
(D1583). `compiler/tests/test_compile_publication.py`'s
`host-concurrent-compiles`, which every hosted publication lane runs,
holds a live producer's lock for four seconds and starts twelve compiles
into one directory three times; at the item's base the first part failed
with the gate's L0005, and `host-foreign-entries` still refuses a held
lock with no producer. `scripts/measure.py` builds every configuration
into one directory again, the workaround R18.10 added for this refusal
having been reverted with its test. The L0005 explanation says builds may
share a directory. `SR-1343` is settled.

### R18.72 — A contributed `refine build`

Status: complete
Depends on: R18.50

`build` is reserved (D1484): `refine build` refuses with L0002, "build is
reserved for future project orchestration", even with a compatible
`refine-build` on PATH, which is left out of `refine help`, is an unknown
command to `refine help build`, and is asked for no code prefix, so
`refine explain` refuses its codes, and nothing says a `refine-build` was
found and passed over. The maintainer decided on 2026-11-19 to lift the
reservation when a compatible contributed `refine-build` is found, so that
it is dispatched, listed in help, asked for its prefix and given its
explanations as any contributed command is. Whether the reservation goes
outright or L0002 stays for the case where none is found is this item's to
design and record against D1484. Met writing refine-build, a contributed
build tool (its friction entry 16).

Exit evidence: a contributed `refine-build` that answers `--describe`,
`--complete` and `explain` (refine-build at ce197f9, prefix `RB`, is the
subject) dispatched by `refine build`, listed by `refine help`, shown by
`refine help build` and given `refine explain RB...`, under the
dispatcher's black-box controls; the case with no `refine-build` refused
as the item decides; D1484 amended.

Done: `build` is an external command's name like any other (D1603, D1484
amended): a `refine-build` on PATH is described, dispatched with
`LANDIN_REFINE`, listed by `refine help`, run for `refine help build`, asked
for its prefix by `refine explain` and handed its words by the completion
scripts, which no longer keep `build` back. With none on PATH, `refine
build` and `refine help build` are refused with L0002 saying that `refine`
has no build command of its own and runs a contributed `refine-build`,
rather than D1463's unknown command, which offered `refine check build`.
The dispatcher suite and a stand-in `refine-build` in
`scripts/tests/test_cli_native.py` hold both; refine-build at 265c539 was
dispatched, listed, helped, explained (`RB0102`) and completed by hand.
`docs/commands.md` states the whole contract a contributed command meets,
the description's keys and which may be empty, with an example the native
tests run (`SR-1417`).

### R18 gate
Every existing invocation works or is refused with its new form; every
split command ships in the archive and the flake and keeps its controls;
DAP sessions are scripted in the gate.

Claimed after R18.71, on main `d9edfcf5c`: every item's completing commit
passed its gate, its boards dispatch and main's gate. R18.40 refuses the
bare-source form, naming the command to write. R18.70's old forms pass
through the dispatcher with their controls, and R18.72 dispatches `refine
build` to a contributed command. The full
[pass](https://github.com/701-dev/Landin/actions/runs/44633646164) on that
tree, which main's gate reused, packaged the archive with `refine-bindings`,
`refine-dap`, `refine-site` and `refine-svd`, which `scripts/package.sh`
refuses to leave out. It built the flake's `.#refine`, which installs each.
It scripted DAP sessions over GDB in `release`, `arm64-release` and
`rv64-qemu-1`, and over LLDB in `darwin-host-release-2` and both FreeBSD
debugger jobs. A local run on the same tree reached each split's
`--describe` and `--help` through the archive's `refine` and the flake's.

## R19 — A smaller language

Breaking, serial. Its input is the list of simplification candidates,
SC-01 onward, each with a stable identifier. Nothing in the list is decided
until R19.10 decides it.

### R19.10 — Decide the candidates

Status: complete
Depends on: R18

The maintainer takes each candidate in or leaves it out, and groups the
ones taken in. The output is the accepted list in its groups, with each
group's items added here, and each answer recorded as a decision in
`spec.md`. Range subtypes (SC-16) are already decided: the maintainer
removed them on 2026-11-16, replaced by a `distinct` type with a checking
constructor, and R19.10 records that and groups it. The candidates that
wait on R20 (SC-17, SC-18) are recorded as such, not forced. The answers
on labels, `break with` and `complete` (SC-01, SC-02) settle E1.
It takes on `SR-1288`: the answer on SC-24 either folds the
value-model decisions or marks each boundary a later decision lifted, so
that a superseded boundary no longer reads as a live rule. SC-27 is
decided on a count, not an estimate: R19.10 counted the constructs over
the library, the examples and the corpus on checked trees with
`./scripts/dev-test.sh --census`, which completed `SR-1286`.
R19.10 also decides `SR-1237` itself, whether a type application's fixed
actual folds compiler facts and `sizeof` as an array length does or D135
stands, rather than leave it to R19.20, which runs only if SC-24 is taken.
Its answers are asked as Q-80 (the candidates and their groups), Q-81
(the value-model fold) and Q-82 (fixed actuals).
Done: the maintainer answered Q-80, Q-81 and Q-82 on 2026-11-21, and
each answer is a decision in `spec.md`. Ten candidates leave: SC-01
(D1651, which keeps labels and `when` and says what D157, D158, D159,
D234 and D430 keep), SC-05 (D1652), SC-03 (D1654), SC-22 (D1655), SC-09
(D1656), SC-04 (D1657), SC-08 (D1658), SC-10 (D1659), SC-13 (D1660) and
SC-06 (D1662); SC-16 is recorded as D1661. SC-02, SC-07, SC-11, SC-12,
SC-14, SC-15, SC-19, SC-20, SC-21, SC-23, SC-27, SC-28 and SC-29 stay,
SC-17 and SC-18 wait on R20, and SC-26 is R19.30's (D1653). SC-24 and
SC-25 fold (D1664), so R19.20 runs. A fixed actual folds as an array
length does (D1663), which settles `SR-1237`; D1651 and D1653 settle
`E1`; `SR-1288` moves to the fold's item. The maintainer named no groups,
and the five below group the removals by the part of the compiler each
touches, the declaration spellings taking D1663 with them. The census,
`./scripts/dev-test.sh --census`, completed `SR-1286`; the checker's
reading is `roadmap/inputs/value-model-reading.md`. The item's closing
commit is the first on R19's integration branch, `r19-integration`, made
from main, and does not reach main before R19's gate.

### R19.20 — How far the checker folds

Status: complete
Depends on: R19.10

Taken only if the value-model fold (SC-24) is accepted. It reads the
checker and lowering against D24-D109 and says which per-slice paths
collapse into one rule and which stay, starting from R19.10's sampled
reading, [`roadmap/inputs/value-model-reading.md`](roadmap/inputs/value-model-reading.md). The fold's item takes its scope
from this reading.
Done: `roadmap/inputs/value-model-fold-scope.md` reads all 376 citing
lines and the 86 decisions. Thirteen rules survive, which hold 21 live and
16 partly live decisions, and the other 49 are superseded. The sample
missed four checker sites that repeat the general dispatch: the runtime
halves of a struct literal's and a variant payload's array field, the
scalar `zeroed` allow-list and two refusals in `Synthesise`. It also
missed two inline `zeroed` clears in lowering and a third scalar-element
boundary. That boundary, at module scope, D26 and D35, is outside
D1664's words and is asked as Q-122, kept until answered. The reading
decides the diagnostics the shared check gives, that array fields become
general places, and the fold's order after R19.30. The fold is size L.

### R19.30 — One write order for an aggregate assignment

Status: complete
Depends on: R19.10

SC-26, a behaviour fix as much as a simplification. D29 writes a literal
into its destination element by element; D209 keeps array operands whole
before writing. One rule for both, with in-place writing where no overlap
is shown. Taken unless R19.10 leaves it out.
Done: D1827. An array literal, mixed repetition or struct construction
assigned to a place reads the place as it was before the assignment and
changes it only once complete, as D209's operators do; the write orders
of D29, D37, D52, D53, D64, D65 and D72 are superseded. Lowering writes
in place unless the value names the destination, holds an exit, or, by
how the destination is reached, calls or reads through a pointer, slice
or inout parameter; then it builds a temporary and copies it once. Every
recorded positive program, the library included, lowers as before, so
`hosted/events/events.ldn:158`, the library's one site, takes no copy.
Eight runtime fixtures pin the new order, two renamed to
`reads-old-value`, and a ninth the alias cases. `SR-1538` and `SR-1539` were
filed for refusals met on the way.

### R19.40 — The migration aid

Status: complete
Depends on: R19.10

A `refine fix` rewrite for every accepted change that is mechanical, and a
refusal naming the replacement for every removed form. It grows with each
group item, which lands its rewrite with it. The same command applies the
exact fix a diagnostic carries, which `SR-1242` asks for.
Done: `refine fix` checks a program as `check` does, applies every exact
fix its report carries and checks again until none is left, through an
overlay, so a fix a refusal hid is applied once the refusal is mended and
nothing is written until the last pass; `--check` writes nothing and fails
when a fix would apply, and a likely fix is never applied (D1847). A
removed form's rewrite is its refusal's exact fix, written once in the
stage that refuses it, so each group item's rewrite reaches the report,
the language server and this command together, and a group item adds a
refusal with its fix rather than an entry in a table of this command's.
The routine that applies edits moved from the test harness into
`Landin.Diagnostics.Applying`, and an insertion at the offset a
replacement starts at is now applied before it rather than into it. It
settles `SR-1242`, whose row is deleted.

### Groups accepted in R19.10
One item per group, each depending on R19.10 and on R19.40; the fold's
item also depends on R19.20 and R19.30. Each removes its forms from the
grammar, the highlighters, the tour and `spec.md`'s rules, marks every
decision the removal withdraws as superseded by the one that took it,
refuses each removed form with its replacement named, lands its `refine
fix` rewrite in R19.40's command, and rewrites the corpus, the examples,
the library and the prototypes' live text that wrote the form.

### R19.50 — Loops are statements

Status: complete
Depends on: R19.10, R19.40

SC-01 and SC-05: `break with` and `complete` leave (D1651), and so does
`try for` (D1652). Labels and `when` stay, so D157, D159, D234 and D430
are amended rather than withdrawn, as D1651 says clause by clause, and
L0332 becomes the refusal of `with` after any `break`.

Exit evidence: a negative fixture for each removed form naming its
replacement; `refine fix` rewriting a `break with` search loop into a
mutable local and a plain `break` where the rewrite is mechanical; the
labelled-loop and labelled-block fixtures unchanged and passing; the
complete gate on the item's commit.
Done: the parser refuses each removed form by the shape it was written in,
`with` and `complete` being names now (D1867): a loop where a value belongs
is one L0332 against the loop, a `break with` to a statement loop or block
is L0332, and a `complete` block or `try for` is L0696, a new code for a
removed form whose note names the replacement. A search loop that is the
value of `name: T = loop` or `name = loop` is rewritten by an exact fix into
a mutable local written before each plain `break`, a literal `complete`
value moving to the declaration, and a `complete` block no `break` skips
becomes a bare block after its loop (D1868); `refine fix` rewrote 17 of
the 25 corpus programs that kept a form, three of them in part, and the
rest, inferred `:=` loops, non-literal `complete` values and `try for`,
were rewritten by hand. The checker and
lowering lost their loop-value, completion and fallible-traversal paths, and
nine fixtures that pinned them went or became refusals. D157, D158, D159,
D180, D225, D234, D382 and D430 are marked superseded or amended; D1652's
list of six citing decisions held four that matched only "entry for".
`SR-1558` was filed for `refine fix` applying unrelated warning fixes.

### R19.60 — One spelling for each declaration

Status: complete
Depends on: R19.10, R19.40

SC-03, SC-04, SC-08, SC-09 and SC-22: anonymous functions (D1654), a
written `in` (D1655), several names in one declaration (D1656), the
inline named struct (D1657) and selected-name imports (D1658) leave. With
them the additive rule that a fixed actual folds as an array length does
(D1663), which amends D135 and D1321.

Exit evidence: a negative fixture for each removed form naming its
replacement and a `refine fix` rewrite for each, all five being
mechanical; [1795]'s `->` lookahead gone from the grammar and the
tree-sitter grammar; a positive fixture applying a type to
`compiler.word_size` and to `sizeof` of a scalar; the complete gate on the
item's commit.
Done: anonymous functions, a written `in`, several names in one binding,
field or atom declaration, the inline struct declaration and selected
imports are refused as L0696, each naming its replacement and carrying its
rewrite as an exact fix (D1654-D1658): the parser refuses the first four,
and resolution the selected import once its uses are bound, so the fix
qualifies each of them. D1887 counts atom lists and struct fields among
the declarations that name one thing, D1888 fixes the rewrites' details
and D1889 how a type argument is told from a fixed actual, which now folds
what an array length folds (D1663). [1795] and the tree-sitter grammar lost
the inline body and the `->` lookahead it needed. `refine fix --allow all`
migrated the corpus, and an L0696-only script the negative fixtures, whose
own refusals a full `refine fix` would have mended (`SR-1558`); seventeen
fixtures that pinned only a removed form left with it. `SR-1568` is filed for
the anonymous-function paths the stages after the parser still hold.

### R19.70 — Range subtypes become distinct types

Status: complete
Depends on: R19.10, R19.40

SC-16, as D1661 records: `T range a .. b` leaves, and a value known to lie
in a range is a `distinct` type made by a checking function. D188, D236,
D1086, D1087, D1088 and D1100 are withdrawn, [1730] is rewritten around
the checking function, and prototype 1's `baud_rate` is rewritten so. The
compile-time refusal of an out-of-range constant goes with them.

Exit evidence: the negative fixture refusing `range` in a type names the
distinct type and its constructor; a runtime fixture whose checking
constructor fails outside the range; the complete gate on the item's
commit.
Done: `T range a .. b` is refused as L0696, naming a `distinct` type over
the base and a checking function and carrying no fix, since every use that
stored a base value changes type with it (D1907); an exclusive bound is
refused the same way. The parser keeps only the base type, the syntax node
went, and with it the checker's constraint table, owed checks, the six
refused composite positions and the `range a..b` signature text, about two
thousand lines; `Range_Check` stays for the checks that still use it.
D188, D236, D1086, D1087 and D1088 are marked superseded, D1100 amended,
the `subtype.range` guarantee row went and `distinct.identity` covers [0660]
and [1730], which a runtime fixture now executes. [0660] and [1730] teach
the checking function, and prototype 1's `baud_rate` is one. No source was
migrated by `refine fix`, there being no fix: thirty-two fixtures that
pinned only range subtypes left, nine that used one in passing were
rewritten by hand, one of them renamed, and `negative/range-subtype-is-a-distinct-type` and
`runtime/range-checking-constructor-fails` are the exit evidence. No
measured workload wrote a range subtype, so no baseline moved. `SR-1578` is
filed for Cortex-M's partial-bound `Range_Check` paths, whose only case
compiled a range subtype.

### R19.80 — One-atom pointer unions, written layout and named operands

Status: complete
Depends on: R19.10, R19.40

SC-10, SC-13 and SC-06, the three that reach the backends: a pointer union
holds one atom (D1659), so the two-cell form leaves every backend's IR,
call convention and widening; `layout(optimal)` leaves (D1660); and the
positional `assembler.block(text, value)` leaves (D1662), with the two
probe call sites in `environments/cortex-m/probes/core-cpu.ldn` rewritten
to the operand form.

Exit evidence: a negative fixture for each removed form naming its
replacement; the build-modes comparison and the emit manifest unchanged
for every program that wrote none of the three; the Cortex-M lanes passing
with the rewritten probes; the complete gate and a `scope=boards` run on
the item's commit.
Done: a pointer union of two or more atoms is refused as L0696 by the
checker, written in place, through an alias or in a template whether or
not it is applied, naming a one-atom union beside an error set or a struct
of a state and a pointer, with no fix (D1659); the two-cell aggregate left
checking, the IR, lowering, the verifier, scalar replacement, in-place
parameters, the dump and DWARF, with D874's route and the code cell's
reserved zero, and an error set holding a pointer keeps its own refusal.
`layout(optimal)` is refused by the parser, which the grammar now agrees
with, with no fix since its order depended on the target (D1928); the
layout plan lost its order, natural size and saved bytes, and the build
report the fields that showed them. `assembler.block(text, value)` is
refused by the parser with one exact fix that writes `inout value: u32 at
r0 = value` and doubles the text's braces (D1927), and the IR verifier now
holds every operand but a discarded output to a name. D210, D230, D235 and
D874 are superseded, D248 and D429 amended. `refine fix` migrated the three
positional calls in `environments/cortex-m/probes/core-cpu.ldn` (the brief's
two plus a third), `runtime/assembly-operand-free` and
`positive/r670-scalar-assembly`; no union or layout source could be, there
being no fix. Twenty-seven fixtures that pinned only a removed form left,
five were renamed, eleven rewritten by hand, and
`negative/pointer-union-holds-one-atom`,
`negative/layout-optimal-places-fields-as-written` and
`negative/assembly-positional-value-is-an-operand` are the exit evidence.
An atom outside a one-atom union is now refused naming the union and its
atom, a finding met on the way. No measured workload wrote any of the
three, so no size or cycle baseline moved.

### R19.90 — The value model folded

Status: complete
Depends on: R19.10, R19.20, R19.30, R19.40

SC-24 and SC-25, as D1664 records, in the scope and order of R19.20's
reading, `roadmap/inputs/value-model-fold-scope.md`. The 47 superseded
decisions and the 2 that refused syntax are marked, and the 16 partly
live decisions have their false sentences named. The checker's per-slice
sites collapse into `Check_Contextual_Value`: the declaration gate down
to [1940]'s refusals, the binding and assignment dispatch, the runtime
halves of `Check_Array_Field` and `Check_Fixed_Array_Payload`,
`Is_Zeroed_Scalar_Place` and `Synthesise`'s two refusals.
`Admit_Array_Field` goes, because array fields become general places.
Lowering's three inline sites collapse into `Write_Shaped_Value`, after
R19.30 has settled its write order. A counted repetition and `lenof` of
a literal take any element shape, and so does an inferred module array,
a literal or a counted repetition (D26, D35), as the maintainer's answer
to Q-122 chose. Comments, notes and fixture summaries are
re-pointed to the surviving rules. This takes on `SR-1288`.

Exit evidence: no fixture pinning a surviving rule of D24 to D109
changed in meaning; diagnostic changes from L0304 to L0301 listed in the
commit; positive fixtures for a repetition, a `lenof` and an inferred
module array of a non-scalar element; the build-modes comparison and the manifest over lowering's
collapse; the complete gate on the item's commit.
Done: 47 of D24 to D109 are marked superseded, D63 and D73 as refused
syntax later enabled, and 17 partly live ones name the sentences that no
longer hold, D26 among them once D1947 lifted its scalar element; D32
states the compact whole-array rule D28 and D30 first did, and 159
fixture summaries cite the rule that still decides. The checker's gate
keeps only [1940]'s module refusals and "needs a named body or an
initializer"; a binding's and an assignment's aggregate, array and scalar
`zeroed` values, and the runtime halves of `Check_Array_Field` and
`Check_Fixed_Array_Payload`, are one `Check_Contextual_Value` call each;
`Is_Zeroed_Scalar_Place` and `Admit_Array_Field` left, and `Selected_From`
types a whole array field wherever a selection reaches it. `Synthesise`
keeps its refusal of a whole array or struct field where another type is
wanted, in the words it uses for a whole name, since the general mismatch
lost the erased view's `any(addr ...)` hint. A counted repetition, `lenof`
of a literal and an inferred module array take any element shape (D1664,
D1947), through one `Infer_Element_Shape`; five refusing fixtures became
positive ones and `runtime/r1990-repetition-and-lenof-of-structs` runs
them. A match alias of an array is still never copied (D85). Lowering's binding and assignment inline writes went to the general
writer with the recorded IR of every existing program unchanged. No code
moved from L0304 to L0301; twenty-two negative fixtures keep their codes
and take the general check's words, a `zeroed` report still pointing at
the written type. The item removed no form, so it has no `refine fix`
(D1847). `check.py`'s refusal of a pinned fixture that does not exist no
longer assumes it was retired, a finding met on the way. `SR-1288` is
settled.

### R19 gate
R19's breaking window: every accepted group, R19.30 and R19.40 integrate on
one branch and reach main together in one promotion, so main never carries
half of the breaking changes and no release falls between them. Every
removed form is refused with its replacement named, and `refine fix`
rewrites the mechanical ones. The corpus, the library and the examples are
rewritten, and the prototypes reread.

Claimed after R19.90, on `r19-integration` at `9e6d3eb8e`, the window's
one promotion to main: every item's completing commit passed its gate on
that branch, and the integrated tree, with main `3205f785f` merged in,
passed the full
[pass](https://github.com/701-dev/Landin/actions/runs/45022600141), a
[boards dispatch](https://github.com/701-dev/Landin/actions/runs/45025032992)
and the branch's own push gate. Each removed form is refused, as L0332 or
L0696, by a negative fixture that names its replacement; `refine fix`
rewrites the mechanical ones, the loops of R19.50, the five declaration
spellings of R19.60 and the positional assembly block of R19.80, and the
range subtype, the several-atom pointer union and `layout(optimal)` carry
none, since their rewrite is the program's design. The corpus, the library
and the examples compile in that pass with no removed form left. The
prototypes were reread against the ten removals: prototype 1's `baud_rate`
is a distinct type with its checking function, its `available` takes no
written `in`, and prototype 3 imports `core/sort` whole; the forms still
written in their findings sections and in the tour's `WHAT WAS TRIED AND
DROPPED` are kept as rejected wording.

## R20 — The standard library reviewed

A review of structure and concepts, on the smaller language. Its input is
`roadmap/inputs/library-inventory.md`: the module graph, the concepts, how
capabilities are received, the conventions and their departures, and ten
questions with a default each. Its result is one list of breaking renames
and restructurings, applied at once. The items after R20.10 are written as
the inventory's defaults would shape them, and R20.10 may regroup them.

Window: r20-integration

R20 has a breaking window of its own after R19's: each integration
branch lives one phase, and a release can fall between the two, while
R19.40's `refine fix` is reused for R20's renames. `iterable`, `zeroable`
and `caller`, which R19 leaves to R20, land in R20's window.

### R20.10 — Decide the review's questions

Status: complete
Depends on: R19

The maintainer answers the inventory's questions: when a routine takes
`type is C` and when `any C`; one task concept for fibres and threads;
whether `core/failure` keeps importing the modules whose atoms it names;
`platform/posix` below the protocol concepts; how the I/O concepts group;
one name per idea; parameter order; a locale as an explicit value; and
whether the modules only fixtures import have their consumers. How R22
generates its tables is already decided, and the inventory's question on
it is not reopened. With these come the questions R19 left here:
`iterable` (SC-17), `zeroable` (SC-18) and `caller`, and C3, whether a
call tree's host authority gets a checkable boundary. The output is each
answer recorded as a decision in `spec.md` and the items below confirmed
or regrouped here. Its answers are asked as Q-143 to Q-151, the
inventory's questions in its order without the eighth, and Q-152 to
Q-155, `iterable`, `zeroable`, `caller` and C3.
Exit evidence: the decisions in `spec.md`; this phase's items match them.
Done: the maintainer answered Q-143 to Q-155 on 2026-11-22, each a
decision in `spec.md`, D1948 to D1960. A routine takes `type is C` and
`any C` is for a value that stores or mixes providers (D1948); `any C`
converts to `any P` for a concept it builds on, and fibres and threads
share one task concept (D1949), which adds R20.11; `core/failure` keeps
its registry until a firmware image shows a cost (D1950);
`platform/posix` moves below the protocols (D1951); the I/O concepts stay
narrow and `world` loses `lent` (D1952); one name per idea (D1953);
subject, capabilities, inputs (D1954); a locale is an explicit value
(D1955), which R22.50's text takes; the three fixture-only modules stay
(D1956); the library declares `iterable` and its containers conform
(D1957); `zeroable` stays (D1958); `caller` stays with a library routine
(D1959); and a call tree's host authority stays a convention (D1960),
which retires C3. The items below keep the inventory's grouping, each
naming its decisions. The closing commit is the first on R20's
integration branch, `r20-integration`, made from main, and does not reach
main before R20's gate.

### R20.11 — An `any` converts to its concept's parents

Status: complete
Depends on: R20.10

D1949: an `any C` converts implicitly to `any P` for every concept `P`
that `C` builds on, keeping its data pointer and taking `P`'s part of the
table; [1370] and the checker say so, and the backends lower it on every
target.
Exit evidence: a runtime fixture converting along a chain of parents on
every target the gate runs; the refusal where `P` is not a parent.
Done: an `any C` converts to `any P` wherever one is wanted, in a
binding, an assignment, an argument, a result or a field, for every
concept P that C builds on; [1370] and [1390] say so. Its table is D1968's:
an erased table of a concept some `any` is converted from names, after
its entries, the same type's erased table of each concept it builds on,
which the IR's `Evidence_Parent` reads and every backend emits; a
conversion no table of C reaches traps as D377's call does.
`runtime/any-converts-to-parents` runs a chain of three concepts on the
seven product targets and the firmware corpus, and
`negative/any-converts-only-to-parents` refuses a child's and a
sibling's `any`, now naming both types and the `any(addr ...)` that
builds the other, where L0301 had said only that the erased type
differed. `SR-1539`, whose activation the changed refusal met, is taken: a
pointer type applied to an integer is refused naming `ptr(...)` and
[0470] (`negative/pointer-type-applied-to-an-integer`).

### R20.20 — How a capability is received

Status: complete
Depends on: R20.10

The rule for `type is C` against `any C` (D1948) and the order of
parameters (D1954) written into `core/README.md`'s conventions, and every
routine that departs from them put on the breaking list.
Exit evidence: the conventions stated; a check, where one is mechanical,
that holds the library to them.
Done: `core/README.md`'s conventions state both rules, and D1988 says how
they read where the decisions are silent: a concept entry takes `any C`,
since an entry may not take a type of its own; the subject of a
provider's own operation is the provider; the evidence concepts' values
are inputs; a platform binding keeps the system's order. A full
`python3 check.py` holds every public routine and concept entry of the
library to what is mechanical, an erased provider not kept, a capability
after an input, a `caller` before the end, with a table of the departures
the list reshapes that refuses an entry once it no longer departs. Its
controls are `LibraryConventions`. The section "How a capability is
received" of [the breaking list](roadmap/inputs/breaking-list.md) names
seven: `text.format_onto`, which
takes `any outlet` without keeping it; `stacks.round_over`,
`fake.network_over_turns` and the `file_system` entry `make_temporary`,
each with a capability after an input; and `mem.transfer`,
`mem.transfer_prefix` and `random.shuffle`, whose subject is not first,
which the check cannot see. Reordering `mem.transfer_prefix` leaves the
old call valid, so R20.60 must refuse the old form some other way.
A misleading follow-on refusal met on the way joined `SR-1538`.

### R20.30 — The concepts

Status: complete
Depends on: R20.10, R20.11

`core/fibre`'s `task` as the one task concept, which `hosted/thread`
uses, and the fibre group holding one `any scheduler` (D1949); the I/O
concepts kept narrow, `world` giving each of its parts by R20.11's
conversion so `lent`, `lent_writer` and `writer_of` leave, and a pair
merged only where its receivers and failures can be one (D1952); the
library's `iterable`, which `for` takes and `core/map` and `core/tree`
conform to, with `fallible_iterable` out of the tour (D1957); and a
`core` routine that takes its call site through `caller` (D1959).
`zeroable` stays (D1958). It takes on `SR-1284`, which D1957 answers: the
library declares `iterable`. Each change goes on the breaking list.
Exit evidence: the concept changes on the list, prototype 3's concept
uses reread against them.
Done: the concepts section of
[`roadmap/inputs/breaking-list.md`](roadmap/inputs/breaking-list.md)
lists each change, made on `r20-integration` for R20.60 to refuse the old
forms. `core/iter` declares `iterable` and `for` takes no other concept of
that name, L0348 naming the module for a program's own (D2048); the map
conforms over its live entries in insertion order and the tree over its
node identifiers, which `runtime/for-over-map-and-tree` walks on every
hosted product target, `runtime/library-shared-iter` walking a
conformance on Cortex-M0 and RV32, and `fallible_iterable` has left
[1320].
`core/fibre`'s `bridge`, a routine, a state and a keeper of the first
failure, is the one task both groups start, `hosted/thread`'s `job` and
its `launch` leaving, and a fibre group holds one `any scheduler`, the
`unused` provider and its flag leaving (D2049). `io.writer_of`,
`lent_writer` and the adapter left, the examples handing `diag.stream`
the world, and no pair of I/O concepts merges (D2050). `core/panic` gives
`require` over a `call_site`, the tour's [1040] and the C guide's `assert`
now pointing at it (D2051). Prototype 3's concept uses were reread: its
iteration sketch conforms to `iter.iterable`, and its allocator, sort and
`any drawable` uses are unchanged. `SR-1284`, which D1957 answered, is
taken. The server example's comment said an `any turns` does not convert
to an `any scheduler`, and `core/diag` and `core/io` said an erased world
was not a writer, which R20.11 had made untrue; each now says it
converts.

### R20.40 — Layers and consumers

Status: complete
Depends on: R20.10

`platform/posix` moved below the protocol layer as far as its types
allow, `hosted/system` adapting it (D1951); what importing `core/fibre`
costs a firmware image measured, and `core/failure`'s registry kept or
split on that measurement (D1950); an example program for `core/random`
and `hosted/thread`, `core/io/fake` kept as a test provider (D1956).
Exit evidence: the import graph without the upward edges; the firmware
measurement recorded.
Done: `platform/posix` imports nothing that reaches `core/io` or
`core/net`, and `check.py` refuses a `platform` module that does, naming
the chain (D1951). The layer keeps `core/text` for host strings, and three
things moved (D2008): the environment variable's record is
`text.host_variable`, with `io.variable` its alias for this window; a
`net.address` becomes the system's record and back in `hosted/system`,
`system.internet_address` and `system.address_of`, over posix's new
`internet_record` and `endpoint_of`; and `posix.reason` and the combined
words are `system.reason` and `system.words`, `posix.words` wording an
errno alone. Each move is on `roadmap/inputs/breaking-list.md` for R20.60's
refusals and `refine fix`. Measured on Cortex-M0 (D1950), importing
`core/fibre` adds no byte to an image, running a group of fibres adds
6,172 bytes, all of them `core/fibre`'s, and only a call of `failure.words`
brings in the registry, 1,852 bytes; the registry stays one, and the
freestanding lane refuses a fibre image that holds `words`. `core/random`
and `hosted/thread` have example programs on the examples page,
`runtime/example-dice-and-cards` and `runtime/example-primes-on-threads`,
and `core/io/fake` keeps its place as a test provider (D1956). A match
cannot name an atom set as one arm, which made `system.words` name forty
atoms; that is `SR-1609`. The dice example pads its columns by hand, as
`SR-285` records. `docs/library.md` said calling `failure.words` costs
about 6 KB on Cortex-M0, which the measurement contradicted, and now says
about 2 KB. A `Kept:` line written in a merge's resolution does not
restart a row's count, `SR-1610`.

### R20.50 — One name per idea

Status: complete
Depends on: R20.10

One name each for absence, running out of room, the end of an iteration,
a length and giving storage back, and one meaning each for the names
that carry several (D1953). Each rename goes on the breaking list.
Exit evidence: the list's naming entries, each with its old and new name.
Done: the list's naming entries are the names section of
[`roadmap/inputs/breaking-list.md`](roadmap/inputs/breaking-list.md),
which this item began for R20.20, R20.30, R20.40 and R20.50 to share,
since the items named a breaking list that had no file: 45 renames, each
with its old and new name, its decision and whether `refine fix` rewrites
it, and what each idea keeps. Absence is one atom, `mem.not_found`
(D2028); running out of room `mem.out_of_memory` (D2029); the end of a
walk `at_end`, never a failure (D2030); how many items a value holds its
`length` (D2031); giving storage back `release` and `core/mem`'s three
`allocate`/`release` pairs, closing `close` (D2032); `host` the provider
and the system's string an `os_string` (D2033); and `new`, `used`, `at`,
`space`, `cursor` and `entry` one meaning each (D2034). Three spellings
are the maintainer's, Q-171 to Q-173, and the list is written with their
defaults. Overlaps were agreed with their owners: R20.40's moved
`io.variable` record, whose alias leaves at R20.60, and the `entries`
parameter R20.20 reorders.

### R20.60 — The breaking list applied

Status: complete
Depends on: R20.20, R20.30, R20.11, R20.40, R20.50, R19.40

The list, applied on R20's own integration branch and promoted alone in
one promotion: every renamed or moved name refused with its replacement,
and rewritten by R19.40's `refine fix` where the rewrite is mechanical.
Exit evidence: the library, the corpus, the examples and the documents
rewritten; `docs/library.md` regenerated.
Done: the library declares only the list's new forms and the library, the
corpus, the examples, the prototypes' code and the documents use them;
`docs/library.md` is written by hand, not generated, and was rewritten, the
site's page being generated from it. Q-171 to Q-173 were answered as
recommended. `mem.transfer_prefix`, whose old order still checked, is
`mem.copy_prefix`, target first (D2128). The compiler keeps the removed
names in one table, `Landin.Modules.Removed`, and refuses each with L0696
naming its successor, a qualified name, a field, a struct value's field
or a conformance label alike; a mechanical rewrite is the refusal's exact
fix, which imports the successor's module and drops a merged atom its set
already names, and `map.end_of_entries`, `io.writer_of` and
`io.lent_writer` are refused saying what to write (D2129). L0348's fix
replaces a program's own `iterable` written as [1320] wrote it with
`iter.iterable`. `check.py`'s table of convention departures is empty.
The fixes suite now checks a fixture whose program or result imports the
library against the real library, which it could not before. A call of a
routine in its old parameter order, a renamed parameter label, the old
`io.variable` type and `posix.words` of a library atom resolve and are
refused only by their types, which is `SR-1670`; a doubled atom in a set
is accepted silently and an unimported library module's name is refused
without naming the import, which is `SR-1671`.

### R20.61 — Refusals that say what to write

Status: complete
Depends on: R20.60

The refusals R20.60's renaming meets next, each made to say what to write
instead: `SR-1406`'s five refusals met writing refine-build and the three
since, `SR-733`'s alias spelled by its structure and L0696 at an alias
application, `SR-1538`'s `-> none` named by neither refusal a newcomer meets,
and `SR-1609`'s union of atom sets, which Q-183 answered: no new form, but
[1210] says a union is split by naming one side's atoms and `_ (rest):`,
and L0333's note at an arm naming a set and L0301's at a wider atom
subject say so. `SR-1558`'s `refine fix` gains a selection of the codes
whose fixes it applies.
Exit evidence: a negative fixture for each refusal pinning its new note,
`docs/diagnostics.md` and the tour sentence agreeing with them, and
`refine fix` applying one code's fixes alone in a native case.
Done: each refusal says what to write. A signature followed by `=` names
`-> none`, `-> ()` is refused with `none` as its exact fix, and a refused
concept entry no longer leaves the concept "never closed" (D2168, D2169);
an import segment that is no identifier is refused at the character that
breaks it (D2170); `lenof` before a text literal says to bind the text
first (D2171); and a bare `else begin` after a call inside an `if` arm that
goes on is refused at that `else`, naming `else (problem)` (D2172, [1820]).
L0201 names a sibling file's import, and a library module the file does
not import, with the import as its fix (D2174); a set naming one atom twice
is the warning L0697 with its fix (D2175); `utf8` and `[]u8` name their
conversions and a text literal for a `[]u8` formal is bound first (D2176);
L0314 spells `escaping inout` (D2177); L0303 at a `[]mut` parameter written
`inout` drops the `inout` (D2178); and L0333 at an arm naming a set, L0301
at a wider atom value and [1210] say a union is split with `_ (rest):`
(D2179). The old parameter orders, `entries:`, `io.variable` as a type and
`posix.words` given a library atom are L0696 with their rewrites where the
argument kinds tell the order apart (D2180); D1659 at an alias application
names the template (D2181); L0301 at a function value names the part that
differs (D2182); and L0344 spells a written alias (D2183). `refine fix
--code=CODE` applies only the named codes' fixes (D2186). This settles
`SR-1406`, `SR-733`, `SR-1538`, `SR-1558`, `SR-1609`, `SR-1670` and
`SR-1671`. Fixed on the way: a second refused import was silent after the
first; check.py's derivable-negative refusal did not name its exemption
list; L0301 called a concept or function value "something unknown"; and
the gate's fuzz round met D1656's rewrite raising a parser defect at a
declaration of several names whose `=` ends the source. Filed:
`SR-1693`, a library module the program does not reach is still a plain
misspelling.

### R20.62 — Tools that know a window

Status: complete
Depends on: R20.10

The process tools a window's items worked around, mended before R20's
promotion meets them: `SR-1445`'s `item.py`, which starts, pushes, promotes
and finishes against main only; `SR-1548`'s row ages counted across a
window's merge and a `Kept:` line in a merge's resolution; `SR-1455`'s
mirror failure judged as the push's; `SR-1415`'s and `SR-1446`'s row
deletion, questions and decision numbers outside an item; `SR-1466`'s
`run_logged.py --stop` leaving a child holding the build lock; `SR-1467`'s
boards README and ssh options; and `SR-1639`'s `agent_env.sh` cache holding
the caller's environment.
Exit evidence: each script's tests pinning the change, `docs/process.md`
and the landin-change skill saying the window's steps, and R20's
promotion refused for no row its merge alone aged.
Done: R20 declares `Window: r20-integration`, and `item.py` starts,
merges, lands and finishes the phase's items on it, without boards and
with a token of its own, and finishes an item landed by hand. `push` and
`promote` judge a push by GitHub and report the mirror's refusal with the
command to retry; `queue --take` holds a token for work that is no item;
`status` refreshes unfinished runs. A row's age counts only items
completed after it on its line or after the joining merge, and a `Kept:`
line written in a merge counts, so R20's promotion ages no row by the
merge alone. `register_next.py` deletes rows with their citations quoted
and the page regenerated, and gives out decision numbers; a question names
the work that asked it. `run_logged.py` ends a run's process group and a
lock wait names a holder by its descriptor. The boards README times one
Pico 2 port alone and every ssh line says `IdentitiesOnly=yes`.
`agent_env.sh` read `~/.bashrc` when its standard input was a socket; it
now reads no startup file and writes no secret-looking name. The eight
rows are deleted.

### R20 gate
R20's breaking window: the list reached main in one promotion, so main
never carries half of it; every removed name refused with its replacement;
prototypes 3 and 4 reread against the result.

Claimed after R20.61, on `r20-integration` at `e436f8716`, the window's
one promotion to main, with R16.28's and R16.29's work that landed on the
branch: every item's work passed a complete gate on that branch, R20.11's
and R20.20's on the later head that contained them, their own runs having
been cancelled by a sibling's landing. The window's first boards dispatch
failed its wall-time jobs: `scripts/measure.py` built the base's images,
main's, from the candidate's fixtures, which name what main's library
lacks; R16.30's fix, each side building from its own checkout, was taken
onto the branch as `e436f8716`. That integrated tree, of which main
`3f5f2b835` is an ancestor, passed the full
[pass](https://github.com/701-dev/Landin/actions/runs/45142838943) and a
[boards dispatch](https://github.com/701-dev/Landin/actions/runs/45142854548). Every name the breaking list removes is
refused as L0696 naming its successor, from the one table
`Landin.Modules.Removed`, which R20.60's and R20.61's negative fixtures
pin, and `refine fix` rewrites the mechanical ones. Prototypes 3 and 4
were reread against the list: prototype 3's `core/map` sketch, which
declared its own `missing`, and prototype 4's `core/io` sketch, which
declared its own `not_found`, now fail `mem.not_found`, and the map's entry
walk ends at `at_end`; none of their live text names a removed form.

## R21 — Windows

R15's proposal rewritten for today's library, second Io and threads.
R21.60 and R21.61, which the maintainer placed here on 2026-11-24, bring
`refine` itself to FreeBSD, whose programs it already builds. R21.70,
which the maintainer moved here on 2026-11-25, closes the gaps R21's items
recorded on Windows.

### R21.10 — Windows x86-64

Status: complete
Depends on: R20

Win64 convention, COFF, unwind tables, a hosted layer over the Windows
API; assembler and linker chosen here. Decides `utf16`, which R19 leaves
to it.
Exit evidence: the corpus runs on a Windows x86-64 runner in the gate;
the `utf16` decision in `spec.md`.

Done: `windows-x86-64` builds COFF executables through llvm-mingw's
`x86_64-w64-mingw32-clang`, Clang's assembler and LLD against MinGW-w64's
free import libraries, linking kernel32 and no C runtime from
`platform/windows`'s `_landin_start` (D2188, D2189, which also says what
Microsoft's tools would take). C calls take the Windows x64 convention,
LLP64 with `compiler.c_win64_llp64` (D2190); routines carry SEH tables for
their frame records (D2191); a failed check ends with
`STATUS_ILLEGAL_INSTRUCTION`, its report's stack made the thread's first
(D2192); thread variables are module storage until Windows' threads
(D2193); a Windows image holds its static images within 2 GiB, which L0505
says before emission. `utf16` stays, and a Windows host string is not one
(D2187). The gate's `windows-emit` and `windows-runtime` jobs run 3,314
outcomes of 732 runtime fixtures natively on `windows-2025`, passed in
the merged candidate's gate run 45229944797, with boards run 45234631776; `compiler/tests/windows/check.py` runs them under
Wine locally. Found and fixed on the way: Windows refused images past 2 GiB
that Wine loaded; the trap after a prepared stack's report dispatched as
an access violation; a musl-built `refine` named no host target (`SR-1518`
taken). Rows `SR-1694` to `SR-1698` record the C peer lane, the start-up level
check, the TEB bounds a stack switch leaves, the fixture path Git for
Windows cannot check out and the measurement no lane takes of a Windows
image; `hosted/heap`, arguments, environment and thread
storage moved to R21.20.

### R21.20 — Windows' Io and threads

Status: complete
Depends on: R21.10

Both Io providers and `hosted/thread` over the Windows API, with
`hosted/heap`, the process's arguments and environment, and Windows'
thread storage, which R21.10 left to it.
Exit evidence: the Io and thread suites pass on Windows x86-64 in the
gate.

Done: the hosted providers run on Windows over `platform/windows`, which is
now a module of files beside `platform/windows/sockets`. Every hosted
system's own interface is imported on all of them and declares nothing
off its own (D2267), so `hosted/system`, `hosted/blocking`,
`hosted/events`, `hosted/thread` and `hosted/heap` keep their POSIX bodies
under `fixed if compiler.os <> windows` and give Windows arms in files of
their own. A Windows host string is WTF-8 (D2268); the entry splits the
command line as Microsoft's C runtime does and keeps the root itself
(D2269); a file is a handle and a failure its Win32 code (D2270); a child
gets exactly its three streams through named pipes (D2271); the blocking
network waits a socket's limit out with `select` (D2272); `hosted/events`
waits on an I/O completion port (D2277), learns a child's end from a job
(D2278), takes the console's control events as its signals (D2279) and
runs Windows Sockets overlapped (D2280); thread storage is the image's
implicit TLS (D2274, D2193 superseded), a thread starts on a system stack
and switches to its own (D2275), and the heap grows into its reservation
(D2276). Windows Sockets is a module of its own, since its C names are a
program's to declare too (D2281). The Windows lane carries fixtures' files
and runs each outcome apart (D2273), and reports a failed build beside the
other verdicts, a threads stream's finding. The gate's `windows-runtime`
job ran 3,682 outcomes of 818 runtime fixtures natively on `windows-2025`,
the hosted Io and thread corpus among them, all passed, in the merged
candidate's gate run 45303680058, with boards run 45307040095; under Wine
two console fixtures end early now and then when several run at once,
which the native runner has not met. Found and fixed on the way: a
program's own `send` or argument initializer collided on Windows with the
library's, which every Windows program links; `handle_of` stripped only
the socket mark; two names the streams both declared; the library page's
drift check, which now lets a routine of each system's
types describe its own. The heap's and lock's per-system helpers grow
every hosted image at size by about 200 bytes, which the baselines declare
and `SR-1739` records; `SR-1736` to `SR-1738` and `SR-1740` record the
Windows link's `-o` without `.exe`, a program's own path, the library
page's reader and a lane's hung outcome; `SR-1695` and `SR-1696` were
restated.

### R21.30 — Windows debugging

Status: complete
Depends on: R21.10

CodeView in the objects, PDBs from the linker, and the Windows debugger
added as a backend of R18.60's adapter, which is shown only against GDB
and LLDB; it takes nothing from R18.60 but the protocol layer.
Exit evidence: scripted debugger sessions, directly and through `refine
dap`, on Windows x86-64 in the gate.

Done: with `--debug=full` a Windows image's objects carry CodeView,
presented as C as the DWARF description is (D2287), whose lines name each
address once (D2288), and LLD links a PDB beside the image, which names it
by its file name alone (D2289); a `.landin` section holds the build's
digest, so `refine site` and the panic map read a PE image (D2291). The
Windows debugger is LLVM's LLDB as llvm-mingw's Windows release ships it,
free, `lldb.exe` and `lldb-dap.exe`, reading the PDB with LLVM's own
reader (D2292): it joins R18.60's adapter through the relay R18.60 wrote
for `lldb-dap`, a PE image taking LLDB and Windows' and WSL's paths
translated, since `refine` runs on Windows in WSL. The gate's
`windows-debugger` job runs LLDB's batch session at the four profiles
natively on `windows-2025` and the DAP session through `refine dap` from
WSL on the same runner, passed in the merged candidate's gate run
45324523635 with boards run 45328192419; `compiler/tests/windows/debug.py` runs
both under Wine locally. Found and fixed on the way: LLVM's `lldb-dap`
answers `launch` after `configurationDone` and verifies a breakpoint once
the program is loaded, from release 21, which `compiler/tests/dap/session.py`
now allows; a breakpoint on a line whose first value had no code stopped
past its locals (D2288); ranges out of address order joined into one;
and a Windows program WSL starts from a process group other than the
terminal's stalls, which a debugger `refine dap` started in a group of its
own did in about half of the gate's runs, so a Windows adapter now shares
refine dap's group (D2292). Rows `SR-1746` to `SR-1748` record the inline
sites CodeView lacks (D2290), the stack-switch session Windows lacks and
two `--debug=full` builds that differ by their temporary object's name.

### R21.40 — Windows arm64

Status: complete
Depends on: R21.30

Exit evidence: the corpus, the Io and thread suites and the debugger
sessions on Windows arm64 in the gate.

Done: `windows-arm64` builds COFF executables through llvm-mingw's
`aarch64-w64-mingw32-clang` from the arm64 backend, whose text around the
instructions is Windows' (D2347-D2350). C calls take Microsoft's variant of
AAPCS64, LLP64 with `compiler.c_windows_arm64_llp64`, signed plain `char`,
and a variadic call's every argument passed as integers (D2347); routines
carry unwind tables for their frame records and CodeView names ARM64's
registers (D2349); thread storage and a report's stack bounds are reached
through x18's TEB, and a failed check's `brk #1` ends the process with
`STATUS_ILLEGAL_INSTRUCTION` as `ud2` does (D2350). The section spellings
both Windows backends write are `Landin.Backend.COFF`'s. MinGW-w64's arm64
import libraries come from the pinned llvm-mingw arm64 release, on Linux
in the development shell and the gate alike (D2348). GitHub's
`windows-11-arm` runner, which the repository's plan offers, runs the
gate's new `windows-arm64-runtime` and `windows-arm64-debugger` jobs; WSL
1 there runs `refine dap` in Ubuntu's arm64 base system, imported from its
pinned archive, since the WSL setup action's distribution is x86-64's.
Every fixture naming `windows-x86-64` names `windows-arm64` too but the
one that selects x86-64's declarations: 3,674 outcomes of 817 runtime
fixtures, the hosted Io and thread corpus among them, and LLDB's batch
sessions at the four profiles and the DAP session from WSL all passed in
the merged candidate's gate run 45381123990, with boards run 45386486954.
Found and fixed on the way: `lldb-dap.exe` run from WSL deadlocked on its
standard streams in about half of all sessions on both architectures,
which probe matrices traced to the streams themselves, with or without
`refine dap` in between; `refine dap` now speaks to a Windows adapter over a
loopback connection (D2351), which takes `SR-1768`. The arm64 backend put
its debug sections before the last line, taking it for a trailer COFF has
none of; `docs/library.md`'s ABI table and `compiler/tests/README.md`'s
target list named neither Windows target. Nothing local runs an arm64
Windows program, which the lane's README says. Nineteen rows the merge and
the completion aged past ten items were kept and `SR-1696` restated for
arm64's stack switch.

### R21.50 — Microsoft's toolchain on Windows

Status: complete
Depends on: R21.10

A second, optional Windows x86-64 toolchain beside llvm-mingw, the one
D2189 describes: the assembly assembled by Clang for
`x86_64-pc-windows-msvc` or by `clang-cl`, or a MASM spelling of the
backend's output if that proves the simpler route; the link by `link.exe`
or `lld-link` with `/ENTRY:_landin_start /NODEFAULTLIB`; and the Windows
SDK's `kernel32.lib` and each `linker.library` as a `.lib` found by
`/LIBPATH:`. A user selects it with `--toolchain`, and llvm-mingw stays
the default and the only toolchain a Windows build requires.
Exit evidence: the corpus links with Microsoft's tools and runs on a
Windows x86-64 runner in the gate, which carries Visual Studio; the
selection in `docs/capabilities.md`.

Done: a `--toolchain` driver whose file name holds `-windows-msvc`, as
Clang's own `x86_64-pc-windows-msvc-clang` does, selects Microsoft's link
(D2327). Clang assembles the same assembly for the MSVC target and hands
the link to Visual Studio's `link.exe`, or to `lld-link` under
`--linker=lld`, with `/ENTRY:_landin_start /SUBSYSTEM:CONSOLE
/STACK:8388608 /NODEFAULTLIB /OPT:REF /INCREMENTAL:NO /Brepro`, each
`linker.library` as `NAME.lib` from the Windows SDK, and under
`--debug=full` a PDB beside the image. llvm-mingw stays the default and the
only toolchain a Windows build requires; the item covers x86-64. refine
cannot run where `link.exe` does, so the Windows lane's `--link=microsoft`
records on Linux each link command refine chooses, and the gate's new
`windows-microsoft` job runs those commands with the runner's Clang,
requires that `link.exe` ran each one, and holds every program to its
fixture: all 3,682 outcomes of the corpus passed, linked by `link.exe` of
Visual Studio 18 through Clang 20.1.8, in the merged candidate's gate run
45350557955 with boards run 45356037718. Locally `lld-link` and MinGW-w64's import libraries
stand in under Wine, where all 3,682 outcomes passed, and `nix develop` now
puts `lld-link` beside `clang-19`. Found and fixed on the way: `link.exe`
folds the thread-storage template into `.rdata` and drops an empty `.tls`
contribution, so every thread-storage offset counted from `.rdata`'s start,
and 54 outcomes, every program with a stack-limit cell, trapped or
faulted; the template's start marker now holds a byte, as the C runtime's
`_tls_start` does, under both linkers. Under Microsoft's link refine asks
the driver about no library: the SDK's directories are invisible to it, so
the linker's own text stands where L0509 would wrongly name every library.
nixpkgs' `clang` wrapper refuses the MSVC target, which the lane's README
now says. `SR-1767` records the job's unpinned Clang and Visual Studio;
`SR-1736` and `SR-1748` were restated: Microsoft's link keeps an output
name without `.exe`, but its debug builds differ just as LLD's MinGW-mode
ones do. `SR-1768` records the `windows-debugger`
DAP session that fell silent after its launch, once, in that gate run.

### R21.51 — Microsoft's toolchain on Windows arm64

Status: complete
Depends on: R21.40, R21.50

R21.50's toolchain for `windows-arm64` as well, on a Windows host: the
assembly assembled by Clang for `aarch64-pc-windows-msvc`, or an
armasm64 spelling if that proves the simpler route, and linked by
`link.exe` or `lld-link` against the Windows SDK's arm64 `.lib` files.
The toolchain is selected per target, as `--toolchain` already is, so
one selection serves both Windows architectures, and llvm-mingw stays
the default on both. Microsoft's tools are not used from a Linux host;
a Windows image built on Linux takes llvm-mingw.
Exit evidence: the corpus links with Microsoft's tools and runs on a
Windows arm64 runner in the gate; the selection for both architectures
in `docs/capabilities.md`.

Done: a `--toolchain` driver named for `-windows-msvc` selects
Microsoft's link on either Windows target, and refine passes the target's
own Clang triple, `aarch64-pc-windows-msvc` for windows-arm64, and names it
in its install advice (D2387). refine now passes `-fuse-ld=link` unless
`--linker` names another (D2388): the `windows-11-arm` image's Clang
22.1.8 runs `lld-link` by default for the MSVC target, which a probe run
showed. The gate's `windows-arm64-emit` job records the arm64 link
commands and the new `windows-arm64-microsoft` job runs them on
`windows-11-arm`: all 3,674 outcomes of the corpus passed, linked by Visual
Studio 18's arm64 `link.exe` through Clang 22.1.8, in gate run
45404993968, and the merged candidate passed gate run 45447103186 with
boards run 45453055695. Locally every arm64 outcome links
under `lld-link` with llvm-mingw's import libraries; nothing local runs
them. Found and fixed on the way: `check.py --prepare-only` now carries its
own lane under `lane/`, as `debug.py` does, so the emit jobs copy nothing
by hand, and the lane's README says how to run the bundles on a Windows
host, which only `gate.yml` showed. Filed `SR-1797`, the lane's error mode
not keeping Windows Error Reporting away off GitHub's images, and
`SR-1798`, `item.py gate --main` listing the branch's runs beside main's;
`SR-1767` restated for the arm64 job's unpinned Clang.

### R21.60 — refine on FreeBSD x86-64

Status: complete
Depends on: none

The maintainer decided on 2026-11-24 that `refine` runs natively on
FreeBSD beside Linux, and placed that work here. FreeBSD's programs are
emitted on Linux today and run in the gate's FreeBSD guests, which
compile no Landin. GNAT-FSF-builds publishes no pinned GNAT for FreeBSD,
and its packages carry GNAT 12 to 15 and a GPRbuild that moves with the
ports, so this item builds the pinned GNAT and GPRbuild on FreeBSD x86-64
from source, as `compiler/ada/TOOLCHAIN.md`
allows a host to, cached by their inputs, and records how. `refine` and
its commands are built with them; `Landin.Platform`'s native body takes
FreeBSD in its POSIX arm wherever it differs from Linux and Darwin, as
it already does for the executable's own path; and `freebsd-x86-64` is a
FreeBSD x86-64 host's default target, where the host defaults name only
Linux and Darwin today.
Exit evidence: the gate's `freebsd` job, whose amd64 guest runs under KVM
on a GitHub-hosted Linux runner, builds `refine` in that guest, where the
test program, the native adapter's cases and the hosted corpus compiled
by that `refine` pass; the host in `docs/capabilities.md` and a release
archive for it.

Done: `refine` builds and runs on FreeBSD x86-64. GNAT 16.1.0 and GPRbuild
26.0.0 are built from source in a FreeBSD 14.4 guest by
`environments/freebsd/gnat.py` (D2428): GCC with FreeBSD ports'
`lang/gcc16` patches and binutils, compiled once by `gnat14`, and GPRbuild
with its own commit `6421e350274b`, which GNAT 16 needs; every source is
pinned in `environments/pins.sh`, and the 111 MB archive is cached under a
digest of its inputs, ten minutes to build on 16 processors and twenty on
the gate's four. A compiler built there defaults to `freebsd-x86-64` and
links with the base system's `cc` and binutils' `as` (D2427). The gate's new
`freebsd-toolchain` job restores or builds the archive, `freebsd-toolchain-main`
keeps it in main's cache, and `compiler/tests/freebsd/host.py` builds
`refine` in an amd64 guest under KVM and runs the complete local native
suite there as `freebsd-host-1` and `freebsd-host-2`, where fixture
execution compiles, links and runs the hosted corpus with that `refine`,
and `freebsd-host-release` packages `landin-VERSION-x86_64-freebsd.tar.gz`,
whose `refine` loads only `libthr` and `libc` and ran with the GNAT moved
away; the release workflow publishes it. All 1,294 cases passed in a local
guest, and the merged candidate passed gate run 45513329197 with boards
run 45517462370. The test program's native lane
learned FreeBSD (D2429): its C driver is the one `refine` would take, a level
is confirmed by the emitted lane's CPUID probe, the two fixtures that name
Linux's fault endpoints run with that lane's endpoints preloaded, the level
note and `-no-pie` stay Linux's, and its links take refine's FreeBSD
options. `Landin.Platform`'s native body counts FreeBSD's allocator through
jemalloc, flushing the thread's cache, and knows UFS and tmpfs compare
names as bytes. Found and fixed on the way: the item's text said the ports
carry GNAT 14, where FreeBSD's packages carry 12 to 15; the arm64 guest
asked QEMU for an iPXE ROM its firmware does not need, so `ipxe-qemu` is no
longer installed. Filed `SR-1817`, the FreeBSD arm64 lane's use of an arm64
host's KVM; `SR-1818`, the release build's memory at default parallelism;
`SR-1819`, the Windows lane's README on local arm64 hosts; and `SR-1820`,
`install.sh` not serving FreeBSD yet.

### R21.61 — refine on FreeBSD arm64

Status: complete
Depends on: R21.60

R21.60 on FreeBSD arm64. The gate's arm64 guest is emulated, where
building a compiler may outlast a job, and the gate runs on no host of
its own but the lab rig, so the evidence is a run on the maintainer's
arm64 host.
Exit evidence: a named run recorded in the item, in the FreeBSD arm64
guest under KVM on the maintainer's arm64 host, of R21.60's evidence:
`refine` built there with the pinned GNAT, and the test program, the
native adapter's cases and the hosted corpus it compiles passing; the
host in `docs/capabilities.md` and a release archive for it.

Done: `refine` builds and runs on FreeBSD arm64, where it defaults to
`freebsd-arm64` (D2469) and links with the base system's `cc`, whose
Clang also assembles. The named run (D2470) was in the FreeBSD 14.4 arm64
guest under KVM on the maintainer's arm64 host, 20 processors in 8 GiB:
`environments/freebsd/gnat.py --runner-ssh`, new, built the pinned GNAT
16.1.0 and GPRbuild 26.0.0 there in ten minutes (archive key
`b07aa20481369ea7`, 104 MB); `compiler/tests/freebsd/host.py` built
`refine` at 82c1473a3 and ran the complete local native suite, 1,295 of
1,295 cases in 17 minutes, fixture execution compiling, linking and
running the hosted corpus with that `refine`; and its release leg at
b03be6e7 packaged `landin-0.2.11-aarch64-freebsd.tar.gz` (sha256
`81c05fff…f53177999`), whose `refine` loads only `libthr` and `libc` and
ran with the GNAT moved away. No release publishes that archive until
Q-279 is answered. Findings fixed: the test program's native FreeBSD
arm64 C link lacked `-Wa,-L`, so the two `r440-native` ABI fixtures'
foreign `.L` names were undefined, and its level refusal expected GNU
as's words rather than Clang's; `host.py` left FreeBSD arm64's 1 GiB data
ceiling, which refuses `large-array-offset-is-addressed`, as `check.py`'s
lanes do not; a release build killed `gnat1` in 8 GiB at one job per
processor, so `scripts/build.sh` now runs one job per 2 GiB of memory
when no `-jN` is named (`SR-1818`, settled); and the gate's Cortex-M and
Xtensa installs failed because Debian's pool dropped two locked packages,
which `environments/cortex-m/setup.py` now takes from
`snapshot.debian.org` at the lock's time.

### R21.70 — What Windows still lacks

Status: complete
Depends on: R21.61

The gaps R21's items recorded on Windows, scheduled by the register sweep
of 2026-11-25: `SR-1697`'s debugger case whose file name Git for Windows
refuses, so that a Windows runner checks the repository out; `SR-1694`'s
C peers, which run against no Windows image; `SR-1695`'s entry, which
checks no processor level; `SR-1696`'s stack switch, which leaves the
TEB's bounds naming the first stack, and `SR-1747`'s switch and start
routines without the unwind tables a Windows debugger walks; `SR-1698`'s
images, which no lane measures; `SR-1736`'s executable named without
`.exe` and the private directory a failed link leaves; `SR-1748`'s two
`--debug=full` builds that differ; and `SR-1797`'s lane, which keeps
Windows Error Reporting away only where the image has disabled it.
The maintainer moved it into R21 behind R21.61 in answering Q-285, so
that R21's gate waits for the Windows gaps.

Exit evidence: each row's completion on both Windows architectures where
it names one, in the gate's Windows jobs, and switch_frames.py's session
in the Windows debugger lane.

Done: every row the item names is closed on both Windows architectures,
in gate run 45606318679, whose 100 jobs passed. The repository checks out
on Windows: the debugger case's oddly named source is written at run time
and `check.py` refuses a tracked path Windows cannot hold, and
`windows-runtime` and `windows-arm64-runtime` run their lane from a
checkout. Those jobs also run `compiler/tests/windows/check.py
--kind=abi`, which links each ABI fixture's C peer with llvm-mingw's
Clang and C runtime on the runner (D2473): 22 fixtures now name both
Windows targets and two new ones hold variadic floats and, on x86-64,
every register Win64 makes a callee save across a callback C enters. The
first run found two Win64 defects, fixed: an imported function's address
was read through a GOT COFF does not have, which loaded the function's
first instructions (D2471), and a `distinct f32` crossed in RCX (D2472).
A Windows image holds the processor to its level before `main`, sharing
x86-64's reading with Linux in the new `platform/x86_64`, Windows arm64
by `IsProcessorFeaturePresent`, which reports no RDM (D2475-D2477). A
stack switch carries the TEB's bounds, a fixture traps in kernel32 on a
prepared stack, and the switch and start routines carry unwind tables and
PDB procedures, so `switch_frames.py`'s session runs in both Windows
debugger jobs at four profiles (D2479-D2481). The `measure-size` job
measures both Windows targets, `size-only` in the runner table, through a
PE reader. An image named without `.exe` keeps its name and a failed link
leaves no private directory (D2485); two links of one program, with or
without `--debug=full`, are the same bytes (D2486), which the gate showed
held only inside the flake's `SOURCE_DATE_EPOCH` until the MinGW link took
`/Brepro` (D2487). The lane keeps Windows Error Reporting away with a job
object (D2474): with WER on, the whole x86-64 corpus passed 3,706 of 3,706
on a Windows 11 host, where the error mode alone had left 14 traps past
their limit. The usability findings met building the project's Windows
hosts are closed by the Windows lane's README, which now names the route
a Windows arm64 guest gives and the checkout; the rows the item filed are
`SR-1851`, `SR-1852` and `SR-1859`.

### R21 gate
The corpus and debugger sessions on both architectures on GitHub's Windows
runners, and the corpus linked by Microsoft's toolchain on both; `refine`
built and tested on FreeBSD x86-64 in the gate and on FreeBSD arm64 in
R21.61's recorded run; and the Windows gaps R21.70 names closed by its
exit evidence.

Claimed after R21.70, on main `ab882b954`. R21 declared no window, so
each item reached main by its own promotion after its candidate's complete
pass and boards dispatch, and main's gate passed after each. That tree
passed the full
[pass](https://github.com/701-dev/Landin/actions/runs/45640994727), 92
jobs passed and 8 skipped by their conditions, and a
[boards dispatch](https://github.com/701-dev/Landin/actions/runs/45648808530),
which main's [gate](https://github.com/701-dev/Landin/actions/runs/45653929208)
reused. In that pass the Windows runners ran the corpus and the debugger
sessions on x86-64 and arm64 (`windows-runtime`, `windows-debugger`,
`windows-arm64-runtime`, `windows-arm64-debugger`), and the corpus linked
by Microsoft's toolchain on both (`windows-microsoft`,
`windows-arm64-microsoft`). `refine` was built and tested on FreeBSD
x86-64 (`freebsd-toolchain`, `freebsd-host-1`, `freebsd-host-2`,
`freebsd-host-release`); FreeBSD arm64 rests on R21.61's recorded run
(D2470). R21.70's rows are closed in the same jobs: both runtime jobs ran
from a checkout and linked the ABI fixtures' C peers, both debugger jobs
ran `switch_frames.py`'s session at its four profiles, and `measure-size`
measured both Windows targets. Q-279 is answered; until a release
publishes the FreeBSD arm64 archive, `SR-1892` holds that work.

## R22 — Library additions

What a newcomer expects to find, written against the library R20 left: a
mathematical basis broad enough that people in most fields need no
foreign library first, float text, Unicode, encodings, locale formatting
and regular expressions, bits and byte order, random draws, sockets by
name, command-line arguments, text's everyday calls, the calls a
newcomer's first programs missed, the five programs
the Benchmarks Game comparison lacks, and at the end a measured basis for the library's optimization
with a continuous lane, as R16 has for code generation.

Placement, data and evidence for each are in `library-inventory.md`'s
appendix B §5. A table derived from outside data (the Unicode Character
Database, the WHATWG and IANA encodings, CLDR) comes from a generator
program with a pinned input, its output checked in and held current by a
check, the route `refine svd` and `scripts/linux_syscalls.py` take. No
build tool is assumed and nothing runs at compile time. Each module has a
consumer outside its fixtures: a port, another module, or an example
program in `examples.md`.

The mathematics is divided by subject and by what depends on what.
R22.10 to R22.19 are the numbers and linear algebra: elementary
functions, complex numbers, special functions, exact big numbers, fixed
point, dense matrices, linear systems, eigenvalues, small geometry and
sparse matrices. R22.70 to R22.76 are the numerical methods built on
them. Coverage is broad, not complete: each item says what it covers and
what it leaves out, and a part left out waits for a consumer. C's
`<math.h>`, GMP, BLAS, LAPACK, Eigen, OpenFOAM and mlpack are checks of
breadth, not interfaces to copy; nothing is bound from them and no
C-callable BLAS or LAPACK names are offered.

Every mathematical module is freestanding, available on every target:
`core/math`, `core/big`, `core/bits` and `core/random` in `core/*`, and
since R24.40 the numerical methods and the complex and fixed-point numbers
they use in `numeric/*`. Storage is the caller's, scratch comes from a passed allocator or a caller buffer whose
size the routine states, and nothing keeps global state. Each
floating-point routine comes in `f32` and `f64` on every target, through soft float where there
is no unit; whether it is written once over a concept both meet is R20's
answer on `type is C`. Accuracy is stated per routine and pinned against
an oracle computed outside the program, and each module's image size on
Cortex-M0's soft float is measured. Everything is single-threaded.

### R22.10 — Elementary functions

Status: complete
Depends on: R20

`core/math`, `SR-96`: the functions of C's `<math.h>` that most programs
use, over `f32` and `f64`, written in Landin so that results agree across
targets. Classification and manipulation of the representation, rounding
and remainders; `sqrt` and `fma` as instructions where the target has
them, since IEEE makes both exact, through a builtin, which D630 has so
far refused, or an assembly block per target, decided here; `cbrt` and
`hypot`; exponentials and logarithms with
their `expm1` and `log1p` forms; powers; the trigonometric and hyperbolic
functions and their inverses; `erf`, `erfc`, `tgamma` and `lgamma`; the
constants. Ported from musl's and FreeBSD's msun or CORE-MATH, each
function's error in units in the last place stated. From R20: the naming
of its module and routines, and whether floats get ordering evidence.

Leaves out: correct rounding where it is not cheap, rounding modes other
than to nearest and the floating-point environment's flags, C23's
pi-scaled, narrowing and decimal functions, and any other format.

Exit evidence: every function within its stated error of MPFR's
correctly rounded values, one-argument `f32` functions exhaustively and
the rest on a random and a hard-case set, on every target; image size on
Cortex-M0's soft float measured.

Done: `core/math` holds the functions R22.10 names, each generic over
`math.floating`, which `f32` and `f64` meet, under C's names where they are
the mathematics' own and words elsewhere (D2552). It is ported from msun's
files under Sun's notice, and `exp2`, the software `fma` and `gamma` are
written here, since msun's are under other licences (D2554, Q-306); the
square root and `fma` are the float unit's instructions in assembly where
there is one, and computed from the bits on Cortex-M0, RV32 and Xtensa
(D2551). Every routine's error is stated in its doc comment (D2553): zero
for the exact ones, the square root and `fma`; below an ulp for most; up
to 4.2 for the hyperbolic functions, `erfc`, `log_gamma` above -2, `atan2`
and `hypot` at f32, as msun's own are, which `SR-1898` holds; and
`log_gamma` loses its relative accuracy near its zeros below -2,
`SR-1897`. `scripts/math_oracle.py` builds compiler/tests/math/oracle.c
against MPFR and writes the 36 `math-*` fixtures, whose tables of
specials, random and hardest-to-round inputs pass on every target the
gate runs, the firmware lanes included, thirteen of them past Cortex-M0's
flash at `none/off` alone and executed at its other profiles. A million
random inputs per routine and width, and every input of each
one-argument f32 routine, `log_gamma`'s above -2, were measured against
MPFR on Linux x86-64, and those routines' 2^32 f32 results compared bit
for bit, every NaN as one, on Linux arm64 and RV64 under QEMU (Q-307). Each
fixture's Cortex-M0 image is measured in compiler/tests/math/README.md,
and `examples.md` computes great-circle distances with it. The
trigonometric stream found x86-64's `size` allocator giving a value its
slot's register while an earlier value still held it (D2157), fixed with
`runtime/slot-register-keeps-an-earlier-store`; the Cortex-M0 lane found
the software square root's exponent and f32 pairing wrong; `log_gamma` at
f32 overflowed to the largest float; and the oracle now rounds a special
to its width, checks in resumable parts and takes a domain. Filed:
`SR-1895`, a NaN's bits differing between targets unsaid; `SR-1896`, a
hexadecimal float without its point refused without saying so. Q-306,
Q-307 and Q-308, floats' ordering evidence, are open with their
defaults.

### R22.11 — Complex numbers

Status: complete
Depends on: R22.10

A complex number over `f32` and `f64`: arithmetic with C's Annex G
treatment of infinities, absolute value, argument and polar form, and the
complex elementary functions: `exp`, `log`, powers, `sqrt`, and the
trigonometric and hyperbolic functions and their inverses. R22.17's
eigenvalues, R22.70's polynomial roots and R22.73's transforms use it.

Leaves out: complex special functions; matrices of complex elements, a
later addition by Q-67's answer.

Exit evidence: each function within its stated error of MPC's values,
with branch cuts and signed zeros as Annex G gives them, on every target.

Done: `core/complex` holds `number(item)`, a struct of `real` and
`imaginary` over `math.floating`, and every routine R22.11 names, each
written once over the concept with the parts' own arithmetic, under C's
names where they are the mathematics' own and words elsewhere: `add`,
`subtract`, `multiply`, `divide`, `negate`, `conjugate`, `project`,
`polar` and `from_polar` (D2634). Annex G's special values and its signed
zeros on each side of a cut hold throughout; a sign the annex leaves open
is whatever the arithmetic gives (D2635). Nothing is ported, msun's
complex files being BSD-2-Clause under Q-306's default: the square root,
`tanh` and `atanh` are Kahan's, the arcsine and arccosine Hull, Fairgrieve
and Tang's, and `multiply` and `divide` sum their products with an fma's
recovered error, each product over its own exponents, so that no
magnitudes overflow or lose a part (D2637). Each routine states its error
per part, from 1.0 ulp for `multiply` to 6.1 for `tanh`, and `pow`'s, 19
ulp of the larger part on bounded domains, grows with |w·log z|
(`SR-1949`). `scripts/math_oracle.py` gained MPC beside MPFR: complex
shapes of up to four input floats, MPC evaluated in MPFR's whole exponent
range, where its intermediates no longer underflow, a part beside NaN
compared by magnitude, and a normwise bound for `pow` (D2636). The 30
`complex-*` fixtures and `library-shared-complex` pass on every target the
gate runs, the firmware lanes included. A single elementary function at
`f64`, or a trigonometric one at either width, is past Cortex-M0's 32 KiB
with the `core/math` it calls and the soft float, whose `f32` sine
reduces in `f64` (`SR-1950`); so the families whose `f32` half fits have
a fixture per width, thirteen fixtures run on Cortex-M0, eight at every
profile, and the rest are recorded as image limits and run on the
Cortex-M7 lane. That lane found `tanh` taking the sign of an imaginary
zero from the sine of an overflowed `2y`, a NaN whose sign is each
target's own (`SR-1895`), fixed with `sin y · cos y`. A million random
inputs per routine and width were measured against MPC on Linux x86-64.
Filed: `SR-1948`, generic float code naming no width's facts, and
`SR-1951`, `item.py boards --watch` dispatching again over a queued run.

### R22.12 — Special functions

Status: complete
Depends on: R22.10

The functions statistics, physics and engineering reach for after the
elementary ones: the incomplete gamma and beta functions and their
inverses, the logarithm of the beta function, the digamma function, the
inverse error function, the exponential integral, and the Bessel
functions of the first and second kind and their modified forms for real
order and argument. R22.74's distributions stand on them. `SR-1897`'s
`math.log_gamma` below -2, on which the incomplete gamma and beta
stand, and `SR-1948`'s facts of a width, which generic code over
`math.floating` cannot name, are scheduled here by the register sweep of
2026-11-26. Since it adds to `core/math`'s public names, it also names a
positive infinity and a quiet NaN for each floating type, `SR-2144`
(the register sweep of 2026-11-28b), documented with sign and payload.
[Q-497](roadmap/questions/Q-497.md) asked whether `core/math` may port
Boost.Math's routines under the Boost Software License; the maintainer
agreed. [Q-498](roadmap/questions/Q-498.md)
asked whether the special functions stay a module of their own,
`core/special`; the maintainer chose it.

Leaves out: elliptic integrals and functions, hypergeometric and Airy
functions, the zeta function, spherical harmonics, and complex arguments.

Exit evidence: each function within its stated error of MPFR's or
another higher-precision reference's values over its stated domain, on
every target; `SR-2144`'s constants round-tripped through `is_nan` and
comparison by a fixture.

Done: `core/special`, a module of its own beside `core/math` (D3304,
Q-498's answer), holds `log_beta`, `gamma_lower`, `gamma_upper` and
their inverses, `beta_lower`, `beta_upper` and their inverses, `digamma`,
`inverse_erf`, `inverse_erfc`, `exponential_integral` and `bessel_j`,
`bessel_y`, `bessel_i` and `bessel_k` of any real order, each computed at
`f64` for both widths, so every `f32` result is the `f64` one rounded
once (D3295). They port Boost.Math, whose licence asks only a notice kept
with the source (D3298, as Q-497's answer allows), and depart from it wherever
`f64` lost what Boost's promotion to `long double` kept: pairs through the
incomplete functions' prefixes and sums, exact phases and scales through
the Bessel functions (D3299-D3301, D3303). The oracle gained Arb beside
MPFR, an inverse found by bisecting the format's floats, and an envelope
where a function has zeros (D3296). At `f64` the measured errors are 2.8
to 4.5 ulp for digamma, the inverse error functions and Ei, a few ulp for
the incomplete functions near their peaks, growing with |a - x| to 30, 21
where min(a, b) < 1, and 23 to 51 ulp for the Bessel functions over
|order| <= 100 (`SR-2289`); every `f32` result measured is correctly
rounded. `log_gamma` below -1 shifts to (1, 2) by an exact product and
expands about each zero, within 3.3 ulp for every finite `x` where it was
10^5 near the zeros, and its `f32` routine is the `f64` one rounded once,
correctly rounded on all but two of the 2^32 inputs (D3302, settling
`SR-1897`). `core/math` names each width's facts and `from_f64`
writes a constant once for both, which `core/complex` now reads in place
of its `pick`, with an infinity and a quiet NaN of each width (D3297,
settling `SR-1948` and `SR-2144`). Seven `special-*` fixtures, one per
family with both widths' tables, `math-width-facts`, and
`log_gamma`'s two redrawn pin it; past Cortex-M0's 32 KiB they are image
limits that the Cortex-M7 lane executes, and RV32's lanes no longer hold
`log_gamma` (`SR-2291`). Batch 6's gate found the Cortex-M backend moving
banked float parameters into their registers one at a time, so that a
slot held in a later parameter's incoming register overwrote it, which
`beta_lower_inverse` met on the Cortex-M7 at `size` and `speed`; the
moves are now one parallel copy (D3305, `float-parameters-in-registers`).
It found too that checking the special functions in every program of
`core/math` took `build-modes` past its limit, which their own module
ends (`SR-2292`). Filed: `SR-2288`, the exhaustive
record stale for nine routines before this item and for `log_gamma` by
it, and `SR-2290`, the oracle's limits that measurement met.
Landed in batch-6 on gate 46282370497 and boards 46282380994. The
batch's gates found the complex and width-facts fixtures past
Cortex-M0's and RV32's flash at `none/off`, `complex-divide-f32` 244
bytes past it once core/math's width facts linked soft double into f32
images, the beta inverses' register moves on the M7, and its 26
fixtures' compiling taking `build-modes` past its 45 minutes. Each was
fixed on the batch's branch, the fixtures folding to seven under
`core/special`. Its `core/math` adds 24 bytes of `.data.rel.ro` to
n-body and spectral-norm on every hosted target. On FreeBSD that takes
`speed-off/spectral-norm`'s `.relro_padding` across a page, 3.5% that is
alignment and not code.

### R22.13 — Big integers and rationals

Status: complete
Depends on: R20

Arbitrary-precision arithmetic in two layers. The lower works on
caller-supplied limbs with no allocator, as GMP's `mpn` does, so that
firmware and R22.20's parser can use it: addition, subtraction,
multiplication from schoolbook through Karatsuba to Toom-3, division with
remainder, shifts, comparison, and decimal and hexadecimal text. The
upper is a signed integer and a rational that grow through the caller's
allocator: arithmetic, floor and truncating division, powers, integer
roots, the greatest common divisor, modular inverse and exponentiation,
bit operations, and conversion to and from the machine integers and
floats with stated rounding. By Q-69's answer, arbitrary-precision
floating point is a later addition, and the two layers are designed so
that it can stand on them.

Leaves out: arbitrary-precision floating point, FFT multiplication and
the Toom variants above three, primality proofs and factoring, and
constant-time operations, since Landin writes no cryptography.

Exit evidence: an oracle set computed by another implementation passes
on every target; multiplication and division timed from one limb to a
million bits; the lower layer's image size on Cortex-M0 measured.

Done: `core/big/limbs` holds naturals in the caller's 32-bit limbs on
every target, with no allocator, and `core/big` the `integer` and the
`rational` over them, each routine writing a destination the caller's
allocator grows (D2594). A destination may be an operand, a copy is made
with `set` (D2595), and every loop keeps its temporaries, so an arena
holds a call whatever its length (D2596). A zero divisor stops the
program and only foreseeable conditions fail (D2597); conversions to a
float round once, ties to even (D2598); bit operations read two's
complement without end (D2599); rationals stay in lowest terms under
`rational_` names (D2600); multiplication is schoolbook, Karatsuba and
Toom-3, division Knuth's Algorithm D (D2601). `scripts/big_oracle.py`
writes the 16 `big-*` fixtures from Python's integers and fractions,
with operands to 320 limbs drawn from `core/random` and compared by
digest; they pass on every target the gate runs. On Cortex-M0's 32 KiB
reference, sums, products, quotients, powers, the greatest common
divisor, bits, conversions and text execute at every optimized profile;
roots, the modular inverse and power and the rationals need both
multiplication and division and outgrow it, so their corpus rows record
profile limits and the `mps2-an500` lane executes them, `SR-1929`. The
limb layer is 20,310 bytes at `size/auto` there, and a million-bit
product takes 58 ms on x86-64 against 2.1 s for a division, whose
subquadratic form waits in `SR-1928` (compiler/tests/big/README.md).
`examples.md` computes 50 factorial and a harmonic number exactly. The
`mps2-an500` lane found Cortex-M frames freeing a deferred widening's
operand home at the widening rather than at its reader, so that at
`armv7-m` and `armv8-m.main` `u64(a[i]) + u64(b[i])` after a call added
`b[i]` twice (D2120), fixed with
`runtime/widened-operands-keep-their-homes`. Fixed on the way:
`refine fmt core/big core/big/limbs` refused the nested directory as
holding no source (D385), and `scripts/add_fixture.py` printed that
command.

### R22.14 — Fixed-point arithmetic

Status: complete
Depends on: R22.10

For targets without a float unit, the Q15 and Q31 formats firmware signal
processing uses: saturating and rounding arithmetic, conversion to and
from floats, square root, reciprocal, the trigonometric functions, `exp`
and `log`, and dot products and FIR filters, which R22.73's fixed-point
transforms use. It stays by Q-70's answer.

Leaves out: other Qm.n formats and fixed-point matrix factorizations.

Exit evidence: each operation within its stated error of an exact or
MPFR reference on every target; its cycles against the same routine in
soft float recorded on Cortex-M0 on the rig.

Done: `core/fractional` holds Q15 and Q31 as `distinct i16` and
`distinct i32`, every routine generic over `fractional.format`, named so
because `fixed` is a keyword (D3375). Every result is rounded once, a tie
upward, and saturated, and nothing traps (D3376); angles are half-turns,
a half-turn written -1 (D3377); `exp`, `log` and the reciprocal give a
fraction and a power of two, the logarithm keeping its relative precision
near zero (D3378); `dot` and `fir` sum exactly and round once, the
filter's state the caller's slice (D3379). The elementary functions sum
their series in 32-bit fractions from 16-bit products (D3380): every q15
result of a one-argument function is correctly rounded, checked by
`scripts/fractional_oracle.py measure` against MPFR for every q15 input,
`atan2`'s within 0.501 units, and q31 results within 1.6 units for `sin`
and `cos`, 3.4 for `tan`, 1.1 for `atan` and `atan2`, 1 for `exp` and 0.9
for `log` over a million random inputs; the
arithmetic, conversions, square root, reciprocal, dot product and filter
gave the exact result for every input tried. A first version in 60-bit
fractions was correctly rounded at q31 too but cost 26,000 instructions a
sine on Cortex-M0 against soft float's 3,200, each 64-bit product there a
call with a 64-bit division to check it; the 32-bit one costs 832 at
q15. The seven `fractional-*` fixtures and `library-shared-fractional`
pin the routines on every target, firmware lanes included, and the
timing workloads (D3381) time the same work on every board, the RP2040's
Cortex-M0+ among them, split so that each fits 32 KiB at every level on
every firmware target, as Jan asked when one holding everything did not
fit RV32 at `none`. On the Cortex-M0 reference at `speed/auto` the block
of filter, dot product, square root, `exp` and `log` takes 0.56 M
instructions at q15 and 0.83 M at q31 against 0.86 M in soft float, and
64 `atan2`s 0.15 M at either width against 0.29 M; 64 sines take 0.08 M at
either width, with no soft-float workload, since `math.sin` alone passes
RV32's 32 KiB at `none`, so its cost is the emulator's, 3,157
instructions a call against 832 at q15.
Their size, instruction and cycle baselines are new keys, recorded from
the batch's gate and boards. Filed: `SR-2340`, a distinct scalar crossing
every call as an aggregate under D213, most of a q15 multiply's 229
instructions; and `SR-1979` met again, an `if` expression inside a
conversion typed by its literal arm and refused at its typed one.
Landed in batch-6 on gate 46282370497 and boards 46282380994, whose
figures and cycles for its eight workloads the batch recorded. In the
batch its oracle took `--refine` from `lane_refine`, and its timing
workloads were split so that the angle and the sine are measured again.

### R22.15 — Dense vectors and matrices

Status: complete
Depends on: R22.10

The dense array as linear algebra sees it: a vector or matrix as a view
over caller storage, with rows, columns and strides in either order, and
transposed and sub-matrix views without copying; element-wise operations,
reductions and norms; and the products everything after it stands on, in
the breadth of the BLAS's three levels: scaled sums and dot products,
matrix-vector products and rank-one updates, matrix products, triangular
products and solves, and symmetric rank-k updates. The matrix product is
blocked and packed for the cache from the start, the established
strategy. Small fixed-size vectors are R22.18's. By Q-67's answer the
elements are real, and the matrix's design leaves room for complex
elements as a later addition.

Leaves out: banded and packed storage, complex elements,
extended-precision accumulation, arrays of more than two dimensions, and
lazily fused expressions, which need templates Landin does not have.

Exit evidence: the cases of BLAS's own test programs translated as a
fixture, every test ratio under their threshold of 16, on every target;
the `f64` matrix product at n=1000 timed against OpenBLAS on one core.

Done: `core/dense` holds `vector(item)` and `matrix(item)` over
`math.floating`, views over the caller's storage with a step for rows and
one for columns, so either layout, a leading dimension, a transpose and a
block are views of one storage (D2694); a view holds a writable slice and
a routine writes only its `into` (D2695); steps are unsigned, so the
BLAS's negative increments have no counterpart (D2696); a transposed
operand is a transposed view and a triangle the view's own, with
`upper`/`lower`, `stored`/`unit` and `left`/`right` atoms in place of the
BLAS's flags (D2697). A shape mismatch or a view past its storage stops
the program at the call (D2698); `beta` 0 reads no output, `alpha` 0 no
operand, and an empty product is `beta` times the output where the
reference BLAS returns early (D2699). The element-wise operations,
reductions and norms, the rotations, the second level and the third are
written from the mathematics (D2702); `norm_two` and `rotation` scale as
Anderson's Algorithm 978 does, and `modified_rotation` keeps its rescaled
entries where the reference resets them on a second pass (D2701). The
product packs `b`'s panels and `a`'s blocks into a scratch the caller
gives, `product_scratch` long, and multiplies with a 4 by 2 register
kernel, which beat a 4 by 4 one that spilled its sums; a short scratch
cuts smaller blocks and none multiplies unpacked (D2700). `dblat1`,
`dblat2` and `dblat3` of Reference-LAPACK 3.12.1 are translated, their
licence in each fixture's NOTICE and named in `LICENSE`, into
`runtime/dense-blas-level-1`, `-level-2`, `-level-3-f64` and
`-level-3-f32`: every case at both widths, laid out by columns with a
leading dimension and again by rows, every test ratio under 16, the
largest 2.3, on every hosted target; firmware runs every eighth case of
level 2 and every sixth of level 3 in its 20 seconds, and the five large
fixtures, past the 32 KiB of Cortex-M0 and the RV32 lanes, are image
limits there and run on the Cortex-M7 and Xtensa lanes. `runtime/dense-views-and-norms` and `runtime/library-shared-dense`
check the rest exactly. `scripts/dense_timing.py` times the `f64` product
at n=1000 on one Zen 2 core: 0.41 s against OpenBLAS 0.3.33's 0.049 s,
8.2 times, mostly vector instructions refine does not emit (D2703).
Found and fixed: a trap given a `caller` parameter whose type `site` is
declared nowhere stopped checking on an internal defect, pinned by
`negative/compiler-unreachable-undeclared-site`; and `check.py`'s
parameter-order control counted a `math.floating` operand as a
capability. Level 2's own check on the Cortex-M7 lane met the Cortex-M
backend freeing a deferred widening's operand home (D2120) while the
widening was still read, `k * ((k + 1) * k)` giving 4 for 2 at size;
R22.13 fixed the same on main first, and the merge keeps its fix with
`runtime/widening-operand-outlives-product` beside its fixture. Filed: `SR-1978`, the scalar kernel's loop and the missing
vector instructions, and `SR-1979`, an `if` expression's or a literal
range's type taken from a literal or an atom with no note of the written
type that fixes it. It landed in R22.36's train: gate run 45920421418,
passed on its second attempt after the first failed only in `SR-1882`'s
cancellation race and `SR-1940`'s stack-switch step, and boards run
45920432106.

### R22.16 — Linear systems and least squares

Status: complete
Depends on: R22.15

The factorizations and what they solve: LU with partial pivoting,
Cholesky, symmetric indefinite LDLᵀ with Bunch–Kaufman pivoting, QR by
Householder reflections with and without column pivoting, and the
complete orthogonal factorization; solving for one or many right-hand
sides, the determinant, the inverse and condition estimates; linear least
squares for full-rank and rank-deficient problems, minimum-norm
solutions included; tridiagonal systems. Blocked over R22.15's products
as LAPACK's are.

Leaves out: banded and packed forms beyond tridiagonal, constrained and
generalized least squares, equilibration, extended-precision refinement,
updating a factorization after a low-rank change, and complex matrices
(Q-67's answer).

Exit evidence: LAPACK's scaled residual tests for these families, such as
`norm(A - LU) / (n norm(A) eps)`, under its threshold of 20 over its generator's matrix
kinds, on every target; n=1000 timed against LAPACK over OpenBLAS on one
core.

Done: `core/dense` holds the factorizations beside the products, in
place over the caller's views and written from the published methods
(D3455): LU with partial pivoting, its solves, determinant, inverse,
triangular inverse and condition estimate; Cholesky and the symmetric
indefinite LDLᵀ with Bunch and Kaufman's pivoting, each with its solve,
inverse, condition estimate and determinant, the upper triangle factored
as the lower one's transpose, `Uᵀ·U` and `Uᵀ·D·U` (D3460), the 2 by 2
blocks recorded by `ldl_pivot` (D3461); QR by Householder reflections,
`Q` applied and formed, QR with column pivoting, every column free
(D3464), and the complete orthogonal factorization; least squares of
full rank, overdetermined or of least norm, and of any rank by
incremental condition estimation, a transposed problem being a
transposed view (D3463); general and positive definite tridiagonal
systems as three vectors (D3462). A singular or indefinite matrix fails
with `dense.singular` or `dense.not_positive_definite`, LU, LDLᵀ and
the tridiagonal factorization complete, Cholesky stopped where it fails
(D3456); work space is the caller's scratch, a shorter one cutting
narrower blocks (D3457); every condition estimate stands on Higham's
1-norm estimator by reverse communication (D3459). LU is blocked in 64
columns over a recursive panel, Cholesky and LDLᵀ in 48, the QR forms
in 32 by the compact WY representation, each by a sweep at n=1000, the
trailing update through `dense.multiply`; the complete orthogonal
factorization is unblocked (D3458). LAPACK 3.12.1's `dchkge`,
`dchkpo`, `dchksy`, `dchkqr`, `dchkq3`, `dchktz`, `dchkgt`, `dchkpt`
and `ddrvls` are translated into eighteen `dense-lapack-*` fixtures over
one translation of its matrix generator, `compiler/tests/lapack/generate`,
which `runtime/dense-lapack-generator` holds to LAPACK's own numbers;
every ratio is under 20 at both widths, where `dtest.in`'s threshold is
30, laid out by columns and by rows, on every hosted target and in a
stride on the Cortex-M7 and Xtensa emulators, Cortex-M0 and the RV32
lanes recording image limits (D3465); refinement and the SVD drivers are
not translated, and each header names its departures. LAPACK's licence
is in each fixture's and module's NOTICE and named in `LICENSE`.
`runtime/dense-linear-systems` is the library page's example.
`scripts/lapack_timing.py` times the factorizations at n=1000 against
LAPACK over OpenBLAS on one core: each takes about eight to ten
times LAPACK's time, the product's own ratio, by the sweeps that chose
the blocks, and 6.0 to 13.4 times in the integrated tree's one run on a
loaded host (D3466). Found and
fixed: `hosted/system`'s `system.words` named every library atom but
none of `core/dense`'s once they were added, which `check.py` does not
hold and which only a program reaching it refused. Filed: `SR-2380`, every
program asking for an atom's words now checks `core/dense` too; `SR-2381`,
Xtensa images past 256 KiB of code do not link; `SR-2382`, a two-line
call's bare `else` divides an `if` arm without L0110.
Landed in batch-7 on gate 46337339644 and boards 46337347489. Its 456 `build-modes`
requests, about six seconds each on the merged tree against under one for
the corpus's others, left the four shards' slowest no margin under their
45 minutes, so `main` took the comparison to six shards first (D3635), in
which the batch's took 17.5 to 29.9 minutes; R22.52 retired `SR-2380`
in the same batch.

### R22.17 — Eigenvalues and singular values

Status: complete
Depends on: R22.16, R22.11

The symmetric eigenproblem by tridiagonal reduction and implicit QL or
divide and conquer; the singular value decomposition by bidiagonal
reduction; the general eigenproblem by balancing, Hessenberg reduction
and the shifted QR algorithm, its eigenvalues as R22.11's complex
numbers; eigenvectors on request. On them, the functions of a matrix
most fields use: the exponential by scaling and squaring, the square
root, the pseudo-inverse and the rank.

Leaves out: generalized problems over a pair of matrices and the
generalized SVD, eigensolvers for banded and sparse matrices, selecting
eigenvalues by range, reordering a Schur form, the CS decomposition,
other functions of a matrix, and complex matrices (Q-67's answer).

Exit evidence: LAPACK's residual and orthogonality tests for its
symmetric, general and SVD paths under its threshold, on every target;
times at n=1000 recorded against LAPACK over OpenBLAS on one core.

Done: `core/dense` holds the three paths beside the factorizations,
written from the published methods (D3636). The symmetric: the
tridiagonal reduction from either triangle, blocked in 32 as `latrd`,
the upper as the transposed lower (D3638), its `Q` formed and applied,
the root-free and implicit QL and QR iterations and divide and conquer
with Gu and Eisenstat's eigenvectors and a secular equation of its own,
and the drivers `symmetric_eigenvalues` and `symmetric_eigen`, which
divides and conquers when the scratch holds it. The singular values: the
bidiagonal reduction blocked as `labrd`, its `Q` and `Pᵀ`, Demmel and
Kahan's bidiagonal QR, and `singular_values` and
`singular_value_decomposition`, thin or full by the views, with
`pseudo_inverse` and `rank` at NumPy's cut-off (D3639). The general:
`balance` and its undoing, the Hessenberg reduction blocked as `lahr2`,
the real Schur form by the double shift and, for blocks of 75 and more,
the multishift QR with aggressive early deflation, its eigenvalues
`core/complex`'s numbers read from `T` apart, the eigenvectors of `T` and
of `A`, and the drivers `eigenvalues`, `eigen` and `eigen_both` (D3640).
An iteration past its bound fails `dense.not_converged` (D3637). On them
`exponential`, Higham's scaling and squaring to degree 13 (D3641), and
`square_root`, his real Schur method, failing `dense.no_square_root`
where no real root exists (D3642). LAPACK 3.12.1's `dchkst`, `ddrvst`,
`dchkbd`, `ddrvbd`'s DGESVD, `dchkhs`, `ddrvev`, `ddrves` unsorted,
`dchkbl` and `dchkbk` are translated into seventeen `dense-lapack-*`
fixtures over the generator, which gains `dlatmr` and `dlatme` held to
LAPACK's numbers, and `orthogonal`'s `dqrt12` now uses
`dense.singular_values`; every ratio is under 20 at both widths but the
symmetric value comparisons at the orders 37 and 70 the fixtures add,
under `sep.in`'s 50, on every hosted target and in strides on the
Cortex-M7 and Xtensa emulators, Cortex-M0 and the RV32 lanes recording
image limits (D3643). `runtime/dense-exponential`,
`runtime/dense-square-root` and `runtime/dense-pseudo-inverse-f64` and
`-f32` hold the functions to closed forms and identities, and
`runtime/dense-eigenvalues` is the library page's example.
`scripts/lapack_timing.py` times the drivers at n=1000 against LAPACK
over OpenBLAS on one idle core: 3.8 times for the singular vectors to
11.3 for the singular values alone, 7.8 for the symmetric eigenvectors
and 8.0 for the general ones (D3644). Found and fixed: on Cortex-M hard
float a float parameter arriving on the stack and held in a register was
loaded before the parallel copy read that register, which failed the
general eigenvalue fixtures on the Cortex-M7 at `size` and `speed`
(D3645, amending D3305; `runtime/float-parameters-from-the-stack`); and
`SR-2381`, the derived Xtensa link script put every literal before all
code, so the general eigenvalue images past 256 KiB did not link: each
literal pool now lies beside its code (D3646), no board record moving.
Filed: `SR-2493`, `core/dense`'s matrix-vector products and symmetric
rank-k updates are unpacked loops, where the reductions lose most;
`SR-2494`, the timing scripts do not check that their core is idle; and
SR-2495, a code block in a later subsection of a module's library page
fails the site's check without saying why. Met again: SR-1979 and
`SR-2173`; `SR-2292`'s activation measured.
Landed in batch-9 on gate 46412540247 and boards 46412555779, the
ESP32 and ESP32-S3 legs under `SR-2381`'s link script among them, with
every board image matching its record; the batch's routed fix made the
promotion-line control take a planned item that carries no Promotion line.

### R22.18 — Small vectors, rotations and transforms

Status: complete
Depends on: R22.10

Vectors and matrices of two, three and four elements as plain values,
the cross product, rotations as matrices, quaternions and axis and angle
with their conversions and interpolation, rigid and affine transforms,
and a perspective projection: what graphics, robotics and a firmware
program fusing an inertial sensor's readings reach for, with no
allocator.

Leaves out: computational geometry (hulls, triangulation, intersection),
dual quaternions and camera models beyond the perspective projection.

Exit evidence: the identities pinned within stated error on every
target, a rotation's inverse its transpose and a quaternion's round trip
among them; image size on Cortex-M0 measured.

Done: `core/geometry` holds `vector2` to `vector4` and `matrix2` to
`matrix4`, plain structs over `math.floating`, each routine named for
its size (D3475); a matrix is its columns, multiplying a vector on the
right (D3476). Quaternions, an axis and angle and plane rotations
convert to and from matrices with one canonical answer each, Shepperd's
method from a matrix and an arctangent for the angle, and
`rotation_between` turns opposite directions by a half turn first
(D3477); `slerp` takes the shorter arc and finds its angle by an
arctangent, `nlerp` beside it (D3478); rigid and affine transforms
compose, invert and give their 4×4 matrices; `perspective` maps to
depth [0, 1], its far plane at infinity if wanted (D3479). Nothing
allocates or rescales against overflow, and only an exact zero length
or determinant is refused (D3480). Each routine states its error in
units of epsilon, and ten `geometry-*` fixtures, one per family and width,
hold 43 identities within those bounds, a rotation's inverse its
transpose and a quaternion's round trips through a matrix and an axis
and angle among them, with `runtime/library-shared-geometry`'s exact
results; `scripts/geometry_measure.py` runs a fixture's checks over a
million inputs on the host, from which the bounds were set (D3481).
Cortex-M0's images were measured: every `f32` family but the angles'
fits at every profile, 16.1 to 21.6 KB at `size/auto`, the `f64`
vectors' too, the other `f64` families at the size and speed profiles,
and the angles', whose `f32` sine and cosine reduce in `f64`
(`SR-1950`, restated), at none, 44.4 KB at `f32`; the Cortex-M7 lane
executes them (D3482). Filed: `SR-2390`, RV32's images of float code
1.5 to 1.8 times Cortex-M0's.
Landed in batch-7 on gate 46337339644 and boards 46337347489, beside R22.16's `core/dense`
and R16.48's RISC-V change, after which one RV32 limit's reason quotes
the size R16.48 gives.

### R22.19 — Sparse matrices and iterative solvers

Status: complete
Depends on: R22.15

Sparse matrices in compressed row and column form built from triplets,
their products with dense vectors and matrices, and the iterative
solvers for the systems discretized fields and graphs give: conjugate
gradients, BiCGSTAB and restarted GMRES, with Jacobi, symmetric
Gauss–Seidel and zero-fill incomplete Cholesky and LU preconditioners.
By Q-68's answer the solvers are iterative, and the format is chosen so
that sparse direct factorizations fit as a later addition.

Leaves out: sparse direct factorizations and fill-reducing orderings,
algebraic multigrid, sparse eigensolvers, and block and hierarchical
formats.

Exit evidence: each solver reaching its stated residual on a set of
matrices from the SuiteSparse collection, fetched by hash, on the hosted
targets, and on a small Poisson problem on Cortex-M0; iterations and
times recorded.

Done: `core/sparse` holds `sparse.matrix(item)` over `math.floating`,
a view over the caller's `starts`, `indices` and `values` compressed by
rows or by columns with each line's indices increasing, its transpose a
view of the same arrays, the form by columns the one CHOLMOD's and
UMFPACK's factorizations take, so by Q-68's answer they can stand
beside it later (D3656); a matrix built from triplets by two counting
sorts, duplicates summed and stored zeros kept (D3657); its products
with `core/dense`'s vectors and matrices and its triangular solves, on
`core/dense`'s triangles and diagonals (D3658); Jacobi, symmetric
Gauss–Seidel and Saad's IC(0) and ILU(0), which keep the matrix's
pattern and fail with `dense.singular` or `dense.not_positive_definite`
(D3659); and conjugate gradients, BiCGSTAB and restarted GMRES, which
stop on the true residual relative to that of `b` and report their
iterations, residual and outcome rather than failing (D3660). BiCGSTAB
starts again from the true residual when its residual turns orthogonal
to its shadow, which HB/orsirr_1 with Jacobi met after 449 iterations
(D3661), and GMRES works in place in its scratch, which kept it within
Cortex-M0's 32 KiB at `size` (D3662). `scripts/sparse_matrices.py` fetches
eleven matrices of the SuiteSparse collection by SHA-256 and writes them
as test-support modules under the collection's CC BY 4.0, named in
`LICENSE`; `runtime/sparse-collection-symmetric` solves six by conjugate
gradients and `runtime/sparse-collection-general` five by BiCGSTAB and
GMRES(30), each with every preconditioner where the case converges, to
a true relative residual of 1e-8 within a tenth and two over the
iterations recorded in compiler/tests/sparse/README.md, on every hosted
target, and the first matrices' cases on the Cortex-M7 and Xtensa lanes
(D3663). `runtime/sparse-poisson-cg`, `-bicgstab` and `-gmres` solve the
five-point Laplacian of an 8 by 8 grid at f32 with each preconditioner
on Cortex-M0 at `size` and `speed` in 4 to 13 iterations, their images
23.8 to 26.7 KB and 14.1 to 19.8 million instructions at `size/auto`,
`none` an image limit, as every profile is on the RV32 lanes
(`SR-2390`) (D3664). `scripts/sparse_timing.py` records every case's
iterations and times on one core: on HB/orsirr_1, of order 1,030,
BiCGSTAB takes 1451 iterations and 104 ms unpreconditioned and 31 and
9.7 ms with ILU(0). Met on the way: a struct bound by naming
a routine's results is refused by `_ =` with L0334, whose note and the
discard rule say a struct binding may be discarded whole. Filed:
`SR-2503`.
Landed in batch-8 on gate 46371853999 and boards 46371866128.

### R22.20 — Float text

Status: complete
Depends on: R22.13

Shortest round-trip writing, correctly rounded fixed-precision writing
and correctly rounded parsing of `f32` and `f64` in `core/text`, `SR-97`,
with floats made `formattable`; the parser's slow path uses R22.13's
lower layer. With them `SR-285`: width, padding, alignment, radix and a
float's precision inside a template's `{}`, Rust's format specification
the reference and the spelling decided here. It uses hexadecimal float
literals as R19.10 left them (SC-29). From R20: the byte-sink shape
`formattable` writes to and the names of its failures.

Exit evidence: every `f32` round-tripped exhaustively and `f64` against
an oracle; fixed-precision output byte-equal to C's `printf` over an
oracle set; `docs/from-c.md`'s `printf` entry written with the template;
image size on Cortex-M0 measured.

Done: `core/text` writes a float as the shortest text that reads back,
spelled as a Landin float literal, `1.0`, `0.1`, `1.0e16` (D2754), by
Ryu's method written from the paper, its 668 powers of five computed from
28 bases and two-bit corrections, 620 bytes where the table would be
10.7 KB (D2755); rounded once to places after the point or after the
first digit, byte for byte C's `printf` (D2756); and reads decimal text
rounded once, by Clinger's fast path or exactly over a power of five in
`core/big/limbs` (D2757), an `f32` at its own width throughout. `f32` and
`f64` are `formattable`, and a placeholder takes Rust's format
specification, fill, alignment, `+`, `#`, `0`, a width in scalars,
precision and the kinds `x`, `X`, `o`, `b`, `e` and `E`, without named,
positional or counted arguments (D2758); a conformance reads it from the
builder through `text.placeholder`, so `formattable` and every
conformance written against it are unchanged, and the template pads
what a conformance wrote (D2759). The byte sink stays R20's builder with
`mem.out_of_memory`, and no hexadecimal float literal was needed: the
powers of ten an `f64` holds exactly are decimal literals. `scripts/float_text.py`
writes the powers and the four `float-text-*` fixtures from Python's
`repr`, its exact fractions and C's `snprintf`; with
`runtime/core-text-format-spec` they pass on every hosted target and
the firmware lanes that hold them. Every one of the 4,278,190,080 finite
`f32`s reads back from its shortest text, which is the nearest decimal of
its length or that decimal's neighbour inside the interval, and no
decimal a digit shorter reads back, checked against the exact digits,
and a million drawn `f64`s agree with Python's `repr`, `printf` and
Python's exact parse (compiler/tests/float-text/README.md). `docs/from-c.md`'s
`printf` entry is the template, and two examples print with `{:.1}`.
On Cortex-M0 at `size/auto`, over a program that appends one integer,
`append_f64` is 12.5 KiB, `append_f64_fixed` 11.8, `parse_f64` 21.7 with
soft double's arithmetic, and a float's `format` 28.4; formatting an
integer went from 2.6 KiB to 8.2 with the specification's parsing and
padding, so eight format fixtures' corpus rows record limits at
`none/off` and RV32's 32 KiB maps, with their sizes, and
`compiler/tests/float-text/README.md` holds the figures. Settled: `SR-97`, `SR-285`. The renamed
`negative/format-array-names-its-type` keeps D880's pin now that an
`f64` is formattable. Met on the way: `SR-1939`'s grammar defect again,
in `core/text/shortest.ldn`, and restated; filed: `SR-2012`, L0102's
`else begin return end` that L0329 then refuses in an `if` arm.

### R22.21 — n-body and spectral-norm ported

Status: complete
Depends on: R22.10, R22.20

The Benchmarks Game's two numeric programs, ported beside its five
already in the repository, with R22.10's `sqrt` and R22.20's nine-place
writing, from the game's single-threaded programs.

Exit evidence: both as runtime fixtures printing the game's small-input
output (n-body within its `ndiff -abserr 1e-8`, held byte for byte), the
digests pinned in `check.py`, both in `examples.md` and in
`workloads.json`'s hosted set.

Done: `runtime/benchmark-game-n-body` and `runtime/benchmark-game-spectral-norm`
are the game's single-threaded programs over `math.sqrt` and `{:.9}`,
n-body's five bodies an array of structs and spectral-norm's vectors
`core/vec` lists of `f64`. Each prints the game's official file for its
small input byte for byte, n-body's 1,000 steps with no use of the
`ndiff` tolerance, and both print the game's figures at the performance
inputs, 50,000,000 steps and order 5,500; the two digests are pinned in
`check.py`, both are in `examples.md`, and `workloads.json` times them at
1,000,000 steps and order 1,000, their size and RV64 instruction
baselines recorded from the gate's first run. At `speed` on the EPYC host
n-body 1,000,000 executes 1.53 G instructions and spectral-norm 1,000
1.44 G, against 0.60 G and 0.56 G for the same algorithms in C at gcc 16.1
`-O2` without vectorizing. Filed: `SR-2092`, `math.sqrt` a call around
D2551's assembly block, about 16% of n-body's instructions, the
measurement D2551 left its builtin open for; and `SR-2093`, x86-64
storing an `f64` through the frame and a general register, about 8%.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.22 — k-nucleotide ported

Status: complete
Depends on: R22.20

Counted with `core/map`, as the game requires the library's table: the
key type declares its own `hashable` with a cheap mixer, as the game
allows, while the map keeps D1360's keyed SipHash; percentages written to
three places by R22.20.

Exit evidence: the game's output for its 1,000 input as a runtime
fixture, pinned and published as R22.21's are; the time at 25,000,000
recorded with the map's share measured.

Done: `runtime/benchmark-game-k-nucleotide` reads FASTA's output, takes
record THREE's bases as two-bit codes and counts every run of 1, 2, 3,
4, 6, 12 and 18 of them in a `core/map` table, one a length, and prints
the game's 1,000 file byte for byte, the shares through `{:.3}`; its
input and output digests are pinned in `check.py`, it is in
`examples.md`, and `workloads.json`'s hosted set times it over the
game's file repeated 300 times, a later header left out of the sequence.
The key is a distinct word of two bits a base whose hash is its own
bits, which the map's finalizer spreads, and the map is the library's
with a constant seed (D2934). At 25,000,000 the run took 61 s on the
EPYC host, loaded by another item's job, its counts equal to Python's;
with `cmp.hash_word` as the key's hash it took 96 s. The map's share is
85 per cent: `locate`'s probing 60, the key's equality and hash, called
rather than inlined, 17, and the storage's length and view 9; the calls
are `R551-12`'s evidence entries D339 never copies, where the
measurement is added.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.23 — pidigits ported

Status: complete
Depends on: R22.13

Gibbons' spigot over R22.13's integers, with no GMP.

Exit evidence: the game's output for 30 digits as a runtime fixture,
pinned and published as R22.21's are; 10,000 digits timed.

Done: `runtime/benchmark-game-pidigits` runs the game's step-by-step
spigot over `core/big`, both extractions kept, and prints the game's
30-digit file byte for byte, its digest pinned in `check.py`; it is in
`examples.md` and in `workloads.json`'s hosted set, timed at 500 digits.
10,000 digits, the output equal to Python's, took 9.5 s on the EPYC
host, 4.5 of them the system's: a product written over an operand above
64 limbs and every division's scratch each took a block of their own,
which the hosted heap maps and unmaps. `big.multiply` by one limb now
works in place and a division takes its scratch from the remainder's
block (D2735, pinned by `runtime/big-integer-in-place` in an 8 KiB
arena), and the run takes 4.6 s, 0.02 of it the system's, against 0.49 s
for the game's C program over GMP; 56% of it is Algorithm D's
normalizing passes for a quotient of a limb or two, so `SR-1928` is
restated rather than met. Met on the way and fixed: `compiler/tests/README.md`
counted twenty-three examples where the gate runs thirty, and `measure.py
time` refused a hosted workload the base's tree has no fixture for, so the
commit adding one failed every dispatch's timing; it is now named new.
Landed on R22.33's train: gate 45932328693, boards 45927672738 and
45933311148.

### R22.24 — Tools that say what they need

Status: complete
Depends on: none

The process and measurement tools' refusals and defaults that sent their
users to the source, scheduled by the register sweep of 2026-11-25:
`SR-1756`'s `item.py push` that checks no register age and `merge-main`
that takes a continuous item to main alone; `SR-1798`'s `item.py gate
--main` listing that does not say which run is main's; `SR-1653`'s cited
decision number `spec.md` does not define and the `citations.txt` every
stream regenerates; `SR-1660`'s copied `refine` that does not find its
library in `measure.py count` and the corpora; `SR-1827`'s and
`SR-1828`'s `timing.py`, which takes one run where the gate takes three
and needs a boot check nothing names; `SR-1829`'s `add_fixture.py` and
"Adding a module", which name the corpus's formatting case and not the
library's; `SR-1738`'s library page reader, which refuses an extern
whose name stands on the next line, one line at a time; and `SR-1849`'s
promotion token, for which work that is no item cannot wait in line.
Placed here so that no phase gate waits for it; it depends on no other item.

Exit evidence: each script's or check's tests pinning its change, and the
documents that name a step saying the new one.

Done: `item.py push` refuses a tree the register's age check refuses, or
the whole `check.py` when the push changes the roadmap, before anything
is pushed, and `merge-main` exits 1 naming a row its merge aged;
`merge-main --branch` merges a named branch, a window a continuous item
also lands on, under the same declaration rules and without the token
(`SR-1756`). `item.py gate` names each run's branch and event and says
when main's own gate has not started (`SR-1798`). `check.py` refuses a
decision a compiler comment or reference cites and `spec.md` lacks, and
a local run only notes a citations file whose source line alone is
stale, which the gate and `push` still refuse (`SR-1653`, D2511).
`measure.py count` and the Cortex-M and Xtensa corpora take `--library`
and name a missing library as one; `measure.py time` takes
`--base-checkout` (`SR-1660`). `timing.py run` and `remote` take the
gate's three runs from the constant the gate reads, and refuse to time
the Pico 2's Arm port before its boot check (`SR-1827`, `SR-1828`; the
switch itself is `SR-1871`). `add_fixture.py` names `refine fmt` of a
changed library module and the library's formatting case, as core's
"Adding a module" does (`SR-1829`). The library page's reader names
every declaration it refuses at once (`SR-1738`), and `item.py queue`
puts work that is no item in line (`SR-1849`). Met on the way and fixed:
`register_next.py --delete` quoted a citation twice after a code span
that wraps a line.

### R22.25 — What Windows still lacks (retired)

Never started. Q-285's answer moved its content into R21 as R21.70, so
that R21's gate waits for it; the identity is not used again.

### R22.26 — What refine-build wanted from the library

Status: complete
Depends on: none

The hosted and allocator calls that writing refine-build, the contributed
build command, routed around, scheduled by the register sweep of
2026-11-25 against the library R20 left: `SR-1408`'s child started in a
directory, a PATH search with an executable bit and the program's own
name on every hosted system; `SR-1409`'s copy of bytes into the caller's
allocator that returns the `[]u8`; `SR-1414`'s heap and process memory
readable from a program; and `SR-1412`'s region whose single free gives
nothing back and says nothing, and `core/README.md` naming `core/zone`
(Q-274) as the allocator a nested lifetime takes.

Exit evidence: each call with a runtime fixture on every hosted target and
its fake where the concept has one, `docs/library.md` saying where a
reader looks, and refine-build's workaround for each removed or named.

Done: a child's working directory is the spawn's (D2534): `io.spawn_in`
names one, and `programs`' `spawn` entry, `posix.spawn_in` and
`system.start` take it, a relative program found from the child's
directory on every system, `chdir` in Linux's cloned child,
`posix_spawn_file_actions_addchdir_np` on Darwin and FreeBSD, and on
Windows `CreateProcessW`'s directory with a relative program joined to
it. `io.status` says `executable` and `io.find_program` finds a name on a
`PATH` value as a shell does, passing empty entries over (D2535);
`io.program_name` lends `argv[0]` on every hosted system, Windows' parsed
command line among them, and `io.memory_named` names the memory world
(D2536). `mem.allocate_copy` keeps lent bytes as a `[]mut u8` (D2532).
`heap.in_use`, `heap.peak_in_use` and `heap.peak_resident`, the last
`getrusage` or `K32GetProcessMemoryInfo` (D2533). The region's type,
`vec.release`, `core/README.md` and `docs/library.md` say that a free
into a region gives nothing back and that a nested lifetime takes a zone
(D2531). Pinned by `runtime/run-itself-in-directory` and
`runtime/heap-in-use` and `runtime/find-program-volume` on every hosted
target and `runtime/programs-by-name-memory` and
`runtime/mem-allocate-copy` on every target, the scripted programs, the
volume and the memory world their fakes. refine-build's workarounds, each named here and left to its
own repository: `env -C VIEW PROGRAM` is `io.spawn_in`; the search in
`files/files.ldn` is `io.find_program`; the name written into its
`--describe` is `io.program_name`; `strings.keep` is
`mem.allocate_copy`; the heap handed beside a region is a zone over the
region's parent; and `time -f %M` is `heap.in_use` and
`heap.peak_resident`. `SR-1408`, `SR-1409`, `SR-1412` and `SR-1414` are taken;
`SR-1881` records the misleading refusal a new Linux wrapper meets.

### R22.27 — Process tools' remaining faults

Status: complete
Depends on: none

The faults of the process tools met since R22.24, scheduled by the
register sweep of 2026-11-26. In `item.py`: `SR-1905`'s older copy whose
queue wait drops waiters that are no item; and `SR-1919`'s `start`
refusing a continuous item whose text the branch adds without naming
`--base`. In the other tools: `SR-1906`'s `register_next.py --decision` that answers
from a branch behind main's reservations; `SR-1917`'s age rule that differs
during an uncommitted merge; `SR-1859`'s full `check.py` reading untracked
notes; `SR-1871`'s `timing.py`, which leaves the Pico 2's switch to Arm and
back to its user; and `SR-1991`'s item identity that no rule retires.
Placed here so that no phase gate waits for it; it depends on no other
item.

Exit evidence: each script's or check's tests pinning its change, and the
documents that name a step saying the new one.

Done: `register_next.py --decision` reads `spec.md` at the head of every
branch of the clone, `origin/main`'s among them, and claims the numbers it
gives outside a running item's block for fourteen days, so that neither a
later call nor `item.py start`'s reservation gives them again: D2734 and
D2814 had been taken on branches main did not yet hold (`SR-1906`). The
promotion queue's file names the version of its rules, and an older
`item.py` refuses to rewrite it, naming the newer copy (`SR-1905`). `start
--adopt` starts an item from the branch head that adds its text, and the
refusal names the commit and `--base` (`SR-1919`); `start NAME --work TEXT`
gives work that is no item its own state, reservations, push, gate,
boards and promotion. `check.py` reads a resolved merge not yet committed
as the commit it will make when it ages rows (`SR-1917`), says of a refused
untracked file that a note goes under `.scratch/` (`SR-1859`), takes a
Cortex-X925 for no prototype finding, and refuses an item heading gone
from `origin/main` that is not kept marked `(retired)` with a paragraph
saying why, the form R22.25's heading now has (`SR-1991`). `resume_tests.py`
runs the suites a cut-off complete run did not pass. `check.py` and
`script_tests.py` say when the shell is another flake's, as after a merge
that changed the flake; the failure this was asked for was not
reproduced. Met on the way and fixed: `test_item.py` called
`unittest.main()` in the middle of the file, so its last 44 cases, the
train's refusals among them, had never run under `script_tests.py` or in
the gate, and one of them failed; they run, and a control holds every
module's to its end. `SR-1871` stays open with a `Kept:` line: switching
the Pico 2's cores needs the rig and the port's boot image. Q-346 and
Q-347 are answered.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.28 — What Windows still lacks after R21.70

Status: complete
Depends on: none

The Windows gaps R21.70 left or met, scheduled by the register sweep of
2026-11-26: `SR-1746`'s inlined copies, which CodeView does not describe;
`SR-1767`'s Microsoft lanes, which link with whatever Clang and Visual
Studio the runner image carries; `SR-1851`'s C symbol whose link name
begins with `.L`, which COFF's assembler takes as private; `SR-1852`'s
eight ABI fixtures whose C peers are not Windows C; and `SR-1940`'s arm64
LLDB session that did not step through `landin.stack_switch` once.
Placed here so that no phase gate waits for it; it depends on no other
item.

Exit evidence: each row's completion on both Windows architectures, in
the gate's Windows lanes.

Done: a Windows program's CodeView describes each of D339's inlined
copies as an inline site of the copied routine, holding its own
parameters, locals and blocks, so LLDB shows a stop in a copy as that
routine's frame with its locals (D2964, superseding D2290); a session of
the Windows debugger lane holds it on both architectures. A COFF object
names a `.L` link name through a substitute that `/alternatename` binds
to it (D2954), so `abi/r440-native-link-namespace` names both Windows
targets; the Darwin parity lane met that fixture's `-Wa,-L` at a link of
objects, and now gives assembler options to the peers' compiles alone.
Seven of the eight ABI fixtures whose peers were POSIX have Windows arms,
a peer starting itself again where a POSIX one forks and the two
conventions' own register and result rules (D2960-D2962);
`r440-native-renamed-main` has no Windows form while Windows has no
C-callable argument root (D2963, Q-411). The Microsoft lanes link with
llvm-mingw's pinned Clang against the MSVC toolset and Windows SDK
`environments/pins.sh` names, refusing an image that lacks them and
recording what ran (D2969). The arm64 stack-switch session was LLDB
losing a `thread step-inst` about one session in fifty, never the
switch's code: the lane recognises a lost step exactly and runs the
session again, three attempts at most (D2970). The friction items the
Windows VM's build met were already settled by R21.70; `SR-2113` records
a probe branch's delete failing at the mirror the repository then had.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.29 — Release archives that say where they run

Status: complete
Depends on: none

What a user installing a release meets, scheduled by the register sweep
of 2026-11-26, before the next release: `SR-1850`'s macOS archive, which
needs macOS 26 and says so nowhere, which Q-347's answer makes the
minimum it states;
`SR-1820`'s `install.sh`, which refuses the FreeBSD archive the release
workflow now publishes; `SR-1516`'s flake, which nothing builds on
`aarch64-linux`; and `SR-1894`'s locked Debian packages, which nothing
fetches until a candidate's gate does. Placed here so that no phase gate
waits for it; it depends on no other item.

Exit evidence: the release workflow's checks and `install.sh`'s tests
holding each change, the flake built for `aarch64-linux` in the gate,
and the scheduled package fetch's first run.

Done: the macOS archive states macOS 26 as its minimum, as Q-347's
answer chose (D2974): `install.sh` holds it as `macos_minimum`, refuses
an earlier macOS before downloading, and the release workflow requires
every executable of the archive to have that `minos`; the README and the
inventory say it. `install.sh` installs the FreeBSD x86-64 archive
(D2975), and the FreeBSD host lane's packaging runs the install check in
the guest against the archive it made, so the gate and the release
workflow install the real archive with the script. The gate's flake
matrix builds `.#refine` and the development shell on an arm64 runner
(D2976). The scheduled package fetch was not built: the Cortex-M lock has
held no Debian package since D2572, so `SR-1894` is retired by D2977 in
its place. `SR-1820` and `SR-1516` are taken; `SR-1850` keeps the
formula's `depends_on macos: :tahoe`, which is the tap's.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.30 — Text and Unicode

Status: complete
Depends on: R20

Character properties, case, normalisation and segmentation over `utf8`,
from a generated UCD table: `SR-98`'s Unicode half. Settles how a large constant table is laid
out and what it costs a firmware image. From R20: where it lives, the
sink it writes to, the end-of-iteration form segmentation uses, and
whether it iterates through `iterable`.
Exit evidence: the Unicode conformance test files pass; the generator's
check in the gate; table cost on Cortex-M0 measured.

Done: `core/unicode` (D2615) has the general category, the combining
class and six binary properties, simple and full case mapping with the
final sigma and title case (D2619), the four normalization forms with no
buffer (D2620), and grapheme, word and sentence boundaries with `for`
walks over `iter.iterable` (D2618), every text routine appending whole or
nothing to a `text.utf8_builder` (D2616). `scripts/unicode_tables.py`
writes its tables from the pinned Unicode 18.0.0 database in stages of
repeated blocks (D2614), and the fixtures' oracles: Unicode's normalization test
and its three break test files pass on every hosted target, every table
is checked against the database by a digest of every scalar, and firmware
walks every Nth scalar within the corpus's 20 seconds; the script test
holds the tables to the pin in the gate. On Cortex-M0 at `size/auto` a
program links only the tables it reaches (D2617): 5,388 bytes for
grapheme clusters, 12,420 for the general category, 19,817 for NFC and
NFD, and 36,084 for all four forms, which do not fit the 32 KiB profile.
Q-321 asks how Unicode's notice goes with a program; `SR-1938` records the
hosted backends' writable sections for immutable data, met laying out
the tables.

### R22.31 — Refusals that say what to do

Status: complete
Depends on: none

Refusals met since R20.61 that do not say what to do, or say something
misleading, scheduled by the register sweep of 2026-11-26: `SR-1693`'s
L0201 at a library module no import reaches, and `SR-1881`'s at an
undeclared `*_number` of `platform/linux`, both with [1860]'s note to
check the spelling; `SR-1896`'s L0011 at a hexadecimal float without its
point; `SR-1714`'s internal defect where a firmware assembly operand is
linked; `SR-1716`'s developer's linker script that puts a routine at
address zero without a refusal; and `SR-1214`'s misuse traps of the root,
which carry no words. Placed here so that no phase gate waits for it; it
depends on no other item.

Exit evidence: each refusal pinned by a negative fixture or a driver
case, and `docs/diagnostics.md` saying the new notes.

Done: L0201 names the import of a library module no import of the program
reaches, from a listing of the library the driver hands the stages (D2994,
`SR-1693`), and inside `platform/linux` says that an undeclared `*_number`
is `wrapped.ldn`'s and to run its generator (D2999, `SR-1881`). A float that
lacks only its point, `0x1p-20` or `1e10`, is L0321 with an exact fix
writing `.0` before the exponent (D2995, `SR-1896`). A firmware target's
assembly operand is L0002 saying how it links, no longer an internal
defect (D2996, `SR-1714`). D546's fifth clause holds the startup routines,
so a script that puts reset at address zero is L0519 (D2997, `SR-1716`).
The root's other misuses say what was misused before they trap (D2998,
`SR-1214`), and L0329's note in an `if` arm writes the leaving recovery in
parentheses, which L0102's fix left out (D3000, `SR-2012`). Pinned by
`negative/unreached-library-module-prefix-names-its-import`,
`negative/hexadecimal-float-without-point-is-fixed`,
`negative/leaving-recovery-in-an-if-arm-is-parenthesised`,
`abi/r440-native-startup-invalid`, the `trap_report` of
`abi/r440-native-startup-replaced`, the driver cases `an unwritten call
number names its generator` and `an assembly operand links`, and
`environments/cortex-m/descriptions.py`'s `reset.ld`. SR-1979, offered
beside the item, stays open: its notes need the inferred type each
inference path decides, not a note's words.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.32 — Defects the library work met

Status: complete
Depends on: none

Defects R19 to R22.30 met beside their own work, scheduled by the
register sweep of 2026-11-26: `SR-1938`'s immutable module arrays in a
hosted image's writable section; `SR-1939`'s Tree-sitter grammar, which
misreads a sum of three operands followed by a statement; `SR-1568`'s
anonymous-function paths that nothing reaches since D1654; `SR-1882`'s
cancellation test, which signals `refine` before its handlers are
installed on a loaded host; and `SR-1740`'s runtime outcome that never
ends and holds the whole test program until the job's limit. Placed
here so that no phase gate waits for it; it depends on no other item.

Exit evidence: each row's completion with the fixture, corpus test or
control it names.

Done: an immutable module value is in its target's read-only section
on every backend, `.rodata`, `__TEXT,__const` or `.rdata`, a wholly zero
one written there and no longer reserved in RAM on RV32 and Xtensa, by one
predicate the backends and the image measurement share (D3014);
`runtime/immutable-module-value-write-faults` and its zero counterpart end
by the fault on every hosted target, and a new metadata key,
`protected: yes`, says the oracle is a refused write: the lanes that name
a trap's signal expect SIGSEGV or SIGBUS for it, Windows
`STATUS_ACCESS_VIOLATION`, and the firmware corpora read it as an oracle
firmware without memory protection cannot give. A relocated immutable value on a hosted target stays writable,
`SR-2147`. The Tree-sitter grammar reads a sum of any length before a
statement: each operator level's tail is right-recursive at the level's
own precedence, where `repeat1`'s helper had none, so a `-` that could
begin the next statement no longer ended the sum; the measurement's
operator is the words `lenof` and `offsetof`, `offsetof` as well since
[1820] and the from-c fixtures have it, which the row's completion did
not name; the three library lines are written plainly again, with
`highlight/tree-sitter/test/corpus/sums.txt`. The anonymous-function node and every stage's
path for it are gone, the parser returning an error expression over the
refused span, about 400 lines. The cancellation test signals `refine`
once the kernel shows its handler installed and, for a run, once it holds
its directory, with a `-delayed` case starting it a second late. A
runtime outcome has a limit of its own, two minutes: the runner's ten
already stopped a QEMU program, but `events-network-limits` ran at six
profiles in one piece, six hung ten-minute accepts past the job's hour.
Filed from findings handed to the item or met on the way: `SR-2143` to
`SR-2146`.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.33 — Boards reused on identical images

Status: complete
Depends on: none

A promotion's boards taken from the last passed boards run when every
input of the board jobs is the same bytes, which the maintainer accepted
on 2026-11-26 from the gate-time study of that day: 31 of the 39 boards
runs from 2026-11-20 ran images byte-identical to the passed run before
them, while the rig, one leg at a time, was busy seven to eleven hours a
day and found two defects in about 270 runs, both in its own harness.
The identity is every boot, RAM and timing image and link script
`board-bundles` builds, the harness the legs run and the hardware
records the strict build reads, each path named by the item, and the
board jobs' own workflow text. `files.sha256` mixes in `bundle.json`,
`timing.json` and `commands.json`, which name the commit, so the
identity is a list of its own that leaves out what names the tree and
nothing else. A boards dispatch, or main's push, whose identity equals
that of a passed boards run under a week old takes that run's legs and
cycles, as main's push already takes a passed run of the same tree
(D1647), and the aggregate names the run it took. The weekly boards run
becomes daily on main when main moved, so a board or probe that degrades
shows within a day, until R22.37's daily complete gate takes it over. Placed here so that no phase gate
waits for it; it depends on no other item.

Exit evidence: controls that an image, harness, record or workflow change
each breaks the identity and a change that only names another commit
does not; a dispatch whose images match a passed run's taking it and one
whose images differ running the legs, both named runs; the nightly run's
first pass; process.md's "Physical boards and promotion" and AGENTS.md's
gate paragraph saying the rule.

Done: `board-bundles` writes the board identity as its annotation, digests
of the bundles' files less what names the tree or the build's clock, of the
timing bundle when the event times, of the blobs under
`environments/boards/` and `compiler/tests/board/` with the hardware
records apart, and of the board jobs' text less comments, and
`gate_inputs.py legs` takes the legs of a passed run under a week old whose
identity matches part for part, naming each part that differed (D2774); the
aggregate reads the taken run's evidence, held to its run id, and compares
its cycles. The schedule runs daily and leaves out a commit a passed
schedule run already ran (D2775). Two board-bundles artifacts of different
commits, runs 45840509189 and 45855853447, give one identity. Boards run
45893119145 ran every leg and passed; dispatch 45906315984 on the same
head took its legs and passed in 13 minutes. On the train with R22.23,
boards 45927672738 refused that run's legs, its harness alone differing,
and ran them, and 45933311148 on the next commit took 45927672738's legs,
timing images included; the train's gate is 45932328693. `item.py boards` met no
`SR-1988` of its own: the item fixes that landed first record a queued
dispatch as boards.

### R22.34 — Figures recorded from the run that measured them

Status: complete
Depends on: none

The size, instruction-count and cycles figures an emission change moves,
the gate's largest single cause of failure since the week of 2026-11-16:
48 of the 254 defects the gate-time study of 2026-11-26 classified, 18
that week and 25 in the three days after it, each a whole gate cycle
spent only to record what the failed run had measured. The maintainer
accepted the change that day. On a branch push the measurement lanes,
`measure-size`, Darwin's and FreeBSD's size steps, the Cortex-M
instruction counts and the boards' cycles comparison, report an
undeclared move in the run's summary and artifact and pass. A commit
that records exactly the figures of a passed run's artifact
(`measure.py record --from-run`, `timing.py record`) and changes nothing
else reuses that run's pass, as the cycles baselines' leaving the key
already lets (D1650); the `inputs` job holds the recorded files to the
artifact rather than trusting the declaration. A pass that reported a
move can be reused only by the commit that records it, and main's push
refuses a tree whose last pass reported a move not recorded since.
Placed here so that no phase gate waits for it; it depends on no other
item.

Exit evidence: controls that a branch push with an undeclared move passes
and names it, that main refuses one not recorded, and that a recording
commit reuses only when its figures equal the artifact's; one
emission-changing candidate landed on one gate, its recording commit
reusing it, named runs; `docs/measurement.md` and process.md saying the
steps.

Done: `measure.py compare` and `timing.py compare` take `--report`, which
the gate gives on every event but `main`'s; a figure no baseline records
goes into the summary and a `moves.json` in the figures' artifact, and
the aggregate's `gate_inputs.py moves` counts it in one `unrecorded
figures` annotation. `gate_inputs.py`'s reuse holds a recording commit to
the run's artifacts, an identical branch tree takes the moves with the
pass, main's push refuses an unrecorded tree in `inputs`, and `item.py
promote` refuses such a head (D2854). Controls: the `Figures`,
`FiguresReuse` and `Workflow` cases of `test_gate_inputs.py`, the report
cases of `test_measure.py` and `test_board_timing.py`, and
`test_item.py`'s promotion case. Candidate gate 45953203349.
Demonstration branch `r22-34-demo`, never promoted: one more search in
`binary-search` passed gate 45953227632, which reported 36 Cortex-M
instruction counts and 72 firmware sizes; the commit recording them
with `record --from-run`, a4ee5ec53, reused that pass in gate
45961142905. The first emission change to land on main this way is the
next one after this item. The train fault R22.33 met was stale
figures, not lost keys: R22.23 recorded pidigits' arm64 sizes before
R16.43's arm64 code generation, and the clean merge kept them. A train's
gate now reports those keys and passes, and the recording commit reuses
it. Q-364 answered. Rows filed: `SR-2062`, the `link.exe` exit of gate
45932328693, and SR-2063, `network-receive-timeout` on FreeBSD in gate
45953203349 attempt 1.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.35 — Checks too long for a gate, by record

Status: complete
Depends on: none

The exhaustive and other checks too long for any regular gate, which the
maintainer excluded from them in general on 2026-11-26, answering Q-307.
Such a check runs on a host and is recorded in a file beside it: the
command, the host, the date, the result and the digest of the emitted
code it checked, for R22.10's exhaustive `f32` run each checked
function's object code on each target the record claims. A script the
`scripts` job runs in seconds compiles the same code and says whether
each record is fresh or stale since a commit. A stale record fails no
push; it blocks a release, or a phase-gate claim, that cites it. The
rule is recorded as a decision in `spec.md`, and R22.10's runs are the
first record. Placed here so that no phase gate waits for it; it
depends on no other item.

Exit evidence: the script's tests, a record fresh after a change
elsewhere and stale after a change to the code it checked; R22.10's
record and its check in the `scripts` job; the release checklist in
process.md naming stale records.

Done: a check too long for any gate runs on a host and is a record under
`compiler/tests/records/` (D2874): its commands, host, date, commit and
results, and for each routine it checked the SHA-256 of its code on each
target, the assembly refine emits from the routine's section through
every section it reaches, local names renumbered and trap positions
dropped. `scripts/records.py check` emits the records' programs again
and says fresh or stale since the record's commit, naming the routines
and targets that changed, in about twenty seconds; `stamp` renews one.
The freshness check runs in the gate's `compiler-checks` job, which has a
compiler; the `scripts` job, which has none, runs
`scripts/tests/test_records.py`, the script on a stand-in refine and
every record's form. A stale record fails no push, and blocks a release,
by process.md's step 2, and a phase-gate claim, by the Gates paragraph
above, that cite it. `test_records_native.py` edits a copy of `core/math`
on refine's own output for Linux x86-64 and arm64: `sin_f32` stays fresh
when `tan_f32` changes, a routine is added and every line moves, and goes
stale when its kernel's coefficient changes; the record also stayed fresh
over the merge of main's float text and diagnostics changes. R22.10's runs
had covered several candidates and stream branches with an x86-64
allocator fix landing among them, and recorded no code, so its commands
were run again on this tree for the first record,
`math-f32-exhaustive.json`: all 30 one-argument `f32` routines within
their bounds, `log_gamma` on its parts above -2, the 2^32 results the
same bits on Linux x86-64, arm64 and RV64, and the same bits R22.10's
runs hashed. Filed: `SR-2072`, a detached run stopped when the host ended
the agents' sessions. Activations read and not met: `SR-1118`, `SR-1859`,
`SR-1917`, `SR-1919`, `SR-1991`, which match a changed file's path alone.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.36 — Failure causes recorded, and the selection in shadow

Status: complete
Depends on: none

Why a gate job failed is recorded nowhere: the gate-time study of
2026-11-26 rebuilt it from 1,024 job logs. The gate records it itself:
for each failed job, whether a re-run of the same tree passed it and
whether the branch's next push changed the tree, the rule that agreed
with the study's readers on 90% of the jobs it called defects and found
97% of theirs, refined by recorded outside signatures, a mirror's 403 or
a probe's DMI timeout among them. From that history a script keeps the
lane table the selection reads, a file in the tree, so the same tree
always selects the same lanes; each lane declares its inputs there, and
a control keeps every gate job in it. A branch job whose failure matches
an outside signature is re-run once, automatically, and the summary
names the re-run; main's gate is still investigated, never rerun
blindly.

The `inputs` job then computes the selected gate and writes into the
summary what it would have skipped, skipping nothing: it keeps each lane
whose declared inputs the change reaches; each lane that runs emitted
code whose target's emission digest, from the determinism manifests,
its harness or its expectations differ from those of a passed run; each
lane that in the last eight weeks was the only lane to show a defect, is
under four weeks old, costs under five job-minutes or checks the
evidence itself, the build comparisons; and every other lane on one
selected gate in four, drawn from the tree's hash. The maintainer
accepted those values on 2026-11-26, and that shadow mode comes first.
It runs for 20 complete gates, the length the maintainer set
answering Q-364. Placed here so that no phase gate
waits for it; it depends on no other item.

Exit evidence: a cause recorded for every failed job of the shadow
period, with the outside signatures that re-ran; the lane table and its
control; every gate's summary naming the lanes it would have skipped;
and the measured miss rate, the defects that only skipped lanes showed,
set against the study's replay of November, 1.7 a week.

Done: `scripts/gate_history.py`, the lane table `.github/gate-lanes.json`
with its control, the causes of the 1,025 failed jobs from 2026-09-21 in
`.github/gate-causes.jsonl`, the `inputs` job's selection and the
aggregate's record of it and of the outside signatures, and
`gate-rerun.yml` (D2794-D2798). Against the study's readers the rule with
its signatures agreed on 96.5% of its defects and found 97.3% of theirs,
on the logs the signatures came from. It landed with R22.15 as one train
on gate run 45920421418, passed on its second attempt after two known
flakes (`SR-1882`, `SR-1940`), and boards run 45920432106. The shadow
period, read with `gate_history.py shadow` from a cache fetched on
2026-12-02 (newest run 46946674458), ran 83 complete gates from
45893601406 to 46926133985: 45 passed, 24 failed, 14 cancelled after their
software lanes ran, and 4 with no base after the history was rewritten on
2026-11-29. Every one of them recorded its selection; 13 earlier complete
gates, from branches cut before R22.36 landed, recorded none. Their 156
failed jobs have causes: 141 the change's, 14 outside (9 passed on a
re-run, 3 on the same tree, 2 by signature), 1 unresolved; `SR-2033` moves
7 of the 141 to pending. No gate missed a defect, 0 a week against the
study's 1.7, whichever of the four classes are counted, but the selection
skipped lanes on 3 gates only (45955221957, 45982797898, 46461288835) and
would have saved 921 of the 115,446 job-minutes the 83 ran: under four
weeks old, under five job-minutes, alone showing a defect and a batch's
change reaching the inputs kept nearly every lane, and with every lane
aged the replay saves 3.4%. Answering `Q-370`, the maintainer had R22.37
rewritten to decide whether a selected gate pays before applying one. Filed: `SR-2033`, a deleted branch's runs pooled as
one branch by `causes`.

Landed in batch-17, with the register sweep of 2026-12-03 and R24's plan,
on gate 47065616509 and boards 47065627205, whose legs were batch-16's
passed run 47035286937 on the same board identity; its one push followed
the sweep's fix efc6f0692, which `test_gate_inputs` asked for.

### R22.37 — Whether a selected gate pays, and what it selects

Status: complete
Depends on: R22.36
Promotion: maintainer

R22.36's shadow period measured the selection at the values the
maintainer accepted on 2026-11-26: over 83 complete gates it missed no
defect, but it skipped lanes on 3 and would have saved 921 of 115,446
job-minutes, 3.4% with every lane past four weeks old. A batch's change,
the union of its members', reaches nearly every lane's inputs, and the
standing rules keep most of the rest. Answering `Q-370` on 2026-12-03,
the maintainer had this item rewritten rather than applying the
selection as it stood: it decides whether a selected gate is worth its
machinery, and what would make it select more.

First the causes it reads are made right: `SR-2033`'s runs keep their
branch after the branch is deleted, and `table --write` runs on a cache
fetched after that. Then `select` is replayed on the shadow period's
complete gates and every complete gate since, for each variant: lanes'
inputs narrower than `@test-program`, `@build` and `@library`, the sets
most changes reach; the age, alone and cost rules at other values;
`SR-2032`'s emission keys, from a manifest of the corpora the lanes run
with those lanes declaring their targets; and a selection per batch
member rather than per batch. For each it gives the job-minutes saved
and the defects only skipped lanes showed. The variants, with a
recommendation, go to the maintainer as a question, and the item then
does one of two things.

If a variant is accepted, it runs in shadow for 20 new complete gates,
as `Q-364` and `Q-514` set for the first rule, and is applied once the
maintainer has seen its miss rate. A batch's gate then runs the
selection unless it asks for the complete gate. The complete gate,
every lane and the boards with no reuse, runs at every phase's gate
claim, and on main once a day when no phase gate ran that day and main
moved (`Q-363`); a phase gate is claimed on a commit a complete gate
passed. A scheduled complete gate that fails holds only the landings
whose changes reach the failing lanes; those lanes alone are dispatched
on each tree landed since the last complete pass to name the commit,
and its item fixes forward at the head of the line. Mechanics'
completion rule becomes the selected gate on the landed tree and the
first complete gate that covers it; R16's and R22's standing baselines
hold on every push that changes the emitted code and on every complete
gate. Since a push's gate changes, `SR-2236` and `SR-2361` are taken
too: a new measured workload's figures are recorded from the run the
batch promotes on, or `docs/measurement.md` states the cost and its
route, and the comparison and the record step name each moved key's
direction, percent and the member whose change moved it.

If none is, the selection is retired: the `inputs` job's selection, the
aggregate's record of it and the lane fields only it reads go, with
`shadow` and `select`; the causes, the outside signatures,
`gate-rerun.yml` and the lane table R22.48 reads stay, and every batch
keeps running the complete gate. `SR-2236`'s and `SR-2361`'s activations
are restated without a selected gate.
Placed here so that no phase gate waits for it; it depends on R22.36
alone.

Exit evidence: `SR-2033` and `SR-2032` settled; the replay of every
variant, its saving and misses, in `roadmap/inputs/`; the maintainer's
answer. Applied: the variant's shadow period and miss rate;
`SR-2236`'s and `SR-2361`'s completions; controls that a selected pass
is enough for a batch and for main's push, and that a phase-gate claim
refuses a commit no complete gate covered; the first scheduled complete
gate; a week of landings on the selected gate with the complete gates
that covered them named. Retired: `gate_history.py`'s tests without the
selection and a gate run without its step. Either way, AGENTS.md's "The
mechanical gate", process.md's gate reference and the landin-change
skill say the rule.

Done: `SR-2033` fixed, `gate_history.py fetch` taking REST's
`head_branch` for every run whose branch was deleted, 197 of 1,519, and
`causes` calling an unknown branch's run pending; the table and
`.github/gate-causes.jsonl` written from that cache. The replay of every
variant on the 86 complete gates since 2026-11-26 is
`roadmap/inputs/selected-gate-replay-2026-12-03.md`: 0.7% of 108,380
job-minutes at the accepted values, at most 6.9% with narrower inputs,
`gate.yml` by job, emission keys and no standing rule, no miss; nothing
more per batch member, since any member that changes the compiler, the
library or the corpus reaches 90% to 100% of the lanes; the emission alone
deciding saved 21% and missed 3 gates' defects. R22.47's push without the
arm64 and Darwin manifests takes 20% of those minutes and moves the
shares by a tenth of a point. `SR-2032` settled by the corpora's emission,
built at eight gates on `main`'s history, moving every target in every
batch with code, so emission keys are not worth their manifest. Answering
`Q-719` on 2026-12-03 the maintainer retired the selection (D4258): the
`inputs` job's step, the aggregate's record and emission settling,
`select`, `shadow` and the lane fields and rules only they read are gone;
the causes, the outside signatures, `gate-rerun.yml` and each lane's jobs,
needs and inputs stay, and every batch runs the complete gate. R22.48
inherits the narrower inputs. `SR-2236` and `SR-2361` are open again with
their activations restated. Fixed on the way, `SR-2204`'s third part:
`gate_history.py fetch --help` ran a fetch; every command now answers
`--help` and runs nothing.

Gated alone, as a change to `.github/`, after R22.47 landed: gate run
47145216875 passed on 102 jobs, its `inputs` job with no selection step
and its aggregate recording only the outside signatures, and boards run
47145237409 passed on the same head ff5a5f731. After batch 18 landed it merged
`main` b76eff45d and passed again: gate run 47223030525 on 102 jobs and
boards run 47223041508, both on 615e34e2b.

### R22.38 — Releases on a gate that runs anyway

Status: complete
Depends on: R22.37

A release runs no complete gate of its own: the maintainer asked on
2026-11-26 that releases be planned to reuse or share an existing gate.
Today the recipe's declaration commit is a candidate like any other, its
own gate, boards and promotion, and the flake-hash commit after the tag
is gated and promoted again, two complete gates for one release. The
recipe in process.md's "Releasing a version" changes so that the
declaration lands on, or provably beside, a tree a complete gate passes
anyway: made before a phase-gate claim, so that the claim's complete
gate is also the release's, or onto a batch's, since every batch runs the
complete gate (D4258). It can
then reuse that pass only if it changes nothing a lane reads, which it
does not today: besides the explanatory README, `handoff.md`,
`docs/capabilities.md` and the site's `VERSION_LINE`, it edits the
version line of `tour.md` and each prototype's "Current with" line, so
the item either leaves those lines out of the key or moves the version
out of them, and `release.py gated` accepts a tag on the declaration
when the pass it reused was complete. The flake-hash commit changes only
`releaseVersion` and `releaseHashes`, which no lane but the flake jobs
reads: it reuses the pass and runs those jobs alone. The version, the
declaration and the tag stay the maintainer's; the item changes the
recipe and releases nothing. Placed here so that no phase gate waits for
it; it depends on R22.37 alone.

Exit evidence: controls that a declaration commit reuses a complete pass
and a change to anything a lane reads does not, that `release.py gated`
takes a declaration on a reused complete pass, and that a flake-hash
commit reuses and runs the flake jobs; a rehearsal of the release
workflow on such a tree; process.md's recipe saying the steps.

Done: the version left the tour and the prototypes (D4338): the tour
points to the handoff's versions and the README's status line, each
prototype says `Current with the specification.`, and `check.py` refuses
a version written back into either line, so a declaration edits only
files the key leaves out and says `Gate: explanatory`. The recipe's step 2
lands it on a batch's passed tree, a window's branch before its claim, or
`main` within a week of a passed promotion (D4339). A flake-hash commit
declared `Gate: release hashes`, its tree differing from a complete pass's
only in `flake.nix`'s `releaseVersion` and `releaseHashes` and where an
explanatory edit may, reuses the pass with `release-hashes=true`; the flake
jobs run on it alone, the aggregate holds them to success, and `main`'s
push takes that pass's boards. Every reuse writes a `reused pass` notice,
and `release.py gated` follows it, refusing a reused pass whose run did not
run and pass every job `gate.yml` names for reuse, where before it took any
passed `main` run without asking what was behind it. A rehearsal reports
`gated`'s answer. Controls: `test_gate_inputs.py`'s `ReleaseKey`,
`ReleaseDecide` and `ReleaseVerdict` and the flake job's condition in
`Physical`; `test_release.py`'s `Gated` and the rehearsal step;
`test_check_inventories.py`'s written-back version.

Gated alone, as a change to `.github/`: gate run 47325915534 passed on 102
jobs at 84d539d97 in its second attempt, which re-ran only `cortex-m-rv32`
after its first met `SR-2233`'s disassembly time limit, and boards run
47325935682 passed on the same head.

### R22.39 — Tools that share a host's memory

Status: complete
Depends on: none

A host shared by many agents ran out of memory when each of them built
and ran complete suites at once, and the kill took the agents' service
with every run under it. Three tool changes, which the maintainer
accepted, make the tools hold the rules the agents were asked to keep.
First, local selection follows the gate's: `dev-test.sh` takes a base,
reads the change from it, and prints or runs the exact suites, cases
and fixtures that stand for the lanes the change reaches, from the same
table the `inputs` job reads, `.github/gate-lanes.json`, each lane there
naming its local selectors; a change that reaches no local selector
says so. The complete local suite stops being a step before a push.
Second, a host-wide limit on heavy jobs: `dev-build.sh`, `dev-test.sh`,
`run_logged.py` and the manifest and measurement scripts each take one
of a small number of slots, held in a lock directory outside any
worktree, so that every worktree and clone of the host counts against
the same number; a job without a slot waits and says which jobs hold
the slots, and the number is a host setting with a default. Third, a
detached run starts in a systemd scope or transient unit of its own with
a memory cap where the user's systemd is there, and as today where it is
not, so it outlives a restart of the service that launched it and an
overrun kills that run alone. Placed here so that no phase gate waits
for it; it depends on no other item.

Exit evidence: a script test that a diff's printed selectors are those
the gate's table gives for the lanes it reaches, one per kind of lane;
a control that every lane with local work names its selectors; a test
that a second heavy job on a host with its slots taken waits, names the
holders, and starts when one is freed, across two worktrees; a run
detached on a host with user systemd that outlives a restart of its
launching service, and one over its cap killed while a run beside it
continues, named runs; `docs/process.md`'s local feedback recipe and
AGENTS.md saying what the tools do.

Done: `./scripts/dev-test.sh --base=REV` prints, and with `--run` runs,
the checks each lane of `.github/gate-lanes.json` the change reaches
names in its new `local` entry, one `dev-test.sh` and one
`script_tests.py` invocation and the other commands, lanes with no local
work with their reasons, and that a change reaches no local selector
when it does; `check.py` holds every lane to an entry (D3135). Builds
and test runs, `run_logged.py` runs, the manifests and the measurements
take one of the host's heavy-job slots, `~/.local/state/landin/heavy-jobs`,
two unless `host_slots.py --set` says otherwise, and a waiting job names
each holder's pid, worktree and command; watches pass `--light` (D3136).
A detached run starts in a systemd user scope with a memory cap, here
21 GiB (D3137). Evidence: `scripts/tests/test_host_slots.py` and
`test_local_selection.py`; and the item's named runs on the shared
host, `evidence-survivor`, a detached run that outlived the stop of its
launching user service, while `evidence-unscoped` beside it died with
it, and `evidence-hog`, killed past a 200 MiB cap (`oom_kills` 1) while
`evidence-beside` passed. Found and fixed: `SR-2072`,
a detached run ended with the agents' service.
Landed in batch-2b, with R22.46, on gate 46095134976 and boards
46095150639.

### R22.40 — Character encodings

Status: complete
Depends on: R22.30, R21.10

Conversions between `utf8`, `utf16` and the legacy encodings from
generated WHATWG tables, whole scalars or nothing into a caller's buffer.
Implements `utf16` as R21.10 decided it. From R20: the failure names and
the buffer conventions.
Exit evidence: the WHATWG test data pass on every target the namespace
admits.

Done: `core/encoding` converts between `utf8` and the 40 encodings the
Encoding Standard names, by its algorithms, each a `scheme` value whose
steps are function values, so an image links only the tables of the
encodings it names; the Chinese, Japanese and Korean ones are the
submodules `chinese`, `japanese` and `korean` (D3236). Per Q-482's
answer the mappings are ICU's tables and Unicode's ISO 8859-16, not the
standard's indexes: Big5, EUC-KR, EUC-JP's JIS X 0212, KOI8-U,
windows-874, windows-1253, windows-1255, windows-1256 and windows-1257
map some sequences otherwise, each listed in
`scripts/encoding_differences.json` and expected by the fixtures, and
labels are left out, as Q-483's answer keeps them (D3241). `scripts/encoding_tables.py`
lays the tables out as byte literals of 16-bit entries, an encoder
searching pointers ordered through the decoder's table (D3237). A
decoder or encoder is a value each piece of input continues, every call
whole or not at all, replacing or refusing malformed bytes and
referencing or refusing unmappable scalars (D3238); UTF-8's and UTF-16's
decoders drop one byte order mark and UTF-16 has encoders (D3239). The
language gains `utf16(units)`, `[]u16(text)` and
`compiler.utf16_unvalidated` (D3235), over which the module converts
`utf16` to and from `utf8` (D3240). The `encoding-*` fixtures decode every
two-byte input, gb18030's every four-byte sequence and EUC-JP's every
three-byte one, and encode every scalar, against
`scripts/encoding_oracle.py`, which runs the standard's algorithms over
its indexes with the differences and passes the web-platform-tests'
ISO-2022-JP and gb18030 decoder cases, which the fixtures run too. They
pass on every hosted target; firmware runs UTF-8, UTF-16 and the
single-byte encodings with strides on Cortex-M0, RV32 and Xtensa, the
`library-shared-encoding` probe being 9,076 bytes at `size/auto`, while
the Chinese, Japanese and Korean images, too large for 32 KiB, run whole
on the M7 lane and on Xtensa's emulator memory, as the corpus records.
`SR-2258` and `SR-2259` record two refusals met writing the module and
`SR-2260` a run that waited for a slot to find it could not start.
Landed in batch-5 on gate 46204219065 and boards 46204223768. Merged
with R22.50 by its own merge of the batch; the batch's checks then found
`positive/from-c`'s recorded lowering and the parser and hosted debugger
workloads' closures taking `core/encoding` and
`hosted/system/preferred`, and a library-page link to a heading that
renders under another anchor, both fixed.

### R22.41 — Bits and byte order

Status: complete
Depends on: R20

Counting and moving bits, and integers read and written in a stated byte
order, for a program that reads a file format or a wire protocol. First
the bit operations of Go's `math/bits` and Rust's integer methods: ones
counted, leading and trailing zeros, the length in bits, rotation, bytes
and bits reversed, a product's high word and a sum's carry, at each
unsigned width. They are written once from shifts and replace the private
copies in `core/big` and `core/random`. Selecting `popcnt`, `lzcnt` or
`rbit` for them is R16's lane. Then a reader and a writer over a caller's
byte slice: `u16` to `u64` and the signed widths in little or big order,
and LEB128 varints. A read with too few bytes fails rather than traps, as
reads do with Go's `encoding/binary` and Rust's `byteorder` and
`bytes::Buf`. Last, union, intersection, difference and an emptiness test
over a set, [0730]'s packed struct of `bool`, which already names its
bits, so that flags outside a register need no masks, as with Rust's
`bitflags`. Whether those set operations need a language rule or are
library functions is this item's first question. From R20: placement and
the failure names.

Leaves out: a shared, counted byte buffer, which manual memory has no use
for; growth stays `text.builder`'s and `mem.storage(u8)`'s.

Exit evidence: each bit operation checked exhaustively at `u8` and `u16`
and against an oracle at `u32` and `u64` on every target; every width
round-tripped in both orders, short input and malformed or overlong
varints refused; `core/big` and `core/random` on the library's operations
with their fixtures unchanged; an example program in `examples.md` that
reads a binary format; image size on Cortex-M0 measured.

Done: `core/bits` counts and moves bits generically over `bits.unsigned`,
`u8` to `u64`, written once from shifts with `u64` on two halves (D3034);
reads and writes every width in either order and LEB128 over the caller's
bytes and an offset passed `inout`, so a taken view outlives later reads,
failing `mem.out_of_bounds` and `mem.out_of_memory` without moving
(D3035), padding accepted to ten bytes and anything longer
`bits.invalid_varint` (D3036); and combines sets as library routines over
the entry-less concept `bits.flags`, the item's first question answered
without a language rule (D3037). `core/big`, `core/text` and
`core/random` use it, `limbs.leading_zeros` and `limbs.trailing_zeros`
leaving the unreleased limb layer, their fixtures' results unchanged
(D3038). `runtime/bits-every-u8` checks every input and pair, and
`runtime/bits-every-u16` and its two `-pairs` halves every input against
byte tables, with three rotation counts and three second operands each,
which fits the firmware emulators' twenty seconds where every count and
pair did not; `runtime/bits-oracle` checks 2048 drawn cases a width at
`u32` and `u64` against Python (`scripts/bits_oracle.py`). On Cortex-M0
at `size/auto` the probe is 7,700 bytes of flash, the oracle 9,160, the
byte-order fixture 11,072 and the varints, split from it to fit RV32's
32 KiB unoptimized, 8,432. `examples.md` lists a WebAssembly module's
sections. Found and fixed: a reader holding its slice locked itself for
as long as a view `take` lent was used (L0315), which shaped D3035; and
a parameter spelled as the module type it hides, `order: order`, was
refused as naming no type, now as hiding it (D3039).
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.42 — Random draws programs use

Status: complete
Depends on: R20
Done: `core/random` draws floats in [0, 1) from the generator's upper 53
or 24 bits, integers between two included ends of any `u64` or `i64`
range, a pick, a sample without replacement by Knuth's selection
sampling, a place by `u64` weights and bytes (D3054); the standard normal
by Marsaglia's polar method and the rate-1 exponential by inversion, over
`core/math` (D3056); and `jump`, the reference implementation's (D3057).
The generator is unchanged. `compiler/tests/random/oracle.c` holds the
authors' `next` and `jump` unchanged with C ports of the draws, and
`runtime/random-draws` and `runtime/random-normal-draws` give its values
on every target, the normal and exponential draws within two units in
the last place of the C library's `log` and a digest of a thousand of
them the same bits everywhere. `runtime/random-distributions` and
`runtime/random-float-distributions` test each draw by chi-squared at
p = 0.001 and by its moments over pinned samples, and every range at
ends within four of zero and of the integer types' ends (D3055). The
dice example draws through `between_i64`, `weighted`, `shuffle` and
`pick`. On Cortex-M0 at size/auto the integer draws are a 12.8 KB image
and the normal ones, with `log` and `sqrt`, 17.6 KB; the four fixtures
fit the 32 KiB profile at every profile, the float tests at 16,000 draws
so that none/off ends within the lane's limit; on the two RV32 lanes,
without a float unit, the two that call `log` record capacity limits at
none/off, and the float tests on the ESP32-C3 at size too (D698). `core/README.md`'s 8.8 KB
for `runtime/random-sequence` was stale; it is 6.6 KB. `SR-2163`
records `refine run`'s refusal of a program argument given without `--`,
and `SR-2164` `item.py gate --watch` declining to follow a run again
after its watch reached its limit.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.43 — Sockets by name, with their options

Status: complete
Depends on: R20, R21.70

What `core/net` lacks beside Rust's `socket2` and `mio` and Go's `net`.
`hosted/events` already does `mio`'s work, switching fibres over epoll,
kqueue and Windows' own wait, and each addition here waits through it as
the existing calls do. First a resolver, `SR-99`'s, retired while no
consumer asked for it. It uses the system's resolver where that is the
authority: the C library on Darwin, FreeBSD and Linux under
`--link=libc`, and Windows' own. A static Linux program gets its own,
reading `/etc/hosts` and `/etc/resolv.conf` and speaking DNS over UDP
with TCP after a truncated answer. Beside the resolver comes a connection
to a host and port that tries each address the name gives in turn, as
Go's `Dial` does. Then the socket options `socket2` sets: reuse of an
address and a port, keepalive and its interval, buffer sizes, broadcast,
multicast membership and hops, IPv6 only, the unicast hop limit and
linger. Last, Unix-domain stream and datagram sockets in the `network`
concept where the system has them, which today only `platform/posix`
gives. The fake network gains each. From R20: placement, and which
options are a provider's entries.

Leaves out: TLS and HTTP, which are the successor families'; raw sockets.

Exit evidence: each option set and read back on every hosted target; the
resolver against an unknown name, a name only `/etc/hosts` knows and a
server that does not answer, both the system's and the static Linux one;
a multicast exchange and a Unix-domain exchange on one host; the fake
network's tests for each; an example program in `examples.md` that
connects by name; `docs/library.md`'s table of routes without the
resolver's row, and its dates row pointing at no missing record, `SR-2112`.

Done: `net.network` gains the options as entries by the kind of value an
option holds, `set_flag`, `set_number`, `set_span`, `set_linger` and
their readers, with group membership and the interface a group's
datagram leaves by, which the exchange on one host needs to keep to the
loopback; an option a system lacks is `unsupported`, as SO_REUSEPORT on
Windows (D3074). `resolve` is the system resolver's where one is the
authority, the C library's or Windows', and a static Linux program reads
/etc/hosts and asks the servers /etc/resolv.conf names through
`core/net`'s `hosts_lookup`, `name_service_of` and `ask`, over UDP and
then TCP after a truncated answer, so an event provider's fibre waits for
them (D3075); `connect_by_name` tries each address in turn (D3076). The
five Unix-domain entries take a path, Windows making streams alone
(D3077), and the fake keeps options, names given by `with_names`, paths
and one group a socket (D3078). `runtime/network-options`,
`network-local-stream`, `network-local-datagram`, `network-multicast`,
`network-resolver` and, under `--link=libc`, `network-resolver-libc` run
on the hosted targets, `network-fake-names` asks a name-server fibre that
answers, denies a name and cuts an answer short, and the examples page
connects by name. The resolver's system side is shown against `localhost`
and a `.invalid` name; a server that never answers is shown through
`ask`, since no system resolver can be pointed at one. The library page's
routes table lost the resolver's row and its dates row points at the next
roadmap's library, taking `SR-2112`. `failure.words` words the two new
atoms. Met on the way: a binding named `any` is refused without saying
it is a keyword, `SR-2173`; a type parameter passed to a generic call is
refused with a count that reads as wrong, `SR-2174`; and a `refine`
built in one checkout checks another worktree's program against its own
library unless given `--library=.`, `SR-2175`. Met and fixed: in a
routine with two or more results, an element stored below a struct
result, `through.a[i] = v`, was lowered to a slot of its own and never
reached the caller, which made Windows' multicast interface read back as
none; the lowering now stores it through the result as it loads it,
`runtime/multi-result-field-element-store` pinning each shape; and
`scripts/static_check.py` compiles a `--link=libc` fixture whose program
another fixture holds from its directory, as the harness does.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.44 — Command-line arguments parsed

Status: complete
Depends on: R20

A parser over the program's arguments, `io.argument`'s OS strings, with
what Rust's `clap`, Go's `flag` and Swift's `swift-argument-parser` give:
short and long options, `--name=value` and `--name value`, clustered short
flags, `--` to end the options, a repeated or counted flag, values typed
through `core/text`'s parses with a path kept as an OS string unconverted,
required and default values, positionals with one trailing list, and
subcommands. It writes the usage and `--help` text and refuses an argument
by naming it and what was expected. With no compile-time execution (RP3),
the program declares its options as a table of values, not by derivation;
nothing allocates but from an allocator the caller passes, and it parses
any list of byte slices, so a test or a firmware command line uses it
too. From R20: placement, and the failure names.

Leaves out: values from environment variables or configuration files,
and shell completions.

Exit evidence: a fixture for each form and each refusal; the help text
pinned byte for byte; the example programs that read their arguments by
hand moved to it; image size on Cortex-M0 measured.
Done: `core/args` (D3094) reads a command line against a table the
program makes as values: flags, counted flags, options and positional
arguments changed by `required`, `optional`, `repeated`, `typed` and
`with_default`, and commands that nest, parsed from any `[][]u8` or the
process's arguments into a record the caller makes, allocating only
from the caller's allocator. An option's value is the next word even
one that begins with `-`, `-h` and `--help` fail `parse` with
`help_asked`, and a command's options come before the word that chooses
the next (D3095). Each refusal is an atom of the module's own;
`explain` names the argument and what was expected, `args.reply`
answers as a hosted program does, exiting 2, and a table `parse` cannot
follow says what is wrong with it. `runtime/args-forms` reads each form,
`runtime/args-refusals` makes each refusal, `runtime/args-help` pins the
help byte for byte and `runtime/args-commands` reads commands from the
process's arguments. A value type is a reader, so an image links only
the readers its table names (D3096). On Cortex-M0 at `size/auto` a
counted flag, an option and a positional argument parse in a 21,840-byte
image, `explain` and the usage line take it to 36,360, past the profile,
and at `none/off` the parser is 35,708 bytes, so `core/args` is outsized
as `core/regex` is (D3097). The examples page's line count, sum, dice,
plugin loader, directory listing and tree copy read their arguments
through it, and the Benchmarks Game programs keep reading their number as
the programs they are measured against do (D3098). A table cannot say
that two arguments come together, which the tree copy checks by hand,
`SR-2183`. Gate run 45993916766 and boards run 45993929218 passed on f4d94936a.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.45 — Text's everyday calls

Status: complete
Depends on: R20, R22.30

What `core/text` lacks beside Go's `strings` and `strconv`, Rust's `str`
and Zig's `std.mem`, on Unicode text first. Over `utf8`, by scalars and
never inside one: a test whether text starts or ends with another, the
last place it occurs, how many times it occurs without overlap, as Go's
`Count` counts, trimming White_Space or a given scalar from either end,
walks over the parts between a scalar or a text, over the fields between
runs of White_Space and over lines, joining parts with a separator,
replacing each occurrence, and repeating text. White_Space is Unicode's
property, 25 scalars written in `core/text` and held to the database by
R22.30's generator check, so these calls carry no table. Byte forms of
the searches beside them over `[]u8`, as Rust's `memchr` gives, since
`find` takes only `utf8`.

Case is `core/unicode`'s, which already has the simple and full mappings
and folding. This item adds comparing two texts without case, equality, a
prefix and a suffix, by full case folding scalar by scalar with no
buffer, so "Straße" equals "STRASSE", and the canonical caseless match,
with normalization, beside it; case conversion stays `append_upper` and
`append_lower`. The calls are locale-free, and the default folding is
wrong for Turkish, Azerbaijani and Lithuanian; R22.50 tailors it (Q-410). Where a 32 KiB image
cannot carry the case tables, an ASCII variant beside each, named as
one, folds only A to Z. Which caseless searches beyond the prefix and
suffix are worth their cost, given `core/regex`'s case-insensitive
patterns, is this item's to decide.

Parsing in any radix from 2 to 36 with an optional `0x`, `0o` or `0b`
prefix, and parsing `true` and `false`; a quoted form that writes text
with its escapes as a Landin literal spells them, as Go's
`strconv.Quote` and Rust's `{:?}` do; and `append_i8`, `append_i16` and
their unsigned partners, which parsing has. A walk uses the
end-of-iteration form R22.30 settled, and each call that writes text
appends whole or nothing to a builder. From R20: placement and the
failure names.

Leaves out: collation and splitting by other properties, which a program
does with `core/unicode` and `core/regex`; a replacement that allocates a
new string, since the builder is the caller's.

Exit evidence: a fixture for each call, its edges included (empty text,
an empty separator, a match at either end, overlapping occurrences,
scalars of every width); caseless equality against the Unicode
database's case folding over every scalar, and the canonical match against
the normalization test's pairs; the radix parses against an oracle at
every width, prefix and radix; the quoted form read back as a literal by
`refine`; the example programs that write these by hand moved to them;
image size on Cortex-M0 measured for the Unicode and the ASCII forms.

Done: `core/text` has `starts_with`, `ends_with`, `find_last`,
`occurrences` and the byte searches over `[]u8` (D3114); trimming
White_Space, 25 scalars the Unicode generator holds to the database, or
a named scalar (D3115); `split`, `split_scalar`, `fields` and `lines`
walks whose items are a `text.span` (D3116); `append_joined`,
`append_replaced`, `append_repeated`, the narrow integer appends
(D3117) and `append_quoted`, whose output reads back as its text
(D3118); and the radix and `bool` parses (D3119). `core/unicode`
compares without case by full folding with no buffer, equality, a prefix
and a suffix, beside the canonical caseless match, and `core/text` has the
ASCII forms (D3120); no caseless search was worth its cost beside
`core/regex`'s `(?i)`. The oracles: every scalar's caseless comparisons
against the database's folding, the canonical match among every
NormalizationTest line's forms, the radix parses against Python's `int`
at every width, prefix and radix, and the quoted form pasted back as a
literal. `example-text-as-read` calls the canonical match where it
folded and normalized by hand. On Cortex-M0 at `size/auto` equality, a
prefix and a suffix without case take 5,662 bytes of tables and the
canonical match 19,570, and the ASCII forms 724 bytes of code. Fixed on the
way: `docs/library.md` named the scalar walk's `done` and `width`, renamed
by D2030 and D2031, and a narrow integer had no append. `SR-1939`'s and
`SR-2012`'s refusals were met again and recorded in their rows.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.46 — The complete gate belongs to a batch

Status: complete
Depends on: none
Promotion: maintainer

An item's promotion still asks its own complete gate and boards, and
with as many items as agents that queued about fifty complete gates in a
day against the account's limit of 60 jobs at once; the maintainer's
answer was that the complete gate belongs to a batch, a phase gate or
the day, not to an item. An item is checked locally with the exact
selectors for what it touches and committed complete on its branch, its
closing commit included, and does not push or gate alone. A batch,
which `item.py batch` forms, lists, adds a branch to and drops one from,
names its integrator and its target, `main` or a phase's window branch,
and merges its members' branches after the target, in order, as a train
does but with no member gated first; the train's rule that each
member's head have a passed push gate goes. One complete gate and one
boards run on the batch's merged tree, and the target's own gate on it,
are the exit evidence of every item in it, which Mechanics' completion
rule and the `Done:` paragraphs name. A failure is routed to the member
whose change reaches the failing lane's inputs, the one that joined last
when none does, and fixed by its agent on the batch's branch; a member
that cannot be fixed there is dropped and its branch left as it was. A
change to the toolchain (`environments/pins.sh`, `flake.nix`,
`flake.lock`), to CI (`.github/`) or to the rig (`environments/boards/`
and the board harness) still gates alone, as a batch of one, and a
batch with a `Promotion: maintainer` member is promoted by the
maintainer. AGENTS.md's "The mechanical gate", process.md's gate
reference with its promotion queue and train, Mechanics' Authority and
Gates paragraphs, the landin-change skill and the brief `item.py start`
writes say the same thing, and the host's interim rule that asks it by
hand is retired. Until R22.37 applies the selection a batch's gate is
the complete gate; R22.37 changes which gate a batch runs, not that a
batch runs it, so this item waits for neither R22.36's shadow period
nor R22.37. Placed here so that no phase gate waits for it; it depends
on no other item.

Exit evidence: `item.py` tests that `promote` refuses a lone item's
push gate as its evidence where a batch is required, accepts a batch's
gate and boards for every member, and takes a toolchain, CI or rig
change as a batch of one; a script test that forms a batch of two
ungated branches, routes a failure to the member whose change reaches
the failing lane, drops a member, and promotes on one gate; `check.py`
holding AGENTS.md, process.md, the skill and the brief to the batch
wording and refusing the per-item gate wording; the first batch landed
on one complete gate and one boards run, named runs, each member's
`Done:` paragraph naming them.

Done: `item.py batch` forms a batch, its own worktree and branch from
`main` or a window's branch with a named integrator, adds members'
local branches after the target in order, items complete in their own
`ROADMAP.md` or branches that are no item's, none gated first, drops one
by rebuilding from the tree before the members, lists them, and routes
a failed job, by `--run`, to the member whose change reaches its lane's
inputs in `.github/gate-lanes.json`, the last joined of those, or the
one that joined last when none does, writing it into that member's
journal. The train and `merge-main --with`, `--with-branch` and `--drop`
are gone. `push` and `promote` refuse an item's own gate unless its
change reaches `environments/pins.sh`, `flake.nix`, `flake.lock`,
`.github/`, `environments/boards/` or `compiler/tests/board/`, a batch of
one, which `batch add` refuses beside other members, or every commit
says `Gate: explanatory`; `promote` writes a batch's member items
promoted with its runs, marked `via`, and leaves a batch with a
`Promotion: maintainer` member to the maintainer's `--maintainer`. The
brief, AGENTS.md, `docs/process.md`'s loop, its steps and its gate
reference, whose train became "A batch", the Mechanics' Lanes, Gates and
Authority paragraphs and the landin-change skill say it, and `check.py`
holds the four sources the agents read to "the complete gate belongs to
a batch" and `item.py batch` and refuses the per-item wording they held.
Batch-1's friction fixed here: `queue --take` takes the token for work
this clone runs, a batch's members leave every line so no stale place
sits ahead of its promotion, `merge-main` of an item a batch takes no
longer asks for the token its ungated head cannot have, and `push`'s
pre-push checks select the corpus's layout case for a new fixture
source. `SR-2213` records `build-modes`'s margin to its limit,
`SR-2214` lock files committed under a checkout-relative path,
`SR-2215` the counts each member set for its own tree, `SR-2216`
the Darwin LLDB archive step failing after an earlier failure, and
`SR-2217` again the Windows arm64 LLDB step whose row had been deleted.
`item.py gate --watch` starts a watch again when the one it names ended
at its limit before its run, which retires `SR-2134` and `SR-2164`.
Landed in batch-2b, with R22.39, on gate 46095134976 and boards
46095150639.


### R22.47 — The determinism manifests' cost per push

Status: active
Depends on: none
Promotion: maintainer

The eleven `determinism / manifest` jobs, four shards on Linux x86-64,
three on Linux arm64 and four on Darwin, took 14,338 of the gate's
45,957 job minutes over the 70 runs of 2026-11-27 and 11-28, 31%, about
448 a complete gate, and none of them failed there
(`roadmap/inputs/gate-cost-2026-11-28.md`). The item first establishes
what each host's shards protect and what a miss would cost: from
`.github/gate-causes.jsonl`'s 59 failed manifest jobs since 2026-10-07,
which the change caused and which only the manifests showed, against
`determinism / agree`, the only job comparing the hosts, which has none;
which consumers read each host's manifest, R22.36's emission keys among
them; and what a host difference found a day or a phase later would
cost to bisect. It writes the answer into `docs/process.md`'s gate
reference. Then, as the maintainer answered `Q-512`, a branch or batch
push emits the Linux x86-64 manifest alone, which R22.36's emission
keys read, and the three hosts' shards with `agree` run in a batch's
boards dispatch on the identical tree, at each phase gate's complete
gate and in the daily scheduled gate; `item.py promote` and `main`'s
push refuse a tree on which they have not agreed. If the study finds a
host whose miss would cost more than its minutes per push, the item
keeps that host on every push and says why.
Placed here so that no phase gate waits for it; it depends on no other
item.

Exit evidence: what each of the eleven jobs protects and what a miss
costs, written in process.md; a control that a promotion is refused on
a tree whose three hosts have not agreed; the measured job minutes of
the manifests over at least ten branch or batch pushes after the change,
set against this input's 448 a gate, and the three hosts agreeing in a
batch's boards dispatch, a phase gate and a daily gate, named runs.

### R22.48 — Passed jobs kept across a fix push

Status: complete
Depends on: none
Promotion: maintainer

When one job of a gate fails, the fix push runs every job again: in the
11 failed runs of 2026-11-27 and 11-28 the failed jobs took 521 job
minutes and the jobs that passed beside them 9,067, all discarded
(`roadmap/inputs/gate-cost-2026-11-28.md`). Every batch runs the
complete gate: R22.37 retired the selected gate (D4258). This
item keeps a job that passed on an ancestor tree of the same branch when
no input its lane declares in `.github/gate-lanes.json` changed between
the two heads, and records in the run's summary which jobs it took and
from which run; the aggregate covers each kept job by that run's result.
A job is kept only from a run in which it ran, a measurement job whose
run reported a figure move only as R22.34 allows, and `main`'s push and
a phase gate's complete gate keep nothing. A batch's gate with kept jobs
is then its members' exit evidence, which a pass not run on the tree it
covers never was: Mechanics' completion rule and process.md's "Reusing
a pass" change with it, and that is why the promotion is the
maintainer's. The lanes' inputs decide how much it keeps, and R22.37's
replay (`roadmap/inputs/selected-gate-replay-2026-12-03.md`) measured
two narrowings it takes first: `citations.txt`, the generated text
`refine explain` reads, which no program or corpus reads and 77 of 82
changes touched, out of `@library` and into the lanes that run the test
program or package the library; and `@corpus` split by target, each of
`compiler/tests/`'s target directories (`cortex-m`, `xtensa`, `board`,
`counterpart`, `freebsd`, `darwin`, `windows`, `rv64`, `linux-arm64`,
`debugging`, `dap`, `measure`) an input of its own target's lanes alone,
the lanes that run the test program keeping all of it. Its shadow is a replay of the history
`scripts/gate_history.py` caches, not a wait: for every failed run whose
branch pushed again and ran everything, whether any job the rule would
have kept failed on the next tree. Over the 13 such pairs of the
input's window the rule kept 2,250 of 10,114 re-run minutes, most of it
one fix of a script; a fix that reaches the compiler or the corpus keeps
little. Placed here so that no phase gate waits for it; it depends on no
other item, reading only the lane table R22.36 landed.

Exit evidence: the replay over every pair since 2026-09-21, with each
kept job that failed on the next tree named, which must be none or
answered by a narrower lane input before the rule is applied; controls
that a fix push keeps a job whose lane its diff does not reach, runs one
it reaches, keeps nothing from a run that kept it, and that `main` keeps
nothing; the job minutes kept over the first week, named runs;
process.md's gate reference saying the rule.

Done: `gate_inputs.py keep`, a step of the `inputs` job, keeps on a
branch push each workflow job that passed on an earlier push of the
branch whose lanes' inputs nothing since changed, and every keepable
job's `if` reads its `kept` output; the aggregate reads each kept job's
run again and covers it by that result, and the run's summary and a
`kept jobs` annotation name the jobs, runs and minutes (D4318). Lanes
name their workflow `job`; `citations.txt` left `@library` for
`@citations` and `@corpus` leaves out the target directories under
`compiler/tests/` by a list's own `!GLOB` (D4319). The replay over the
200 pairs since 2026-09-21 kept 20,602 of 128,550 re-run job-minutes,
and its one kept job that failed on the next tree was `SR-2233`'s FreeBSD
time limit, passed by the same commit
(`roadmap/inputs/kept-jobs-replay-2026-12-04.md`). Controls:
`test_gate_inputs.py`'s `Keep`, `KeptVerdict` and `KeptWorkflow`.
process.md's "Reusing a pass" says the rule and Mechanics' completion
rule counts a kept job. The `flake` job is never kept, so R22.38's
flake-hash commit, which runs it alone, is untouched. The first week's
kept minutes are owed as SR-2859.
Gated alone on gate 47526168884 and boards 47526176687, its first
push, whose `keep` step kept nothing, as the branch had no earlier run.

### R22.49 — Noise retried inside its job, and reported

Status: complete
Depends on: none
Promotion: maintainer

Noise cost a whole gate cycle each time it failed a job over the 70
runs of 2026-11-27 and 11-28, about 5,900 job minutes in the runs after
it, most of them after four known causes
(`roadmap/inputs/gate-cost-2026-11-28.md`): `measure-time`'s
tolerance, three boards dispatches, after `measure.py time` had already
timed each pair again; the emulated FreeBSD and RV64 lanes at their
time limits; a flaky script test, `test_host_slots.py`'s detached run
and `test_tool_cancellation.py`'s handler race; and the Windows arm64
debugger session, which D2970 already runs again when LLDB loses a step
and which still failed once. None is an outside signature R22.36's
re-run takes, and a re-run of the whole job costs its minutes again.
Each of the four checks retries inside its job the one part that met
the noise: the timed pair, the one program past its limit, the one test,
the one debugger session, at most twice and never past the job's limit.
A retry is reported, never silent: the job's summary names each retried
part with its first result and its retried ones, the aggregate counts
retries in one annotation, and `gate_history.py` records them as causes
beside the re-runs, so that a part that needs its retry more often than
its noise rate, measured before the change and kept in the lane table,
is named a regression rather than passed. A time-limited program also
records its wall time, and the lane names programs past half their
limit, which takes `SR-2233`, and `compiler/tests/README.md` states each
firmware lane's per-run and image size limits from the lanes' own
configuration and what a fixture past one is told, which takes `SR-2146`
(the register sweep of 2026-11-28b). The Microsoft links of
`windows-microsoft` and `windows-arm64-microsoft` are a fifth part:
gate 45932328693 lost one, "the link exited 1" with nothing from the
linker, and passed on its rerun, `SR-2062`; the lane keeps a failed link's
whole output and status, retries the one link, and the record names
its cause or an outside signature with the evidence that it is the
runner's. The timed pair's retry takes `SR-2339` (the register sweep of
2026-11-29): `speed-off/k-nucleotide` failed `measure-time-linux-x86-64`
twice when the base's own image moved against its earlier figure, so a
pair over the tolerance whose base side moved against its own earlier
figure or the run's median is timed again on a fresh interleave, or
reported as the runner's noise, with a test fed batch 5's figures.
A pair whose two images execute the same instruction count, its time
moved by code placement alone, is reported as placement rather than
failing the job, as batch 7's arm64 pidigits pair was (`SR-2339`, the
register sweep of 2026-11-30). The Cortex-M and RV32 lanes find a
finished guest without a GDB breakpoint on a page it runs, which QEMU
translates an instruction at a time, or measure that their QEMU does
not slow it, the slowdown batch 7 met on Xtensa (`SR-2533`); and the `links`
workflow tells a wrong link from a host briefly answering 5xx, retrying
over a longer window and naming the hosts it could not reach apart from
the broken links, `SR-2338` (the same sweep).
A retry runs on branch and batch pushes
only, the maintainer's answer to `Q-513`: on `main`'s gate and the
scheduled complete gate the first failure fails the job, as today.
`SR-2217` stays open: its completion is LLDB's cause found and its retry
removed. Placed here so that no phase gate waits for it; it depends on
no other item.

Exit evidence: for each of the four, a control that a part failing once
passes on its retry and is named, that a part failing on every retry
fails the job, and that the count past its noise rate is reported as a
regression; the measured noise rate each lane keeps; every emulated
program's wall time in its lane's evidence; the firmware limits in
`compiler/tests/README.md`; a failed Microsoft link's output kept;
`SR-2339`'s, `SR-2533`'s and `SR-2338`'s completions; the re-run job minutes over
the first week, named runs; process.md's gate reference saying the
retries.

Done: `scripts/noise.py` retries a part at most twice, on branch and batch
pushes and a dispatch off `main` alone (`Q-513`), records it, names it in
its job's summary through `.github/actions/noise-retries`, and the
aggregate counts the run's retries by lane in a `noise-retries`
annotation, failing a lane past what its noise rate allows, which
`gate_history.py` records as `noise` causes and holds over the history
to the rate's bound (D4395). The lane table keeps each retrying lane's
rate, measured over 2026-11-01 to 2026-12-04. The parts: a script test's
one failed case and `test_tool_cancellation.py`'s handler race (D4396);
`measure-time`'s pair on a fresh interleave, a moved base reported as
noise, equal instruction counts as placement on x86-64 (D4380-D4382,
`SR-2339`; arm64's count owed as SR-2895); a FreeBSD or RV64 program at
its limit, both lanes keeping every program's wall time and naming those
past half (D4383-D4385, `SR-2233`); the Windows arm64 session, D2970's
retry now recorded (D4391), and a failed Microsoft link, its commands run
by the lane, each output and status kept and the link retried
(D4392-D4393; `SR-2062` keeps the emulated `link.exe` crash it found). The
Cortex-M corpus finds a finished guest by its pc, after a breakpoint's
page was measured 20 to 40 times slower (D4387, `SR-2533`), each corpus
step keeps its time and names those past half (D4388), and
`compiler/tests/README.md` states the firmware limits, held by a test
(D4389, `SR-2146`); the RV32 stack guard's slowdown is `SR-2892`. `links`
asks a failing host again and names it apart from broken links (D4397,
`SR-2338`). Fixed on the way: `darwin-host-release`'s archive step failed
a second time when no LLDB session ran (`SR-2216`), and the gate's matrix
reader now says what to write for a value it refuses. Controls:
`test_noise.py`, `test_script_tests.py`, `test_measure.py`,
`test_freebsd_lanes.py`, `test_windows_lane.py`, `test_links_check.py`,
`environments/cortex-m/test.py` and the test program's limits cases.
The first week's re-run minutes are owed as `SR-2894`. Its own gate found
two defects of the pc polling, fixed before it passed: a look's interrupted
frame, a routine named for an error, read by the session's oracle as GDB's
own error, and a look that swallowed the stack guard's watchpoint hit,
after which the guard's paint is now read (D4387); the RV32 controls lane
then passed 30 runs of 30. Gated alone on gate 47565307657, its
`cortex-m-rv32` job re-run once for the runner's speed, every step 1.35 to
2.4 times slower and the base's and the head's lane code timed alike on a
host (`SR-2892`), and boards 47565358560.

### R22.50 — Locale formatting

Status: complete
Depends on: R22.20, R22.30, R22.45

Numbers and text formatted for a locale, an explicit value from a BCP 47
identifier and never global state, from generated CLDR data a program
uses in part: `SR-98`'s locale half, with R22.20's template width and
precision applied to a locale's digits and separators. From R20: a
locale is an explicit value (D1955), and the host's preferred one is read
through `hosted/system`; how formatting evidence takes one is this item's.
With the same locale value it tailors case mapping, folding and
caseless comparison for Turkish, Azerbaijani and Lithuanian, which
`core/unicode` and R22.45 leave at Unicode's defaults (Q-410).
Exit evidence: CLDR's own test data pass for the locales generated; the
tailored cases pass the Unicode database's special casing for the three
languages; a program that uses one locale carries only its data.

Done: `core/locale` holds CLDR 49's 105 modern locales as values, each a
function returning its conventions that a program links only where it
names it (D3255, D3256); `scripts/cldr_locales.py` generates them from
the pinned release, patterns and plural rules as CLDR's own text. A
`locale.number`, plain, percent, scientific or compact short and long,
fills a template's `{}` with its width, precision, `+`, `0` and `e` in
the locale's digits and signs, rounded as ICU rounds (D3257), and
`locale.plural` gives its category; `text.mark_number` is new. `choose`
fits a BCP 47 identifier by language, likely script and region (D3260),
and `system.preferred_locale` reads LC_ALL, LC_MESSAGES and LANG, or
Windows' user default (D3259). `core/unicode`'s `_in` routines map,
fold and compare case as Turkish, Azerbaijani and Lithuanian do, from
SpecialCasing's and CaseFolding's tailored entries, which
`scripts/unicode_tables.py` now writes (D3258, Q-410). Every one of the
8,925 rows of CLDR's decimal test data and every plural sample CLDR
lists pass (`runtime/locale-cldr-*`, `runtime/locale-plural-samples`),
and the tailored mappings and comparisons are the database's
(`runtime/unicode-case-tailored`). `runtime/locale-firmware`, German
alone, is 31,100 bytes on Cortex-M0 at `size/auto`, holding no other
locale's data; the CLDR fixtures, carrying every locale they test, do not
fit. Settled: `SR-98`. Filed: `SR-2268`, the formats left out, and
`SR-2269`, the empty array literal met on the way.
Landed in batch-5, with R22.40's encodings, on gate 46204219065 and
boards 46204223768. The batch's first gate found the default case
routines reaching the tailored mappings, which linked the language
tables into every case-changing program and put
`runtime/unicode-case-scalars` past Cortex-M0's flash at `none/off`: the
mapping is now a function value, and only the `_in` routines reach the
tailoring (30,600 bytes there, from 38,036). `core/locale`'s shared
consumer is outsized at `none/off` in the freestanding lane, and
`unicode-caseless-scalars-1` to `-4` give their measured sizes.

### R22.51 — The two defects a host shows, checked before a push

Status: complete
Depends on: none

Two defects a developer's host shows in minutes failed 15 jobs over the
70 runs of 2026-11-27 and 11-28 (`roadmap/inputs/gate-cost-2026-11-28.md`):
an unformatted fixture source, `runtime/random-distributions`, seven
jobs, and a recorded diagnostic a compiler change moved and did not
record, `negative/generic-closed-parameter-refusals`, eight. The
pre-push checks of `item.py push` select the corpus's layout case only
for a fixture source a push adds, which R22.46 made after the first of
them, and no check of a fixture's recorded output. The step then
selects `formatting/the corpus is formatted` for a changed fixture
source as well as an added one, and `fixture execution/recorded
expectations hold`, or the fixtures it selects where that is as good,
for a change that reaches the compiler, the library or a fixture's
recorded files; the item measures what each costs on a developer's host
and says it. A batch's push runs the step on the merged tree, so the
same checks run there before its gate. A failure names the repair,
`refine fmt` or `dev-test.sh --record=` with the fixture. Two rows the
step meets are taken with it (the register sweep of 2026-11-28b): `SR-2333`,
since its checks wait for a heavy-job slot, where batch 4's pre-push run
waited an hour behind long jobs, so a waiter takes a freed slot in the
order it began to wait or the step's short checks run without one, and a
command that cannot start is refused before it waits; and `SR-2235`,
`check.py`'s 30-second `git check-ignore` timeout, which refuses a push on
a loaded host as if the tree were wrong, so the timeout is one a loaded
host keeps or the refusal says the host was too slow. Placed here so
that no phase gate waits for it; it depends on no other item.

Exit evidence: `test_item.py` cases that a changed fixture source selects
the layout case, that a change to the compiler or to a fixture's
recorded files selects the recorded-output check and one to a document
does not, and that a failure refuses the push with its repair; both
checks' measured local cost; process.md's loop saying what the step
runs; `SR-2333`'s and `SR-2235`'s completions, each with a `test_*.py` case.

Done: `item.py push`'s pre-push step selects `formatting/the corpus is
formatted` for a changed fixture source as well as an added one, and
`fixture execution/recorded expectations hold` for a change to
`compiler/ada/` or the library other than a Markdown file; a change only
to fixtures selects `--fixture=` for each changed one whose
`fixture.meta` names an `expect` file, the whole case past twenty. On
this host, loaded about 20, the layout case took 11 s and the recorded
case 265 s on one worker, two fixtures alone 16 s, the test program's
build aside. A failed check's refusal repeats the repairs its log names,
`refine fmt FILE` for each unformatted source and the one `dev-test.sh
--record=` command, which the last fifteen lines it quoted could miss. A
batch's push runs the step on its merged tree's changes against its
target. `host_slots.py`'s waiters take freed slots in the order they
began to wait, each holding a locked ticket a dead waiter's leaves
unheld, and say how many wait before them, which settles `SR-2333`;
`run_logged.py` refuses a command that cannot start before it waits,
naming a missing program or `#!` interpreter and the way to run it, and
`item.py run` says that refusal rather than raising a traceback.
`check.py` gives `git check-ignore` 600 seconds and, past them, says the
host was too slow to answer and nothing about the tree, which settles
`SR-2235`. `test_item.py`, `test_host_slots.py`, `test_run_logged.py`
and `test_check_controls.py` hold each. `SR-1871`, which this item aged
past the register's limit without touching `timing.py`, is kept.
Landed in batch-6 on gate 46282370497 and boards 46282380994, whose
figures the batch recorded.

### R22.52 — Checking only what a program reaches

Status: complete
Depends on: none

Checking a small program costs what its imports declare, whether it
uses it or not, since D296 lowers only what a program reaches but still
checks every declaration. `core/failure` imports every module that
declares a failure atom, so that `failure.words` has its phrase (D388),
and `hosted/system/failures.ldn` imports them again, so a program that
asks for any atom's words checks every such module whole: R22.16's
`core/dense` took a twelve-line program calling `failure.words` from
3.71 s and 86 MB to 5.49 s and 114 MB with the debug refine
(`SR-2380`), and R22.12's growth of `core/math` took `runtime/math-sqrt`
from 1.5 s to 2.8 s, by R22.12's own measurement with the debug refine.
The build-modes comparison, which compiles the
corpora with the debug refine, then ran out its 45-minute limit in two
of its four shards in batch 6's first gate, run 46224901491, the other
two taking 42 and 27 minutes. Each library item adds to it.

A program's compilation then checks the body of every routine it
reaches, as D296 reaches them, and every routine of its entry module;
the body of an imported module's routine the program does not reach is
checked when that module is itself compiled or tested, as D771 leaves a
generic routine's body to its instances. What stays checked in every
program is everything a reached routine's meaning depends on: every
reached module's declarations other than routine bodies, its types,
signatures, constants, bindings, atoms and conformances, so that the
rules over the whole program, a conformance collision among them, hold as
before; and every refusal a reached call makes. The library's own
consistency is held by a check that compiles each library module whole
on every push, named in `docs/process.md`'s lane table. The item first
measures where the small programs' time goes with the stage report
(D1381), and if checking unreached bodies is not most of it, says so and
takes the larger part instead, or `SR-2380`'s other route, phrases a
module declares beside its own atoms so that `core/failure` need not
import them; whichever it takes, `check.py` holds
`hosted/system/failures.ldn`'s match to `core/failure`'s set. It amends
D296's sentence that every declaration is still checked, in `spec.md`.
Placed here, beside the gate-cost items, because R16's basis measures the
code the compiler emits and R22.80's the library's code at run time, and
neither measures compile time; it depends on no other item.

Exit evidence: the checking time and peak memory of named small
programs, the twelve-line `failure.words` program, a program importing
`core/math` and a hello-world over `core/io`, each a fixture, measured
with the debug refine, median of five, against the item's base and
lower; the build-modes jobs' minutes in the gate of the batch that
lands it against batch 6's; a negative fixture whose error lies in an
unreached routine of an imported module, refused when that module is
compiled itself and not when a program that does not reach it is; and
no change to the emitted corpora.

Done: a program checks the body of every routine of its entry module and
of every imported routine it can reach, and leaves the rest to its own
module's compilation, which, like any compilation without `main`, checks
every body (D3555, amending D296). Profiled with `perf`, body checking
was the largest part, two fifths of a hello-world's whole run and three
fifths of its checking stage; what is reached is found from the
resolver's bindings before checking, a conformance's providers once its
concept and types are used, and lowering refuses as a compiler defect any
reached routine left unchecked, which the build-modes comparison found
twice before the rule took aliases and D1358's witnesses. Over the item's
base, median of five on the build host with the debug `refine`, in
processor seconds, `runtime/failure-words-of-one-atom` checks in 1.94
against 3.70, `runtime/first-program` in 1.94 against 3.68,
`runtime/example-failure-words` in 2.29 against 3.79 and
`runtime/library-shared-math` in 1.76 against 1.82; the release `refine`
takes 0.24 against 0.36. Peak memory moves by under 2%, since parsing and
resolving every source sets it. The build-modes comparison of every
request took 17 minutes against the base's 22 on that host.
`negative/an-unreached-routine-is-checked-with-its-module` and
`runtime/an-unreached-routine-is-checked-with-its-module-only` pin the
refusal, and `commands/every library module checks whole` checks every
library body on each lane's target and on rv32 and both Xtensa levels.
The emission manifests of the base and the item over every target agree
but for `positive/from-c`, whose D1262 trap no longer compares calls in
bodies nothing reaches, which the maintainer accepted in answering
Q-562. `check.py` holds `hosted/system/failures.ldn`'s arms to
`failure.reason`; with that and the checking it asked, `SR-2380` is
retired. The build-modes jobs' minutes
against batch 6's are the gate's to report.
Landed in batch-7 on gate 46337339644 and boards 46337347489. Its shorter trap chains took
`runtime/library-shared-args`'s Cortex-M image at `none/off` under
32 KiB, 288 bytes over before, and the AN505 then ran it past its 4 KiB
stack; `compiler/tests/cortex-m/corpus.json` records that limit. The same
chains moved the routines after them in arm64's pidigits image, and the
first boards run timed `armv8-a/speed-auto/pidigits` at 1.40 times the
base on a GitHub arm64 runner, with the same instruction count, and on
both core types of an arm64 host of the project's 0.99 and 1.00:
placement, which the next run's timing passed.

### R22.53 — What a newcomer's first programs missed

Status: complete
Depends on: R22.45

Five puzzle programs written by someone new to the language, against the
library R22.45 left, met three calls the library lacks and three it has
but does not show. Missing: reading a whole stream into memory, which no
module offers and `runtime/benchmark-game-k-nucleotide` copies in ten
lines of its own; updating a map's entry or inserting it when absent,
six lines and a discarded failure today, in that fixture and in a
program counting what it reads; and a map's entries as a list to sort,
about twenty lines of a struct, an ordering, a walk and a push. Present
but not found: the `utf8` calls of `core/text` over input that arrives as
`[]u8`, through `text.from_bytes`; a builder over a stack buffer as
scratch for a conversion; and byte equality, which `cmp.compare` gives
under no name with `equal` in it, where `text.equal` takes only `utf8`.

This item adds the three calls, each as its neighbours are made: an
allocator or a builder the caller passes, the failure atoms the module
already has, and nothing kept. `sort_by` is tried for the ranking before
anything is added to `core/sort`. It shows the present calls in an
executed example, and decides whether byte equality is worth a call by
the library's naming rules. The language frictions the same programs met,
a struct literal refused for a generic parameter, `from` refused as a
parameter's name and the set-up every program repeats, are register rows,
not this item's.

Leaves out: reading a stream into a list of lines, which `io.lines_over`
walks without holding the input; a map sorted in place, since its order
is insertion order and the list is the caller's.

Exit evidence: a fixture for each new call with its edges (an empty
stream, a stream that ends exactly at a bounded builder's end and one a
byte past it, a failed read; a present and an absent key, an insertion
that rebuilds the table, a reused removed slot; an empty map); the
k-nucleotide fixture calling the new read and update in place of its
copies, its output unchanged; an example in `examples.md` reading bytes
and working on them through `text.from_bytes`; the new fixtures within
the firmware lanes' 32 KiB and 20-second limits where they run there.

Done: `io.read_all` reads a stream to its end into the caller's builder,
each read filling the room `text.spare_bytes` lends and
`text.extend_bytes` counts, as `core/vec` lends a list's (D4440);
`map.at_or_insert` lends a key's slot, inserting it with a given item when
absent (D4441); `map.append_entries` appends a map's entries to a list,
and the sorts already there rank them, `sort_by` or a program's own order
for its `map.entry`, so `core/sort` gained nothing (D4442); and byte
equality is `text.equal_bytes` beside `text.equal` (D4443). The
k-nucleotide, reverse-complement, regex-redux, `regex-redux-patterns` and
`library-read-whole-file` fixtures call `io.read_all` in place of their
own loops. k-nucleotide keeps `map.at` and `insert` for its counts:
through `map.at_or_insert` it took 4.7 to 5.7% more instructions on RV64,
since the inlined call copies its arguments a byte at a time (`SR-2340`, met again).
`examples.md`'s "Correcting a misspelling" reads its input whole and works
on it through `text.from_bytes`, the `utf8` calls and a builder over a
stack buffer. On the newcomer's own programs, kept outside the repository,
the new calls take day 1 from 69 lines of code to 57 and day 5 from 205 to
193, each with its answers unchanged. The three language frictions are
`SR-1979` and `SR-2173`, met again, and `SR-2920`; `SR-2223` took a
cross target run without its emulator. `runtime/core-map-at-or-insert`, a populated map with a list and a sort,
is past 32 KiB at `none/off` on Cortex-M0, the M33 and RV32 and at every
profile on RV32, recorded as a selected-image limit as the other map
fixtures' are; `runtime/core-io-read-all` runs on every firmware lane.
The size and RV64 instruction baselines of the Linux-hosted targets are
recorded, the three workloads that read their input a few KB larger and
fewer instructions; Darwin's and FreeBSD's come from the batch's gate.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R22.60 — Regular expressions

Status: complete
Depends on: R22.30

`core/regex`, `SR-100`: patterns compiled at run time with the caller's
allocator and matched in linear time; Unicode classes from R22.30's
tables; a match's position and captures, iteration over the matches, and
replacing every match from a template. Built on the established
strategies, the basis R22.80 later measures: a literal prefilter for a
leading byte, a substring or a small set of literals; a one-pass engine
where the pattern allows; a lazy DFA with a bounded cache, run in reverse
for a match's start; and a Pike VM for captures and as the fallback,
chosen per pattern as RE2 and Rust's `regex` choose. From R20: the
allocator and capability shape, and how a match position is named.

Leaves out: backreferences and look-around, which lose linear time; a
DFA compiled ahead of time; vectorised literal search; sets of patterns.

Exit evidence: linear time pinned on adversarial patterns on a hosted
target and on Cortex-M0; Rust's `regex` test suite passing for the
supported syntax, regex-redux's patterns among the cases; every engine
checked against the Pike VM on generated patterns and inputs, as RE2's
tester does.

Done: `core/regex` reads the `regex` crate's syntax, less backreferences
and look-around, with four failure atoms (D2674), compiles it to a byte
program whose classes are UTF-8 tries (D2675) into storage its searches
reuse, allocating nothing after `compile` (D2677), and chooses per
pattern among a literal prefilter, a lazy DFA run forward and reversed,
the one-pass DFA and the Pike VM (D2678); a DFA state holds its threads'
step targets, so its closure keeps the Pike VM's order (D2679). Walks,
`for` over `matches` and `replace_all` follow the crate's empty-match
rule (D2681), and `(?i)` takes each scalar's simple folding orbit
(D2682). Unicode's tables come through the options' function values, so
`lean()` links none (D2676), and `core/unicode` gains
`category_run_end` and `property_run_end`, from per-block tables its
generator writes, so `\w` compiles a run at a time. The crate 1.12.2's
suite, pinned by hash, passes all 897 cases the library can state
(`runtime/regex-rust-suite`), and regex-redux's patterns count and
replace over the game's FASTA as Python's `re` does
(`runtime/regex-redux-patterns`);
`runtime/regex-engines-agree` checks every engine against the Pike VM on
seeded generated patterns, and `runtime/regex-linear-time` pins linear
work on ten adversarial patterns on every hosted target and on the
Cortex-M7 corpus lane (D2680): the engines are 140 KB of Thumb code, so
the 32 KiB ARMv6-M profile records a size limit, which Q-336 asks about
and `SR-1968` records. `SR-100` is taken.

### R22.61 — A finished `for` no longer holds its source

Status: complete
Depends on: none

`SR-1405`, a checker defect met writing refine-build (its friction entry 3)
and scheduled by the maintainer on 2026-11-19 ahead of its phase: inside
an outer loop, releasing a list after a `for` over it has ended is L0315,
naming the `for`'s element as still viewing the list. D1084 holds a
`for`'s source only for a call in its body, and D1370 makes a declaration
that runs again a new binding; the reference check's back-edge scan reads
the element in the `for`'s body as the binding asked about. Placed here
so that the R18 gate does not wait for it; it depends on no other item.

Exit evidence: the release accepted after the `for` under `loop`,
`loop ... break when` and `while`, with the list declared inside or
outside the outer loop, by a runtime fixture; a negative fixture still
refusing the release inside the `for`'s body.

Done: D1623 makes a `for`'s element and index new bindings on every walk,
and the reference check's back-edge scan stops at a `for` that binds the
view asked about, reading only its traversal bounds (`SR-1405`).
`runtime/for-finished-in-outer-loop` runs the release after the `for`
under `loop` with its test first and last, `while`, a list declared
outside and a deferred release; `negative/for-source-held-in-outer-loop`
still refuses the release inside the body and one while a kept element
views the list. Gate run 44525120865 (attempt 2; attempt 1's Darwin
artifact upload failed on DNS) and boards run 44535495255 on db3f1a3ef.

### R22.62 — regex-redux ported

Status: complete
Depends on: R22.60

The Benchmarks Game's regex program over `core/regex`, its five
replacements by R22.60's replace-all.

Exit evidence: the game's output for its 1,000 input as a runtime
fixture, pinned and published as R22.21's are; 5,000,000 timed.

Done: `runtime/benchmark-game-regex-redux` reads FASTA's output, takes
out its headers and line breaks, counts the nine variants and applies
the five replacements by `regex.replace_all`, and prints the game's
output for 1,000 byte for byte, its input and output digests pinned in
`check.py`; it is in `examples.md` and in `workloads.json`'s hosted set,
timed over the 1,000 input repeated 200 times. 5,000,000, the output
equal to Python's `re`, took 36.3 s on the EPYC host: every variant is
a set of literals whose first bytes are half of DNA, so the prefilter
stopped at every other byte. A search now watches its prefilter and,
once it has stopped at nearly every byte, sets it aside and goes on with
the lazy DFA from where it stopped (D2834, pinned by
`runtime/regex-prefilter-watch`), and the run takes 10.6 s against 12.5
s for Python's `re`; the rest is the DFA's own speed, which R22.80
measures.
Landed in batch-1, with every other item of it, on gate 46067889013
and boards 46067909961, whose figures 1a4d01a49 records.

### R22.63 — The ten programs measured

Status: complete
Depends on: R22.21, R22.22, R22.23, R22.62

`docs/benchmarks.md` compares all ten programs of The Computer Language
Benchmarks Game with the same languages, single-threaded as its method
is, from a script kept in the repository that fetches the other
languages' programs by hash and pins their toolchains, so that one
command reproduces the table. The repository's documents call the game
by its own name.

Exit evidence: the script, the table it wrote for the ten, and its run
recorded.

Done: `scripts/benchmarks.py` measures all ten ports against the game's
own programs in C, Ada, Rust, Go, Node.js and Python 3, which
`compiler/tests/measure/benchmarks.json` pins by archive member and
SHA-256, a file from elsewhere (klib's `khash.h`) by URL and SHA-256, and a
Rust program's crates by a `Cargo.lock` under `benchmarks-cargo/`. C and
Ada build with the pinned GCC and GNAT 16.1.0, the rest with nixpkgs at
`flake.lock`'s revision through `nix build --inputs-from` (D3276). Each
language runs, by one rule, the fastest correct single-threaded program
without explicit SIMD from a survey of all 258 candidates, or a threaded
one held to one thread and one core; Zig, which the game no longer
carries, is left out (D3275). The recorded run is the one of 28 November
on a Hetzner CCX33 doing nothing else, eight dedicated EPYC Milan vCPUs,
runs differing by a median of 2.7 per cent, kept under
`compiler/tests/measure/benchmarks-runs/2026-11-28-x86-64/`: Landin 1.99
times C's time over the ten, Ada 1.69, Rust 0.62, Go 1.71, Node.js 3.09
and Python 17.9, every output C's; the same run on the shared EPYC 7302
at a load of 20 to 25 had given Landin 2.28. Beside it is a run on one
Cortex-X925 core of an idle arm64 workstation, `2026-11-28-arm64/`,
median spread 0.3 per cent: Landin 1.83, where Go's mandelbrot prints
another image and has no figure. Landin's largest multiples are pidigits
(8.7) and k-nucleotide (7.3). `docs/benchmarks.md`'s first section holds
both. The repository's
documents now call the game the Benchmarks Game, and `check.py` refuses
the old name. Met on the way and fixed: the script's 900-second limit was
checked only between reads of a program's output, so a program that wrote
nothing hung it; it now ends the program's process group by a timer.
A host with no GNU `time` in the usual places, the arm64 container, got
no peak memory; the script now takes nixpkgs' `time` there.
`benchmarks.json`'s per-program `c` key became `sources`, keyed by
language.
Landed in batch-5 on gate 46204219065 and boards 46204223768; the
batch's checks found two links to the renamed headings, in
`docs/library.md` and in `examples.md` itself, both fixed.

### R22.70 — Functions of one variable

Status: complete
Depends on: R22.11

Roots by bisection, Brent's method and bracketed Newton; minimization by
golden section and Brent's method; numerical differentiation;
quadrature by Gauss–Legendre and adaptive Gauss–Kronrod rules, over
infinite intervals by substitution; interpolation by barycentric
polynomials, cubic and monotone splines and tables; polynomials, their
arithmetic and all their roots as R22.11's complex numbers; Chebyshev
approximation. [Q-587](roadmap/questions/Q-587.md) asked which modules
hold them; the maintainer chose three, by subject.

Leaves out: cubature in several dimensions, rational and minimax
approximation, and symbolic differentiation.

Exit evidence: each method on test problems with known answers within
its stated tolerance on every target, its function evaluations recorded.

Done: three modules hold the methods, by what each works on (D3676,
Q-587's answer): `core/calculus` a function the program computes,
given as a function value with a context, every result counting its
evaluations (D3677); `core/polynomial` coefficients; `core/interpolation`
tabulated data. Nothing is ported, each routine written from the method
its comment names and generic over `math.floating`. `calculus.root` is
Brent's `zero`, beside `bisection` and `newton` kept within its bracket,
each stopping at twice its tolerance and four floats and failing
`calculus.not_bracketed`, which `core/failure` words, when the bracket
keeps its sign (D3678); `minimum` is Brent's `localmin`, beside
`golden_section` (D3679); `derivative` is Ridders' extrapolation (D3680);
`gauss_legendre` gives any order's rule at f64 and `integrate` is
QUADPACK's qag over the 15-point Kronrod rule in the caller's scratch,
qagi's substitution for infinite intervals, saying `converged` rather
than failing (D3681). Polynomials are slices lowest first written into
slices of stated length (D3682), their roots the Aberth–Ehrlich
iteration's, evaluated reversed outside the unit circle and calling no
trigonometric routine (D3683), and Chebyshev series are fitted at the
first kind's points (D3684). The splines and the monotone cubic are
their slopes, which `interpolation.cubic` evaluates (D3685), beside
barycentric interpolation and linear tables (D3686). Nine fixtures hold
each method to its stated tolerance on test problems whose answers are
closed forms or mpmath's to 40 digits, both widths, with every
evaluation count pinned and recorded in `compiler/tests/calculus/`: roots
and minima to full precision and to a tolerance, ten integrals finite,
singular and infinite, Wilkinson's polynomial and a triple root among
eight polynomials, and splines reproducing cubics. They are past
Cortex-M0's 32 KiB and execute on the Cortex-M7 and both Xtensa lanes,
and the three `library-shared-*` consumers execute on Cortex-M0 (D3687).
On the M7 the roots fixture trapped converting an error of 2.9·10^10 floats
to a 32-bit `usize`, the fixture's mistake, fixed in it.
Filed: `SR-2513`, L0321's help setting "the exponent" as code, and
`SR-2514`, a firmware conversion trap shown only as a HardFault address;
`SR-2534` takes a background `run_logged.py --wait` ending at 270 seconds.
Landed in batch-8 on gate 46371853999 and boards 46371866128, beside
R22.19's `core/sparse`; its fixtures and R22.19's, 480 `build-modes`
requests of 2.5 to 3.9 seconds, left the slowest of six shards about 24
minutes by a paired sample against `main`.

### R22.71 — Optimization

Status: complete
Depends on: R22.16, R22.70

Minimizing a function of many variables with line searches: BFGS,
limited-memory BFGS with bounds, and nonlinear conjugate gradients;
Nelder–Mead without derivatives; nonlinear least squares and curve
fitting by Gauss–Newton and Levenberg–Marquardt; systems of nonlinear
equations by Newton's method and Powell's hybrid method; dense linear
programs by the simplex method. Derivatives come from the caller or by
finite differences.

Leaves out: general nonlinear constraints, integer and mixed-integer
programming, global and stochastic methods, automatic differentiation,
and conic and semidefinite programming.

Exit evidence: the Moré–Garbow–Hillstrom problems and a set of small
linear programs solved to stated tolerances on every target, evaluations
recorded.

Done: one module, `core/optimize`, holds every method, a module of its
own beside R22.70's as Q-587's default has it (D3756), each routine
written from the published method its comment names and generic over
`math.floating`. A minimizer's function writes its gradient when its
gradient argument is not empty, NLopt's convention, a least squares or
systems function its Jacobian when that has rows, and `derivatives`
says whether the routine asks for them or takes forward or central
differences, counted in its evaluations (D3757). Every method reports
`converged`, `stalled` or `limit_reached` with its evaluations and
never fails, a linear program `optimal`, `infeasible` or `unbounded`, so
`core/failure` gains no atom (D3758). BFGS, the limited-memory BFGS and
conjugate gradients share a line search for the strong Wolfe conditions
by Nocedal and Wright's Algorithms 3.5 and 3.6, at most 40 evaluations
(D3759); the limited-memory method is Byrd, Lu, Nocedal and Zhu's with
bounds (D3760); conjugate gradients take Fletcher–Reeves's,
Polak–Ribière's or Hager–Zhang's beta (D3761); Nelder–Mead takes Gao and
Han's adaptive coefficients (D3762); Gauss–Newton solves each step by
QR of least norm and Levenberg–Marquardt is Nielsen's damping with
Moré's scaling (D3763); Newton's method for a system falls back to
steepest descent and Powell's hybrid method is MINPACK hybrj's dogleg
with Broyden's updates (D3764); and a linear program is the two-phase
dense simplex method with Bland's rule after a degenerate pivot (D3765).
`compiler/tests/optimize/problems` holds the 35 Moré–Garbow–Hillstrom
problems with analytic Jacobians, held at each start to an independent
mpmath definition, and `minima.py` refines every minimum the methods
reach to 30 digits. Seven `optimize-*` fixtures run the methods on
every problem, at f64, at f32 and with differences, and hold each run's
outcome, the minimum it reached and its evaluations exactly, recorded in
compiler/tests/optimize/README.md: BFGS, Nelder–Mead and
Levenberg–Marquardt bring all 35 to a minimum, the others 27 to 33,
and the systems' methods 12 and 14 of the fourteen square problems
(D3766). The fixtures keep their work space in module storage, so the
firmware lanes' stacks hold them; past Cortex-M0's 32 KiB they record
image limits and execute on the Cortex-M7 and both Xtensa lanes, the
slower ones in a stride of their runs on Xtensa, and
`library-shared-optimize`, Nelder–Mead and a linear program at f32,
executes on Cortex-M0. `optimize-bounds` holds the bounded method to four closed-form
constrained minima and `optimize-linear-programs` the simplex method to
eleven programs, Beale's cycling example and a Klee–Minty cube among
them, against optima found by enumerating vertices exactly. Found and
fixed on the way: a line search narrowing toward a step of zero spent a
whole budget of 20000 evaluations in one search, now ended by the width
test and the 40-evaluation limit; and Newton's method stalled on Brown's
almost-linear function where its step stopped descending, now falling
back to steepest descent. A review of the routines found Nelder–Mead
reporting a NaN value converged and collapsing its simplex in one
variable, differences stepping past bounds closer together than the
step, and the hybrid method taking Broyden's update from a non-finite
trial; each is fixed and held by `optimize-edges`. `scripts/add_fixture.py`
wrote `compiler/tests/cortex-m/corpus.json` back with every other row's
dashes and accents escaped; it keeps them now.
Landed in batch-10 on gate 46508791043 and boards 46508820201, its
twelve fixtures' build-mode requests in the seventh shard's deal, the
slowest shard 40.9 minutes of 45.

### R22.72 — Differential equations

Status: complete
Depends on: R22.16, R22.70

Initial value problems of ordinary differential equations: fixed-step
Runge–Kutta, adaptive embedded pairs with dense output, an implicit
method for stiff systems over R22.16's factorizations, symplectic
integrators for mechanics, and events located by R22.70's roots.

Leaves out: boundary value problems, delay, stochastic and
differential-algebraic equations; partial differential equations are
R22.75's.

Exit evidence: problems with known solutions within tolerance, stiff
problems such as Robertson's and van der Pol's among them, on every
target; steps and evaluations recorded.

Done: `core/ode` holds every method, its system a function value over
slices given a context and its state advanced in place in the caller's
scratch (D3776, Q-612's answer). An adaptive integration is a stepper
the caller advances, or `ode.solve` and `ode.solve_until`, every result
saying why it stopped and what it spent (D3777). Bogacki and Shampine's
3(2) and Dormand and Prince's 5(4) pairs, with dense output, take
exactly SciPy's RK23 and RK45 steps on the fixtures' problems (D3778);
Rodas5P over `core/dense`'s LU solves the stiff ones, its Jacobian the
caller's or by differences scaled to the absolute tolerance, under
Gustafsson's controller (D3779). Events are located on the dense output
by `calculus.next_root`, `calculus.root`'s Brent search a step at a time,
since a generic routine has no function value; R22.70's evaluation
counts are unchanged (D3780). Five fixed-step Runge–Kutta methods and
Störmer–Verlet and Forest–Ruth for separable mechanics complete it
(D3781). Five `ode-*` fixtures hold every method at both widths to bounds
stated in tolerances on problems with known solutions, Robertson's,
van der Pol's, Prothero and Robinson's and Kepler's orbit among them,
every count pinned in `compiler/tests/ode/README.md` (D3782); they execute
on the Cortex-M7 and both Xtensa lanes and are image limits on Cortex-M0
and RV32, where `library-shared-ode` executes. A review of the module
found an accepted step too small to move time, interpolation after a
refused stop reading the refused attempt, a zero absolute tolerance
refusing every step, an event restarted from its own state met again
and a scratch length misstated; each is fixed, the restart held by
`ode-events`. Filed: nothing;
naming a routine `fixed` is merged into `SR-2173`.
Landed in batch-9 on gate 46412540247 and boards 46412555779; the
batch's routed fix took `core/ode` out of the debugger workloads'
recorded closures, which reach `core/calculus` only through
`core/failure`.

### R22.73 — Fourier transforms and signals

Status: complete
Depends on: R22.11, R22.14

The fast Fourier transform of any length, by mixed radix and Bluestein's
algorithm, for complex and real data in one and two dimensions, with its
inverse and the DCT-II and DCT-III; convolution and correlation directly
and by transform; window functions; FIR filters, IIR filters as biquad
sections, and the design of windowed-sinc and Butterworth filters. The
transform and filters in Q15 and Q31 through R22.14, for firmware.
`SR-1949`'s `core/complex` errors, `tanh`, `tan` and `pow`, are brought
within a few ulp first, since the transforms take its arithmetic and
`exp` as their kernels (register sweep of 2026-11-26).

Leaves out: wavelets, the other DCT and DST kinds, more than two
dimensions, number-theoretic transforms, and adaptive filters.

Exit evidence: transforms against a direct transform computed in higher
precision, error growing with log n, on every target; filters against
reference responses; the Q15 transform's cycles on Cortex-M0 recorded on
the rig.

Done: `SR-1949` first. `core/complex`'s `tanh` and `tan` take both parts
from one `expm1`, and cos² y from y's remainder after the nearest
multiple of a right angle, which `math.reduce_half_pi` now gives to
twice f64's precision: 2.28 and 2.32 units at f64, from 5.36 and 5.94
(D3816). `pow` takes `log z` to twice the precision, 3.44 units of the
larger part however large |w·log z|, from 19.07 (D3817); at f32 the
three round f64's result once, and a million random inputs were all
correctly rounded. `core/fourier` holds the transforms: a plan made once
in the caller's storage and used with the caller's work space, the
inverse divided by n (D3818); Stockham's passes for lengths of prime
factors to 31 and Bluestein's method otherwise, from tables whose angles
are reduced in whole numbers and summed from their own series, so
firmware links no general sine (D3819); real data into half the
spectrum, and both kinds in two dimensions (D3820); the cosine
transforms of types II and III as FFTW scales them (D3821); convolution
and correlation of real sequences, directly and by transform (D3822);
and Q15 and Q31 transforms of a power-of-two length, each pass halving
with one rounding, through a concept the module declares (D3823). Its
fixtures compute their own direct transform to twice f64's precision and
hold every error within 1.5 to 2 units times log2 n, the fixed-point
ones within 0.5·log2 n + 1 units; `firmware-fourier-q15` and `-q31` join
the timing workloads, with no f32 one, past RV32's 32 KiB at `none`
(D3824). `core/filter`, the stream's module, as `core/signal` would bind
`signal` beside `core/io/signal` (D3825), holds ten windows with
Kaiser's formulas (D3827, D3828), FIR filtering and cascades of sections
in direct form II transposed (D3830), responses with exactly reduced
angles (D3833), windowed-sinc designs as SciPy's `firwin` (D3829),
Butterworth's of any order with each section of unit gain (D3831), and
Q15 and Q31 sections in direct form I with a shift of their own (D3832),
frequencies as fractions of Nyquist (D3826), against SciPy's values in
eight fixtures (D3834) and stopping a program on a mistaken operand
(D3835). Fixed on the way: `scripts/add_fixture.py` wrote corpus.json
with escaped non-ASCII, rewriting another row's dash; two timing
workloads' doc comments began `fractional.q15he hash`. Filed: `SR-2583`,
two concepts on one parameter refused as a list never closed; `SR-1979`
met again.
Landed in batch-10 on gate 46508791043 and boards 46508820201, which
recorded `fourier-q15` and `fourier-q31` on every board, 144 cycle
configurations and 1548 size and instruction figures; the batch's routed
fix named `compiler/tests/filter/README.md` by its path.

### R22.74 — Statistics and probability

Status: complete
Depends on: R22.12, R22.16, R22.70

Descriptive statistics, streaming and stable: mean, variance and higher
moments, quantiles, histograms, covariance and correlation. The common
distributions' density, distribution and quantile functions and sampling
over `core/random`'s generator: uniform, normal, log-normal, exponential,
gamma, beta, chi-squared, Student's t, F, Weibull, binomial, Poisson,
geometric, negative binomial and the multivariate normal. The standard
tests with their p-values: t-tests, chi-squared, Kolmogorov–Smirnov and
the rank tests; linear regression with its standard errors.

Leaves out: generalized linear models beyond R22.76's logistic
regression, Bayesian inference and Markov chain Monte Carlo, time-series
models, survival analysis and data frames.

Exit evidence: values against a reference computed outside the program,
named with its version; sampling checked by goodness of fit at fixed
seeds; streaming moments against two-pass results on ill-conditioned
data; on every target.

Done: `core/distribution` holds the uniform, normal, log-normal,
exponential, gamma, beta, chi-squared, Student's t, F and Weibull
families' densities, log-densities, both tails and both quantiles, the
binomial, Poisson, geometric and negative binomial families' masses,
tails and quantiles, the multivariate normal's density and draws, and a
draw from every family over `core/random`'s generator; `core/statistics`
holds streaming and two-pass moments, covariance and correlation,
quantiles and histograms, the t-tests, both chi-squared tests, the rank
tests, the Kolmogorov–Smirnov tests and linear regression (D3836-D3853;
the two modules are Q-627's answer). Eighteen fixtures hold each against
SciPy 1.17.1, NumPy 2.4.4, mpmath 1.4.1 and statsmodels 0.14.6 or NIST's
certified values, every draw by a chi-squared fit at fixed seeds, and
streaming moments against two passes on data of condition up to 2·10^8.
They are image limits on Cortex-M0 and execute on the Cortex-M7 and both
Xtensa lanes, but for the large Kolmogorov–Smirnov sizes, which only
the hosted targets check; the two small consumers execute on Cortex-M0. Fixed on the way: the
checker stopped with an internal defect where a local's `:=` called a
generic routine whose body passed a concept entry's result to another
(`runtime/generic-entry-argument-in-local`); `core/special`'s inverse
incomplete beta stalled deep in its lower tail, Q(a, x) at a half-integer
`a` and the arcsine's complement near 0 lost accuracy (D3842); and
`compiler/tests/README.md` now states that no failure is numbered 42.
Filed: `SR-2593` to `SR-2595`; `SR-1979`, `SR-2289` and `SR-1895` gained
what the item met.
Landed in batch-10 on gate 46508791043 and boards 46508820201; the
batch's routed fix kept the conformance freeze where it was and typed an
entry selected before its providers by the concept's signature, so two
recorded refusals stayed as they were.

### R22.75 — Fields on meshes

Status: complete
Depends on: R22.19, R22.72

Partial differential equations discretized: finite differences on
structured grids, and finite volumes on unstructured polygonal and
polyhedral meshes in OpenFOAM's form, cells and faces with an owner and a
neighbour; gradient, divergence and Laplacian operators with upwind and
central interpolation; fixed-value and fixed-gradient boundaries;
assembly into R22.19's sparse matrices; time stepping by R22.72's methods
or implicitly. Its consumer is an example program for heat conduction
and scalar transport.

Leaves out: mesh generation and mesh file formats, finite elements,
pressure–velocity coupling for flow, turbulence models, adaptive
refinement and parallel decomposition.

Exit evidence: manufactured solutions converging at each scheme's order
on structured and unstructured meshes on the hosted targets; the example
program in `examples.md`.

Done: `core/pde` holds both discretizations, a field's equation becoming
`A·phi = b` over `core/sparse`'s compressed rows, assembled term by term
into the caller's arrays (D3916, Q-647's answer). A grid's node
stands for the box halfway to its neighbours, a node of fixed value held
and its value moved into its neighbours' rows so that the diffusion's
matrix stays symmetric (D3917). A mesh is OpenFOAM's points, faces,
owners and neighbours, its geometry computed as primitiveMesh computes
it, in two dimensions with faces of two points; a face is turned out of
its owner whatever its points' order, and a cell whose surface then
does not close, or whose centre lies behind a face of its own, is
`pde.degenerate` (D3918). The diffusion is over-relaxed as Jasak gives
it, its correction from a gradient the caller passes, a boundary face of
fixed value corrected along the face too (D3919); the gradient is by
least squares, a fixed gradient added as its own row, or by Gauss's
theorem (D3920); convection is upwind or central without a skewness
correction (D3921); time is the theta method over the spatial system, or
any `core/ode` method through `pde.rate` (D3922). The `pde-*` fixtures
hold each scheme's order within a quarter on manufactured solutions on
grids of one to three dimensions at both widths and on smoothly skewed
meshes of triangles and quadrilaterals and of hexahedra and prisms,
diffusion and central convection at 1.92 to 2.13, upwind at 0.87 to
0.96, implicit Euler at 1.01, Crank–Nicolson at 1.95 to 2.00 and the
classical Runge–Kutta method by the method of lines at 4.17, every
error in `compiler/tests/pde/README.md` and each reproducing a Python
reference of the same schemes (D3923); `examples.md`'s Heat and
transport is the consumer. Every fixture executes at every profile on
the Cortex-M7 and both Xtensa lanes, the mesh fixtures' coarse checks
alone there; they are image limits on Cortex-M0, the Cortex-M33 and
RV32, and `library-shared-pde`, the grid at f32, executes on Cortex-M0
and the Cortex-M33 in 27.6 KB at `size/auto` and is past RV32's 32 KiB. A review of the module found a concave cell
turned wrongly and measured silently, now refused by the closure and
boundary checks; a doc comment's Laplacian of the wrong sign; the
theta step's order among the terms unsaid; Gauss's gradient and the
grid's lower fixed-gradient convection held by no check; and a
topology check that indexed before it checked; each is fixed. Met on
the way: literal types in `if` arms and a whole array in a struct
literal's slice field, merged into `SR-1979`. Filed: Q-647.
Landed in batch-11 on gate 46587902383 and boards 46595370614, its third
push: the first gate found `library-shared-pde` past the Cortex-M0
reference's 32 KiB at none/off, so the freestanding probe of `core/pde`
runs on the M7's map as `core/args`'s does; two fixtures of other items
that timed out on the way were split in the same batch.

### R22.76 — Learning from data

Status: complete
Depends on: R22.17, R22.71, R22.74

The methods most data work starts with: k-means clustering with
k-means++ seeding, principal component analysis by R22.17's SVD, k
nearest neighbours over a k-d tree, linear, ridge and logistic regression
with regularization, naive Bayes, decision trees for classification and
regression, and the usual scalings and cross-validation splits.

Leaves out: neural networks, support vector machines, ensembles such as
forests and boosting, Gaussian mixtures, kernel methods and
reinforcement learning.

Exit evidence: each method's results on public datasets fetched by hash
against an established implementation's, recorded with its version; k-d
tree queries against brute force; on every target.

Done: `core/learn` holds k-means by Lloyd's iterations with greedy
k-means++ seeding, principal components by `core/dense`'s singular value
decomposition, a k-d tree with exact nearest-neighbour and radius search
beside brute force, the neighbours' vote and mean, least squares and
ridge regression, binary and multinomial logistic regression with an L2
penalty by Newton's method, Gaussian and categorical naive Bayes, CART
classification and regression trees, the standard, min-max, max-abs and
robust scalings, plain and stratified k-fold splits, shuffles and a
train and test split, and accuracy, confusion counts, mean squared error
and R-squared (D3936-D3954; the module is Q-652's answer, and the datasets in
the tree Q-653's). `scripts/learn_datasets.py` fetches Iris, Wine,
Airfoil Self-Noise and Zoo from the UCI repository by SHA-256 and writes
them as test-support modules under their CC BY 4.0 notice. Eight `learn-*`
fixtures hold every routine at both widths against scikit-learn 1.8.0:
folds, labels, neighbours, predictions and every tree node for node
exactly, fitted values within bounds of 2^-40 to 2^-50 relative at f64,
and every k-d tree query against brute force exactly. They execute at
every profile on the Cortex-M7 and both Xtensa lanes and are image
limits on the 32 KiB maps; `library-shared-learn` executes on Cortex-M0.
Rows SR-2644 and `SR-2645` record what outlives the item, and SR-1979,
`SR-2173` and SR-2503 were met again.
Landed in batch-12 on gate 46647192282 and boards 46647204630, its first
push, beside the register sweep of 2026-12-01 and R16.51's planning; the
links check then refused a placeholder URL in Q-653, reworded in the batch.

### R22.80 — The library measured

Status: complete
Depends on: R22.18, R22.40, R22.41, R22.42, R22.43, R22.44, R22.45, R22.50, R22.63, R22.73, R22.75, R22.76

The basis of R22's continuous lane, as R16.10 is of R16's: the time and
size of the library's own code measured, held in the gate and ranked.
Its workloads are each module's operations at stated sizes, the ten
programs of R22.63, and the reference libraries' times on one core for
the same operations (msun, GMP, OpenBLAS and LAPACK, FFTW, RE2 and PCRE2
among them). It measures by R16.10's contract in `docs/measurement.md`
and keeps its baselines beside R16's. A cost of the code the compiler
emits goes to R16's lane; a cost of the library's algorithm, data layout
or blocking goes to R22's.

Exit evidence: the workloads and baselines on every target their
namespaces admit, held as R16.10's are; a ranked list of each part's
largest costs against its reference, from which R22.90 takes its scope.

Done: five hosted workloads, `library-numbers`, `-linalg`, `-methods`,
`-text` and `-data`, one program a part running 117 operations of 36
modules at stated sizes, and two firmware workloads, `library-float` and
`library-integer`, joined `workloads.json`'s sets (D4057), so the gate
holds their size, instructions, wall time and cycles as R16.10's are; the
baselines of their size on the Linux, RV64, Windows and firmware targets
and their instruction counts under QEMU were measured in the pinned
environment and recorded, and the batch's gate and boards report the
Darwin and FreeBSD sizes and the boards' cycles, which `measure.py record
--from-run` and `timing.py record` take. `scripts/library_costs.py` times
each operation against a reference program in C or C++ on one core,
(`OP R` − `OP 0`)/R with both at the same R and their results held to
agree (D4058), the references openlibm's msun, GMP, OpenBLAS with LAPACK,
FFTW, RE2, PCRE2, ICU, GSL, khash and plain C (D4059).
`compiler/tests/measure/library-costs.md` is the ranked list, from a run
on a rented CCX33 and one on an arm64 workstation's Cortex-X925 core kept
under `compiler/tests/measure/library-runs/`, each leading cost attributed
to R22's lane or R16's (D4060): the numbers part is 9.8 times its
references by geometric mean on x86-64, text 5.0, data 4.7, linear algebra
4.7 and the methods 3.5; at the head `complex.multiply` (723 times on
x86-64, 102 on arm64), Student's t quantile, `bits.read_u32`, regular
expression compilation, `big.gcd`, Unicode normalization and `big`'s
decimal text, from which R22.90 takes its scope. For the rows that name
this item, left open by Q-678's default: `SR-2342`'s check is 52% of
`firmware-fourier-q31` on Cortex-M0 at `speed/auto` (7,436,061
instructions, 3,602,951 with its four twiddle products `*%`); for
`SR-2390`, rv32imc's `.text` is 1.44 to 1.55 times Cortex-M0's for
`library-float` and 1.65 to 1.79 times for `library-integer`, which has no
float; for `SR-2289`, `beta_lower` is 25 times GSL's time and the Bessel J
1.8; `SR-2340`'s `core/fractional` is held by the existing fractional
workloads. Fixed on the way: a `utf8_builder` could not grow, so a
normalization's or a decoding's caller guessed a buffer, and
`text.utf8_growing` and `utf8_release` now make and free one (D4061);
`locale.decimal`'s doc comment now states its six places. Met and recorded
on `SR-2481`: the firmware workloads hold only what fits every firmware
target, `math.sin` at f32, `core/map` and `core/big` among what does not.
Met by the comparison script and fixed in it: the pinned environment's
`NIX_CFLAGS_COMPILE` names the firmware toolchains' headers, which hide
the C library's from C++, and its `NIX_ENFORCE_NO_NATIVE` drops
`-march=native`; nixpkgs' OpenBLAS ignores `OPENBLAS_NUM_THREADS`, being
an OpenMP build. `measure.py instructions` takes `--skip` as `size` does.
The CCX33 lived from 14:41:56Z to 15:05:40Z on 2026-12-01 and the project
held no server or key after it.
Landed in batch-13 on gate 46722337526 and boards 46722356592, its first
push, beside the register sweep of 2026-12-01b; the batch's checks moved
the growing builder's case into `runtime/core-text-utf8-builder-growing`,
which brought `core-text-builder` back under Cortex-M0's 32 KiB, and the
batch recorded the Darwin and FreeBSD sizes and boards' cycles from those
runs.

### R22.81 — What the review of 2026-12-10 found in the backends and the checker

Status: complete
Depends on: none

A defect review of `main` from `715a45e19` to `53d2bb281`, made on
2026-12-10 by reading the code, reported 113 distinct defects across the
backends, the checker and the IR, the driver and `refine dap`, the
numerical libraries, the rest of the library and the project's own
tools. Nothing was built or run in that review; the triage that followed
reproduced the severe defects with compiled and run programs, on
53d2bb281, and `roadmap/inputs/review-2026-12-10.md` lists every defect
with what that showed: reproduced, traced only, or not a defect. The
wrong-code and data-loss defects were fixed at once beside the triage,
three x86-64 allocator and FMA faults (V1-01 to V1-03, D5557, D5558),
five of the loop vectorizer and its element stores and one of D1827's
in-place literal (V2-01 to V2-05 and V2-08, D5577 to D5579), and three
in the gate's keep (V6-01, D5657), `item.py finish` (V6-03) and
`install.sh` (V6-04); the rest are planned here, one item an area,
R22.81 to R22.85.

This item takes the backends' and the checker's. The checker's two, a
view passed to an `inout` or `sink` formal beside its source and an `any`
call's receiver left unheld while its arguments are evaluated, which were
accepted where their by-value forms are L0315 and read a freed block, are
fixed at once beside the triage, as `Q-1107`'s answer chose (D5658). What
stays here:

- **Windows' ABI and unwind edges.** `vzeroupper` stands between `popq %rbp`
  and `ret`, outside the epilogue forms the x64 unwinder recognises; a
  Windows arm64 epilogue has no SEH epilogue scope; and CodeView's record
  lengths and member counts wrap at 65,536 with no `LF_INDEX`
  continuation. A 16-byte composite that reaches x7 in a Windows arm64
  variadic call goes wholly on the stack, as clang 19 also places it; the
  item settles it against Microsoft's `cl.exe` and changes the backend
  only if that splits it.

A distinct `f32` or `f64` passed to a Win64 variadic function reached
only its XMM register, without the integer register's copy D2190
states, so a C `printf` declared with it as a fixed parameter printed
`nan`; that is fixed already, the copy written for every SSE part
(V1-06, D5637).

Each fix is at the root cause and looked for beside the instance the
review named, since a reviewer reports instances rather than classes; a
choice between real alternatives is recorded as a decision. Placed here so that
no phase gate waits for it; it depends on no other item.

Exit evidence: each defect it takes answered by a fixture, a test-program
case or a script test that fails on `53d2bb281` and passes after its fix,
or by a run showing it is none, and its row in the input brought up to
date; the complete gate and boards of the batch that lands it.

Done: the four defects are fixed at their roots, each pinned by a case
that fails with the starting compiler and passes after, and their rows in
the review input say so. V1-04 was a defect after all: Microsoft's
`cl.exe` 19.44 and 19.50 split a two-eightbyte composite that reaches x7
in a variadic call between x7 and the stack, Clang's releases 19 to 23
do not and its development branch does, so refine follows `cl.exe`
(D5700), pinned by `backend plans/a Windows arm64 variadic composite
splits` and `abi/windows-arm64-variadic-split`, whose callees are assembly
and which failed at all four profiles on a Windows arm64 machine with the
starting compiler and passed after. Every Windows arm64 teardown is an
epilogue scope (V1-08, D5701); an x86-64 return to code refine did not
write clears the upper halves before its restores and teardown rather
than between `popq %rbp` and `ret` (V1-07, D5702); a CodeView field list
past 0xFF00 bytes continues by LF_INDEX and a member count past 65,535
saturates (V1-05, D5703). Looked for beside the instances: every arm64
`ret` the Windows backend writes now ends an epilogue scope, x86-64 has
no other epilogue, and the union and enumeration field lists take the
same continuation as the structure's. A finding met on the way and fixed
here: a focused `dev-test.sh` run of an ABI fixture for a Windows or
FreeBSD target named its lane without `--kind=abi`, or with
`--kind=runtime`, which then refused the fixture as an unknown case; the
note now names the kind for the fixture's class, and the Windows lane's
refusal says an ABI fixture needs `--kind=abi`.

**The batch.** Batch 32's gate 48787131235 passed on 8fae67164, its
figures recorded in ba1a052e2, and its boards run 48787136454 passed
every leg and timing pair.

### R22.82 — What the review of 2026-12-10 found in the driver and `refine dap`

Status: complete
Depends on: none

The review R22.81 describes found most of its driver defects in the
debug adapter. This item takes them, listed in
`roadmap/inputs/review-2026-12-10.md`:

- **The adapter's crashes and hangs.** `refine dap` has no exception
  boundary: a debugger that ends, a missing answer or an exhausted host
  escapes its serving loop, and its finish is skipped. `scopes` converts
  a frame id to `Natural` before validating it, so a large id is a
  `Constraint_Error`. Waiting for the debugger polls the editor's input,
  so pending editor bytes end an LLDB wait at once and make a GDB command
  spin. GDB runs in synchronous MI mode, so `pause` and `disconnect` sent
  while the program runs wait 60 seconds and fail. An LLDB frame that has
  begun to arrive is read with no deadline.
- **What a launch configuration can do.** A library path with a space
  breaks `set substitute-path`; a relative `cwd` is applied twice to a
  relative program; a launch that fails after the debugger started leaves
  the session refusing the next one; an editor's answer to a reverse
  request relayed from lldb-dap is dropped; frame ids alias across
  threads from level 100,000.
- **Windows' relay.** An adapter that exits at once holds `launch` for
  20 seconds and is reported as error 111; since D5679 the relay stands
  where the cited connection loop was, and the item checks what an
  adapter that exits at once now gives.
- **The driver and the commands.** `Report_Removed` reads one byte past
  an import that ends the file; the assembly-input scan takes `/*` in a
  line comment as a block comment, which hides a following `.incbin`;
  `refine version` runs `--describe` on every `refine-*` on `PATH` and
  discards it; with `refine` at prefix `/` its shipped commands are
  refused as unlocatable; a split command is located by any path that
  ends in its name and run before the name is checked; the `--describe`
  probe inherits the caller's `LANDIN_REFINE`, against D1486; an empty
  `PATH` element, or an unset `PATH`, is the current directory for tool
  lookup but not for `Programs_On_Path`, which itself abandons a
  directory at its first entry it cannot stat; the root anchor's
  duplicate descriptor reaches clang without `FD_CLOEXEC`.
- **Met by the triage.** L0010 suggests binding a call's results as
  `(i1, c1) := ...`, which L0308 then refuses, since results bind by
  name: the suggestion should be the form that is accepted,
  `(iterations: i1, converged: c1) := ...`.

Its two security defects are fixed already, by the answer to `Q-1107`:
a line feed in a launch `args` element no longer runs the rest as a GDB
command (V3-06, D5678), and a Windows adapter is no longer reached over
a loopback port any local process may connect to, chosen by a probe
closed before the adapter bound it (V3-01, D5679), but through a relay
that takes one connection and wants a token.

The triage reproduced every one of these it ran, on Linux with GDB and
on Windows 11 for the relay; the relay's half of the polling fault and
the prefix `/` were traced only. The adapter's fixes come with a session
under `compiler/tests/server/` or a native DAP case for each, on the
debugger each needs. Placed here so
that no phase gate waits for it; it depends on no other item.

Exit evidence: as R22.81's, for the defects this item takes.
Done: every defect the item takes is fixed, each row of
`roadmap/inputs/review-2026-12-10.md` saying how and what pins it. In
`refine dap` (D5721): GDB runs `mi-async on`, so `pause` and `disconnect`
are answered while the program runs (V3-05); a wait for the debugger's
answer watches the debugger alone, and an lldb-dap frame begun is read
within the answer's limit (V3-02, V3-10); a debugger that ends or falls
silent has the request that met it answered, is ended, and the editor is
sent `terminated`, the session going on to `disconnect` or launch again,
and anything else ends the adapter with status 1 after the same (V3-03);
a launch that fails once its debugger started, over GDB or lldb-dap,
ends it (V3-15); `scopes` refuses a frame id before taking it apart
(V3-04), and no frame at level 100,000 or deeper is listed (V3-22); the
library's path is one quoted word of `set substitute-path` (V3-07); a
relative `cwd` is made absolute once (V3-11); the editor's answer to an
lldb-dap request goes back under lldb-dap's number (V3-14); and
a Windows adapter that cannot start, or ends at once, fails `launch`
within a second, saying so in words where it was error 111 after 20
seconds, run on Windows 11 from WSL (V3-21). In the driver: a directive in a `/* */` comment is
still found (D5720, V3-08); an import of a removed module that ends the
file is refused, not read past (V3-09); `refine version` runs only the
shipped commands (V3-12); `refine` at the prefix `/` finds them in
`/libexec/landin` (V3-13); a contributed command is the program named
exactly `refine-NAME` (V3-16); `--describe` runs without the caller's
`LANDIN_REFINE` (V3-17); every tool and debugger lookup takes an empty
`PATH` element, or an unset `PATH`, for no directory, and the scan passes
an entry it cannot read (D5722, V3-18, V3-19); and every descriptor the
compiler's C duplicates is close-on-exec, `check.py`'s
`check_descriptors_close_on_exec` naming a bare `dup` (V3-20). L0010's
suggestion for names before a call's `:=` writes each after the result it
binds, `(RESULT: low, RESULT: high) := ...`, the form L0308 accepts.
Pinned by the dap suite's five new cases, `compiler/tests/dap/session.py`'s
faults over real GDB with `spin.ldn`, the commands suite's `the
dispatcher`, the driver case `assembly directives cannot hide`,
`negative/library-removed-import-ends-the-file`, four
`scripts/tests/test_cli_native.py` cases and the control
`DescriptorsCloseOnExec`; the faults, the native cases and the control
fail on the base and pass after.

**The batch.** Batch 32's gate 48787131235 passed on 8fae67164, its
figures recorded in ba1a052e2, and its boards run 48787136454 passed
every leg and timing pair.

### R22.83 — What the review of 2026-12-10 found in the numerical libraries

Status: complete
Depends on: none

The review R22.81 describes read `numeric/*` and `core/big` closely.
This item takes what it found there, listed in
`roadmap/inputs/review-2026-12-10.md`; the reproductions ran on
53d2bb281 at f64:

- **Wrong for whole classes of input.** `nelder_mead` in one variable
  divides its centroid by two: (x − 10)² from 8 with a step of 0.1
  reports 8.8 converged with value 1.44. `solve_bicgstab` never returns
  once `dot(r, r)` underflows or overflows, against its `limit`: the 2×2
  identity with b = [1e-170, 1e-170] did not return in 20 seconds.
  `complex.pow` takes pi without its low part on the negative real axis,
  so (−1)^1000 is (1, −1.22e-13), outside the 3.44 ulp the module states;
  adds an exponent's low parts to first order when they exceed 1, so
  i^(2^54) is 1.435 − 0.395i; and gives (infinity, NaN) for 2^2000 by infinity times 0 in
  `exp_times`. Weibull's density, log density and both tails are NaN once
  (x/scale)^shape overflows: at x = 1000, shape 200.
- **NaN, an infinity or a trap at the edges.** Naive Bayes with no smoothing and an
  empty class; an ODE's first step under `absolute = 0`; the normal
  distribution's log density, tails and quantile where an intermediate
  overflows; the uniform on an interval wider than the f64 range;
  Poisson's mass at a mean below 2^-1024; the multivariate normal's
  square and its f32 solve; `geometric_quantile` above its 2^62 search;
  `student_t_draw`'s gamma value in place of its logarithm; `big.root` on
  32-bit targets; `fractional.shift` at −2^31; the fixed-step and
  symplectic integrators over a long span.
- **What the documentation says.** `coefficient_test`, `simple_regression`
  with two equal xs and `moments_of`'s infinite mean disagree with their
  doc comments.

Each fix keeps the function's stated accuracy, by its oracle where the
module has one, and the same fault is looked for in the routines beside
it. R22.103 rewrites `numeric/complex`'s exponential for its cost; the
two items agree on `exp_times` before either changes it. Placed here so
that no phase gate waits for it; it depends on no other item.

Exit evidence: as R22.81's, for the defects this item takes, with each
module's firmware images within their limits.

Done: every finding of the review's numerical part this item took is
fixed, each with a check that the base's library fails, and the routines
beside each were read for the same fault. Nelder–Mead's centroid in one
variable is the best point (`optimize-edges`); the Krylov solvers scale
the system by a power of 2, bit for bit where `b` is near 1, and
BiCGSTAB stops at a breakdown on a fresh shadow (D5740,
`sparse-matrices`); `complex.pow` takes pi as a pair, turns by a large
low part exactly, and `exp_times` gives a zero, infinite or NaN factor as
itself (D5741, MPC's values for the review's inputs in `complex-pow`).
The continuous families keep z, deviation·z, −z²/2, the uniform's width
and Weibull's (x/lambda)^k from turning NaN where an intermediate leaves the
range (`distribution-continuous-symmetric` and `-exponential`, mpmath's
values); the Poisson and binomial deviance takes log x − log m where x /
m leaves it, and the quantile search reaches the count below `no_count`
(D5744, `distribution-discrete`); the multivariate normal sums half of
each z², solves a row whose x − mean overflows at half scale and gives minus infinity
once z leaves the width (`distribution-multivariate`); and Student's t
draw takes its chi-squared draw's logarithm where it underflows (D5746,
`distribution-draws-continuous`). A naive Bayes class of prior 0 is minus infinity
without smoothing too (D5742, `learn-bayes`); an adaptive integration's
first step measures a component with no scale at its trial point (D5745,
`ode-adaptive`), and the fixed-step and symplectic methods form a step's
end from halves where span·(step + 1) overflows (`ode-fixed`);
`big.root` takes a degree of at least the magnitude's bits as root 1, so
32 bits no longer trap (`big-integer-roots`); `fractional.shift` negates
its power as an i64 (`fractional-arithmetic`); and `coefficient_test`,
`simple_regression` of two equal xs and `moments_of`'s mean of finite
values whose sum overflows now do what their doc comments say (D5743,
`statistics-regression`, `statistics-moments`). The review input's rows
say so. R22.103's text records D5741's rule for its `complex.exp`
rewrite. The friction of a float literal deciding a generic routine's
width as `f32` is merged into `SR-1979`.

**The batch.** Batch 32's gate 48787131235 passed on 8fae67164, its
figures recorded in ba1a052e2, and its boards run 48787136454 passed
every leg and timing pair.

### R22.84 — What the review of 2026-12-10 found in the library

Status: complete
Depends on: none

The rest of the library's defects from the review R22.81 describes,
listed in `roadmap/inputs/review-2026-12-10.md`, most of them in the
Windows host's modules:

- **Windows processes and files.** A child that ends with a code of 2^31 or
  more, as any crashed child does, stops the parent with a conversion
  trap; `make_temporary`'s file inherits its directory's access, readable
  by every user; a spawn given no stream handles lets the child inherit
  every inheritable handle; `resolve` ends a host name at an embedded NUL,
  so `localhost<NUL>.invalid` is 127.0.0.1. Each
  of these four was reproduced on Windows 11. Beside them: command lines
  past about 16 K bytes are refused; the WTF-8 decoder accepts a surrogate
  pair written as two three-byte forms; `status_of(not_following)` calls
  every reparse point a link; `read_at` and `write_at` move the shared
  position between two calls; `close_directory` can record the wrong last
  error.
- **Windows sockets and events.** UDP `receive_from` fails `io_failed`
  after an ICMP port-unreachable; a handle associated with another loop's
  port hangs its caller; the events child wait relies on a job message
  Windows does not promise; an overlapped result is read through a closed
  handle; socket timeouts overflow for huge durations; `scope_of` hands
  `if_nametoindex` an unterminated zone and `address_of` ignores a
  record's length; `set_multicast_interface` with the wrong family differs
  from POSIX.
- **Everywhere.** `{:#0Nb}` puts its zeros before the `0b` prefix:
  `{:#010b}` of 5 is `000000b101`. `\b{start}` and its kin skip
  `unicode_unavailable` under `lean` and `smallest`. A DNS server given a
  numeric IPv6 zone never has its answer accepted, and a UDP name question
  has no overall deadline; `/etc/hosts` reads the tail of a line past 2,048
  bytes as a line; the static resolver's question id falls back to a
  constant. Darwin's and FreeBSD's `accept` loses its limit when the
  polled connection is gone. `core/args` lets an option and a positional
  share a name, matches short options a byte at a time, refuses an
  unreadable default only when the option is absent, and traps on a
  `depth` of `usize`'s largest value.

Two of the Windows defects were security defects and are fixed already,
under Q-1107's answer: a `make_temporary` file is its owner's alone
(D5699) and a spawn given no stream handles inherits none (D5698), each
pinned by a Windows fixture that fails before its fix. A third,
reproduced on Windows 11 too, is fixed beside them: `append` with
`truncate` opened without append, so another writer's bytes were
overwritten, and now reopens the truncated file with the appending
rights (V5-05, D5638), pinned by `runtime/file-append-truncate`.

The Windows fixes run on the Windows lanes, and a host behaviour the
review could not settle from the code, a volume root's doubled
separator among them, is settled by a run there first. Placed here so
that no phase gate waits for it; it depends on no other item.

Exit evidence: as R22.81's, for the defects this item takes.

Done: each of the 26 defects of the input this item took is fixed at its
cause, and each row says how and what pins it. In the Windows host: a
child's exit code is its bits as an `i32`, so a crashed child is
`exited` with a negative code, and a command line is limited by the
units it takes quoted rather than by twice its bytes
(`runtime/windows-spawn-edges`); WTF-8 refuses a surrogate pair written
as two three-byte forms, a socket record is read only as far as its
length, a zone of all sixteen bytes is refused rather than handed on
unterminated, and a socket's longest limit no longer overflows
(`runtime/windows-names-wide-and-records`); every datagram socket is
opened with Windows' report of an ICMP error to its next receive off
(`runtime/network-datagram-after-unreachable`); a handle another loop's
completion port has is refused rather than waited on for ever, the
process recording which port each handle is on (D5764,
`runtime/windows-events-handle-of-another-loop`); a reparse point is a
link only when its tag says so, `read_at` and `write_at` hold one lock
while they move the position (D5762), the events child wait asks the
child again when a job message does not come, a call whose handle the
provider closed does not ask its result through it, and
`close_directory` keeps the code of the call that failed. Everywhere: a
host name holding a NUL is `unknown_name` (`runtime/network-resolver`),
`{:#0Nb}` and `{:#0No}` put their zeros after the prefix
(`runtime/core-text-format-spec`), a braced word boundary needs the
Unicode tables (`runtime/regex-api`), `core/args` refuses an option and
a positional of one name and an unreadable default whether it is given
or not and reads a short option as a scalar (`runtime/args-refusals`),
and `args.chosen` takes the largest depth (`runtime/args-commands`); a
name server's zone by number matches its answers' zone by name (D5760),
a UDP question passes over eight strays at most (D5761,
`runtime/network-fake-names`), a hosts line past 2,048 bytes is not read
again from its middle, a static resolver without random bytes fails
rather than ask with a constant, Darwin's and FreeBSD's `accept` waits
for the rest of its limit when the connection it polled is gone, and a
multicast interface of the socket's other family is the system's choice
when unspecified and refused otherwise on every system (D5763,
`runtime/network-multicast`). Each pinning fixture fails with the
library of the item's base and passes with its own, on Linux or on a
Windows 11 x86-64 machine; the defects a fixture cannot make happen, a
race or a message Windows drops, are fixed as read and say so in their
rows. Not run: the Darwin, FreeBSD, Windows arm64 and firmware lanes
beyond `firmware_limits.py`, and `scaling.sh`, which the batch's gate
runs.

**The batch.** Batch 32's gate 48787131235 passed on 8fae67164, its
figures recorded in ba1a052e2, and its boards run 48787136454 passed
every leg and timing pair. Its first gate failed darwin-parity-2: Darwin
refuses `IPV6_MULTICAST_IF` 0, so `runtime/network-multicast` exited 5
there; the batch's fix leaves an unset IPv6 interface to the system on
Darwin (29695ff0e, checked on a Mac), and its second gate's stale
lowering corpus was recorded again (8fae67164).

### R22.85 — What the review of 2026-12-10 found in the project's tools

Status: complete
Depends on: none

The tools' defects from the review R22.81 describes, past the three
fixed at once (V6-01, D5657; V6-03; V6-04), listed in `roadmap/inputs/review-2026-12-10.md`:

- **The gate.** The aggregate's downloads of size, instruction and noise
  artifacts are `continue-on-error`, so a failed transfer records no
  unrecorded figure and no noise regression; keep's changed paths come
  from `git diff --name-only` with `core.quotePath` on, so a quoted path
  reaches no lane; `decide` ignores the `unreadable` sentinel and moved
  keys absent from the downloaded figures; measure-time pipes
  `dev-build.sh` into `tee` without `pipefail`.
- **Batches and items.** `batch drop` hard-resets whatever branch the
  batch's worktree has checked out; a rebuilt batch is pushed with a bare
  `+` and no fetch or lease first; "failed in timing alone" reads only the
  step's name; `start --adopt` and `--branch` accept `main` or an
  integration branch; reserving identities and `register_next`'s claim
  take no lock, and both write fixed `.tmp` names.
- **Runs and slots.** `run_logged.py --stop` and `--wait` trust a recorded
  pid that may have been reused; a leader that exits leaves its process
  group running and its limit cancelled; a heavy-job slot outlives its
  holder through an inherited descriptor; an interruption between the
  installer's two renames lets its exit trap delete both installs.

`evidence`'s waiver of the boards dispatch after `Gate: explanatory`
commits is the documented rule, main's push running the boards when the
declaration is wrong, but its refusal says it checks the gate key, which
it does not: the item makes the message say what the code tests.
A change to CI gates alone, as a batch of one. Placed here so that no
phase gate waits for it; it depends on no other item.

Exit evidence: as R22.81's, for the defects this item takes, each by a
script test.

Done: the sixteen tools' defects of the review's table it took, V6-02 and
V6-05 to V6-17, each fixed and held by a script test that fails on the
tree before its fix, and V6-18's refusal reworded; the input's rows say
which. The gate's aggregate fails on a lost transfer of its figures or
noise retries, keep reads changed paths NUL-separated, a moves record that
cannot be read or that the run's artifacts do not hold runs every lane
(D5804), and measure-time's build runs under `pipefail`. A failure is
timing alone only when the aggregate's verdict, now recorded in a `gate
verdict` annotation, names the timing jobs alone (D5800). `batch add` and
`drop` touch only the batch's own branch; a rebuilt batch replaces
GitHub's head only under a lease on a head it was rebuilt from (D5801);
`start` takes no shared branch; reservations and claims share one lock and
write their own temporary files. `run_logged.py` holds a pid to its start
time and ends the group a command leaves (D5802), a heavy-job slot held
past its holder stays its tree's (D5803), and the installer puts the
earlier install back when interrupted between its two moves. It takes
`SR-2534`'s part on `item.py run`'s printed wait, which now outlasts the
run's limit, and narrows `SR-2336`'s activation to what that row is about.

### R22.86 — Six small defects of the test lanes' and measurement scripts

Status: complete
Depends on: none

Scheduled by the register sweep of 2026-12-11, the register at its cap
of 60: six rows of size S whose cause and remedy are each one script's,
met by items that routed around them.

- `SR-3492`: `environments/cortex-m/run.py`'s `stop` gives QEMU two
  seconds after each signal, unscaled by the runner speed the lane
  measures, and reports an emulator slow to exit as the program's
  failure.
- `SR-3341`: `environments/cortex-m/test.py` prints its mocked runner
  speed into the gate's log and leaves `GITHUB_STEP_SUMMARY` pointing at
  a temporary file for every later control.
- `SR-3482`: `scripts/measure.py`'s `size` and `instructions` default
  `--jobs` to the processor count whatever the memory behind it, and
  report a compiler the kernel killed at the cap as "did not build".
- `SR-3483`: `compiler/tests/cross-lanes.json` misses
  `runtime/system-preferred-locale`, which starts itself by its own name
  as the four fixtures it lists do.
- `SR-2736`: `scripts/emit_manifest.py modes` keeps every emitted file
  until the run ends, 15 GB by most of its requests.
- `SR-2494`: `scripts/lapack_timing.py` and `scripts/dense_timing.py` pin
  their runs to a core without checking that nothing else holds it.

Each is fixed as its row's completion asks. None is a change to CI, the
toolchain or the rig, so the item joins a batch. Placed here so that no
phase gate waits for it; it depends on no other item. Size S.

Exit evidence: a script test for each of the six, failing at the base
where the defect can be shown without a host's load, and the named
fixture passing the RV64 cross lane under QEMU user emulation.

Done: all six defects fixed and their rows deleted (`SR-3492`, `SR-3341`,
`SR-3482`, `SR-3483`, `SR-2736`, `SR-2494`). `environments/cortex-m/run.py`'s
`stop` scales its SIGTERM and SIGKILL waits by `speed.factor()` (replayed on
`speed.py`'s recorded runners in `landin-items/R22.86/runs/replay-stop-wait`:
2.0 s at 0.51 s, 2.4 s at 0.78 s, 2.95 s at 0.96 s, capped at 5.0 s) and
reports a timeout as an emulator shutdown failure (`SR-3492`).
`environments/cortex-m/test.py`'s
`test_run_measures_the_runner_before_its_lanes` captures stdout and scopes
`GITHUB_STEP_SUMMARY` inside `patch.dict` (`SR-3341`). `scripts/measure.py`
bounds its default `--jobs` by available physical or cgroup memory (one per
2 GiB, up to processor count; replayed inside a real `run_logged.py`
21,384 MiB systemd scope in `landin-items/R22.86/runs/replay-measure-jobs`,
giving 10 jobs on 32 CPUs) and reports SIGKILL as likely out of memory
suggesting fewer `--jobs` (`SR-3482`). `compiler/tests/cross-lanes.json`
lists `runtime/system-preferred-locale` as a `needs_binfmt` expected host
failure for `qemu-aarch64` and `qemu-riscv64`, matching all four profiles
under `qemu-riscv64` on a host without a `riscv64` `binfmt_misc` handler
(`landin-items/R22.86/runs/rv64-locale`; none of the available local or
remote hosts has a `riscv64` handler registered, so no handler-backed pass
was obtained locally; the gate's `rv64-qemu` lane registers one), and
`check.py`'s `check_cross_lanes` now checks that self-starting runtime
fixtures are listed (`SR-3483`). `scripts/measure.py size` removes each
measured image and build report once measured unless `--keep-images` is
given, `environments/cortex-m/run.py` and `backend_corpus.py` add `--jobs`
(naming `LANDIN_CORTEX_JOBS`) and `--prune-passed` (recording `pruned: true`
in `result.json` while keeping failed programs untouched; nothing reads
`artifacts` back from disk), and `scripts/item.py finish` names existing
recorded `--output` directories left on disk (`SR-2736`).
`scripts/dense_timing.py` and `scripts/lapack_timing.py` sample the pinned
core and its SMT siblings before and between runs, refusing (or warning with
`--allow-busy`) when busy, picking an idle allowed core within process
affinity when `--core` is omitted, and noting on stderr when `/proc/stat` is
unavailable (`SR-2494`). New options are documented in `docs/measurement.md`,
`environments/cortex-m/README.md`, `compiler/tests/dense/README.md` and
`compiler/tests/lapack/README.md`. No new register rows filed. Gate
`48966378411` and boards `48967007209` passed on `batch-34` (`44da3e289`),
with `rv64-qemu` passing `runtime/system-preferred-locale` (644 of 735).

### R22.87 — Process, batching and records scripts

Status: complete
Depends on: none

Scheduled by the register sweep of 2026-12-11b to bring the register
well below its cap: three process, batching and records rows plus two
`docs/process.md` fixes that touch only `scripts/` and documentation,
and no CI, toolchain or rig paths.

- `SR-2336`: `scripts/item.py`'s `batch add`, `batch route` and
  `batch form` (measuring a member from the merge's first parent so a
  later member or sweep is not blamed for an earlier member's failure,
  `batch form --base`, and `scripts/gate_watch.py` listing
  timeout-cancelled jobs).
- `SR-2534`: `scripts/item.py`'s `merge-main`, `finish` (cleaning extra
  fix branches and worktrees and handling `OSError 39`), `start`
  refusing a completed name, `record` (accepting a local `Done:` commit
  and `--boards` on an ancestor), and `batch add` explanatory merge
  commits and two-state-file sync.
- `SR-3775`: `scripts/records.py` writing a completed records run into
  its record file and `stamp` working without a prebuilt `refine` of the
  stamped tree.
- `docs/process.md`: state that a routed or late fix runs the `--base`
  selectors before pushing (so a host-specific fix cannot leave
  `compiler/tests/lowering.ir` or other generated records stale, as met
  in batch 32), and fix the Mac check wording that directs a developer
  to `--host` where `--fixture` is needed (the documentation part of
  `SR-3240`, met by R22.104).

Each is fixed as its row's completion asks. None touches `.github/`,
`environments/pins.sh`, `flake.nix`, `flake.lock`,
`environments/boards/` or `compiler/tests/board/`, so the item joins a
batch. Placed here so that no phase gate waits for it; it depends on no
other item. Size M.

Exit evidence: script tests for each of the three rows (failing at the
base where reproducible without host load), and `python3 check.py` clean
on the `docs/process.md` updates.

Done: Fixed `scripts/item.py`, `scripts/gate_watch.py`, `scripts/records.py`,
`check.py`, `compiler/tests/records/README.md` and `docs/process.md`; deleted
`SR-3775`, narrowed `SR-2336` and `SR-2534` to their remaining unfixed parts
(`status: open`), and updated `SR-3240` for its settled `docs/process.md`
wording fix. `batch add` and `batch route`
now measure a member from its merge base with the batch / merge first parent,
pre-validate all operands before merging, allow re-recorded board records
(`environments/boards/*/record.json`, `ram-record.json`) in batches, handle
conflicted `check.py` during merges, mark explanatory-only member merges
`Gate: explanatory`, sync fast-forwarded member heads across both state
files, and refuse non-gate workflow runs in `batch route` with a pointer to
their log. `batch form` adds `--base`, refuses non-window `--target` values
and notes waiting `Promotion: maintainer` candidates; `gate_watch.py` lists
jobs cancelled without the whole run being cancelled in its closing
`failed jobs:` summary; `start` refuses names already in `done/`; `finish`
avoids `OSError 39` via dated `done/` paths, cleans landed extra fix branches
and worktrees, accepts a passed main gate on a descendant commit, and names
plain-branch cleanup; `gate` and `record` refresh runs on the pushed ancestor
with a local `Done:` commit and verify `--boards` run commits are ancestors
of HEAD; `resume` directs a started non-alone item to a batch. `records.py`
adds `update --from` (with optional `--stamp`, `--archive-earlier` and bound
refusal) and `stamp --build` (warning if `refine`'s revision differs from
`--commit`); `check.py` counts uncommitted working-tree `Kept:` edits and
raises two `docs/process.md` section budgets for the Mac `--fixture` and
routed-fix `--base` wording updates. Passed batch-35 gate 49008345650
and boards 49008350272 on cbf076f59735.

### R22.88 — Gate lane inputs, toolchain cache and boards dispatch reuse

Status: planned
Depends on: none

Scheduled by the register sweep of 2026-12-11b: four CI-scoped rows that
touch `.github/` or `environments/pins.sh` and therefore gate alone as a
batch of one. External prerequisite outside this repository: `SR-2895`
(an `aarch64-linux` `qemu-user`) and `SR-3663` (the pinned GNAT 16.1.0-1
and GPRbuild 26.0.0-1 archives) require adding those packages to the
separate `nix-packages` cache before the CI jobs can switch to them.

- `SR-2990`: `.github/gate-lanes.json` adding rules for the `fixes`
  suite's "every pinned fix compiles clean" and `spec.md` in the
  `bindings` lane, and `scripts/local_selection.py` selecting runtime
  fixtures importing a changed library module, working beside an ignored
  `box-runs/`, crediting fetched container runs and naming `--base`'s
  commit and age.
- `SR-2694`: `.github/workflows/gate.yml`'s `documents` job caching
  `.scratch/check-grammar-corpus.json` (or parallelizing corpus
  derivation), boards dispatches sharing a debug compiler across
  determinism shards, and `item.py push --boards` skipping dispatch when
  the tree's boards would be reused.
- `SR-3663`: `environments/pins.sh` and the gate jobs taking the pinned
  GNAT 16.1.0-1 and GPRbuild 26.0.0-1 archives from the project's
  `nix-packages` cache by digest, with `LANDIN_RELEASES` only as a
  fallback.
- `SR-2895`: `aarch64-linux` `qemu-user` in the `nix-packages` cache for
  `measure-time-linux-arm64`, byte-identical image pairs skipped in
  `measure-time`, and the noise aggregate counting only each job's
  latest attempt rather than superseded attempts' artifacts.

Each is fixed as its row's completion asks. Because it changes CI and
toolchain files, this item gates alone as a batch of one. Placed here so
that no phase gate waits for it; it depends on no other roadmap item
(only on the `nix-packages` cache additions noted above). Size M.

Exit evidence: script tests in `test_local_selection.py`,
`test_gate_inputs.py`, `test_noise.py` and `test_item.py`, and a passed
push gate and boards dispatch exercising the cached toolchain fetch,
`documents` cache, `measure-time-linux-arm64` counter and noise
aggregate.

### R22.89 — Firmware limits, corpus harness, scaling margin and fixture recording

Status: complete
Depends on: none

Scheduled by the register sweep of 2026-12-11b (split from R22.87 so
each item stays a coherent size M): four local test, firmware-harness
and measurement script rows that touch only `scripts/`,
`environments/cortex-m/`, `compiler/tests/` and documentation, and no
CI, toolchain or rig paths.

- `SR-2746`: `scripts/firmware_limits.py` allowing `--case` with
  `--base` and following library changes to every firmware fixture whose
  import closure reaches them.
- `SR-2892`: RV32 QEMU corpus sessions guarding the 4 KiB stack without
  sending every stack access through QEMU's watched-page slow path, and
  scaling the Xtensa corpus guest limit as D5254 scales Cortex-M's.
- `SR-3303`: `./scripts/dev-test.sh --record=CLASS/NAME` recording a
  runtime fixture's `run_expect` file (`output.txt`) or refusing with
  the command to record it, documented in `compiler/tests/README.md`.
- `SR-3774`: `scripts/scaling.sh`'s "lent fields at speed" check, whose
  ratio (2.40 to 2.56 against a 2.5 bound) has no margin on base or
  changed trees.

Each is fixed as its row's completion asks. None touches `.github/`,
`environments/pins.sh`, `flake.nix`, `flake.lock`,
`environments/boards/` or `compiler/tests/board/`, so the item joins a
batch. Placed here so that no phase gate waits for it; it depends on no
other item. Size M.

Exit evidence: script tests for each of the four rows (failing at the
base where reproducible without host load), `firmware_limits.py --base`
selecting library-reaching fixtures, the RV32 watchpoint loop timed
again against D4387's figures, and `scaling.sh` passing with margin.

Done: `SR-2892`, `SR-3303` and `SR-3774` settled and deleted; SR-2746
settled for R22.89's parts and kept open for its remaining standing parts
(prose sizes in `corpus.json`, firmware size sensitivity docs and base-size
comparison, runtime fixture expectations selecting firmware corpus lanes,
RV32 `speed/all` before push, and Xtensa `landin-fhs`/memory-bounded jobs).
`scripts/firmware_limits.py` accepts `--case` with `--base`, narrows
library `.ldn` changes to executing fixtures whose transitive import
closure reaches the changed module (selecting `runtime/core-text-parts`
and `runtime/unicode-case-scalars` on `core/text` and `strings/unicode`
changes and narrowing `numeric/distribution` to 29 fixtures), detects
unregistered new fixtures naming `add_fixture.py`, warns when removing a
stale reference `profile_limit` would uncover overflowing lanes, and falls
back to `~/.cache/landin/cortex-m`. RV32 corpus sessions
(`environments/cortex-m/backend.py`) run unwatched first with guard-paint
checks in `parked_continue`, before timeout reporting, and before the
oracle, re-running with the hardware write watchpoint only when the guard
paint changed: the 2,000,000-iteration loop at `none/off` drops from
0.744 s to 0.072 s on `rv32imc` (10.3x) and 0.742 s to 0.073 s on
`rv32imac` (10.2x), matching D4387, while
`runtime/r420-map-failure-rollback` on `esp32c3` still reports
`selected-stack-limit`; `environments/xtensa/corpus.py` and `remote.py`
measure `speed.py` with locked tools and scale `GUEST_LIMIT` (20 s) by the
same D5254 factor (Xtensa's `optimize-differences` and
`optimize-least-squares` on ESP32-S3 at 17.5-18.9 s get the D5254 factor
rather than being shrunk further). `--record=runtime/NAME` builds and runs
runtime fixtures with `run_expect` on the host and rewrites their
recorded output when metadata holds (replayed cleanly on `runtime/fizzbuzz`
and `runtime/measure-library-linalg`), refusing ABI `run_expect` with
`--fixture=abi/NAME`, documented in `compiler/tests/README.md`.
`lent fields at speed` was measured at 1.88x (500->1000), 2.24x
(1000->2000), 2.37-2.48x (2000->4000, crossing L3 cache at 119->217 MiB
over the inlined 134k-line routine), and 2.26-2.30x (4000->16000, non-quadratic):
`scripts/scaling.py` now interleaves `(smaller, larger)` pairs on repeats
and keeps the general time and memory doubling bounds at 2.5x while giving
`lent fields at speed` a per-family 2.8x time bound; `scripts/scaling.sh`
passed all families and `image_bounds.py` with zero repeats. Held by unit
tests in `test_firmware_limits.py`, `environments/cortex-m/test.py`,
`test_xtensa_backend.py`, `test_scaling.py`, `fixture execution/a report
is recorded by name`, complete `script_tests.py`, `python3 check.py`,
and batch-35 gate 49008345650 and boards 49008350272 on cbf076f59735.

### R22.90 — The library's first costs

Status: complete
Depends on: R22.80

The costs at the head of R22.80's ranked list, and, wherever they rank,
the two that keep library programs off Cortex-M0's 32 KiB reference:
`SR-1929`'s `core/big` programs that both multiply and divide,
`SR-1968`'s lean `core/regex` program of one pattern and one search, and
`SR-1950`'s `f32` trigonometry, which reduces in `f64` and so links about
8 KiB of double soft float on Cortex-M0 (the register sweep of
2026-11-28b).

Exit evidence: each cost taken measured lower than its R22.80 baseline,
and no other workload over its own; `SR-1929`'s fixtures fitting the
reference at `size/auto` with their profile limits removed, and
`SR-1968`'s program measured again with its sizes recorded; `SR-1950`'s
routines reducing in `f32` or integers with their error unchanged and
their Cortex-M0 size measured before and after.

Done: five costs at the head of R22.80's list, each measured lower on a
rented CCX33 and on the arm64 workstation's Cortex-X925, as multiples of
the reference before and after (x86-64; arm64). `complex.multiply` (723
to 53; 102 to 39) and `divide` (86 to 10; 21 to 9.1) test the operands'
range once and form each part from exact product errors (D4138, D4139),
their error unchanged. Student's t quantile (151 to 19; 100 to 13) starts
from a closed form (D4141) and keeps the far tail's leading term in
logarithms (D4142), 4 and 5.4 units from one degree of freedom up; below
one degree the stated bound was 18.3 units where the routines reached 16
and 32, and the doc comments now state 16 and 32. `bits.read_u32` (128 to
56; 28 to 9.6) checks once and combines bytes by constant shifts (D4144).
Regular expression compilation (120 to 24; 149 to 21 against RE2) lays a
DFA cache out on first use (D4148). `big.gcd` (110 to 7.5; 84 to 13) is
Lehmer's (D4151). Of the three Cortex-M0 rows: `SR-1929`'s fixtures fit
the 32 KiB reference at `size/auto` with schoolbook multiplication and
Euclid's gcd on firmware (D4152) and routines that call only what their
results need (D4153), the rationals split by area; `SR-1968`'s program,
with the engines now chosen through the options and `regex.smallest()`
the Pike VM alone (D4147), is 113,424 bytes at `size/auto`, 139,624
`lean` before, a third of it container routines instantiated once per
item type; `SR-1950`'s `f32` sine, cosine and tangent reduce in integers
and evaluate in `f32` (D4155), measured on every input against MPFR,
tangent 0.80 units to 0.51, and `math.sin` at `f32` is 6,968 bytes on
Cortex-M0 at `size/auto`, 18,996 before. Three compiler defects met on the
way are fixed: Thumb-1's boolean selection let a literal pool turn a false
into the join's address (D4154, `runtime/truth-values-survive-a-literal-pool`),
which had miscompiled nine corpus programs; Cortex-M shifted 64-bit
values by a constant through the variable sequence (D4149,
`runtime/wide-shifts-by-constants`), which had put `math-tangent` past
32 KiB; and arm64 moved a narrowed constant shift for nothing (D4156,
`runtime/narrowed-shift-values`). On arm64 the `f32` trigonometry's
integer chain still takes 30% more cycles in a loop of cosines and
`complex-exp-f32` 4%, while `math-sin-f32` is 16% faster and every x86-64
figure faster; what remains is `SR-2756`'s high product and bit cast.
`text-parse-f64` on arm64 moves 11% with placement alone, `SR-2543`'s
address slot; R22.90's CCX33 run timed the map operations at about twice
R22.80's with khash unchanged, which no A/B here reproduces (`SR-2760`).
`pidigits` executes up to 0.84% more instructions on RV64, the cost of
`core/big`'s shared loops, declared with the baselines. The STM32H753's
boot and RAM records were taken again on the rig, every other board
matching. The CCX33 lived from 21:05:41Z to 21:18:39Z on 2026-12-02 and
the project held no server or key after it. Fixed on the way: `paseo
run` from inside an agent takes the caller's directory while
`PASEO_AGENT_ID` is set, which the launch form now unsets; the background
hook's refusal names the part it refuses; `library_costs.py --reps` fixes
R. Unicode normalization and `big`'s decimal text are R22.91 and R22.92.

Landed in batch-16, alone since its hardware records gate alone, on gate
47035278069 and boards 47035286937, its second push. The first push's
gate and boards failed on two of R22.90's own: `measure.py time` refused
`library-numbers`, whose `complex-exp-f32` D4155 rounds otherwise than
the base, and now times such a pair and names both results
(269c03974); `test_records_native` quoted the `f32` tangent line D4155
removed, and now edits `sin_f32` against `atan_f32` (af84203a5). The
batch recorded Darwin's and FreeBSD's sizes from the gate and 168 Cortex-M
boards' cycle figures from the boards, all fewer (8e39f3c01).

### R22.91 — Unicode normalization's cost

Status: complete
Depends on: R22.80

Split off by R22.90, which took the head of R22.80's ranked list but for
this and R22.92: `unicode-nfc` is 66 times ICU's `normalizeUTF8` on
x86-64 and 54 on arm64, and `unicode-nfd` 22 and 17, about 0.36 s and
0.16 s a MiB, not yet measured apart.

Exit evidence: the two operations measured apart and then lower than
their R22.80 baselines, their results unchanged against the normalization
fixtures, and no other workload over its own.

Done: measured apart, the cost was the reader's, not the emitted code's:
it decoded a scalar and looked up its decomposition and combining class
for every question asked of it, about eight times a scalar in NFC, whose
stretches it also walked twice, and `entry_of` stepped through every bit
of a block's mask below a scalar. The reader now keeps the scalar it
yields next with its class, the run probes walk a copy of it, a stretch is
walked again only when a mark was left uncombined, and a starter below
the generated `composite_starter_least` is not looked up as a composite's
second (D5194). On x86-64 the 1 MiB text took 3.35 G instructions to NFC
and 1.28 G to NFD and takes 0.76 G and 0.42 G, every other operation of
the text part within 0.01% of its count but case mapping's, 2% fewer, and
on the development host, loaded, their times fell 76% and 75%; the
rented CCX33 R22.80 timed on was held by another item. On the arm64
workstation's Cortex-X925, R22.80's machine for arm64, `unicode-nfc` went
from 197.5 to 45.6 ms, 49.4 to 12.2 times ICU (R22.80's baseline 53.9),
and `unicode-nfd` from 72.2 to 22.8 ms, 15.5 to 5.1 times (17.2), each
tree timed twice by one compiler, and no other operation of the text part
took longer than 1% over its own; case mapping, which shares `entry_of`,
is 1.6% faster. Every form's results are unchanged: the normalization and
caseless conformance fixtures and `runtime/measure-library-text`'s
checksums pass on Linux x86-64, arm64 and RV64 under QEMU, Windows x86-64
with both linkers and macOS arm64. The two fixtures that normalize on
firmware, `runtime/unicode-normalization-canonical` and
`runtime/unicode-caseless-canonical`, are 38 to 388 bytes smaller at every
Cortex-M0 and RV32 profile that fits, and 32 bytes larger on Cortex-M0 at
none/off, which their limits already record. A run of ASCII copied whole
was declined: 7% more off NFC for 1.3 KB of firmware image, past the
32 KiB reference.

Landed in batch-24 with R22.91, R22.99, the roadmap text of 2026-12-08,
the register sweep of 2026-12-08, the batch pipeline, the gate's reuse of
a kept pass and the first push's local checks, on gate 48207019306 on
f028705ab and boards 48194972455 on 25d250222, over main 0eaec5015.
Its first gate, 48180083838 on 5b2bfe4ca, failed in `cortex-m-programs`
alone: the freestanding lane built `library-shared-dense` at none/off,
6,464 bytes past Cortex-M0's 32 KiB, a limit the corpus recorded and the
lane's own list did not, fixed in 7e667bc9b; the first push's
`firmware_limits.py` now judges that lane too. Gate 48194955891 on
25d250222 passed, and its sizes and counts are recorded in 6421fcee4;
f028705ab lets a pass whose kept jobs GitHub lists by their unexpanded
matrix names count for reuse. Boards 48180104658 and 48194972455, every
leg of which passed, failed only in `measure-time` on Linux x86-64:
`library-linalg` at `x86-64-v1` and `-v2`, up to 6.8 times the base at
`none`, 8.3 at `size` and 12.9 at `speed`, and `library-methods` at
`speed` there, up to 1.17, each within Q-966's accepted timing. No board
cycle moved.

### R22.92 — `big`'s decimal text

Status: complete
Depends on: R22.80

Split off by R22.90: `big-decimal`, the decimal text of a 65,536-bit
integer, is 35 times GMP's `mpz_get_str` on x86-64 and 69 on arm64, being
quadratic, a pass dividing by 10^9 for every nine digits, where a
divide-and-conquer conversion is subquadratic. It takes `SR-1928` (the
register sweep of 2026-12-03): the conversion stands on a subquadratic division,
Burnikel and Ziegler's or Newton's reciprocal, each above a threshold
timed as the multiplication's were, with the `big-limbs-products`
fixture's shapes extended past the new thresholds.

Exit evidence: `SR-1928`'s completion; `big-decimal` measured lower than its R22.80 baseline,
its text unchanged against `scripts/big_oracle.py`, the `core/big`
fixtures still fitting Cortex-M0 where R22.90 left them, and no other
workload over its own.

Done: on hosted targets `limbs.divide` takes Burnikel and Ziegler's
recursion where the divisor and the quotient reach 16 limbs, and decimal
text of 20 limbs or more is written by halves over it, dividing by
10^(9 2^j) squared into the caller's scratch, whose length the new
`limbs.decimal_scratch` states (D4400); firmware keeps Algorithm D and the
nine-digit passes. Measured as R22.80's costs, `big-decimal` went from
34.8 to 9.7 times GMP on a rented CCX33 and from 68.7 to 10.2 on the arm64
workstation's Cortex-X925, its digits agreeing with GMP's; `big-divide`
went from 22.7 to 8.6 and from 23.4 to 8.2, and no other operation of the
numbers part took longer than its R22.80 time. The
thresholds were timed on an x86-64 host and an Apple arm64 laptop.
`runtime/big-limbs-products`, generated by `scripts/big_oracle.py`, now
holds quotients on either side of 16 limbs and decimal texts of 19 to 160
limbs; it and every other `core/big` fixture still fit Cortex-M0 where
R22.90 left them, the division fixtures' images unchanged and the text
fixtures' within 104 bytes, from the source lines their checks name.

Landed in batch-20 with sixteen other items, the R16 and R22 round plans
and the register sweep of 2026-12-05, on gate 47675496793 and boards
47675506844, whose legs were those of boards 47628644934 on the same
board identity and whose `measure-time-linux-x86-64` passed on its
second attempt, the first having timed one pair, x86-64-v3 size-all
k-nucleotide, at 1.28 on an image byte-identical to one timed at 0.99;
every board's RAM and boot records were re-recorded on the merged tree
first. Its first gate, 47628643796, failed only `scaling`: R16.64's
`Landin.IR.Origins` and `In_Place` and R16.71's `Loop_Vectors` took time
quadratic in a routine's size at speed, fixed by R16.64 in bc18a8b9f and
3689cf698 with no emitted byte changed. Its second boards run,
47662032318, timed x86-64-v3 n-body 2.9 times slower: a routine that
writes a YMM register cleared the upper halves only after its first
32-byte instruction, so R16.71's vector copy returned with them dirty,
fixed in ac4f1299f. Size and instruction baselines were recorded from
the gates.

### R22.93 — `core/big`'s power modulo by Montgomery's reduction

Status: complete
Depends on: R22.80

Planned by the round of 2026-12-05, which timed `core/big` against GMP and
`numeric/dense` against OpenBLAS again and each candidate fix beside them
(`compiler/tests/measure/library-costs.md`, its section of that day).
`big-power-modulo`, a 1,024-bit power modulo a 1,024-bit odd modulus, is
13.7 times GMP's `mpz_powm` on x86-64 and 16.6 on arm64.
`big.power_modulo` reduces every product by Knuth's division, squares
through the general product and takes the exponent a bit at a time,
where GMP reduces by Montgomery's REDC, squares by a routine of its own
and slides a window over the exponent. The round's prototype of the three
for an odd modulus, an even one keeping the division, took the
operation's time 57% lower on x86-64, to 6.0 times GMP's, and 56% on
arm64, to 7.3 times,
its results unchanged; Montgomery's reduction and the window alone gave
48%. With R22.98's kernels beside it the operation reached 3.1 times
GMP's. Firmware keeps the division where the routines would not fit
Cortex-M0, as D4152 keeps Euclid's gcd there.

Exit evidence: `big-power-modulo` measured lower than its R22.80 baseline
on both hosts, its results unchanged against `scripts/big_oracle.py` with
records for even moduli and for exponents at each window width's edges,
the `core/big` fixtures still fitting Cortex-M0 where R22.90 left them,
and no other workload over its own.

Done: on hosted targets `big.power_modulo` takes an odd modulus of two
limbs or more in Montgomery's form, every product reduced by REDC, a
square below 48 limbs formed by its own routine, and the exponent taken
in windows of up to five bits over a table of odd powers; an even
modulus, one of a single limb and every modulus on firmware keep the
division (D4860). Timed against the base tree's compiler, twice each on
one core, `big-power-modulo` took 0.36 of its time on a rented CCX33,
18.3 times GMP's to 6.6, and 0.38 on the arm64 workstation, 16.1 to 6.3;
no other operation of the `numbers` part moved by more than 3 per cent,
and every run agreed with GMP. The new `big-integer-power-modulo` holds
the method to Python's at each window width's edges, for even moduli and
for moduli of 17 to 64 limbs drawn in the program, either side of the
squaring's Karatsuba threshold. The round's prototype needed an arena of
twice the 4 KiB a record has; the table, accumulator and product now share
one block and the result takes the reduced base's. `big-integer-modular`
is as it was and still executes on Cortex-M0 at the size profiles, 28,336
bytes at size/auto, firmware's division adding about 200 bytes behind its
own routine; the new fixture executes there at the same profiles.

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R22.94 — `numeric/dense`'s matrix-vector loops

Status: complete
Depends on: R22.80

Planned by the round of 2026-12-05. `numeric/dense`'s reductions spend their
time in its level-2 loops rather than its product: `dense.multiply_vector`
is 67% of `dense-singular-values-f64`'s instructions, the matrix-vector
products 66% of `dense-symmetric-eigenvalues-f64`'s and 46% of
`dense-cholesky-f64`'s, at 22 instructions a multiply-add, three of them
range checks and two overflow checks of indices the views already bound.
The round's prototype put `multiply_vector`'s two loops in `unchecked`:
singular values 12% less time on x86-64, Cholesky 13%, the symmetric
eigenvalues 8% and their vectors 6%, but on arm64 only 1% to 3%. The other level-2 loops,
`multiply_symmetric_vector`, `multiply_triangular_vector`, `reflect_left`,
`add_scaled` and `reflect_rows`, take the same and were not measured. It
takes `SR-2493`: the products step several columns at a time and the
symmetric rank-k updates are blocked over `dense.multiply`. What remains,
about ten instructions a multiply-add with the steps kept in the frame,
is R16.65's.

Exit evidence: `SR-2493`'s completion; `dense-singular-values-f64`,
`dense-symmetric-eigenvalues-f64`, `dense-symmetric-eigen-f64`,
`dense-cholesky-f64` and `dense-least-squares-f64` measured lower than
their R22.80 baselines on both hosts, the `dense-lapack-*` and
`dense-blas-level-2` fixtures passing on every target their namespace
admits, and no other workload over its own.

Done: `numeric/dense`'s second-level loops, `multiply_vector`,
`multiply_symmetric_vector`, the triangular product and solve, the rank-one
updates, `dot`, `add_scaled`, the Schur iteration's `reflect_rows` and
Cholesky's diagonal-block subtraction, check once a call that each view lies
within its storage and index it `unchecked` (D4920); `multiply_vector` takes
four rows a pass along rows on hosted targets, one on firmware to keep
`library-shared-dense` within RV32's 32 KiB, and `dot` sums in a local rather than in its
result, which the backend kept in the frame. Every result is the same to the
bit. Instructions on Zen 2: `dense-singular-values-f64` 27.6% fewer,
`-symmetric-eigenvalues-f64` 28.1%, `-symmetric-eigen-f64` 18.9%,
`-least-squares-f64` 27.3%, `-cholesky-f64` 8.4%, `-qr-f64` 21.7%,
`-eigenvalues-f64` 13.0%, LU's 6.8%. Timed against the item's base, paired on
one core: those five 18.7%, 25.7%, 17.8%, 18.9% and 8.7% less time on x86-64
(EPYC Milan) and 17.6%, 8.4%, 11.1%, 18.1% and 10.2% less on arm64
(Cortex-X925), every other workload lower or within 1.4%; the n=1000 drivers
are measured again in `compiler/tests/lapack/README.md`, the symmetric
eigenvalues 30% and pivoted QR 41% faster. `SR-2493` is taken: the products
step several rows at a time where that measured faster, two and four columns
a pass did not, since the backend runs the one-column loop two elements a
step, and `multiply_symmetric_vector` stays at two columns, four gaining 1.2%
of instructions with its values spilled; the symmetric rank-k updates are
not blocked, as that needs a scratch they do not take, asked as Q-890 with
the signatures kept by default. What remains, the steps and storage reloaded
from the frame, is R16.65's.

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R22.95 — `numeric/dense`'s triangular solves by blocks

Status: complete
Depends on: R22.80

Planned by the round of 2026-12-05. LU's two triangular solves are 36% of
`dense-lu-solve-f64`'s instructions and 35% of the `f32` one's: a column
at a time, each a dot product along a row of the column-ordered factor.
The round's prototype solved diagonal blocks of 16 by the existing solve
and updated the rows below through `dense.multiply` with the scratch LU
already holds: `dense-lu-solve-f64` 16% less time on x86-64 and the `f32`
one 11%, and 17% beside R22.96's kernel; on arm64 17% and 13%. A solve by columns, the
other order, took 13% more instructions and was dropped. The same blocked
solve serves `dense.solve_triangular` on a matrix of right-hand sides and
Cholesky's solve.

Exit evidence: `dense-lu-solve-f64` and `dense-lu-solve-f32` measured
lower than their R22.80 baselines on both hosts, the `dense-lapack-*` LU
and triangular fixtures and `dense-blas-level-3-f32` and `-f64` passing on
every target their namespace admits, and no other workload over its own.

Done: `dense.factor_lu` solves its triangle by diagonal blocks of 16,
each by substitution, the rows below through `dense.multiply` with the
scratch the factorization already holds (`solve_lower_by_blocks` in
`numeric/dense/lu.ldn`); blocks of 8 and 32 cost 3% and 4% more
instructions. `dense-lu-solve-f64` and `-f32` run 12.6% fewer
instructions, and timed against the item's base, paired on one core,
20.7% and 18.3% less time on x86-64 (EPYC Milan) and 16.7% and 13.7%
less on arm64 (Cortex-X925); the other nine `dense-*` workloads moved by
at most 0.5%, every result the same but `-f32`'s ninth digit. The
public solves, `dense.solve_triangular`, `solve_lu`,
`solve_lu_transposed` and `solve_cholesky`, take no scratch and still
substitute a column at a time, as Q-880's default keeps them. The
product's defect for a `row_block` not a multiple of `register_rows`,
R22.97's, is not reached: those are 128 and 4 here. What remains of the
substitution, 18% of `dense-lu-solve-f64`, is a checked loop;
`unchecked` took a further 6% of instructions, R22.94's kind of change.

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R22.96 — `numeric/dense`'s kernel in vector blocks for each level

Status: complete
Depends on: R22.80

Planned by the round of 2026-12-05 on Q-767's default, after the
maintainer's word that the language uses vector instructions (Q-765).
`dense-multiply-f64` is 5.3 times `cblas_dgemm` on x86-64 and
`dense-multiply-f32` 9.6 times `cblas_sgemm`. The product is packed and
blocked as OpenBLAS's is, and its 4 by 2 kernel is scalar, 37
instructions for eight multiply-adds at every level, where OpenBLAS's
does 48 in about 20 with AVX2's fused multiply-add. The round's prototype
wrote eight of the kernel's steps as one straight-line `assembler.block`
for each level, SSE2 at `x86-64-v1`, AVX2 and fused multiply-add at
`x86-64-v3` and NEON on arm64, selected by `fixed if`, the loop staying in
Landin and the ordinary kernel kept for every other target: the `f64`
product's time 20% lower at the default level and 37% at `x86-64-v3`,
4.2 and 3.3 times OpenBLAS's, the `f32` product's 35% and 42%, LU,
Cholesky and QR 3% to 5% and 8% to 10% through it; on arm64 the `f64`
product 14% and the `f32` 24% lower, 2.6 and 4.4 times OpenBLAS's. The singular values and the general eigenvalues
ran 2% to 3% slower with it, at the edge of the run's noise, which the
item measures again. `SR-1978`'s vector half is R16.53's; this item
gives `scripts/library_costs.py` a `--level` that its results record, so
a level's gain is measured as the default's is.

Exit evidence: `dense-multiply-f64` and
`dense-multiply-f32` measured lower than their R22.80 baselines at the
default level and at `x86-64-v3` on x86-64 and on arm64, the product timed
with `scripts/dense_timing.py`; the `dense-blas-level-3-*` and
`dense-lapack-*` fixtures passing at `x86-64-v1` and `x86-64-v3`, on arm64
and on the targets that keep the ordinary kernel; and no other workload
over its own.

Done: Q-767 answered, its option 2 with a switch beside it, as D4900:
eight depth steps of the product's 4 by 2 kernel as one straight-line
`assembler.block` for each x86-64 level, SSE2 at the baseline and AVX's
32-byte registers from `x86-64-v3`, in `kernel_blocks` beside the
unchanged `kernel` and taken from a depth of 32, and the library's build
option `assembly_kernels`, whose `--option=assembly_kernels=false` builds
the ordinary loop alone. The round's prototype, partial sums and fused
multiply-adds, changed results' last bits per target, and
`runtime/optimize-least-squares`, `-narrow` and `-differences`, which hold
every target to one count of evaluations, failed with it; the blocks keep
the loop's arithmetic exactly, every product rounded before its add, so
every recorded output stands, and Q-885 asks whether a kernel may trade
those bits for speed. On a CCX33 the `f64` product at n=1000 took 0.157 s
with the blocks and 0.195 s without at the baseline, 0.136 s and 0.198 s
at `x86-64-v3`, OpenBLAS 0.039 s; `dense-multiply-f64` 0.83 and 0.73 of
its time without them, `-f32` 0.70 at both, LU, Cholesky and QR 0.90 to
0.96, and no operation of `linalg` or `methods` over its own once the
general eigenvalues, 1.03 to 1.05 with the blocks at every depth, had the
least depth of 32. On arm64 NEON's exact block was no faster than the
loop, 0.122 s against 0.116 s on a Cortex-X925, and is left out, so
arm64's gain this item's evidence asks for waits on Q-885's answer or on
R22.97. `library_costs.py` and `dense_timing.py` gained `--level` and
`--option`, recorded in their results; the level 3 BLAS fixtures run at
`x86-64-v3` too, and `fixture execution/the library's assembly kernels
can be switched off` holds the switch to removing the blocks and runs the
program without them.

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R22.97 — `numeric/dense`'s product on vector arrays

Status: complete
Depends on: R22.80

Planned by the round of 2026-12-05 on Q-766's default, which its answer
kept with a build option that turns the routines off. R22.96's blocks are
straight-line, so the kernel's sums cross each block through memory,
about 40% of what remains of the `x86-64-v3` product, and a 4 by 2 block
of sums fills two of AVX2's registers where OpenBLAS keeps a 12 by 4
block in twelve. Written on D240's arrays, `[4]f64` sums with the fused
multiply-add and the loads Q-766 adds, the kernel is one ordinary Landin
routine for every target, its shape chosen per level by `fixed if`, and
R22.96's blocks leave as Q-767's default says. R16's round measured the
bound by hand on refine's own product at n=1000: a 12 by 4 kernel with
fused multiply-add at `x86-64-v3` took 0.057 s against OpenBLAS's 0.049 s,
where the scalar one takes 0.325 s. A shape's `row_block` must be a
multiple of its `register_rows`, or the unchecked packing writes past its
block and the product is silently wrong, as a 12-row shape with a block
of 128 was; the item derives the one from the other. It takes `SR-1978`,
the vector instructions the product still lacks.

Exit evidence: Q-766's routines with fixtures comparing them with their
plain bodies on every target, and a build option, as R22.96's
`assembly_kernels` is, that builds them and their callers from those
plain bodies; `dense-multiply-f64` and `-f32` measured
lower than R22.96's on both hosts at the default level and `x86-64-v3`;
R22.96's blocks removed; and no other workload over its own.

Done: Q-766 answered, its option 1 with a switch beside it, as D4980:
`core/mem` gains `load_each`, `store_each` and `vector_bytes`, `core/math`
`fma_each`, and `core/mem`'s `option library_kernels` replaces
`assembly_kernels` as the library's one switch. `load_each` and
`store_each` check the last index once and move the array through a view
of the slice, which `Landin.IR.Vector_Slots` now turns into one vector
access (D4982); against their loops, a load, an add and a store of
`[4]f64` took 0.60 of the loops' time at x86-64's baseline, 0.28 at
`x86-64-v3` and 0.89 on arm64, so both are kept. `fma_each` is its loop on
every target: under Q-885's default no library kernel fuses, and its
lanewise form, an IR operation nothing else reaches, was not built. The
product (D4981) keeps its sums in eight arrays of the level's lanes, two
of rows by four columns, reads the packed sliver of `a` as whole
`[lanes]item` arrays through one checked view, adds each product rounded,
so every result's bits are the scalar kernel's on every target and Q-885's
default holds, and updates a whole block of `c` from the registers;
R22.96's blocks are removed (D4900 superseded). The row-block defect the
round met is fixed: a block of `a` is `row_block` rounded down to a whole
number of the kernel's rows, `rows_block`. Two defects found on the way
are fixed: at `x86-64-v3` refine wrote scalar SSE instructions beside YMM
values, and a kernel loop's legacy `movsd` waited on a YMM register's
whole value, 10.8 s against 0.18 s on a Zen 2 core, so every SSE form
selection writes is now its VEX form at a level with AVX (D4983); and a
broadcast was formed once a use, now numbered, with a 16- or 32-byte
element's address scaled in its operand (D4984). On a CCX33 the `f64`
product at n=1000 took 0.126 s at the baseline against the blocks' 0.158
s, 0.063 s at `x86-64-v3` against 0.138 s, OpenBLAS 0.039 s; on the arm64
workstation's Cortex-X925 0.080 s against the loop's 0.116 s, OpenBLAS
0.033 s. `dense-multiply-f64` took 0.88, 0.58 and 0.71 of its time before,
`-f32` 0.69, 0.38 and 0.39, LU, Cholesky and QR 0.86 to 1.00, 0.68 to 0.82
and 0.76 to 0.97 (`compiler/tests/measure/library-costs.md`). Timed again
with the two trees alternating on one core, the baseline's other dense
operations took 0.94 to 0.98 of their time and every other operation 0.98
to 1.03. `product_scratch` keeps D2700's measure, since fixtures and
firmware size storage by it, and a vector kernel cuts its blocks from that
room. With Q-885's option 2 or 3 the kernel would fuse through `fma_each`,
which then needs its lanewise form, and could take OpenBLAS's 12 by 4
shape at `x86-64-v3`, its twelve sums, three loads and a broadcast fitting
AVX2's sixteen registers once no product is held apart, which R16's round
measured at 1.15 times OpenBLAS's time; the product's recorded outputs and
`numeric/optimize`'s counts would then be recorded again. `SR-1978` is
settled: the product uses the level's vector instructions, measured with
`scripts/dense_timing.py` against OpenBLAS; its fused half is R22.99's,
planned on Q-885's answer, and Q-905's answer makes `x86-64-v3` the
default level of a hosted x86-64 build.

Landed in batch-23 with R16.73 and R22.97, the roadmap text of
2026-12-08 and the register sweep of 2026-12-08, on gate 48008150162 and
boards 48008163756 on c46c1524d, over main 6341c88bc. Its first gate,
47983467127 on 7b920e0e1, failed in the harness suite alone, which still
named the switch case by R22.97's old name, fixed in 784af0b3e; gate
47990114924 on 77e420078 found seven corpus image limits R16.73's code had
made stale on RV32 and Cortex-M0, removed in ec3b155c0, and gate
48000392643 found complex-sqrt-f64 still over flash on the RV32 lanes,
whose limits c46c1524d keeps; that gate's `cortex-m-corpus` passed the two
M7 programs an earlier attempt timed out on a runner slower in every lane.
Boards 47990125774 timed `library-linalg` on x86-64 up to twice as slow at
`none` and 12% slower at `size`: R22.97's kernel snapshots its vector
operands with `rep movsb` there, and ab61058ae copies whole 16- and
32-byte array slots through `%xmm0` instead, which brought `size` within
the tolerance and `none` to 1.16 to 1.21 times the base. The maintainer
accepted that cost at `none` in Q-960, so boards 48008163756, every leg of
which passed, failed only in those pairs and one pair its runner moved.
Before the first push the batch's merge left no register row the check
controls could take, fixed in ed8b09d52 and 7b920e0e1, and the rig
re-recorded the thirteen moved board images, every board but esp32 and
esp32s3, in 4d19e8b3b; arm64 timed on a Cortex-X925 core at 0.95 to 1.006
of the base. The gate's sizes and counts are recorded in 2aef501f7 and
the boards' cycles in f8bf64fd2.

### R22.98 — `core/big`'s limb kernels over 64-bit words

Status: complete
Depends on: R22.80

Planned by the round of 2026-12-05. Every `core/big` multiple but the
decimal text's is mostly its three limb kernels, `add_multiply_limb`,
`subtract_multiply_limb` and `multiply_limb`: 98% of `big-divide`'s time,
77% of `big-power-modulo`'s and 58% of `big-multiply`'s. They take 32-bit
limbs at 15 and 26 instructions a limb, where GMP's take 64-bit limbs at
about four with `mulx`. The round patched the image with GMP-shaped
kernels that read the same `u32` limbs as 64-bit words, which leaves
`core/big`'s limbs and their public form as they are: on x86-64
`big-divide`'s time 73% lower, 22.9 to 6.1 times GMP's, `big-power-modulo`
58%, `big-multiply` 33% and `big-gcd` 47%; arm64's, `mul` and `umulh`
with `adcs` as GMP's, were not built. Landin cannot hold
such a kernel as a library routine (Q-767); from ordinary Landin it needs
the compiler's 64-bit high product, which `bits.multiply_wide_u64` then
reaches, and the kernels' loops without their frame traffic, R16.66's and
R16.65's. A C model of the schoolbook product took 3.5 times fewer
instructions with 64-bit limbs than with 32-bit. Multiplication's methods
and thresholds already match GMP's at 65,536 bits; Toom-4, about 9% there
by a model, and a gcd step two limbs wide come after this. R22.92's
subquadratic division takes 1.24 times off GMP's own division at this
size, and by the round's estimate up to 1.6 off `big-divide`'s, beside
this item's 3.7.

Exit evidence: `big-multiply`, `big-divide`, `big-power-modulo` and
`big-gcd` measured lower than their R22.80 baselines on both hosts, results
unchanged against `scripts/big_oracle.py` with records at odd lengths, the
`core/big` fixtures fitting Cortex-M0 where R22.90 left them, and no other
workload over its own.

Done: on hosted x86-64 and arm64 Lehmer's steps in `big.gcd` read two
limbs at a time as one 64-bit word and multiply it by the cofactor with
the high product, the carries as `adc $0` and `cinc`; the limb kernels
stay a limb at a time (D5100). Q-935 chose that split once the kernels
were measured: on R16.65's and R22.92's base, word kernels in `limbs`
made `big-multiply`, `big-divide` and `big-power-modulo` slower on
x86-64, 77 M to 88 M, 63 M to 72 M and 218 M to 280 M cycles for 30
operations, since their rows are 24 to 48 limbs and a word path's set-up
outweighs its loop there; a hand-written `mul` and `adc` loop bounds what
a backend could add at 3% to 6%. `big-gcd`: x86-64 3.04 M to 2.55 M
instructions an operation and 25% fewer cycles (perf, a loaded
host); arm64, timed on a Cortex-X925 core by `library_costs.py`'s
protocol, 227 µs to 150 µs an operation, 34% less. Every other
workload's instructions are unchanged, since nothing else calls the new
routines. `runtime/big-integer-gcd` gains records of 13 to 17 limbs, odd
and even, from `scripts/big_oracle.py`; on Cortex-M0, whose gcd is
D4152's division, it is 17,632 bytes at `size/auto`, 100 more.

Landed in batch-22 with three other items, the roadmap text and the
register sweep of 2026-12-07, on gate 47932822101 and boards 47932841416
on 94c9778aa, over main e570a64cb. Its first gate, 47904318544 on
3be7195b1, failed in R16.62's `stack report` tests alone, which still
held the default report's old figure, fixed in 784dfc5ca; its
`cortex-m-corpus` timed out two M7 programs on a runner slower in every
lane, with images identical to batch 21's. Boards 47903256464 on that
head passed every leg but timed `linux-arm64` 7% to 13% slower in five
workloads, R16.62's far branch forms, fixed in 94c9778aa and timed back
to the base on an arm64 core before the gate's figure. Before the first
push, R16.62's D5020 began a line with a number and was rendered as a
list, fixed in 0b9a9be4b, and the rig re-recorded R16.68's six moved
board images, rp2350_hazard3, esp32c3 and esp32c5 in both layouts, in
1db12ebd6; every other image matched its record. The gate's sizes and
counts are recorded in 8450f98d9 and the boards' cycles in 6e2c439cb.

### R22.99 — `numeric/dense`'s product fused on every target alike

Status: complete
Depends on: R22.80

Planned by R22.97 on Q-885's answer, "Exact now; fuse on vector arrays
for all targets alike". R22.97's product keeps its sums in arrays of the
level's vector registers and adds each product rounded, the scalar
kernel's bits everywhere; fused, each step is one rounding, so the
product's bits change once and must then be the same on every target and
level and with `library_kernels` false. The item adds a lanewise fused
multiply-add to the IR, which `math.fma_each` lowers to where the level
has the instruction (`vfmadd231pd` and `vfmadd231ps` from `x86-64-v3`,
`fmla` on arm64), the scalar `fma` lane by lane elsewhere; writes the
kernel's step as `fma_each` and the scalar kernel's as `math.fma`, so the
switch keeps the bits; and takes OpenBLAS's 12 by 4 block at `x86-64-v3`,
twelve sums, two loads and a broadcast in AVX2's sixteen registers once no
product is held apart, which R16's round measured at 1.15 times
OpenBLAS's time. Where there is no fused instruction the result must
still be the fused one: at the x86-64 baseline an exact emulation in
SSE2, Dekker's product and a correctly rounded sum two lanes at a time,
and on the firmware targets `core/math`'s software `fma`. R22.97 measured
`fma_each` through the software `fma` at 120 times the instructions of an
unfused multiply-add on `[2]f64`. Q-905's answer makes `x86-64-v3` the
default level of a hosted x86-64 build, so the default has the fused
instruction and the baseline, an explicit choice, pays the emulation;
that change of default is a compiler, toolchain and gate change of its
own, with every hosted x86-64 baseline record measured again, which the
roadmap plans beside this item and which this item does not wait for.

Exit evidence: `math.fma_each` and the product's fixtures comparing every
target's fused bits with one record, the scalar kernel's among them;
`dense-multiply-f64` and `-f32` measured lower than R22.97's at
`x86-64-v3` and on arm64, and the baseline's emulated product measured;
`numeric/optimize`'s counts and `measure-library-linalg`'s output
recorded again once, for every target; the firmware corpora within their
flash and time limits; and no other workload over its own.

Done: Q-885's option 3 and Q-905's option 3 carried out (D5174-D5177).
`compiler.fused_multiply_add` takes three float arrays, which lowering
makes one lanewise `Fused_Multiply_Add` where the level holds the array
in a vector register, x86-64's `vfmadd231`/`213`/`132` and arm64's
`fmla`, and a loop of the scalar operation elsewhere (D5174). `fma_each`
is that builtin from `x86-64-v3`, on arm64, RV64 and a double-precision
Cortex-M, an exact SSE2 emulation below `x86-64-v3` (Dekker's product,
Knuth's sums and a correction of a sum lying halfway, with
`fma_each_careful` for an element outside the emulation's bounds), and
`fma` element by element elsewhere (D5175). Every step of the product is
fused: the scalar kernel and the unpacked product by `math.fma`, the
vector kernels on arrays, and at `x86-64-v3` the kernel keeps twelve sums,
two arrays of rows by six columns, OpenBLAS's twelve-by-four needing
sixteen registers where refine has fifteen; the item's text says two
loads and a broadcast, which is this shape (D5177). Three defects found
on the way are fixed: R22.97's kernels cut a short scratch's depth by
their own slivers, so a small product sized by `product_scratch` had other
bits at the baseline and `x86-64-v3` than the scalar kernel's; the depth
is now cut by D2700's measure on every kernel, with the scalar kernel
taking a product whose scratch holds no vector sliver (D5177); a routine
copied at `speed` with whole-array arguments read in place left the
caller's slot unmarked as a vector slot, and the verifier refused it; and
the copy's alias for such a parameter pinned it to the frame (D5176). The
x86-64 allocator lets a lanewise fused multiply-add compute in the sum's
register whatever operand is there. Where the level has the instruction
the kernels' steps are written as the builtin, since a copied `fma_each`
leaves blocks whose result copies spill (`SR-3301`). The baseline's
emulation costs about 350 instructions for two elements against ten
unfused (`SR-3302`): the `f64` product at n=1000 took 25.6 to 38.1 s
against 0.217 s, and Q-966's answer accepts it there, and `measure-time`
failing on `library-linalg` at `x86-64-v1` and `-v2`. At `x86-64-v3` the
product took 0.068 s against R22.97's 0.104 s on an EPYC 7302 core, and on
arm64's Cortex-X925 0.066 s against 0.081 s; `dense-multiply-f64` and
`-f32` 0.76 and 0.69 of their time at `x86-64-v3`, 0.84 and 0.84 on arm64.
`runtime/math-fma-each` and `runtime/dense-multiply-fused` hold every
element to `fma` and to the product's sums written out with `math.fma`,
and their bits to one record, the same at the baseline, `x86-64-v3`, with
`library_kernels` false and on arm64 and RV64; `measure-library-linalg`'s
output and `optimize-differences`', `-equations`', `-least-squares`',
`-narrow`'s and `-quasi-newton`'s counts, ends and reaches are recorded again once, the same on every target
measured, with compiler/tests/optimize/README.md's tables;
`optimize-differences` and `-least-squares` run every seventh and every
third run on Xtensa, where the software `fma` took them past 20 seconds.
`runtime/library-shared-dense` at none/off and `runtime/math-fma-each`
exceed Cortex-M0's 32 KiB, since the product's software `fma` there links
libgcc's soft double, and record it as image limits. Rows `SR-3050` and
`SR-2746` gain what this item met; `SR-2145`, `SR-2290`, `SR-1895` and
`SR-3290`, whose activations its paths matched, are not its subject.
Usability: `dev-test.sh --record` records no runtime fixture's output
(`SR-3303`).

Landed in batch-24 with R22.91, R22.99, the roadmap text of 2026-12-08,
the register sweep of 2026-12-08, the batch pipeline, the gate's reuse of
a kept pass and the first push's local checks, on gate 48207019306 on
f028705ab and boards 48194972455 on 25d250222, over main 0eaec5015.
Its first gate, 48180083838 on 5b2bfe4ca, failed in `cortex-m-programs`
alone: the freestanding lane built `library-shared-dense` at none/off,
6,464 bytes past Cortex-M0's 32 KiB, a limit the corpus recorded and the
lane's own list did not, fixed in 7e667bc9b; the first push's
`firmware_limits.py` now judges that lane too. Gate 48194955891 on
25d250222 passed, and its sizes and counts are recorded in 6421fcee4;
f028705ab lets a pass whose kept jobs GitHub lists by their unexpanded
matrix names count for reuse. Boards 48180104658 and 48194972455, every
leg of which passed, failed only in `measure-time` on Linux x86-64:
`library-linalg` at `x86-64-v1` and `-v2`, up to 6.8 times the base at
`none`, 8.3 at `size` and 12.9 at `speed`, and `library-methods` at
`speed` there, up to 1.17, each within Q-966's accepted timing. No board
cycle moved.

### R22.100 — The library's largest costs left against its references

Status: complete
Depends on: R22.80

The maintainer asked on 2026-12-08 to bring the library closer to GMP,
the BLAS and LAPACK, the other mathematics libraries it is measured
against, ICU and the regular-expression engines, and asked why pidigits
is still several times C's time. This item takes the six largest
multiples that no other item holds. They are R22.80's measurements, on a
CCX33's EPYC Milan core and the arm64 workstation's Cortex-X925, in that
order, from the newest run that holds each: R22.97's runs of 2026-12-07
and, for pidigits, `docs/benchmarks.md`'s of 2026-12-05. R22.91 holds
Unicode normalization's first cost, R22.99 the dense product and R16.74
the x86-64 default level; this item measures on top of them.

- **`complex-multiply-f64`**, 31.9 and 28.6 times C's
  `double complex *`. D4138's exact product errors are Dekker's, a dozen
  float operations each, on every hosted target. Since then R16.73 has
  made `math.fma` one instruction at `x86-64-v3` and on arm64. There the
  item forms Kahan's parts by `fma`, as `SR-2756`'s completion asks, and
  takes whatever the call and the range test still cost. The bits are
  unchanged, since both ways give the exact error. Size S.
- **`special-beta-lower-f64`**, 11.5 and 12.9 times GSL's
  `gsl_sf_beta_inc`, and **`distribution-student-t-quantile-f64`**, 9.9
  and 10.3. Since D4141 the quantile is mostly the incomplete beta. That
  takes about 12 µs a call, 2.9 µs of it `log_beta`, and has never been
  measured apart. The likely remedy for both is DiDonato and Morris's
  BPSER and APSER for small `a`, which `SR-2289` names for the beta's
  21-ulp error. Size M. The item meets `SR-2289` and records what it
  does with that row's beta error.
- **`regex-compile`**, 21.7 and 17.4 times RE2's constructor, and 15.4
  and 12.5 times PCRE2's compile with its JIT. After D4148 the Thompson
  program is the largest part of what is left, and it has not been
  profiled. Size S to M.
- **`fourier-forward-f32`**, 16.4 and 7.7 times FFTW's. On x86-64 it is
  slower than the f64 transform, at 4.8. R22.80's list left it
  unattributed, so the item measures it apart first. Where it pays, the
  butterflies run on R22.97's vector arrays. They stay unfused, so the
  bits stay the scalar form's (Q-885). Size M.
- **pidigits 10,000** and **`big-divide`**. pidigits was 7.39 and 7.42
  times C's over GMP on 2026-12-05, before R16.63's, R16.65's and R16.71's
  limb loops landed; the 500-digit workload's RV64 instructions have
  fallen 40% since. `big-divide` is 7.2 and 7.0 times `mpz_tdiv_qr`.
  R22.23 found 56% of pidigits in Algorithm D's normalizing passes for a
  quotient of a limb or two. R16's round of 2026-12-05 measured a
  division without them at 34.9% fewer instructions, and no item took
  it. pidigits' products by one limb also run over rows of thousands of
  limbs. There a 64-bit word path above a length threshold, as D5100
  gives `big.gcd`, pays; Q-935 found it did not on the 24 to 48 limbs of
  Karatsuba's rows. Size M. The rest of GMP's distance, 32-bit limbs
  against its 64, is an item after this one: Q-976's answer makes the
  limbs as wide as the target's word.
- **`unicode-nfc`** and **`-nfd`**, 53.5 and 20.3 times ICU's on x86-64,
  and 12.2 and 5.1 on arm64 on R22.91's branch. The item takes what
  R22.91 leaves: ICU's quick check copies a span that needs no change.
  Size M.

Every firmware image these modules reach stays within its limit and no
larger than at the item's start. Cortex-M0 holds `strings/unicode`'s
canonical forms at 31,013 of 32,768 bytes and has no room for a larger
incomplete beta (`SR-2289`). A path that would grow a firmware image is
therefore hosted only, selected by `fixed if` on the target; the word path
is hosted only already. `regex.smallest()`'s image does not grow. A kernel
the item adds follows Q-766's and Q-767's answers: library routines over
D240's arrays or straight-line blocks, built from plain Landin when
`library_kernels` is false. The targets below are Q-977's answer.

Exit evidence: nine workloads, timed at the item's start on main and at its end:

- **The workloads.** `complex-multiply-f64`, `special-beta-lower-f64`,
  `distribution-student-t-quantile-f64`, `regex-compile`,
  `fourier-forward-f32`, `big-divide`, pidigits 10,000, `unicode-nfc` and
  `unicode-nfd`.
- **How they are timed.** On one machine of each kind, by
  `library_costs.py` and the Benchmarks Game script, at both x86-64
  levels and on arm64, the runs kept under `library-runs/` and
  `benchmarks-runs/`.
- **The targets.** Each workload reaches its target or states the
  measured reason it stays above it.

| workload | target multiple of its reference |
|---|---|
| complex multiply | 4 times C's at `x86-64-v3` and on arm64, 10 at `x86-64-v1` |
| the beta and Student's t quantile | 4 times GSL's |
| regex compile | 8 times RE2's |
| the f32 transform | at most the f64 transform's multiple |
| pidigits; `big-divide` | 4 times C's; 5 times GMP's |
| NFC; NFD | 6 times ICU's; 3 |

- **Results unchanged.** Each against its oracle: MPC,
  `scripts/big_oracle.py`, the Rust suite, Unicode's normalization test
  and the direct transform.
- **The rest.** `compiler/tests/measure/library-costs.md` ranked again,
  the firmware images as above, and no other workload over its own.

Done: six streams, one per module, and a seventh for what they slowed
(D5257-D5276); every result keeps its oracle's bits or, for the beta,
grows more accurate. Timed on a rented CCX33's EPYC Milan core at
`x86-64-v3` and `x86-64-v1` and on the Cortex-X925, start against end on one
machine each, the runs kept under `library-runs/2026-12-09-*` and
`benchmarks-runs/2026-12-09-*`, with `library-costs.md` ranked again from
them. Multiples below are v3, v1 and arm64.

- **Reached.** NFC 13.3, 13.2, 12.3 to 2.19, 2.18, 2.38 times ICU's and
  NFD 5.67, 5.23, 4.95 to 2.02, 2.01, 2.12: on hosted targets a run the
  quick check passes is copied whole and every other scalar decomposed
  once into a segment of 32 on the stack (D5273-D5275). The f32 transform
  19.1, 19.0, 7.7 to 1.41, 1.73, 2.23, under the f64 transform's 1.71,
  2.65, 2.71 (from 5.25, 5.19, 6.85): an 8-byte `complex(f32)` copied by
  one load after two 4-byte stores stalled every copy on x86-64, and the
  radix-4 and radix-2 passes now keep real and imaginary parts apart on
  vector arrays, unfused (D5266). `regex-compile` 20.6, 19.9, 17.4 to
  7.48, 7.44, 6.99 times RE2's (5.1, 5.0, 5.0 times PCRE2's with its JIT):
  half its time was the kernel mapping 22 blocks a compile's caches took,
  now one (D5263), and the any-scalar class, the trie's node cache and
  literal sets pushed a byte at a time were the rest (D5264, D5265, with
  `mem.admit_copies` and `vec.push_copies`); what is left of the heap's
  mapping, about 40%, is R22.102's. pidigits 5.69, 6.18, 5.95 to 4.09,
  4.09, 3.76 times C's: Algorithm D below the recursion no longer
  normalizes, reading shifted limbs from unshifted ones, a one-limb
  product over 64 limbs or more runs two limbs at a time on x86-64 and
  arm64, and the hosted division subtracts its multiples with the carry
  and borrow apart (D5269-D5271); x86-64 stays 2% over 4, the products
  being 32-bit limbs.
- **Reached at `x86-64-v3` and on arm64.** `special-beta-lower-f64`
  15.5, 14.8, 12.3 to 3.79, 5.76, 3.10 times GSL's and Student's t
  quantile 14.5, 14.0, 10.0 to 3.78, 5.43, 2.83: the continued fraction
  evaluated from its last term back replaces DiDonato and Morris's steps
  and BGRAT above a, b of 1 and the longer series, the power terms are
  formed as one pair by `fma`, and the 1-less-a-tail case comes from the
  tail's logarithm (D5260-D5262, D3575 amended); `beta_lower`'s largest
  error fell from 14.2 to 8.9 ulp and `beta_upper`'s from 19.9 to 9.9
  (`SR-2289`). At `x86-64-v1`, without `fma`, each pair product is
  Dekker's split, the measured reason for 5.8 and 5.4.
- **Not reached.** `complex-multiply-f64` 30.7, 32.0, 28.2 to 9.56, 16.8,
  12.0 times C's: the exact errors are `fma` where the target has it, the
  range test reads the parts' bits, and x86-64 negates a float in its
  register (D5257-D5259, `SR-2756`). What stays is D4138's exact form, 13
  float operations a part against C's 3 for the 1-ulp contract (D2636),
  the range test, and the call: the benchmark passes array elements,
  whose calls the inliner keeps; a sound rule for reading them in place
  was written and moved the cost to an inner routine the inliner then
  weighs before simplification, so it was not kept. `big-divide` 5.52,
  5.58, 6.93 to 5.42, 5.40, 6.76 times GMP's: 55% of it is
  `add_multiply_limb` and 10% the recursion's block products at 32-bit
  limbs, which R22.101's word-wide limbs take.
- **The rest.** Every firmware image these modules reach is within its
  limit (`firmware_limits.py --base=ac162d547 --all`, 35,528 images) and
  none is larger than at the start, each module's images compared with
  the start's; a path that would grow one is hosted only by `fixed if`;
  `big-limbs-products` records a sifive-e `none/off` limit for its added
  records. The median operation took its start's time at every level.
  On x86-64 a negated float kept the XMM registers
  `geometry.inverse4`'s products needed, 1.29 times its start's time,
  until the allocator gave one back (D5276); `distribution-normal-below-f64`
  stays 1.09 and `locale-decimal-de` 1.06 at `x86-64-v3`, with their
  measured causes and Q-1021's question. Two roadmap controls that
  needed two planned items take any unfinished one.
- **The batch.** Batch 26's gate 48473699063 passed and its boards run
  48473723004 passed every board leg. Its first gate found the beta's
  tightened f64 bounds wrong on firmware, which keeps the beta's former
  forms (D5260): the fixture holds firmware to 16 again. pidigits at
  `none` on arm64 is 1.15 to 1.17 times its start's time, while `size`
  and `speed` are faster; it is in Q-1021's question.

### R22.101 — `core/big`'s limbs as wide as the target's word

Status: complete
Depends on: R22.80

Planned on Q-976's answer: `core/big`'s limbs become `u64` on the 64-bit
targets and stay `u32` on the 32-bit ones. It is taken after R22.100,
whose division and word path for long rows it builds on.

Most of `core/big`'s remaining distance from GMP is the limb kernels
`multiply_limb`, `add_multiply_limb` and `subtract_multiply_limb`. By
R22.98's count they are 98% of `big-divide`'s time and 58% of
`big-multiply`'s. Since R16.65 they take 10 and 22 instructions for each
32-bit limb, where GMP's take about four for each 64-bit limb. A C model
of the schoolbook product took 3.5 times fewer instructions with 64-bit
limbs. Two ways around the width have failed:

- Q-935 found that reading `u32` limbs as words loses about 80
  instructions of set-up on each call over Karatsuba's 24- to 48-limb
  rows.
- Q-767's straight-line blocks gained only 14% to 18%.

With limbs of the word's width the kernels need no set-up. They form each
product's high word with R16.66's high product, and take the carries as
D5100's `adc $0` and `cinc` do.

`core/big/limbs` is public and takes `[]u32` today; `core/big` and
`core/text`'s float conversions call it. The item gives it a limb type
that the target fixes, and its routines take slices of that type. It
then re-times the thresholds of Karatsuba's method, Toom-3,
Burnikel-Ziegler's division and the decimal text, whose limb counts
halve. It also gives `core/big` a fused add-multiply and subtract-multiply
by a limb, which pidigits' port wants where GMP's program calls
`mpz_addmul_ui` (`SR-3433`). D4152's firmware forms stay as they are. The item records the
public form's change as a decision, with `docs/capabilities.md`'s entry.
Size L.

Exit evidence: measured at the item's start on main and at its end, on
the CCX33 at both x86-64 levels and the arm64 workstation's Cortex-X925,
by `library_costs.py` and the Benchmarks Game script, the runs kept under
`library-runs/` and `benchmarks-runs/`:

- **The workloads and their targets.** `big-multiply`, `big-divide` and
  `big-power-modulo` within 3 times GMP's. `big-decimal` and `big-gcd`
  lower than their baselines. pidigits 10,000 within 3 times C's over GMP.
  A workload that misses its target records the measured cause, as Q-977's
  answer asks.
- **The kernels against GMP's.** Each of the three kernels' instructions
  per 64-bit limb, counted on x86-64 and arm64 beside GMP's
  `mpn_addmul_1`, `mpn_submul_1` and `mpn_mul_1` on the same host, and
  recorded in `compiler/tests/measure/library-costs.md`.
- **Results unchanged.** Results agree with `scripts/big_oracle.py` at
  odd and even lengths on both sides of every re-timed threshold, and
  `core/text`'s float text and parsing are unchanged.
- **Firmware unchanged.** Every `core/big` and float-text fixture's image
  on Cortex-M0, RV32 and Xtensa is the same size as at the item's start.
- **The rest.** No other workload over its own.

Done: `core/big/limbs` declares `limb`, a `u64` where `compiler.word_size`
is 64 and a `u32` elsewhere, and every routine, `big.limbs_of`,
`set_limbs`, `read_decimal` and `read_hex` take it (D5337). The 32-bit
forms are the start's text at the start's lines, in `fixed if` arms taking
the blank lines around them, with the 64-bit ones in arms at each file's
end, so no firmware image moved: an image-size probe over 41 `core/big`,
float-text and formatting fixtures on Cortex-M0, Thumb-2, RV32 and Xtensa
at three objectives found every size the start's, and
`firmware_limits.py` judged every place's image, the one finding a new
fixture's table, since cut. The thresholds of 64-bit limbs are 40, 150,
48 and 30 limbs, swept on both machines (D5338); `big.add_product` and
`big.subtract_product` take a product by one limb in one pass, and the
pidigits port uses them (D5339, `SR-3433`); x86-64 takes a wrapping
product's low half from the high product's `mulq` (D5340); a 64-bit
limb's quotients by one limb take a reciprocal (D5341); Lehmer's steps
apply both cofactors in one pass (D5342). The word paths of D5100 and
D5270 are gone. `scripts/big_oracle.py` writes every `big-*` fixture for
both widths, the 32-bit output as it was, the 64-bit records at odd and
even lengths on each side of each threshold; its 64-bit records found
the sign of a two's complement read at bit 31 of a 64-bit limb, fixed.
Timed against the start on a rented CCX33's EPYC Milan core at
`x86-64-v3` and `x86-64-v1` and on the Cortex-X925, alternated, the runs
under `library-runs/2026-12-10-big-*` and `benchmarks-runs/2026-12-10-big-*`,
with a section of `library-costs.md`. Multiples of GMP, v3, v1 and arm64:

- **Reached.** `big-power-modulo` 6.38, 6.61, 6.30 to 3.50, 3.58, 2.78;
  `big-decimal` 8.00, 8.15, 8.41 to 4.56, 4.56, 4.65 and `big-gcd` 5.03,
  4.92, 5.43 to 3.85, 3.82, 3.34, both lower than their baselines.
  Results agree with the oracle at both widths; float text is unchanged.
- **Missed, measured.** `big-multiply` 8.26, 8.55, 8.33 to 5.55, 5.59,
  5.12, `big-divide` 7.09, 7.14, 6.65 to 3.95, 3.87, 3.60, power modulo
  on x86-64 3.50, and pidigits 4.08, 4.11, 3.75 to 3.58, 3.59, 3.85 times
  C's, against 3. The kernels take 13, 18 and 20 instructions a 64-bit
  limb on x86-64 and 11, 15 and 15 on arm64, GMP's 3.75 and 4.5 to 6.5:
  carries by compare and increment where GMP chains the carry flag, a
  move or two of the carried limb between a loop's blocks, no unrolling;
  that is the backend's selection and allocation, not the limb's width.
- **The rest.** The median operation took the start's time at every
  level. `filter-fir-f64` 1.21 and `pde-grid-diffusion-f64` 1.10 and 1.08
  on x86-64 have the start's code, placed elsewhere; pidigits at `speed`
  on arm64 takes 1.025 of the start's time while `none` and `size` take
  0.88 and 0.95; the maintainer accepted all three as measured (Q-1037). `scaling.sh` held.

Findings merged into rows, the register at its cap: into `SR-2746`, a
firmware image's size following check lines, identity conversions, import
order and module values at `none`; into `SR-3301`, a routine of two
results never inlined, silently, and `compiler.word_size` not readable in
a body.

**The batch.** Batch 31's gate 48676073848 passed on ab54015f9, its
figures recorded in cdeef7501 (gate 48690880694), and its boards run
48676079553 passed every leg and timing pair, its cycles recorded in
2cd068934. Its first gate also failed compiler-checks' fuzz run on a
defect older than the batch, a name naming nothing in a generic
routine's function-typed parameter reaching lowering; the batch's fix
refuses it with L0201 (ab54015f9).

### R22.102 — The hosted heap's cost

Status: complete
Depends on: R22.80

Planned on the maintainer's word of 2026-12-09 that the allocator is an
item of its own. `hosted/heap` keeps eight size classes, of 32 to 4096
bytes, in chunks it never unmaps; any block larger than 4 KiB is a
mapping of its own, made when it is allocated and unmapped when it is
freed. A program that allocates and frees large blocks over and over
pays for a mapping, the fault on its first page and an unmapping each
time. glibc's `malloc` keeps such mappings for reuse. R22.100's regex stream
found every mapping of `regex-compile` to be a lazy DFA's cache: 5.5
mappings and unmappings a compile, with the system's share about half
its time. Once it had put both caches in one block, about one a compile
was left, the system's share was 26%, and the mapping, its first-page
fault and the unmapping were still about 40% of a compile's time.

The item first measures where allocation costs across the library's
hosted workloads: the system calls and page faults each makes, and the
share of its time they take. It then fixes what that measurement shows.
The expected fixes are keeping freed large blocks for reuse and size
classes wider than 4 KiB, not an allocator after jemalloc's design.
Arenas stay the idiom; the item makes the heap cheaper under them and
under programs that use it directly. It changes `heap.ldn`, which serves
every hosted system, and leaves firmware untouched, since no firmware
image links `hosted/heap`. Since it changes how blocks are unmapped, it
also makes `release_pages` cost no frame or call at `size` (`SR-2248`).
A heap change moves every hosted size and
time baseline, as R22.26's counting did, which is why it is an item of its own
rather than part of the one that met it. The item records its choices
as decisions, with `docs/capabilities.md`'s entry, and keeps the heap's
contract: freeing still trusts a block's two header words, and
`in_use` and its peak still count what live blocks hold.
The defect review of 2026-12-10 found that Windows' `resize` never
tries to grow a mapping in place (`roadmap/inputs/review-2026-12-10.md`);
the item answers it with the large blocks. Size M.

Exit evidence: measured at the item's start on main and at its end, on
the CCX33 at both x86-64 levels and the arm64 workstation's Cortex-X925,
by `library_costs.py` and the Benchmarks Game script, the runs kept under
`library-runs/` and `benchmarks-runs/`:

- **The measurement.** For each hosted workload, its mappings, unmappings
  and page faults per repetition and the system's share of its time,
  recorded in `compiler/tests/measure/library-costs.md` before and after.
- **The workloads.** `regex-compile` lower than its baseline, with its
  mappings per repetition counted; every workload the measurement found
  paying for the heap lower than its own; no other workload over its own.
- **Memory held.** What the heap keeps after a block is freed is bounded,
  stated, and measured on a workload that frees large blocks.
- **The baselines.** The hosted size and time baselines re-recorded once,
  with what moved them explained; every firmware image the same size as at
  the item's start.


Done: the heap keeps a freed large block's pages as runs, at most eight
and 32 MiB, which a later block takes before it maps any; on POSIX
systems a run splits for a block, joins the run beside it, and a mapping
grows in place into the run after it, and Windows keeps whole mappings
(D5377). `heap.kept` says what the heap has mapped and holds no block in
(D5378); the size classes stay at 4 KiB, which the measurement did not
call to widen (D5381). On POSIX systems `release_pages` and `return_tail`
are the system's own unmapping, so at `size` neither has a frame or a
call (D5379), which settles `SR-2248`. `library_costs.py` now records each
operation's memory calls under strace, its page faults and the system's
share of its time (D5380), and `library-costs.md` tables them for every
operation. Timed at the start and the end on a rented CCX33 at
`x86-64-v3` and `x86-64-v1` and on the Cortex-X925, the runs kept under
`library-runs/2026-12-10-*` and `benchmarks-runs/2026-12-10-*`; multiples
below are v3, v1 and arm64.

- **The measurement.** Nine operations asked the system for memory every
  rep at the start. `regex-compile` made five mappings and five
  unmappings a rep, the system 40% of its time on x86-64; it now makes
  none, and takes 8.62, 8.45, 7.10 to 4.45, 4.10, 5.06 times RE2's time.
  End over start, from the interleaved second CCX33 run where it timed
  them: `tree-build` 0.35, 0.39, 0.47; `vec-push-u64` 0.66, 0.72, 0.77;
  `vec-append-bytes` 0.56, 0.52, 0.75; `map-count-u64` 0.76, 0.78, 0.87;
  `map-count-bytes` 0.84, 0.82, 0.91; `map-remove-u64` 0.75, 0.80, 0.84;
  `big-multiply` and `big-decimal` 0.93 to 0.98, their one or two
  mappings a rep gone. The system's share of each is 0 to 3%.
- **The rest.** The median operation took 1.007, 0.972 and 0.998 of its
  start's time; the operations above 1.05 in the first run took 0.97 to
  1.01 in the interleaved one but `map-lookup-bytes`, whose start alone
  varies by twice from run to run (`SR-2895`). The Benchmarks Game's
  programs took their start's time within 4 per cent.
- **Memory held.** At most 32 MiB in eight runs, stated in
  `heap.kept`'s text and held by `runtime/hosted-heap-kept`;
  `zone-allocate`, which frees 64 MiB of blocks each rep and does not take
  them again, peaks 32 MiB higher, the maps 0.6 to 2.5 MB, binary-trees
  2 MB of its 130. `runtime/hosted-heap-threads-share-kept-pages` found
  a run kept while other threads had filled the list overrunning it; one
  kept then is given back at once.
- **The baselines.** Every hosted image that frees a large block grows
  by the kept runs' code: binary-trees on x86-64 by 1,790 bytes of
  `.text` at `size` and 3,456 at `speed`, the Benchmarks Game's images by
  3 to 6 KB at `speed`. The batch's gate re-records the hosted size and
  time baselines from its run. No firmware image links `hosted/heap`:
  `firmware_limits.py --base=b097f4094` judged 9,072 images, every limit
  holding.

**The batch.** Batch 31's gate 48676073848 passed on ab54015f9, its
figures recorded in cdeef7501 (gate 48690880694), and its boards run
48676079553 passed every leg and timing pair, its cycles recorded in
2cd068934. Its first gate also failed compiler-checks' fuzz run on a
defect older than the batch, a name naming nothing in a generic
routine's function-typed parameter reaching lowering; the batch's fix
refuses it with L0201 (ab54015f9).

### R22.103 — `numeric/polynomial`'s roots and `numeric/complex`'s exponential and firmware products

Status: complete
Depends on: R22.80

Three costs of the numbers part, each measured apart on main `b097f4094`
by the planning round of 2026-12-10, each prototype keeping every
result's bits:

- **`polynomial-roots-f64`**, 5.41 and 6.61 times GSL's. Aberth's
  iteration keeps `p` and `p′` of its Horner loops as `complex.number`
  records in the frame, so every step stores the new value to a temporary
  and copies its 16 bytes back, and the sum calls `z_divide(one, gap)` n²
  times a sweep. The Horner loops and the sum on scalar parts, with that
  quotient written out by Smith's method as before: 39% fewer
  instructions. One division by `|gap|²` in place of Smith's would save
  12% more but moves the last bits and gives up Smith's guard against
  overflow, so it is not taken. The rewritten iteration also answers
  the defect review of 2026-12-10's finding that `roots` reports
  `converged: true` with NaN roots
  (`roadmap/inputs/review-2026-12-10.md`).
- **`complex-exp-f64`** and **`-f32`**, 4.80 and 4.69, 2.78 and 5.09
  times openlibm's. `complex.exp` computes `exp_times(x, cos y, 0)` and
  `exp_times(x, sin y, 0)`, so e^x twice. Computing it once below
  `exp_times`' edge and scaling each part as that routine does: 25.7% and
  27.0% fewer instructions. One reduction for sine and cosine together
  would need a public `math.sin_cos`, a new form not proposed here.
  R22.83 made `exp_times` give a zero, infinite or NaN factor as its own
  result (D5741), so that `pow`'s 2^2000 is not infinity times 0; the rewrite keeps
  that rule.
- **`complex.multiply` and `complex.divide` on firmware without the fused
  instruction at their width**, past the 32 KiB reference (the `SR-2756`
  `f32` clause, in part). There `math.fma` at `f32` computes in double
  and links 5.8 to 7.3 KB of soft double; Dekker's product, which
  x86-64-v1 already takes, gives the same bits. On Cortex-M0 at
  `size/auto` complex-multiply-f32 falls from 23,180 to 14,712 bytes of
  flash and complex-divide-f32 from 25,332 to 16,864, complex-divide-f64
  comes under 32 KiB at three profiles and complex-multiply-f64 at
  `none/off`; on rv32imc both `f32` fixtures come under the lanes' limit.
  The choice is the float unit's instruction at that width, not the
  architecture: filter-butterworth, which links `math.fma` itself, would
  grow 680 bytes under an architecture rule.

The corpus records the limits that go. Size S.

Exit evidence: by `library_costs.py` on one machine of each kind as
R22.100's were, `polynomial-roots-f64`, `complex-exp-f64` and
`complex-exp-f32` lower than their baselines, results against their
oracles; the complex fixtures' Cortex-M0 and RV32 images against the
start, the limits that go removed from `compiler/tests/cortex-m/corpus.json`;
every other firmware image within its limit and no larger; no other
workload over its own.

Done: on x86-64, arm64 and RV64 `polynomial.roots` iterates on pairs of
floats and `complex.exp` computes e^x once below `exp_times`' edge;
Cortex-M and RV32 form `complex.multiply`'s and `divide`'s exact product
errors by Dekker's product where the float unit lacks the fused
instruction at the width (D5820-D5822). Every result keeps its bits: the
fixtures' evaluations are unchanged, and a hash of 400,000 exponentials
at each width, 20,000 powers and 6,000 polynomials' roots was the same
at the start and the end at both x86-64 levels. The rewritten iteration
answers the defect review's V4-23: a NaN estimate, or a linear
polynomial's NaN root, no longer reports `converged`, which
`runtime/polynomial-roots` now checks.

Timed on a rented CCX33's EPYC Milan core at `x86-64-v3` and `x86-64-v1`
and on the arm64 workstation's Cortex-X925, start against end, the runs
under `library-runs/2026-12-11-roots-*`, each operation's results
agreeing with its reference. The arm64 runs' absolute times were taken
beside a neighbour's timing run on the same core, three lock files then
being in use, so their start-to-end ratios are the evidence and the
batch's one whole-library run on the merged tree replaces their absolute
times. Multiples of the reference, start to end:
`polynomial-roots-f64` 5.37, 5.27, 6.50 to 2.67, 2.73, 2.55 times GSL's;
`complex-exp-f64` 4.81, 5.22, 4.48 to 4.58, 4.84, 3.28 and
`complex-exp-f32` 2.62, 2.74, 4.95 to 2.55, 2.72, 3.45 times openlibm's.
On x86-64 the exponential gains 3 to 9% of its time, not the quarter its
instructions promised: its two parts' sine, cosine and exponential
remain. The median end over start of the numbers, linear algebra and
methods parts' 65 operations is 0.997, 0.991 and 0.998, none above 1.05
but `big-decimal` in one pair, whose reference moved as much.

On firmware the record form of the iteration and the two calls of
`exp_times` stay, each fewer bytes there, and Xtensa keeps `math.fma`,
whose programs that link it for themselves grew by Dekker's product. At
`size/auto` on Cortex-M0 complex-multiply-f32 fell from 23,180 bytes to
14,712 and complex-divide-f32 from 25,332 to 16,864; recorded limits
went from `compiler/tests/cortex-m/corpus.json`: complex-multiply-f64's
on Cortex-M0 and sifive-e, its image still 892 bytes past esp32c3's at
`none/off`, where a lane limit stays, and the `f32` fixtures' and
`runtime/library-shared-complex`'s on the RV32 lanes; complex-divide-f64
is over 32 KiB only at `none/off`. No other Cortex-M, RV32 or Xtensa image grew but those
reaching `roots`, by the 32 bytes at `size` and 56 at `none/off` of the
NaN test, and `runtime/polynomial-roots`, by its new checks.
`exp_times` and `pow_pairs` are left as they were for the review's fixes
to them (`SR-2756` records the firmware part taken).

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R22.104 — `numeric/geometry`, `numeric/sparse` and the lower triangular solve written for their data

Status: complete
Depends on: R22.80

Three costs of the linear-algebra part, each prototype keeping every
result's bits:

- **`geometry-rotate-f32`**, 18.50 and 11.68 times a plain C loop, the
  list's largest multiple outside `bits`, and `geometry-multiply4-f64`,
  5.36 and 3.53, and `geometry-inverse4-f64`, 2.52. Each helper of
  `rotate` returns a `vector3` through the frame, copied into its named
  local, six such copies a rotation; `multiply_matrices4` calls
  `multiply_vector4` four times and copies each result out. Written by
  element with the same roundings: `rotate` 45% fewer instructions and
  72% fewer cycles, `multiply4-f64` 40% fewer instructions, `inverse4-f64`
  49% fewer cycles. What is left of the product is C's vector code, for
  R22.97's arrays.
- **`sparse-cg-f64`**, 3.00 and 3.05. `sparse.multiply_vector` is 64% of
  it: per stored element it reloads six slice fields, checks three bounds
  and multiplies the index by `x.step`. A path for `x.step == 1` with its
  slices in locals: 10.6% fewer instructions on the solver, 14.8% on the
  product, `sparse-gmres-f64` 5.8%. R16.83's loads moved out of the loop
  take the product to 27.8%.
- **`dense-lu-solve-f32`**, 4.11 and 4.00, and `-f64`, 2.99 and 3.91. The
  panel's lower solve inside `factor_lu` reads L along rows with a
  column's length as stride. By columns, the same products subtracted in
  the same order: 9.6% and 8.4% fewer instructions.

Size S.

Exit evidence: by `library_costs.py` on one machine of each kind,
`geometry-rotate-f32`, `geometry-multiply4-f64` and `-f32`,
`geometry-inverse4-f64`, `sparse-cg-f64`, `sparse-multiply-vector-f64`
and `dense-lu-solve-f32` and `-f64` lower than their baselines, results
bit for bit; every firmware image these modules reach within its limit and
no larger than at the start, or the path hosted only by `fixed if`; no
other workload over its own.

Done: the three costs, each result the same to the bit (D5840-D5842).
Timed by `library_costs.py` on a rented CCX33's EPYC Milan core at
`x86-64-v3` and on the Cortex-X925, the start against the end alternated
twice on one machine each, the runs kept under `library-runs/2026-12-11-*`
as `linear-*`; multiples of the reference below are x86-64 then arm64,
each the mean of the two rounds. `geometry-rotate-f32` 18.25, 11.62 to
5.85, 3.41 times a plain C loop, `geometry-multiply4-f64` 5.33, 3.29 to
3.44, 2.31 and `-f32` 2.67, 5.75 to 1.41, 2.72, written by element;
`geometry-inverse4-f64` 2.10, 2.25 to 1.65, 1.63 and `-f32` 1.75, 1.74 to
1.43, 1.48, each cofactor stored where `transpose4` put it and `minors`
kept a call: written out as the prototype had them, the minors took 29%
off `inverse4-f64`'s time on x86-64 and added 31% on arm64, where the
backend spilled every one (D5840). `sparse-cg-f64` 2.91, 3.04 to 2.74,
2.92 and `sparse-multiply-vector-f64` 1.97, 1.96 to 1.75, 1.86, and
`sparse-gmres-f64` 0.966 and 0.982 of its start's time, a contiguous `x`
taken by a loop of its own (D5841). `dense-lu-solve-f32` 4.11, 3.78 to
3.87, 3.60 and `-f64` 2.97, 3.75 to 2.82, 3.68, a lower triangle stored
by columns solved down its columns (D5842). Every new form is hosted
only, by `fixed if` on the system: each grew the firmware images it
reached, by 318 to 3,700 bytes. Firmware keeps the start's routines on
the start's lines, since an image holds each check's line as an
immediate: with the hosted form beside it, `runtime/sparse-matrices` had
grown 1 to 5 bytes on Xtensa. Built from the start's library and the
end's, 38 fixtures that reach the three modules are the same to the byte
on Cortex-M0, its M7 level, RV32 and Xtensa at `none`, `size` and
`speed`. The whole of every part was timed once a tree on each machine,
the end's first form against the start: the median operation took 1.000
of its start's time on both. Those past 1.03 were timed again with the
operations above: `ode-rodas-f64`, which runs 2.1% fewer instructions,
1.003 and 1.006 of its start's time, `optimize-bfgs-f64` 0.988 and 1.000,
and `filter-cascade-f64`, `regex-level` and `zone-allocate`, whose code
did not change, within their start's own spread between its two rounds.
The `all 1` results of the `linalg`, `methods` and `data` workloads are
the start's. The 143 runtime fixtures whose imports reach the three
modules passed on x86-64; `dev-test.sh --base` selected none of them,
which `SR-2990` records. The absolute arm64 times in the kept runs were
taken beside a neighbour's run, three lock files then in use on that
machine, so the start-to-end ratios are the evidence. The ranked list
`library-costs.md` is left to the next whole run.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R22.105 — The methods part's loops

Status: complete
Depends on: R22.80

Seven costs of the methods part, each prototype keeping every result's
bits, together an estimated fall of the part's geometric mean from 3.53
to about 2.9 on x86-64 and from 2.12 to about 1.8 on arm64:

- **`fourier-prepare-f64`**, 9.43 and 9.11 times FFTW's plan. `prepare`
  evaluates an 11-step series with 22 divisions for every one of 65,536
  points, though `turn` folds every angle into the first octant, so only
  8,193 pairs differ. Computing those and filling the rest by the octants'
  symmetries, copies and negations that commute with rounding: 83% fewer
  instructions, every table entry checked against the old for lengths 1
  to 600 and 1,200 to 38,400.
- **`fourier-real-f64`**, 2.32 and 3.82. `forward_real`'s post-pass forms
  every `complex.number` temporary on the stack, about 228 instructions
  an output for ten operations; on parts, 12% fewer instructions and 23%
  fewer cycles. At `f32` that also avoids the store-forwarding stall of
  `SR-3432`. `inverse_real` has the same shape.
- **`filter-fir-f64`** and **`filter-cascade-f64`**, 1.81 and 1.78. The
  FIR selects input or state under `if` on every tap; each output's taps
  split into the two ranges, in the same order, take 47% fewer
  instructions. The cascade copies each section's record every sample;
  two sections a pass with their state in locals take 64% fewer. The
  two-section form adds about 1 KB to `library-shared-filter` on firmware,
  far under 32 KiB.
- **`pde-grid-diffusion-f64`**, 3.95 and 3.66. Each node finds its place
  along each axis by a 64-bit division and remainder; counted as the
  nodes go by, 13% fewer instructions but 51% fewer cycles, the ones
  removed being divisions.
- **`learn-kmeans-f64`**, 8.04 and 3.76. The distance reloads the
  matrix's fields and checks each index; with them in locals, stepped by
  addition and checked once at the call, 35% fewer instructions. A
  malformed matrix then stops the program at the call rather than at the
  first bad index.
- **`optimize-bfgs-f64`**, 5.56 and 8.84. The three rank-one updates of
  the inverse Hessian fused into one pass, each element taking them in the
  same order: 23% fewer instructions. The rest of the multiple is GSL's
  method, which keeps no dense inverse; the routine states its own.
- **`distribution-normal-below-f64`**, 6.37 and 7.63. With unit
  deviation the standardization skips its division and Dekker product,
  which give back what they were given: 11% fewer instructions, results
  identical over 400,000 inputs.

Every firmware image these modules reach stays within its limit; the
prototypes measured 812 of them under every recorded limit. Size S.

Exit evidence: by `library_costs.py` on one machine of each kind, the
eight operations lower than their baselines, results against their
oracles and `fourier-vector-passes`' record; every firmware image these
modules reach within its limit; no other workload over its own.

Done: the seven rewrites the round prototyped, each keeping every
result's bits (D5860-D5865): `prepare` computes the first eighth of a
table whose length is a multiple of 8 and fills the rest by the octants'
symmetries; `forward_real`'s post-pass works on parts; the FIR's taps run
over the input and then the state; the cascade runs two sections a pass,
the second's coefficients read from its record each sample, since with
all ten in registers x86-64 spilled a product on a recurrence's path and
the cascade took 1.12 of its old time on the EPYC Milan; the grid's
diffusion counts each node's place as the nodes go by; BFGS fuses its
three rank-one updates; and a unit deviation skips the normal's
standardizing division. k-means now checks its matrices at the call, as
its routines' comments say. Timed by `library_costs.py --part methods`,
start and end on one machine each (`library-costs.md`, 2026-12-11), the
eight operations went on the EPYC Milan and the Cortex-X925 from 7.83
and 9.08 times their references to 1.20 and 1.34 (`fourier-prepare`),
1.89 and 3.86 to 1.38 and 3.16 (`fourier-real`), 2.48 and 1.84 to 1.29
and 1.37 (`filter-fir`), 1.33 and 1.50 to 0.83 and 0.92
(`filter-cascade`), 5.25 and 3.64 to 2.06 and 2.09 (`pde-grid-diffusion`),
8.51 and 3.73 to 7.31 and 3.48 (`learn-kmeans`), 5.92 and 8.61 to 4.70
and 5.66 (`optimize-bfgs`) and 6.14 and 7.49 to 4.98 and 5.67
(`distribution-normal-below`), every result agreeing with its reference;
the part's other operations retired the same instructions and none took
over 1.03 of its start's time unless its reference moved with it. The
part's geometric mean went from 1.33 to 1.09 on x86-64 and from 1.18 to
0.99 on arm64. The absolute arm64 times in the committed runs were taken
beside a neighbour's run, three lock files being in use on the arm64
host, so their ratios are the evidence; the batch takes one
whole-library run on its merged tree there. `firmware_limits.py` judged the 9,100 images the change since
`97816f0de538` reaches, the eight Xtensa images of
`r450-review-backend-large-routine` again alone at two workers after a
run's memory cap stopped their assembly, and the final cascade's 224
again: every recorded limit holds and every image fits.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair.

### R22.106 — Text's searches, case mapping and conversions

Status: complete
Depends on: R22.80

Five costs of the text part, each prototype keeping every result:

- **`text-find`**, **`text-replace`** and **`text-split`**, 7.58, 4.58
  and 10.42 times their C loops on x86-64. `text.occurrences`, `replace`
  and `split` search by Two-Way one byte a step, 34 instructions a byte
  for `text-find` against `memmem`'s 1.9. A 256-bit set of the sought
  bytes, skipping a start whose last sought position holds a byte outside
  it while no partial match is remembered, and a one-byte search by
  `find_byte_from`'s vectorized loop: 77.3%, 48.4% and 30.3% fewer
  instructions. What is left of `text-split` is the `for` loop's calls of
  its iterable through function pointers.
- **`regex-level`**, 9.48 times PCRE2's JIT: when every literal of the
  prefilter begins with one byte, skip to it by that loop: 29.4% fewer
  instructions, the other regex operations 0.8% to 1.3% more.
- **`unicode-lower`** and **`unicode-fold`**, 3.32 and 3.15 times ICU's:
  ASCII other than I, J, i and j, which tailorings change, mapped in a
  64-byte buffer appended whole: 21.8% and 21.9%.
- **`encoding-utf16-from-utf8`**, 3.17 and 3.69: no scalar takes more
  UTF-16 units than UTF-8 bytes, so a buffer as long as the source skips
  the counting pass, and the conversion still fails before it writes:
  35.3%.
- **`locale-integer-de`**, 3.20 and 3.64: digit strings of ten bytes
  index their digit directly, 5.1%. Parsing the pattern once a
  conventions value, about 30% of the operation by profile, was not
  prototyped and the item measures it.

The search's set adds 0.5 to 1.6 KB to firmware images that reach
`core/text`; each is checked against its lane or the set is hosted only.
Size S.

Exit evidence: by `library_costs.py` on one machine of each kind, the
operations above lower than their baselines, `regex-ip`, `-replace` and
`-compile` within their own; every firmware image that reaches
`core/text`, `strings/regex`, `strings/unicode`, `strings/encoding` or
`strings/locale` within its limit; no other workload over its own.

Done: the five costs, each result the same (D5497-D5501). Timed by
`library_costs.py` on a rented CCX33's EPYC Milan core at `x86-64-v3` and
on the Cortex-X925, start against end on one machine each, the runs kept
under `library-runs/2026-12-10-*`; multiples of the reference below are
x86-64 then arm64. `text-find` 5.68, 6.37 to 1.89, 2.41 times `memmem`'s,
`text-replace` 3.69, 5.37 to 2.20, 3.57 and `text-split` 8.60, 3.92 to
6.86, 3.90: the Two-Way search passes over a start whose last sought byte
is no sought byte, and one sought byte is searched for by the byte loop
(D5497); `find_byte_from` keeps its own loop, which a call of the shared
one cost `text-find-byte` 4.2% of its instructions. `regex-level` 8.69,
5.86 to 6.91, 4.16 times PCRE2's JIT, skipping to the one byte its
literals begin with (D5498); `regex-ip`, `-replace` and `-compile` took
0.999, 1.005 and 0.983 of their start's time on x86-64 and 1.043, 1.019
and 0.957 on arm64, where `encoding-utf16-to-utf8`, whose code did not
change, took 1.032. `unicode-lower` and `-fold` 2.83, 3.43 and 2.76, 3.25
to 2.25, 2.89 and 2.18, 2.74 times ICU's, ASCII runs written whole
(D5499). `encoding-utf16-from-utf8` 3.05, 3.72 to 2.06, 2.52, counting
first only when the caller's units are fewer than the source's bytes
(D5500). `locale-integer-de` 2.72, 3.63 to 2.09, 2.72 and
`locale-decimal-de` 2.26, 2.79 to 1.86, 2.35: a written number reads its
pattern's layout once rather than three to five times and indexes ten
ASCII digits, together 20.1% and 16.4% of the instructions, the digits
alone 5.1% and 2.0% as prototyped; reading it once a locale would need the
compiled patterns D3256 declined (D5501). Under QEMU every operation of the text part gave
the start's output at both sizes, and `library-text`'s `all 1` took 4.0%
fewer instructions. The median operation took 0.988 and 0.997 of its
start's time; `text-parse-f64`, whose instructions did not change, took
1.039 on x86-64. The search's additions and the ASCII runs are hosted only: batch 30's
gate found `runtime/core-text-parts` and `runtime/unicode-case-scalars`
852 and 660 bytes past RV32's 32 KiB at `none/off`, where they record no
limit, which `firmware_limits.py --base` had not built, selecting only
fixtures that record a limit or whose own sources changed (`SR-2746`). New cases: `runtime/core-text-find` passes starts over
whole, `runtime/unicode-text-contracts` lowers and folds runs past 64
bytes, and `runtime/encoding-utf16` converts into units as many as the
source's bytes and exactly as many as it needs. The ranked list
`library-costs.md` is left to the next whole run.
- **The batch.** Batch 30's gate 48630081391 passed on 9b5e6af04, its
  figures recorded in 7da4bc30c (gate 48642943775), and its boards run
  48651734709 passed every leg and every timing pair; boards 48630089453
  had passed them too and failed only its count of retried timing parts
  (SR-2895). Its second gate found `core-text-parts` and
  `unicode-case-scalars` past RV32's 32 KiB at `none/off`, met in the text
  above.

### R22.107 — A float's text parsed by Eisel and Lemire's method

Status: complete
Depends on: R22.80

**`text-parse-f64`**, 3.72 and 6.47 times glibc's `strtod`. Only
Clinger's fast path, at most 15 digits and a power of ten up to 22,
avoids the exact path through `core/big`, and the workload's 17-digit
values never take it. Eisel and Lemire's method, as Go's
`eiselLemire64`, between the two for up to 19 digits, falling back to the
exact path when it cannot decide: 65.5% fewer instructions, the
benchmark's 100,000 values identical to glibc's and the float-text
fixtures passing. Its table of 1,392 64-bit words, generated by a script
and held by a check as the other tables are, adds 12.7 to 20 KB, so it is
hosted only by `fixed if` and firmware keeps the exact parse. `f32`
parsing can take the same path. The item runs the Rust suite and
`scripts/big_oracle.py`'s float cases before it lands. Size M.

Exit evidence: by `library_costs.py` on one machine of each kind,
`text-parse-f64` lower than its baseline; the Rust suite of float parsing
and every float-text fixture passing on every hosted target; every
firmware image the same size as at the start; no other workload over its
own.

Done: on every hosted target `parse_f64` and `parse_f32` try Go's
`eiselLemire64` and `eiselLemire32` on up to nineteen digits between
Clinger's path and the exact one, one routine for both widths (D5517).
The table holds only the powers a scan reaches, 10^-342 to 10^308, 1,302
words where Go's has 1,392; `scripts/float_text.py tables` writes it to
`core/text/tens.ldn`, and the new `scripts/tests/test_float_text.py`
holds it and `powers.ldn` current, which no check did for `powers.ldn`
though D2754 said one did, a finding fixed here. Firmware keeps the two
old paths by `fixed if`, so `f64_bits` and `f32_bits` stand in both arms,
which SR-1979 records. No Rust suite of float parsing existed, so the
item made one: `runtime/float-text-rust-suite`, every input of Rust
1.99.1's own dec2flt tests, pinned by SHA-256 and checked against both
Python's exact rounding and every bit pattern Rust states (D5518).
Timed start against end in one run on each machine, `library_costs.py
--part text`, the runs kept outside the tree: `text-parse-f64` from 3.34
to 0.88 times `strtod` on a rented CCX33's EPYC Milan core, 74% less
time, and from 6.36 to 0.88 on the Cortex-X925, 86% less, every result
the reference's. No other text operation is more than 1.3% slower on
the Cortex-X925 or 1.9% on the EPYC but `text-replace`, 4.1% slower
there and 8.9% faster on the Cortex-X925, whose code the item does not
touch. The float-text fixtures and the Rust suite pass on x86-64 and
under RV64 QEMU, `scripts/float_text.py drawn` agreed on a million
`f64`s and `big_oracle.py`'s rounding check passed; the gate runs the
other hosted targets. Built by `firmware_limits.py` with the start's
library and the item's, all 5,608 firmware images keep their sizes; 126
differ in one immediate, a source file's number that `tens.ldn` moves
up by one.

**The batch.** Batch 31's gate 48676073848 passed on ab54015f9, its
figures recorded in cdeef7501 (gate 48690880694), and its boards run
48676079553 passed every leg and timing pair, its cycles recorded in
2cd068934. Its first gate also failed compiler-checks' fuzz run on a
defect older than the batch, a name naming nothing in a generic
routine's function-typed parameter reaching lowering; the batch's fix
refuses it with L0201 (ab54015f9).

### R22.108 — `core/sort`'s quicksort, `core/map`'s rebuild and `core/bits`' count

Status: complete
Depends on: R22.80

Three costs of the data part, each prototype keeping every result the
contract fixes:

- **`sort-f64`** and **`sort-u64`**, 1.86 and 1.75 times `std::sort` on
  x86-64 and 2.86 and 1.99 on arm64. `sort.sort` is heapsort, `sift_down`
  96% of it. Introsort, with the same contract of `O(n log n)` at worst,
  no allocation, bounded depth and no stability: 50.7% and 61.7% fewer
  instructions. Equal items may come out in another order, which
  `sort.sort` allows. It adds 1.5 to 5.1 KB, so firmware keeps heapsort by
  `fixed if`. `sort_by` takes the same.
- **`map-remove-u64`** and **`map-count-u64`**, 7.66 and 7.27. `rehash`
  is 31% of the first and admits each new bucket by a call of
  `mem.admit`; filled by R22.100's `mem.admit_copies`, 9.6% and 5.2%
  fewer instructions.
- **`bits-ones-u64`**, 7.82 and 5.63. `ones` on `u64` counts two 32-bit
  halves; one 64-bit count by the same method on 64-bit hosted targets:
  43.7% fewer instructions. A population count selected as `popcnt` or
  `cnt` would take 75%, but is under R16's bar on its recorded workload.

Size S.

Exit evidence: by `library_costs.py` on one machine of each kind, the
operations above lower than their baselines; every firmware image these
modules reach the same size as at the start or within its limit; no other
workload over its own.

Done: on every target but freestanding, `sort` and `sort_by` are
introsort (D5880): median of three, the smaller part recursed into,
heapsort after twice log2 n partitions and insertion below seventeen.
`sort` partitions without a branch on the comparison, Lomuto's scheme
with a conditional move, because Hoare's scans made `sort-f64` 1.15
times heapsort's time on the EPYC Milan for its mispredicted branches;
`sort_by`, whose comparison is a call with branches of its own, keeps
Hoare's. Freestanding keeps heapsort by `fixed if`. A map's rebuild fills
its buckets by `mem.admit_copies`, and `ones` on a `u64` is one 64-bit
count where the word is 64 bits (D5881). `runtime/core-sort-introsort`
sorts every length to eighty and four hundred items in eight
arrangements and answers McIlroy's adversary through `sort` and through
`sort_by` within twice heapsort's bound, on every hosted and firmware
place. Timed by `library_costs.py --part data`, start and end on one
machine each (`library-costs.md`, 2026-12-11): `sort-u64`, `sort-f64`,
`sort-by-record` and `bits-ones-u64` took 0.37, 0.51, 0.61 and 0.57 of
their start's time on the CCX33 and 0.34, 0.38, 0.56 and 0.44 on the
Cortex-X925; `map-count-u64` 0.98 and 0.94; `map-remove-u64` 0.92 on
x86-64 but 1.04 on arm64, where it executes 8.1% fewer instructions and
its rebuild's probes of the freshly filled buckets miss more (Q-1153,
answered: the change stays). The absolute arm64 times in these runs were
taken beside a neighbour's run on the same host, three timing locks then
being in use, so their ratios are the evidence. No other operation took over 1.02 of its
start but arm64's `map-lookup-bytes`, 1.06 with the same instructions;
on batch 33's merged tree, beside R16.86's smaller ARMv6-M branches,
`runtime/map-firmware-seed` at `none/off` no longer fits the Cortex-M0
reference's 32 KiB, 516 bytes over for the `mem.admit_copies` its rebuild
instantiates, and its row records that limit again. No member grew
`runtime/r420-map-failure-rollback`'s stack, 4,176 bytes at the guard with
and without the rebuild: its RV32 image at `speed/auto` had never run on
esp32c3 and sifive-e, over their 32 KiB of flash under its selected-image
limit, and runs now that R16.78 took it to 30,416 bytes; the bytes are the
fixture's own, `failure_case`'s 3,080-byte `[385]u64` and the map's failure
path, the limit `mps2-an505` already records, so the two lanes' new stack
limits record a property of the test program, not a compiler defect.

**The batch.** Batch 33's gate 48938005379 passed on 2f2f101f2, its
figures recorded in f4f008bf9, and its boards run 48938007617 passed
every leg and timing pair. Its first gate, 48924205992, ran r420-map-failure-rollback on the
RV32 lanes for the first time, and 9650988ff records that fixture's
own stack there.

### R22.109 — `core/pool`'s free slots kept as a stack

Status: complete
Depends on: R22.80

Planned on the maintainer's answer to Q-1045 (2026-12-10): the pool
reuses the most recently freed slot. **`pool-allocate-free`**, 9.98 and 15.29 times a C
free list: 58% of it is the heap of free indices that keeps the pool's
promise to reuse the lowest free index. Kept as a stack, initialised so
the first allocations still take slots 0, 1, 2 and on, the same steps
take 74.8% fewer instructions and the firmware image of
`library-shared-pool` 372 to 852 bytes less; it reuses the most recently
freed slot instead, and the module states that order in place of its
promise. Size S.

Exit evidence: by `library_costs.py` on one machine
of each kind, `pool-allocate-free` lower than its baseline, the pool's
fixtures and documentation stating its order; no other workload over its
own.

Done: the free indices are a stack in the records' `free_index` fields,
pushed by a free and popped by an allocation in constant time, and
`pool.over` stacks the slots from the highest down so the first
allocations still take 0, 1, 2 and on (D5537, partly superseding D197).
`provider`'s comment, `docs/library.md`, `core/README.md` and the
`allocation.reclamation` row state the order, and
`runtime/r420-pool-provider` and its Cortex-M0 counterpart hold eight
slots freed in one order coming back in the reverse. Timed by
`library_costs.py --part data`, start and end on one machine each,
`pool-allocate-free` went from 8.46 to 2.52 times the C free list on the
EPYC Milan and from 15.28 to 3.70 on the Cortex-X925; a million steps
execute 75.8% fewer instructions on x86-64 and 79.7% fewer on arm64, and
`library-shared-pool`'s firmware image is 420 to 1,064 bytes smaller at
every place and profile (`library-costs.md`, 2026-12-10). No other
operation of the part took over 1.02 of its start's time but arm64's
`map-lookup-bytes`, 1.06, with the same instructions at both ends: the
map's code moved after the pool's.

**The batch.** Batch 31's gate 48676073848 passed on ab54015f9, its
figures recorded in cdeef7501 (gate 48690880694), and its boards run
48676079553 passed every leg and timing pair, its cycles recorded in
2cd068934. Its first gate also failed compiler-checks' fuzz run on a
defect older than the batch, a name naming nothing in a generic
routine's function-typed parameter reaching lowering; the batch's fix
refuses it with L0201 (ab54015f9).

### R22.110 — `core/map`'s buckets in 16 bytes

Status: planned
Depends on: R22.80

Planned on the maintainer's answer to Q-1046 (2026-12-10): a map holds
at most 2^32 entries on every target. A `core/map` bucket is 32 bytes, its state, the dense
index and two links of the insertion-order walk, so 100,000 keys take
262,144 buckets and 8 MiB, against khash's 12 bytes a bucket. With the
index and links as `u32`, a bucket is 16 bytes: the same instructions,
38% fewer last-level cache misses on `map-remove-u64`, and on a rented
CCX33, five interleaved rounds, `map-remove-u64` 24.6% and `map-count-u64`
20.1% less time beyond R22.108's rebuild (28.4% and 24.2% from the base).
`map-lookup-u64` did not move beyond its spread. Inserting past 2^32
entries fails as running out of memory does, and the module says so; the
32-bit targets have that limit already. A
layout after CPython's compact dictionary, indices into the dense arrays
and no links, would go further and was not prototyped. Taken after R22.108,
which changes the same file. Size M.

Exit evidence: by `library_costs.py` on one machine
of each kind, the map operations lower than their baselines, k-nucleotide
timed; the stated limit refused as the module says; every firmware image
that reaches `core/map` the same size or within its limit; no other
workload over its own.

### R22.111 — `numeric/statistics`'s `descriptive_sum` loop

Status: planned
Depends on: R22.80

Planned on the maintainer's word of 2026-12-12 for the library half of
SR-3783, split into SR-3785 (the compiler half — promoting named results
to registers across a loop — stays open in SR-3783 for planning of the
next roadmap's optimization items). R22.83 (`0ba98f0e9`, merged into
batch 32 at `f3789f75e`) moved `descriptive_mean`'s loop in
`numeric/statistics/descriptive.ldn` into `descriptive_sum`, which has
named results `(sum, finite, same)` and tests `math.is_finite(x)` and
selects `value * factor` on every element. In the emitted arm64 code the
loop grew from 54 to 127 instructions: `is_finite` inlines `classify_f64`'s
ladder per element, and the named results are loaded from and stored to
the stack at every iteration.

On the Cortex-X925 (core 9, release `refine`), **`statistics-variance-f64`**
and **`statistics-variance-f32`** (`statistics.moments_of`) slowed by
1.66× and 1.68×, from 2.05 to 3.41 ms and from 2.00 to 3.36 ms
(`632f7463c` against `f3789f75e`), with batch 33 (`79804b1c6`) at 3.00
and 2.95 ms (1.47× and 1.48×) and the GSL reference unchanged at about
121 ms; on x86-64 the whole-library runs of 2026-12-10 and 2026-12-11
show the same step, 1.62× and 1.87× (pre-R22.83 about 2.4 ms on a CCX33;
`library-costs.md`). The item's agent measures these operations again on
its own base before acting on the cited figures.

Bounded to `numeric/statistics/descriptive.ldn` (no compiler or backend
change): keep `sum`, `finite` and `same` in locals inside
`descriptive_sum` and assign the named results after the loop; hoist the
per-element scaled select (`value * factor`) out of the unscaled loop
where the code allows (the loop also carries the `same`-value test
`value == values[0]` that the pre-R22.83 loop lacked); and drop the
per-element `math.is_finite(x)` test. A finite final sum proves every
element finite; only on a non-finite sum does `descriptive_mean` need to
tell overflow of finite values from a real NaN or infinity, by rescanning
`values` on that rare path only (which also serves the scaled retry).
Results remain bit-identical on finite inputs, and R22.83's non-finite
and sum-overflow behaviour remains pinned by `runtime/statistics-moments`.
Size S.

Exit evidence: by `library_costs.py --part methods`, measured base
against change on the item's own base on one machine of each recorded
kind (x86-64 and arm64), `statistics-variance-f64` and
`statistics-variance-f32` back to at most their pre-R22.83 times (about
2.05 and 2.00 ms on the Cortex-X925, about 2.4 ms on a CCX33) — or, if
the library change alone does not reach the old time, the item states
what remains for SR-3783's compiler half and records the measured
remainder in SR-3783; results bit-identical; R22.83's non-finite and
overflow-handling behaviour (D5743) kept and pinned by
`runtime/statistics-moments` and `runtime/measure-library-methods`; no
other workload over its own baseline; SR-3785 deleted on completion.

### The library's continuous items

Numbered on from R22.90, each is added when it is taken up, or planned
when an item or a round of measurement splits it off, as the round of
2026-12-05 planned R22.93 to R22.98, with its own status and a dependency
on R22.80. By measured gain for its effort that round ranks R22.93 first,
then R22.96, R22.95 and R22.94, which touch different files of `core/big`
and `numeric/dense` and may run side by side; R22.97 replaces R22.96's
blocks, and R22.97 and R22.98 wait on R16's items. Each takes one cost from R22.80's ranked list, in any part of the
library. Exit evidence: the cost measured lower against its R22.80
baseline, and no other workload over its own.

R22.103 to R22.110 are the round planned on 2026-12-10 from
`library-costs.md` as R22.100 ranked it on 2026-12-09, every operation
above about three times its reference that no item held measured again
on main at `b097f4094`, each remedy a prototype that kept its results.
By measured gain against effort it ranks R22.105, R22.106, R22.104,
R22.103, R22.108, R22.109, R22.110 and R22.107. Each touches its own
modules, so all may run side by side but R22.110, which follows R22.108
in `core/map`; R22.109 and R22.110 are planned on the answers to Q-1045
and Q-1046. Together
their prototypes took `library-data`'s instructions 11.2% lower,
`library-text`'s 8.5% and `library-numbers`' 8.3%, and the methods
part's mean an estimated 3.53 to 2.9 times its references on x86-64.

### R22 gate
Each addition on every target its namespace admits, with its oracle; each
generated table held by its check; the ten programs measured by the kept
script. Once R22.80 is complete, the library's baselines are a standing
invariant every push keeps, as R16's are.

## R23 — Install routes

Four routes to an installed `refine`, which the maintainer added on
2026-11-20. Today a release archive (Linux x86-64, Linux arm64 and macOS
arm64, the Linux ones linked against glibc), nix, which builds from source
in minutes, a Homebrew tap kept outside the repository, and a build from
source are the ways in; a newcomer on NixOS, Alpine or in a container has
none that is quick. These items make the releases that exist reachable:
they add steps to the release recipe and the flake, and make no release
and change no version, which stay outside this roadmap. Package
repositories (apt, rpm, the AUR) and further hosts (Windows, an Intel Mac,
FreeBSD) are not among them; R21 owns Windows and `refine` on FreeBSD.

Their dependencies are inside the phase, so each may start beside the
serial lane's item, as R17.50 did; while R19 to R22 have an item, the
pointers keep naming it. An item that changes a step of the release
recipe writes that step into `docs/process.md`. The recipe, a declaration
commit, the gate, the tag, the release workflow's publication and the
commit that records the published hashes in the flake, is written today
only in comments of `.github/workflows/release.yml` and `flake.nix`, so
the first such item writes the whole recipe down.

### R23.10 — Container images on releases

Status: complete
Depends on: none

Two images under `ghcr.io/701-dev`, for Linux amd64 and arm64 in one
manifest each, published by the release workflow and only at a release,
never from main or a commit. The user image holds a release archive's
prefix (`bin/refine`, `libexec/landin`, `lib/landin`) and the C compiler
and binutils `refine` links with, under the GNU triplet name it asks for
(`libexec/landin/<triplet>-gcc`, as `flake.nix`'s `refineBin` arranges);
it is built from the two Linux release archives without compiling. The
contributor image is the pinned GNAT and GPRbuild environment for building
the compiler, grown from `environments/linux-amd64/Containerfile` with an
arm64 counterpart; it reads `environments/pins.sh`, so `check.py`'s pin
agreement covers it. Neither carries a Cortex-M, RISC-V or Xtensa
toolchain; the installing documentation says how a user adds the
dependencies for a cross build, and that debugging inside a container
needs `--cap-add=SYS_PTRACE`. A base image's packages move only at a
release. Whether a release also moves a `latest` tag is Q-65.

Exit evidence: a gate job that builds the user image from the gate's
packaged release compiler and compiles and runs the first program inside
it, as `outside-user-stock` does outside one, on amd64 and arm64; the
contributor image built and the compiler built inside it, in the gate or,
where its cost forbids, in the release workflow; the release workflow
building and checking both images before its approval and pushing them
after it, shown on a run whose push is withheld; both images in the
installing documentation and `docs/capabilities.md`; the release recipe's
image step, and how to check a published image, written in
`docs/process.md`. The first published images are the next release's
evidence, not this item's.

Done: `environments/images/user.Containerfile` unpacks a Linux
release archive into `/usr/local` over Debian 13's own `gcc` and
`libc6-dev`, whose driver names `refine` already asks for, so no
`libexec/landin/<triplet>-gcc` link is made (D1667);
`environments/images/contributor.Containerfile`, the former
`environments/linux-amd64/Containerfile`, installs the toolchain through
`pins.sh` for amd64 or arm64 and names no version, and `check.py` holds
both recipes to the pins (D1668). `scripts/container_image.py` builds,
checks, saves and publishes both; the gate builds the user image from its
packaged compiler in `outside-user-stock` and `arm64-release` and runs
the first program in it as the README says. `release.yml` builds and
checks both images, the contributor one by building the compiler inside
it, and assembles each into one two-platform index before the approval,
then pushes and attests them after the release is public, tagged with the
version alone (Q-65's default); a `rehearse` dispatch runs all of it on
any ref and publishes nothing (D1669). Rehearsal run 44823357861 on
c0cf27628 is the run whose push is withheld; its two predecessors found
that an untagged commit's compiler is `refine dev` and that podman could
not push a list made from loaded archives, now assembled with skopeo. It
also measured that GDB in the user image stops at `main` without
`--cap-add=SYS_PTRACE`, which then only leaves the address-randomisation
warning in place, so the README says that instead. `docs/process.md`
writes the whole release recipe down in a section of its own, image step
and published-image checks included. Gate run 44823246775 on c0cf27628.

### R23.20 — Nix installs the prebuilt compiler

Status: complete
Depends on: none

`nix profile install github:701-dev/Landin` builds `refine` from source,
which takes minutes, though the flake already has `refine-bin`, the
published release archive for the same three hosts, which the installing
documentation does not name; and the flake defines no `apps`, so `nix run`
has nothing to run. The route the documentation gives takes the prebuilt
compiler on a host the release covers and the source build elsewhere, and
`nix run github:701-dev/Landin -- ...` runs `refine`. The source build
stays one name away for a contributor and for a host without an archive.

Exit evidence: `nix profile install` and `nix run` of the documented
reference fetching the release archive rather than compiling, and the
source build still reachable, in the gate's flake jobs; the installing
documentation giving both commands; the release recipe's flake-hash step
in `docs/process.md` checking `nix run` against the newly published
archives before that commit is promoted.

Done: the flake's default package is `refine-bin`, the release archive,
on every system whose release hash it records, all three today, and the
source build stays `#refine`; `apps.default` runs `bin/refine` from the
default, so `nix run github:701-dev/Landin -- ...` runs the released
compiler (D1707). The README gives `nix profile install`, `nix run` and
`#refine`, and keeps `profile install`, which Nix 2.34 calls an alias of
`add`, because older Nix has no `add`. `scripts/nix_route.py` installs the
flake into a scratch profile and holds it to the `refine-bin` store path
and version, runs the first program through `nix run`, and refuses a
`#refine` that is not the source build; the gate's `flake-compiler` leg runs it after building both
packages, and `test_nix_route` holds its refusals. The release recipe's
flake step runs it on the branch that moves the hashes and checks
`nix run github:701-dev/Landin -- version` once that is on `main`. Gate
run 44873069309 and boards run 44875115933 on the merged tree ee4d03e55.

### R23.30 — A one-line install script

Status: complete
Depends on: none

A script a user pipes from `curl` into `sh`: it names the release archive
for the host it runs on, downloads it and its `.sha256`, refuses on a
mismatch, unpacks it into a directory of the user's choosing or a default
under the home directory, and says what to put on `PATH`. A host no
archive serves is refused with the routes that do serve it. It installs a
named version or the newest, and says it can check the archive's
attestation with `gh` when that is installed. Where the script is served
from, the address the documentation prints, is Q-66.

Exit evidence: the script run in the gate on Linux x86-64, Linux arm64
and macOS arm64 against the gate's packaged compiler served as a release
would be, installing a program that runs the first program, and refusing
a damaged archive and an unserved host, each in a control; the
installing documentation's command; the release recipe's step that checks
the script's archive names against the assets the release workflow
publishes, in `docs/process.md`.

Done: `install.sh`, served unchanged at `https://www.701.dev/install.sh`
(Q-66's answer), which the site's render copies from the repository,
installs the host's release archive into `~/.landin` or `--dir`, the
newest release or `--version`, after checking it against its `.sha256`;
it replaces an earlier install whole, refuses a directory holding anything
else, edits no shell profile, prints the `PATH` line and, when `gh` is
installed, the attestation commands; it refuses a host no archive serves,
NixOS and a Linux without glibc's loader among them, naming nix and the
source build (D1747). `scripts/install_check.py` serves a packaged
compiler from 127.0.0.1 in a release's layout and runs the script against
it: the newest and a named version installed and running the first
program, a reinstall, a foreign directory, a damaged archive, a missing
version and two unserved hosts refused; the gate runs it in `release`,
`arm64-release` and `darwin-host-release`, and
`test_install_script` runs the cases against a stand-in archive and holds
the script's names to `release.yml`'s. The README gives the command first
among six routes, and the release recipe's check of the published
release runs `install_check.py --published`, holding the names to the
release's assets, and the documented command. Met on the way and fixed:
the links check would race the Pages deployment on the push that
publishes the script, so `lychee.toml` leaves that one address to the
render and the recipe. Q-65 is answered too: version tags only. Gate run
44896732794 and boards run 44898787764 on the merged tree 366a121d2.

### R23.40 — Whether a static Linux `refine` can be built

Status: complete
Depends on: none

A Linux `refine` linked statically, against musl, would run on Alpine,
NixOS and a minimal container without the glibc loader the Linux archives
ask for. Nobody knows whether the pinned GNAT makes that hard: its runtime
is built for glibc, and its tasking, exceptions and the C adapters each
need a look. This item looks, tries a static build of `refine` and the
split commands on Linux x86-64 and arm64, and writes what it found, with
the cost and the toolchain it would pin, under `roadmap/inputs/`.

Exit evidence: the finding in `roadmap/inputs/`, with a static `refine`
that passed the release test program if one was built; R23.50 confirmed or
rewritten to match, or, if it cannot be done at a cost worth paying, a
question asking the maintainer to retire it.

Done: the pinned GNAT links `refine`, its four split commands and the
test program statically against glibc with no source change: the GNAT
runtime was static already, nothing calls the name service, `dlopen` or
`iconv`, and the build only adds `-largs -static` or `-static-pie`. On
Linux x86-64 both builds passed the whole release test program, 1279
cases each. The arm64 build, made under emulation, passed the suites it
reached before runtime fixture execution, which emulation could not finish;
R23.50's gate job runs it natively. Both architectures' archives ran in
Alpine 3.24's minirootfs with no glibc, the first program through Alpine's
`gcc` and five `--link=libc` fixtures against musl. The archive grows
3.7 %. musl would need a GNAT 16.1 toolchain built and maintained by the
project, since none is published, for no reach static glibc lacks; the
finding is `roadmap/inputs/static-linux-refine.md`, R23.50 is rewritten to
it, and Q-116 asks whether the static archive replaces the glibc ones,
defaulting to yes. Met on the way and fixed: the flake's `aarch64-linux`
shell and `refine` package did not build, GPRbuild's arm64 archive wanting
`libgmp.so.10`, which the flake now supplies. Rows `SR-1515` to `SR-1517` hold
what outlives the item.

### R23.50 — A static Linux archive

Status: complete
Depends on: R23.10, R23.30, R23.40

The release workflow publishes a Linux `refine` linked statically against
glibc with `-static-pie`, for x86-64 and arm64, as R23.40 found it builds
with the pinned toolchain and no source change
(`roadmap/inputs/static-linux-refine.md`); a musl build is not attempted,
since no published GNAT targets musl. The static archive takes the glibc
archives' names and the dynamic one is published beside it, as Q-118
answered, reopening Q-116.
The install script takes it on a musl or NixOS host, and the user image
takes it where it makes the image simpler. The archive carries glibc's
licence and names the glibc it holds, and the build is refused when a
static link prints glibc's warning that a call needs that glibc's shared
libraries at run time.

Exit evidence: a gate job that runs the packaged static compiler on
Alpine and in an image with no C library of its own beyond the linker it
needs, compiling and running the first program and the `--link=libc`
runtime fixtures against musl, or a row for each that does not run there;
the release test program passed by the static build on both
architectures; the install script choosing it on Alpine in its control;
the archive in the installing documentation; the release recipe's step for
it in `docs/process.md`.

Done: a Linux release build links `refine`, its split commands and the
test program with `-static-pie` (D1787): `scripts/env.sh` chooses the
link and `landin_common.gpr` applies it, so every release lane tests what
a release publishes. A release publishes it under the platform's name and
the dynamic archive beside it as `-dynamic`, built again in the release
workflow alone, and `install.sh --variant static|dynamic` chooses, static
by default (D1791, Q-118, which reopened Q-116). A static link that warns
is refused, and
`scripts/package.sh` packages one with `LICENSE-GLIBC` and `NOTICE-GLIBC`
from the host's `libc6-dev` (D1788); whether naming Ubuntu's source
package meets the LGPL is asked as Q-117. `install.sh` no longer refuses
a host by its loader but an archive whose `refine` does not start there
(D1789). `scripts/static_check.py`, in `release` and
`arm64-release-checks` and in the release workflow before approval, runs
the packaged compiler alone in an empty root and, on Alpine 3.24.4,
installs it with `install.sh`, runs the first program and links all 19
`link: libc` runtime fixtures against musl, 31 checks passing on both
architectures (D1790); `arm64-release` passed the whole release test
program with the static build natively, 1279 cases. The user image keeps
Debian's `gcc`, which it needs to link, and takes the static archive
unchanged. The README records the musl and jemalloc build the spike
tested, which the project neither builds nor publishes, and what making
one needs; the host-target refusal it met, `SR-1518`, R21.10 fixed. Met on the way
and fixed: glibc's static start kills an
executable naming a run path, which the gate's release lanes built
without `-R`, so `build.sh` adds it; the reuse check then refused the
`-R`; the dynamic archives' undocumented floor of glibc 2.38, from one
symbol, now in the README; `SR-1517`, `package.sh` refusing another
architecture's executable first; and `SR-1515`, the static build being
the release mode `test.sh` runs; and `package.sh` writing gzip under any
suffix, now refused. Gate run 44944750687 and boards run 44947292024 on
8e552c427, and release rehearsal 44944776550, which built and checked both
archives of each Linux architecture.

### R23 gate
Every route in the installing documentation and exercised by the gate or,
where only a release can, by the release workflow; the release recipe
written in `docs/process.md` with each route's step.

Claimed after R23.50, on main `77cedfc27`, as Q-142 answered: every
item's completing commit passed its gate and boards dispatch. The full
[pass](https://github.com/701-dev/Landin/actions/runs/44944750687) on
`8e552c427`, which main's gate reused, exercised five of the README's six
routes: the install script through `install_check.py` in `release`,
`arm64-release` and both `darwin-host-release` shards; the release archive
as the packaged compiler, with `static_check.py` in `release` and
`arm64-release-checks`; the user image in `outside-user-stock` and
`arm64-release`; nix through `nix_route.py` in `flake-compiler`; and the
source build in every lane. The release workflow checks both archives of
each Linux architecture and both images before its approval, shown by
rehearsal 44944776550. Homebrew, which only a release can exercise, is
checked by hand in step 8 of the release recipe, which `docs/process.md`
writes down with each route's step.

## R24 — The library by subject

The maintainer added this phase on 2026-12-03. `core/*` holds 52 modules
and about 86,000 lines, and more than half of it is mathematics: R22 put
every numerical module there because the namespace says where a module is
available, and all of them are freestanding. The name no longer says what
a reader finds. This phase moves whole subjects out of `core/*` into
namespaces of their own, one subject an item, each as available as
`core/*` is.

One thing stands in the way and comes first. An atom has no text of its
own, so `core/failure` holds a phrase for every failure atom of the
library in one closed `match`, and imports each module that declares one;
`hosted/system/failures.ldn` repeats every arm to add an errno. The
bottom of the library imports upwards, a program's own atoms do not fit
the list, and a third-party library's never could. The rule the
maintainer set is that everything may import a `core` module and no
`core` module imports everything else, so the words must come from the
declaration.

The moves are breaking: an import path changes. There is no window. Each
item lands on main with the rows that let `refine fix` rewrite a
program's imports, as R19.40's aid did for R20's renames, and the old
path is refused with the new one named. R24 keeps no breaking list of its
own, as R20 kept `roadmap/inputs/breaking-list.md`: what an item breaks is
its rows of the removed-name table (D2129's `Landin.Modules.Removed`) and
its section of [`core/README.md`'s migration notes](core/README.md#migration-notes).

### R24.10 — A declaration's name and summary

Status: complete
Depends on: none

Two members of the `compiler` namespace, as the maintainer chose on
2026-12-03. `compiler.name(x)` is the spelled name of a declaration and
`compiler.summary(x)` the first paragraph of its doc comment (D254), its
lines joined by single spaces so that `refine fmt` rewrapping it changes
nothing; a declaration with no doc comment gives its name. The operand's
type decides the case. An operand of an atom type answers for the atom it
holds, at run time through a table of the atoms its type admits, and
folded where the atom is written by name. Any other operand must name a
declaration, a routine, type, field, binding or module, and the answer is
a constant. Only the texts a program asks for are emitted (D296).

It is the name and summary of one declaration the program points at. A
type's fields or a set's atoms listed is another feature, which
serialization may want and this item does not open: there is no
compile-time execution and no reflection here.

The item decides and records what the choice left open: how an atom is
represented at run time and what the table costs, measured on Cortex-M0;
the form of a name from another module, `dense.singular` being the
expectation; what a local, a parameter and a field give; and that a doc
comment's summary is now program data, which the tour says where it
teaches doc comments.

Exit evidence: the two members specified in `spec.md` with their
decisions and taught in `tour.md`; positive and negative fixtures for
each operand kind, and a runtime fixture on every target that words a set
mixing a library atom with the program's own; the grammar, the
formatter, the language server's hover and the highlighters agreeing; the
Cortex-M0 cost of the table stated.

Done: `compiler.name(x)` and `compiler.summary(x)` (D4218-D4221), checked
and lowered through `Landin.Stages.Naming`, which now holds the doc-comment
reader the hover used alone, so a summary is the first paragraph of what a
hover shows. An operand that names nothing is the new L0699, a wrong count
L0327, an `else` or a `try` L0329. An atom held at run time is compared
with each atom its type admits but the last: on Cortex-M0 at the size
objective about 22 bytes of code an atom of the set, 44 for two atoms, 88
for four, 176 for eight and 364 for sixteen, plus each text and a NUL, and
nothing for a program that never asks, as the maintainer chose answering
`Q-709`. Another module's declaration is spelled as the asking module
writes it, `mem.not_found`, as the maintainer chose answering `Q-710`; a
module is its path and a predeclared scalar its spelling. Pinned by `runtime/declaration-name-and-summary` on every
target, Cortex-M0's corpus included, `positive/declaration-text-operands`,
`negative/declaration-text-names-nothing` and
`negative/declaration-text-call-contract`; the grammar needs nothing new,
the editor grammar parses the fixtures, and the tour teaches both members
at [0030] and [1560]. Filed: `SR-2796`, a `compiler` call in a module
value refused first as a field selection, and `SR-2797`,
`add_fixture.py` taking a positive fixture that imports the library.

Landed in batch-18, with R24.30, the records renewal, the documentation
fixes and the register sweep of 2026-12-03b, on gate 47185345809 and
boards 47185360623, whose legs were batch-16's passed run 47035286937 on
the same board identity; its second push carried the checker fix
660982ead, a struct with no layout no longer followed into its fields,
for the server fuzz's seed 502785 in gate 47165190065, pinned by
`negative/struct-image-of-a-refused-struct`.

### R24.20 — Failure words from their atoms

Status: complete
Depends on: R24.10

Every failure atom of the library takes its phrase as the summary of its
doc comment, the sentence it carries today following as the comment's
second paragraph. The words then need no module: a program writes
`compiler.summary(problem)` for any atom set, its own atoms and a third
party's among it, `refine fix` rewrites `failure.words` to it, and the
arm an atom `hosted/system/failures.ldn` repeats goes; an errno keeps the
words `platform/posix` gives it. The phrases a program prints today are
the phrases it prints after.

`core/failure`'s list has a second use the words do not explain:
`failure.reason` is the set a fibre's or a thread's work may fail with,
in `core/fibre` and `hosted/thread`, so today that work may fail with an
atom of `core/*` and no other. The item replaces it, a group generic over
its work's failure set being the expectation and an atom type that admits
every atom the alternative, which would be a language rule and so a
question for the maintainer. `core/failure` leaves when both uses have:
the maintainer's expectation on 2026-12-03, unless the shared atoms below
take its name.

The library also lends atoms across modules: `mem.out_of_memory` is
written 501 times in `core/*` and `mem.not_found` 231, by modules that
have nothing to do with memory, `learn` fails with `dense.not_converged`,
and `geometry.singular` stands beside `dense.singular`. Whether the
shared ones take one home at the bottom of the library, and which, is a
question for the maintainer when this item starts; the default is that
they stay where they are.

Exit evidence: no list of the library's atoms anywhere, `core/failure`
gone or holding only atoms, and no module of `core/*` importing a module
that imports it; every phrase of today's `failure.words` printed
unchanged, pinned by the fixtures that print them; a fixture wording a
mixed set without a `match`, and one joining a group whose work fails
with the program's own atom; the library's guide and reference saying
where an atom's words come from; the size baselines moved and explained.

Done: every failure atom of the library, `platform/posix`'s errnos among
them, begins its doc comment with the phrase it was worded by before, so
`compiler.summary(problem)` words any set of atoms, a program's own and a
third party's among it, with no `match` (D4280). `core/failure`,
`failure.reason`, `failure.words`, `system.reason`, `system.words`,
`posix.words`, `args.words` and `regex.words` are removed: L0696 refuses
each naming what replaces it, `refine fix` writes each `words` call as
`[]u8(compiler.summary(...))`, and drops an import of `core/failure` from
a file that uses only its words. A group of fibres or threads is generic
over its tasks' failure set (D4279), so `core/fibre` imports `core/mem`
alone and no module imports `core/failure`, which is gone. That needed a
routine's error set to be one of its type formals (D4278): the resolver
bound no formal there, and deduction of a function argument's set into
the one-member union a `!` parses to failed with no report and left the
call to a lowering defect, both fixed here. The parser and hosted debugger
workloads' closures lost 148 sources, and `check.py` holds every atom a
library routine fails with to a phrase. Pinned by
`runtime/failure-words-every-phrase`, every phrase the removed routines
gave, printed unchanged; `runtime/failure-words-own-atom`, a mixed set
worded without a `match`; `runtime/fibre-group-own-failure` and
`runtime/thread-join-first-failure`, groups whose tasks fail with the
program's own atom; `runtime/generic-error-set-formal`,
`negative/generic-error-set-not-atoms`, `negative/library-failure-removed`,
`negative/library-failure-reason-removed` and
`negative/library-words-removed`. The library guide's "A failure in words"
and the reference say where an atom's words come from. The size baselines
moved, recorded for Linux and Windows: a hosted program no longer reaches
`core/failure`'s eight modules through `hosted/system`, so it declares
fewer atoms and their codes are smaller, which moves immediates and
tables by tens of bytes, and the fibre and thread workloads name their
own sets and execute 100 to 350 more of their millions of instructions
on RV64, the bridge's larger record; firmware images are unchanged, and
Darwin's and FreeBSD's figures are the batch gate's to record. The
maintainer answered [Q-730](roadmap/questions/Q-730.md) on 2026-12-04:
the atoms modules share stay where they are, and `core/failure` is gone. Filed: `SR-2838`, a failure's words written as bytes, and
`SR-2839`, a group's call naming every argument.

Landed in batch-19, with the register sweep of 2026-12-04 and the
answers to Q-729 and Q-730, on gate 47513442755 and boards 47513449414,
whose legs ran fresh on a new board identity; no hardware record moved.
Its second push carried the fixes for gate 47327466244: `refine fix`
leaves a call bare under `lenof`, whose operand `[]u8(...)` cannot be,
and the two Windows events fixtures and the Cortex-M counterpart name
`io.io_failed` in their failure sets; and Darwin's and FreeBSD's sizes
recorded from that gate. Its third push raised the `measure-time` jobs'
limit from 120 to 180 minutes on the maintainer's word: R24.20 moves
every image, so each job timed all 228 distinct pairs rather than the 48
of the batches before it, and a slow runner was cancelled at 120 minutes
three times, in boards run 47327491061 and both attempts of 47363265137;
in 47513449414 the arm64 job took 124 minutes.
Filed: `SR-2858`, `--base` selecting a fixture the change deleted, and
`SR-2869`, a watch ended by an answer the shared poller did not expect.

### R24.30 — Library roots in one table, and a module that moves

Status: complete
Depends on: none

The compiler names `core`, `hosted` and `platform` in five packages, and
`add_fixture.py` and `emit_manifest.py` name them again. This item makes
them one table, each root with its availability, so that a fourth is one
row; and gives the removed-name table a row for a whole module that
moved, which `refine fix` applies to an import and to nothing else, the
refusal of the old path naming the new one.

The roots themselves are the maintainer's, asked when this item starts:
the name of the numerical namespace, `numeric/*` being the default, since
`math/*` beside a `core/math` that stays reads as one thing and a project
is likelier to hold a `math/` directory of its own; which modules stay in
`core/*` beside `math`, `bits`, `big` and `random`, `complex` and
`fractional` being the two in doubt; and the name of the namespace
R24.50 fills, which cannot be `text/*` beside `core/text` for the same
reason.

Exit evidence: one table of roots that the loader, the availability
check, the import suggestions, the debug adapter and the two scripts
read; `spec.md`'s rule for a subject namespace, as available as `core/*`;
a module move applied by `refine fix` in a fixture, with the refusal that
names the new path; the questions answered and recorded.

Done: `Landin.Library_Roots` holds the roots, each with its availability,
Everywhere, Hosted or Scoped, and the loader, the availability check, the
import suggestions, the debug adapter's source map, the checker's library
test and every message that lists the roots read it;
`scripts/library_roots.py` reads the same table for `add_fixture.py` and
`emit_manifest.py` (D4238, with the rule for a subject namespace).
`Landin.Modules.Removed` gained a table of whole modules moved, which the
loader consults for an import the library no longer holds: L0696 names
the new path and its exact fix rewrites the import alone (D4239). Its
first rows are the two moves releases 0.2.0 to 0.2.7 shipped, `core/c` to
`platform/c` and `core/heap` to `hosted/heap`, pinned by
`negative/library-module-moved`. The maintainer answered
the questions on 2026-12-03: [Q-714](roadmap/questions/Q-714.md), the
numerical namespace is `numeric/*`; [Q-715](roadmap/questions/Q-715.md),
`core/complex` and `core/fractional` move with the numerical libraries;
and [Q-716](roadmap/questions/Q-716.md), the namespace of R24.50 is
`strings/*`, chosen over the recommended `writing/*`. R24.40 and R24.50
add each as one row of the table.

Landed in batch-18, with R24.10, the records renewal, the documentation
fixes and the register sweep of 2026-12-03b, on gate 47185345809 and
boards 47185360623, whose legs were batch-16's passed run 47035286937 on
the same board identity; its fix 7d3bcb425 put `Landin.Library_Roots` into
the unit closures `test_unit_closure` pins.

### R24.40 — The numerical libraries leave `core/*`

Status: complete
Depends on: R24.20, R24.30

The numerical methods move to `numeric/*` (Q-714): `dense`, `sparse`,
`calculus`, `ode`, `pde`, `optimize`, `interpolation`, `polynomial`,
`fourier`, `filter`, `statistics`, `distribution`, `learn`, `special` and
`geometry`, and `complex` and `fractional` with them (Q-715). What a
number is stays: `core/math`, which `core/random` needs, `core/big`, which
`core/text` needs, and `core/bits`. Nothing left in `core/*` imports the new
namespace. The fixtures, examples, oracles, measured workloads, the
reference and the guide follow, and R22's sentence that every
mathematical module is in `core/*` is rewritten.

Exit evidence: the modules under the new root on every target `core/*`
serves, each with the oracle and the accuracy it had; no import from
`core/*` into it, held by a check; every moved path a row `refine fix`
applies, exercised on the repository's own examples; the library's
measured costs and size baselines unchanged but for their names.

Done: seventeen modules moved whole and unchanged to `numeric/*`, a row
of `Landin.Library_Roots` available everywhere (D4340): `dense`, `sparse`,
`calculus`, `ode`, `pde`, `optimize`, `interpolation`, `polynomial`,
`fourier`, `filter`, `statistics`, `distribution`, `learn`, `special`,
`geometry`, `complex` and `fractional`. Each is a row of D4239's table of
moved modules, so `import core/dense` is L0696 naming `numeric/dense` and
`refine fix` writes it, pinned for all seventeen by
`negative/numeric-modules-moved`; `refine fix` applied to the base
commit's 242 fixture directories that imported a moved module wrote
every import exactly as the item's tree has it. `check.py` refuses an
import of a subject namespace from a module of `core`, and holds each
`numeric` module, as each `core` one, to its probe fixture, its Cortex-M
corpus row and its section of the guide. The fixtures, oracles, timing
scripts, measured workloads, the guide, the reference, the tour's table
of namespaces and the capabilities follow, and R22's sentence is
rewritten. The places R24.30's one table missed, which still named three
roots, now read it or name the fourth: the formatting case, the census
and the commands suite's library walk, `check.py`'s library walks, the
site's library page, `add_fixture.py`, `lane_refine.py`, the Cortex-M
freestanding probe's import reader, which would have refused every
`numeric` import, the package archive and the flake's install, the
boards' bundle and checkout, the FreeBSD and RV64 payloads, the editor
grammar's corpus and the gate's lane table. Code is unchanged: an image
differs only in its symbol names, its digest of the caller files and,
on a hosted target, its source paths, three bytes longer each, so the
`library-linalg`, `library-methods` and `library-numbers` workloads'
strings grew on every hosted target, recorded; firmware images keep
their sizes.

Gated alone, as a batch of one, since it changes `.github/`, `flake.nix`
and the boards' bundle, on gate 47604601457 and boards 47604611015. Its
first gate, 47592981987, failed on the dap suite's relayed source map,
which named three roots; its second, 47597379963, on the Windows debugger
and Microsoft-link bundles, which carry `scripts/lane_refine.py` without
the checkout it had been made to read the roots from; that gate's size
jobs gave Darwin's and FreeBSD's figures, the same three workloads'
strings. Both misses are merged into `SR-2337`, `--base` selecting
neither the dap suite nor a bundled lane for a change to the roots.

### R24.50 — Unicode, encodings, locales and patterns leave `core/*`

Status: complete
Depends on: R24.40

`unicode`, `encoding`, `locale` and `regex` move to `strings/*` (Q-716).
They hold about 1.5 MB of generated tables and import only each other and `mem`, `text`, `iter`, `sort` and `vec`; `core/text` stays,
since `io`, `net`, `args` and `big` are written over it. The generators
of the tables, their licence notices (D2814) and the conformance data
follow the modules.

Exit evidence: as R24.40's, for these four; the generators writing to the
new paths and reproducing the tables byte for byte.

Done: four modules moved whole and unchanged to `strings/*`, a row of
`Landin.Library_Roots` available everywhere (D4800): `unicode`,
`encoding` with its submodules `chinese`, `japanese` and `korean`,
`locale` and `regex`, 1.9 MB of source, most of it generated
tables. Each is a row of D4239's table of moved modules, so
`import core/unicode` is L0696 naming `strings/unicode`, a submodule's
import names its own new path, and `refine fix` writes it, pinned by
`negative/strings-modules-moved`; `refine fix` applied to the base
commit's 73 directories that imported a moved module wrote every import
exactly as the item's tree has it, `negative/library-words-removed`'s
other fixes included. The four generators write the new paths, and
each `--check` against its pinned UCD, Encoding Standard and ICU
tables, CLDR and `regex` crate reproduces the moved tables and
conformance fixtures byte for byte; the Unicode licence notices moved
with the tables, and D2814's rule holds for `strings/*` as for
`core/*`. `check.py`'s checks of a subject namespace hold `strings` as
`numeric`: no `core` module imports it, and each module has its probe
fixture, its Cortex-M corpus row and its section of the guide. The
fixtures, the measured workloads, the guide, the reference, the tour's
table of namespaces, the capabilities and `LICENSE` follow, and every
place R24.40 found naming the roots names the fifth, the debug adapter's
relayed source map, the boards' bundle, the package archive, the
flake's install and the FreeBSD and RV64 payloads among them;
`lane_refine.py` names it in its own constant, and the Windows bundles
carry nothing new. Code is unchanged: the `library-text` and
`regex-redux` workloads' strings grew on every hosted target, every
source path three bytes longer, recorded for Linux and Windows; firmware
images keep their sizes, and Darwin's and FreeBSD's figures were
recorded from the gate.

Gated alone, as a batch of one, since it changes `.github/`, `flake.nix`
and the boards' bundle, on gate 47726600750 and boards 47726614789,
whose second attempt replaced a Darwin manifest job whose artifact upload
failed on a name lookup. Before the push its lanes the gate's selection
reaches no further ran filtered to the moved modules' fixtures: Wine and
the Windows VM's runtime, Microsoft link, LLDB and `refine dap`, native
Darwin, the Cortex-M, RV32 and Xtensa corpora and the boards' bundles.

### R24.60 — What is left in `core/*`

Status: complete
Depends on: R24.50

A read of what remains against the phase's rule: each module of `core/*`
either something another library module is written over, or what a
program of any kind reaches for first. `args`, `line`, `diag` and `net`
are the ones to look at, `net` and `io` importing each other. The item
writes what it found under `roadmap/inputs/`, asks the maintainer each
further split as a question, and adds an item for each one accepted,
before the gate.

Exit evidence: the finding under `roadmap/inputs/` with the module graph
after R24.50; a question for each proposed split, answered; the items
added, or the sentence that none is.

Done: the finding is
[core-after-r24-50.md](roadmap/inputs/core-after-r24-50.md), the graph of
`core/*`'s 32 modules over R24.50's main, which nothing running beside
the item changed. Nineteen are written over by another library module.
Of the thirteen no library module imports, the allocators, the
containers and `core/big` stay by the rule's second clause or D4340,
and `core/args` is what a program with a command line reaches for first.
`core/io` and `core/net` do not import each other as modules: the edge
back is `core/io/fake`'s memory network, the one-way dependency D348
chose. The maintainer answered the four questions with option 1 each:
the test doubles stay (Q-910), `core/line` stays (Q-911), and `core/diag`
stays, `SR-3200` holding the coming logging library to it (Q-912). The read
found the gate's condition that no `core` module imports every other
held by no check, and one cycle, `core/text` with `core/big/limbs`;
Q-913's answer adds R24.70 for both. No module leaves `core/*` beyond
R24.40's and R24.50's.

Landed in batch-21 with seven other items and the register sweep of
2026-12-07, on gate 47797607918 and boards 47797632471 on b1620cb99, over main
c3f89c9dc. Its first gate, 47778282324 on 6c68f1c61, failed three jobs,
all fixed before the second push: `freebsd-host-1`, where R22.96's case
passed `--toolchain` to an assembly build on a host without its
preferred driver (L0002), fixed in 4faf7d271; and `cortex-m-corpus` and
`cortex-m-rv32`, where R16.70's frames brought
`runtime/io-write-format-memory` under its recorded stack and image
limits, whose row is plain execute since b1620cb99. Before the push,
R22.96 linked its x86-64 block path on every target, 3.5 KB over the
esp32c3 map at none/off for `runtime/library-shared-dense`, fixed in
8d4e69000. Every board image matched its record, so none was
re-recorded; boards 47778297602 on 6c68f1c61 had passed every leg and
timing too.

### R24.70 — No `core` module reaches the rest

Status: complete
Depends on: R24.60

The check the R24 gate asks for, as Q-913 answered it. `check.py`
refuses a cycle among the modules of `core`, a submodule being a module
of its own, and a `core` module whose imports, every one followed, reach
half of `core`'s modules; each refusal names the modules and the import
that closes the cycle or crosses the bound. The one cycle, `core/text`
with `core/big/limbs`, is broken by moving `limbs.read_decimal` and
`limbs.read_hex`, which fail with `text.invalid_number`, into `core/big`
beside `big.parse_decimal` and `big.parse_hex`, so that `core/big/limbs`
imports no `core/text`. Each moved routine is a row of the removed-name
table, so a call of the old name is L0696 naming the new one and
`refine fix` writes it.

Exit evidence: the check passing on the tree and refusing a cycle and a
reach past the bound in its control; the two readers in `core/big` with
their fixtures and the Cortex-M and RV32 corpus rows that ran them; each
old name L0696 with its exact fix, pinned by a negative fixture and
applied to the repository's own callers.

Done: `check.py`'s `check_core_reaches_no_rest` refuses an import cycle
among `core`'s modules, a submodule a module of its own, at the import
that closes it with the modules it runs through, and a module whose
imports, every one followed, reach half of `core`'s modules or more, at
the import that takes it to the bound, with the count (D5060). Its
controls `CoreReachesNoRest` pass layered modules and refuse a cycle and
a reach; on the base it named the one cycle at `core/text/decimal.ldn`'s
import of `core/big/limbs`, and on the item's tree it passes, the largest
reach still `core/io/fake`'s, 12 of the other 31 against a bound of 16.
`limbs.read_decimal` and `limbs.read_hex`, with their private
`hex_value`, moved unchanged into `core/big/text.ldn` as `big.read_decimal`
and `big.read_hex`, beside the parsers that call them, and
`core/big/limbs` imports no `core/text` (D5061); `limbs.decimal_limbs`
and `limbs.hex_limbs` stay. Each old name is a row of D2129's table: a
call is L0696 naming the new one, and `refine fix` writes it and imports
`core/big`, pinned by `negative/library-name-removed-limbs-readers`. The
repository's callers, `core/big`'s parsers and `runtime/big-limbs` by
`scripts/big_oracle.py`, call the new names; that fixture ran on the
hosted target and on the M0, M33, M7, esp32c3 and sifive-e corpus lanes,
executing at every profile that fits and keeping its recorded none/off
image limits, whose M0 figures in the corpus rows of `big-limbs` and
`big-integer-text` moved by tens of bytes and are restated. The guide,
`core/README.md`'s migration tables, the capabilities, L0696's
explanation and the lowering record follow.

Landed in batch-22 with three other items, the roadmap text and the
register sweep of 2026-12-07, on gate 47932822101 and boards 47932841416
on 94c9778aa, over main e570a64cb. Its first gate, 47904318544 on
3be7195b1, failed in R16.62's `stack report` tests alone, which still
held the default report's old figure, fixed in 784dfc5ca; its
`cortex-m-corpus` timed out two M7 programs on a runner slower in every
lane, with images identical to batch 21's. Boards 47903256464 on that
head passed every leg but timed `linux-arm64` 7% to 13% slower in five
workloads, R16.62's far branch forms, fixed in 94c9778aa and timed back
to the base on an arm64 core before the gate's figure. Before the first
push, R16.62's D5020 began a line with a number and was rendered as a
list, fixed in 0b9a9be4b, and the rig re-recorded R16.68's six moved
board images, rp2350_hazard3, esp32c3 and esp32c5 in both layouts, in
1db12ebd6; every other image matched its record. The gate's sizes and
counts are recorded in 8450f98d9 and the boards' cycles in 6e2c439cb.

### R24 gate

Each subject under its own root on every target `core/*` serves; no
module of `core/*` importing a subject namespace, and none importing
every other, each held by a check; every moved path rewritten by
`refine fix`; and a failure worded from its atom's own declaration,
whoever declared it.

Claimed after R24.70, on main `6341c88bc`. R24 declared no window, so
each item reached main in its batch, R24.40 and R24.50 each alone, after
that tree's complete gate and boards dispatch, and main's gate passed
after each: run 47210616348 on `b76eff45d` for R24.10 and R24.30,
47525403322 on `c1b0f7fd9` for R24.20, 47616042634 on `5f260a1f6` for
R24.40, 47746652214 on `e00331325` for R24.50, 47827613016 on
`e570a64cb` for R24.60, and, for R24.70, batch-22's
[gate](https://github.com/701-dev/Landin/actions/runs/47932822101) and
[boards](https://github.com/701-dev/Landin/actions/runs/47932841416) on
`94c9778aa`, whose pass the batch's
[last push](https://github.com/701-dev/Landin/actions/runs/47953561158)
on `6341c88bc` reused, and main's
[gate](https://github.com/701-dev/Landin/actions/runs/47954442294) on
that tree, which ran its document checks and determinism manifests and
reused the rest. `Landin.Library_Roots` makes `numeric` and `strings` roots
available everywhere, as `core` is (D4340, D4800), and `check.py` holds
each of their modules to its probe fixture and its Cortex-M corpus row,
which the gate's corpora ran. `check.py`'s `check_core_below_subjects`
refuses a `core` module importing a subject namespace and
`check_core_reaches_no_rest` an import cycle in `core` or a module
reaching half of it (D5060); both pass on the tree. Every moved path is
L0696 naming the new one with `refine fix`'s exact rewrite, pinned by
`negative/numeric-modules-moved`, `negative/strings-modules-moved` and
`negative/library-name-removed-limbs-readers`, and applied to the base's
242 and 73 importing fixture directories. A failure is worded by
`compiler.summary` from its atom's doc comment, a program's own and a
third party's alike (D4280), pinned by `runtime/failure-words-own-atom`
and `runtime/failure-words-every-phrase`. No R24 item's evidence cites a
record under `compiler/tests/records/`, so D2874's condition does not
apply.

## Successor families

The first roadmap named six families as destinations for what it did not do,
and the second added Usability. They are kept as the owners of register records, not as roadmaps of their
own; a record that an item here takes on says so, and one that none does
waits for its activation.

- **Scale and self-hosting:** separate compilation and interface files,
  caching, cross-language stage transport and the incremental replacement of
  tested Ada stages.
- **Companion tool and ecosystem:** a build tool, package acquisition, version
  solving, manifests, locks, publishing, naming authority and generator
  orchestration. A build description between Zig's build program and a
  makefile was discussed when this roadmap was written and left out of it.
- **Broader standard library:** library facilities beyond what the prototypes
  needed. The maintainer chose on 2026-11-27 what the next roadmap's library
  takes first: dates, calendars and time zones over `core/time`; logging,
  whose log is written over `core/diag`'s `diag.log`, which stays in
  `core` (Q-912), or whose decision records why the two concepts stay apart;
  base64, hex, UUIDs and URLs with their percent encoding; and
  cryptographic hashes, cryptography and TLS bound from an existing
  library, since Landin writes no cryptography of its own. Serialization
  and JSON join them, with their shape and formats still open with the
  maintainer. An HTTP client and server may follow, which nothing decides
  yet. Threaded forms of `numeric/dense`'s level-3 routines, taking a
  worker provider, belong here, a program keeping the single-threaded
  ones (Q-768).
- **Competitive optimization:** optimization beyond correct deterministic
  baseline code.
- **Language evolution:** parked constructs, watches and proposals whose
  triggers have not fired.
- **Release readiness:** distribution beyond R23's routes, production
  claims and every release or version decision.
- **Usability:** what a person meets using Landin from its documentation
  alone: knowledge a newcomer cannot guess, workarounds, refusals that do
  not say what to do, and documentation that disagrees with the tool.
  `AGENTS.md` makes recording it everyone's job.

## The concurrency execution model

Carried from the first roadmap, because a settled position written nowhere
reads as an open question and gets reopened.

Concurrency is not a property of a function. It is a capability — an Io the
caller hands down, an ordinary parameter like an allocator, commonly minted at
the entry point [1660]. Code using only that Io blocks or does not according to
the provider it was given. The argument list does not prevent a routine from
minting a separate host root [1680]. No keyword, second calling convention or
colored function type is used to say it. The refusal this replaces is recorded
in `tour.md` under WHAT WAS TRIED AND DROPPED.

- **Two Io providers share one interface.** `hosted/blocking` blocks the
  thread while it waits and `hosted/events` lets other fibres run; the
  caller chooses which one to hand down, and `core` code written against
  the interface runs over either.
- **Stackless coroutines are a non-goal.** Cutting functions into state
  machines is a compiler project of its own, and it puts the property into
  every function type that reaches one — the coloring the ambient environment
  was removed to avoid. This is a refusal, not a park: no trigger reopens it,
  only a decision to reverse it.
- **Stackful fibres are the route, and the backends keep them reachable on
  purpose.** A backend decision that forecloses switching stacks is a defect
  in that backend rather than a trade-off. The conditions are held for other
  reasons already: call-bearing frames retain a frame pointer, the callee-saved
  discipline is explicit, and no capability rides in a reserved register.
  Call-free Cortex-M leaves may omit the pointer because they cannot switch
  stacks. The case to design against is a single-core freestanding target, where the
  honest answer to a request for concurrency is that there is none.

## Retained positions

Six positions an outside review challenged and the project kept. Reopen one
only with new evidence that answers its rationale, and record the reopening.
They are numbered RP1 to RP6, apart from `spec.md`'s decisions D1 onward,
and are cited by those numbers here and in `spec.md`.

| Position | What was kept, and why |
| --- | --- |
| RP1 | Integer indexing of UTF-8 text by codepoint ordinal, linear, for ergonomics [0610]; reopen only with program or measurement evidence. |
| RP2 | No weak conformances and no orphan rule: a collision is an error, answered with `distinct` or an explicit function [1280], because a weak conformance lets an application silently change a generic library's behaviour; reopen on ecosystem-scale evidence. |
| RP3 | No compile-time execution and no macros; generated source comes from programs the build runs [1540]. Reviewed when the third kind of generated source appeared, and held for now: SVD modules, C bindings and `platform/linux/numbers` are each generated by a program run outside compilation, `refine svd`, `refine bindings` and `scripts/linux_syscalls.py`; none needed compile-time execution or a macro, and each generated file is checked in and held current by a check. The build-tool suggestion in [the roadmap discussion](https://github.com/701-dev/Landin/discussions/2#discussioncomment-19264955) may bring a generalized source-generator stage, which would be reviewed against this position. |
| RP4 | `escaping` and `from` are written, not inferred, to keep checking local and because an allocator is a counterexample to inferred `from` [0790] [0900]. |
| RP5 | Landin's own backends emitting assembly; not LLVM, a dependency larger than the language, and not C, which loses the calling convention, the traps and the debug information [1550]. |
| RP6 | One version of a package name per program: 32 KB of flash, nominal types and one conformance register [1470]. |
