#!/usr/bin/env python3
"""The roadmap manager's memory, kept outside any one session.

    manager.py begin [--generation N --ledger FILE [--handoff FILE]]
    manager.py brief | status | agents
    manager.py event TEXT | read NAME ... | wait [--timeout S]
    manager.py handoff FILE --launch | handoff --retry | handoff --cancel [--owner REASON]
    manager.py started [--token TOKEN]  claim the generation and retire other managers
    manager.py end [--owner REASON]

Nothing here depends on one agent's identity surviving.  What a successor
needs is on disk: each item's state and report under the clone's Git
directory, the ledger and the handoffs under its manager/ directory.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import secrets
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import projectlib as lib  # noqa: E402
import sharedstate  # noqa: E402

HANDOFF_PARTS = ("RUNNING:", "NEXT:", "OWED:", "WATCH:", "NOT VERIFIED:")
DEFAULTS = {"events": 40, "ledger_lines": 150, "handoff_bytes": 6000, "launch": "",
            "publish": False, "agents": "paseo ls -g --background --json", "archive": "paseo archive {id} {force}",
            "workspace_archive": "paseo workspace archive {id}"}
LEDGER = """# Ledger

What the session that runs the roadmap must know and no tool already
records.  Edit it in place and keep it short: `manager.py` holds it to a
line budget.  What `item.py status` says is not repeated here.

## Agents

One line per agent started: the item, the agent's id, when.

## Order

The batches formed and planned, and the order their gates run in.

## Owed

