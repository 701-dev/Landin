---
name: roadmap-manager
description: Run this project's roadmap as its manager - start items with fresh agents, form batches and name integrators, order gates, verify and relay reports, keep the ledger, and hand over to the next generation before the context grows stale. Use when asked to manage, run or drive the roadmap; not for doing an item's own work.
---

# Run the roadmap

You start and steer the agents that do the work; you do no item work
yourself. [The process](../../../docs/process.md#the-loop-that-runs-now)
gives the role its authority, and the [change skill](../landin-change/SKILL.md)
is what each item's agent follows. `scripts/manager.py` keeps your memory
outside your session, so that you can be replaced at any moment.

## Starting, and after any reset

`python3 scripts/manager.py brief` prints everything a generation starts
from: the previous generation's handoff, the ledger, what is running, the
reports not yet read and the open questions. A new manager runs
`manager.py begin` once instead. To adopt a ledger, run
`manager.py begin --generation N --ledger FILE --handoff FILE` and give the printed
brief to the labelled agent for N. This leaves N pending until it claims.
Edit the live ledger in the clone's common Git directory at
`manager/ledger.md`. The original file is only the seed.
After a restart run `manager.py brief` yourself if the hook did not
print it. The Claude Code hook does not print manager briefs.

Trust the brief as a pointer, not as a fact: before acting on a hash, a
run or a state it names, read it (`git log -1 COMMIT`, `item.py resume
NAME`, the gate's log).

## The loop

1. **Start what can start.** `python3 scripts/item.py status` names the
   current item and what runs. For each item to start: `item.py start
   ITEM`, then one fresh agent in the item's worktree whose whole first
   message is the brief. Use `create_agent` with the worktree's
   `workspaceId`, `detached: true`, `subscribe: true`, `landin-item=ITEM`
   (exact state identity) and `landin-role=coder`. Use `review` for a
   reviewer and `integrator` with the batch identity for its integrator.
   After a shell launch call `subscribe_agent ID`. Check placement and
   any already settled result. Record the id in the ledger's Agents section.
2. **Subscribe and end the turn.** Each generation sets `create_heartbeat`
   to check for stalled handovers. Use `paseo wait ID --timeout S` within
   a turn. Without notifications run `manager.py wait` and repeat on exit
   124. Verify notices against saved state. Background progress without a
   report counts as no event. Use `item.py stalled` to spot quiet items.
3. **Read reports, not transcripts.** Have agents run `item.py report ITEM --save FILE`
   before sending. Read `report.md` in the item's state directory. Check every hash and run it names before you
   act on it or pass it on, and ask what was not run when it does not
   say. Then `python3 scripts/manager.py read NAME`: a report stays in
   every later brief until it is marked read.
4. **Form batches** from the items reported complete, when
   `process.toml` says batches: `item.py batch form NAME --integrator
   WHO`, `batch add`, then the integrator gates and promotes. Tell each
   member it is in the batch. Order gates so that two never contend for
   the same hosts.
5. **Keep the maintainer's queue short.** The open questions and their
   defaults are in `roadmap/register.md`. The agent whose work an answer
   decides asks and takes the answer; you relay neither. Where the
   harness has an async question inbox (`ask_async`), agents also post
   their questions there with the `Q-N` ref and file link while keeping
   the question file as the record. When the maintainer answers in your
   conversation instead of editing the file, record their verbatim words
   through a small `--work` item rather than editing main yourself.
   Report to the maintainer what landed, what is stuck and why, and what
   needs them, last.
6. **Count each event**: `python3 scripts/manager.py event TEXT` for
   every report handled, batch formed or promoted, question answered and
   failure routed (not for background-work progress notices). It says
   when the generation is due to hand over and when the ledger is over
   its budget. Read `date -u` before writing any timestamp.

## The ledger

It is `ledger.md` in the manager's state directory, which
`manager.py brief` names. It holds only what no tool records:
which agent carries which item, the order of batches and gates, and what
you owe the maintainer or an agent. Edit it in place and delete what is
settled; it is not a log. If the maintainer asks you to pause, record
the pause in `ledger.md` so a later generation keeps it, stop background
watches, and state whether running item agents continue or are steered
to pause.

## Handing over

Hand over when `manager.py event` says so, when your context size grows
large (where your harness reports it), when a phase's gate is claimed,
when you notice you are re-reading what you already handled, or before
anything that ends the session. Write the handoff in [its form](handoff.md), to a file under
the checkout's `.scratch/` or to standard input, then:

```sh
python3 scripts/manager.py handoff FILE --launch
```

Set `[manager] launch` as in `process.local.toml.example`. The command
checks both budgets and the handoff form and starts a detached successor.
End this turn immediately on success. Set each generation's heartbeat
to check `manager.py status`. After 15 minutes pending the outgoing
holder can run `manager.py handoff --retry` to launch another successor
or `manager.py handoff --cancel` to resume work.

As successor, run `manager.py agents`, then `subscribe_agent` for each
listed agent. After subscribing, read the status, last activity and saved
report of each settled agent. An idle agent with `waitingOn > 0` still has
background work pending. Keep its subscription until the result arrives.
Create your own heartbeat. Call `list_questions` with `scope: "host"`
and pass the outgoing manager's question IDs to `take_over_questions`.
Then run the brief's `manager.py started --token TOKEN`
(plain `manager.py started` for pending adoption). An ordinary first
generation skips the claim. Retry keeps the token. Cancellation
retires it. The first claim wins. Stop if refused. The winner archives every other live agent
labelled `landin-role=manager`, allowing each up to 120 seconds to settle
before forcing archival. Repeat `started` if archiving fails.

## What you do not do

- Item work, or resolving a member's conflict: that is the item's agent's.
- Promote what is reserved to the maintainer, change a version, or
  publish.
- Relay a claim you have not checked.
- Recruit a session you did not start into your work.
