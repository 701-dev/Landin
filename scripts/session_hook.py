#!/usr/bin/env python3
"""Claude Code hooks for work that a reopened session loses.

    python3 scripts/session_hook.py reopened     < SessionStart input
    python3 scripts/session_hook.py background   < PreToolUse input

A session refresh, an account move at a usage limit, an update or a
restart of the service that runs the agent, ends the agent's Claude Code
process and everything inside it: Agent-tool subagents, Bash commands
started with `run_in_background`, Monitor watches.  Nothing in the
conversation says so, and the notifications they would have sent never
come.  What outlives it is a run `scripts/run_logged.py --detach` started
and a Paseo agent.

`reopened` answers a SessionStart hook whose `source` is `resume` or
`fork`, the two that continue a conversation in a new process: it prints,
into the session's context, that the in-process work is gone, lists the
detached runs this session started or this checkout holds, each with its
state, and says that subagents are to be resumed or restarted.  `startup`
begins with no conversation to have lost work from, and `clear` and
`compact` keep the process and its work, so for those it prints nothing.

`background` answers a PreToolUse hook on Bash.  A command started with
`run_in_background` is refused, the reason telling the agent the detached
form, unless it is short or survives the session:

- it has a `timeout` of at most ten minutes, so the harness ends it
  within that and a reopen loses no more than that; a build, a focused
  case or a quick probe, which is most of what an agent backgrounds;
- every part of it is setup (`cd`, `export`, sourcing the environment)
  or `scripts/run_logged.py` with `--detach`, `--wait` or `--stop`, or
  `scripts/item.py`, whose runs and watches are detached: a lost wait
  loses nothing, since the run goes on and `--wait` attaches again.

Both read the hook's JSON on standard input and say nothing about a call
they do not concern.  docs/process.md ("Local agent feedback") gives the
hook commands, and `scripts/agent_hook.py --install` writes them.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_logged  # noqa: E402

#  The SessionStart sources whose session runs in a process other than
#  the one its conversation began in.
REOPENED = ("resume", "fork")
#  The longest background command allowed without going through a
#  detached run, in the Bash tool's milliseconds.
SHORT = 10 * 60 * 1000
#  A checkout's finished runs older than this are not listed; this
#  session's own always are.
RECENT = datetime.timedelta(days=1)
#  Lines of runs listed at most.
LISTED = 20
#  Words that begin a part of a command that only sets the shell up.
SETUP = {"cd", "export", ".", "source", "set", "true", ":", "unset", "umask"}


def checkout(cwd):
    """The top of the Git checkout holding CWD, or CWD itself."""
    try:
        top = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"],
                             text=True, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return Path(cwd)
    return Path(top.stdout.strip()) if top.returncode == 0 and top.stdout.strip() \
        else Path(cwd)


def within(path, root):
    try:
        Path(path).resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def run_state(output):
    """What became of a run: (finished, text)."""
    output = Path(output)
    try:
        result = json.loads((output / "result.json").read_text())
    except FileNotFoundError:
        result = None
    except (OSError, ValueError):
        return True, "result.json unreadable"
    if result is not None:
        text = "finished, exit %s" % result.get("exit_status", "?")
        if result.get("limit_reached"):
            text += ", stopped at its --limit"
        elif result.get("interrupted_by"):
            text += ", ended by signal %s" % result["interrupted_by"]
        return True, text
    try:
        pid = json.loads((output / "running.json").read_text())["pid"]
    except (OSError, ValueError, KeyError):
        return False, "not started yet"
    if not run_logged.alive(pid):
        return True, "lost: its wrapper ended without a result"
    return False, "still running"


def started(record):
    try:
        return datetime.datetime.fromisoformat(record.get("started_at", ""))
    except ValueError:
        return None


def item_runs(root):
    """Runs `item.py run` keeps for the items whose worktree is ROOT, which
    a wrapper older than the index did not list."""
    try:
        common = subprocess.run(["git", "-C", str(root), "rev-parse",
                                 "--path-format=absolute", "--git-common-dir"],
                                text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if common.returncode != 0:
        return []
    found = []
    for state in Path(common.stdout.strip()).glob("landin-items/*/state.json"):
        try:
            value = json.loads(state.read_text())
        except (OSError, ValueError):
            continue
        if not within(value.get("worktree", "/nonexistent"), root):
            continue
        for entry in value.get("runs", []):
            if isinstance(entry, dict) and entry.get("directory"):
                found.append({"output": entry["directory"], "cwd": entry.get("cwd", ""),
                              "command": entry.get("command", ""),
                              "started_at": entry.get("started", ""),
                              "item": value.get("item", "")})
    return found


def listed_runs(session, root, now=None):
    """The runs to name: (state, record), this session's first."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    seen, chosen = set(), []
    for record in run_logged.index_records() + item_runs(root):
        output = record["output"]
        if output in seen or not Path(output).exists():
            continue
        mine = bool(session) and record.get("session") == session
        here = within(record.get("cwd") or output, root) or "item" in record
        if not (mine or here):
            continue
        finished, text = run_state(output)
        when = started(record)
        if not mine and finished and when is not None and when.tzinfo is not None \
                and now - when > RECENT:
            continue
        seen.add(output)
        chosen.append((not mine, record.get("started_at", ""), text, record))
    chosen.sort(key=lambda entry: (entry[0], entry[1]))
    return [(text, record) for _, _, text, record in chosen]


