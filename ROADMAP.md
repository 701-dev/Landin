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

This roadmap trims the CI gate to three tiers with cross-provider reviews,
makes the specification readable on its own, closes the last target C ABI
gaps, brings `refine test`, `refine build`, package management
(`refine fetch`, `landin.lock`, `vendor/`), project commands (`refine init`,
`add`, `tree`) and `refine doc` into mainline, adds the
everyday library facilities programs reach for next (dates and time zones,
wire and web primitives, structured logging, immediate and retained
serialization with XML, and pure-Landin cryptography with constant-time
verification and continuous validation against wolfSSL), and adds a native
WebAssembly (`wasm32`) backend across freestanding, WASI and browser
platforms. HTTP and threaded level-3 linear algebra sit at the end as a
late phase. Measured compiler optimization (R16), library optimization (R22),
crypto validation (R29) and repeatable multi-provider documentation/prose
improvement (R32) run continuously beside all of it.

Outside this roadmap, and staying outside: separate compilation and
incremental caching (revisited once build times show they pay), self-hosting,
central package registries and publishing, running `refine` itself in WebAssembly
(non-blocking), and every release or version decision, each of which needs an
explicit decision of its own. Landin does not assume SemVer.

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
optimizations (`R22.110` onward), R29's continuous crypto validation and
hardening (once `R29.40` completes), and R32's repeatable
multi-provider documentation and prose improvement passes (once `R32.10`
completes); each may run beside anything and is never the next
item.

```text
Execution order: R25, R32.10, R26, R27, R28, R29.10, R29.20, R29.30, R29.40, R30, R31
Continuous: R16.87 onward, R22.110 onward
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
peer machines (macOS, board rig, other architectures) over plain SSH via
`scripts/ssh_remote.py`, commits complete on its branch, and reports it for a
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
SR-4102 records larger frames and a 0.14% RV64 speed instruction increase.
Board records and cycles passed in batch-50 (gate `50018152986`, boards
`50018157632`).

### R16.91 — A routine weighed on its body after simplification (held for R16.92)

Status: planned
Depends on: none

Carried from the third roadmap (`Q-1243` option 3, 2026-12-12): `R16.91`
(D6240, local branch `r16-91` at `dd7db5ce9`) is held unmerged and lands
together with `R16.92`, taking SR-3301, judged by one measurement.

Exit evidence: combined size and timing measurement with `R16.92` showing
net improvement against baselines with no regressions.

### R16.92 — Indexed-element and inlined-loop lowering

Status: planned
Depends on: none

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
checkout's library even with another tree's compiler. SR-4092 records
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
`docs/library.md`, `core/README.md` and `docs/capabilities.md`. Filed SR-3989
for `_ = f() else (problem) ... end` trapping `bad_conversion` at `none/off`
on an atom-set return when `else` omits a fallback. Tier 2 gate run
49572741639 passed.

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
within 3%) with no evidence call left indirect, filed as SR-4021; SR-4020 files the reader-first declaration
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

## R29 — Pure-Landin Cryptography and Verification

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
and the wolfSSL comparison. SR-4134 records the citation check’s refusal
of the key exchange function name. Tier 2 gate run 50092723280 (batch-52)
passed.

### Continuous crypto validation and hardening

Continuous items added after `R29.40` covering differential fuzzing against
wolfSSL, new Wycheproof vector drops, `dudect` regression runs on native
hosts and physical boards, and constant-time optimization toward wolfSSL
speeds.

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
`docs/measurement.md`. SR-4204 records batch isolation for form edits.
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

### R32 gate

Standing invariant: human-facing documentation stays aligned with current
capabilities, passes `python3 check.py` and site link checks, and undergoes
periodic multi-provider readability and accuracy passes.

## Successor families

Kept as owners of register rows that wait for a trigger outside this roadmap:

- **Scale and self-hosting:** separate compilation and interface files,
  incremental caching (when build times show it pays), cross-language stage
  transport and incremental replacement of tested Ada stages.
- **Companion tool and ecosystem:** central package registries, publishing,
  naming authority and generalized generator orchestration beyond R26's
  built-in `refine` project workflow (`test`, `build`, `fetch`,
  `init`/`add`/`tree`, `doc`).
- **Broader standard library:** TLS 1.3 / X.509, HTTP/2+, compression
  (`deflate`/`zstd`/`lz4`), SQL/storage drivers and further domain libraries.
- **Competitive optimization:** optimization beyond current R16/R22 scope.
- **Language evolution:** parked constructs (`u128`/`i128`/`f16`, etc.),
  watches and proposals whose triggers have not fired.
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