What was promised to the maintainer or to an agent and is not yet done.
"""


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


class Manager:
    def __init__(self, cwd: Path):
        self.common = Path(lib.git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd))
        self.main_checkout = Path(
            lib.git("worktree", "list", "--porcelain", cwd=cwd).splitlines()[0].split(" ", 1)[1])
        self.home = self.common / "manager"
        self.items = self.common / lib.STATE_DIRECTORY
        config = lib.load_config(self.main_checkout)
        self.settings = {**DEFAULTS, **config.get("manager", {})}
        remote = config["project"]["remote"]
        self.shared = sharedstate.Shared(self.main_checkout, self.common, remote) \
            if remote and self.settings["publish"] is True else None
        self.fetched = 0.0

    def replace(self, name: str, text: str) -> None:
        # Writers hold the clone lock. Readers see a complete file.
        temporary = self.home / f".{name}.tmp"
        temporary.write_text(text)
        temporary.replace(self.home / name)

    def record(self, name: str, data: dict) -> None:
        self.replace(f"{name}.json", json.dumps(data) + "\n")

    @property
    def holder(self):
        return lib.manager_state(self.common, "holder")

    @property
    def pending(self):
        return lib.manager_state(self.common, "pending")

    def check_writer(self, recovery=False):
        agent = os.environ.get("PASEO_AGENT_ID")
        if self.holder.get("id") and agent != self.holder["id"]:
            raise SystemExit("manager.py: another agent holds this generation; stop")
        if self.pending and not recovery:
            raise SystemExit("manager.py: handover pending; stop or use handoff --retry or --cancel")

    def refresh(self, every: float = 0) -> None:
        """Other clones' items, read from the remote at most once per `every` seconds."""
        if self.shared and time.monotonic() - self.fetched >= every:
            self.shared.fetch_others()
            self.fetched = time.monotonic()

    def publish(self) -> None:
        if self.shared and self.home.is_dir():
            self.shared.publish("manager", self.home, exclude=("seen.json", "holder.json", "pending.json"))

    @property
    def active(self) -> bool:
        return (self.home / "generation").exists()

    @property
    def generation(self) -> int:
        return int((self.home / "generation").read_text())

    def require(self) -> None:
        if not self.active:
            raise SystemExit("manager.py: no roadmap manager is running here; `manager.py begin` starts one")

    def events(self, generation=None) -> list:
        path = self.home / f"events-{generation or self.generation}.log"
        return path.read_text().splitlines() if path.exists() else []

    def ledger_lines(self) -> int:
        return len((self.home / "ledger.md").read_text().splitlines())

    def last_handoff(self) -> Path | None:
        path = self.home / "handoffs" / f"{self.generation - 1}.md"
        return path if path.exists() else None

    # ---- what changed on disk

    def snapshot(self) -> dict:
        """The files whose change is an event for the manager."""
        watched = {}
        self.refresh(every=30)
        patterns = ["*/state.json", "*/report.md", "done/*/report.md", "done/*/state.json", "queue.json",
                    "remote/*/.commit", "remote/*/report.md"]
        for pattern in patterns:
            for path in self.items.glob(pattern):
                watched[str(path.relative_to(self.common))] = path.stat().st_mtime_ns
        main_questions = {}
        for path in (self.main_checkout / lib.QUESTION_DIR).glob("Q-*.md"):
            state = "answered" if lib.question_parts(path.read_text())["answered"] else "open"
            main_questions[path.name] = state
            watched[f"{self.main_checkout.name}/{path.name}"] = state
        for state_file in self.items.glob("*/state.json"):
            tree = Path(json.loads(state_file.read_text())["worktree"])
            if not tree.exists():
                continue
            for path in (tree / lib.QUESTION_DIR).glob("Q-*.md"):
                state = "answered" if lib.question_parts(path.read_text())["answered"] else "open"
                if main_questions.get(path.name) != state:
                    watched[f"{tree.name}/{path.name}"] = state
        return watched

    def changes(self, record: bool) -> list:
        seen_path = self.home / "seen.json"
        seen = json.loads(seen_path.read_text()) if seen_path.exists() else {}
        current = self.snapshot()
        out = []
        for name, value in current.items():
            if name not in seen:
                out.append(f"new: {name}")
            elif seen[name] != value:
                out.append(f"changed: {name}" + (f" ({value})" if isinstance(value, str) else ""))
        out += [f"gone: {name}" for name in seen if name not in current]
        if record:
            seen_path.write_text(json.dumps(current))
        return out

    def reports(self) -> list:
        """Reports nobody has marked read, whichever generation they came in."""
        path = self.home / "read.json"
        read = json.loads(path.read_text()) if path.exists() else {}
        found = [p for pattern in ("*/report.md", "done/*/report.md", "remote/*/report.md")
                 for p in self.items.glob(pattern)]
        return sorted(p for p in found if read.get(p.parent.name) != self.stamp(p))

    @staticmethod
    def stamp(report: Path):
        """What identifies one writing of a report: another clone's by its content."""
        if report.parent.parent.name == "remote":
            return report.read_text()
        return report.stat().st_mtime_ns

    def mark_read(self, names: list) -> list:
        path = self.home / "read.json"
        read = json.loads(path.read_text()) if path.exists() else {}
        missing = []
        for name in names:
            report = next((p for p in (self.items / name / "report.md", self.items / "done" / name / "report.md",
                                       self.items / "remote" / name / "report.md") if p.exists()), None)
            if report is None:
                missing.append(name)
            else:
                read[name] = self.stamp(report)  # a report rewritten later is unread again
        path.write_text(json.dumps(read))
        return missing


def run_tool(manager: Manager, *args: str) -> str:
    script = Path(__file__).resolve().parent / "item.py"
    result = subprocess.run([sys.executable, str(script), "--repo", str(manager.main_checkout), *args], cwd=manager.main_checkout,
                            text=True, capture_output=True)
    if result.returncode:
        raise SystemExit(f"manager.py: item status failed: {result.stderr}")
    return result.stdout.strip()


