# Getting going in each environment

How to run the [process](process.md) under each agent harness and
orchestrator: a shell, Claude Code, Codex, Antigravity (`agy`), Paseo.
The process itself is the same everywhere: the scripts and the files on
disk carry it, and an environment only decides how a session is started
and how it learns where it stands.

## Before any of them

- The tools need Python 3.11 or later and Git. `scripts/py` runs the
  host's `python3`, or the pinned environment's through `nix develop`
  where the host has none, as on NixOS; use it wherever these guides
  write `python3`, since an agent's shell keeps no environment between
  commands. The session hook goes through it too.
- An item's worktree is a sibling of the clone, `../Landin-item` for an
  item. A harness that returns to its starting directory after
  each command needs `cd WORKTREE &&` before each one; a session opened
  in the worktree does not.
- The tree must be committed once: `item.py` makes worktrees from the
  main branch.
- An item's state lives in the clone's Git directory, so everything that
  works on one item uses the same clone. The manager keeps its
  ledger and handoffs local by default. Setting `[manager] publish = true`
  shares them with the configured project remote.
- `python3 check.py` should pass before the first item starts.

## A person at a shell

No harness is needed. One item, start to finish:

```sh
python3 scripts/item.py start ITEM       # prints the brief; work in the worktree it names
python3 scripts/item.py gate ITEM        # after closing the item and committing it
python3 scripts/item.py promote ITEM
python3 scripts/item.py finish ITEM      # from the main checkout
```

## Claude Code

It reads `CLAUDE.md` (the symlink to `AGENTS.md`), the two skills under
`.claude/skills/` and the hook in `.claude/settings.json`; accept the
project's hooks when it asks on first opening the checkout.

Each SessionStart hook has 35 seconds. On a cold cache the helper limits
Nix to 25 seconds or skips it if `timeout` is missing. If the shell did
not load, run `. "$(./scripts/agent_env.sh)"` to populate the cache and
load the environment for the current command.

For an item, run `python3 scripts/item.py start ITEM` in the main
checkout, open a new session in the worktree it names, and paste the
brief as the first message. The `change` skill orders the rest. After a
restart, a resume, a clear or a compaction in an item's worktree, the
hook prints `item.py resume` into the session.

Start the manager in the main checkout with the variable that marks its
session, run `python3 scripts/manager.py begin` once, and select the
`roadmap-manager` skill:

```sh
ROADMAP_MANAGER=1 claude
```

