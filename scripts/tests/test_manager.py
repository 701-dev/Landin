"""Manager and item commands in disposable clones with a local bare origin."""
import json
import os
import shlex
import tomllib
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_item import Clone, FIRST, git, item
from temporary_git import environment
import manager


def row(agent, generation="2", role="manager"):
    return dict(id=agent, status="idle", labels={"landin-role": role,
                                               "landin-manager-generation": generation})


class Manager(Clone):
    def setUp(self):
        super().setUp()
        self.home = self.clone / ".git/manager"
        self.items = self.clone / ".git/landin-items"
        (self.clone / "process.toml").write_text('[project]\nremote = "origin"\n')
        self.register = self.clone / manager.lib.REGISTER_PAGE
        self.register.parent.mkdir()
        self.register.write_text("unrelated rows\n## Questions for the maintainer\nwhich choice?\n")
        self.config = self.clone / "process.local.toml"
        self.config.write_text("""[build]
ssh = "builder"
[manager]
agents = "cat agents.json"
archive = "echo {id} {force} >> archived && test ! -f fail"
launch = "cp {prompt} prompt-{generation} && test ! -f fail"
""")
        self.rows = [row("old", "1"), row("new"), row("other"), row("coder", role="coder"),
                     dict(id="unrelated"), dict(row("gone"), archivedAt="yesterday")]
        (self.clone / "agents.json").write_text(json.dumps(self.rows))
        self.form = "\n".join(manager.HANDOFF_PARTS)
        (self.clone / "form").write_text(self.form)
        self.pending = self.home / "pending.json"
        self.fail_file = self.clone / "fail"

    def command(self, *args, agent="old"):
        env = environment(PASEO_AGENT_ID=agent)
        if agent is None:
            del env["PASEO_AGENT_ID"]
        return subprocess.Popen([sys.executable, manager.__file__, *args], cwd=self.clone,
                                env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def call(self, *args, agent="old", ok=True):
        process = self.command(*args, agent=agent)
        out, _ = process.communicate(timeout=90)
        self.assertEqual(process.returncode == 0, ok, out)
        return out

    def refs(self):
        return git(self.origin, "for-each-ref", "refs/process")

    def test_items_questions_reports_wait_and_private_default(self):
        self.call("begin")
        self.assertFalse(self.refs())
        self.assertEqual(self.item("start", FIRST)[0], 0)
        tree = Path(item.load(FIRST)["worktree"])
        questions = tree / manager.lib.QUESTION_DIR
        questions.mkdir(parents=True)
        (questions / "Q-0.md").write_text("# A choice\n\nWhich?\n")
        self.assertIn("state.json", self.call("wait", "--timeout", "1"))
        self.assertIn(FIRST + "'s branch", self.call("brief"))
        report = self.top / "report"
        report.write_text(self.item("report", FIRST)[1])
        save = ("report", FIRST, "--save", str(report))
        self.assertIn("TODO", self.item(*save)[1])
        target = self.items / FIRST / "report.md"
        self.assertFalse(target.exists())
        report.write_text("Finished\n")
        self.assertEqual(self.item(*save)[0], 0)
        self.assertEqual(target.read_text(), report.read_text())
        self.assertIn("report.md", self.call("wait", "--timeout", "1"))
        self.assertIn(str(target), self.call("brief"))
        self.call("read", FIRST)
        self.assertNotIn(str(target), self.call("brief"))
        self.call("event", "private")
        self.call("read", "missing", ok=False)
        self.assertFalse(self.refs())
        self.assertFalse((self.clone / ".git/items").exists())

    def test_example_launch_passes_the_path_as_one_instruction(self):
        example = Path(manager.__file__).parents[1] / "process.local.toml.example"
        line = next(line for line in example.read_text().splitlines() if line.startswith("# launch = "))
        launch = tomllib.loads(line[2:])["launch"]
        path = "/a directory/manager's brief"
        argv = shlex.split(launch.format(cwd=".", generation=2, prompt=shlex.quote(path)))
        self.assertEqual(argv[-1], "Read and follow the manager brief in " + path)

    def test_failed_listing_blocks_claim_until_cleanup(self):
        self.call("begin")
        self.call("handoff", "form", "--launch")
        token = json.loads(self.pending.read_text())["token"]
        agents = self.clone / "agents.json"
        agents.write_text("invalid")
        self.assertIn("cannot list agents", self.call("handoff", "--cancel", ok=False))
        agents.write_text(json.dumps(self.rows))
        self.call("started", "--token", token, agent="new", ok=False)
        self.call("handoff", "--cancel")
        self.assertFalse(self.pending.exists())

    def test_questions_heading(self):
        brief = self.call("begin")
        self.assertIn("which choice?", brief)
        self.assertNotIn("unrelated rows", brief)
        self.register.write_text("## Questions for the maintainer (old)\n")
        self.assertIn("lacks the heading", self.call("brief", ok=False))

    def test_background_agents(self):
        session = manager.Manager(self.clone)
        session.settings = manager.DEFAULTS
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(
                stdout=json.dumps([dict(row("background"), waitingOn=1), self.rows[-1]]))) as run:
            self.assertEqual([a["id"] for a in manager.live_agents(session)], ["background"])
            self.assertIn("--background", run.call_args.args[0].split())

    def test_config_and_explicit_publication(self):
        config = self.config.read_text()
        self.config.write_text(config + "events = 2\n")
        self.assertIn("archive, agents, publish", self.call("begin", ok=False))
        self.config.write_text(config + 'publish = "true"\n')
        self.call("begin")
        self.assertFalse(self.refs())
        self.config.write_text(config + "publish = true\n")
        self.call("event", "shared")
        self.assertIn("refs/process/manager", self.refs())
        before = self.refs()
        self.call("read", "missing", ok=False)
        self.assertEqual(before, self.refs())

    def test_adoption(self):
        args = ("begin", "--generation", "2", "--ledger", "ledger", "--handoff", "form")
        ledger = self.clone / "ledger"
        ledger.write_text("entry\n" * 151)
        self.call(*args, ok=False)
        self.assertFalse(self.home.exists())
        ledger.write_text("entry\n" * 150)
        brief = self.call(*args)
        self.assertIn("generation 2", brief)
        self.assertIn("manager.py started", brief)
        self.assertIn(self.form, self.call("brief"))
        self.assertEqual((self.home / "ledger.md").read_text(), ledger.read_text())
        self.call("started", agent="", ok=False)
        self.call("started", agent="old", ok=False)
        self.call("started", agent="new")
        self.assertFalse(self.pending.exists())

    def test_owner_recovery_and_first_generation(self):
        self.assertNotIn("manager.py started", self.call("begin"))
        self.call("handoff", "form", "--launch")
        cancel = ("handoff", "--cancel", "--owner", "lost manager")
        self.call(*cancel, ok=False)
        self.call("handoff", "--retry", "--owner", "retry", agent=None, ok=False)
        self.call("handoff", "--cancel", agent=None, ok=False)
        self.call(*cancel, agent=None)
        self.call("end", agent=None, ok=False)
        self.call("end", "--owner", "rollback", agent="", ok=False)
        self.call("end", "--owner", "rollback", agent=None)
        ledger = next(self.home.parent.glob("manager-ended-*/ledger.md")).read_text()
        self.assertIn("Z owner handoff --cancel: lost manager", ledger)
        self.assertIn("Z owner end: rollback", ledger)

    def test_cancelled_successor_cannot_claim_relaunch(self):
        self.call("begin")
        launch = ("handoff", "form", "--launch")
        self.call(*launch)
        self.rows[1]["status"] = "running"
        (self.clone / "agents.json").write_text(json.dumps(self.rows))
        first = json.loads(self.pending.read_text())["token"]
        self.assertIn("started --token " + first, (self.clone / "prompt-2").read_text())
        self.call("handoff", "--cancel")
        self.assertEqual((self.clone / "archived").read_text().splitlines(),
                         ["new --force", "other --force"])
        self.call(*launch)
        self.rows[1]["status"] = "idle"
        (self.clone / "agents.json").write_text(json.dumps(self.rows))
        second = json.loads(self.pending.read_text())["token"]
        self.assertNotEqual(first, second)
        self.call("started", agent="other", ok=False)
        self.call("started", "--token", first, agent="other", ok=False)
        self.call("started", "--token", second, agent="new")
        self.assertNotIn("manager.py started", self.call("brief"))

    def test_no_handoff_if_ledger_or_brief_fails(self):
        self.call("begin")
        launch = ("handoff", "form", "--launch")
        ledger = self.home / "ledger.md"
        ledger.write_text("entry\n" * 151)
        self.assertIn("ledger over", self.call(*launch, ok=False))
        ledger.write_text("short")
        self.assertEqual(self.item("start", FIRST)[0], 0)
        (self.items / FIRST / "state.json").write_text("broken")
        self.call(*launch, ok=False)
        self.assertFalse(self.pending.exists())
        self.assertFalse((self.home / "handoffs/1.md").exists())
        self.assertFalse((self.clone / "prompt-2").exists())

    def test_validation_failure_retry_and_cancel(self):
        self.call("begin")
        launch = ("handoff", "form", "--launch")
        for text in ("missing", self.form + "x" * 6000):
            (self.clone / "bad").write_text(text)
            self.call("handoff", "bad", "--launch", ok=False)
        self.assertFalse(self.pending.exists())
        self.assertFalse((self.home / "handoffs/1.md").exists())
        self.fail_file.touch()
        self.call(*launch, ok=False)
        self.assertFalse(self.pending.exists())
        self.assertFalse(self.refs())
        self.call("event", "continues")
        self.fail_file.unlink()
        self.assertIn("end this turn now", self.call(*launch))
        prompt = (self.clone / "prompt-2").read_text()
        self.assertIn("generation 2", prompt)
        self.assertIn(self.form, prompt)
        self.assertIn("subscribe_agent", prompt)
        self.assertIn("waitingOn > 0", prompt)
        self.assertIn('list_questions with scope: "host"', prompt)
        self.assertIn("pending since", self.call("status"))
        self.call("event", "late", ok=False)
        self.call("started", ok=False)
        self.call("handoff", "--cancel", agent="other", ok=False)
        self.fail_file.touch()
        self.call("handoff", "--retry", ok=False)
        self.assertTrue(self.pending.exists())
        token = json.loads(self.pending.read_text())["token"]
        self.assertIn("archive failed", self.call("handoff", "--cancel", ok=False))
        self.fail_file.unlink()
        self.call("started", "--token", token, agent="new", ok=False)
        self.call("handoff", "--retry", ok=False)
        self.call("handoff", "--cancel")
        self.call("event", "resumed")
        self.call("started", agent="new", ok=False)
        self.assertIn("generation 1,", self.call("status"))

    def refused(self):
        with mock.patch.dict(os.environ, PASEO_AGENT_ID="old"):
            for args in (("start", FIRST), ("batch", "list"), ("queue",), ("push", FIRST),
                         ("merge-main", FIRST), ("promote", FIRST), ("finish", FIRST)):
                self.assertIn("handed over", self.item(*args)[1])
        with mock.patch.dict(os.environ, PASEO_AGENT_ID="coder"):
            self.assertEqual(self.item("queue")[0], 0)

    def test_competing_claims_and_archive_retry(self):
        self.call("begin")
        self.call("handoff", "form", "--launch")
        self.refused()
        token = json.loads(self.pending.read_text())["token"]
        self.call("handoff", "--retry")
        self.assertEqual(token, json.loads(self.pending.read_text())["token"])
        self.assertEqual([a["id"] for a in json.loads(self.call("agents"))],
                         ["old", "new", "other", "coder"])
        self.fail_file.touch()
        children = [self.command("started", "--token", token, agent=name) for name in ("new", "other")]
        outputs = [child.communicate(timeout=90)[0] for child in children]
        self.assertEqual(sum("archive failed" in out for out in outputs), 1, outputs)
        self.assertEqual(sum("stop" in out for out in outputs), 1, outputs)
        winner = json.loads((self.home / "holder.json").read_text())["id"]
        self.assertIn("generation 2,", self.call("status"))
        self.refused()
        self.call("end", ok=False)
        self.fail_file.unlink()
        self.call("started", agent=winner)
        self.call("started", agent=winner, ok=False)
        self.assertEqual(set((self.clone / "archived").read_text().split()),
                         {"old", "new", "other"} - {winner})
        self.assertFalse(self.refs())

    def test_force_only_after_timeout(self):
        old = dict(row("old"), status="running")
        with mock.patch.object(manager, "live_agents", return_value=[old]), \
                mock.patch.object(manager.time, "monotonic", side_effect=[0, 120]):
            manager.archive_others(manager.Manager(self.clone), "new")
        self.assertEqual((self.clone / "archived").read_text().strip(), "old --force")

    def test_moved(self):
        self.assertEqual(self.item("start", FIRST)[0], 0)
        (self.items / "MOVED").write_text("Use the new clone")
        for args in (("queue",), ("note", FIRST, "text")):
            self.assertIn("Use the new clone", self.item(*args)[1])
        for command in ("status", "resume", "report"):
            self.assertEqual(self.item(command, FIRST)[0], 0)


if __name__ == "__main__":
    unittest.main()