def brief(manager: Manager, incoming=None, token=None) -> str:
    generation = manager.generation + int(incoming is not None)
    if incoming is None:
        handoff = manager.last_handoff()
        incoming = handoff.read_text() if handoff else None
    claim_needed = token is not None or manager.pending.get("generation") == generation
    claim_command = "manager.py started" + (f" --token {token}" if token else "")
    reports = manager.reports()
    register = manager.main_checkout / lib.REGISTER_PAGE
    heading = "## Questions for the maintainer"
    lines = register.read_text().splitlines()
    if heading not in lines:
        raise SystemExit(f"manager.py: {register} lacks the heading {heading!r}")
    questions = "\n".join(lines[lines.index(heading) + 1:]).strip()
    on_main = {path.name for path in (manager.main_checkout / lib.QUESTION_DIR).glob("Q-*.md")}
    for state_file in sorted(manager.items.glob("*/state.json")):  # asked on a branch, not yet on main
        state = json.loads(state_file.read_text())
        for path in sorted((Path(state["worktree"]) / lib.QUESTION_DIR).glob("Q-*.md")):
            found = lib.question_parts(path.read_text())
            if path.name not in on_main and not found["answered"]:
                questions += (f"\n| {path.stem} (on {state['item']}'s branch, {path}): "
                              f"{lib.one_line(found['heading'].split(' — ', 1)[-1])} | {lib.one_line(found['asked'])} "
                              f"| {lib.one_line(found['parts']['Default until answered:'] or '')} "
                              f"| {lib.one_line(found['parts']['What waits on the answer:'] or '')} |")
    parts = [
        f"# Roadmap manager, generation {generation}",
        "You run the roadmap of this clone and do no item work.  Read the roadmap-manager skill\n"
        "(.agents/skills/roadmap-manager/SKILL.md) first.  Everything you know is below and on disk;\n"
        "nothing from an earlier generation's conversation reaches you.  Verify before you act on it:\n"
        "read the hash, the run and the clock rather than trusting this text.",
        f"Main checkout: {manager.main_checkout}\nManager state: {manager.home}\n"
        f"Hand over after {manager.settings['events']} events (`manager.py event TEXT` counts them); "
        f"{len(manager.events(generation))} so far.",
        ("Run manager.py agents and subscribe_agent for each listed agent. "
        "Read each settled agent’s status, last activity and saved report.md. "
        "An idle agent with waitingOn > 0 still has work pending. "
        'Create your own heartbeat. Call list_questions with scope: "host" and pass the outgoing '
        f"manager's question IDs to take_over_questions. Then run {claim_command}. "
        "Stop if another agent won. Retry started if archiving failed. "
        if claim_needed else "Create your own heartbeat. ") +
        "The heartbeat should check manager.py status and after 15 minutes pending run "
        "manager.py handoff --retry or --cancel.",
        "## Handoff from generation " + str(generation - 1) + "\n\n" + incoming.strip()
        if incoming else "## Handoff\n\nNo handoff supplied.",
        "## Ledger\n\n" + (manager.home / "ledger.md").read_text().strip(),
        "## What is running (`item.py status`)\n\n" + run_tool(manager, "status"),
        "## Reports not yet read (`manager.py read NAME` once you have acted on one)\n\n"
        + ("\n".join(str(path) for path in reports) or "none"),
        "## Open questions\n\n" + (questions or "none"),
    ]
    return "\n\n".join(parts) + "\n"


def cmd_begin(manager: Manager, args) -> None:
    if args.handoff and not args.generation:
        raise SystemExit("manager.py: --handoff requires --generation")
    handoff = args.handoff.read_text() if args.handoff else None
    ledger = args.ledger.read_text() if args.ledger else LEDGER
    if len(ledger.splitlines()) > manager.settings["ledger_lines"]:
        raise SystemExit(f"manager.py: ledger over {manager.settings['ledger_lines']} lines")
    if args.generation is not None and args.generation < 1:
        raise SystemExit("manager.py: generation must be positive")
    if not manager.active and manager.shared and not (args.generation or args.ledger):
        manager.shared.run("fetch", "-q", manager.shared.remote, f"+{sharedstate.REFS}/manager:{sharedstate.SEEN}/manager")
        commit = manager.shared.run("rev-parse", "-q", "--verify", f"{sharedstate.SEEN}/manager").stdout.strip()
        if commit:
            manager.shared.materialize(commit, manager.home)
            (manager.home / ".commit").unlink()
            (manager.home / "handoffs").mkdir(exist_ok=True)
            manager.record("pending", {"generation": manager.generation, "old": None, "since": now()})
            manager.changes(record=True)
            print(f"[continuing the manager another clone began, at generation {manager.generation}]\n")
            print(brief(manager))
            return
    if manager.active:
        raise SystemExit(f"manager.py: generation {manager.generation} is already running; `manager.py brief` "
                         "gives a new session its start")
    (manager.home / "handoffs").mkdir(parents=True, exist_ok=True)
    (manager.home / "ledger.md").write_text(ledger)
    (manager.home / "generation").write_text(f"{args.generation or 1}\n")
    if handoff is not None:
        (manager.home / "handoffs" / f"{args.generation - 1}.md").write_text(handoff)
    if args.generation:
        manager.record("pending", {"generation": args.generation or 1, "old": None, "since": now()})
    elif agent := os.environ.get("PASEO_AGENT_ID"):
        manager.record("holder", {"id": agent, "generation": 1, "former": []})
    manager.changes(record=True)
    print(brief(manager))


