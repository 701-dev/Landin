#!/usr/bin/env python3
"""Hold the checked-in hooks to the ones every session needs, the user-level
fallback to speaking only where a checkout lacks them, and --check to naming
every second copy with the command that removes it."""
import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_hook
sys.path.insert(0, str(Path(__file__).resolve().parent))
from temporary_git import environment  # noqa: E402

OLDER = ('s="$CLAUDE_PROJECT_DIR/scripts/agent_env.sh"; [ -x "$s" ] && f=$("$s")'
         ' && cat "$f" >> "$CLAUDE_ENV_FILE"; exit 0')


class AgentHook(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="landin-hook-")
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)
        self.settings = self.scratch / "home" / "settings.json"
        self.entry = agent_hook.recipe_hook()
        self.current = agent_hook.recipe_commands(agent_hook.recipe_hooks())
        #  The clone running the tests may have worktrees of its own cut
        #  before the hooks; a test that reads worktrees makes its own.
        self.worktrees = agent_hook.worktrees
        agent_hook.worktrees = lambda root: [root]
        self.addCleanup(setattr, agent_hook, "worktrees", self.worktrees)

    def run_main(self, *arguments):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            status = agent_hook.main([*arguments, "--settings", str(self.settings)])
        return status, said.getvalue()

    def test_the_checked_in_environment_command_replaces_and_is_bounded(self):
        command = self.entry["command"]
        self.assertIn(agent_hook.MARK, command)
        self.assertIn("$CLAUDE_PROJECT_DIR", command)
        self.assertIn('} > "$e"', command)
        self.assertNotIn(">>", command)
        self.assertIn("65536", command)

    def test_the_checked_in_file_gives_every_hook_where_it_is_needed(self):
        hooks = agent_hook.recipe_hooks()
        matchers = [group["matcher"] for group in hooks["SessionStart"]]
        #  The environment for every session; the reopen note only where a
        #  new process continues a conversation, not startup, clear or
        #  compact; the checkout's check where a session begins or comes back.
        self.assertEqual(matchers, ["", "resume|fork", "startup|resume"])
        self.assertIn('"$s" reopened',
                      hooks["SessionStart"][1]["hooks"][0]["command"])
        self.assertIn('"$s" rooted',
                      hooks["SessionStart"][2]["hooks"][0]["command"])
        self.assertIn("rooted", hooks["UserPromptSubmit"][0]["hooks"][0]["command"])
        self.assertEqual([group["matcher"] for group in hooks["PreToolUse"]], ["Bash"])
        for groups in hooks.values():
            for group in groups:
                for hook in group["hooks"]:
                    self.assertIn("$CLAUDE_PROJECT_DIR", hook["command"])
                    self.assertTrue(hook.get("statusMessage"))

    def test_installing_puts_the_fallback_in_place_of_a_copy_and_keeps_the_rest(self):
        self.settings.parent.mkdir(parents=True)
        other = {"type": "command", "command": "echo other"}
        self.settings.write_text(json.dumps({
            "theme": "dark",
            "hooks": {"Stop": [{"matcher": "", "hooks": [other]}],
                      "PreToolUse": [{"matcher": "Bash", "hooks": [
                          {"type": "command", "command": "x scripts/session_hook.py"}]}],
                      "SessionStart": [{"matcher": "", "hooks": [
                          other, {"type": "command", "command": OLDER}]}]}}))
        status, said = self.run_main("--check")
        self.assertEqual(status, 1, said)
        self.assertIn("older    %s" % self.settings, said)
        self.assertIn("`python3 scripts/agent_hook.py --install`", said)
        status, said = self.run_main("--install")
        self.assertEqual(status, 0, said)
        self.assertIn("fallback %s" % self.settings, said)
        value = json.loads(self.settings.read_text())
        self.assertEqual(value["theme"], "dark")
        self.assertEqual(value["hooks"]["Stop"][0]["hooks"], [other])
        self.assertNotIn("PreToolUse", value["hooks"])
        self.assertEqual([hook["command"] for group in value["hooks"]["SessionStart"]
                          for hook in group["hooks"]],
                         ["echo other", agent_hook.FALLBACK["command"]])
        before = self.settings.read_text()
        self.assertEqual(self.run_main("--install")[0], 0)
        self.assertEqual(self.settings.read_text(), before)
        self.assertEqual(self.run_main("--remove")[0], 0)
        value = json.loads(self.settings.read_text())
        self.assertEqual(value["hooks"]["SessionStart"][0]["hooks"], [other])
        self.assertEqual(agent_hook.state(self.settings, self.current), "none")

    def test_no_user_copy_is_no_fault(self):
        status, said = self.run_main("--check")
        self.assertEqual(status, 0, said)
        self.assertIn("none     %s" % self.settings, said)
        self.assertIn("current  %s" % (agent_hook.ROOT / agent_hook.PROJECT), said)

    def fallback(self, project):
        return subprocess.run(["sh", "-c", agent_hook.FALLBACK["command"]],
                              env=dict(os.environ, CLAUDE_PROJECT_DIR=str(project)),
                              text=True, capture_output=True, timeout=60)

    def test_the_fallback_speaks_only_in_a_landin_checkout_without_the_hooks(self):
        done = self.fallback(agent_hook.ROOT)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))
        self.assertEqual(self.fallback(self.scratch).stdout, "")
        old = self.scratch / "old"
        (old / "scripts").mkdir(parents=True)
        for name in ("spec.md", "tour.md", "scripts/item.py"):
            (old / name).write_text("")
        done = self.fallback(old)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("landin: %s has no checked-in session hooks" % old, done.stdout)
        self.assertIn("`git -C %s merge origin/main`" % old, done.stdout)
        self.assertIn('`. "$(./scripts/agent_env.sh)"`', done.stdout)

    def test_checking_names_a_copy_and_an_older_file_in_any_worktree(self):
        clone = self.scratch / "clone"
        other = self.scratch / "elsewhere" / "worktree"
        behind = self.scratch / "elsewhere" / "behind"

        def git(*arguments):
            subprocess.run(["git", *arguments], cwd=clone, check=True,
                           env=environment(), stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)

        (clone / ".claude").mkdir(parents=True)
        (clone / ".claude" / "settings.json").write_text(
            (agent_hook.ROOT / agent_hook.PROJECT).read_text())
        git("init", "-q", "-b", "main")
        git("commit", "-q", "--allow-empty", "-m", "base")
        git("worktree", "add", "-q", "--detach", str(other))
        git("worktree", "add", "-q", "--detach", str(behind))
        stale = other / ".claude" / "settings.local.json"
        stale.parent.mkdir()
        stale.write_text(json.dumps({"hooks": {"SessionStart": [
            {"matcher": "", "hooks": [{"type": "command", "command": OLDER}]}]}}))
        (behind / ".claude").mkdir()
        (behind / ".claude" / "settings.json").write_text(json.dumps({"hooks": {
            "SessionStart": [{"matcher": "", "hooks": [
                {"type": "command", "command": OLDER}]}]}}))
        saved = agent_hook.ROOT
        agent_hook.ROOT = clone
        agent_hook.worktrees = self.worktrees
        try:
            status, said = self.run_main("--check")
        finally:
            agent_hook.ROOT = saved
        self.assertEqual(status, 1, said)
        self.assertIn("older    %s" % stale.resolve(), said)
        self.assertIn("by hand", said)
        self.assertIn("older    %s" % (behind / ".claude" / "settings.json").resolve(),
                      said)
        self.assertIn("1 worktree(s) have no checked-in hooks", said)
        self.assertIn("without  %s" % (other / ".claude" / "settings.json"), said)
        self.assertIn("of the 3 worktree(s)", said)
        self.assertIn("not in other clones", said)

    def test_a_file_that_is_not_settings_is_left_as_it_is(self):
        self.settings.parent.mkdir(parents=True)
        for text in ("{ not json", "[1, 2]"):
            self.settings.write_text(text)
            with self.subTest(text=text), self.assertRaises(SystemExit) as refused:
                self.run_main("--install")
            self.assertIn("left as it is", str(refused.exception))
            self.assertEqual(self.settings.read_text(), text)


if __name__ == "__main__":
    unittest.main()
