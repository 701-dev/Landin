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

`python3 scripts/manager.py brief` prints the last handoff saved by
`manager.py`, the ledger, what is running, unread reports and open
questions. After a [rotation](#prefer-in-place-rotation), use the newer
handoff from the plugin. A new manager runs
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
2. **Subscribe and end the turn.** Use `create_heartbeat` once per
   manager agent to check `manager.py status` for stalled handovers.
   Use `paseo wait ID --timeout S` within a turn.
   Without notifications run `manager.py wait` and repeat on exit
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
   failure routed (not for background-work progress notices). Check the
   count against [the handover rule](#handing-over) and heed any ledger
   budget warning. Read `date -u` before writing any timestamp.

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

Hand over when you reach the event limit in `manager.py status`, or sooner if
context grows large, a phase's gate is claimed, you find yourself
re-reading settled work or the session is about to end. Update
`ledger.md` on disk and write the handoff in [its form](handoff.md).
Keep within the `[manager]` budgets for `ledger_lines` and `handoff_bytes`.

### Prefer in-place rotation

When the session offers `paseo-respawn`'s `respawn` tool, call
`respawn({ handoff, summary, continue: true, reason })` at a natural
pause. Pass the full five-part text as `handoff`, a short description of
the work as `summary` and the trigger as `reason`. The next session
resumes automatically.

Only the provider session changes. The same Paseo `agentId` keeps the
transcript in one chat, all subscriptions, `waitingOn` links, heartbeats
and `asyncquestions` ownership. Skip `handoff --launch`, `started`,
resubscription, heartbeat creation and `take_over_questions`. On return,
run `manager.py brief` for current disk state. Ignore the older handoff
and the instruction to create a heartbeat in that brief.
Use `recall_generation` for exact details from earlier handoffs or
transcript entries.

A plugin generation leaves the `manager.py` generation and event count
unchanged. Before each rotation, record the generation and count from
`manager.py status` in the ledger. Keep logging events. In that same
manager generation, count from the recorded value and disregard repeated
launch prompts from `manager.py event`. For example, rotating at 28 with
a limit of 40 makes the next handoff due at 68. A new manager generation
starts counting from zero.

### Without session rotation

Under Paseo without `respawn`, save the handoff under the checkout's
`.scratch/` or pass `-` for standard input. Run

```sh
python3 scripts/manager.py handoff FILE --launch
```

Set `[manager] launch` as in `process.local.toml.example`. The command
checks both budgets and the handoff form and starts a detached successor.
End this turn immediately on success. After 15 minutes pending the outgoing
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

Outside Paseo, save the handoff and ledger for a manual restart.
Automatic launch requires a manager begun under Paseo.

## What you do not do

- Item work, or resolving a member's conflict: that is the item's agent's.
- Promote what is reserved to the maintainer, change a version, or
  publish.
- Relay a claim you have not checked.
- Recruit a session you did not start into your work.
