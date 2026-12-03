# Whether a selected gate pays, replayed 2026-12-03

*The replay R22.37 puts to the maintainer as `Q-719`, placed under
`roadmap/inputs/` for R22.37, which cites it. It is not edited once
R22.37 is complete.*

## What was replayed

`scripts/gate_history.py`'s cache was fetched on 2026-12-03 after
`SR-2033`'s fix, so every run has its branch: 1,519 gate runs from
2026-09-21 to 47065616509, 197 of whose branches came from REST's
`head_branch`. The replay takes every complete gate that recorded a
selection, 86 from 45893601406 (2026-11-26) to 47065616509 (batch-17,
2026-12-03): 46 passed, 24 failed, 16 cancelled after their software
lanes ran. 82 have a base, the passed complete gate the run recorded,
whose commit is still in the clone; the other 4 keep every lane in every
variant. For each it diffs the base and the head with git, as the
`inputs` job does, and runs `select` and `close` on a variant of the lane
table and its rules, with each lane's figures, first seen, cost and the
day it last alone showed a defect, as a `table --write` on the gate's day
would have made them. A lane's cost is the job-minutes its jobs took in
that run, the last attempt of each; the 86 gates ran 108,380 of them. A
miss is a gate whose defects, `causes`' `defect` rows, showed only in
lanes the variant skipped; a partial miss one where a skipped lane showed
one of its defects beside a kept lane that showed another.

The replay scripts, the gate list with each gate's changed paths and
minutes, the downloaded manifests and each variant's result are kept
outside the repository, in the maintainer's `roadmap3/r22-37` directory.

## The variants

| lane inputs | rules | saved job-minutes | share | gates skipping | misses |
|---|---|---|---|---|---|
| as declared | accepted: 4 weeks new, 5 minutes, 8 weeks alone, 1 in 4 | 720 | 0.7% | 4 | 0 |
| as declared | every lane aged | 1,632 | 1.5% | 58 | 0 |
| as declared | no lane kept for being cheap | 1,963 | 1.8% | 40 | 0 |
| as declared | no lane kept for showing a defect alone | 1,220 | 1.1% | 4 | 0 |
| as declared | no draw | 798 | 0.7% | 4 | 0 |
| as declared | aged, 2 minutes, 4 weeks alone, 1 in 8 | 1,966 | 1.8% | 59 | 0 |
| as declared | all four off | 5,025 | 4.6% | 59 | 0 |
| narrower | accepted | 1,030 | 1.0% | 6 | 0 |
| narrower | all four off | 7,112 | 6.6% | 59 | 0 |
| narrower, `gate.yml` by job | all four off | 7,143 | 6.6% | 62 | 0 |
| narrower, by job, emission keys | accepted | 1,030 | 1.0% | 6 | 0 |
| narrower, by job, emission keys | all four off | 7,524 | 6.9% | 62 | 0 |
| emission alone decides the emission lanes | all four off | 23,169 | 21.4% | | 3, and 9 partial |

"All four off" keeps a lane only when the change reaches its inputs, it
checks the evidence, it is physical or it runs always; it is the most a
selection by inputs can save on these changes, whatever its rules.

**Narrower inputs.** `citations.txt` leaves `@library`: it is the
generated text `refine explain` reads, which no emitted program and no
corpus reads, and it changed in 77 of the 82 gates, since every decision
recorded in `spec.md` regenerates it. It stays an input of the lanes that
run the test program or package the library. `@corpus` loses the target
directories under `compiler/tests/` (`cortex-m`, `xtensa`, `board`,
`counterpart`, `freebsd`, `darwin`, `windows`, `rv64`, `linux-arm64`,
`debugging`, `dap`, `measure`), each given back to the lanes of its
target; the lanes that run the test program keep all of `compiler/tests/`.
`@build` is not narrowed: 53 of the 82 changes touched the compiler
outside its backends, which reaches every target, and every lane that
runs programs runs them through `landin_tests`, which `compiler/ada/tests/`
builds.

**`gate.yml` by job.** A change to `gate.yml` reaches a lane only when
its own job's text changed, or the workflow's header or the `inputs` job;
it reached every lane in 25 of the 82 gates, and the header or `inputs`
job changed in most of them.

**Emission keys (`SR-2032`).** The 23 lanes that run emitted code and no
test program, the Windows, FreeBSD, Xtensa and Cortex-M corpora,
`darwin-parity` and `measure-size`, take their targets' emission digests
in place of `@build` and `@library`. The digests are the x86-64
determinism manifests the 82 gates and their bases emitted, the
positive fixtures only; a manifest of the corpora those lanes run would
change at least as often (see below). Of these lanes' 1,886 decisions
the emission decided 149: their other inputs, the corpus, the
toolchain, the packages and the workflow, kept the rest. Letting the
emission alone decide them, with no declared input, saves 21.4% but
skips the only failing lanes of 3 gates and one failing lane of 9 more,
the FreeBSD and Linux size lanes among them: their figures moved where
the positive fixtures' emission did not.

