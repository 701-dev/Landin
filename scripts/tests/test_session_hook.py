#!/usr/bin/env python3
"""Hold the reopen and background hooks to what a reopened session needs:
the note only where work can have been lost, the runs that outlived it, and
a refusal of a long background command that would not."""
import datetime
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_hook  # noqa: E402
import run_logged  # noqa: E402
import session_hook  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from temporary_git import environment  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/run_logged.py"
SESSION = "fac7a629-c25e-4c85-beb2-efe7f1161dc2"
#  The input Claude Code 2.1.331 gave a SessionStart hook on a resume and a
#  PreToolUse hook on a background Bash call, as captured from it.
RESUMED = {"session_id": SESSION, "transcript_path": "/x/%s.jsonl" % SESSION,
           "cwd": "/home/dev/notes/exp1",
           "hook_event_name": "SessionStart", "source": "resume",
           "seconds_since_last_response": 146, "context_tokens": 29752,
           "prompt_cache_likely_expired": False, "estimated_cache_write_usd": 0.006}
BACKGROUND = ('{"session_id":"%s","transcript_path":"/x","cwd":"/x",'
              '"prompt_id":"c885c692","permission_mode":"bypassPermissions",'
              '"effort":{"level":"medium"},"hook_event_name":"PreToolUse",'
              '"tool_name":"Bash","tool_input":{"command":"sleep 600",'
              '"description":"Background sleep","run_in_background":true},'
              '"tool_use_id":"toolu_0126S7FrY9R67feyV8VPepAz"}' % SESSION)


def recipe_command(event, matcher):
    for group in agent_hook.recipe_hooks()[event]:
        if group["matcher"] == matcher:
            return group["hooks"][0]["command"]
    raise AssertionError(".claude/settings.json gives no %s hook for %r" % (event, matcher))


