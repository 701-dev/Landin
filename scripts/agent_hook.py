#!/usr/bin/env python3
"""Check where a host's Claude Code sessions take the Landin hooks from: the
SessionStart hook that gives a session the pinned environment, the one that
tells a reopened session what it lost, the PreToolUse hook that refuses a
long background command which would not outlive a reopen, and the SessionStart
and UserPromptSubmit hook that says when a session runs in a checkout other
than its item's (scripts/session_hook.py).

    python3 scripts/agent_hook.py --check
    python3 scripts/agent_hook.py --install [--settings FILE]
    python3 scripts/agent_hook.py --remove  [--settings FILE]

The hooks are the repository's own `.claude/settings.json`, which Claude Code
reads from the checkout a session starts in, a worktree or the main checkout,
through `$CLAUDE_PROJECT_DIR`; cloning or cutting a worktree from main is the
whole installation.  A copy elsewhere is a second one: Claude Code runs a
command once however many files name it, but a copy older than the checkout's
runs beside it, and an old one appended the environment on every resume of a
session until no command of the session could start.

`--check` reads the user's `~/.claude/settings.json`, or --settings, and the
`.claude/settings.json` and `.claude/settings.local.json` of every worktree of
this clone.  It names each file holding a Landin hook: the user file's
fallback, a copy beside the checkout's (older, to be removed), and a worktree
whose checked-in hooks are not this checkout's (one cut before them, which
takes them by merging main), each by its path.  It exits 1 when a copy
outside the checked-in files holds a hook, giving the one command that removes
it, or when a worktree has no checked-in hooks, giving the merge that brings
them.

`--install` replaces any Landin hook in the user file with the fallback: one
SessionStart hook that says nothing in a checkout with the checked-in hooks or
outside Landin, and in a Landin checkout without them, one cut before them,
says what the session lacks and how the checkout takes them.  `--remove`
takes every Landin hook out of the user file.  Both leave every other setting
as it is.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROJECT = Path(".claude") / "settings.json"
#  What tells a Landin hook from any other hook.
MARK = "scripts/agent_env.sh"
FALLBACK_MARK = ": landin fallback;"
MARKS = (MARK, "scripts/session_hook.py", FALLBACK_MARK)
USER_SETTINGS = Path.home() / ".claude" / "settings.json"
#  A checkout's own settings files that can hold a hook.
CHECKOUT_SETTINGS = ("settings.json", "settings.local.json")
#  The user-level hook --install writes.  It looks for the checked-in hooks
#  by session_hook.py's name, which every version of them gives.
FALLBACK = {"type": "command", "timeout": 10, "command": (
    FALLBACK_MARK + ' d="$CLAUDE_PROJECT_DIR"; [ -f "$d/spec.md" ] && [ -f'
    ' "$d/tour.md" ] && [ -f "$d/scripts/item.py" ] || exit 0; grep -q'
    ' session_hook.py "$d/.claude/settings.json" 2> /dev/null && exit 0; echo'
    ' "landin: $d has no checked-in session hooks (.claude/settings.json), so'
    ' this session has no pinned environment, no note after a reopen, no check'
    ' of a long background command and none of its checkout. Its branch left'
    ' main before main had them: an item\'s worktree takes them with \\`git -C'
    ' $d merge origin/main\\` and a fresh session; until then run'
    ' \\`. \\"\\$(./scripts/agent_env.sh)\\"\\` in a command that needs the'
    ' pinned tools."; exit 0')}


def recipe_hooks(root=ROOT):
    """The checked-in hooks, by event: a list of matcher groups."""
    path = root / PROJECT
    hooks = read(path).get("hooks")
    if not isinstance(hooks, dict) or "SessionStart" not in hooks:
        raise SystemExit("%s gives no SessionStart hook" % path)
    return hooks


def recipe_hook(root=ROOT):
    """The environment's hook entry: its command and timeout."""
    return recipe_hooks(root)["SessionStart"][0]["hooks"][0]


def recipe_commands(hooks):
    """Every command of HOOKS, by event and matcher."""
    return {event: sorted((group.get("matcher", ""), hook["command"])
                          for group in groups for hook in group["hooks"])
            for event, groups in hooks.items()}


def is_landin(hook):
    return isinstance(hook, dict) and any(
        mark in str(hook.get("command", "")) for mark in MARKS)


def read(settings):
    try:
        text = settings.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    try:
        value = json.loads(text) if text.strip() else {}
    except ValueError as error:
        raise SystemExit("%s is not JSON (%s); it is left as it is" % (settings, error))
    if not isinstance(value, dict):
        raise SystemExit("%s is not a JSON object; it is left as it is" % settings)
    return value


