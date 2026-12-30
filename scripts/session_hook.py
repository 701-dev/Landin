#!/usr/bin/env python3
"""Claude Code hooks for work that a reopened session loses.

    python3 scripts/session_hook.py reopened     < SessionStart input
    python3 scripts/session_hook.py background   < PreToolUse input
    python3 scripts/session_hook.py rooted       < SessionStart or
                                                   UserPromptSubmit input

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

`rooted` makes a session started in the wrong checkout say so before it
works there.  On a SessionStart of source `startup` or `resume` in an
item's worktree it names a branch other than the one `item.py start`
recorded, and hooks main has changed since the branch left it.  On the
first prompt of a session, the one a brief arrives in, it names a brief
of an item (`landin-items/ITEM`) whose worktree is not the session's
checkout: `paseo run --cwd` called from inside a Paseo agent has started
agents in the caller's checkout.  A session in the clone's main checkout
or any checkout no item owns, the roadmap manager's, hears nothing.

All of them read the hook's JSON on standard input and say nothing about a
call they do not concern.  The repository's `.claude/settings.json` gives
the hook commands, and docs/process.md ("Local agent feedback") says what
each does.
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


def git_out(root, *arguments):
    """What git prints for ARGUMENTS in ROOT, or None where it fails."""
    try:
        done = subprocess.run(["git", "-C", str(root), *arguments], text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def item_states(root, finished=False):
    """The state of every item of ROOT's clone `item.py` keeps, finished
    ones only where FINISHED says."""
    common = git_out(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        return []
    found = []
    for state in sorted(Path(common).glob("landin-items/*/state.json")):
        try:
            value = json.loads(state.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(value, dict) and (finished or value.get("phase") != "finished"):
            value.setdefault("item", state.parent.name)
            found.append(value)
    return found


def same(path, other):
    try:
        return Path(path).resolve() == Path(other).resolve()
    except OSError:
        return False


def item_runs(root):
    """Runs `item.py run` keeps for the items whose worktree is ROOT, which
    a wrapper older than the index did not list."""
    found = []
    for value in item_states(root, finished=True):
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


#  What the session's hooks run from a checkout: a branch that left main
#  before main changed one of them runs the older hooks.
HOOK_FILES = (".claude/settings.json", "scripts/session_hook.py",
              "scripts/agent_env.sh")
#  An item's state directory, as a brief names it.
BRIEF_NAME = re.compile(r"landin-items/([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)")


def first_prompt(given):
    """Whether no user turn is in the transcript yet: Claude Code 2.1.331
    writes the transcript after a session's first UserPromptSubmit hook."""
    try:
        with open(given.get("transcript_path") or "/nonexistent",
                  encoding="utf-8", errors="replace") as transcript:
            return not any('"type":"user"' in line for line in transcript)
    except OSError:
        return True


def wrong_branch(root, state):
    branch = git_out(root, "symbolic-ref", "--short", "-q", "HEAD") or "a detached HEAD"
    if branch == state.get("branch"):
        return None
    return ("this worktree, %s, is item %s's, which `item.py start` put on"
            " branch %s, and it has %s checked out: `git -C %s switch %s`, then"
            " `python3 scripts/item.py resume %s`" % (
                root, state["item"], state.get("branch"), branch, root,
                state.get("branch"), state["item"]))


def older_hooks(root):
    """Whether main changed the hooks' files since ROOT's branch left it,
    and the branch did not change them itself."""
    for main in ("origin/main", "main"):
        if git_out(root, "rev-parse", "-q", "--verify", main + "^{commit}"):
            break
    else:
        return None
    if git_out(root, "merge-base", "--is-ancestor", main, "HEAD") is not None:
        return None
    base = git_out(root, "merge-base", main, "HEAD")
    if not base:
        return None
    theirs = git_out(root, "diff", "--name-only", base, main, "--", *HOOK_FILES)
    ours = git_out(root, "diff", "--name-only", base, "HEAD", "--", *HOOK_FILES)
    if not theirs or ours != "":
        return None
    return ("%s changed this session's hooks (%s) after this branch left it,"
            " so the session runs the older ones: `git -C %s merge %s`, then"
            " start a fresh session" % (main, ", ".join(theirs.split()), root, main))


def misrooted(root, state):
    worktree = state.get("worktree", "")
    where = "the clone's main checkout" if git_out(
        root, "rev-parse", "--path-format=absolute", "--git-dir") == git_out(
        root, "rev-parse", "--path-format=absolute", "--git-common-dir") \
        else "a checkout that is not the item's"
    return ("this session runs in %s, %s, but its first prompt is item %s's"
            " brief, whose worktree is %s on branch %s. Work only there: start"
            " the agent again with that directory (`paseo run --cwd` given from"
            " inside a Paseo agent takes the caller's directory unless"
            " PASEO_AGENT_CWD, PASEO_WORKSPACE_ID and PASEO_AGENT_ID are unset"
            " first: `env -u PASEO_AGENT_CWD -u PASEO_WORKSPACE_ID -u"
            " PASEO_AGENT_ID paseo run --cwd %s"
            " ...`), or run every command as `cd %s && ...` and give every file"
            " by its path there; then `python3 scripts/item.py resume %s`" % (
                where, root, state["item"], worktree, state.get("branch"),
                worktree, worktree, state["item"]))


def rooted(given, out=sys.stdout):
    event = given.get("hook_event_name")
    cwd = given.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    root = checkout(cwd)
    found = []
    if event == "SessionStart" and given.get("source") in ("startup", "resume"):
        for state in item_states(root):
            if same(state.get("worktree", "/nonexistent"), root):
                found += [said for said in (wrong_branch(root, state),
                                            older_hooks(root)) if said]
                break
    elif event == "UserPromptSubmit" and first_prompt(given):
        names = set(BRIEF_NAME.findall(str(given.get("prompt", ""))))
        if len(names) == 1:
            name = names.pop()
            for state in item_states(root):
                if state["item"] == name and state.get("worktree") and \
                        not same(state["worktree"], root):
                    found.append(misrooted(root, state))
    if not found:
        return 0
    text = "\n".join("landin: " + said for said in found)
    out.write(json.dumps({"systemMessage": text, "hookSpecificOutput": {
        "hookEventName": event, "additionalContext": text}}) + "\n")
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
    # Inspect the launcher, never an argument after --. Plain SSH "run"
    # serves hosts without a worker (e.g. macOS) and dies with the client.
    if "--" in words:
        names = names[:words.index("--")]
    if "build_host.py" in names:
        verb = names.index("build_host.py") + 1
        return verb < len(names) and names[verb] in ("try", "full", "attach")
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
    "or, for an item, `python3 scripts/item.py run ITEM NAME --limit SECONDS -- COMMAND`."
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
    reason = REFUSAL
    others = [words for words in split or [] if not survives(words)]
    if others:
        #  Name what kept it from passing: a filter piped after a wait
        #  was refused with no word that the pipe, not the wait, was it.
        reason += (
            "\nIn this command, %s is neither setup nor a detached run's"
            " start, wait or stop; give the wait as a command of its own, its"
            " exit status unfiltered." % ", ".join(
                "`%s`" % shlex.join(words) for words in others))
    out.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": reason}}) + "\n")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hook", choices=("reopened", "background", "rooted"))
    args = parser.parse_args(argv)
    try:
        given = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        #  A hook that cannot read its input decides nothing.
        return 0
    if not isinstance(given, dict):
        return 0
    return {"reopened": reopened, "background": background,
            "rooted": rooted}[args.hook](given)


if __name__ == "__main__":
    sys.exit(main())
