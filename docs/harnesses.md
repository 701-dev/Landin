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
For handover under Paseo use `manager.py handoff FILE --launch`.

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
`python3 scripts/manager.py begin` and the `roadmap-manager` skill. Hand over
with `manager.py handoff FILE --launch`.

Under Paseo, pass
`--provider antigravity/MODEL --thinking EFFORT --mode auto` (or
`provider: "antigravity"` to `create_agent`).

## Paseo

Paseo's own CLI is enough; no plugin is needed.

After `item.py start`, start one agent in the item's worktree with the
brief as its prompt:

```sh
env -u PASEO_AGENT_CWD -u PASEO_WORKSPACE_ID -u PASEO_AGENT_ID \
    paseo run --no-wait --cwd ../Landin-item --title ITEM \
    "$(cat "$BRIEF")"
```

A new agent without `--cwd` shares the caller's checkout and isolates
nothing. Started from inside another Paseo agent, the caller's own
`PASEO_AGENT_CWD`, `PASEO_WORKSPACE_ID` and `PASEO_AGENT_ID` win over
`--cwd` unless unset as above; check the new agent's directory with
`paseo inspect ID`. Unsetting `PASEO_AGENT_ID` detaches the agent so it is
not grouped as a subagent and sends no notifications. Where the Paseo MCP
is loaded, `create_agent` with `cwd: WORKTREE` both isolates the worktree
and keeps the parent link and notifications.

Start the manager as an agent in the main checkout with
`--env ROADMAP_MANAGER=1 --label landin-role=manager
--label landin-manager-generation=1` and the prompt "Run `python3 scripts/manager.py
begin` and follow the roadmap-manager skill." Set `process.local.toml`'s
`[manager] launch` to the `paseo run` line given in
`process.local.toml.example`; `manager.py handoff FILE --launch` then
starts each next generation as a new agent, and the old one ends.

The manager runs `python3 scripts/manager.py wait --forever` in the
background rather than relying on notifications alone: a successor has a
new agent id, and notifications from background-work waits are progress
lines rather than reports.

The successor claims the generation with `manager.py started` and
archives the other managers.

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

For an orchestrator that starts agents from a command line, set
`manager.launch` to that command, with `{prompt}` for the file holding
the first message and `{cwd}` for the main checkout.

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
branch and working tree are left untouched.

For a Linux build worker, copy the example's `[build]` table into
`process.local.toml` in the **main checkout**, even for calls from linked
worktrees. On the worker use `~/landin-worker/process.local.toml`.
Restrict the port to the agent host in the tailnet policy, set the exact
bind and peer addresses and install the same random token in a mode 0600
file on each side. The worker runs arbitrary commands as its user.
Keep credentials off it.

Configure the build host's systemd user unit `landin-build-worker.service`
with linger, `Restart=always`, `KillMode=process`, `LimitCORE=0`, a
`PATH` including `%h/.nix-profile/bin` for nix and git, and
`XDG_RUNTIME_DIR=%t`. Start Python 3.11 or newer on
`%h/landin-worker/current/scripts/build_worker.py`. In each configured
pool directory write the slot count to `slots` and the memory cap to
`run-memory-max`. For a 256 GiB worker start with four try slots and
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

`setup` deploys the client's `origin/main` and restarts the unit.
`status` reports its commit, sessions and jobs. Both pools push a
temporary commit over SSH with the working tree, HEAD and origin/main.
The client refuses private files such as `.env` and `docs/secrets.md`.
It contacts the worker over TCP and falls back to SSH (`--via=ssh` to
force it). A failed connection never starts a local build.

`try` and `full` open the item's session on first use. Supply a name
after the verb for other work. Each pool reuses its own checkout,
retaining ignored objects and unchanged source timestamps. Use
`--fresh` to replace it. The command limit defaults to 1800 seconds
for a try and 7200 for a full run, starting when a slot is held.
`--reuse` joins a matching run or takes a passed result. Use
`cancel RUN` to stop one and `close NAME` to remove idle checkouts
and temporary refs. Saved results survive close.

The [wait recipe](process.md#local-agent-feedback) covers `attach`.
Find `result.json` and `changes.patch` under the item's `runs/RUN/`
or in `box-runs/RUN/` outside an item. Use `--apply` to apply the
patch while the local tree still matches, `--fetch PATH` for an
ignored file or directory under `artifacts/`, and `--log` for
`command.log` (automatic for firmware limits). Files over 4 MiB need
rsync on both hosts.

## Models on this host

Copy `process.local.toml.example` to `process.local.toml` in the main
checkout and name the model each tier is on this host, spelled as your
launcher wants it. `python3 scripts/item.py model` then lists what every
role runs on, `item.py start ITEM --launch` starts the item's agent on
the `item` role's model with the `[launch]` command you set there,
`item.py review NAME --launch` starts a reviewer on the `second` tier,
meant for a model of another provider than the one that writes (when
that provider cannot be reached, start the reviewer by hand on the
standard tier with the brief `item.py review NAME` prints, and say so in
the report), and `manager.py handoff FILE --launch` does the same for
the manager. The file is ignored by Git: accounts, plans and model names
stay on the host. [The loop](process.md#the-loop-that-runs-now) says
which role does what.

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