def cmd_brief(manager: Manager, args) -> None:
    manager.require()
    print(brief(manager))


def cmd_event(manager: Manager, args) -> None:
    manager.require()
    with (manager.home / f"events-{manager.generation}.log").open("a") as handle:
        handle.write(f"{now()} {' '.join(args.text)}\n")
    count, limit = len(manager.events()), manager.settings["events"]
    lines, cap = manager.ledger_lines(), manager.settings["ledger_lines"]
    print(f"event {count} of {limit} in generation {manager.generation}")
    if lines > cap:
        print(f"the ledger has {lines} lines, over {cap}: shorten it now, dropping what `item.py status` already says")
    if count >= limit:
        print("hand over now: write the handoff in the skill's form and run `manager.py handoff FILE --launch`")


def cmd_read(manager: Manager, args) -> None:
    manager.require()
    missing = manager.mark_read(args.names)
    if missing:
        raise SystemExit(f"manager.py: no report from {', '.join(missing)}")
    print(f"{len(manager.reports())} report(s) still unread")


def cmd_wait(manager: Manager, args) -> None:
    manager.require()
    deadline = None if (args.forever or args.timeout <= 0) else time.monotonic() + args.timeout
    while True:
        found = manager.changes(record=False)
        if found:
            with lib.locked(manager.common):
                manager.check_writer()
                manager.changes(record=True)
            print("\n".join(found))
            return
        if deadline is not None and time.monotonic() >= deadline:
            print(f"nothing changed in {args.timeout} s")
            raise SystemExit(124)
        step = 5 if deadline is None else min(5, max(0.2, deadline - time.monotonic()))
        time.sleep(step)