def landin_commands(value):
    """Every Landin hook command in a settings value, by event and matcher."""
    found = {}
    hooks = value.get("hooks", {})
    for event, groups in hooks.items() if isinstance(hooks, dict) else ():
        for group in groups if isinstance(groups, list) else []:
            for hook in group.get("hooks", []) if isinstance(group, dict) else []:
                if is_landin(hook):
                    found.setdefault(event, []).append(
                        (group.get("matcher", ""), hook["command"]))
    return {event: sorted(commands) for event, commands in found.items()}


def state(settings, current):
    """none, fallback, current or older: what SETTINGS holds of the hooks
    CURRENT gives by event, as recipe_commands writes them."""
    commands = landin_commands(read(settings))
    if not commands:
        return "none"
    if commands == {"SessionStart": [("", FALLBACK["command"])]}:
        return "fallback"
    return "current" if commands == current else "older"


def worktrees(root):
    """Every worktree of ROOT's clone that exists, ROOT alone outside Git."""
    listing = subprocess.run(["git", "worktree", "list", "--porcelain"],
                             cwd=root, text=True, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL)
    if listing.returncode != 0:
        return [root]
    found = [Path(line.split(" ", 1)[1]) for line in listing.stdout.splitlines()
             if line.startswith("worktree ")]
    return [path for path in found if path.is_dir()] or [root]


def write(settings, groups):
    """Replace the Landin hooks of SETTINGS by GROUPS, by event."""
    value = read(settings)
    hooks = value.setdefault("hooks", {})
    for event in sorted(set(landin_commands(value)) | set(groups)):
        kept = []
        for group in hooks.get(event, []):
            others = [hook for hook in group.get("hooks", []) if not is_landin(hook)]
            if others:
                kept.append(dict(group, hooks=others))
        kept += groups.get(event, [])
        if kept:
            hooks[event] = kept
        else:
            hooks.pop(event, None)
    if not hooks:
        value.pop("hooks")
    settings.parent.mkdir(parents=True, exist_ok=True)
    temporary = settings.with_name(settings.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    if settings.exists():
        os.chmod(temporary, settings.stat().st_mode & 0o777)
    temporary.replace(settings)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--check", action="store_true")
    which.add_argument("--install", action="store_true")
    which.add_argument("--remove", action="store_true")
    parser.add_argument("--settings", type=Path, default=USER_SETTINGS,
                        help="the user settings file to check, install into or"
                             " remove from (default ~/.claude/settings.json)")
    args = parser.parse_args(argv)
    current = recipe_commands(recipe_hooks())
    if args.install or args.remove:
        write(args.settings, {"SessionStart": [{"matcher": "", "hooks": [
            dict(FALLBACK)]}]} if args.install else {})
        print("%s: %s" % ("installed the fallback" if args.install
                          else "removed the Landin hooks", args.settings))
        print("it takes effect in sessions started from now on")
    checkouts = worktrees(ROOT)
    print("current  %s" % (ROOT / PROJECT))
    user = state(args.settings, current)
    print("%-8s %s" % (user, args.settings))
    copies, without = [], []
    for checkout in checkouts:
        for name in CHECKOUT_SETTINGS:
            place = checkout / ".claude" / name
            if checkout.resolve() == ROOT.resolve() and name == "settings.json":
                continue
            said = state(place, current)
            if said == "none":
                if name == "settings.json":
                    without.append(checkout)
                    print("without  %s" % place)
                continue
            if name == "settings.local.json":
                copies.append(place)
            if said != "current" or name == "settings.local.json":
                print("%-8s %s" % (said, place))
    print("looked in %s and the .claude/%s of the %d worktree(s) `git worktree"
          " list` names; not in other clones" % (
              args.settings, " and .claude/".join(CHECKOUT_SETTINGS),
              len(checkouts)))
    status = 0
    if without:
        print("%d worktree(s) have no checked-in hooks, so a session there has"
              " none of them: a branch that left main before them takes them"
              " with `git -C WORKTREE merge origin/main`; the fallback names the"
              " checkout to a session started there" % len(without))
        status = 1
    if user in ("current", "older"):
        print("%s holds a copy of the hooks beside the checked-in ones: a"
              " command that differs from a checkout's runs twice there, and"
              " a checkout without its own runs this one. Replace it with the"
              " fallback: `python3 scripts/agent_hook.py --install`" % args.settings)
        status = 1
    if copies:
        print("remove the Landin hooks from %s by hand: the checked-in"
              " .claude/settings.json serves the checkout" % ", ".join(map(str, copies)))
        status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
