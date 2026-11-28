#!/usr/bin/env python3
"""Install or check the Claude Code hooks a Landin session runs: the
SessionStart hook that gives it the pinned environment, the one that tells a
reopened session what it lost, and the PreToolUse hook that refuses a long
background command which would not outlive a reopen (scripts/session_hook.py).

    python3 scripts/agent_hook.py --check
    python3 scripts/agent_hook.py --install [--settings FILE]

The hooks' commands are the ones docs/process.md gives under "Local agent
feedback", and this reads them from there, so there is one text.  A copy pasted
into a checkout's `.claude/settings.local.json` stays as it was pasted: an
older one appended the environment on every resume of a session until no
command of the session could start.

`--install` writes the commands into the user's `~/.claude/settings.json`, or
--settings, replacing the Landin hooks already there and leaving every other
setting as it is.  One copy there serves every checkout and worktree, and
does nothing in a project without the scripts it names.  `--check` reads
that file and the `.claude/settings.json` and `.claude/settings.local.json`
of every worktree of this clone, says of the first and of each file holding
a Landin hook whether it holds the current commands, older ones or none,
names where it looked and where it did not, and exits 1 when any copy is
older or no copy is installed.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "docs" / "process.md"
#  What tells a Landin hook from any other hook.
MARK = "scripts/agent_env.sh"
MARKS = (MARK, "scripts/session_hook.py")
USER_SETTINGS = Path.home() / ".claude" / "settings.json"
#  A checkout's own settings files that can hold a hook.
CHECKOUT_SETTINGS = ("settings.json", "settings.local.json")


def recipe_hooks(recipe=RECIPE):
    """The hooks docs/process.md gives, by event: a list of matcher groups."""
    for block in re.findall(r"```json\n(.*?)```", recipe.read_text(encoding="utf-8"), re.S):
        if '"SessionStart"' in block:
            return json.loads(block)["hooks"]
    raise SystemExit("%s gives no SessionStart hook" % recipe)


def recipe_hook(recipe=RECIPE):
    """The environment's hook entry: its command and timeout."""
    return recipe_hooks(recipe)["SessionStart"][0]["hooks"][0]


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


def landin_commands(value, events):
    """Every Landin hook command in a settings value, by event and matcher."""
    found = {}
    for event in events:
        groups = value.get("hooks", {}).get(event, [])
        for group in groups if isinstance(groups, list) else []:
            for hook in group.get("hooks", []) if isinstance(group, dict) else []:
                if is_landin(hook):
                    found.setdefault(event, []).append(
                        (group.get("matcher", ""), hook["command"]))
    return {event: sorted(commands) for event, commands in found.items()}


def state(settings, current):
    """none, current or older: whether SETTINGS holds the hooks CURRENT
    gives by event, as recipe_commands writes them."""
    commands = landin_commands(read(settings), current)
    if not commands:
        return "none"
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


#  What the harness shows while each of the recipe's hooks runs.
STATUS = {"agent_env.sh\"; e=": "Loading the flake's development environment",
          "reopened": "Listing the runs that outlived the session",
          "background": "Checking that a background command outlives a reopen"}


def install(settings, hooks):
    value = read(settings)
    for event, recipe in hooks.items():
        groups = value.setdefault("hooks", {}).setdefault(event, [])
        kept = []
        for group in groups:
            others = [hook for hook in group.get("hooks", []) if not is_landin(hook)]
            if others:
                kept.append(dict(group, hooks=others))
        for group in recipe:
            entries = []
            for hook in group["hooks"]:
                said = [text for key, text in STATUS.items() if key in hook["command"]]
                entries.append(dict(hook, statusMessage=said[0]) if said else dict(hook))
            kept.append(dict(group, hooks=entries))
        value["hooks"][event] = kept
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
    parser.add_argument("--settings", type=Path, default=USER_SETTINGS,
                        help="the settings file to install into or check (default"
                             " ~/.claude/settings.json)")
    args = parser.parse_args(argv)
    hooks = recipe_hooks()
    current = recipe_commands(hooks)
    if args.install:
        install(args.settings, hooks)
        print("installed: %s" % args.settings)
        print("it takes effect in sessions started from now on")
    checkouts = worktrees(ROOT)
    places = [args.settings] + [checkout / ".claude" / name
                                for checkout in checkouts
                                for name in CHECKOUT_SETTINGS]
    states = [(place, state(place, current)) for place in places]
    for n, (place, said) in enumerate(states):
        if n == 0 or said != "none":
            print("%-8s %s" % (said, place))
    print("looked in %s and the .claude/%s of the %d worktree(s) `git worktree"
          " list` names; not in other clones" % (
              args.settings, " and .claude/".join(CHECKOUT_SETTINGS),
              len(checkouts)))
    if any(said == "older" for _, said in states):
        print("an older copy can lack a hook or append the environment on every"
              " resume of a session; replace it with `python3 scripts/agent_hook.py"
              " --install`, and remove the copy from a checkout's own file")
        return 1
    if all(said == "none" for _, said in states):
        print("no hook is installed: `python3 scripts/agent_hook.py --install`")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