class Hooks(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="landin-session-hook-")
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)
        self.index = self.scratch / "index"
        patch = mock.patch.dict(os.environ, {"LANDIN_RUNS_DIR": str(self.index),
                                             "LANDIN_RUN_SCOPE": "no",
                                             "LANDIN_HEAVY_JOBS": "0"})
        patch.start()
        self.addCleanup(patch.stop)

    def run_dir(self, name, result=None, running_pid=None):
        output = self.scratch / name
        output.mkdir()
        if result is not None:
            (output / "result.json").write_text(json.dumps(result))
        if running_pid is not None:
            (output / "running.json").write_text(json.dumps({"pid": running_pid}))
        return output

    def record(self, output, cwd, session="", age=datetime.timedelta()):
        self.index.mkdir(exist_ok=True)
        when = datetime.datetime.now(datetime.timezone.utc) - age
        (self.index / (output.name + ".json")).write_text(json.dumps(
            {"output": str(output), "cwd": str(cwd), "command": ["make", output.name],
             "session": session, "started_at": when.isoformat()}))

    def reopened(self, given):
        said = io.StringIO()
        self.assertEqual(session_hook.reopened(given, said), 0)
        return said.getvalue()

    def background(self, command, **tool_input):
        said = io.StringIO()
        given = {"tool_name": "Bash", "tool_input": dict(
            command=command, run_in_background=True, **tool_input)}
        self.assertEqual(session_hook.background(given, said), 0)
        return json.loads(said.getvalue()) if said.getvalue() else None

    def test_only_a_new_process_is_told_its_work_is_gone(self):
        for source in ("startup", "clear", "compact", None):
            with self.subTest(source=source):
                self.assertEqual(self.reopened(dict(RESUMED, source=source)), "")
        for source in ("resume", "fork"):
            with self.subTest(source=source):
                said = self.reopened(dict(RESUMED, source=source, cwd=str(self.scratch)))
                self.assertIn("Agent-tool subagents", said)
                self.assertIn("run_in_background", said)
                self.assertIn("resumed with SendMessage", said)
                self.assertIn("--detach --limit", said)
                self.assertIn("No detached run_logged.py run", said)

    def test_the_sessions_runs_and_the_checkouts_are_listed_with_their_state(self):
        here = self.scratch / "checkout"
        elsewhere = self.scratch / "other"
        here.mkdir()
        elsewhere.mkdir()
        mine = self.run_dir("mine", result={"exit_status": 0})
        limited = self.run_dir("limited", result={"exit_status": 143,
                                                  "limit_reached": True})
        going = self.run_dir("going", running_pid=os.getpid())
        lost = self.run_dir("lost", running_pid=2 ** 22 + 12345)
        old = self.run_dir("old", result={"exit_status": 1})
        theirs = self.run_dir("theirs", running_pid=os.getpid())
        self.record(mine, elsewhere, session=SESSION, age=datetime.timedelta(days=5))
        self.record(limited, here)
        self.record(going, here)
        self.record(lost, here / "sub")
        self.record(old, here, age=datetime.timedelta(days=3))
        self.record(theirs, elsewhere, session="another")
        said = self.reopened(dict(RESUMED, cwd=str(here)))
        self.assertIn("%s: finished, exit 0" % mine, said)
        self.assertIn("%s: finished, exit 143, stopped at its --limit" % limited, said)
        self.assertIn("%s: still running" % going, said)
        self.assertIn("%s: lost: its wrapper ended without a result" % lost, said)
        self.assertIn("[make going]", said)
        self.assertNotIn(str(old), said)
        self.assertNotIn(str(theirs), said)
        #  This session's own come first, whatever their age.
        self.assertLess(said.index(str(mine)), said.index(str(going)))

    def test_a_detached_run_is_indexed_with_its_session_and_gone_ones_dropped(self):
        gone = self.scratch / "gone"
        self.record(gone, self.scratch)
        output = self.scratch / "run"
        launched = subprocess.run(
            [sys.executable, str(SCRIPT), "--output", str(output), "--detach",
             "--limit", "60", "--light", "--", sys.executable, "-c", "pass"],
            cwd=self.scratch, capture_output=True, text=True, timeout=120,
            env=dict(os.environ, CLAUDE_CODE_SESSION_ID=SESSION))
        self.assertEqual(launched.returncode, 0, launched.stderr)
        waited = subprocess.run([sys.executable, str(SCRIPT), "--wait", str(output),
                                 "--timeout", "100"], capture_output=True, timeout=120)
        self.assertEqual(waited.returncode, 0, waited.stdout)
        records = run_logged.index_records(self.index)
        self.assertEqual([record["output"] for record in records], [str(output)])
        self.assertEqual(records[0]["session"], SESSION)
        self.assertEqual(records[0]["cwd"], str(self.scratch))
        said = self.reopened(dict(RESUMED, cwd="/"))
        self.assertIn("%s: finished, exit 0" % output, said)

    def test_a_long_background_command_is_refused_with_the_detached_form(self):
        for command, timeout in (
                ("sleep 900", None),
                ("python3 scripts/build_host.py run mac --sync -- python3 scripts/item.py status", None),
                ("./scripts/dev-test.sh --suite=parser", 1800000),
                ("python3 scripts/run_logged.py --output /tmp/x -- make", None),
                ("python3 scripts/gate_watch.py --all", None),
                ("make; python3 scripts/run_logged.py --wait /tmp/x", None),
                ("python3 scripts/run_logged.py --output /tmp/x -- sh -c '--detach'",
                 None),
                ("echo 'unbalanced", None)):
            with self.subTest(command=command):
                extra = {} if timeout is None else {"timeout": timeout}
                said = self.background(command, **extra)
                output = said["hookSpecificOutput"]
                self.assertEqual(output["permissionDecision"], "deny")
                reason = output["permissionDecisionReason"]
                self.assertIn("--detach --limit SECONDS", reason)
                self.assertIn("--wait DIR", reason)
                self.assertIn("600000", reason)

    def test_a_refusal_names_the_part_that_kept_the_command_from_passing(self):
        said = self.background(
            "cd /tmp && python3 scripts/run_logged.py --wait /tmp/x | tail -5")
        reason = said["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("`tail -5` is neither setup nor a detached run's", reason)
        self.assertNotIn("`cd /tmp`", reason)

    def test_short_or_surviving_background_commands_and_foreground_ones_pass(self):
        for command, extra in (
                ("sleep 30", {"timeout": 600000}),
                ("python3 scripts/build_host.py try -- make", {}),
                ("python3 scripts/build_host.py full --wait 0 -- make", {}),
                ("python3 scripts/build_host.py attach id", {}),
                ("python3 scripts/run_logged.py --output /tmp/x --detach --limit 7200"
                 " -- python3 scripts/build_host.py run mac -- make", {}),
                ("./scripts/dev-build.sh", {"timeout": 120000}),
                ('. "$(./scripts/agent_env.sh)" && python3 scripts/run_logged.py'
                 " --output /tmp/x --detach --limit 7200 -- ./scripts/dev-test.sh"
                 " > /dev/null 2>&1", {}),
                ("python3 scripts/run_logged.py --wait /tmp/x --timeout 7000",
                 {"timeout": 7200000}),
                ("cd /x && nix develop -c python3 scripts/run_logged.py --stop /tmp/x", {}),
                ("python3 scripts/item.py run ITEM suite -- ./scripts/dev-test.sh", {}),
                ("python3 scripts/item.py gate ITEM --watch", {})):
            with self.subTest(command=command):
                self.assertIsNone(self.background(command, **extra))
        said = io.StringIO()
        session_hook.background({"tool_name": "Bash", "tool_input": {
            "command": "sleep 900"}}, said)
        session_hook.background({"tool_name": "Monitor", "tool_input": {
            "command": "sleep 900", "run_in_background": True}}, said)
        self.assertEqual(said.getvalue(), "")

    def shell(self, command, given):
        """Run a recipe command as Claude Code does, on a PATH without nix,
        so the hook finds the python3 already on it."""
        tools = self.scratch / "bin"
        tools.mkdir(exist_ok=True)
        for tool in ("sh", "bash", "cat", "dirname", "git"):
            if not (tools / tool).exists():
                os.symlink(shutil.which(tool), tools / tool)
        if not (tools / "python3").exists():
            os.symlink(sys.executable, tools / "python3")
        environment = dict(os.environ, PATH=str(tools), CLAUDE_PROJECT_DIR=str(ROOT))
        return subprocess.run(["sh", "-c", command], input=given, text=True,
                              capture_output=True, env=environment, timeout=120)

    def test_the_recipes_commands_run_the_hooks_on_claude_codes_input(self):
        background = recipe_command("PreToolUse", "Bash")
        done = self.shell(background, BACKGROUND)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["hookSpecificOutput"]
                         ["permissionDecision"], "deny")
        foreground = BACKGROUND.replace(',"run_in_background":true', "")
        done = self.shell(background, foreground)
        self.assertEqual((done.returncode, done.stdout), (0, ""), done.stderr)
        reopen = recipe_command("SessionStart", "resume|fork")
        done = self.shell(reopen, json.dumps(dict(RESUMED, cwd=str(self.scratch))))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("landin: this session was reopened (source resume)", done.stdout)

    def test_the_recipes_commands_do_nothing_outside_landin(self):
        for command in (recipe_command("PreToolUse", "Bash"),
                        recipe_command("SessionStart", "resume|fork")):
            with self.subTest(command=command[:40]):
                environment = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.scratch))
                done = subprocess.run(["sh", "-c", command], input=BACKGROUND,
                                      text=True, capture_output=True,
                                      env=environment, timeout=60)
                self.assertEqual((done.returncode, done.stdout), (0, ""), done.stderr)