def cmd_handoff(manager: Manager, args) -> None:
    manager.require()
    pending = manager.pending
    if args.retry or args.cancel:
        if pending and not args.owner and pending.get("old") != os.environ.get("PASEO_AGENT_ID"):
            raise SystemExit("manager.py: only the outgoing manager may retry or cancel")
        if args.file or not pending.get("old"):
            raise SystemExit("manager.py: retry or cancel needs a pending handover and no file")
        if pending.get("cancelling") and args.retry:
            raise SystemExit("manager.py: cancellation in progress; repeat handoff --cancel")
        if args.cancel:
            # Revoke the claim even if listing or archiving fails. Keep
            # the generation available for a second cleanup attempt.
            manager.record("pending", {**pending, "cancelling": True})
            try:
                agents = live_agents(manager)
            except (OSError, ValueError, subprocess.CalledProcessError) as error:
                raise SystemExit(f"manager.py: cannot list agents; repeat handoff --cancel: {error}")
            targets = [row for row in agents
                       if row["labels"]["landin-role"] == "manager"
                       and row["labels"].get("landin-manager-generation") == str(pending["generation"])
                       and row["id"] != pending["old"]]
            failed = [row["id"] for row in targets if not archive(manager, row["id"], "--force")]
            if failed:
                raise SystemExit(f"manager.py: archive failed for {failed}; repeat handoff --cancel")
            record_owner(manager, args)
            (manager.home / "pending.json").unlink()
            print("handover cancelled; continue this generation")
            return
    elif not args.file:
        raise SystemExit("manager.py: supply a handoff file with --launch")
    agent = os.environ.get("PASEO_AGENT_ID")
    if not agent or manager.holder.get("id") != agent:
        raise SystemExit("manager.py: handoff requires the holder's PASEO_AGENT_ID; outside Paseo, end and begin again under Paseo")
    if manager.holder.get("archiving"):
        raise SystemExit("manager.py: repeat started to finish archiving first")
    generation = manager.generation
    path = manager.home / "handoffs" / f"{generation}.md"
    source = path if args.retry else args.file
    text = sys.stdin.read() if source == "-" else Path(source).read_text()
    problems = [f"lacks its `{part}` part" for part in HANDOFF_PARTS
                if not any(line.startswith(part) for line in text.splitlines())]
    limit = manager.settings["handoff_bytes"]
    if len(text.encode()) > limit:
        problems.append(f"is {len(text.encode())} bytes, over {limit}: it says what no tool records, not the history")
    if manager.ledger_lines() > manager.settings["ledger_lines"]:
        problems.append(f"comes with a ledger over {manager.settings['ledger_lines']} lines; shorten the ledger first")
    if problems:
        raise SystemExit("manager.py: the handoff " + "; ".join(problems))
    launch = manager.settings["launch"]
    if not launch:
        raise SystemExit("manager.py: set [manager] launch in process.local.toml")
    token = pending["token"] if args.retry else secrets.token_hex(16)
    prompt = manager.home / f"brief-{generation + 1}-{token}.md"
    _, model, effort = lib.role_model(lib.load_config(manager.main_checkout), "manager")
    command = launch.format(prompt=shlex.quote(str(prompt)), cwd=shlex.quote(str(manager.main_checkout)),
                            generation=generation + 1, model=shlex.quote(model), effort=shlex.quote(effort))
    message = brief(manager, text, token)
    path.write_text(text.rstrip("\n") + "\n")
    prompt.write_text(message)
    manager.record("pending", {"generation": generation + 1, "old": agent, "token": token, "since": now()})
    try:
        subprocess.run(command, shell=True, cwd=manager.main_checkout, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        if pending:  # an earlier launch may still claim
            manager.record("pending", pending)
        else:
            (manager.home / "pending.json").unlink()
        raise SystemExit(f"manager.py: launch failed: {error}")
    print("successor launched; end this turn now")


def active_agents(manager):
    result = subprocess.run(manager.settings["agents"], shell=True, cwd=manager.main_checkout,
                            text=True, stdout=subprocess.PIPE, check=True)
    return [row for row in json.loads(result.stdout)
            if not row.get("archivedAt")]


def live_agents(manager):
    return [row for row in active_agents(manager) if (row.get("labels") or {}).get("landin-role")]


def cmd_agents(manager, args):
    print(json.dumps(live_agents(manager), indent=2))


def claim(manager, agent, token):
    manager.require()
    pending, holder = manager.pending, manager.holder
    if not pending:
        if holder.get("id") == agent and holder.get("archiving"):
            return
        raise SystemExit("manager.py: no claim available; stop")
    if pending.get("cancelling") or pending.get("token") != token:
        raise SystemExit("manager.py: stale or missing handover token; stop")
    # The holder record commits the claim. If interrupted after that
    # rename, only its winner can finish advancing the generation.
    if holder.get("generation") == pending["generation"]:
        if holder["id"] != agent:
            raise SystemExit("manager.py: generation already claimed; stop")
        manager.replace("generation", f"{pending['generation']}\n")
        (manager.home / "pending.json").unlink()
        return
    if agent == pending["old"] or agent in holder.get("former", []):
        raise SystemExit("manager.py: a former or outgoing manager cannot claim; stop")
    generation = pending["generation"]
    if not any(row["id"] == agent and row["labels"]["landin-role"] == "manager"
               and row["labels"].get("landin-manager-generation") == str(generation)
               for row in live_agents(manager)):
        raise SystemExit(f"manager.py: expected a manager labelled for generation {generation}; stop")
    former = holder.get("former", [])
    if pending["old"]:
        former.append(pending["old"])
    manager.record("holder", {"id": agent, "generation": generation, "former": former, "archiving": True})
    manager.replace("generation", f"{generation}\n")
    (manager.home / "pending.json").unlink()


def archive(manager, target, force):
    command = manager.settings["archive"].format(id=shlex.quote(target), force=force)
    return subprocess.run(command, shell=True, cwd=manager.main_checkout).returncode == 0


def archive_workspace(manager, workspace):
    command = manager.settings["workspace_archive"].format(id=shlex.quote(workspace))
    return subprocess.run(command, shell=True, cwd=manager.main_checkout).returncode == 0


def archive_others(manager, agent):
    failed = []
    for row in live_agents(manager):
        if row["id"] == agent or row["labels"]["landin-role"] != "manager":
            continue
        target = row["id"]
        deadline = time.monotonic() + 120
        while row and row["status"] == "running" and time.monotonic() < deadline:
            time.sleep(min(2, max(0, deadline - time.monotonic())))
            row = next((a for a in live_agents(manager) if a["id"] == target), None)
        if row:
            force = "--force" if row["status"] == "running" else ""
            if not archive(manager, target, force):
                failed.append(target)
    if failed:
        raise SystemExit(f"manager.py: archive failed for {failed}; repeat started")


def cmd_started(manager, args):
    agent = os.environ.get("PASEO_AGENT_ID")
    if not agent:
        raise SystemExit("manager.py: started requires PASEO_AGENT_ID")
    with lib.locked(manager.common):
        claim(manager, agent, args.token)
    # Do not keep item agents waiting for the old manager to settle.
    try:
        archive_others(manager, agent)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"manager.py: archive failed; repeat started: {error}")
    with lib.locked(manager.common):
        manager.check_writer()
        manager.record("holder", {**manager.holder, "archiving": False})
        manager.publish()
    print(f"generation {manager.generation} claimed by {agent}")


