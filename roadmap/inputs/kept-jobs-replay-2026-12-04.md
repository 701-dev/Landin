# Jobs kept across a fix push, replayed 2026-12-04

*The replay R22.48's exit evidence asks for, placed under
`roadmap/inputs/` for R22.48 and D4318, which cite it. It is not edited
once R22.48 is complete.*

## What was replayed

`scripts/gate_history.py`'s cache, fetched on 2026-12-04, holds 1,537
gate runs from 2026-09-21. A pair is a branch push run with a failed job
and the branch's next push run, when that run ran the software lanes
(its `linux-debug-build` ran) and was not cancelled: 200 pairs, the
first failed run on 2026-10-16, the last on 2026-12-03 (earlier runs of
the cache name no branch a pair could be made on). For each pair
`gate_inputs.py`'s own `plan_keep` ran on the next run's commit, as the
`inputs` job would have: its candidates the branch's earlier push runs
under a week old whose commits are ancestors of it, each job's legs and
conclusions the cache's last attempt, the changed paths `git diff
--name-only --no-renames` from each candidate's commit. A kept job's
minutes are what its legs took on the next run, which ran them; the
re-run minutes are every job's on the next run. The script and its
output are kept outside the repository, in the maintainer's
`roadmap3/r22-48` directory.

Two things the cache does not hold bound the result. A run's `unrecorded
figures` annotation is not cached, so the measuring jobs were taken as
having reported none; and a job whose name has changed since is in no
lane of today's table, so it was never kept.

## The result

| lane table | pairs keeping a job | kept job-minutes | re-run job-minutes | share | kept jobs that failed on the next tree |
|---|---|---|---|---|---|
| as R22.37 left it (b0cea75dc) | 121 | 16,515 | 128,550 | 12.8% | none |
| narrowed (D4319) | 122 | 20,602 | 128,550 | 16.0% | 1 |

In 3 pairs the next commit was no descendant of the failed run's, a
rebased branch, and nothing was kept; 78 pairs kept nothing at all. 21 kept more
than half of what the next run ran; the largest were batch-14's
46831439288 (1,404 of 1,695 minutes), batch-6's 46269984828 (1,228 of
1,315) and batch-2b's 46095134976 (1,007 of 1,151). The jobs kept most
often were `bindings` (95 pairs), `editor-grammar` (91), `scaling` (87),
the release builds' clean and compare jobs on both hosts (66 to 67),
`outside-user-stock` (58) and `build-modes` (52).

## The kept job that failed

`freebsd-arm64-runtime-2` of batch-11's gate 46574333667, at 1e38e2da1,
kept by the narrowed table from 46564311973 at 711a322f2. It failed
only `runtime-sparse-collection-general-none-off-default: guest status
124, expected 42`, the FreeBSD guest's `timeout 60`; the change between
the two commits, `citations.txt`, `spec.md`, a register row and the
Cortex-M corpus's `corpus.json` and `freestanding.py`, reaches no
FreeBSD lane, and the same commit passed the job in 46578916163 38
minutes later. `SR-2233` records it as a fixture near the emulated
lane's limit, met by a slow runner, and split it since. The table as
R22.37 left it ran the job, since `citations.txt` was in `@library`.
No lane input is narrower for it: the failure is no change's.