def reopened(given, out=sys.stdout):
    if given.get("source") not in REOPENED:
        return 0
    cwd = given.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    root = checkout(cwd)
    runs = listed_runs(given.get("session_id", ""), root)
    lines = [
        "landin: this session was reopened (source %s) in a new Claude Code"
        " process. Everything the previous process ran inside itself is gone"
        " and will send no notification: Bash commands started with"
        " run_in_background, Monitor watches and Agent-tool subagents."
        % given["source"],
        "- A subagent that was running is to be resumed with SendMessage where"
        " its id still answers, or started again; read what it wrote to disk"
        " first. A Paseo agent goes on by itself.",
        "- A background command is to be started again, detached this time"
        " (`python3 scripts/run_logged.py --output DIR --detach --limit SECONDS"
        " -- COMMAND`), unless what it produced is already on disk.",
        "- An item's state: `python3 scripts/item.py resume ITEM`; a gate run"
        " pushed: `gh run view RUN`.",
    ]
    if runs:
        lines.append("Detached runs that outlived it, for session %s or %s"
                     " (wait on one with `python3 scripts/run_logged.py --wait"
                     " DIR`):" % (given.get("session_id", "?"), root))
        for text, record in runs[:LISTED]:
            command = record.get("command", "")
            if isinstance(command, list):
                command = shlex.join(command)
            lines.append("  %s: %s%s  [%s]" % (
                record["output"], text,
                " (item %s)" % record["item"] if record.get("item") else "",
                command[:120]))
        if len(runs) > LISTED:
            lines.append("  ... and %d more in %s" % (len(runs) - LISTED,
                                                      run_logged.runs_directory()))
    else:
        lines.append("No detached run_logged.py run of this session or of %s is"
                     " listed in %s." % (root, run_logged.runs_directory()))
    out.write("\n".join(lines) + "\n")
    return 0


def parts(command):
    """The command's parts between ;, &&, ||, | and &, as word lists; None
    where it does not split as the shell would."""
    #  A redirection's & joins no commands: 2>&1, >&2, &> and |&.
    command = re.sub(r"\d*[<>]&(\d+|-)", " ", command)
    command = command.replace("&>", ">").replace("|&", "|")
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    lexer.commenters = ""
    split, current = [], []
    try:
        for word in lexer:
            if word and set(word) <= set(";&|"):
                if current:
                    split.append(current)
                current = []
            else:
                current.append(word)
    except ValueError:
        return None
    if current:
        split.append(current)
    return split


def survives(words):
    """Whether one part of a command is setup, or a detached run's start,
    wait or stop."""
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
        words = words[1:]
    if not words or words[0] in SETUP:
        return True
    names = [Path(word).name for word in words]
    if "item.py" in names:
        return True
    if "run_logged.py" in names:
        after = words[names.index("run_logged.py") + 1:]
        if "--" in after:
            after = after[:after.index("--")]
        return any(word in ("--detach", "--wait", "--stop")
                   or word.startswith(("--wait=", "--stop="))
                   for word in after)
    return False


REFUSAL = (
    "landin: a command started with run_in_background ends with this Claude"
    " Code process, and a session refresh (an account move, an update, a"
    " restart of the agent's service) ends it with no notification and nothing"
    " in the conversation saying so. Start a long command detached, which"
    " outlives the session, and put only its wait in the background for the"
    " notification:\n"
    "  python3 scripts/run_logged.py --output DIR --detach --limit SECONDS --"
    " COMMAND\n"
    "  python3 scripts/run_logged.py --wait DIR --timeout 7000   (this one with"
    " run_in_background and a timeout of 7200000)\n"
    "or, for an item, `python3 scripts/item.py run ITEM NAME -- COMMAND`."
    " A command the harness stops within ten minutes may run in the background"
    " as it is: give it a timeout of at most 600000. docs/process.md, \"Local"
    " agent feedback\", says why.")


def background(given, out=sys.stdout):
    if given.get("tool_name") != "Bash":
        return 0
    tool_input = given.get("tool_input") or {}
    if tool_input.get("run_in_background") is not True:
        return 0
    timeout = tool_input.get("timeout")
    if isinstance(timeout, (int, float)) and 0 < timeout <= SHORT:
        return 0
    split = parts(str(tool_input.get("command", "")))
    if split and all(survives(words) for words in split):
        return 0
    out.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": REFUSAL}}) + "\n")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hook", choices=("reopened", "background"))
    args = parser.parse_args(argv)
    try:
        given = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        #  A hook that cannot read its input decides nothing.
        return 0
    if not isinstance(given, dict):
        return 0
    return (reopened if args.hook == "reopened" else background)(given)


if __name__ == "__main__":
    sys.exit(main())