def cmd_status(manager: Manager, args) -> None:
    if not manager.active:
        print("no roadmap manager is running here")
        return
    if pending := manager.pending:
        print(f"generation {pending['generation']} pending since {pending['since']}")
    print(f"generation {manager.generation}, {len(manager.events())} of {manager.settings['events']} events, "
          f"ledger {manager.ledger_lines()} of {manager.settings['ledger_lines']} lines, "
          f"{len(manager.reports())} report(s) unread")


def record_owner(manager, args):
    if args.owner:
        action = "handoff --cancel" if args.command == "handoff" else "end"
        with (manager.home / "ledger.md").open("a") as ledger:
            ledger.write(f"\n{now()} owner {action}: {args.owner}\n")


def cmd_end(manager: Manager, args) -> None:
    manager.require()
    record_owner(manager, args)
    ended = manager.home.with_name(f"manager-ended-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}")
    manager.home.rename(ended)
    print(f"managing ended; its ledger and handoffs are kept in {ended}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("begin")
    p.add_argument("--generation", type=int)
    p.add_argument("--ledger", type=Path)
    p.add_argument("--handoff", type=Path)
    sub.add_parser("agents")
    sub.add_parser("started").add_argument("--token")
    sub.add_parser("brief")
    p = sub.add_parser("event"); p.add_argument("text", nargs="+")
    p = sub.add_parser("read"); p.add_argument("names", nargs="+")
    p = sub.add_parser("wait"); p.add_argument("--timeout", type=float, default=270)
    p.add_argument("--forever", action="store_true")
    p = sub.add_parser("handoff"); p.add_argument("file", nargs="?")
    p.add_argument("--owner", metavar="REASON")
    mode = p.add_mutually_exclusive_group(required=True)
    for option in ("--launch", "--retry", "--cancel"):
        mode.add_argument(option, action="store_true")
    sub.add_parser("status")
    sub.add_parser("end").add_argument("--owner", metavar="REASON")
    args = parser.parse_args()
    owner = getattr(args, "owner", None)
    if owner is not None:
        if "PASEO_AGENT_ID" in os.environ or not owner.strip() or len(owner.splitlines()) != 1:
            parser.error("--owner needs a one-line reason and PASEO_AGENT_ID unset")
        if args.command == "handoff" and not args.cancel:
            parser.error("--owner applies only to end or handoff --cancel")
    try:
        manager = Manager(Path.cwd())
    except (lib.GitError, lib.ConfigError) as error:
        print(f"manager.py: {error}", file=sys.stderr)
        return 1
    try:
        handler = globals()["cmd_" + args.command]
        if args.command in ("status", "brief", "agents", "wait", "started"):
            handler(manager, args)
        else:
            with lib.locked(manager.common):
                recovery = args.command == "handoff" and (args.retry or args.cancel)
                if not owner:
                    manager.check_writer(recovery)
                handler(manager, args)
                if args.command != "end":
                    manager.publish()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"manager.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
