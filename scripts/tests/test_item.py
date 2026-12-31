#!/usr/bin/env python3
"""Controls for scripts/item.py, which runs a roadmap item's mechanical steps.

Each case builds a clone with a remote, a ROADMAP.md of invented items and
the pointer files, and runs the script against it.  GitHub is never asked:
the gate cases give the state the runs a listing would have produced.  The
items' identities are built at run time, so this file names none.
"""
import contextlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import item  # noqa: E402
import local_selection  # noqa: E402
import register_next  # noqa: E402
from temporary_git import environment  # noqa: E402

FIRST = "R%d.%d" % (0, 10)
SECOND = "R%d.%d" % (0, 20)
THIRD = "R%d.%d" % (0, 30)
ROADMAP = """\
# Roadmap

## R0 — A phase

### {first} — The first

Status: planned
Depends on: none

Exit evidence: x.

### {second} — The second

Status: planned
Depends on: none
Promotion: maintainer

Exit evidence: x.

### {third} — The third

Status: planned
Depends on: {first}

Exit evidence: x.
""".format(first=FIRST, second=SECOND, third=THIRD)
POINTER = "**Next roadmap item: %s — The first (planned).**\n" % FIRST


def git(root, *arguments):
    return subprocess.run(["git", *arguments], cwd=root, check=True,
                          env=environment(), text=True,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout.strip()


class Clone(unittest.TestCase):
    def restore_slots(self):
        if self.saved_slots is None:
            os.environ.pop("LANDIN_HEAVY_JOBS_DIR", None)
        else:
            os.environ["LANDIN_HEAVY_JOBS_DIR"] = self.saved_slots

    def setUp(self):
        # Never reach the user's daemon from a disposable clone.
        cleanup = mock.patch.object(item, "archive_item_agents")
        self.archive = cleanup.start()
        self.addCleanup(cleanup.stop)
        self.scratch = tempfile.TemporaryDirectory()
        self.top = Path(self.scratch.name)
        self.origin = self.top / "origin.git"
        self.clone = self.top / "Landin"
        git(self.top, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(self.top, "init", "-q", "-b", "main", str(self.clone))
        (self.clone / "ROADMAP.md").write_text(ROADMAP)
        (self.clone / "README.md").write_text(POINTER)
        (self.clone / "handoff.md").write_text(POINTER)
        (self.clone / "spec.md").write_text("D41 and D42 are decisions.\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "base")
        git(self.clone, "remote", "add", "origin", str(self.origin))
        git(self.clone, "push", "-q", "origin", "main")
        git(self.clone, "fetch", "-q", "origin")
        #  A run these cases start takes a heavy-job slot of their own, not
        #  one of the host's, which other work may hold past their limit.
        slots = self.top / "heavy-jobs"
        slots.mkdir()
        self.saved_slots = os.environ.get("LANDIN_HEAVY_JOBS_DIR")
        os.environ["LANDIN_HEAVY_JOBS_DIR"] = str(slots)
        self.addCleanup(self.restore_slots)
        #  Nor do they ask GitHub whether a push's gate will reuse a pass
        #  (`gate_inputs.would_reuse`): each says what the gate decides.
        self.reuse_rows = []
        saved_rows = item.gate_reuse_rows
        item.gate_reuse_rows = lambda worktree, branch: self.reuse_rows
        self.addCleanup(setattr, item, "gate_reuse_rows", saved_rows)
        #  A main run's verdict is read from GitHub's job listing, which
        #  these cases never ask for.
        self.saved_verdict = item.verdict_of
        item.verdict_of = lambda run: None
        #  Every item here counts as gated unless a case says otherwise:
        #  `GatedToken` holds the token to the real rule.
        self.saved_gated = item.gated
        item.gated = lambda name, refresh=False: True
        #  And every change may gate alone, so the push, merge and
        #  promotion cases need no toolchain change: `Batch` and `Lone`
        #  hold the batch rule itself.
        self.saved_lone = item.lone_problem
        item.lone_problem = lambda state, commit: None

    def tearDown(self):
        item.verdict_of = self.saved_verdict
        item.gated = self.saved_gated
        item.lone_problem = self.saved_lone
        item.REPOSITORY[0] = item.ROOT
        self.scratch.cleanup()

    def item(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        if arguments[:1] != ("--repo",):
            arguments = ("--repo", str(self.clone)) + arguments
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                _environment(), _directory():
            status = item.main(list(arguments))
        item.REPOSITORY[0] = self.clone
        return status, out.getvalue() + err.getvalue()


@contextlib.contextmanager
def _directory():
    """The test's working directory back, whatever the script chdir'd to."""
    import os
    saved = os.getcwd()
    try:
        yield
    finally:
        os.chdir(saved)


@contextlib.contextmanager
def _environment():
    """Git's settings for a temporary repository, for the script's own git."""
    import os
    saved = dict(os.environ)
    os.environ.update(environment())
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(saved)


class Archive(unittest.TestCase):
    def test_scoped_cleanup(self):
        def row(agent, workspace, status="idle", name=FIRST):
            return dict(id=agent, workspaceId=workspace, status=status, labels={"landin-item": name})

        rows = [row("me", "a"), dict(row("waiting", "w"), waitingOn=1), row("busy", "b", "running"), row("peer", "b"),
                row("other", "c", name=SECOND), row("review", "c"), row("failed", "d"),
                row("done", "e", "error"), row("also", "e", "closed")]
        manager = item.manager
        out = io.StringIO()
        with mock.patch.object(manager, "Manager") as session, \
                mock.patch.object(manager, "active_agents", return_value=rows), \
                mock.patch.object(manager, "archive", side_effect=[True, True, False, True, True]) as archive, \
                mock.patch.object(subprocess, "run") as run, mock.patch.dict(os.environ, PASEO_AGENT_ID="me"), \
                contextlib.redirect_stdout(out):
            session.return_value.settings = {"workspace_archive": "custom {id}"}
            session.return_value.main_checkout = Path.cwd()
            item.archive_item_agents(FIRST, Path.cwd())
        self.assertEqual([call.args[1:] for call in archive.call_args_list],
                         [(name, "") for name in ("peer", "review", "failed", "done", "also")])
        run.assert_called_once_with("custom e", shell=True, cwd=Path.cwd())
        for name in ("me", "busy", "failed", "waiting"):
            self.assertIn(f"skipped agent {name}", out.getvalue())

    def test_missing_paseo(self):
        out = io.StringIO()
        with mock.patch.object(item.manager, "Manager", side_effect=FileNotFoundError("paseo")), \
                contextlib.redirect_stdout(out):
            item.archive_item_agents(FIRST, Path.cwd())
        self.assertIn("note: Paseo", out.getvalue())


class BuildHost(Clone):
    def setUp(self):
        super().setUp()
        (self.clone / "process.local.toml").write_text('[build]\nssh = "loop"\n')
        # Substitute just the client, leaving item.py, git and run_logged real.
        self.client = self.top / "build_host.py"
        self.calls = self.top / "calls"
        self.client.write_text(f"""
import json, sys
from pathlib import Path
with Path({str(self.calls)!r}).open('a') as log:
    print(json.dumps(sys.argv[1:]), file=log)
if sys.argv[1] == "open":
    sys.exit("unreachable")
if sys.argv[1] == "full":
    result = Path(sys.argv[sys.argv.index("--result")+1])
    mode = sys.argv[-1]
    if mode != "missing":
        result.write_text(json.dumps(dict(id="ticket", outcome=mode, exit_status=125)))
    sys.exit(125)
""")
        patch = mock.patch.object(item, "build_client", side_effect=lambda op, name:
                                  [sys.executable, str(self.client), op, item.slug(name)])
        patch.start()
        self.addCleanup(patch.stop)
        status, self.started = self.item("start", FIRST)
        self.assertEqual(status, 0, self.started)
        self.worktree = Path(item.load(FIRST)["worktree"])

    def commands(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def test_open_is_optional_and_close_precedes_archive(self):
        self.assertIn("unreachable", self.started)
        self.assertEqual(self.commands(), [["open", item.slug(FIRST)]])
        self.archive.side_effect = lambda *args: self.assertEqual(
            self.commands()[-1], ["close", item.slug(FIRST)])
        status, out = self.item("finish", FIRST, "--unpromoted")
        self.assertEqual(status, 0, out)
        self.archive.assert_called_once()

    def test_run_limits_and_local_escape(self):
        real = subprocess.run
        launches = []

        def intercept(cmd, **kwargs):
            if len(cmd) > 1 and cmd[1].endswith("run_logged.py"):
                launches.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, "", "")
            return real(cmd, **kwargs)

        with mock.patch.object(subprocess, "run", intercept):
            for name, options in [("remote", []), ("here", ["--here"]), ("watch", ["--light"])]:
                status, out = self.item("run", FIRST, name, "--limit", "42", *options, "--", "true")
                self.assertEqual(status, 0, out)
        remote, here, watch = launches
        self.assertIn("--light", remote)
        self.assertEqual(remote[remote.index("--limit") + 1], "4842")
        self.assertEqual(remote[-2:], ["--", "true"])
        for local in (here, watch):
            self.assertEqual(local[local.index("--limit") + 1], "42")
            self.assertEqual(local[local.index("--") + 1:], ["true"])
        self.assertNotIn("--light", here)
        self.assertIn("--light", watch)

    def test_resume_distinguishes_wrapper_from_worker(self):
        status, out = self.item("run", FIRST, "check", "--limit", "60", "--", "no-result")
        self.assertEqual(status, 0, out)
        directory = item.item_directory(FIRST) / "runs/check"
        subprocess.run([sys.executable, str(item.ROOT / "scripts/run_logged.py"),
                        "--wait", str(directory), "--timeout", "60"], capture_output=True, timeout=90)
        status, out = self.item("resume", FIRST)
        self.assertIn("check: no result", out)
        next_step = out.partition("next: ")[2]
        self.assertIn("run check: no result:", next_step)
        self.assertIn("build_host.py attach ticket", next_step)
        self.assertNotIn("start it anew", next_step)
        (directory / "remote.json").unlink()
        next_step = item.phase_step(item.load(FIRST))
        self.assertIn("no result:", next_step)
        self.assertIn(str(directory / "command.log"), next_step)
        (directory / "result.json").unlink()
        (directory / "remote.json").write_text(json.dumps(dict(outcome="running", id="ticket")))
        with mock.patch("run_logged.wrapper_alive", return_value=False):
            self.assertIn("attach ticket", item.run_state(directory))
        with mock.patch("run_logged.wrapper_alive", return_value=True):
            self.assertEqual(item.run_state(directory), "running")
        (directory / "remote.json").write_text(json.dumps(
            dict(outcome="no-result", id="ticket", reason="cancelled in queue")))
        with mock.patch("run_logged.wrapper_alive", return_value=False):
            self.assertEqual(item.run_state(directory), "no result: cancelled in queue")

        (directory / "remote.json").write_text(json.dumps(
            dict(outcome="no-result", id="ticket", reason="scope refused", final=True)))
        self.assertEqual(item.remote_result(directory / "remote.json"), (None, "scope refused"))

    def test_remote_refusals_do_not_confuse_status_with_outcome(self):
        for command in ([item.DEV_TEST_COMMAND], [sys.executable, item.FIRMWARE_LIMITS],
                        [sys.executable, "scripts/script_tests.py"]):
            for mode in ("finished", "no-result", "missing", "running"):
                with self.assertRaises(item.Refused) as refused, contextlib.redirect_stdout(io.StringIO()):
                    item.run_prepush(FIRST, self.worktree, [("check", [*command, mode])])
                said = str(refused.exception)
                if mode == "finished":
                    self.assertIn("failed (exit 125)", said)
                else:
                    self.assertIn("no result, nothing was pushed", said)
                    self.assertNotIn("failed", said)
                call = self.commands()[-1]
                self.assertEqual(call[:5], ["full", item.slug(FIRST), "--wait", "0", "--reuse"])
                sent = call[call.index("--") + 1:]
                self.assertEqual(sent, [*("python3" if word == sys.executable else word
                                          for word in command), mode])

    def test_arm64_selects_documents_without_a_merge_or_roadmap_change(self):
        base = git(self.worktree, "rev-parse", "HEAD")
        (self.worktree / "check.py").write_text("pass\n")
        dev = self.worktree / item.DEV_TEST
        dev.parent.mkdir()
        dev.write_text('#!/bin/sh\ntest "$2" = --uncovered && touch uncovered\n')
        dev.chmod(0o755)
        git(self.worktree, "add", "-A")
        git(self.worktree, "commit", "-qm", "ordinary change")
        documents = [sys.executable, "check.py"]
        uncovered = [item.DEV_TEST_COMMAND, "--base=" + base, "--uncovered"]
        with contextlib.redirect_stdout(io.StringIO()):
            for machine in ("arm64", "aarch64", "x86_64"):
                with mock.patch.object(item.platform, "machine", return_value=machine):
                    checks = item.prepush_checks(self.worktree, base)
                    expected = [uncovered] if machine == "x86_64" else [documents, uncovered]
                    self.assertEqual([check[1] for check in checks], expected)
                    already = item.prepush_checks(self.worktree, base, roadmap_checked=True)
                    self.assertEqual([check[1] for check in already], [uncovered])
                    if machine == "aarch64":
                        item.run_prepush(FIRST, self.worktree, checks)
        self.assertTrue((self.worktree / "uncovered").exists())
        self.assertEqual(len(self.commands()), 1)
        record, = local_selection.run_records(self.worktree)
        self.assertEqual(record["exit_status"], 0)
        record["machine"] = "aarch64"
        chosen = local_selection.Selection()
        chosen.lanes.append(("documents", "check.py", []))
        covered = local_selection.coverage(
            {"lanes": {"documents": {"inputs": ["check.py"]}}}, chosen, [record],
            local_selection.working_tree(self.worktree), self.worktree)
        self.assertEqual(covered[0][:2], ("documents", "covered"))


class Start(Clone):
    def test_start_makes_the_worktree_state_brief_and_active_status(self):
        status, out = self.item("start", FIRST)
        self.assertEqual(status, 0, out)
        worktree = self.top / ("Landin-" + item.slug(FIRST))
        self.assertTrue(worktree.is_dir())
        self.assertEqual(git(worktree, "rev-parse", "--abbrev-ref", "HEAD"),
                         item.slug(FIRST))
        self.assertIn("### %s — The first\n\nStatus: active\n" % FIRST,
                      (worktree / "ROADMAP.md").read_text())
        for name in item.POINTER_FILES:
            self.assertEqual((worktree / name).read_text(),
                             "**Current roadmap work: %s — The first.**\n"
                             % FIRST)
        self.assertIn(item.EXPLANATORY, git(worktree, "log", "-1",
                                            "--format=%B"))
        state = item.load(FIRST)
        self.assertEqual(state["phase"], "started")
        #  Past the specification's last decision and the second
        #  roadmap's last row.
        self.assertEqual(state["reserved"]["D"][0], 43)
        self.assertEqual(state["reserved"]["SR"][0],
                         register_next.SECOND_ROADMAP_LAST + 1)
        brief = (item.item_directory(FIRST) / "brief.md").read_text()
        self.assertIn(str(worktree), brief)
        self.assertIn("item.py resume %s" % FIRST, brief)
        self.assertIn("Authority paragraph", brief)
        #  The brief rules of docs/process.md: selectors, workers, the
        #  environment and the wait.
        for rule in ("exact `dev-test.sh` selectors", "no `-j` or `taskset`",
                     "agent_env.sh", "run_logged.py --wait"):
            self.assertIn(rule, brief)
        #  An item's plan rested on figures an item before it had moved.
        self.assertIn("measure it again\non %s" % state["base"][:12], brief)
        #  The base has no checked-in hooks, which start names, and the
        #  agent's directory, which `paseo run --cwd` alone does not keep.
        self.assertIn("%s has no checked-in session hooks" % worktree, out)
        self.assertIn("env -u PASEO_AGENT_CWD -u PASEO_WORKSPACE_ID -u PASEO_AGENT_ID paseo run"
                      " --cwd %s" % worktree, out)
        self.assertLess(out.index("create_agent"), out.index("paseo run"))
        self.assertIn(f'workspaceId for {worktree}, detached: true, subscribe: true', out)
        self.assertIn(f'"landin-item": "{FIRST}", "landin-role": "coder"', out)
        self.assertIn(f"--label landin-item={FIRST} --label landin-role=coder", out)
        self.assertIn("then `subscribe_agent ID`", out)
        (worktree / ".claude").mkdir()
        (worktree / ".claude" / "settings.json").write_text(
            '{"command": "scripts/session_hook.py"}')
        self.assertEqual(len(item.launch_notes(worktree, FIRST)), 1)

    def test_start_from_another_worktree_places_it_beside_the_main_one(self):
        elsewhere = self.top / "elsewhere" / "checkout"
        git(self.clone, "worktree", "add", "-q", "--detach", str(elsewhere))
        status, out = self.item("--repo", str(elsewhere), "start", FIRST)
        self.assertEqual(status, 0, out)
        worktree = self.top / ("Landin-" + item.slug(FIRST))
        self.assertTrue(worktree.is_dir(), out)
        self.assertIn(str(worktree.resolve()), out)

    def test_two_items_reserve_apart_and_register_next_honours_them(self):
        self.assertEqual(self.item("start", FIRST)[0], 0)
        self.assertEqual(self.item("start", SECOND)[0], 0)
        first, second = item.load(FIRST), item.load(SECOND)
        for kind in item.BLOCKS:
            self.assertLess(first["reserved"][kind][1],
                            second["reserved"][kind][0])
        #  From the second item's worktree, its own block comes first.
        worktree = Path(second["worktree"])
        self.assertEqual(register_next.allocate(worktree, 1),
                         ["SR-%d" % second["reserved"]["SR"][0]])
        #  From the main checkout, past both.
        self.assertEqual(register_next.allocate(self.clone, 1),
                         ["SR-%d" % (second["reserved"]["SR"][1] + 1)])
        brief = (item.item_directory(SECOND) / "brief.md").read_text()
        self.assertIn("Promotion: maintainer", brief)
        self.assertIn(FIRST + " on branch", brief)

    def test_an_unmet_dependency_refuses(self):
        status, out = self.item("start", THIRD)
        self.assertEqual(status, 2)
        self.assertIn("depends on %s" % FIRST, out)
        self.assertFalse((self.top / ("Landin-" + item.slug(THIRD))).exists())

    def test_starting_twice_refuses(self):
        self.item("start", FIRST)
        status, out = self.item("start", FIRST)
        self.assertEqual(status, 2)
        self.assertIn("already running", out)

    def test_adopt_takes_an_existing_worktree(self):
        worktree = self.top / "elsewhere"
        git(self.clone, "worktree", "add", "-q", "-b", "mine", str(worktree),
            "origin/main")
        status, out = self.item("start", FIRST, "--adopt", str(worktree))
        self.assertEqual(status, 0, out)
        self.assertEqual(item.load(FIRST)["branch"], "mine")

    def test_adopt_pins_a_named_base(self):
        worktree = self.top / "elsewhere"
        git(self.clone, "worktree", "add", "-q", "-b", "mine", str(worktree),
            "origin/main")
        status, out = self.item("start", FIRST, "--adopt", str(worktree),
                                "--base", "origin/main")
        self.assertEqual(status, 0, out)
        self.assertEqual(item.load(FIRST)["base"], git(self.clone, "rev-parse", "origin/main"))

    def test_a_reservation_is_saved_under_the_identity_lock(self):
        """V6-09: `start` reserves and saves under the lock
        `register_next.py`'s claims take, so neither gives a number the
        other is giving; a writer's leftover temporary file is never this
        one's (V6-13)."""
        import threading
        directory = item.item_directory(FIRST, self.clone)
        directory.mkdir(parents=True)
        (directory / "state.json.tmp").mkdir()
        results = []
        with register_next.identities_locked(self.clone):
            started = threading.Thread(target=lambda: results.append(
                self.item("start", FIRST)))
            started.start()
            started.join(1.5)
            self.assertTrue(started.is_alive())
            self.assertFalse((directory / "state.json").exists())
        started.join(60)
        self.assertEqual(results[0][0], 0, results)
        self.assertIn("D", item.load(FIRST, self.clone)["reserved"])

    def test_main_an_integration_or_another_s_branch_is_no_item_s(self):
        """V6-15: neither --adopt nor --branch takes a branch promote,
        finish or drop would move or delete under another owner."""
        self.assertEqual(self.item("start", FIRST)[0], 0)
        for branch in ("main", "r9-integration", item.load(FIRST)["branch"]):
            with self.subTest(branch=branch):
                status, out = self.item("start", SECOND, "--branch", branch,
                                        "--worktree", str(self.top / "b"))
                self.assertEqual(status, 2, out)
                self.assertIn("%s is no branch for %s" % (branch, SECOND), out)
                self.assertFalse((self.top / "b").exists())
        status, out = self.item("start", SECOND, "--adopt", str(self.clone))
        self.assertEqual(status, 2, out)
        self.assertIn("it is the branch %s lands on" % SECOND, out)
        worktree = self.top / "detached"
        git(self.clone, "worktree", "add", "-q", "--detach", str(worktree),
            "origin/main")
        status, out = self.item("start", SECOND, "--adopt", str(worktree))
        self.assertEqual(status, 2, out)
        self.assertIn("no branch checked out", out)
        self.assertFalse((item.item_directory(SECOND) / "state.json").exists())

    def test_work_that_is_no_item_starts_pushes_and_gates(self):
        status, out = self.item("start", "R%d.%d" % (0, 60), "--work", "x")
        self.assertEqual(status, 2)
        self.assertIn("never an item's identity", out)
        status, out = self.item("start", "tools-fix", "--work",
                                "the tools' fix")
        self.assertEqual(status, 0, out)
        state = item.load("tools-fix")
        self.assertTrue(state["work"])
        self.assertEqual(state["branch"], "tools-fix")
        worktree = Path(state["worktree"])
        #  No roadmap entry is marked; the reservations are its own.
        self.assertEqual(git(worktree, "rev-list", "--count",
                             "origin/main..HEAD"), "0")
        self.assertIn("D", state["reserved"])
        brief = (item.item_directory("tools-fix") / "brief.md").read_text()
        self.assertIn("work of Landin that is no roadmap item", brief)
        (worktree / "fix.txt").write_text("fixed\n")
        git(worktree, "add", "-A")
        git(worktree, "commit", "-q", "-m", "Fix")
        saved = item.gate
        item.gate = lambda arguments: 0
        try:
            status, out = self.item("push", "tools-fix", "--no-check")
        finally:
            item.gate = saved
        self.assertEqual(status, 0, out)
        self.assertEqual(git(worktree, "rev-parse", "HEAD"),
                         git(worktree, "rev-parse", "origin/tools-fix"))

    def test_a_retired_item_is_not_started(self):
        retired = "R%d.%d" % (0, 50)
        roadmap = self.clone / "ROADMAP.md"
        roadmap.write_text(roadmap.read_text() + "\n### %s — Gone (retired)"
                           "\n\nNever started.\n" % retired)
        git(self.clone, "commit", "-q", "-am", "Retire it")
        git(self.clone, "push", "-q", "origin", "main")
        status, out = self.item("start", retired)
        self.assertEqual(status, 2, out)
        self.assertIn("%s is retired" % retired, out)

    def test_adopt_starts_an_item_the_branch_adds(self):
        added = "R%d.%d" % (0, 40)
        worktree = self.top / "continuous"
        git(self.clone, "worktree", "add", "-q", "-b", "cont", str(worktree),
            "origin/main")
        status, out = self.item("start", added, "--adopt", str(worktree))
        self.assertEqual(status, 2)
        self.assertIn("commit the text in its worktree", out)
        self.assertIn("--base COMMIT", out)
        roadmap = worktree / "ROADMAP.md"
        roadmap.write_text(roadmap.read_text() + "\n### %s — Added\n\n"
                           "Status: planned\nDepends on: none\n\n"
                           "Exit evidence: x.\n" % added)
        git(worktree, "commit", "-q", "-am", "Add the item")
        head = git(worktree, "rev-parse", "HEAD")
        status, out = self.item("start", added, "--adopt", str(worktree))
        self.assertEqual(status, 0, out)
        self.assertEqual(item.load(added)["base"], head)


class Resume(Clone):
    def test_resume_reads_the_state_a_new_session_needs(self):
        self.item("start", FIRST)
        self.item("note", FIRST, "halfway", "through")
        worktree = Path(item.load(FIRST)["worktree"])
        (worktree / "new.txt").write_text("x")
        status, out = self.item("resume", FIRST)
        self.assertEqual(status, 0, out)
        self.assertIn("uncommitted changes", out)
        self.assertIn("halfway through", out)
        self.assertIn("next: the uncommitted changes listed above", out)
        self.assertIn("then continue the work", out)

    def test_a_running_run_is_the_next_step_and_a_lost_one_is_named(self):
        self.item("start", FIRST)
        state = item.load(FIRST)
        going = item.item_directory(FIRST) / "runs" / "suite"
        going.mkdir(parents=True)
        (going / "running.json").write_text(json.dumps({"pid": 1}))
        state["runs"].append({"name": "suite", "directory": str(going),
                              "command": "x", "started": item.stamp()})
        item.save(state)
        step = item.next_step(item.load(FIRST))
        self.assertIn("wait for run suite", step)
        self.assertIn("; then continue the work", step)
        (going / "result.json").write_text(json.dumps({"exit_status": 0}))
        self.assertEqual(item.run_state(going), "finished, exit 0")

    def test_stalled_names_an_item_nothing_moved(self):
        self.item("start", FIRST)
        status, out = self.item("stalled", "--minutes", "0")
        self.assertEqual(status, 1)
        self.assertIn("STALLED " + FIRST, out)
        status, out = self.item("stalled", "--minutes", "600")
        self.assertEqual(status, 0)
        self.assertIn("moving " + FIRST, out)

    def test_report_ends_with_the_open_questions_and_their_defaults(self):
        self.item("start", FIRST)
        worktree = Path(item.load(FIRST)["worktree"])
        questions = worktree / "roadmap" / "questions"
        questions.mkdir(parents=True)
        (questions / "Q-0.md").write_text(
            "# Q-0 — Which?\n\nAsked by %s on 2026-01-01.\n\nWhy.\n\n"
            "**Options:**\n\n1. this\n2. that\n\n**Recommendation:** this\n\n"
            "**Default until answered:** this one\n\n"
            "**What waits on the answer:** nothing\n" % FIRST)
        status, out = self.item("report", FIRST)
        self.assertEqual(status, 0, out)
        tail = out.split("NEEDS JAN:")[1]
        self.assertIn("Default taken: this one", tail)
        self.assertEqual(out.rstrip().splitlines()[-2], "NEEDS JAN:")


class Promote(Clone):
    def setUp(self):
        super().setUp()
        self.item("start", FIRST)
        self.state = item.load(FIRST)
        self.worktree = Path(self.state["worktree"])

    def commit(self, message, path="work.txt"):
        (self.worktree / path).write_text(message)
        git(self.worktree, "add", "-A")
        git(self.worktree, "commit", "-q", "-m", message)
        return git(self.worktree, "rev-parse", "HEAD")

    def gate(self, commit, kind):
        return {"run": len(self.state["gates"]) + 1, "commit": commit,
                "tree": git(self.worktree, "rev-parse", commit + "^{tree}"),
                "kind": kind, "status": "completed", "conclusion": "success"}

    def problems(self, commit, moved=None, unagreed=None):
        saved = item.complete_listing, item.unrecorded_figures, item.unagreed
        item.complete_listing = lambda run: None
        item.unrecorded_figures = lambda run: (moved or {}).get(run, {})
        item.unagreed = lambda run: (unagreed or {}).get(run)
        try:
            return item.evidence(self.state, commit)
        finally:
            item.complete_listing, item.unrecorded_figures, item.unagreed = saved

    def test_boards_whose_hosts_did_not_agree_are_no_promotion(self):
        #  D4178: a push compares no hosts, so the boards run a promotion
        #  takes must have run the three hosts' manifests and `agree`.
        head = self.commit("work")
        self.state["gates"].append(self.gate(head, "software"))
        self.state["gates"].append(self.gate(head, "boards"))
        problems = self.problems(head, unagreed={2: "determinism / agree"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("boards run 2 did not run and pass the three hosts'", problems[0])
        self.assertIn("determinism / agree", problems[0])
        self.assertIn("boards %s --again" % FIRST, problems[0])
        self.assertEqual(self.problems(head, unagreed={1: "everything"}), [])

    def test_unagreed_names_every_host_job_not_passed(self):
        watch = item.gate_module("gate_watch")
        inputs = item.gate_module("gate_inputs")
        names = inputs.AGREEMENT
        listing = [{"name": name, "conclusion": "success"} for name in names]
        with mock.patch.object(watch, "jobs_of", lambda run: (listing, [])), \
                mock.patch.object(inputs, "github_cli", self.no_annotation):
            self.assertIsNone(item.unagreed(7))
            listing[-1] = dict(listing[-1], conclusion="skipped")
            del listing[0]
            found = item.unagreed(7)
            self.assertTrue(found.startswith("%s, %s; " % (names[0], names[-1])), found)
            self.assertIn("did not run and pass the three hosts' manifests", found)

    def no_annotation(self, path):
        if path.startswith("check-runs/"):
            return []
        if "/jobs" in path:
            return {"total_count": 1, "jobs": [{"name": "inputs", "id": 70,
                                                "conclusion": "success"}]}
        return {"id": 7, "head_sha": "a" * 40}

    def test_unagreed_follows_the_run_its_manifests_came_from(self):
        """D6020: a boards dispatch that took the three hosts' manifests
        names the run they ran in; its agreement stands for the dispatch's
        when its commit's emission key is the dispatch's."""
        watch = item.gate_module("gate_watch")
        inputs = item.gate_module("gate_inputs")
        names = inputs.AGREEMENT
        skipped = [{"name": name, "conclusion": "skipped"} for name in names]
        source = [{"name": name, "conclusion": "success"} for name in names]

        def api(path):
            if path.startswith("check-runs/70/"):
                return [{"title": inputs.MANIFESTS_TITLE, "message": '{"run": 9}'}]
            if path.startswith("actions/runs/9/jobs"):
                return {"total_count": len(source),
                        "jobs": source if path.endswith("page=1") else []}
            if path.startswith("actions/runs/7/jobs"):
                jobs = skipped + [{"name": "inputs", "id": 70, "conclusion": "success"}]
                return {"total_count": len(jobs),
                        "jobs": jobs if path.endswith("page=1") else []}
            run = int(path.rsplit("/", 1)[1])
            return {"id": run, "head_sha": ("s" if run == 9 else "d") * 40,
                    "run_started_at": "2026-12-10T00:00:00Z"}
        keys = {"s" * 40: "k", "d" * 40: "k"}
        with mock.patch.object(watch, "jobs_of", lambda run: (skipped, [])), \
                mock.patch.object(inputs, "github_cli", api), \
                mock.patch.object(inputs, "fetched_emission_key",
                                  lambda *a: keys.get):
            self.assertIsNone(item.unagreed(7))
            keys["s" * 40] = "other"
            self.assertIn("has other emission inputs", item.unagreed(7))
            source[-1] = dict(source[-1], conclusion="failure")
            self.assertIn("which did not run and pass them", item.unagreed(7))

    def test_a_gate_that_reported_unrecorded_figures_is_no_promotion(self):
        #  D2854: a branch's gate reports a figure no baseline records and
        #  passes; main would refuse the tree, so promotion refuses first
        #  and says how the figures are recorded.
        head = self.commit("work")
        self.state["gates"].append(self.gate(head, "software"))
        self.state["gates"].append(self.gate(head, "boards"))
        self.assertEqual(self.problems(head), [])
        problems = self.problems(head, {1: {"size": {"linux-x86-64": 3}}})
        self.assertEqual(len(problems), 1)
        self.assertIn("3 size on linux-x86-64", problems[0])
        self.assertIn("measure.py record --from-run 1", problems[0])
        problems = self.problems(head, {2: {"cycles": {"rp2040": 2}}})
        self.assertEqual(len(problems), 1)
        self.assertIn("boards run 2 reported cycles", problems[0])

    def test_without_runs_both_passes_are_missing(self):
        head = self.commit("work")
        #  Under the three-tier gate, an ordinary Tier 2 push needs only the
        #  push gate; a `Gate: complete` candidate needs both gate and boards.
        problems = self.problems(head)
        self.assertEqual(len(problems), 1, problems)
        complete = self.commit("phase gate\n\nGate: complete\n")
        problems = self.problems(complete)
        self.assertEqual(len(problems), 2, problems)

    def test_boards_on_the_same_tree_suffice(self):
        head = self.commit("work")
        self.state["gates"] += [self.gate(head, "software"),
                                self.gate(head, "boards")]
        self.assertEqual(self.problems(head), [])

    def test_an_explanatory_close_keeps_the_earlier_boards(self):
        work = self.commit("work")
        self.state["gates"].append(self.gate(work, "boards"))
        close = self.commit("Close\n\n" + item.EXPLANATORY, "README.md")
        self.state["gates"].append(self.gate(close, "software"))
        self.assertEqual(self.problems(close), [])
        later = self.commit("more work")
        self.state["gates"].append(self.gate(later, "software"))
        self.assertEqual(len(self.problems(later)), 1)

    def test_a_declaration_on_a_file_the_key_holds_keeps_no_boards(self):
        #  Batch 24: 5deb22348 changed scripts/item.py and said `Gate:
        #  explanatory`; promotion took the earlier boards while main's
        #  push would not (D5277).  Both now read it as main's push does.
        work = self.commit("work")
        self.state["gates"].append(self.gate(work, "boards"))
        declared = self.commit("Fix a script\n\n" + item.EXPLANATORY)
        self.state["gates"].append(self.gate(declared, "software"))
        problems = self.problems(declared)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("changes only what the gate key leaves out", problems[0])
        #  The waiver without any boards run reads the declarations alone,
        #  and the refusal says so rather than claim a key check (V6-18).
        self.assertIn("nor, with no boards dispatch passed at all, does every"
                      " commit since the base %s say" % self.state["base"][:12],
                      problems[0])
        self.assertIn("leaves the boards to main's push, that compares the"
                      " key itself", problems[0])

    def test_a_mention_of_the_declaration_is_not_one(self):
        work = self.commit("work")
        self.state["gates"].append(self.gate(work, "boards"))
        mention = self.commit("Say why `%s` is written" % item.EXPLANATORY,
                              "README.md")
        self.state["gates"].append(self.gate(mention, "software"))
        problems = self.problems(mention)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no passed boards dispatch", problems[0])

    def test_a_boards_run_still_going_is_named_not_dispatched_again(self):
        head = self.commit("work")
        going = dict(self.gate(head, "boards"), status="in_progress",
                     conclusion="")
        self.state["gates"] += [self.gate(head, "software"), going]
        problems = self.problems(head)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("has not finished", problems[0])

    def test_run_takes_its_options_before_the_command(self):
        status, out = self.item("run", FIRST, "echo", "--limit", "60", "--",
                                sys.executable, "-c", "print('ran')",
                                "--limit")
        self.assertEqual(status, 0, out)
        directory = item.item_directory(FIRST) / "runs" / "echo"
        #  The background wait it prints outlasts the limit and a slot's
        #  wait, not --wait's 270-second default.
        self.assertIn("wait: python3 scripts/run_logged.py --wait %s"
                      " --timeout %d\n" % (directory, 60 + item.RUN_WAIT_MARGIN),
                      out)
        waited = subprocess.run(
            [sys.executable, str(item.ROOT / "scripts/run_logged.py"),
             "--wait", str(directory), "--timeout", "60"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(waited.returncode, 0, waited.stdout)
        self.assertIn("ran", (directory / "command.log").read_text())
        self.assertEqual(item.load(FIRST)["runs"][0]["command"],
                         shlex.join([sys.executable, "-c", "print('ran')",
                                     "--limit"]))

    def test_a_run_that_cannot_start_is_refused_and_not_recorded(self):
        script = self.worktree / "chain.sh"
        script.write_text("#!/no/such/bash\necho never\n")
        script.chmod(0o755)
        status, out = self.item("run", FIRST, "chain", "--limit", "60", "--",
                                "./chain.sh")
        self.assertEqual(status, 2, out)
        self.assertIn("/no/such/bash", out)
        self.assertIn("the run chain was not started", out)
        self.assertEqual(item.load(FIRST)["runs"], [])

    def test_a_rerun_of_the_same_commit_is_watched_afresh(self):
        #  The watch is named by the run and its attempt: a finished watch
        #  of attempt 1 does not answer for attempt 2 of the same commit.
        head = self.commit("work")
        git(self.worktree, "push", "-q", "origin", self.state["branch"])
        listing = [{"databaseId": 5, "event": "push",
                    "headBranch": self.state["branch"], "status": "completed",
                    "conclusion": "failure", "displayTitle": "x",
                    "attempt": 1}]
        started = []

        def run(arguments):
            directory = item.item_directory(FIRST) / "runs" / arguments.name
            directory.mkdir(parents=True)
            (directory / "result.json").write_text('{"exit_status": 1}')
            started.append((arguments.name, arguments.command[-2:]))
            return 0

        saved = item.runs_of, item.run
        item.runs_of, item.run = (lambda commit: listing), run
        try:
            self.item("gate", FIRST, "--watch")
            status, out = self.item("gate", FIRST, "--watch")
            self.assertIn("already watched", out)
            listing[0].update(attempt=2, status="in_progress", conclusion="")
            status, out = self.item("gate", FIRST, "--watch")
        finally:
            item.runs_of, item.run = saved
        self.assertEqual(status, 0, out)
        prefix = "gate-branch-%s-run5-attempt" % head[:12]
        #  Each attempt is watched twice: to its first failed job, which
        #  wakes the agent, and with --all to its end.
        self.assertEqual(started, [(prefix + "1-first", ["--run", "5"]),
                                   (prefix + "1", ["--run", "5"]),
                                   (prefix + "2-first", ["--run", "5"]),
                                   (prefix + "2", ["--run", "5"])])

    def test_a_watch_that_ended_before_its_run_is_started_again(self):
        #  A watch that reached its limit while its run still waited for
        #  runners is no watch: `gate --watch` starts another.
        head = self.commit("work")
        git(self.worktree, "push", "-q", "origin", self.state["branch"])
        listing = [{"databaseId": 5, "event": "push",
                    "headBranch": self.state["branch"],
                    "status": "in_progress", "conclusion": "",
                    "displayTitle": "x", "attempt": 1}]
        started = []

        def run(arguments):
            directory = item.item_directory(FIRST) / "runs" / arguments.name
            directory.mkdir(parents=True)
            (directory / "result.json").write_text('{"exit_status": 143}')
            started.append(arguments.name)
            return 0

        saved = item.runs_of, item.run
        item.runs_of, item.run = (lambda commit: listing), run
        try:
            self.item("gate", FIRST, "--watch")
            status, out = self.item("gate", FIRST, "--watch")
            self.assertIn("watching it again", out)
            listing[0].update(status="completed", conclusion="success")
            status, again = self.item("gate", FIRST, "--watch")
        finally:
            item.runs_of, item.run = saved
        self.assertEqual(status, 0, out)
        self.assertIn("already watched", again)
        prefix = "gate-branch-%s-run5-attempt1" % head[:12]
        self.assertEqual(started, [prefix + "-first", prefix,
                                   prefix + "-again2-first",
                                   prefix + "-again2"])

    def test_a_boards_watch_that_ended_is_followed_again(self):
        #  A watch killed by a reopen or ended at its limit leaves its
        #  directory: `boards --watch` follows the run under a new name,
        #  and names a watch still running rather than start a second.
        started = []

        def run(arguments):
            directory = item.item_directory(FIRST) / "runs" / arguments.name
            directory.mkdir(parents=True)
            (directory / "result.json").write_text('{"exit_status": 143}')
            started.append(arguments.name)
            return 0

        class Arguments:
            item = FIRST

        going = item.item_directory(FIRST) / "runs" / "boards-9-attempt2"
        going.mkdir(parents=True)
        (going / "running.json").write_text(json.dumps({"pid": os.getpid()}))
        saved = item.run
        item.run = run
        said = io.StringIO()
        try:
            with contextlib.redirect_stdout(said):
                item.watch_boards(Arguments(), 7, 1)
                item.watch_boards(Arguments(), 7, 1)
                item.watch_boards(Arguments(), 9, 2)
        finally:
            item.run = saved
        self.assertEqual(started, ["boards-7", "boards-7-again2"])
        self.assertIn("has ended; watching the run again", said.getvalue())
        self.assertIn("already watched: python3 scripts/run_logged.py --wait"
                      " %s" % going, said.getvalue())

    def test_a_boards_watch_outlasts_the_legs_it_follows(self):
        #  Batch 21's boards dispatches took two hours and a half; the
        #  watch's fixed 7,200 seconds ended before them.
        workflow = self.top / "boards.yml"
        workflow.write_text(
            "jobs:\n  board-bundles:\n    needs: inputs\n"
            "    timeout-minutes: 45\n  board:\n    strategy:\n"
            "      matrix:\n        include:\n"
            "          - {port: rp2040, timeout: 50}\n"
            "          - {port: pico2, timeout: 70}\n")
        self.assertEqual(item.boards_watch_limit(workflow),
                         60 * (45 + 50 + 70 + 60))
        self.assertEqual(item.boards_watch_limit(self.top / "none.yml"), 7200)
        self.assertGreater(item.boards_watch_limit(), 3 * 3600)

    def test_run_in_another_directory_is_kept_and_reported(self):
        elsewhere = self.top / "stream"
        elsewhere.mkdir()
        status, out = self.item("run", FIRST, "where", "--limit", "60",
                                "--cwd", str(elsewhere), "--",
                                sys.executable, "-c",
                                "import os; print(os.getcwd())")
        self.assertEqual(status, 0, out)
        directory = item.item_directory(FIRST) / "runs" / "where"
        subprocess.run([sys.executable,
                        str(item.ROOT / "scripts/run_logged.py"),
                        "--wait", str(directory), "--timeout", "60"],
                       check=True, stdout=subprocess.DEVNULL)
        self.assertIn(str(elsewhere.resolve()),
                      (directory / "command.log").read_text())
        self.assertEqual(item.load(FIRST)["runs"][0]["cwd"],
                         str(elsewhere.resolve()))
        status, out = self.item("resume", FIRST)
        self.assertIn("in %s" % elsewhere.resolve(), out)

    def test_passed_runs_move_the_phase_on(self):
        head = self.commit("work")
        self.state["gates"].append(self.gate(head, "software"))
        item.advance(self.state, head)
        self.assertEqual(self.state["phase"], "gate-passed")
        self.state["gates"].append(self.gate(head, "boards"))
        item.advance(self.state, head)
        self.assertEqual(self.state["phase"], "boards-passed")
        self.assertIn("promote", item.phase_step(self.state))

    def test_a_maintainer_item_is_not_promoted(self):
        self.item("start", SECOND)
        status, out = self.item("promote", SECOND)
        self.assertEqual(status, 2)
        self.assertIn("Promotion: maintainer", out)

    def test_finish_from_the_items_own_worktree(self):
        #  As an item's agent runs it: the script's checkout is the one
        #  it removes.
        status, out = self.item("--repo", str(self.worktree), "finish",
                                FIRST, "--unpromoted")
        self.assertEqual(status, 0, out)
        self.assertFalse(self.worktree.exists())
        self.assertEqual(git(self.clone, "branch", "--list",
                             self.state["branch"]), "")

    def test_finish_when_the_worktree_is_already_gone(self):
        #  Promotion lands the branch's head itself.
        git(self.worktree, "push", "-q", "origin", "HEAD:main")
        self.state["promoted"] = git(self.worktree, "rev-parse", "HEAD")
        self.state["gates"].append(
            self.gate(self.state["promoted"], "main"))
        item.save(self.state)
        git(self.clone, "worktree", "remove", str(self.worktree))
        saved = item.record_gates
        item.record_gates = lambda state, commit: (
            item.place(state), state)[1]
        try:
            status, out = self.item("finish", FIRST)
        finally:
            item.record_gates = saved
        self.assertEqual(status, 0, out)
        self.assertTrue((item.state_root() / item.DONE_DIRECTORY
                         / FIRST).is_dir())

    def promoted_then_followed(self, pushed):
        #  Promoted at HEAD, landed on main; then a follow-up commit on the
        #  item's branch, pushed or not, that main does not hold.
        landed = self.commit("work")
        git(self.worktree, "push", "-q", "origin", "HEAD:main")
        self.state["promoted"] = landed
        self.state["gates"].append(self.gate(landed, "main"))
        item.save(self.state)
        follow = self.commit("follow-up")
        if pushed:
            git(self.worktree, "push", "-q", "origin", "HEAD:" + self.state["branch"])
        saved = item.record_gates
        item.record_gates = lambda state, commit: (item.place(state), state)[1]
        self.addCleanup(setattr, item, "record_gates", saved)
        return follow

    def test_finish_keeps_a_branch_that_went_on_past_its_promotion(self):
        for pushed in (True, False):
            with self.subTest(pushed=pushed):
                if pushed is False:
                    self.tearDown()
                    self.setUp()
                follow = self.promoted_then_followed(pushed)
                status, out = self.item("finish", FIRST)
                self.assertEqual(status, 2, out)
                self.assertIn(follow[:12], out)
                self.assertIn("not in origin/main", out)
                self.assertTrue(self.worktree.exists())
                self.assertEqual(git(self.clone, "rev-parse", "refs/heads/"
                                     + self.state["branch"]), follow)
                remote = git(self.clone, "ls-remote", "--heads", "origin",
                             self.state["branch"])
                self.assertEqual(remote.split()[0] if remote else None,
                                 follow if pushed else None)
                #  Landed, it goes.
                git(self.worktree, "push", "-q", "origin", "HEAD:main")
                status, out = self.item("finish", FIRST)
                self.assertEqual(status, 0, out)
                self.assertFalse(self.worktree.exists())
                self.assertEqual(git(self.clone, "ls-remote", "--heads", "origin",
                                     self.state["branch"]), "")

    def test_finish_unpromoted_discards_a_branch_that_went_on(self):
        self.promoted_then_followed(True)
        status, out = self.item("finish", FIRST, "--unpromoted")
        self.assertEqual(status, 0, out)
        self.assertFalse(self.worktree.exists())
        self.assertEqual(git(self.clone, "ls-remote", "--heads", "origin",
                             self.state["branch"]), "")

    def test_finish_unpromoted_removes_worktree_and_branch(self):
        status, out = self.item("finish", FIRST)
        self.assertEqual(status, 2)
        self.assertIn("not promoted", out)
        self.archive.assert_not_called()
        status, out = self.item("finish", FIRST, "--unpromoted")
        self.archive.assert_called_once_with(FIRST, self.clone)
        self.assertEqual(status, 0, out)
        self.assertFalse(self.worktree.exists())
        self.assertEqual(git(self.clone, "branch", "--list",
                             self.state["branch"]), "")
        self.assertTrue((item.state_root() / item.DONE_DIRECTORY / FIRST
                         / "journal.md").exists())
        status, out = self.item("resume", FIRST)
        self.assertIn("is finished", out)


class Queue(Clone):
    """The promotion token: one holder, the others in line, in order."""

    def setUp(self):
        super().setUp()
        self.item("start", FIRST)
        self.item("start", SECOND)
        item.REPOSITORY[0] = self.clone

    def test_one_holder_and_a_line(self):
        self.assertEqual(item.take(FIRST, "test"), (True, None))
        taken, why = item.take(SECOND, "test")
        self.assertFalse(taken)
        self.assertIn("%s holds the promotion token" % FIRST, why)
        self.assertIn("queue --wait %s" % SECOND, why)
        status, out = self.item("status")
        self.assertIn("promotion token: %s since" % FIRST, out)
        self.assertIn("waiting: %s" % SECOND, out)
        self.assertTrue(item.release(FIRST, "test"))
        self.assertEqual(item.take(SECOND, "test"), (True, None))

    def test_a_queue_a_newer_copy_wrote_is_not_rewritten(self):
        item.take(FIRST, "test")
        path = item.state_root(self.clone) / item.QUEUE
        data = json.loads(path.read_text())
        self.assertEqual(data["schema"], item.QUEUE_SCHEMA)
        data["schema"] = item.QUEUE_SCHEMA + 1
        path.write_text(json.dumps(data))
        with self.assertRaises(item.Refused) as refused:
            item.take(SECOND, "test")
        self.assertIn("written by a newer scripts/item.py",
                      str(refused.exception))
        self.assertIn("run the newer copy", str(refused.exception))
        self.assertEqual(json.loads(path.read_text()), data)

    def test_the_line_keeps_its_order(self):
        self.item("start", THIRD, "--force")
        item.REPOSITORY[0] = self.clone
        item.take(FIRST, "test")
        item.take(SECOND, "test")
        item.release(FIRST, "test")
        taken, why = item.take(THIRD, "test")
        self.assertFalse(taken)
        self.assertIn("%s waits for the promotion token before %s"
                      % (SECOND, THIRD), why)
        self.assertEqual(item.take(SECOND, "test"), (True, None))

    def test_a_holder_this_clone_no_longer_runs_holds_nothing(self):
        item.take(FIRST, "test")
        status, out = self.item("finish", FIRST, "--unpromoted")
        self.assertEqual(status, 0, out)
        item.REPOSITORY[0] = self.clone
        self.assertEqual(item.take(SECOND, "test"), (True, None))

    def test_a_holder_whose_main_gate_ended_holds_nothing(self):
        item.take(FIRST, "test")
        asked = []
        saved = item.main_gate_ended
        item.main_gate_ended = lambda held, commit: asked.append(
            (held, commit)) or held == FIRST
        try:
            #  Not promoted under this hold: an earlier promotion's ended
            #  gate does not end it.
            self.assertFalse(item.take(SECOND, "test")[0])
            self.assertEqual(asked, [])
            item.mark_promoted(FIRST, "c0ffee")
            self.assertFalse(item.take(SECOND, "test", ask=False)[0])
            self.assertEqual(item.take(SECOND, "test"), (True, None))
            self.assertEqual(asked, [(FIRST, "c0ffee")])
        finally:
            item.main_gate_ended = saved

    def test_wait_returns_once_the_token_is_the_items(self):
        item.take(FIRST, "test")
        status, out = self.item("queue", "--wait", SECOND, "--timeout", "0")
        self.assertEqual(status, 124, out)
        self.assertIn("holds the promotion token", out)
        item.release(FIRST, "test")
        status, out = self.item("queue", "--wait", SECOND, "--timeout", "0")
        self.assertEqual(status, 0, out)
        status, out = self.item("queue")
        self.assertIn("promotion token: %s since" % SECOND, out)
        status, out = self.item("queue", "--release", SECOND)
        self.assertIn("released", out)


class GatedToken(Clone):
    """The token goes only to an item whose head passed its push gate."""

    def setUp(self):
        super().setUp()
        item.gated = self.saved_gated
        self.item("start", FIRST)
        self.item("start", SECOND)
        item.REPOSITORY[0] = self.clone

    def pass_gate(self, name):
        state = item.load(name)
        head = git(Path(state["worktree"]), "rev-parse", "HEAD")
        state["gates"].append({"run": 7, "commit": head, "tree": "t",
                               "kind": "software", "status": "completed",
                               "conclusion": "success"})
        item.save(state)

    def test_an_ungated_item_keeps_its_place_and_is_passed_over(self):
        taken, why = item.take(FIRST, "test", ask=False)
        self.assertFalse(taken)
        self.assertIn("%s's head has no passed push gate yet" % FIRST, why)
        self.assertIn("keeps its place", why)
        self.pass_gate(SECOND)
        self.assertEqual(item.take(SECOND, "test", ask=False), (True, None))
        status, out = self.item("queue")
        self.assertIn("promotion token: %s" % SECOND, out)
        self.assertIn("waiting: %s" % FIRST, out)
        item.release(SECOND, "test")
        self.pass_gate(FIRST)
        self.assertEqual(item.take(FIRST, "test", ask=False), (True, None))

    def test_a_gate_on_an_older_head_does_not_count(self):
        self.pass_gate(FIRST)
        worktree = Path(item.load(FIRST)["worktree"])
        (worktree / "later.txt").write_text("later\n")
        git(worktree, "add", "-A")
        git(worktree, "commit", "-q", "-m", "later")
        self.assertFalse(item.take(FIRST, "test", ask=False)[0])

    def test_work_that_is_no_item_is_not_held_to_it(self):
        self.assertEqual(item.take("sweep", "a sweep", session=True),
                         (True, None))

    def test_the_holder_keeps_the_token_over_its_merge(self):
        self.pass_gate(FIRST)
        self.assertEqual(item.take(FIRST, "test", ask=False), (True, None))
        worktree = Path(item.load(FIRST)["worktree"])
        (worktree / "merge.txt").write_text("merged\n")
        git(worktree, "add", "-A")
        git(worktree, "commit", "-q", "-m", "a merge's new head")
        self.assertEqual(item.take(FIRST, "test", ask=False), (True, None))


class MergeMain(Clone):
    """`merge-main` declares a merge explanatory only when reuse allows."""

    def setUp(self):
        super().setUp()
        self.item("start", FIRST)
        self.state = item.load(FIRST)
        self.worktree = Path(self.state["worktree"])
        (self.worktree / "work.txt").write_text("work\n")
        git(self.worktree, "add", "-A")
        git(self.worktree, "commit", "-q", "-m", "work")

    def on_main(self, path, text, message):
        target = self.clone / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", message)
        git(self.clone, "push", "-q", "origin", "main")
        return git(self.clone, "rev-parse", "HEAD")

    def merged_message(self):
        return git(self.worktree, "log", "-1", "--format=%B")

    def test_an_explanatory_main_makes_an_explanatory_merge(self):
        self.on_main("roadmap/questions/Q-0.md", "a question\n",
                     "Ask\n\n" + item.EXPLANATORY)
        status, out = self.item("merge-main", FIRST)
        self.assertEqual(status, 0, out)
        self.assertIn(item.EXPLANATORY, self.merged_message())
        self.assertIn("reuses the candidate's pass", out)
        self.assertEqual(len(git(self.worktree, "log", "-1",
                                 "--format=%P").split()), 2)
        self.assertEqual(item.take(FIRST, "again"), (True, None))
        status, out = self.item("merge-main", FIRST)
        self.assertIn("nothing to merge", out)

    def test_an_undeclared_commit_makes_a_new_tree(self):
        brought = self.on_main("roadmap/questions/Q-0.md", "a question\n",
                               "Ask")
        status, out = self.item("merge-main", FIRST)
        self.assertEqual(status, 0, out)
        self.assertNotIn(item.EXPLANATORY, self.merged_message())
        self.assertIn("commits from main without", out)
        self.assertIn(brought[:12], out)

    def test_a_declared_change_outside_the_set_makes_a_new_tree(self):
        self.on_main("spec.md", "D41 changed.\n",
                     "Change\n\n" + item.EXPLANATORY)
        status, out = self.item("merge-main", FIRST)
        self.assertEqual(status, 0, out)
        self.assertNotIn(item.EXPLANATORY, self.merged_message())
        self.assertIn("paths outside the explanatory set differ: spec.md",
                      out)

    def test_a_conflict_stops_and_keeps_the_token(self):
        self.on_main("work.txt", "other\n", "Clash\n\n" + item.EXPLANATORY)
        status, out = self.item("merge-main", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("conflicts in work.txt", out)
        item.REPOSITORY[0] = self.clone
        self.assertFalse(item.take(SECOND, "test")[0])
        git(self.worktree, "merge", "--abort")

    def test_a_held_token_refuses_the_merge(self):
        self.item("start", SECOND)
        item.REPOSITORY[0] = self.clone
        item.take(SECOND, "test")
        self.on_main("roadmap/questions/Q-0.md", "q\n", "Ask")
        head = git(self.worktree, "rev-parse", "HEAD")
        status, out = self.item("merge-main", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("%s holds the promotion token" % SECOND, out)
        self.assertIn("`item.py merge-main %s --no-queue`" % FIRST, out)
        self.assertEqual(git(self.worktree, "rev-parse", "HEAD"), head)

    def test_boards_refuse_a_head_main_is_not_an_ancestor_of(self):
        git(self.worktree, "push", "-q", "origin", self.state["branch"])
        self.on_main("roadmap/questions/Q-0.md", "q\n", "Ask")
        status, out = self.item("boards", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("merge-main %s" % FIRST, out)
        self.assertIn("--unmerged", out)

    def test_push_refuses_stale_citations(self):
        (self.worktree / "check.py").write_text(
            "def citations_dump():\n    return 'fresh'\n"
            "def regenerating(path):\n    return 'the regeneration'\n")
        (self.worktree / "citations.txt").write_text("stale")
        git(self.worktree, "add", "-A")
        git(self.worktree, "commit", "-q", "-m", "citations")
        status, out = self.item("push", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("citations.txt is stale", out)
        self.assertIn("the regeneration", out)
        self.assertIsNone(git_or_none(self.worktree, "rev-parse",
                                      "origin/" + self.state["branch"]))
        (self.worktree / "citations.txt").write_text("fresh")
        git(self.worktree, "commit", "-q", "-am", "regenerated")
        saved = item.runs_of
        item.runs_of = lambda commit: []
        try:
            status, out = self.item("push", FIRST)
        finally:
            item.runs_of = saved
        self.assertEqual(status, 0, out)
        self.assertIn("no gate run for", out)
        self.assertEqual(git(self.worktree, "rev-parse", "HEAD"),
                         git(self.worktree, "rev-parse",
                             "origin/" + self.state["branch"]))


    def fake_check(self, ages=(), whole=0):
        """A check.py whose age check refuses AGES and whose whole run
        exits WHOLE."""
        (self.worktree / "check.py").write_text(
            "import sys\nROOT = '.'\n"
            "def register_ages(root):\n    return {}\n"
            "def register_age_problems(root, ages):\n"
            "    return %r\n"
            "if __name__ == '__main__':\n"
            "    print('roadmap/register/SR-1.md:1: the whole check refused')\n"
            "    sys.exit(%d)\n" % (list(ages), whole))
        git(self.worktree, "add", "-A")
        git(self.worktree, "commit", "-q", "-m", "a check")

    def test_push_runs_the_whole_check_over_a_changed_roadmap(self):
        #  The item's start changed ROADMAP.md, so the whole check runs.
        self.fake_check(whole=1)
        status, out = self.item("push", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("`python3 check.py` refuses this tree", out)
        self.assertIn("the whole check refused", out)
        record, = local_selection.run_records(self.worktree)
        self.assertEqual(record["lanes"], ["documents"])
        self.assertEqual(record["exit_status"], 1)
        self.assertIn("nothing was pushed", out)
        self.assertIsNone(git_or_none(self.worktree, "rev-parse",
                                      "origin/" + self.state["branch"]))

    def test_merge_main_names_a_row_the_merge_aged(self):
        self.fake_check(ages=[("roadmap/register/SR-1.md", 1,
                               "SR-1 has stood open through 11 items")])
        self.on_main("roadmap/questions/Q-0.md", "q\n",
                     "Ask\n\n" + item.EXPLANATORY)
        status, out = self.item("merge-main", FIRST)
        self.assertEqual(status, 1, out)
        self.assertIn("the register's age check refuses this tree", out)
        self.assertIn("SR-1 has stood open", out)
        self.assertIn("`item.py push %s` refuses" % FIRST, out)

    def test_merge_main_merges_a_named_branch_without_the_token(self):
        self.item("start", SECOND)
        git(self.clone, "checkout", "-q", "-b", "w", "origin/main")
        (self.clone / "roadmap").mkdir(exist_ok=True)
        (self.clone / "roadmap" / "window.md").write_text("window\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "Window\n\n" + item.EXPLANATORY)
        git(self.clone, "push", "-q", "origin", "w:r9-integration")
        git(self.clone, "checkout", "-q", "main")
        status, out = self.item("merge-main", FIRST, "--branch",
                                "r9-integration")
        self.assertEqual(status, 0, out)
        self.assertIn("merged origin/r9-integration", out)
        self.assertIn(item.EXPLANATORY, self.merged_message())
        self.assertTrue((self.worktree / "roadmap" / "window.md").exists())
        item.REPOSITORY[0] = self.clone
        self.assertEqual(item.take(SECOND, "test"), (True, None))
        status, out = self.item("merge-main", FIRST, "--branch", "absent")
        self.assertEqual(status, 2, out)
        self.assertIn("no branch origin/absent", out)


class GateListing(Promote):
    def test_main_listing_names_branches_and_main_not_started(self):
        head = self.commit("work")
        self.state["promoted"] = head
        item.save(self.state)
        saved = item.runs_of
        item.runs_of = lambda commit: [{
            "databaseId": 7, "event": "push",
            "headBranch": self.state["branch"], "status": "completed",
            "conclusion": "success", "displayTitle": "work", "attempt": 1}]
        try:
            status, out = self.item("gate", FIRST, "--main")
        finally:
            item.runs_of = saved
        self.assertEqual(status, 0, out)
        self.assertIn("run 7  software %s (push)" % self.state["branch"],
                      out)
        self.assertIn("main's own push gate on %s has not started yet"
                      % head[:12], out)

class Timing(Promote):
    """A boards run that failed in timing alone is re-run, not dispatched."""

    def boards_run(self, head):
        git(self.worktree, "push", "-q", "origin", self.state["branch"])
        entry = dict(self.gate(head, "boards"), conclusion="failure",
                     attempt=1)
        self.state["gates"].append(entry)
        item.save(self.state)
        return entry

    def rerun(self, kind):
        asked = []
        saved = item.record_gates, item.failure_of, item.rerun_failed_jobs
        item.record_gates = lambda state, commit: state
        item.failure_of = lambda run: kind
        item.rerun_failed_jobs = asked.append
        try:
            status, out = self.item("boards", FIRST, "--rerun-failed")
        finally:
            item.record_gates, item.failure_of, item.rerun_failed_jobs = saved
        return status, out, asked

    def test_a_timing_failure_reruns_its_failed_jobs(self):
        entry = self.boards_run(self.commit("work"))
        status, out, asked = self.rerun("timing")
        self.assertEqual(status, 0, out)
        self.assertEqual(asked, [entry["run"]])
        self.assertIn("attempt 2", out)

    def test_a_board_failure_is_not_rerun(self):
        self.boards_run(self.commit("work"))
        for kind in ("jobs", "aggregate"):
            with self.subTest(kind=kind):
                status, out, asked = self.rerun(kind)
                self.assertEqual(status, 2, out)
                self.assertEqual(asked, [])
                self.assertIn("did not fail in timing alone", out)

    def boards_beside(self, listed, *extra):
        """`item.py boards` with LISTED as GitHub's runs of the head; the
        dispatches it asked for, and its status and output."""
        head = getattr(self, "head", None) or self.commit("work")
        self.head = head
        git(self.worktree, "push", "-q", "origin", self.state["branch"])
        asked, real = [], item.subprocess.run

        def run(command, *arguments, **options):
            if command[0] == "gh":
                asked.append(command)
                return item.subprocess.CompletedProcess(
                    command, 1, "", "refused by the test")
            return real(command, *arguments, **options)
        saved = item.runs_of, item.record_gates, item.subprocess.run
        item.runs_of = lambda commit: [dict(found, headBranch=self.state[
            "branch"]) for found in listed]
        item.record_gates = lambda state, commit: state
        item.subprocess.run = run
        try:
            status, out = self.item("boards", FIRST, *extra)
        finally:
            item.runs_of, item.record_gates, item.subprocess.run = saved
        return head, asked, status, out

    def test_a_queued_boards_run_is_followed_not_dispatched_again(self):
        queued = {"databaseId": 9, "event": "workflow_dispatch",
                  "status": "queued", "conclusion": "",
                  "displayTitle": "gate (boards)", "attempt": 1}
        head, asked, status, out = self.boards_beside([queued])
        self.assertEqual(status, 0, out)
        self.assertEqual(asked, [])
        self.assertIn("boards run 9 on %s is queued: followed, not"
                      " dispatched again" % head[:12], out)

    def test_a_passed_boards_run_is_named_not_dispatched_again(self):
        passed = {"databaseId": 9, "event": "workflow_dispatch",
                  "status": "completed", "conclusion": "success",
                  "displayTitle": "gate (boards)", "attempt": 1}
        _, asked, status, out = self.boards_beside([passed])
        self.assertEqual(status, 0, out)
        self.assertEqual(asked, [])
        self.assertIn("boards run 9 on", out)
        self.assertIn("passed: not dispatched again", out)

    def test_again_or_a_failed_boards_run_dispatches(self):
        failed = {"databaseId": 9, "event": "workflow_dispatch",
                  "status": "completed", "conclusion": "failure",
                  "displayTitle": "gate (boards)", "attempt": 1}
        queued = dict(failed, status="queued", conclusion="")
        for listed, extra in (([failed], ()), ([queued], ("--again",))):
            with self.subTest(extra=extra):
                _, asked, status, out = self.boards_beside(listed, *extra)
                self.assertEqual(len(asked), 1, out)
                self.assertEqual(asked[0][:3], ["gh", "workflow", "run"])
                self.assertIn("refused by the test", out)

    def test_a_timing_failure_reads_as_timing(self):
        entry = dict(self.gate(self.commit("work"), "boards"),
                     conclusion="failure", failed="timing")
        self.state["gates"].append(entry)
        text = "\n".join(item.describe(self.state))
        self.assertIn("timing only, every board leg passed", text)
        self.assertIn("boards %s --rerun-failed" % FIRST, text)


WINDOW_BRANCH = "r0-integration"


class Window(Clone):
    """A phase's breaking window: its items land on its integration
    branch, not on main."""

    def setUp(self):
        super().setUp()
        text = (self.clone / "ROADMAP.md").read_text().replace(
            "## R0 — A phase\n", "## R0 — A phase\n\nWindow: %s\n"
            % WINDOW_BRANCH)
        (self.clone / "ROADMAP.md").write_text(text)
        git(self.clone, "commit", "-q", "-am", "the window")
        git(self.clone, "push", "-q", "origin",
            "main:refs/heads/" + WINDOW_BRANCH)
        #  Main moves on without the window.
        (self.clone / "main.txt").write_text("main\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "on main")
        git(self.clone, "push", "-q", "origin", "main")
        self.window = git(self.clone, "rev-parse", "origin/" + WINDOW_BRANCH)

    def started(self):
        status, out = self.item("start", FIRST)
        self.assertEqual(status, 0, out)
        state = item.load(FIRST)
        worktree = Path(state["worktree"])
        (worktree / "work.txt").write_text("work\n")
        git(worktree, "add", "-A")
        git(worktree, "commit", "-q", "-m", "work")
        return state, worktree, out

    def offline(self, passed=True):
        """GitHub as a listing would give it: the head's push gate passed
        or not, and nothing else running."""
        saved = (item.record_gates, item.complete_listing, item.gh,
                 item.unrecorded_figures, item.unagreed)
        def record(state, commit):
            if passed and not any(entry["commit"] == commit
                                  for entry in state["gates"]):
                state["gates"].append({
                    "run": 1, "commit": commit, "kind": "software",
                    "tree": git(state["worktree"], "rev-parse",
                                commit + "^{tree}"),
                    "status": "completed", "conclusion": "success"})
            return state
        item.record_gates = record
        item.complete_listing = lambda run: None
        item.gh = lambda *arguments: []
        item.unrecorded_figures = lambda run: {}
        item.unagreed = lambda run: None
        self.addCleanup(lambda: (
            setattr(item, "record_gates", saved[0]),
            setattr(item, "complete_listing", saved[1]),
            setattr(item, "gh", saved[2]),
            setattr(item, "unrecorded_figures", saved[3]),
            setattr(item, "unagreed", saved[4])))

    def test_start_branches_from_the_window_and_says_so(self):
        state, worktree, out = self.started()
        self.assertEqual(state["target"], WINDOW_BRANCH)
        self.assertEqual(state["base"], self.window)
        self.assertIn("lands on %s" % WINDOW_BRANCH, out)
        brief = (item.item_directory(FIRST) / "brief.md").read_text()
        self.assertIn("merges it with others onto %s" % WINDOW_BRANCH,
                      brief)
        self.assertFalse((worktree / "main.txt").exists())

    def test_promote_lands_on_the_window_without_boards(self):
        state, worktree, _ = self.started()
        self.offline()
        status, out = self.item("promote", FIRST, "--partial")
        self.assertEqual(status, 2, out)
        self.assertIn("HEAD is not the branch's pushed head", out)
        status, out = self.item("push", FIRST)
        self.assertEqual(status, 0, out)
        status, out = self.item("promote", FIRST, "--partial")
        self.assertEqual(status, 0, out)
        head = git(worktree, "rev-parse", "HEAD")
        self.assertEqual(git(self.clone, "ls-remote", "origin",
                             WINDOW_BRANCH).split()[0], head)
        self.assertNotEqual(git(self.clone, "ls-remote", "origin",
                                "refs/heads/main").split()[0], head)
        #  The window's token is given up at the landing, and main's was
        #  never taken.
        self.assertEqual(item.take(SECOND, "test", target=WINDOW_BRANCH),
                         (True, None))
        self.assertEqual(item.take(SECOND, "test"), (True, None))
        self.assertIn("`item.py finish %s`" % FIRST,
                      item.next_step(item.load(FIRST)))
        status, out = self.item("finish", FIRST)
        self.assertEqual(status, 0, out)
        self.assertFalse(worktree.exists())

    def test_merge_main_merges_the_window(self):
        state, worktree, _ = self.started()
        git(self.clone, "fetch", "-q", "origin")
        git(self.clone, "checkout", "-q", "-b", "w", "origin/" + WINDOW_BRANCH)
        (self.clone / "sibling.txt").write_text("a sibling landed\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "sibling")
        git(self.clone, "push", "-q", "origin", "w:" + WINDOW_BRANCH)
        status, out = self.item("merge-main", FIRST)
        self.assertEqual(status, 0, out)
        self.assertIn("merged origin/%s" % WINDOW_BRANCH, out)
        self.assertTrue((worktree / "sibling.txt").exists())
        self.assertFalse((worktree / "main.txt").exists())

    def test_a_state_from_before_windows_reads_its_roadmap(self):
        state, worktree, _ = self.started()
        del state["target"]
        item.save(state)
        self.assertEqual(item.target_of(item.load(FIRST)), WINDOW_BRANCH)

    def test_finish_takes_a_head_landed_by_hand(self):
        state, worktree, _ = self.started()
        status, out = self.item("finish", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("neither origin/%s nor origin/main" % WINDOW_BRANCH, out)
        git(worktree, "push", "-q", "origin", "HEAD:" + WINDOW_BRANCH)
        status, out = self.item("finish", FIRST)
        self.assertEqual(status, 0, out)
        journal = (item.state_root() / item.DONE_DIRECTORY / FIRST
                   / "journal.md").read_text()
        self.assertIn("its head is in %s" % WINDOW_BRANCH, journal)


class SessionToken(Clone):
    def test_work_that_is_no_item_takes_and_releases_the_token(self):
        self.item("start", FIRST)
        status, out = self.item("queue", "--take", "sweep", "--why",
                                "a register sweep")
        self.assertEqual(status, 0, out)
        taken, why = item.take(FIRST, "test")
        self.assertFalse(taken)
        self.assertIn("until it releases it", why)
        #  Not dropped for want of an item's state.
        status, out = self.item("queue")
        self.assertIn("promotion token: sweep since", out)
        #  An item, or a batch, of this clone takes it as an item does,
        #  put in line behind the holder.
        status, out = self.item("queue", "--take", FIRST)
        self.assertEqual(status, 1, out)
        self.assertIn("number 1 in line", out)
        status, out = self.item("queue", "--release", "sweep")
        self.assertIn("released", out)
        self.assertEqual(item.take(FIRST, "test"), (True, None))


    def test_work_that_is_no_item_waits_in_line(self):
        self.item("start", FIRST)
        self.item("start", SECOND)
        item.REPOSITORY[0] = self.clone
        item.take(FIRST, "test")
        status, out = self.item("queue", "--take", "sweep", "--why", "sweep")
        self.assertEqual(status, 1, out)
        self.assertIn("sweep is number 1 in line", out)
        self.assertIn("queue --wait sweep --why", out)
        taken, why = item.take(SECOND, "test")
        self.assertFalse(taken)
        self.assertIn("%s is number 2 in line" % SECOND, why)
        item.release(FIRST, "test")
        taken, why = item.take(SECOND, "test")
        self.assertIn("sweep waits for the promotion token before %s"
                      % SECOND, why)
        status, out = self.item("queue", "--wait", "nobody")
        self.assertEqual(status, 2, out)
        self.assertIn("--why TEXT", out)
        status, out = self.item("queue", "--wait", "sweep", "--why", "sweep",
                                "--timeout", "0")
        self.assertEqual(status, 0, out)
        self.assertIn("until `item.py queue --release sweep`", out)
        self.item("queue", "--release", "sweep")
        self.assertEqual(item.take(SECOND, "test"), (True, None))

    def test_a_session_that_stopped_asking_leaves_the_line(self):
        self.item("start", FIRST)
        self.item("start", SECOND)
        item.REPOSITORY[0] = self.clone
        item.take(FIRST, "test")
        self.assertFalse(item.take("sweep", "x", session=True)[0])
        saved = item.SESSION_LINE
        item.SESSION_LINE = -1
        try:
            taken, why = item.take(SECOND, "test")
        finally:
            item.SESSION_LINE = saved
        self.assertIn("%s is number 1 in line" % SECOND, why)

class Clashes(Clone):
    def test_a_merged_branch_that_took_a_reserved_number_is_named(self):
        self.item("start", FIRST)
        state = item.load(FIRST)
        low = state["reserved"]["D"][0]
        sr = state["reserved"]["SR"][0]
        (self.clone / "spec.md").write_text("D41, D42 and D%d.\n" % low)
        rows = self.clone / "roadmap/register"
        rows.mkdir(parents=True)
        (rows / ("SR-%d.md" % sr)).write_text("a row\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "taken outside the item")
        git(self.clone, "push", "-q", "origin", "main")
        git(state["worktree"], "fetch", "-q", "origin")
        said = item.reserved_clashes(state, "origin/main")
        self.assertEqual(len(said), 2, said)
        self.assertIn("D%d of %s's reserved block" % (low, FIRST), said[0])
        self.assertIn("SR-%d" % sr, said[1])


def git_or_none(root, *arguments):
    result = subprocess.run(["git", *arguments], cwd=root, env=environment(),
                            text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    return result.stdout.strip() if result.returncode == 0 else None


class History(Clone):
    def test_every_change_of_holder_and_line_is_kept(self):
        self.item("start", FIRST)
        item.REPOSITORY[0] = self.clone
        self.assertEqual(item.take(FIRST, "test"), (True, None))
        self.assertFalse(item.take("sweep", "a sweep", session=True)[0])
        item.mark_promoted(FIRST, "c0ffee")
        item.release(FIRST, "test")
        self.assertEqual(item.take("sweep", "a sweep", session=True),
                         (True, None))
        path = item.state_root() / ("queue" + item.HISTORY)
        events = [(entry["event"], entry["name"]) for entry in map(
            json.loads, path.read_text().splitlines())]
        self.assertEqual(events, [
            ("taken", FIRST), ("joined line", "sweep"),
            ("promoted", FIRST), ("released", FIRST),
            ("taken", "sweep"), ("left line", "sweep")])


class Verdict(Promote):
    """Main's token and finish wait end at the aggregate's verdict."""

    def main_run(self, verdict):
        head = self.commit("work")
        self.state["promoted"] = head
        self.state["phase"] = "promoted"
        item.save(self.state)
        item.take(FIRST, "test")
        item.mark_promoted(FIRST, head)
        item.verdict_of = lambda run: verdict
        saved = item.runs_of
        item.runs_of = lambda commit: [{
            "databaseId": 9, "event": "push", "headBranch": "main",
            "status": "in_progress", "conclusion": "",
            "displayTitle": "work", "attempt": 1}]
        self.addCleanup(setattr, item, "runs_of", saved)
        return head

    def test_a_passed_verdict_releases_the_token_and_passes_main(self):
        self.main_run("success")
        status, out = self.item("gate", FIRST, "--main")
        self.assertEqual(status, 0, out)
        self.assertIn("has its verdict: the promotion token is released",
                      out)
        self.assertIn("the cache jobs after it are still running", out)
        self.assertEqual(item.load(FIRST)["phase"], "main-passed")
        status, out = self.item("queue")
        self.assertIn("promotion token: free", out)

    def test_no_verdict_yet_holds_the_token(self):
        self.main_run(None)
        status, out = self.item("gate", FIRST, "--main")
        self.assertNotIn("released", out)
        status, out = self.item("queue")
        self.assertIn("promotion token: %s" % FIRST, out)

    def test_main_passed_reads_the_verdict_or_the_run(self):
        self.assertTrue(item.main_passed({"kind": "main",
                                          "verdict": "success",
                                          "conclusion": "failure"}))
        self.assertFalse(item.main_passed({"kind": "main",
                                           "verdict": "failure",
                                           "conclusion": ""}))
        self.assertTrue(item.main_passed({"kind": "main",
                                          "conclusion": "success"}))
        self.assertFalse(item.main_passed({"kind": "software",
                                           "conclusion": "success"}))


ACCEPTING = """# Q-0 — May it be slower?

Asked by %s on 2026-01-01.

Why.

**Options:**

1. yes
2. no

**Recommendation:** yes

**Default until answered:** not promoted

**What waits on the answer:** the batch

**Answer (2026-01-02, the maintainer):** yes.

**Accepted timing:**

| target | workload | levels | objectives | at most |
|---|---|---|---|---|
| linux-x86-64 | linalg | x86-64-v1, x86-64-v2 | none | 1.25 |
"""


class AcceptedTiming(Promote):
    """A boards run failed only in timing the maintainer accepted, pair by
    pair in an answered question, stands in for a passed one."""

    TOLERANCE = 0.10

    def setUp(self):
        super().setUp()
        self.base = git(self.worktree, "rev-parse", "HEAD")
        noise = self.worktree / "compiler/tests/measure/noise"
        noise.mkdir(parents=True)
        (noise / "wall.json").write_text(json.dumps(
            {"tolerance": {"ubuntu-24.04": self.TOLERANCE}}))
        self.accept(ACCEPTING % FIRST)

    def accept(self, text):
        questions = self.worktree / "roadmap/questions"
        questions.mkdir(parents=True, exist_ok=True)
        (questions / "Q-0.md").write_text(text)
        git(self.worktree, "add", "-A")
        git(self.worktree, "commit", "-q", "-m", "accepted")
        self.head = git(self.worktree, "rev-parse", "HEAD")

    def judge(self, figures, jobs=None, base=None):
        """timing_accepted on boards run 9 whose x86-64 timing job kept
        FIGURES, {name: figure}, the run's jobs JOBS."""
        if jobs is None:
            jobs = [
                {"name": "board-bundles", "conclusion": "success"},
                {"name": "board-rp2040", "conclusion": "success"},
                {"name": "measure-time-linux-arm64", "conclusion": "success"},
                {"name": "measure-time-linux-x86-64", "conclusion": "failure"},
                {"name": "gate", "conclusion": "failure", "steps": [
                    {"name": "Set up job", "conclusion": "success"},
                    {"name": item.VERDICT_STEP + ", or was skipped",
                     "conclusion": "failure"},
                    {"name": "Every port's cycles", "conclusion": "success"}]}]
        result = {"runner": {"label": "ubuntu-24.04"},
                  "targets": {"linux-x86-64": figures}}
        saved = (item.timing_jobs, item.timing_figures, item.landing_base,
                 item.timing_verdict)
        item.timing_jobs = lambda run: jobs
        item.timing_figures = lambda run, name: result
        item.landing_base = lambda target, worktree: base or self.base
        item.timing_verdict = lambda jobs: getattr(self, "verdict", [
            "measure-time is failure, not success: timing evidence"])
        try:
            return item.timing_accepted(self.state, self.head, 9)
        finally:
            (item.timing_jobs, item.timing_figures, item.landing_base,
             item.timing_verdict) = saved

    def test_a_verdict_that_found_more_than_timing_accepts_nothing(self):
        """V6-07: a run whose aggregate failed in its verdict step is
        timing alone only when that verdict names the timing jobs alone."""
        figures = {"x86-64-v1/none-off/linalg": self.slower(1.2)}
        self.assertEqual(self.judge(figures)[1], [])
        for verdict in (["measure-time is failure, not success",
                         "board-esp32: no evidence: physical evidence missing"
                         " is not a pass"], None):
            with self.subTest(verdict=verdict):
                self.verdict = verdict
                accepted, problems = self.judge(figures)
                self.assertEqual(accepted, [])
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("did not fail in timing alone", problems[0])
                if verdict:
                    self.assertIn("board-esp32: no evidence", problems[0])

    @staticmethod
    def slower(ratio, **more):
        return dict({"candidate": ratio, "base": 1.0, "ratio": ratio}, **more)

    def test_the_named_pairs_within_their_ratio_are_accepted(self):
        accepted, problems = self.judge({
            "x86-64-v1/none-off/linalg": self.slower(1.2),
            "x86-64-v2/none-all/linalg": self.slower(1.25),
            "x86-64-v1/speed-off/linalg": self.slower(1.05),
            "x86-64-v1/size-off/other": self.slower(
                1.4, placement={"instructions": 5})})
        self.assertEqual(problems, [])
        self.assertEqual(len(accepted), 2, accepted)
        self.assertIn("accepted by Q-0 up to 1.25", accepted[0])

    def test_a_pair_no_row_names_or_past_its_ratio_is_refused(self):
        _, problems = self.judge({
            "x86-64-v3/none-off/linalg": self.slower(1.2),
            "x86-64-v1/size-off/linalg": self.slower(1.2),
            "x86-64-v1/none-off/linalg": self.slower(1.3)})
        self.assertEqual(len(problems), 3, problems)
        self.assertIn("x86-64-v3/none-off/linalg", problems[2])
        self.assertIn("no Accepted timing row", problems[2])
        self.assertIn("x86-64-v1/size-off/linalg", problems[1])
        self.assertIn("past the 1.25 Q-0 accepts", problems[0])

    def test_a_pair_whose_base_moved_is_re_run_not_accepted(self):
        _, problems = self.judge({"x86-64-v1/none-off/linalg": self.slower(
            1.2, base_moved="the base's image took longer")})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("NOISE", problems[0])
        self.assertIn("--rerun-failed", problems[0])

    def test_a_row_the_landing_base_holds_accepts_nothing_again(self):
        #  The row counted for the change that brought it; a later
        #  slowdown of the same pairs is a new question.
        _, problems = self.judge({"x86-64-v1/none-off/linalg":
                                  self.slower(1.2)}, base=self.head)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no Accepted timing row new to this", problems[0])

    def test_a_table_without_the_maintainers_answer_accepts_nothing(self):
        self.accept(ACCEPTING.replace("**Answer (2026-01-02, the"
                                      " maintainer):** yes.\n\n", "") % FIRST)
        _, problems = self.judge({"x86-64-v1/none-off/linalg":
                                  self.slower(1.2)})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no answer of the maintainer's", problems[0])

    def test_a_shards_figures_are_its_artifacts(self):
        #  gate.yml names a shard's job `measure-time-T (K/N)` and its
        #  artifact `measure-time-T-K`; batch 24's promotion looked for
        #  the job's name and found no artifact.
        self.assertEqual(item.timing_artifact(
            "measure-time-linux-x86-64 (3/6)"), "measure-time-linux-x86-64-3")
        self.assertEqual(item.timing_artifact("measure-time-darwin-arm64"),
                         "measure-time-darwin-arm64")
        workflow = (Path(__file__).resolve().parents[2]
                    / ".github/workflows/gate.yml").read_text()
        self.assertIn("name: measure-time-${{ matrix.target }}"
                      " (${{ matrix.shard }}/${{ matrix.shards }})", workflow)
        self.assertIn("name: measure-time-${{ matrix.target }}"
                      "-${{ matrix.shard }}\n", workflow)

    def test_a_malformed_table_is_named(self):
        for wrong, said in (("| 1.25 |", "| 1.0 |"),
                            ("| target |", "| port |")):
            text = (ACCEPTING % FIRST).replace(wrong, said)
            with self.assertRaises(item.Unreadable):
                item.accepted_in("Q-0.md", text)
        self.assertEqual(item.accepted_in("Q-0.md", "# Q-0 — No?\n"), {})
        self.assertEqual(sorted(item.accepted_in("Q-0.md", ACCEPTING % FIRST)),
                         [("linux-x86-64", "linalg", "x86-64-v1", "none"),
                          ("linux-x86-64", "linalg", "x86-64-v2", "none")])

    def test_any_other_failure_is_refused(self):
        figures = {"x86-64-v1/none-off/linalg": self.slower(1.2)}
        _, control = self.judge(figures)
        self.assertEqual(control, [])
        jobs = [{"name": "board-bundles", "conclusion": "success"},
                {"name": "measure-time-linux-x86-64", "conclusion": "failure"},
                {"name": "gate", "conclusion": "failure", "steps": [
                    {"name": item.VERDICT_STEP, "conclusion": "failure"},
                    {"name": "Every port's cycles", "conclusion": "failure"}]}]
        _, problems = self.judge(figures, jobs)
        self.assertIn("not only in its verdict", problems[0])
        jobs[1]["conclusion"] = "cancelled"
        jobs[2]["steps"].pop()
        _, problems = self.judge(figures, jobs)
        self.assertIn("ended cancelled", problems[0])
        jobs[1]["conclusion"] = "failure"
        jobs[0]["conclusion"] = "failure"
        _, problems = self.judge(figures, jobs)
        self.assertIn("did not fail in timing alone", problems[0])

    def test_evidence_takes_an_accepted_boards_run(self):
        self.state["gates"].append(self.gate(self.head, "software"))
        boards = self.gate(self.head, "boards")
        boards.update(conclusion="failure", failed="timing")
        self.state["gates"].append(boards)
        saved = item.timing_accepted
        verdicts = {}
        item.timing_accepted = lambda state, commit, run: verdicts[run]
        try:
            verdicts[2] = (["a pair, accepted by Q-0 up to 1.25"], [])
            self.assertEqual(self.problems(self.head), [])
            self.assertEqual(self.state["accepted_timing"]["run"], 2)
            verdicts[2] = ([], ["a pair: no Accepted timing row"])
            problems = self.problems(self.head)
            self.assertEqual(len(problems), 1, problems)
            self.assertIn("boards run 2 failed in timing", problems[0])
            self.assertNotIn("accepted_timing", self.state)
            boards["failed"] = "jobs"
            problems = self.problems(self.head)
            self.assertIn("no passed boards dispatch", problems[0])
        finally:
            item.timing_accepted = saved


class PrePush(Promote):
    """The cheap checks a push's paths select, run before it."""

    def change(self, path, text="x\n", message="change"):
        target = self.worktree / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        git(self.worktree, "add", "-A")
        git(self.worktree, "commit", "-q", "-m", message)

    def selected(self, since):
        return [check[1] for check in item.prepush_checks(
            str(self.worktree), since)]

    def test_the_whole_change_checks_run_when_the_checkout_has_them(self):
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("notes.txt")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(self.selected(base), [])
        self.assertIn("no scripts/firmware_limits.py", out.getvalue())
        self.assertIn("no --uncovered", out.getvalue())
        self.assertEqual(self.selected(None), [])
        self.change(item.FIRMWARE_LIMITS)
        self.change(item.LOCAL_SELECTION, "parser.add('--uncovered')\n")
        checks = self.selected(base)
        self.assertEqual(checks[-2][1:], [item.FIRMWARE_LIMITS,
                                          "--base=" + base])
        self.assertEqual(checks[-1], [item.DEV_TEST_COMMAND, "--base=" + base,
                                      "--uncovered"])

    def test_a_reported_check_prints_its_finding_and_refuses_nothing(self):
        finding = [sys.executable, "-c",
                   "print('uncovered: a.txt'); raise SystemExit(1)"]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            item.run_prepush(FIRST, str(self.worktree), [
                ("the uncovered paths", finding, item.REPORTED),
                ("a passing check", [sys.executable, "-c", "pass"])])
        self.assertIn("reported, not refused (exit 1)", out.getvalue())
        self.assertIn("uncovered: a.txt", out.getvalue())
        #  Control: the same finding in a refusing check stops the push.
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(item.Refused) as refused:
                item.run_prepush(FIRST, str(self.worktree), [
                    ("the firmware limits", finding)])
        self.assertIn("the pre-push check of the firmware limits failed",
                      str(refused.exception))
        #  The whole-change entries: the limits refuse, the paths report.
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change(item.FIRMWARE_LIMITS)
        self.change(item.LOCAL_SELECTION, "parser.add('--uncovered')\n")
        checks = item.base_checks(str(self.worktree), base)
        self.assertEqual([list(check[2:]) for check in checks],
                         [[], [item.REPORTED]])

    def test_a_new_library_module_selects_its_checks(self):
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("core/new.ldn")
        checks = self.selected(base)
        self.assertEqual(checks[0], [
            "./scripts/dev-test.sh", "--case=" + item.FORMAT_CASE,
            "--suite=lowering", "--case=" + item.RECORDED_CASE,
            "--case=" + item.CLOSURE_CASE])
        self.assertEqual(checks[1][1:], ["scripts/script_tests.py",
                                         "test_library_docs"])
        self.assertEqual(len(checks), 2)
        self.assertIn("measured sizes", item.baseline_warning(
            str(self.worktree), base))

    def test_recorded_figures_move_no_image(self):
        #  A figures commit changes the baselines and the roadmap,
        #  and the note said the sizes might move.
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("compiler/tests/measure/baselines/size.json")
        self.change("compiler/tests/registers.md")
        self.assertIsNone(item.baseline_warning(str(self.worktree), base))
        self.change("compiler/tests/measure/entry.ldn")
        self.assertIn("measured sizes", item.baseline_warning(
            str(self.worktree), base))

    def test_a_new_fixture_selects_the_corpus_layout(self):
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("compiler/tests/fixtures/positive/new/main.ldn")
        self.assertEqual(self.selected(base)[0], [
            "./scripts/dev-test.sh", "--case=" + item.FORMAT_CASE,
            "--case=" + item.CORPUS_CASE, "--suite=lowering"])

    def test_a_changed_fixture_source_selects_the_corpus_layout(self):
        #  random-distributions' source was changed, not added, and seven
        #  gate jobs failed on its layout.
        self.change("compiler/tests/fixtures/runtime/old/main.ldn",
                    message="first")
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("compiler/tests/fixtures/runtime/old/main.ldn", "y\n")
        self.assertIn("--case=" + item.CORPUS_CASE, self.selected(base)[0])

    def test_a_changed_compiler_source_selects_the_recorded_reports(self):
        self.change("compiler/ada/src/a.adb", message="first")
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("compiler/ada/src/a.adb", "y\n")
        self.assertEqual(self.selected(base),
                         [["./scripts/dev-test.sh", "--suite=lowering",
                           "--case=" + item.RECORDED_CASE]])

    def test_a_changed_recording_selects_its_fixture_alone(self):
        recorded = "compiler/tests/fixtures/negative/refusals/"
        self.change(recorded + "fixture.meta",
                    "class: negative\nexpect: expected.txt\n")
        self.change("compiler/tests/fixtures/runtime/plain/fixture.meta",
                    "class: runtime\n", message="unrecorded")
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change(recorded + "expected.txt", "moved\n")
        self.change("compiler/tests/fixtures/runtime/plain/notes.txt")
        self.assertEqual(self.selected(base), [[
            "./scripts/dev-test.sh", "--suite=lowering",
            "--fixture=negative/refusals"]])

    def test_a_document_selects_no_recorded_report(self):
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("compiler/ada/README.md")
        self.change("core/README.md")
        for command in self.selected(base):
            self.assertNotIn("--case=" + item.RECORDED_CASE, command)

    def test_a_failed_check_names_its_repair(self):
        log = ("compiler/tests/fixtures/runtime/x/main.ldn is formatted; run"
               " refine fmt on it, or say `layout: evidence`\n"
               "          ./scripts/dev-test.sh --record=negative/a"
               " --record=negative/b\n") + "padding\n" * 40
        saved = item.prepush_checks
        item.prepush_checks = lambda worktree, since, roadmap_checked=False: [
            ("a failing check", [sys.executable, "-c",
                                 "print(%r, end=''); raise SystemExit(1)"
                                 % log])]
        self.addCleanup(setattr, item, "prepush_checks", saved)
        self.commit("work")
        status, out = self.item("push", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("the repair it names", out)
        self.assertIn("  refine fmt compiler/tests/fixtures/runtime/x/main.ldn",
                      out)
        self.assertIn("  ./scripts/dev-test.sh --record=negative/a"
                      " --record=negative/b", out)
        self.assertIn("nothing was pushed", out)

    def test_a_document_selects_nothing_and_a_merge_the_whole_check(self):
        base = git(self.worktree, "rev-parse", "HEAD")
        self.change("docs/a.md")
        self.assertEqual(self.selected(base), [])
        self.assertIsNone(item.baseline_warning(str(self.worktree), base))
        (self.clone / "other.md").write_text("main\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "main moves")
        git(self.clone, "push", "-q", "origin", "main")
        git(self.worktree, "fetch", "-q", "origin")
        git(self.worktree, "merge", "-q", "--no-edit", "origin/main")
        self.assertEqual(self.selected(base)[-1][1:], ["check.py"])

    def test_a_failed_check_refuses_the_push_and_no_check_skips_it(self):
        saved = item.prepush_checks
        item.prepush_checks = lambda worktree, since, roadmap_checked=False: [
            ("a failing check", [sys.executable, "-c",
                                 "print('the cause'); raise SystemExit(3)"])]
        self.addCleanup(setattr, item, "prepush_checks", saved)
        saved_runs = item.runs_of
        item.runs_of = lambda commit: []
        self.addCleanup(setattr, item, "runs_of", saved_runs)
        self.commit("work")
        status, out = self.item("push", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("the pre-push check of a failing check failed (exit 3)",
                      out)
        self.assertIn("the cause", out)
        self.assertIn("--no-check", out)
        self.assertIsNone(git_or_none(self.worktree, "rev-parse",
                                      "origin/" + self.state["branch"]))
        status, out = self.item("push", FIRST, "--no-check")
        self.assertEqual(status, 0, out)
        self.assertIn("pushed with --no-check",
                      (item.item_directory(FIRST) / "journal.md").read_text())

    def test_an_explanatory_push_over_unrecorded_figures_is_refused(self):
        #  Batch 21 pushed its Done commit over a pass whose sizes and
        #  cycles were unrecorded; its gate ran every lane instead of
        #  reusing the pass, and promotion wanted a third push.
        saved = item.runs_of, item.unrecorded_figures
        item.runs_of = lambda commit: []
        moved = {1: {"size": {"linux-x86-64": 3}}, 2: {"cycles": {"rp2040": 2}}}
        item.unrecorded_figures = lambda run: moved.get(run, {})
        self.addCleanup(lambda: (setattr(item, "runs_of", saved[0]),
                                 setattr(item, "unrecorded_figures", saved[1])))
        passed = self.commit("work")
        self.state["gates"].append(self.gate(passed, "software"))
        self.state["gates"].append(self.gate(passed, "boards"))
        item.save(self.state)
        done = self.commit("Done\n\n" + item.EXPLANATORY)
        problems = item.reuse_problems(item.load(FIRST), done)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("measure.py record --from-run 1", problems[0])
        self.assertIn("boards run 2 reported cycles", problems[1])
        status, out = self.item("push", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("rather than reuse its pass", out)
        self.assertIn("nothing was pushed", out)
        #  Sizes recorded since, the cycles still wanted in the same push.
        self.change("compiler/tests/measure/baselines/linux-x86-64.size.json",
                    message="sizes\n\n" + item.EXPLANATORY)
        head = git(self.worktree, "rev-parse", "HEAD")
        problems = item.reuse_problems(item.load(FIRST), head)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("timing.py record", problems[0])
        self.change("compiler/tests/measure/baselines/rp2040.cycles.json",
                    message="cycles\n\n" + item.EXPLANATORY)
        head = git(self.worktree, "rev-parse", "HEAD")
        self.assertEqual(item.reuse_problems(item.load(FIRST), head), [])
        #  A commit that is not explanatory gates anew: nothing to reuse.
        head = self.commit("more work")
        self.assertEqual(item.reuse_problems(item.load(FIRST), head), [])

    def test_an_explanatory_push_the_gate_would_not_reuse_is_refused(self):
        """Batch 23's Done push followed a pass with kept jobs, which the
        gate did not take, and ran 58 minutes.  A push that only explains
        or records is asked of the gate's own deciders first."""
        saved = item.runs_of, item.unrecorded_figures
        item.runs_of = lambda commit: []
        item.unrecorded_figures = lambda run: {}
        self.addCleanup(lambda: (setattr(item, "runs_of", saved[0]),
                                 setattr(item, "unrecorded_figures", saved[1])))
        passed = self.commit("work")
        self.state["gates"].append(self.gate(passed, "software"))
        item.save(self.state)
        self.change("README.md", "Done\n", message="Done\n\n" + item.EXPLANATORY)
        done = git(self.worktree, "rev-parse", "HEAD")
        branch = "%s's push" % self.state["branch"]
        self.reuse_rows = [(branch, False, "run 1 kept jobs"),
                           ("main's push", False, "the same"),
                           ("main's boards", False, "no recent run passed the boards")]
        problems = item.reuse_problems(item.load(FIRST), done)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("run 1 kept jobs", problems[0])
        status, out = self.item("push", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("rather than reuse the pass on %s" % passed[:12], out)
        self.assertIn("nothing was pushed", out)
        #  The branch's push reusing, main's predictions are notes alone.
        self.reuse_rows[0] = (branch, True, "reusing run 1")
        self.assertEqual(item.reuse_problems(item.load(FIRST), done), [])
        #  A figures recording undeclared is still asked: the gate
        #  recognises one by what it changes.
        self.change("compiler/tests/measure/baselines/x86-64.size.json",
                    message="sizes")
        self.reuse_rows[0] = (branch, False, "not recorded")
        head = git(self.worktree, "rev-parse", "HEAD")
        self.assertTrue(item.reuse_problems(item.load(FIRST), head))
        #  The control: a change the lanes read is not asked; it gates anew.
        head = self.commit("more work")
        self.assertEqual(item.reuse_problems(item.load(FIRST), head), [])

    def test_record_commits_the_figures_declared_and_pushes_once(self):
        saved = item.runs_of, item.unrecorded_figures, item.push
        item.runs_of = lambda commit: []
        moved = {1: {"size": {"x86-64": 1}}, 2: {"cycles": {"rp2040": 1}}}
        item.unrecorded_figures = lambda run: moved.get(run, {})
        pushed = []
        item.push = lambda arguments: pushed.append(
            (arguments.item, arguments.boards, arguments.no_check)) or 0
        self.addCleanup(lambda: (setattr(item, "runs_of", saved[0]),
                                 setattr(item, "unrecorded_figures", saved[1]),
                                 setattr(item, "push", saved[2])))
        passed = self.commit("work")
        self.state["gates"].append(self.gate(passed, "software"))
        self.state["gates"].append(self.gate(passed, "boards"))
        item.save(self.state)
        self.commit("Done\n\n" + item.EXPLANATORY)
        ran = []

        def recorded(command, cwd=None, check=False, **_):
            ran.append(command[1:3] if command[0] == sys.executable else command[:3])
            if command[0] == "gh":
                where = Path(command[command.index("--dir") + 1])
                (where / "figures.json").write_text("{}")
                (where / "moves.json").write_text(json.dumps(
                    {"class": "cycles", "undeclared": ["rp2040/a"],
                     "unrecorded": ["rp2040/b"]}))
            elif command[0] == sys.executable:
                name = "x86-64.size" if "measure" in command[1] else "rp2040.cycles"
                target = Path(cwd) / ("compiler/tests/measure/baselines/%s.json" % name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("{}\n")
                if "timing" in command[1]:
                    ran.append(command[4:])
            return subprocess.CompletedProcess(command, 0)
        real = item.subprocess.run
        item.subprocess.run = lambda command, **kw: recorded(command, **kw) \
            if command[0] in (sys.executable, "gh") else real(command, **kw)
        self.addCleanup(setattr, item.subprocess, "run", real)
        status, out = self.item("record", FIRST)
        self.assertEqual(status, 0, out)
        #  The boards' cycles only by the keys no baseline records: a whole
        #  record rewrites every configuration to the run's figure.
        self.assertEqual(ran, [["scripts/measure.py", "record"],
                               ["gh", "run", "download"],
                               ["environments/boards/timing.py", "record"],
                               ["--key=rp2040/a", "--key=rp2040/b"]])
        self.assertEqual(pushed, [(FIRST, False, False)])
        messages = git(self.worktree, "log", "-2", "--format=%B")
        self.assertIn("sizes and instruction counts from gate 1", messages)
        self.assertIn("boards' cycles from boards 2", messages)
        self.assertEqual(messages.count("\n" + item.EXPLANATORY), 2)
        #  Recorded already: nothing recorded again, the push made alone.
        status, out = self.item("record", FIRST)
        self.assertEqual(status, 0, out)
        self.assertEqual(len(ran), 4)
        #  No passed gate: refused, nothing pushed.
        self.state = item.load(FIRST)
        self.state["gates"] = []
        item.save(self.state)
        status, out = self.item("record", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("no passed push gate", out)
        self.assertEqual(len(pushed), 2)
        #  Refreshes runs from pushed origin/BRANCH even when a local Done
        #  commit is ahead of it (without --boards), and validates --boards
        #  against HEAD's ancestors.
        git(self.worktree, "push", "-q", "origin",
            "%s:refs/heads/%s" % (passed, self.state["branch"]))
        item.runs_of = lambda commit: (
            [{"databaseId": 1, "event": "push",
              "headBranch": self.state["branch"], "status": "completed",
              "conclusion": "success", "displayTitle": "gate", "attempt": 1},
             {"databaseId": 2, "event": "workflow_dispatch",
              "headBranch": self.state["branch"], "status": "completed",
              "conclusion": "success", "displayTitle": "gate: boards",
              "attempt": 1}]
            if commit == passed else [])
        #  `record` with a local Done commit ahead of pushed origin/BRANCH
        #  refreshes and succeeds without naming --boards.
        status, out = self.item("record", FIRST)
        self.assertEqual(status, 0, out)
        self.assertEqual(len(pushed), 3)
        #  `record --boards RUN` accepts an ancestor boards run via Direct().view
        #  and refuses an unrelated passed boards run whose headSha is not an
        #  ancestor of HEAD.
        watch = item.gate_module("gate_watch")
        unrelated = git(self.clone, "rev-parse", "HEAD")
        (self.clone / "unrelated.txt").write_text("x\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "unrelated")
        unrelated = git(self.clone, "rev-parse", "HEAD")
        with mock.patch.object(
                watch.Direct, "view",
                lambda self, run: {
                    "run": run, "status": "completed", "conclusion": "success",
                    "event": "workflow_dispatch",
                    "displayTitle": "gate: boards",
                    "headBranch": "other",
                    "headSha": unrelated if run == 999 else passed,
                    "checks": [], "attempt": 1}):
            status, out = self.item("record", FIRST, "--boards", "999")
            self.assertEqual(status, 2, out)
            self.assertIn("no passed boards run of an ancestor", out)
            status, out = self.item("record", FIRST, "--boards", "998")
            self.assertEqual(status, 0, out)
            self.assertEqual(len(pushed), 4)
        #  `gate` with HEAD ahead of pushed origin/BRANCH reads runs for the
        #  pushed ancestor and notes that HEAD is ahead.
        status, out = self.item("gate", FIRST)
        self.assertEqual(status, 0, out)
        self.assertIn("ahead of pushed origin/%s" % self.state["branch"], out)
        self.assertIn("run 1", out)

    def test_push_with_boards_dispatches_beside_the_gate(self):
        saved_runs, saved_boards = item.runs_of, item.boards
        item.runs_of = lambda commit: []
        dispatched = []
        item.boards = lambda arguments: dispatched.append(
            (arguments.item, arguments.unmerged)) or 0
        self.addCleanup(setattr, item, "runs_of", saved_runs)
        self.addCleanup(setattr, item, "boards", saved_boards)
        self.commit("work")
        status, out = self.item("push", FIRST, "--boards")
        self.assertEqual(status, 0, out)
        self.assertEqual(dispatched, [(FIRST, False)])


    def test_push_dispatches_the_boards_when_the_runs_cannot_be_recorded(self):
        saved_gate, saved_boards = item.gate, item.boards

        def refused(arguments):
            raise item.Refused("git fetch -q origin failed: cannot lock ref")
        item.gate = refused
        dispatched = []
        item.boards = lambda arguments: dispatched.append(arguments.item) or 0
        self.addCleanup(setattr, item, "gate", saved_gate)
        self.addCleanup(setattr, item, "boards", saved_boards)
        self.commit("work")
        status, out = self.item("push", FIRST, "--boards", "--no-check")
        self.assertEqual(dispatched, [FIRST], out)
        self.assertIn("the gate runs were not recorded", out)
        self.assertEqual(status, 2, out)

    def test_a_boards_run_recorded_while_queued_is_boards_once_titled(self):
        head = self.commit("work")
        queued = {"databaseId": 9, "event": "workflow_dispatch",
                  "headBranch": self.state["branch"], "status": "queued",
                  "conclusion": "", "displayTitle": "gate", "attempt": 1}
        saved = item.runs_of
        self.addCleanup(setattr, item, "runs_of", saved)
        item.runs_of = lambda commit: [queued]
        item.record_gates(self.state, head)
        self.assertEqual(self.state["gates"][-1]["kind"], "workflow_dispatch")
        item.runs_of = lambda commit: [dict(
            queued, status="completed", conclusion="success",
            displayTitle="gate: boards only on %s" % self.state["branch"])]
        item.record_gates(self.state, head)
        self.assertEqual([entry["kind"] for entry in self.state["gates"]
                          if entry["run"] == 9], ["boards"])

    def test_a_fetch_that_meets_another_worktrees_ref_lock_is_asked_again(self):
        real, sleeps = item.subprocess.run, []
        answers = [1, 1, 0]

        def run(command, *arguments, **options):
            if command[:2] == ["git", "fetch"]:
                code = answers.pop(0)
                return item.subprocess.CompletedProcess(
                    command, code, "", "error: cannot lock ref"
                    " 'refs/remotes/origin/main': is at 1 but expected 2"
                    if code else "")
            return real(command, *arguments, **options)
        saved = item.subprocess.run, item.time.sleep
        item.subprocess.run, item.time.sleep = run, sleeps.append
        try:
            item.git("fetch", "-q", "origin", cwd=self.worktree)
        finally:
            item.subprocess.run, item.time.sleep = saved
        self.assertEqual(answers, [])
        self.assertEqual(sleeps, [1, 2])


LANES = {"sets": {"compiler": ["compiler/**"]}, "lanes": {
    "documents": {"jobs": ["documents"], "inputs": ["**"]},
    "lowering": {"jobs": ["lowering-x86"], "inputs": ["@compiler"]},
    "boards": {"jobs": ["board"], "inputs": ["environments/boards/**"]}}}


class Batch(Clone):
    """The complete gate belongs to a batch: members are merged ungated,
    one gate and boards on the merged tree land them all."""

    def setUp(self):
        super().setUp()
        item.lone_problem = self.saved_lone
        (self.clone / ".github").mkdir()
        (self.clone / ".github/gate-lanes.json").write_text(json.dumps(LANES))
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "lanes")
        git(self.clone, "push", "-q", "origin", "main")
        self.item("start", FIRST)
        self.item("start", THIRD, "--force")
        self.item("start", SECOND)
        item.REPOSITORY[0] = self.clone
        saved = (item.record_gates, item.complete_listing, item.gh,
                 item.unrecorded_figures, item.unagreed)

        def record(state, commit):
            if state.get("passes") and not any(
                    entry["commit"] == commit for entry in state["gates"]):
                state["gates"].append({
                    "run": 500, "commit": commit, "kind": "software",
                    "tree": git(state["worktree"], "rev-parse",
                                commit + "^{tree}"),
                    "status": "completed", "conclusion": "success"})
            return state
        item.record_gates = record
        item.complete_listing = lambda run: None
        item.gh = lambda *arguments: []
        item.unrecorded_figures = lambda run: {}
        item.unagreed = lambda run: None
        self.addCleanup(lambda: (
            setattr(item, "record_gates", saved[0]),
            setattr(item, "complete_listing", saved[1]),
            setattr(item, "gh", saved[2]),
            setattr(item, "unrecorded_figures", saved[3]),
            setattr(item, "unagreed", saved[4])))

    def complete(self, name, path):
        """NAME's candidate: complete and committed on its local branch,
        never pushed or gated."""
        worktree = Path(item.load(name)["worktree"])
        roadmap = (worktree / "ROADMAP.md").read_text()
        heading = roadmap.index("### %s " % name)
        start = roadmap.index("Status: active", heading)
        roadmap = roadmap[:start] + "Status: complete" + roadmap[
            start + len("Status: active"):]
        (worktree / "ROADMAP.md").write_text(roadmap)
        (worktree / path).parent.mkdir(parents=True, exist_ok=True)
        (worktree / path).write_text(name + "\n")
        git(worktree, "add", "-A")
        git(worktree, "commit", "-q", "-m", "Close " + name)
        return git(worktree, "rev-parse", "HEAD")

    def formed(self, name="batch-1"):
        status, out = self.item("batch", "form", name, "--integrator",
                                "the manager")
        self.assertEqual(status, 0, out)
        return Path(item.load(name)["worktree"])

    def test_a_batch_formed_after_another_waits_for_it_to_land(self):
        self.complete(FIRST, "compiler/first.ldn")
        third = self.complete(THIRD, "third.txt")
        first_batch = self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", FIRST)[0], 0)
        status, out = self.item("batch", "form", "batch-2", "--after",
                                "batch-1")
        self.assertEqual(status, 2, out)
        self.assertIn("has pushed nothing", out)
        git(first_batch, "push", "-q", "origin", "HEAD:refs/heads/batch-1")
        head = git(first_batch, "rev-parse", "HEAD")
        status, out = self.item("batch", "form", "batch-2", "--after",
                                "batch-1")
        self.assertEqual(status, 2, out)
        self.assertIn("no passed push gate", out)
        state = item.load("batch-1")
        state["passes"] = True
        item.save(state)
        item.unrecorded_figures = lambda run: {"sizes": {"x86": 1}}
        status, out = self.item("batch", "form", "batch-2", "--after",
                                "batch-1")
        self.assertEqual(status, 2, out)
        self.assertIn("record them", out)
        item.unrecorded_figures = lambda run: {}
        status, out = self.item("batch", "form", "batch-2", "--after",
                                "batch-1")
        self.assertEqual(status, 0, out)
        self.assertIn("formed on batch batch-1's head %s" % head[:12], out)
        second = item.load("batch-2")
        self.assertEqual(second["batch"]["after"],
                         {"name": "batch-1", "head": head})
        self.assertEqual(git(Path(second["worktree"]), "rev-parse", "HEAD"),
                         head)
        status, out = self.item("batch", "add", "batch-2", THIRD)
        self.assertEqual(status, 0, out)
        self.assertIn("formed after batch batch-1's %s" % head[:12], out)
        #  Its route reads its own members against their own bases.
        self.assertEqual(item.route(item.load("batch-2"), ["documents"]),
                         [("documents", "documents", THIRD, "ROADMAP.md")])
        self.assertIn("third.txt", item.change_of(
            str(self.clone), "origin/main", third))
        second = item.load("batch-2")
        waiting = item.after_problem(second)
        self.assertIn("has not landed its head %s" % head[:12], waiting)
        git(Path(second["worktree"]), "push", "-q", "origin",
            "HEAD:refs/heads/batch-2")
        for command in (("boards", "batch-2"), ("promote", "batch-2")):
            status, out = self.item(*command)
            self.assertEqual(status, 2, (command, out))
            self.assertIn("has not landed its head", out)
        #  Landed unchanged: nothing waits.
        git(first_batch, "push", "-q", "origin", "HEAD:refs/heads/main")
        git(self.clone, "fetch", "-q", "origin")
        self.assertIsNone(item.after_problem(item.load("batch-2")))
        #  Landed without that head: formed again.
        git(first_batch, "push", "-q", "-f", "origin",
            item.load("batch-1")["base"] + ":refs/heads/main")
        git(self.clone, "fetch", "-q", "origin")
        state = item.load("batch-1")
        state["promoted"] = state["base"]
        item.save(state)
        self.assertIn("form this batch again", item.after_problem(
            item.load("batch-2")))
        status, out = self.item("batch", "form", "batch-3", "--after",
                                "batch-1")
        self.assertEqual(status, 2, out)
        self.assertIn("promoted already", out)

    def test_two_ungated_branches_route_drop_and_land_on_one_gate(self):
        first = self.complete(FIRST, "compiler/first.ldn")
        third = self.complete(THIRD, "third.txt")
        #  Alone, neither pushes nor promotes.
        status, out = self.item("push", FIRST, "--no-check")
        self.assertEqual(status, 2, out)
        self.assertIn("does not gate alone", out)
        self.assertIn("batch add BATCH %s" % FIRST, out)
        self.assertIn("continue the work", item.next_step(item.load(FIRST)))
        batch = self.formed()
        status, out = self.item("batch", "add", "batch-1", FIRST, THIRD)
        self.assertEqual(status, 0, out)
        self.assertIn("item %s %s" % (FIRST, first[:12]), out)
        self.assertIn("item %s %s" % (THIRD, third[:12]), out)
        self.assertTrue((batch / "compiler/first.ldn").exists())
        self.assertTrue((batch / "third.txt").exists())
        self.assertEqual(item.load(THIRD)["in_batch"]["name"], "batch-1")
        for command in (("push", THIRD), ("queue", "--wait", THIRD),
                        ("promote", THIRD), ("merge-main", THIRD)):
            status, out = self.item(*command)
            self.assertEqual(status, 2, (command, out))
            self.assertIn("member of batch batch-1", out)
        self.assertIn("a member of batch batch-1",
                      item.next_step(item.load(THIRD)))
        #  A failure goes to the member whose change reaches its lane, the
        #  last joined when several or none do.
        routed = item.route(item.load("batch-1"),
                            ["lowering-x86", "documents", "board"])
        self.assertEqual(routed, [
            ("lowering-x86", "lowering", FIRST, "compiler/first.ldn"),
            ("documents", "documents", THIRD, "ROADMAP.md"),
            ("board", "boards", THIRD, None)])
        status, out = self.item("batch", "route", "batch-1", "lowering-x86")
        self.assertEqual(status, 0, out)
        self.assertIn("%s, whose change reaches" % FIRST, out)
        #  A generated file names a member only when nothing else does,
        #  and the route says when one alone named it.
        saved = item.generated_files
        item.generated_files = lambda worktree: {"ROADMAP.md"}
        try:
            routed = item.route(item.load("batch-1"),
                                ["lowering-x86", "documents"])
            self.assertEqual(routed, [
                ("lowering-x86", "lowering", FIRST, "compiler/first.ldn"),
                ("documents", "documents", THIRD, "third.txt")])
            item.generated_files = lambda worktree: {"compiler/first.ldn"}
            status, out = self.item("batch", "route", "batch-1",
                                    "lowering-x86")
            self.assertIn("only by a generated file", out)
        finally:
            item.generated_files = saved
        self.assertIn("fix it on a new branch %s-batch-1-fix" % item.load(
            FIRST)["branch"], out)
        status, out = self.item("resume", FIRST)
        self.assertIn("lowering-x86 failed and is this member's", out)
        self.assertIn("never on the member's branch", out)
        #  A member that cannot be fixed there is dropped, its branch left
        #  as it was.
        status, out = self.item("batch", "drop", "batch-1", THIRD)
        self.assertEqual(status, 0, out)
        self.assertFalse((batch / "third.txt").exists())
        self.assertTrue((batch / "compiler/first.ldn").exists())
        self.assertNotIn("in_batch", item.load(THIRD))
        self.assertEqual(git(Path(item.load(THIRD)["worktree"]),
                             "rev-parse", "HEAD"), third)
        self.assertEqual([member["name"] for member in item.load(
            "batch-1")["batch"]["members"]], [FIRST])
        self.assertEqual(self.item("batch", "add", "batch-1", THIRD)[0], 0)
        #  One gate and one boards run on the merged tree land both.
        state = item.load("batch-1")
        state["passes"] = True
        item.save(state)
        status, out = self.item("push", "batch-1", "--no-check")
        self.assertEqual(status, 0, out)
        head = git(batch, "rev-parse", "HEAD")
        state = item.load("batch-1")
        state["gates"].append({
            "run": 501, "commit": head, "kind": "boards",
            "tree": git(batch, "rev-parse", head + "^{tree}"),
            "status": "completed", "conclusion": "success"})
        item.save(state)
        status, out = self.item("promote", "batch-1")
        self.assertEqual(status, 0, out)
        self.assertEqual(git(self.clone, "ls-remote", "origin",
                             "refs/heads/main").split()[0], head)
        for name in (FIRST, THIRD):
            member = item.load(name)
            self.assertEqual((member["phase"], member["promoted"]),
                             ("promoted", head))
            self.assertEqual(sorted(entry["run"] for entry in member["gates"]
                                    if entry.get("via") == "batch-1"),
                             [500, 501])
            self.assertIsNone(item.in_batch(member))
        status, out = self.item("batch", "list")
        self.assertIn("batch batch-1: lands on main", out)

    def test_a_member_is_measured_from_the_target_not_the_first_base(self):
        self.complete(FIRST, "first.txt")
        self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", FIRST)[0], 0)
        #  Main gains a CI change; a later member merges it.
        (self.clone / ".github/x.yml").write_text("x\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "ci")
        git(self.clone, "push", "-q", "origin", "main")
        worktree = Path(item.load(THIRD)["worktree"])
        git(worktree, "fetch", "-q", "origin")
        git(worktree, "merge", "-q", "--no-edit", "origin/main")
        self.complete(THIRD, "third.txt")
        status, out = self.item("batch", "add", "batch-1", THIRD)
        self.assertEqual(status, 0, out)
        self.assertNotIn("gates alone", out)

    def test_a_drop_that_cannot_rebuild_leaves_the_batch_as_it_was(self):
        self.complete(FIRST, "first.txt")
        self.complete(THIRD, "third.txt")
        batch = self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", FIRST,
                                   THIRD)[0], 0)
        (batch / "fix.txt").write_text("fix\n")
        git(batch, "add", "-A")
        git(batch, "commit", "-q", "-m", "a fix")
        head = git(batch, "rev-parse", "HEAD")
        saved = item.merge_member
        item.merge_member = lambda *arguments: "it conflicts now"
        self.addCleanup(setattr, item, "merge_member", saved)
        status, out = self.item("batch", "drop", "batch-1", FIRST)
        self.assertEqual(status, 2, out)
        self.assertIn("left as it was", out)
        self.assertEqual(git(batch, "rev-parse", "HEAD"), head)
        self.assertEqual(item.load(FIRST)["in_batch"]["name"], "batch-1")
        self.assertEqual(len(item.load("batch-1")["batch"]["members"]), 2)

    def test_add_and_drop_touch_only_the_batch_s_own_branch(self):
        """V6-05: a worktree switched to another branch is never merged
        into or hard-reset by the batch's commands."""
        self.complete(FIRST, "first.txt")
        self.complete(THIRD, "third.txt")
        batch = self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", FIRST,
                                   THIRD)[0], 0)
        git(batch, "switch", "-q", "-c", "elsewhere")
        (batch / "mine.txt").write_text("mine\n")
        git(batch, "add", "-A")
        git(batch, "commit", "-q", "-m", "someone else's work")
        mine = git(batch, "rev-parse", "HEAD")
        for command in (("batch", "drop", "batch-1", FIRST),
                        ("batch", "add", "batch-1", SECOND)):
            with self.subTest(command=command):
                status, out = self.item(*command)
                self.assertEqual(status, 2, out)
                self.assertIn("has elsewhere checked out, not the batch's"
                              " branch batch-1", out)
                self.assertEqual(git(batch, "rev-parse", "HEAD"), mine)
        self.assertEqual(len(item.load("batch-1")["batch"]["members"]), 2)

    def test_a_rebuilt_batch_replaces_only_what_it_was_rebuilt_from(self):
        """V6-06: the rebuilt push reads GitHub's head itself and replaces
        it under a lease, never over a commit someone pushed since."""
        self.complete(FIRST, "first.txt")
        self.complete(THIRD, "third.txt")
        batch = self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", FIRST,
                                   THIRD)[0], 0)
        state = item.load("batch-1")
        state["passes"] = True
        item.save(state)
        self.assertEqual(self.item("push", "batch-1", "--no-check")[0], 0)
        pushed = git(batch, "rev-parse", "HEAD")
        #  A second writer's fix lands on GitHub's batch branch, which this
        #  clone has not fetched.
        other = self.top / "other"
        git(self.top, "clone", "-q", "-b", "batch-1", str(self.origin),
            str(other))
        (other / "fix.txt").write_text("fix\n")
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "a fix")
        git(other, "push", "-q", "origin", "batch-1")
        fixed = git(other, "rev-parse", "HEAD")
        self.assertEqual(self.item("batch", "drop", "batch-1", THIRD)[0], 0)
        status, out = self.item("push", "batch-1", "--no-check")
        self.assertEqual(status, 2, out)
        self.assertIn("someone pushed to it since", out)
        self.assertEqual(git(self.clone, "ls-remote", "origin",
                             "refs/heads/batch-1").split()[0], fixed)
        #  Without that push, the rebuilt head replaces the one it was
        #  rebuilt from.
        git(other, "push", "-q", "-f", "origin", pushed + ":refs/heads/batch-1")
        status, out = self.item("push", "batch-1", "--no-check")
        self.assertEqual(status, 0, out)
        self.assertEqual(git(self.clone, "ls-remote", "origin",
                             "refs/heads/batch-1").split()[0],
                         git(batch, "rev-parse", "HEAD"))
        self.assertNotIn("rebuilt", item.load("batch-1")["batch"])

    def test_a_member_that_moved_is_named_at_promotion(self):
        self.complete(FIRST, "first.txt")
        batch = self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", FIRST)[0], 0)
        worktree = Path(item.load(FIRST)["worktree"])
        (worktree / "later.txt").write_text("later\n")
        git(worktree, "add", "-A")
        git(worktree, "commit", "-q", "-m", "later")
        commit = git(batch, "rev-parse", "HEAD")
        items, _ = item.roadmap_items((batch / "ROADMAP.md").read_text())
        problems = item.batch_landing_problems(item.load("batch-1"), commit,
                                               items, False)
        self.assertTrue(any("moved past" in one for one in problems),
                        problems)

    def test_a_maintainer_member_is_the_maintainers_to_promote(self):
        self.complete(SECOND, "second.txt")
        batch = self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", SECOND)[0], 0)
        state = item.load("batch-1")
        state["passes"] = True
        item.save(state)
        self.assertEqual(self.item("push", "batch-1", "--no-check")[0], 0)
        head = git(batch, "rev-parse", "HEAD")
        state = item.load("batch-1")
        state["gates"].append({
            "run": 501, "commit": head, "kind": "boards",
            "tree": git(batch, "rev-parse", head + "^{tree}"),
            "status": "completed", "conclusion": "success"})
        item.save(state)
        status, out = self.item("promote", "batch-1")
        self.assertEqual(status, 2, out)
        self.assertIn("maintainer's to promote", out)
        status, out = self.item("promote", "batch-1", "--maintainer")
        self.assertEqual(status, 0, out)
        self.assertEqual(item.load(SECOND)["promoted"], head)

    def test_a_toolchain_ci_or_rig_change_is_a_batch_of_one(self):
        for path in ("flake.nix", ".github/actionlint.yaml",
                     "environments/boards/rig.json"):
            self.assertEqual(item.alone_paths(["docs/x.md", path]), [path])
        #  Re-recorded hardware board records join a batch with others.
        self.assertEqual(item.alone_paths([
            "environments/boards/stm32h753/record.json",
            "environments/boards/esp32/ram-record.json"]), [])
        head = self.complete(FIRST, "flake.nix")
        self.complete(THIRD, "third.txt")
        state = item.load(FIRST)
        self.assertIsNone(item.lone_problem(state, head))
        self.formed()
        #  Pre-validation refuses the whole call before merging any operand.
        status, out = self.item("batch", "add", "batch-1", FIRST, THIRD)
        self.assertEqual(status, 1, out)
        self.assertIn("not added: %s: it changes flake.nix, which gates"
                      " alone" % FIRST, out)
        self.assertEqual(item.load("batch-1")["batch"]["members"], [])
        #  Add THIRD alone, then FIRST is refused beside a member already there.
        status, out = self.item("batch", "add", "batch-1", THIRD)
        self.assertEqual(status, 0, out)
        status, out = self.item("batch", "add", "batch-1", FIRST)
        self.assertEqual(status, 1, out)
        self.assertIn("which gates alone, as a batch of one", out)
        self.formed("batch-2")
        status, out = self.item("batch", "add", "batch-2", FIRST)
        self.assertEqual(status, 0, out)
        self.assertIn("item %s %s, gates alone" % (FIRST, head[:12]), out)
        #  And nothing joins a batch of one.
        status, out = self.item("batch", "add", "batch-2", THIRD)
        self.assertEqual(status, 1, out)
        self.assertIn("the batch holds %s, which gates alone" % FIRST, out)

    def test_conflicting_and_unknown_members_are_refused(self):
        self.complete(FIRST, "same.txt")
        self.complete(THIRD, "same.txt")
        batch = self.formed()
        #  Unknown or incomplete operands are refused before any merge runs.
        status, out = self.item("batch", "add", "batch-1", FIRST, "absent",
                                SECOND)
        self.assertEqual(status, 1, out)
        self.assertIn("there is no item or branch absent", out)
        self.assertIn("%s is not complete in its own ROADMAP.md" % SECOND,
                      out)
        self.assertEqual(item.load("batch-1")["batch"]["members"], [])
        #  Valid operands merge in order; a source conflict leaves the
        #  conflicting member out cleanly.
        status, out = self.item("batch", "add", "batch-1", FIRST, THIRD)
        self.assertEqual(status, 1, out)
        self.assertIn("conflicts outside the generated files: same.txt", out)
        self.assertEqual(git(batch, "status", "--porcelain"), "")
        self.assertNotIn("in_batch", item.load(THIRD))

    def test_a_branch_that_is_no_item_joins_unpushed(self):
        git(self.clone, "checkout", "-q", "-b", "sweep", "main")
        (self.clone / "sweep.txt").write_text("sweep\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "sweep")
        git(self.clone, "checkout", "-q", "main")
        batch = self.formed()
        #  Naming an item's branch refuses the call before merging any member.
        status, out = self.item("batch", "add", "batch-1", "sweep",
                                item.load(THIRD)["branch"])
        self.assertEqual(status, 1, out)
        self.assertIn("is an item's branch: name the item", out)
        self.assertFalse((batch / "sweep.txt").exists())
        status, out = self.item("batch", "add", "batch-1", "sweep")
        self.assertEqual(status, 0, out)
        self.assertIn("  branch sweep %s" % git(self.clone, "rev-parse",
                                                "sweep")[:12], out)
        self.assertTrue((batch / "sweep.txt").exists())

    def test_route_measures_from_first_parent_past_member_cut_from_batch(self):
        #  Member A changes compiler/first.ldn; member B is cut from the
        #  batch's head after A joined and changes only docs/b.md.
        #  batch route must route lowering-x86 to A, not B.
        self.complete(FIRST, "compiler/first.ldn")
        batch = self.formed()
        status, out = self.item("batch", "add", "batch-1", FIRST)
        self.assertEqual(status, 0, out)
        git(self.clone, "checkout", "-q", "-b", "sweep", "batch-1")
        (self.clone / "docs").mkdir(exist_ok=True)
        (self.clone / "docs/b.md").write_text("sweep\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "sweep\n\n" + item.EXPLANATORY)
        git(self.clone, "checkout", "-q", "main")
        status, out = self.item("batch", "add", "batch-1", "sweep")
        self.assertEqual(status, 0, out)
        routed = item.route(item.load("batch-1"), ["lowering-x86"])
        self.assertEqual(routed, [
            ("lowering-x86", "lowering", FIRST, "compiler/first.ldn")])

    def test_batch_add_ignores_batch_rig_changes_on_member_that_merged_batch(self):
        #  Batch holds a rig file; member merges the batch and changes only
        #  a non-rig file; batch add accepts it.
        batch = self.formed()
        (batch / "environments/boards").mkdir(parents=True, exist_ok=True)
        (batch / "environments/boards/rig.json").write_text("{}\n")
        git(batch, "add", "-A")
        git(batch, "commit", "-q", "-m", "rig on batch")
        git(self.clone, "checkout", "-q", "-b", "records-fix", "batch-1")
        (self.clone / "records.txt").write_text("renewed\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "renew records")
        git(self.clone, "checkout", "-q", "main")
        status, out = self.item("batch", "add", "batch-1", "records-fix")
        self.assertEqual(status, 0, out)
        self.assertTrue((batch / "records.txt").exists())

    def test_batch_form_base_and_non_window_target_refusal(self):
        #  --target refuses a non-window branch and names --base;
        #  --base starts from that commit while landing on main.
        git(self.clone, "checkout", "-q", "-b", "other-base", "main")
        (self.clone / "other.txt").write_text("base\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "other base")
        base_sha = git(self.clone, "rev-parse", "HEAD")
        git(self.clone, "checkout", "-q", "main")
        status, out = self.item("batch", "form", "batch-bad",
                                "--target", "other-base")
        self.assertEqual(status, 2, out)
        self.assertIn("--base other-base", out)
        status, out = self.item("batch", "form", "batch-based",
                                "--base", base_sha)
        self.assertEqual(status, 0, out)
        state = item.load("batch-based")
        self.assertEqual(state["target"], "main")
        self.assertEqual(state["base"], base_sha)

    def test_batch_form_notes_waiting_maintainer_candidate(self):
        waiting = item.load(SECOND)
        waiting["maintainer"] = True
        waiting["phase"] = "gate-passed"
        item.save(waiting)
        status, out = self.item("batch", "form", "batch-warn")
        self.assertEqual(status, 0, out)
        self.assertIn("%s waits for the maintainer's promotion on main" % SECOND,
                      out)
        self.assertIn("spend its passed gate", out)

    def test_batch_route_refuses_non_gate_workflow_run(self):
        self.complete(FIRST, "compiler/first.ldn")
        self.formed()
        self.assertEqual(self.item("batch", "add", "batch-1", FIRST)[0], 0)
        watch = item.gate_module("gate_watch")
        fake_view = {"run": 99, "status": "completed", "conclusion": "failure",
                     "workflow": ".github/workflows/links.yml", "checks": [],
                     "attempt": 1}
        with mock.patch.object(watch.Direct, "view", lambda self, run: fake_view):
            status, out = self.item("batch", "route", "batch-1", "--run", "99")
        self.assertEqual(status, 2, out)
        self.assertIn("not the gate workflow", out)
        self.assertIn("gh run view 99 --log-failed", out)

    def test_batch_add_explanatory_merge_and_sync_moved_head(self):
        #  An explanatory member (changing only explanatory paths) gets
        #  Gate: explanatory on merge commit; re-adding a member whose branch
        #  moved forward syncs both state files.
        batch = self.formed()
        wt = Path(item.load(FIRST)["worktree"])
        self.complete(FIRST, "roadmap/note.md")
        #  Make the completing commit explanatory.
        git(wt, "commit", "--amend", "-q", "-m",
            "Complete FIRST\n\n" + item.EXPLANATORY)
        status, out = self.item("batch", "add", "batch-1", FIRST)
        self.assertEqual(status, 0, out)
        merge_msg = git(batch, "log", "-1", "--format=%B")
        self.assertIn(item.EXPLANATORY, merge_msg)
        #  Now advance FIRST's branch and re-add to sync both state files.
        (wt / "roadmap/note2.md").write_text("more\n")
        git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", "Follow-up\n\n" + item.EXPLANATORY)
        new_head = git(wt, "rev-parse", "HEAD")
        status, out = self.item("batch", "add", "batch-1", FIRST)
        self.assertEqual(status, 0, out)
        self.assertEqual(item.load("batch-1")["batch"]["members"][0]["head"],
                         new_head)
        self.assertEqual(item.load(FIRST)["in_batch"]["head"], new_head)

    def test_start_refuses_finished_name_and_finish_handles_existing_done_dir(self):
        #  start refuses a name in done/, and finish avoids OSError 39
        #  if done/<item> already exists.
        status, out = self.item("start", "repeat-work", "--work", "first run",
                                "--no-fetch")
        self.assertEqual(status, 0, out)
        status, out = self.item("finish", "repeat-work", "--unpromoted")
        self.assertEqual(status, 0, out)
        status, out = self.item("start", "repeat-work", "--work", "second run",
                                "--no-fetch")
        self.assertEqual(status, 2, out)
        self.assertIn("was already finished", out)
        #  Simulate pre-existing done/<item> for an already-running item.
        done_existing = item.state_root() / item.DONE_DIRECTORY / THIRD
        done_existing.mkdir(parents=True, exist_ok=True)
        (done_existing / "old.txt").write_text("old\n")
        status, out = self.item("finish", THIRD, "--unpromoted")
        self.assertEqual(status, 0, out)
        self.assertTrue((done_existing / "old.txt").exists())

    def test_finish_removes_landed_fix_branches_and_accepts_descendant_main_gate(self):
        #  finish cleans extra fix branches and accepts a passed main
        #  gate on a descendant commit of promoted.
        wt = Path(item.load(FIRST)["worktree"])
        head = self.complete(FIRST, "compiler/first.ldn")
        fix_br = item.load(FIRST)["branch"] + "-batch-1-fix"
        git(wt, "branch", fix_br, head)
        #  Land head on origin/main, then add a descendant commit on origin/main.
        git(self.clone, "merge", "-q", "--no-edit", head)
        git(self.clone, "push", "-q", "origin", "main")
        (self.clone / "later.txt").write_text("later\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "later on main")
        later = git(self.clone, "rev-parse", "HEAD")
        git(self.clone, "push", "-q", "origin", "main")
        state = item.load(FIRST)
        state["promoted"] = head
        state["phase"] = "promoted"
        item.save(state)
        saved_runs = item.runs_of
        item.runs_of = lambda commit: (
            [{"databaseId": 500, "event": "push", "headBranch": "main",
              "status": "completed", "conclusion": "success",
              "displayTitle": "gate", "attempt": 1}]
            if commit == later else [])
        self.addCleanup(setattr, item, "runs_of", saved_runs)
        status, out = self.item("finish", FIRST)
        self.assertEqual(status, 0, out)
        self.assertIn("removed fix branches: " + fix_br, out)
        self.assertEqual(git(self.clone, "branch", "--list", fix_br), "")

    def test_resume_next_step_says_batch_for_started_item(self):
        #  A newly started item (whose only commit is explanatory
        #  Start ITEM) tells the agent to report for a batch, not push alone.
        step = item.next_step(item.load(FIRST))
        self.assertIn("does not push or gate alone", step)
        self.assertIn("batch add BATCH", step)


class Lone(Promote):
    """An item's own gate is no evidence where a batch is required."""

    def setUp(self):
        super().setUp()
        item.lone_problem = self.saved_lone

    def test_promote_refuses_a_lone_items_gate_and_boards(self):
        head = self.commit("work")
        git(self.worktree, "push", "-q", "origin", "HEAD:" + self.state[
            "branch"])
        self.state["gates"] += [self.gate(head, "software"),
                                self.gate(head, "boards")]
        item.save(self.state)
        saved = item.record_gates
        item.record_gates = lambda state, commit: state
        self.addCleanup(setattr, item, "record_gates", saved)
        status, out = self.item("promote", FIRST, "--partial")
        self.assertEqual(status, 2, out)
        self.assertIn("does not gate alone", out)

    def test_an_explanatory_change_is_not_refused(self):
        head = self.commit("Words\n\n" + item.EXPLANATORY)
        self.assertIsNone(item.lone_problem(self.state, head))
        #  Nor once it has merged a main that moved by an undeclared
        #  commit: the merge is not the item's change.
        (self.clone / "main.txt").write_text("main\n")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "on main")
        git(self.clone, "push", "-q", "origin", "main")
        git(self.worktree, "fetch", "-q", "origin")
        git(self.worktree, "merge", "-q", "--no-edit", "origin/main")
        self.assertIsNone(item.lone_problem(
            self.state, git(self.worktree, "rev-parse", "HEAD")))
        later = self.commit("work")
        self.assertIn("does not gate alone",
                      item.lone_problem(self.state, later))


class FinishOutputs(Promote):
    def test_finish_names_recorded_run_outputs_still_on_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            out_a = Path(directory) / "corpus-out"
            out_b = Path(directory) / "size-out"
            out_a.mkdir()
            out_b.mkdir()
            self.state["runs"].append({
                "name": "corpus",
                "directory": str(item.item_directory(FIRST) / "runs/corpus"),
                "command": "python3 environments/cortex-m/run.py --output %s" % out_a,
                "cwd": str(self.worktree),
                "started": "2026-12-11T00:00:00Z",
            })
            self.state["runs"].append({
                "name": "size",
                "directory": str(item.item_directory(FIRST) / "runs/size"),
                "command": "python3 scripts/measure.py size --output=%s" % out_b,
                "cwd": str(self.worktree),
                "started": "2026-12-11T00:01:00Z",
            })
            item.save(self.state)
            status, out = self.item("finish", FIRST, "--unpromoted")
            self.assertEqual(status, 0, out)
            self.assertIn("run outputs still on disk", out)
            self.assertIn(str(out_a.resolve()), out)
            self.assertIn(str(out_b.resolve()), out)


class ReviewedAlways(unittest.TestCase):
    """What `process.toml` always sends to review covers the
    specification's companion: `review.always` is a list of literal path
    prefixes, and `spec.md` is no prefix of `spec-targets.md`."""

    def always(self):
        import tomllib
        root = Path(__file__).resolve().parents[2]
        with open(root / "process.toml", "rb") as stream:
            return tuple(tomllib.load(stream)["review"]["always"])

    def test_a_change_to_the_companion_alone_is_reviewed(self):
        self.assertTrue("spec-targets.md".startswith(self.always()))

    def test_the_specification_alone_does_not_name_it(self):
        self.assertFalse("spec-targets.md".startswith(("spec.md",)))


class Review(Clone):
    """Cross-provider review brief, verdict recording, patch-id stability,
    and enforcement in batch add and promote."""

    def setUp(self):
        super().setUp()
        (self.clone / "process.toml").write_text(
            '[review]\nlevel = "marked"\nalways = ["spec.md", "scripts/"]\n'
            '[tiers]\nsecond = "second-model"\n'
            '[roles]\nreview = { tier = "second", effort = "medium" }\n',
            encoding="utf-8")
        git(self.clone, "add", "process.toml")
        git(self.clone, "commit", "-q", "-m", "Add process.toml")
        git(self.clone, "push", "-q", "origin", "main")

    def test_parallel_close_needs_clean_reviewed_changes_and_still_blocks_landing(self):
        for name in (FIRST, SECOND):
            status, out = self.item("start", name, "--no-commit")
            self.assertEqual(status, 0, out)
        self.assertEqual(self.item("batch", "form", "parallel",
                                   "--integrator", "tester")[0], 0)
        add = ("batch", "add", "parallel", FIRST, SECOND)
        self.assertIn("no change to add", self.item(*add)[1])
        for name in (FIRST, SECOND):
            wt = Path(item.load(name)["worktree"])
            (wt / name).write_text("implementation")
            git(wt, "add", name)
            git(wt, "commit", "-qm", name)
            self.assertIn("needs a review", self.item(*add)[1])
            status, out = self.item("review", name, "--commit", git(wt, "rev-parse", "HEAD"),
                                    "--by", "reviewer", "--pass")
            self.assertEqual(status, 0, out)
        (wt / "unfinished").touch()
        self.assertIn("clean worktree", self.item(*add)[1])
        self.assertFalse(item.load("parallel")["batch"]["members"])
        (wt / "unfinished").unlink()
        status, out = self.item(*add)
        self.assertEqual(status, 0, out)
        batch = item.load("parallel")
        self.assertEqual(len(batch["batch"]["members"]), 2)
        commit = git(batch["worktree"], "rev-parse", "HEAD")
        items, _ = item.roadmap_items(item.roadmap_at(commit, batch["worktree"]))
        problems = item.batch_landing_problems(batch, commit, items, False)
        for name in (FIRST, SECOND):
            self.assertIn("close " + name, out)
            self.assertIn("member %s is not complete" % name, " ".join(problems))
            self.assertEqual(item.load(name)["in_batch"]["name"], "parallel")

    def test_member_cannot_carry_an_unreviewed_base_into_a_batch(self):
        status, out = self.item("start", "prior", "--work", "first")
        self.assertEqual(status, 0, out)
        prior = Path(item.load("prior")["worktree"])
        (prior / "spec.md").write_text("predecessor")
        git(prior, "add", "spec.md")
        git(prior, "commit", "-qm", "Predecessor")
        base = git(prior, "rev-parse", "HEAD")
        status, out = self.item("start", "later", "--work", "second", "--base", base)
        self.assertEqual(status, 0, out)
        wt = Path(item.load("later")["worktree"])
        (wt / "notes.txt").write_text("notes")
        git(wt, "add", "notes.txt")
        git(wt, "commit", "-qm", "Member")
        status, out = self.item("batch", "form", "chain", "--integrator", "tester")
        self.assertEqual(status, 0, out)
        status, out = self.item("batch", "add", "chain", "later")
        self.assertEqual(status, 1, out)
        self.assertIn("add its predecessor", out)
        self.assertFalse(item.load("chain")["batch"]["members"])
        status, out = self.item("review", "prior", "--commit", base,
                                "--by", "second-model", "--pass")
        self.assertEqual(status, 0, out)
        status, out = self.item("batch", "add", "chain", "prior", "later")
        self.assertEqual(status, 0, out)
        status, out = self.item("batch", "drop", "chain", "prior")
        self.assertEqual(status, 2, out)
        self.assertIn("add its predecessor", out)

    def test_promotion_accepts_member_started_on_integrator_commit(self):
        status, out = self.item("batch", "form", "chain", "--integrator", "tester")
        self.assertEqual(status, 0, out)
        wt = Path(item.load("chain")["worktree"])
        for name in ("first-member", "second-member"):
            base = git(wt, "rev-parse", "HEAD")
            status, out = self.item("start", name, "--work", name, "--base", base)
            self.assertEqual(status, 0, out)
            member = Path(item.load(name)["worktree"])
            (member / name).write_text(name)
            git(member, "add", name)
            git(member, "commit", "-qm", name)
            status, out = self.item("batch", "add", "chain", name)
            self.assertEqual(status, 0, out)
            if name == "first-member":
                git(wt, "commit", "--allow-empty", "-qm", "Integrator commit")
        git(wt, "push", "-q", "origin", "HEAD:refs/heads/chain")
        with mock.patch.object(item, "gh", return_value=[]), \
                mock.patch.object(item, "record_gates"):
            status, out = self.item("promote", "chain", "--dry-run")
        # No gate in this fixture, but the review check has run.
        self.assertEqual(status, 2, out)
        self.assertIn("gate", out)
        self.assertNotIn("review excludes", out)

    def test_chained_review_survives_base_landing_and_main_merge(self):
        # The predecessor touches review.always, but has yet to land.
        (self.clone / "spec.md").write_text("predecessor")
        git(self.clone, "add", "spec.md")
        git(self.clone, "commit", "-qm", "Predecessor")
        base = git(self.clone, "rev-parse", "HEAD")
        status, out = self.item("start", "chained", "--work", "tools",
                                "--base", base, "--no-fetch")
        self.assertEqual(status, 0, out)
        state = item.load("chained")
        wt = Path(state["worktree"])
        self.assertFalse(item.review_reason(state, base))
        (wt / "scripts").mkdir(exist_ok=True)
        helper = wt / "scripts/helper.py"
        helper.write_text("before")
        git(wt, "add", "scripts/helper.py")
        git(wt, "commit", "-qm", "Member")
        head = git(wt, "rev-parse", "HEAD")
        self.assertTrue(item.review_reason(state, head))
        brief = item.review_brief(state, head)
        self.assertIn("git diff %s...%s" % (base, head), brief)
        self.assertNotIn("spec.md |", brief)
        status, out = self.item("review", "chained", "--commit", head,
                                "--by", "second-model", "--pass")
        self.assertEqual(status, 0, out)
        state = item.load("chained")
        self.assertEqual(item.passing_review(state, head)["change"],
                         item.review_change_id(wt, base, head))
        git(self.clone, "push", "-q", "origin", "main")
        self.assertIsNotNone(item.passing_review(state, head))
        status, out = self.item("batch", "form", "batch-chain", "--integrator", "tester")
        self.assertEqual(status, 0, out)
        status, out = self.item("batch", "add", "batch-chain", "chained")
        self.assertEqual(status, 0, out)

        (self.clone / "other").write_text("unrelated")
        git(self.clone, "add", "other")
        git(self.clone, "commit", "-qm", "Unrelated")
        git(self.clone, "push", "-q", "origin", "main")
        git(wt, "merge", "-q", "--no-edit", "origin/main")
        self.assertIsNotNone(item.passing_review(state, "HEAD"))
        helper.write_text("after")
        git(wt, "commit", "-qam", "Changed member")
        self.assertIsNone(item.passing_review(state, "HEAD"))

    def test_review_brief_verdict_and_patch_id_stability(self):
        self.assertEqual(self.item("start", FIRST, "--no-fetch")[0], 0)
        state = item.load(FIRST)
        wt = Path(state["worktree"])
        (wt / "scripts").mkdir(exist_ok=True)
        (wt / "scripts/helper.py").write_text("print('hi')\n", encoding="utf-8")
        git(wt, "add", "scripts/helper.py")
        git(wt, "commit", "-q", "-m", "Add helper")
        head = git(wt, "rev-parse", "HEAD")
        # Brief generation
        status, out = self.item("review", FIRST)
        self.assertEqual(status, 0, out)
        self.assertIn("# Review: " + FIRST, out)
        self.assertIn("scripts/helper.py", out)
        self.assertTrue((item.item_directory(FIRST) / "review-brief.md").is_file())
        # Review is required because scripts/ is in review.always
        self.assertTrue(item.review_reason(state, head))
        self.assertIsNone(item.passing_review(state, head))
        # Fail without findings is refused
        status, out = self.item("review", FIRST, "--commit", head[:12],
                                "--by", "second-model", "--fail")
        self.assertEqual(status, 2)
        self.assertIn("--findings", out)
        # Record fail with findings
        findings = Path(self.scratch.name) / "findings.md"
        findings.write_text("1. missing docstring\n", encoding="utf-8")
        status, out = self.item("review", FIRST, "--commit", head[:12],
                                "--by", "second-model", "--fail",
                                "--findings", str(findings))
        self.assertEqual(status, 0, out)
        self.assertIsNone(item.passing_review(item.load(FIRST), head))
        # Record pass on same commit
        status, out = self.item("review", FIRST, "--commit", head[:12],
                                "--by", "second-model", "--pass")
        self.assertEqual(status, 0, out)
        self.assertIsNotNone(item.passing_review(item.load(FIRST), head))
        # Stale commit is refused
        (wt / "scripts/helper.py").write_text("print('hi2')\n", encoding="utf-8")
        git(wt, "commit", "-q", "-am", "Edit helper")
        new_head = git(wt, "rev-parse", "HEAD")
        self.assertIsNone(item.passing_review(item.load(FIRST), new_head))
        status, out = self.item("review", FIRST, "--commit", head[:12],
                                "--by", "second-model", "--pass")
        self.assertEqual(status, 2)
        self.assertIn("moved", out)
        # Verdict flags without --pass/--fail are refused
        status, out = self.item("review", FIRST, "--commit", new_head[:12],
                                "--by", "second-model")
        self.assertEqual(status, 2)
        self.assertIn("belong with --pass or --fail", out)

    def test_review_enforced_in_batch_add_and_promote(self):
        self.assertEqual(self.item("start", FIRST, "--no-fetch")[0], 0)
        state = item.load(FIRST)
        wt = Path(state["worktree"])
        (wt / "scripts").mkdir(exist_ok=True)
        (wt / "scripts/helper.py").write_text("print('hi')\n", encoding="utf-8")
        # Mark FIRST complete in ROADMAP.md
        rm = (wt / "ROADMAP.md").read_text(encoding="utf-8")
        (wt / "ROADMAP.md").write_text(
            rm.replace("Status: active", "Status: complete\n\nDone: done.", 1),
            encoding="utf-8")
        git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", "Close FIRST")
        head = git(wt, "rev-parse", "HEAD")
        # batch add refuses unreviewed item touching review.always
        self.assertEqual(self.item("batch", "form", "batch-rev",
                                   "--integrator", "tester")[0], 0)
        status, out = self.item("batch", "add", "batch-rev", FIRST)
        self.assertEqual(status, 1, out)
        self.assertIn("needs a review", out)
        # Passing review lets batch add succeed
        self.assertEqual(self.item("review", FIRST, "--commit", head[:12],
                                   "--by", "second-model", "--pass")[0], 0)
        status, out = self.item("batch", "add", "batch-rev", FIRST)
        self.assertEqual(status, 0, out)
        # If the member edits further without a new review, batch promote refuses
        (wt / "scripts/helper.py").write_text("print('edited')\n", encoding="utf-8")
        git(wt, "commit", "-q", "-am", "Unreviewed edit")
        bstate = item.load("batch-rev")
        bwt = Path(bstate["worktree"])
        git(bwt, "push", "-q", "origin", "HEAD:refs/heads/batch-rev")
        bhead = git(bwt, "rev-parse", "HEAD")
        bstate["gates"].append({"run": 10, "kind": "software", "commit": bhead,
                                "tree": git(bwt, "rev-parse", bhead + "^{tree}"),
                                "status": "completed", "conclusion": "success"})
        item.save(bstate)
        saved_listing = item.complete_listing
        saved_record = item.record_gates
        saved_moves = item.unrecorded_figures
        item.complete_listing = lambda run: None
        item.record_gates = lambda st, c: None
        item.unrecorded_figures = lambda run: {}
        try:
            with mock.patch.object(item, "gh", return_value=[]):
                status, out = self.item("promote", "batch-rev", "--dry-run")
            self.assertEqual(status, 2, out)
            self.assertIn("needs a review", out)
        finally:
            item.complete_listing = saved_listing
            item.record_gates = saved_record
            item.unrecorded_figures = saved_moves

    def test_board_record_change_requires_boards_and_tier2_does_not(self):
        self.assertEqual(self.item("start", FIRST, "--no-fetch")[0], 0)
        state = item.load(FIRST)
        wt = Path(state["worktree"])
        (wt / "ordinary.txt").write_text("ok\n", encoding="utf-8")
        git(wt, "add", "ordinary.txt")
        git(wt, "commit", "-q", "-m", "Ordinary change")
        head = git(wt, "rev-parse", "HEAD")
        state["gates"].append({"run": 1, "kind": "software", "commit": head,
                               "tree": git(wt, "rev-parse", head + "^{tree}"),
                               "status": "completed", "conclusion": "success"})
        saved_listing = item.complete_listing
        saved_moves = item.unrecorded_figures
        item.complete_listing = lambda run: None
        item.unrecorded_figures = lambda run: {}
        try:
            # Ordinary Tier 2 change passes evidence without boards
            self.assertEqual(item.evidence(state, head), [])
            # Changing a board record.json requires boards
            rec = wt / "environments/boards/rp2040/record.json"
            rec.parent.mkdir(parents=True, exist_ok=True)
            rec.write_text("{}\n", encoding="utf-8")
            git(wt, "add", str(rec))
            git(wt, "commit", "-q", "-m", "Update board record")
            head2 = git(wt, "rev-parse", "HEAD")
            state["gates"].append({"run": 2, "kind": "software", "commit": head2,
                                   "tree": git(wt, "rev-parse", head2 + "^{tree}"),
                                   "status": "completed", "conclusion": "success"})
            problems = item.evidence(state, head2)
            self.assertTrue(any("no passed boards dispatch" in p for p in problems), problems)
        finally:
            item.complete_listing = saved_listing
            item.unrecorded_figures = saved_moves


if __name__ == "__main__":
    unittest.main()