The Claude Code hook does not print the manager's brief. Run
`python3 scripts/manager.py brief` after a restart or compaction.
For handover follow the [Paseo instructions](#paseo).

## Codex

It reads `AGENTS.md`, discovers both skills under `.agents/skills/`, and
runs the same session hook from `.codex/hooks.json`. Codex loads a
project's hooks only once they are trusted: open the checkout, run
`/hooks`, and review and trust the definition; an untrusted or changed
hook is skipped without a word in the session.

After `python3 scripts/item.py start ITEM`, start a session in the
worktree with the brief as its prompt, interactively or headless:

```sh
codex -C ../Landin-item "$(cat "$BRIEF")"
codex exec -C ../Landin-item "$(cat "$BRIEF")"
```

After a resume, a clear or a compaction the hook prints `item.py resume`
into the session as developer context.

The sandbox shows protected, empty `.git`, `.agents` and `.codex` entries
in the working directory that are not on disk, so `git clone URL .` is
refused as "not an empty directory" until it runs with approval, outside
the sandbox. Inside the sandbox `nix develop` cannot reach the Nix daemon
or write its fetcher cache, so on a host without a system Python every
call of the tools needs approval; run such a host's Codex sessions with
full access, or give them a `python3` on `PATH`.

Under Codex's workspace sandbox a session in a worktree cannot write the
clone's Git directory, which holds the worktree's own index and the item's
state: `git add`, `git commit`, `item.py note` and the report file all
fail with "Read-only file system". Give the session that directory as a
further writable root,
`--add-dir "$(git rev-parse --path-format=absolute --git-common-dir)"`,
and check with a first `git commit` that it took; otherwise run the item
without the sandbox.

Start the manager with `ROADMAP_MANAGER=1 codex` in the main checkout,
then `python3 scripts/manager.py begin` and the `roadmap-manager` skill.
If the session's first context does not show the manager's brief after a
clear, the hook did not see the variable: run
`python3 scripts/manager.py brief` yourself, which the skill says to do
first in any case.

`AGENTS.md` is held under 24 KiB so that it fits Codex's default
instruction budget with room for a host's own instructions.

## Antigravity (`agy`)

It reads `AGENTS.md`, discovers both skills under `.agents/skills/`, and
runs the session hook from `.agents/hooks.json` (which calls
`scripts/session_hook.py --format agy` and returns `injectSteps` JSON on
`SessionStart`).

After `python3 scripts/item.py start ITEM`, start a session in the item's
worktree with the brief as its prompt, interactively (`-i`) or headless
(`-p`):

```sh
cd ../Landin-item && agy -p --mode auto --model MODEL --effort medium \
    "$(cat "$BRIEF")"
```

Start the manager with `ROADMAP_MANAGER=1 agy` in the main checkout, then
`python3 scripts/manager.py begin` and the `roadmap-manager` skill. Only a
manager begun under Paseo can hand over with `manager.py handoff FILE --launch`.

Under Paseo, pass
`--provider antigravity/MODEL --thinking EFFORT --mode auto` (or
`provider: "antigravity"` to `create_agent`).

## Paseo

After `item.py start ITEM`, create or find the workspace for the printed
worktree. Give `create_agent` its `workspaceId`, `detached: true` and
`subscribe: true`, with the brief as the prompt. Detachment lets an agent
survive its manager's archive. Subscription delivers future turn notices.
Use labels `landin-item=ITEM` and `landin-role=coder`. ITEM is the state
directory name, including case and punctuation. Use `review` for a reviewer
and `integrator` with the batch identity for a batch.

From a shell, clear the three variables that would override `--cwd`:

```sh
env -u PASEO_AGENT_CWD -u PASEO_WORKSPACE_ID -u PASEO_AGENT_ID \
    paseo run --no-wait --cwd ../Landin-item --title ITEM \
    --label landin-item=ITEM --label landin-role=coder "$(cat "$BRIEF")"
```

Then call `subscribe_agent ID`. Check `paseo inspect ID` for placement
and status. Read the last activity and saved report of any agent already
settled when you subscribed. End the turn for notifications, or use
`paseo wait ID --timeout S` within a turn. Without notifications use
`manager.py wait`. After a reset that loses subscriptions, repeat
the subscription and status checks.

Run one managed clone per daemon because archive commands select by label
across the daemon. Start the first manager detached in the main checkout
with `--env ROADMAP_MANAGER=1 --label landin-role=manager
--label landin-manager-generation=1`. Run `python3 scripts/manager.py begin`
there and follow the `roadmap-manager` skill. Use `create_heartbeat` once per
manager agent to check `manager.py status`.

Prefer `paseo-respawn`'s `respawn` tool when available. It rotates the
provider session under the same agent ID, keeping subscriptions, pending
work, heartbeats and question ownership. Follow the
[skill's handover rule](../.agents/skills/roadmap-manager/SKILL.md#handing-over)
for the handoff and the event count across rotations.

Without session rotation, set `[manager] launch` as in
`process.local.toml.example`.
`manager.py handoff FILE --launch` starts a successor. End the outgoing
turn immediately. After 15 minutes pending, the outgoing holder can retry
or cancel the handover. The successor follows the brief and claims with
`manager.py started --token TOKEN`. A retry shares that token. Cancellation
invalidates it and force-archives the cancelled generation's agents.
If listing or archiving fails, repeat `handoff --cancel`. The claim
stays revoked. An idle agent with `waitingOn > 0` still has outstanding
work. Keep its subscription until the result arrives. The default agent
list includes background workspaces. `started` archives predecessor agents
and leaves their workspaces for the host's workspace sweep to report.
Check for other users before archiving an empty workspace.

An ordinary first manager runs `begin` itself and skips the claim.
To start from an owner's shell instead, seed a pending generation in
the main checkout and launch its labelled agent directly. For example,
with the owner's ledger in FILE and a new clone with no manager, run

```sh
python3 scripts/manager.py begin --generation 1 --ledger FILE > /dev/null &&
    paseo run --no-wait --cwd "$PWD" --env ROADMAP_MANAGER=1 \
        --label landin-role=manager --label landin-manager-generation=1 \
        'Run python3 scripts/manager.py brief and follow its instructions.'
```

For adoption substitute N in both places and add `--handoff PREVIOUS`
to `begin`. The agent claims with `manager.py started`. Only a holder
can use `handoff --launch`. The live ledger is now `.git/manager/ledger.md`
in the main checkout. Put any pointers to host instructions there.
The example launch template passes a path to the saved brief so even
large ledgers stay within the shell's argument limit.

For recovery from the owner's shell with `PASEO_AGENT_ID` unset, use
`manager.py handoff --cancel --owner "reason"` to resume the old generation
or `manager.py end --owner "reason"` to retire it. Both record the time
and reason in the ledger. Stop the old agents before restarting elsewhere.

Where the `asyncquestions` MCP (`ask_async`) is loaded, agents also
post maintainer questions to the inbox with `ref` set to the `Q-N` id
while keeping the question file under `roadmap/questions/` as the
repository record.

## Another harness

Any harness that reads `AGENTS.md` and can run shell commands works: the
skills' source is under `.agents/skills/`, and a harness that does not
discover skills is pointed at `.agents/skills/landin-change/SKILL.md` in its
first message. Without session hooks, the session runs the hook's two
commands itself, which both skills tell it to do first:

```sh
python3 scripts/item.py resume           # in an item's worktree
python3 scripts/manager.py brief         # as the manager
```

Automatic handover requires Paseo. For a manager begun outside Paseo,
run `manager.py end` and begin again under Paseo to use it.

## Single-host agents with SSH

Running all agents on one host and reaching other machines (a Mac, a
hardware rig, another architecture) over plain SSH avoids cross-host
agent plugins and remote state synchronization. Declare each peer under
`[hosts.<name>]` in the untracked `process.local.toml` (see
`process.local.toml.example`), then use `scripts/build_host.py`:

```sh
python3 scripts/build_host.py list
python3 scripts/build_host.py check mac
python3 scripts/build_host.py run mac --sync -- ./scripts/dev-test.sh --host --target=linux-x86-64 --suite=checking
python3 scripts/build_host.py clean mac
```

`--sync` pushes the local commit to `refs/remote-run/<tag>` on the
remote checkout using Git's delta transfer, checks it out detached in a
sibling worktree there (`<checkout>-remote-<tag>`), verifies that the
remote `HEAD` matches the local commit, runs the command inside it, and
returns the remote exit status unchanged. The remote host's own main
branch and working tree are left untouched. This SSH command runs in
the foreground. For a long run, use the [detached wrapper](process.md#local-agent-feedback).

Before the first `setup`, create a receiving Git checkout on the Linux
worker and check that Git over SSH can reach it. Copy the example's
`[build]` table into `process.local.toml` in the **main checkout**, even
for calls from linked worktrees. On the worker use
`~/landin-worker/process.local.toml`.
Restrict the port to the agent host in the tailnet policy, set the exact
bind and peer addresses and install the same random token in a mode 0600
file on each side. The worker runs arbitrary commands as its user.
Keep credentials off it.

Install Nix and a Nix build of Git on the worker. Set `git_bin` to the
directory containing that Git executable. The default `~/.nix-profile/bin`
works only if the profile supplies Git. For example, from a checkout
you can run `nix build --inputs-from . nixpkgs#git -o ~/landin-worker/git`
and set `git_bin = "~/landin-worker/git/bin"`.

Enable linger for the worker user. Install and enable the systemd user
unit `landin-build-worker.service` with `Restart=always`, `KillMode=process`,
`LimitCORE=0`, a `PATH` including both the Git directory and the Nix
profile bin directory, and `XDG_RUNTIME_DIR=%t`. Have it start Python
3.11 or newer on `%h/landin-worker/current/scripts/build_worker.py`.
Create both pool directories and in each write the slot count to
`slots` and the memory cap to `run-memory-max`. For a 256 GiB worker
start with four try slots and
eight full slots at 18G each. Set test workers and Python's CPU count
as in the example. Install the Cortex-M tools in
`~/.cache/landin/cortex-m` and link `~/work/.cortex-m` to it for lanes
that do not read `LANDIN_CORTEX_TOOLS`.

```sh
python3 scripts/build_host.py setup builder
python3 scripts/build_host.py status
python3 scripts/build_host.py try -- ./scripts/dev-test.sh --suite=parser
python3 scripts/build_host.py full --reuse -- python3 scripts/firmware_limits.py --base=origin/main
```

`setup` deploys the client's `origin/main`, switches the `current` link
and restarts the unit. You provision the checkout, configuration, token,
unit and pools yourself. Earlier deployments stay under `~/landin-worker`.
Once no run uses an old deployment, remove its worktree with
`git worktree remove` from the receiving checkout. Keep the one
`current` points to.

`status` reports its commit, sessions and jobs. Both pools use a
temporary commit with the working tree, HEAD and origin/main. The worker
pins the previous commit for the new run if all three match. Otherwise
the client pushes a new one over SSH.
The client refuses private files such as `.env` and `docs/secrets.md`.
If the worker's checkout differs from the requested tree, the worker
rebuilds its index and tries once more. A persistent mismatch ends
with exit 125 and the differing paths. The client keeps the original
snapshot and never resubmits a changed tree automatically.

The client contacts the worker over TCP. On a connection failure it
switches immediately to SSH (`--via=ssh` to force it). If SSH fails,
it retries with the same run ID for up to 60 seconds within the
remaining wait, or up to ten minutes with `--wait 0`. A failed
connection never starts a local build. To test a lost worker with
`item.py run`, make both TCP and SSH unavailable. Stopping the worker
alone lets SSH run the command and return its exit status.

`try` and `full` open the session if `item.py start` has not already done so. Supply a name
after the verb for other work. Each pool reuses its own checkout,
retaining ignored objects and unchanged source timestamps. Use
`--fresh` to replace it. The command limit defaults to 1800 seconds
for a try and 7200 for a full run, starting when a slot is held.
The wrapper verifies its systemd scope and memory cap before running
the command. The summary separates run time from queue time and says
when the command reached its time limit. A final refusal ends the run.
Use `attach` after a wait expires or a connection is lost.
`--reuse` joins a matching run or takes a passed result. Use
`cancel RUN` to stop one and `close NAME` to remove idle checkouts
and temporary refs. Saved results survive close.

The [wait recipe](process.md#local-agent-feedback) covers `attach`.
Find `result.json` under the item's `runs/RUN/` or in `box-runs/RUN/`
outside an item. Declare edits at submission with `--patch` to collect
`changes.patch` or `--apply` to collect and apply it while the local tree
still matches. Other jobs skip the result tree and patch, so a later
`attach --apply` cannot recover those edits. Use `--fetch PATH` for an
ignored file or directory under `artifacts/`, and `--log` for
`command.log` (automatic for firmware limits). The client saves the
verdict first and copies files over 4 MiB through SSH. A file error
leaves the command's status intact. Check `file_errors` in `--result FILE`
for collection or transfer failures. Retry a transfer with `attach RUN`,
adding `--log` for the log. For `--apply`, check `apply_outcome` for
`applied`, `unchanged` or `refused`. A refused patch that reached the
client stays on disk.

### Build scripts and probes

After updating the client, deploy the matching worker with `setup`.
For several steps on one snapshot, use `try` or `full` with
`--python FILE` or `--shell FILE` (Bash). Use `-` for standard input.
The encoded request, including the script, must fit in 1 MiB. The
script runs in the pinned environment with one slot, time limit and
record. Progress and the summary go to stderr. Standard output gets
the last 3500 bytes of the combined log even on success. Use `--log`
to fetch the full log and the helper's step logs under `artifacts/steps/`.

```sh
python3 scripts/build_host.py try --python - <<'PY'
import build_steps as steps

if steps.test("--suite=parser", "--suite=lowering"):
    raise SystemExit(steps.tail())
if steps.refine("example.ldn", "check"):
    raise SystemExit(steps.tail())
PY
```

`test` checks the build and accepts exact suite, case and fixture
selectors. Use `build()` for compilation alone. Each step returns its
exit status. Compare `tail(size)` after each call for up to that many
bytes of output (default 2000). Use `refine(None, "check", snippet=text)`
for source in memory or `run(program, *args)` for another command.
Scripts always run anew.

For a short read in the last prepared `try` checkout, use `probe`.
It skips synchronization, slots, records and collection. Local edits
are invisible and the previous command's edits may still be there.
Run a normal `try` after a service restart or to refresh the checkout.

```sh
python3 scripts/build_host.py probe --snippet - -- \
    compiler/ada/build/nix-x86_64-linux/debug/bin/refine check < example.ldn
```

`--snippet FILE` appends a temporary source path to the command.
The Linux host needs libseccomp.so.2 and a systemd user manager with
cgroup v2 CPU, memory and task controls. The single probe service
allows two seconds, one CPU and 128 MiB without swap. Its syscall
filter permits read-only opens and denies file changes, networking
and child processes. Use a single executable. A busy checkout or
missing controls prevent execution. Output stops at 1 MiB and the
client receives at most the last 3500 bytes.

### Item commands with a build host

With `[build]` configured, `start` opens a session. If the host is down,
the first build can open it later. `finish` closes the session before
archiving the item's agents and workspaces. Check its notes for any cleanup to retry.

`item.py run` starts a detached local client for `build_host.py full`.
Use `--here` to run locally or `--light` for a local wait. If the client
ends without a result, `resume` prints the attach command when it has a
run ID unless the worker confirmed cancellation. The worker can still
be running after a lost connection.

`push` sends the selected tests, script checks and firmware limits to
the worker with `--wait 0 --reuse`. Repeat the push after a lost connection
to join a matching run or use its passing result. The full `check.py` runs
locally with `--lane documents` so the local `--uncovered` check counts it
on either architecture. For a long push, wrap `item.py push` in
`run_logged.py --detach --light --output DIR --limit SECONDS --`.

## Models on this host

Copy `process.local.toml.example` to `process.local.toml` in the main
checkout and name the model each tier is on this host, spelled as your
launcher wants it. Start items by hand with the brief named by
`item.py start ITEM`. `item.py review NAME --launch` uses `[launch] review`
in the worktree and `manager.py handoff FILE --launch` uses `[manager] launch`
in the main checkout. Keep the local file out of Git.

## Enforcing promotion on GitHub

By default the rules are held by the tools: nothing stops a push to main
that did not go through `item.py promote`. To have GitHub refuse one,
protect the main branch: require the `gate` status check to pass and
disallow force pushes. A candidate's branch is pushed first, the workflow
runs on its head, and `item.py promote` then pushes that same commit to
main, which GitHub accepts because the commit already carries the passed
check. A commit that never ran the gate is refused. Keep this optional:
it ties the project to one forge, and the local gate record remains what
`promote` itself checks.

## What is the same everywhere

- One item, one fresh agent, its first message the brief.
- The agent ends with the report, sent and also written to its state
  directory.
- A question for the maintainer is a file with its default, however the
  environment notifies the maintainer of it.
- Nothing waits in a `sleep` loop, and nothing a successor needs is only
  in a conversation.