class Rooted(unittest.TestCase):
    """A clone with a main checkout and one item's worktree, as `item.py
    start` leaves them."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="landin-rooted-")
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name).resolve()
        self.main = self.scratch / "Landin"
        self.worktree = self.scratch / "Landin-r9-10"
        self.main.mkdir()
        (self.main / ".claude").mkdir()
        (self.main / ".claude" / "settings.json").write_text("{}\n")
        self.git(self.main, "init", "-q", "-b", "main")
        self.git(self.main, "add", ".")
        self.git(self.main, "commit", "-q", "-m", "base")
        self.git(self.main, "worktree", "add", "-q", "-b", "r9-10", str(self.worktree))
        state = self.main / ".git" / "landin-items" / "wk-10"
        state.mkdir(parents=True)
        (state / "state.json").write_text(json.dumps({
            "item": "wk-10", "branch": "r9-10", "worktree": str(self.worktree),
            "phase": "started", "runs": []}))
        self.brief = ("You carry out roadmap item wk-10.\n- State on disk: %s." % state)

    def git(self, cwd, *arguments):
        subprocess.run(["git", *arguments], cwd=cwd, check=True, env=environment(),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def rooted(self, **given):
        said = io.StringIO()
        self.assertEqual(session_hook.rooted(given, said), 0)
        if not said.getvalue():
            return ""
        value = json.loads(said.getvalue())
        self.assertEqual(value["systemMessage"],
                         value["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(value["hookSpecificOutput"]["hookEventName"],
                         given["hook_event_name"])
        return value["systemMessage"]

    def start(self, cwd, source="startup"):
        return self.rooted(hook_event_name="SessionStart", source=source, cwd=str(cwd))

    def prompt(self, cwd, prompt, transcript="/nonexistent"):
        return self.rooted(hook_event_name="UserPromptSubmit", cwd=str(cwd),
                           prompt=prompt, transcript_path=str(transcript))

    def test_a_correct_session_and_one_in_the_main_checkout_hear_nothing(self):
        for source in ("startup", "resume"):
            self.assertEqual(self.start(self.worktree, source), "")
            self.assertEqual(self.start(self.main, source), "")
            self.assertEqual(self.start(self.worktree / "sub", source), "")
        self.assertEqual(self.prompt(self.worktree, self.brief), "")
        #  The manager's own first prompt names no item's brief.
        self.assertEqual(self.prompt(self.main, "You are the roadmap manager."), "")

    def test_another_branch_in_an_items_worktree_is_named(self):
        self.git(self.worktree, "switch", "-q", "-c", "elsewhere")
        said = self.start(self.worktree)
        self.assertIn("item wk-10's, which `item.py start` put on branch r9-10", said)
        self.assertIn("it has elsewhere checked out", said)
        self.assertIn("`git -C %s switch r9-10`" % self.worktree, said)
        self.assertIn("`python3 scripts/item.py resume wk-10`", said)
        self.assertEqual(self.start(self.worktree, "compact"), "")
        self.assertEqual(self.start(self.worktree, "clear"), "")

    def test_hooks_main_changed_after_the_branch_left_it_are_named(self):
        (self.main / ".claude" / "settings.json").write_text('{"hooks": {}}\n')
        self.git(self.main, "commit", "-q", "-am", "hooks")
        said = self.start(self.worktree)
        self.assertIn("main changed this session's hooks (.claude/settings.json)", said)
        self.assertIn("`git -C %s merge main`" % self.worktree, said)
        #  A branch that changes the hooks itself runs its own on purpose.
        (self.worktree / ".claude" / "settings.json").write_text('{"x": 1}\n')
        self.git(self.worktree, "commit", "-q", "-am", "own hooks")
        self.assertEqual(self.start(self.worktree), "")
        self.git(self.worktree, "reset", "-q", "--hard", "HEAD~1")
        self.git(self.worktree, "merge", "-q", "main")
        self.assertEqual(self.start(self.worktree), "")

    def test_a_brief_arriving_in_another_checkout_is_named_with_the_way_out(self):
        said = self.prompt(self.main, self.brief)
        self.assertIn("runs in the clone's main checkout, %s" % self.main, said)
        self.assertIn("item wk-10's brief, whose worktree is %s on branch r9-10"
                      % self.worktree, said)
        self.assertIn("env -u PASEO_AGENT_CWD -u PASEO_WORKSPACE_ID -u PASEO_AGENT_ID paseo run --cwd %s"
                      % self.worktree, said)
        self.assertIn("`cd %s && ...`" % self.worktree, said)
        other = self.scratch / "Landin-other"
        self.git(self.main, "worktree", "add", "-q", "--detach", str(other))
        self.assertIn("a checkout that is not the item's", self.prompt(other, self.brief))

    def test_only_the_first_prompt_naming_one_running_item_is_checked(self):
        transcript = self.scratch / "transcript.jsonl"
        transcript.write_text('{"type":"user","message":{"content":"hi"}}\n')
        self.assertEqual(self.prompt(self.main, self.brief, transcript), "")
        transcript.write_text('{"type":"system"}\n')
        self.assertNotEqual(self.prompt(self.main, self.brief, transcript), "")
        #  A report naming two items' state, or an item no state is kept for.
        self.assertEqual(self.prompt(
            self.main, self.brief + " beside landin-items/wk-20/brief.md"), "")
        self.assertEqual(self.prompt(self.main, "landin-items/wk-30/brief.md"), "")
        state = self.main / ".git" / "landin-items" / "wk-10" / "state.json"
        value = json.loads(state.read_text())
        state.write_text(json.dumps(dict(value, phase="finished")))
        self.assertEqual(self.prompt(self.main, self.brief), "")

    def test_the_checked_in_commands_run_the_hook_on_claude_codes_input(self):
        tools = self.scratch / "bin"
        tools.mkdir()
        for tool in ("sh", "bash", "cat", "dirname", "git"):
            os.symlink(shutil.which(tool), tools / tool)
        os.symlink(sys.executable, tools / "python3")
        environment_ = dict(environment(), PATH=str(tools), CLAUDE_PROJECT_DIR=str(ROOT))
        prompt = recipe_command("UserPromptSubmit", "")
        given = {"session_id": SESSION, "transcript_path": "/nonexistent",
                 "cwd": str(self.main), "hook_event_name": "UserPromptSubmit",
                 "prompt": self.brief}
        done = subprocess.run(["sh", "-c", prompt], input=json.dumps(given), text=True,
                              capture_output=True, env=environment_, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("item wk-10's brief", json.loads(done.stdout)["systemMessage"])
        given["prompt"] = "no brief here"
        done = subprocess.run(["sh", "-c", prompt], input=json.dumps(given), text=True,
                              capture_output=True, env=environment_, timeout=120)
        self.assertEqual((done.returncode, done.stdout), (0, ""), done.stderr)
        self.git(self.worktree, "switch", "-q", "-c", "elsewhere")
        start = recipe_command("SessionStart", "startup|resume")
        done = subprocess.run(["sh", "-c", start], input=json.dumps(
            {"hook_event_name": "SessionStart", "source": "startup",
             "cwd": str(self.worktree)}), text=True, capture_output=True,
            env=environment_, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("it has elsewhere checked out", done.stdout)


if __name__ == "__main__":
    unittest.main()