**Per batch member.** Each member's own change, its merge into the batch,
selected alone: over the 31 batch gates every member that changed the
compiler, the library or the corpus kept 90% to 100% of the gate alone (94
of 165 member gates), and only register sweeps, plans, question answers
and script-only members kept under 5% (47). The union of the members'
selections is the batch's. Gated one by one with their selections the
members would have run 145,784 job-minutes with every rule off, against
44,772 for the 31 batch gates complete.

## What a selected gate costs

Applied, the selection brings a complete gate of its own: once a day on
`main` when it moved and no phase gate ran (`Q-363`), every lane and the
boards with no reuse. In the batch era, 2026-11-28 to 12-02, 5 to 9
complete gates ran a day, 8,700 to 12,200 job-minutes; a passed batch
gate's median was 1,561. The best variant by inputs saves 6.6% to 6.9%,
600 to 840 job-minutes a day; the daily complete gate costs about 1,560,
and the boards' rig time beside it. Every variant by inputs therefore
costs more than it saves. Only the emission deciding alone saves more
than the daily gate costs, and it is the one that missed defects.

R22.47 (D4178) takes the arm64 and Darwin determinism manifests and
`agree` off a push. They took 22,048 of the 86 gates' 108,380
job-minutes, 20%, a larger saving than any variant; on the remaining
86,331 the accepted rules save 0.8% and the narrowest variant by inputs
6.7%, the same shares. The daily complete gate runs them, so it costs
more than a push's gate after R22.47, not less.

## The corpus manifest

The positive fixtures are a narrow stand-in for what the emission lanes
run, so the emission was measured on the corpora themselves for the
gates on `main`'s history since 2026-11-29: `refine` built at each of
the commits from e06e0008b6f4 to fa665c54f6c7, and `emit_manifest.py emit
--corpus=runtime --corpus=cortex-m` for `linux-x86-64`, `windows-x86-64`,
`cortex-m0` and `xtensa` at release, `optimize=speed`, `specialize=auto`,
about 5,100 to 5,800 entries each.

| gate | base to head | entries added | removed | digests changed | unchanged | positive fixtures moved |
|---|---|---|---|---|---|---|
| 46337339644 batch-7 | e06e0008b6f4..8571b719c7e0 | 167 | 0 | 353 | 4,744 | linux-x86-64 only |
| 46350553068 host-names | 8571b719c7e0..3ac423266c79 | 0 | 0 | 0 | 5,264 | none |
| 46371853999 batch-8 | 3ac423266c79..1cac82172823 | 95 | 0 | 155 | 5,109 | none |
| 46412540247 batch-9 | 1cac82172823..eacc6f4efa34 | 145 | 0 | 650 | 4,709 | linux and windows x86-64 |
| 46446355226 build-modes-seven | eacc6f4efa34..695b4a5763d5 | 0 | 0 | 0 | 5,504 | none |
| 46508791043 batch-10 | 695b4a5763d5..b54705113cc7 | 365 | 50 | 141 | 5,313 | none |
| 46534024887 build-modes-limit | b54705113cc7..f166287879a1 | 0 | 0 | 0 | 5,819 | none |
| 46587902383 batch-11 | f166287879a1..fa665c54f6c7 | 107 | 35 | 155 | 5,629 | none |

Every batch that carried a library or compiler item moved every target's
corpus emission, by fixtures added and by digests of existing ones
changed, where the positive fixtures mostly did not; the three changes
that left the corpus emission alone changed no compiler, library or
corpus file, and every variant by inputs already skips the emission
lanes on them. A corpus manifest would therefore keep the emission lanes
on every batch that carries code, and on these gates it saves nothing
the inputs do not; it would cost a manifest job of the corpora on every
push. That is `SR-2032`'s reason: the emission keys are not worth their
time while a batch carries a library or compiler item, as every
batch since 2026-11-28 but batch-2b and batch-17 has.

## What it says

A batch's change, the union of its members', reaches nearly every lane,
and so does any one member that changes the compiler, the library or the
corpus: the selection was hardly asked to skip anything, and none of its
variants is. The narrowest selection by inputs, with no standing rule,
would have saved 6.6% to 6.9% of the shadow period's job-minutes with no
miss, less than the daily complete gate it requires; only a selection
that ignores the declared inputs saves more, and it missed defects. The
causes, the outside signatures and the re-run of an outside failure
earn their keep without the selection, and the lane table's inputs are
what R22.48's reuse across a fix push reads, where the narrower inputs
measured here, `citations.txt` out of `@library` and the corpus by
target, would keep more.
