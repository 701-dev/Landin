#!/usr/bin/env python3
"""The gate reuses a pass only for a declared explanatory change.

scripts/gate_inputs.py leaves the content of four top-level documents out
of the key.  That is sound only while no skippable lane reads them, so the
last class here names every tracked file that mentions one, and a new one
is a decision rather than an accident; DecisionReaders does the same for
the decision register's prose, which the key counts by its runs alone.
Key holds the key to every other difference.  Decide holds reuse to GitHub's record of a push run, of main
or of another branch, that ran every lane, never to anything a pull
request writes, and to a trusted `Gate: explanatory` on every commit
since, so a semantic edit nobody declared runs everything.  Workflow
holds the reuse list to every job the aggregate needs but the physical
ones, which are never reused, and every job's condition to the event's
scope.  Scope holds which events reach the boards.  Verdict holds the gate
to the shapes a reused pass, a boards-only run and a board-scope event may
have, and Bundles the provenance the rig checks before a board runs.
"""
import ast
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import io
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parent))
from temporary_git import environment   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gate_inputs", ROOT / "scripts/gate_inputs.py")
gate_inputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate_inputs)
#  Seconds before a subprocess here is called hung.  It ends in well under
#  a second on an idle host; the limit only stops a hang, and is wide
#  because scripts/script_tests.py's own workers load the host.
HANG = 300


def git(cwd, *arguments):
    #  No detached maintenance after a commit: temporary_git.py says why.
    return subprocess.run(["git", *arguments], cwd=cwd, env=environment(), check=True,
                          stdout=subprocess.PIPE, text=True).stdout.strip()


class Key(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        git(self.root, "init", "-q")
        for name in gate_inputs.CONTENT_FREE:
            self.write(name, "the first text\n")
        self.write("spec.md", "a rule\n")
        self.write("docs/README.md", "a nested readme\n")
        self.write("compiler/main.adb", "procedure Main is begin null; end;\n")
        self.first = self.commit()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "x")
        return git(self.root, "rev-parse", "HEAD")

    def same(self):
        return (gate_inputs.key(self.first, self.root)
                == gate_inputs.key(self.commit(), self.root))

    def test_the_four_documents_contents_do_not_count(self):
        #  Review 2's counterexamples among them: a semantic claim in one of
        #  these files is checked by check.py and review, not by a lane.
        self.write("README.md", "Cortex-M4 with 512 KB of flash\n")
        self.write("ROADMAP.md", "a new acceptance claim\n")
        self.write("handoff.md", "Statements need terminators.\n")
        self.write("AGENTS.md", "")
        self.assertTrue(self.same())

    def test_the_roadmap_tree_does_not_count_at_all(self):
        #  A register row is a file: adding, editing and deleting one is
        #  ROADMAP.md's kind of change.
        self.write("roadmap/register/SR-0.md", "a row\n")
        self.write("roadmap/questions/Q9.md", "a question\n")
        #  A close regenerates the overview, and an input is frozen prose.
        self.write("roadmap/register.md", "the overview\n")
        self.write("roadmap/inputs/a-list.md", "an input\n")
        self.assertTrue(self.same())
        base = self.commit()
        (self.root / "roadmap/register/SR-0.md").unlink()
        self.assertEqual(gate_inputs.key(base, self.root),
                         gate_inputs.key(self.commit(), self.root))
        #  A candidate's own key still counts it.
        self.write("roadmap/register/SR-0.md", "a row again\n")
        self.assertNotEqual(gate_inputs.key(base, self.root, content_free=()),
                            gate_inputs.key(self.commit(), self.root,
                                            content_free=()))

    def test_the_unread_guides_and_the_site_do_not_count(self):
        #  D1648: guides no lane reads, by content; the site's renderer
        #  whole, paths included.
        self.write("docs/process.md", "a new step\n")
        self.write("docs/measurement.md", "a new class\n")
        self.write("docs/site/render_html.py", "print('page')\n")
        self.assertTrue(self.same())

    def test_the_guides_a_lane_reads_count(self):
        for name in ("docs/commands.md", "docs/library.md", "docs/format.md",
                     "docs/from-c.md"):
            with self.subTest(name=name):
                self.assertNotIn(name, gate_inputs.CONTENT_FREE)
                self.write(name, "changed\n")
                self.assertFalse(self.same())
                git(self.root, "reset", "-q", "--hard", self.first)

    def test_cycles_baselines_do_not_count_and_other_baselines_do(self):
        #  D1650: only timing.py reads the cycles, from the base commit.
        self.write("compiler/tests/measure/baselines/esp32.cycles.json", "{}\n")
        self.assertTrue(self.same())
        self.write("compiler/tests/measure/baselines/esp32.size.json", "{}\n")
        self.assertFalse(self.same())
        git(self.root, "reset", "-q", "--hard", self.first)
        self.write("compiler/tests/measure/baselines/x/esp32.cycles.json", "{}\n")
        self.assertFalse(self.same())

    def test_the_measured_key_leaves_out_the_size_and_instruction_baselines(self):
        #  D2854: the key a recording commit is held to leaves out the
        #  files it records, and nothing else.
        self.write("compiler/tests/measure/baselines/cortex-m0.size.json", "{}\n")
        self.write("compiler/tests/measure/baselines/cortex-m0.instructions.json", "{}\n")
        changed = self.commit()
        self.assertEqual(gate_inputs.key(self.first, self.root, measured=True),
                         gate_inputs.key(changed, self.root, measured=True))
        self.assertNotEqual(gate_inputs.key(self.first, self.root),
                            gate_inputs.key(changed, self.root))
        self.write("compiler/tests/measure/workloads.json", "{}\n")
        self.assertNotEqual(gate_inputs.key(self.first, self.root, measured=True),
                            gate_inputs.key(self.commit(), self.root, measured=True))

    def register(self, prose, held_prose="it reads this table",
                 grammar="keyword ::= \"if\"", table="| a | b |"):
        return ("# spec\n\n%s\n\n%s\n\n## DECISIONS: X\n\n"
                "### D1 — A rule\n\n%s\n\n%s\n\n    code\n\n"
                "### D255 — A level\n\n%s\n\n| family | level |\n"
                % (grammar, gate_inputs.REGISTER, prose, table, held_prose))

    def citations(self, text, held="Chosen: static"):
        return ("landin-citations 1\nsource ab\n"
                "C\t10\tComments\ttour.md\tpage\ta construct's text\n"
                "D\t1\tA rule\tDecisions: X\tpage\t%s\n"
                "D\t280\tStatic\tDecisions: X\tpage\t%s\n" % (text, held))

    def test_the_decision_registers_prose_does_not_count(self):
        #  D5980: an answer recorded in a decision's sentence, reworded
        #  and reflowed, and the text citations.txt copies of it.
        self.write("spec.md", self.register("The maintainer's default\nuntil answered."))
        self.write("citations.txt", self.citations("The default until answered."))
        self.first = self.commit()
        self.write("spec.md", self.register(
            "The maintainer chose this\non 2026-12-08,\n\nand said why."))
        self.write("citations.txt", self.citations("Chosen on 2026-12-08."))
        self.assertTrue(self.same())
        #  The candidate's key still counts every byte.
        self.assertNotEqual(
            gate_inputs.key(self.first, self.root, content_free=()),
            gate_inputs.key("HEAD", self.root, content_free=()))

    def test_what_a_lane_reads_of_the_register_counts(self):
        prose = "A rule."
        self.write("spec.md", self.register(prose))
        self.write("citations.txt", self.citations(prose))
        self.first = self.commit()
        for name, text in (
                ("spec.md", self.register(prose, held_prose="reworded")),
                ("spec.md", self.register(prose, table="| a | c |")),
                ("spec.md", self.register(prose, grammar="keyword ::= \"of\"")),
                ("spec.md", self.register(prose).replace("A rule\n", "A law\n")),
                ("spec.md", self.register(prose).replace("    code", "    edoc")),
                ("spec.md", self.register(prose) + "### D2 — Another\n"),
                ("citations.txt", self.citations(prose, held="Chosen: dynamic")),
                ("citations.txt", self.citations(prose).replace(
                    "a construct's", "the construct's")),
                ("citations.txt", self.citations(prose).replace("A rule", "A law")),
                ("citations.txt", self.citations(prose).replace("source ab", "source cd"))):
            with self.subTest(name=name, text=text):
                self.write(name, text)
                self.assertFalse(self.same())
                git(self.root, "reset", "-q", "--hard", self.first)

    def test_same_prose_says_which_file_differs_only_in_prose(self):
        #  item.py merge-main names the paths that make a tree new.
        self.write("spec.md", self.register("A rule."))
        older = self.commit()
        self.write("spec.md", self.register("A rule,\nreworded."))
        newer = self.commit()
        self.assertTrue(gate_inputs.same_prose("spec.md", older, newer, self.root))
        self.write("spec.md", self.register("A rule.", table="| c | d |"))
        self.assertFalse(gate_inputs.same_prose("spec.md", newer, self.commit(),
                                                self.root))
        self.assertFalse(gate_inputs.same_prose("citations.txt", older, newer,
                                                self.root))

    def test_a_register_not_in_its_shape_counts_whole(self):
        for text in ("no register here\n", self.register("x") + gate_inputs.REGISTER
                     + "\n", self.register("x") + "```\nopen fence\n"):
            with self.subTest(text=text):
                self.assertIsNone(gate_inputs.register_free(text))
        for text in ("not citations\n", self.citations("x") + "D\t2\tfive\tfields\tonly\n"):
            with self.subTest(text=text):
                self.assertIsNone(gate_inputs.citations_free(text))

    def test_any_other_content_counts(self):
        for name in ("spec.md", "docs/README.md", "compiler/main.adb"):
            with self.subTest(name=name):
                self.write(name, "changed\n")
                self.assertFalse(self.same())
                git(self.root, "reset", "-q", "--hard", self.first)

    def test_candidate_key_includes_the_four_documents(self):
        original = gate_inputs.key(self.first, self.root, content_free=())
        self.write("README.md", "changed explanation\n")
        self.assertNotEqual(original, gate_inputs.key(self.commit(), self.root,
                                                    content_free=()))

    def test_a_new_file_counts(self):
        self.write("compiler/extra.adb", "")
        self.assertFalse(self.same())

    def test_deleting_or_renaming_one_of_the_four_counts(self):
        (self.root / "AGENTS.md").unlink()
        self.assertFalse(self.same())
        git(self.root, "reset", "-q", "--hard", self.first)
        git(self.root, "mv", "ROADMAP.md", "ROADMAP2.md")
        self.assertFalse(self.same())

    def test_a_mode_counts(self):
        (self.root / "README.md").chmod(0o755)
        self.assertFalse(self.same())

    def test_a_tree_that_cannot_be_read_is_an_error(self):
        # Git's own refusal is the evidence; it is kept out of a passing
        # run's output rather than printed as if a control had failed.
        run = subprocess.run

        def quiet(*arguments, **options):
            return run(*arguments, **dict(options, stderr=subprocess.PIPE))
        with mock.patch.object(gate_inputs.subprocess, "run", quiet), \
                self.assertRaises(subprocess.CalledProcessError) as raised:
            gate_inputs.key("0" * 40, self.root)
        self.assertIn(b"not a tree object", raised.exception.stderr)


NOW = datetime(2026, 10, 4, 12, tzinfo=timezone.utc)
LANES = ("compiler", "darwin-host (debug)", "darwin-host (release)")
#  A main run at BASE; main has since moved to MAIN; the pull request's head
#  is HEAD; GitHub checked out MERGE, whose parents are MAIN and HEAD.
BASE, MAIN, HEAD, MERGE = "b" * 40, "m" * 40, "h" * 40, "e" * 40
EXPLANATORY = "Reword the introduction\n\nGate: explanatory\n"


class Decide(unittest.TestCase):
    """GitHub's API as a table, so each condition can be broken alone."""

    def setUp(self):
        self.run = {"id": 1, "head_sha": BASE, "event": "push",
                    "head_branch": "main", "conclusion": "success",
                    "html_url": "https://example/run/1",
                    "run_started_at": (NOW - timedelta(days=1)).isoformat()}
        self.jobs = [{"name": name, "conclusion": "success"} for name in LANES]
        self.total = None
        #  The commits from BASE to each tip, and how each tip relates to it.
        self.histories = {HEAD: [EXPLANATORY], MAIN: []}
        self.statuses = {HEAD: "ahead", MAIN: "identical"}
        self.keys = {BASE: "k", "HEAD": "k"}
        self.event_name = "pull_request"
        self.event = {"pull_request": {
            "author_association": "OWNER",
            "head": {"sha": HEAD, "repo": {"full_name": "701-dev/Landin"}},
            "base": {"repo": {"full_name": "701-dev/Landin"}}}}
        self.checked_out = (MERGE, [MAIN, HEAD])
        self.asked = []
        #  What GitHub records of each commit's files (`records_only`), of
        #  each job's annotations by its id, and of runs other than
        #  self.run, by id: (run, jobs), as a kept job's run is.
        self.files = {}
        self.annotations = {}
        self.others = {}

    def api(self, path):
        self.asked.append(path)
        if path.startswith("actions/workflows/"):
            return {"workflow_runs": [self.run]}
        if path.startswith("commits/"):
            return {"files": [{"filename": name, "status": "modified"}
                              for name in self.files.get(path[len("commits/"):],
                                                         ["README.md"])]}
        if path.startswith("check-runs/"):
            return self.annotations.get(int(path.split("/")[1]), [])
        found = re.fullmatch(r"actions/runs/(\d+)", path)
        if found:
            return self.others[int(found[1])][0]
        found = re.match(r"actions/runs/(\d+)/jobs", path)
        if found and int(found[1]) in self.others:
            jobs = self.others[int(found[1])][1]
            return {"total_count": len(jobs), "jobs": jobs if path.endswith("page=1")
                    else []}
        if path.startswith("actions/runs/"):
            #  Only every attempt's listing is read, a page at a time: the
            #  latest filter once answered three of a run's 47 jobs.
            self.assertIn("filter=all", path)
            total = len(self.jobs) if self.total is None else self.total
            #  In pages GitHub answers: a hundred-job page of a long run
            #  was answered 502.
            self.assertIn("per_page=%d&" % gate_inputs.PAGE, path)
            self.assertLessEqual(gate_inputs.PAGE, 30)
            page = int(path.rsplit("page=", 1)[1])
            size = gate_inputs.PAGE
            return {"total_count": total,
                    "jobs": self.jobs[(page - 1) * size:page * size]}
        for (older, newer), status in getattr(self, "ancestry", {}).items():
            if path == "compare/%s...%s" % (older, newer):
                return {"status": status, "total_commits": 0, "commits": []}
        for tip, messages in self.histories.items():
            if path == "compare/%s...%s" % (BASE, tip):
                commits = [{"sha": "%040d" % n, "commit": {"message": m}}
                           for n, m in enumerate(messages)]
                return {"status": self.statuses[tip],
                        "total_commits": len(commits), "commits": commits}
        raise AssertionError(path)

    def decide(self):
        return gate_inputs.decide(self.event_name, self.event, self.api,
                                  self.keys.get, self.checked_out, "gate.yml",
                                  LANES, NOW)[0]

    def test_a_declared_change_after_a_full_main_run_is_reused(self):
        self.assertTrue(self.decide())
        self.assertIn("actions/workflows/gate.yml/runs?event=push"
                      "&status=success&per_page=30", self.asked)

    def test_a_push_to_main_is_trusted_by_having_happened(self):
        self.event_name = "push"
        self.event = {"ref": "refs/heads/main", "after": HEAD}
        self.checked_out = (HEAD, [BASE])
        self.assertTrue(self.decide())

    #  Review 1's first finding: a pull request could save the record its
    #  next run trusted.  The record is now a run, and only a push to main
    #  that ran and passed every lane is one.
    def test_a_pull_request_run_is_no_record(self):
        self.run["event"] = "pull_request"
        self.assertFalse(self.decide())

    def test_a_future_run_is_no_record(self):
        self.run["run_started_at"] = (NOW + timedelta(seconds=1)).isoformat()
        self.assertFalse(self.decide())

    #  A documents-only commit that closes an item after its branch's
    #  full gate takes that run as its base, as it would main's.
    def test_a_full_run_of_another_branch_is_a_record(self):
        self.run["head_branch"] = "topic"
        self.assertTrue(self.decide())

    def test_a_run_of_no_branch_is_no_record(self):
        self.run["head_branch"] = None
        self.assertFalse(self.decide())

    def test_a_branch_push_may_use_the_exception(self):
        self.run["head_branch"] = "topic"
        self.event_name = "push"
        self.event = {"ref": "refs/heads/topic", "after": HEAD}
        self.checked_out = (HEAD, [BASE])
        self.assertTrue(self.decide())
        #  Ancestry and the declarations hold it as they hold main.
        self.statuses[HEAD] = "diverged"
        self.assertFalse(self.decide())
        self.statuses[HEAD] = "ahead"
        self.histories[HEAD] = [EXPLANATORY, "Make statements need terminators\n"]
        self.assertFalse(self.decide())
        #  And a weakened workflow only by a tree that still carries it.
        self.histories[HEAD] = [EXPLANATORY]
        self.keys["HEAD"] = "a tree whose workflow differs"
        self.assertFalse(self.decide())

    def test_a_run_that_reused_is_no_record(self):
        for job in self.jobs:
            job["conclusion"] = "skipped"
        self.assertFalse(self.decide())

    def test_a_run_missing_one_lane_is_no_record(self):
        self.jobs = self.jobs[:1]
        self.assertFalse(self.decide())

    #  Review 2's second finding: one successful leg stood for its matrix.
    #  Each leg is now required by its exact name.
    def test_a_run_missing_one_matrix_leg_is_no_record(self):
        for leg in ("darwin-host (debug)", "darwin-host (release)"):
            with self.subTest(leg=leg):
                self.jobs = [{"name": name, "conclusion": "success"}
                             for name in LANES if name != leg]
                self.assertFalse(self.decide())

    def test_a_leg_is_not_its_matrix_prefix(self):
        self.jobs = [{"name": "compiler", "conclusion": "success"},
                     {"name": "darwin-host (debug, again)", "conclusion": "success"},
                     {"name": "darwin-host (release)", "conclusion": "success"}]
        self.assertFalse(self.decide())

    def test_a_truncated_job_listing_is_no_record(self):
        self.total = len(self.jobs) + 1
        self.assertFalse(self.decide())

    def test_a_listing_without_a_total_is_no_record(self):
        original = self.api

        def untotalled(path):
            answer = original(path)
            answer.pop("total_count", None)
            return answer
        self.api = untotalled
        self.assertFalse(self.decide())

    def test_a_job_named_twice_is_no_record(self):
        self.jobs.append({"name": "compiler", "conclusion": "success"})
        self.assertFalse(self.decide())

    def test_a_listing_longer_than_a_page_is_read_whole(self):
        self.jobs += [{"name": "lane %d" % n, "conclusion": "success"}
                      for n in range(150)]
        self.assertTrue(self.decide())
        self.assertTrue(any(path.endswith("page=2") for path in self.asked))

    def test_a_run_of_four_attempts_is_read_whole(self):
        #  193 jobs over four attempts was the run whose listing GitHub
        #  refused in hundred-job pages; more than one such run fits.
        self.jobs = [{"name": name, "conclusion": "success", "run_attempt": n}
                     for n in (1, 2, 3, 4) for name in LANES] * 40
        self.jobs = [dict(job, name="%s %d" % (job["name"], index // 4))
                     if index >= len(LANES) * 4 else job
                     for index, job in enumerate(self.jobs)]
        self.assertGreater(len(self.jobs), 193 * 2)
        self.assertTrue(self.decide())

    def test_a_job_counts_by_its_latest_attempt(self):
        #  A leg that failed and passed on its rerun is a pass, and one
        #  that passed and then failed is not.
        self.jobs = ([{"name": name, "conclusion": "failure", "run_attempt": 1}
                      for name in LANES]
                     + [{"name": name, "conclusion": "success", "run_attempt": 2}
                        for name in LANES])
        self.assertTrue(self.decide())
        for job in self.jobs:
            job["conclusion"] = ("success" if job["run_attempt"] == 1
                                 else "failure")
        self.assertFalse(self.decide())

    def test_a_failed_matrix_leg_is_no_record(self):
        self.jobs[2]["conclusion"] = "failure"
        self.assertFalse(self.decide())

    def test_a_record_older_than_a_week_is_none(self):
        self.run["run_started_at"] = (NOW - timedelta(days=8)).isoformat()
        self.assertFalse(self.decide())

    #  Review 1's second finding: a semantic edit kept the key and was
    #  skipped.  Nothing reads the sentence; an edit nobody declared runs
    #  every lane, whatever it says.
    def test_an_undeclared_commit_runs_everything(self):
        self.histories[HEAD] = ["Make statements need terminators\n"]
        self.assertFalse(self.decide())

    def test_one_undeclared_commit_among_declared_ones_runs_everything(self):
        self.histories[HEAD] = [EXPLANATORY, "Target Cortex-M4 with 512 KB\n",
                                EXPLANATORY]
        self.assertFalse(self.decide())

    def test_the_declaration_is_a_line_of_its_own(self):
        for message in ("Gate: explanatory, mostly\n", "Say Gate: explanatory\n",
                        "x\n\ngate: Explanatory\n"):
            with self.subTest(message=message):
                self.histories[HEAD] = [message]
                self.assertFalse(self.decide())

    def test_a_comparison_longer_than_its_listing_runs_everything(self):
        original = self.api

        def truncated(path):
            answer = original(path)
            if path.startswith("compare/"):
                answer["total_commits"] += 1
            return answer
        self.api = truncated
        self.assertFalse(self.decide())

    def test_an_untrusted_author_cannot_declare(self):
        for association in ("CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "NONE"):
            with self.subTest(association=association):
                self.event["pull_request"]["author_association"] = association
                self.assertFalse(self.decide())
        self.assertEqual(self.asked, [])

    def test_a_branch_in_a_fork_is_never_reused(self):
        self.event["pull_request"]["head"]["repo"]["full_name"] = "someone/Landin"
        self.assertFalse(self.decide())
        self.assertEqual(self.asked, [])

    def test_other_events_are_never_reused(self):
        for name, event in (("workflow_dispatch", {}),
                            ("push", {"ref": "refs/tags/v1", "after": HEAD})):
            with self.subTest(name=name):
                self.event_name, self.event = name, event
                self.assertFalse(self.decide())

    #  Review 2's first finding: main moved past the run, by a semantic
    #  edit nobody declared, and the pull request's merge tree carries it.
    #  The head's history alone does not show it; the merge's first parent
    #  does.
    def test_an_undeclared_main_side_commit_runs_everything(self):
        self.histories[MAIN] = ["Make statements need terminators\n"]
        self.statuses[MAIN] = "ahead"
        self.assertFalse(self.decide())

    def test_declared_commits_on_both_sides_are_reused(self):
        self.histories[MAIN] = [EXPLANATORY]
        self.statuses[MAIN] = "ahead"
        self.assertTrue(self.decide())

    def test_a_tip_that_is_not_ahead_of_the_run_runs_everything(self):
        for status in ("behind", "diverged"):
            with self.subTest(status=status):
                self.statuses[MAIN] = status
                self.assertFalse(self.decide())

    def test_a_checkout_that_is_not_the_merge_runs_everything(self):
        for checked_out in ((HEAD, [BASE]), (MERGE, [MAIN, "x" * 40]),
                            (MERGE, [MAIN, HEAD, "x" * 40])):
            with self.subTest(checked_out=checked_out):
                self.checked_out = checked_out
                self.assertFalse(self.decide())

    def test_a_push_checkout_must_be_the_pushed_commit(self):
        self.event_name = "push"
        self.event = {"ref": "refs/heads/main", "after": HEAD}
        self.checked_out = (MERGE, [HEAD])
        self.assertFalse(self.decide())

    def test_more_than_the_four_documents_runs_everything(self):
        self.keys["HEAD"] = "other"
        self.assertFalse(self.decide())

    def test_an_error_says_reuse_false(self):
        environment = {"GITHUB_EVENT_PATH": "/nonexistent", "GITHUB_EVENT_NAME": "push"}
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/gate_inputs.py"), "reuse",
                 "gate.yml", "compiler"], cwd=directory, text=True,
                env=dict(os.environ, **environment), stdout=subprocess.PIPE,
                stderr=subprocess.PIPE)
        self.assertEqual((result.returncode, result.stdout),
                         (0, "reuse=false\nrelease-hashes=false\nmoves=\n"))

    def test_the_runs_commits_are_fetched_once_together(self):
        #  One `git fetch` for every commit not yet here, and none again
        #  when a decider keys one of them; GitHub is asked once per path.
        calls = []

        here = {"ee^{commit}"}

        def run(command, **_):
            if command[:3] == ["git", "cat-file", "-e"]:
                return subprocess.CompletedProcess(command, 0 if command[3] in here else 1)
            calls.append(command)
            return subprocess.CompletedProcess(command, 0)
        with mock.patch.object(gate_inputs, "FETCHED", {"HEAD", "aa"}), \
                mock.patch.object(gate_inputs.subprocess, "run", run), \
                mock.patch.object(gate_inputs, "key", lambda rev, **_: "k" + rev):
            gate_inputs.prefetch(["bb", "aa", "cc", "bb"])
            self.assertEqual(calls, [["git", "fetch", "-q", "--no-tags", "--depth=1",
                                      "origin", "bb", "cc"]])
            self.assertEqual(gate_inputs.fetched_key("cc"), "kcc")
            self.assertEqual(len(calls), 1)
            gate_inputs.fetched_key("dd")
            self.assertEqual(calls[-1][-1], "dd")
            #  A commit the clone has is not fetched (`would_reuse`).
            gate_inputs.fetched_key("ee")
            self.assertEqual(calls[-1][-1], "dd")
        asked = []
        with mock.patch.object(gate_inputs, "ANSWERS", {}), \
                mock.patch.object(gate_inputs, "fetch_github",
                                  lambda path: asked.append(path) or {"p": path}):
            gate_inputs.github("a")
            self.assertEqual(gate_inputs.github("a"), {"p": "a"})
            self.assertEqual(asked, ["a"])

    def refusing(self, code, answers=0):
        """A fetch refusing with CODE, for ever or until ANSWERS requests."""
        made = []

        def fetch(path):
            made.append(path)
            if answers and len(made) >= answers:
                return {"answered": len(made)}
            error = urllib.error.HTTPError("https://example/" + path, code,
                                           "Bad Gateway", None, None)
            #  Closed here, not left to the collector, whose ResourceWarning
            #  scripts/script_tests.py counts as a failure.
            self.addCleanup(error.close)
            raise error
        return fetch, made

    def test_a_server_error_is_asked_again(self):
        fetch, made = self.refusing(502, answers=3)
        waits = []
        with mock.patch("sys.stderr", new_callable=io.StringIO) as said:
            answer = gate_inputs.asked("actions/runs/1/jobs?page=1", fetch,
                                       sleep=waits.append)
        self.assertEqual(answer, {"answered": 3})
        self.assertEqual(len(waits), 2)
        self.assertIn("GET actions/runs/1/jobs?page=1: HTTP 502 Bad Gateway; "
                      "asking again (2 of 4)", said.getvalue())

    def test_a_server_error_is_asked_a_bounded_number_of_times(self):
        fetch, made = self.refusing(502)
        with mock.patch("sys.stderr", new_callable=io.StringIO), \
                self.assertRaises(gate_inputs.Unanswered) as raised:
            gate_inputs.asked("actions/runs/1/jobs?page=1", fetch,
                              sleep=lambda seconds: None)
        self.assertEqual(len(made), gate_inputs.TRIES)
        self.assertEqual(str(raised.exception),
                         "GET actions/runs/1/jobs?page=1: HTTP 502 Bad Gateway, "
                         "asked 4 times")

    def test_a_refusal_that_is_no_server_error_is_not_asked_again(self):
        fetch, made = self.refusing(403)
        with self.assertRaises(gate_inputs.Unanswered) as raised:
            gate_inputs.asked("compare/a...b", fetch, sleep=self.fail)
        self.assertEqual(len(made), 1)
        self.assertIn("GET compare/a...b: HTTP 403", str(raised.exception))

    def test_a_check_that_cannot_ask_says_so_and_runs_every_lane(self):
        #  Nothing listens on the port, so the first request to the API
        #  this names gets no answer.  No request leaves the host.
        with tempfile.TemporaryDirectory() as directory:
            git(directory, "init", "-q")
            Path(directory, "file").write_text("content\n")
            git(directory, "add", "file")
            git(directory, "commit", "-q", "-m", "one")
            event = Path(directory, "event.json")
            event.write_text(json.dumps({
                "ref": "refs/heads/candidate",
                "after": git(directory, "rev-parse", "HEAD")}))
            listener = socket.socket()
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            listener.close()
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/gate_inputs.py"), "reuse",
                 "gate.yml", "compiler"], cwd=directory, text=True,
                env=dict(os.environ, GITHUB_EVENT_PATH=str(event),
                         GITHUB_EVENT_NAME="push", GH_TOKEN="none",
                         GITHUB_REPOSITORY="example/example",
                         GITHUB_API_URL="http://127.0.0.1:%d" % port),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=HANG)
        self.assertEqual((result.returncode, result.stdout),
                         (0, "reuse=false\nrelease-hashes=false\nmoves=\n"))
        self.assertIn("gate_inputs: could not ask GitHub whether a pass may "
                      "be reused, so every lane runs (GET actions/workflows/"
                      "gate.yml/runs?event=push&status=success&per_page=30: "
                      "URLError", result.stderr)
        self.assertIn("::warning title=The reuse check could not ask GitHub::",
                      result.stderr)


class BoardsReuse(unittest.TestCase):
    """D1647: main's push takes the boards of a passed board-scope run."""

    BOARDS = gate_inputs.board_jobs()
    api = Decide.api

    def setUp(self):
        Decide.setUp(self)
        self.run.update(event="workflow_dispatch", head_branch="topic")
        self.jobs = [{"name": name, "conclusion": "success"}
                     for name in self.BOARDS + gate_inputs.AGREEMENT]
        self.event_name = "push"
        self.event = {"ref": "refs/heads/main", "after": HEAD}
        self.checked_out = (HEAD, [BASE])
        self.histories = {HEAD: [EXPLANATORY]}
        self.statuses = {HEAD: "ahead"}
        #  The whole tree differs (a declared explanatory edit) unless a
        #  case makes it identical.
        self.whole = {BASE: "w0", "HEAD": "w1"}

    def decide(self):
        return gate_inputs.decide_boards(
            self.event_name, self.event, self.api, self.keys.get,
            self.whole.get, self.checked_out, "gate.yml", NOW)[0]

    def test_an_identical_tree_takes_the_dispatch_boards(self):
        self.whole["HEAD"] = "w0"
        self.keys["HEAD"] = "other"
        self.histories[HEAD] = ["not declared"]
        self.assertTrue(self.decide())

    def test_a_declared_explanatory_tree_takes_them(self):
        self.assertTrue(self.decide())
        self.histories[HEAD] = [EXPLANATORY, "Undeclared"]
        self.assertFalse(self.decide())

    def measured(self, *extra):
        return gate_inputs.decide_boards(
            self.event_name, self.event, self.api, self.keys.get,
            self.whole.get, self.checked_out, "gate.yml", NOW, *extra)

    def test_a_figures_recording_after_the_boards_takes_them(self):
        """Main's push after a batch records its gate's sizes takes the
        batch's boards and hosts' agreement: no board leg, bundle or
        manifest reads the size and instruction baselines."""
        self.keys["HEAD"] = "recorded"
        same = {BASE: "m", "HEAD": "m"}
        args = (gate_inputs.no_moves, None, None, same.get)
        reuse, why, _ = self.measured(*args)
        self.assertTrue(reuse, why)
        #  The control: without the measured key it is another tree.
        self.assertFalse(self.measured()[0])
        #  Another difference still runs them.
        self.assertFalse(self.measured(gate_inputs.no_moves, None, None,
                                       {BASE: "m", "HEAD": "x"}.get)[0])
        #  An undeclared commit is taken only when it changes the
        #  baselines alone.
        self.histories[HEAD] = [EXPLANATORY, "Record the figures"]
        self.files["%040d" % 1] = ["compiler/tests/measure/baselines/x86-64.size.json"]
        self.assertTrue(self.measured(*args)[0])
        self.files["%040d" % 1] = ["compiler/ada/src/landin.adb"]
        self.assertFalse(self.measured(*args)[0])
        #  The rule is the recording's alone: an equal key needs the
        #  declaration still.
        self.keys["HEAD"] = "k"
        self.files["%040d" % 1] = ["compiler/tests/measure/baselines/x86-64.size.json"]
        self.assertFalse(self.measured(*args)[0])

    def test_another_tree_runs_them(self):
        self.keys["HEAD"] = "other"
        self.assertFalse(self.decide())

    def test_only_mains_push_takes_them(self):
        self.event = {"ref": "refs/heads/topic", "after": HEAD}
        self.assertFalse(self.decide())
        self.event_name = "workflow_dispatch"
        self.assertFalse(self.decide())

    def test_every_board_job_must_have_run_and_passed(self):
        for index in range(len(self.BOARDS)):
            with self.subTest(job=self.BOARDS[index]):
                saved = list(self.jobs)
                self.jobs[index] = dict(self.jobs[index], conclusion="skipped")
                self.assertFalse(self.decide())
                del self.jobs[index]
                self.assertFalse(self.decide())
                self.jobs = saved

    def test_a_run_whose_hosts_did_not_agree_is_no_record(self):
        """D4178: main takes boards only with the three hosts' agreement."""
        for name in gate_inputs.AGREEMENT:
            with self.subTest(job=name):
                saved = list(self.jobs)
                self.jobs = [dict(found, conclusion="skipped") if found["name"] == name
                             else found for found in self.jobs]
                self.assertFalse(self.decide())
                self.jobs = [found for found in saved if found["name"] != name]
                self.assertFalse(self.decide())
                self.jobs = saved
        self.assertTrue(self.decide())

    def test_an_old_or_failed_run_is_no_record(self):
        self.run["run_started_at"] = (NOW - timedelta(days=8)).isoformat()
        self.assertFalse(self.decide())
        self.run["run_started_at"] = (NOW - timedelta(days=1)).isoformat()
        self.run["conclusion"] = "failure"
        self.assertFalse(self.decide())

    def test_a_dispatch_failed_in_its_timing_alone_gives_its_boards(self):
        """Main's push times nothing, so a batch's dispatch whose
        only failures are measure-time legs and the aggregate's verdict on
        them gives main the board legs and agreement it would show itself."""
        self.whole["HEAD"] = "w0"
        self.run["conclusion"] = "failure"
        leg = gate_inputs.TIMING_LEGS[0]
        verdict = {"name": "gate", "conclusion": "failure", "steps": [
            {"name": "Every board leg's evidence", "conclusion": "success"},
            {"name": gate_inputs.VERDICT_STEP + ", or was skipped", "conclusion": "failure"},
            {"name": "Every port's cycles against the base", "conclusion": "success"}]}
        self.jobs += [{"name": leg, "conclusion": "failure"}, verdict]
        reuse, why, _ = gate_inputs.decide_boards(
            self.event_name, self.event, self.api, self.keys.get,
            self.whole.get, self.checked_out, "gate.yml", NOW)
        self.assertTrue(reuse, why)
        self.assertTrue(any("status=failure" in path for path in self.asked))
        #  The controls: the cycles comparison failed too; a board leg or
        #  another job failed; the aggregate's steps unknown; a timing leg
        #  cancelled, not judged; a failed push of main.
        verdict["steps"][2]["conclusion"] = "failure"
        self.assertFalse(self.decide())
        verdict["steps"][2]["conclusion"] = "success"
        for name in (self.BOARDS[1], "determinism / agree"):
            with self.subTest(failed=name):
                self.jobs = [dict(found, conclusion="failure") if found["name"] == name
                             else found for found in self.jobs]
                self.assertFalse(self.decide())
                self.jobs = [dict(found, conclusion="success") if found["name"] == name
                             else found for found in self.jobs]
        self.assertTrue(self.decide())
        self.jobs.append({"name": "compiler-1", "conclusion": "failure"})
        self.assertFalse(self.decide())
        self.jobs.pop()
        saved = verdict.pop("steps")
        self.assertFalse(self.decide())
        verdict["steps"] = saved
        self.jobs[-2]["conclusion"] = "cancelled"
        self.assertFalse(self.decide())
        self.jobs[-2]["conclusion"] = "failure"
        self.run.update(event="push", head_branch="main")
        self.assertFalse(self.decide())

    def test_a_branch_push_is_no_board_record(self):
        self.run.update(event="push", head_branch="topic")
        self.assertFalse(self.decide())


class BoardsLegsFollowed(unittest.TestCase):
    """D5277: main's push takes the boards of a dispatch that took its
    legs by identity (D2774) from a run in which they ran and passed, read
    from that run as `with_kept` reads a kept job, and from no wider a set
    of runs than `decide_legs` would have taken them from."""

    IDENTITY = {"format": 1, "images": "i", "timing": None, "harness": "h",
                "records": "r", "workflow": "w"}
    SOURCE = 9
    BOARDS = gate_inputs.board_jobs()

    def setUp(self):
        BoardsReuse.setUp(self)
        self.whole["HEAD"] = "w0"
        decided = NOW - timedelta(hours=20)
        self.bundles = {"name": "board-bundles", "conclusion": "success", "id": 50,
                        "run_attempt": 1, "started_at": decided.isoformat()}
        self.jobs = [self.bundles,
                     {"name": "board-${{ matrix.port }}", "conclusion": "skipped",
                      "id": 51}] + [{"name": name, "conclusion": "success"}
                                    for name in gate_inputs.AGREEMENT]
        self.ours = dict(self.IDENTITY)
        self.theirs = dict(self.IDENTITY)
        self.named = True
        self.source = {"id": self.SOURCE, "head_sha": "s" * 40, "event": "schedule",
                       "head_branch": "main", "conclusion": "success",
                       "html_url": "https://example/run/9",
                       "run_started_at": (decided - timedelta(days=1)).isoformat()}
        self.source_jobs = [{"name": name, "conclusion": "success", "id": 90 + n}
                            for n, name in enumerate(gate_inputs.board_jobs())]
        self.others = {self.SOURCE: (self.source, self.source_jobs)}

    def api(self, path):
        if path.startswith("actions/workflows/"):
            self.asked.append(path)
            return {"workflow_runs": [self.run, self.source]}
        if path.startswith("check-runs/"):
            self.asked.append(path)
            job = int(path.split("/")[1])
            if job == 50:
                notes = [{"title": "other", "message": "x"}]
                if self.ours is not None:
                    notes.append({"title": gate_inputs.IDENTITY_TITLE,
                                  "message": json.dumps(self.ours)})
                if self.named:
                    notes.append({"title": gate_inputs.LEGS_TITLE,
                                  "message": json.dumps({"run": self.SOURCE})})
                return notes
            if job == 90 and self.theirs is not None:
                return [{"title": gate_inputs.IDENTITY_TITLE,
                         "message": json.dumps(self.theirs)}]
            return []
        return Decide.api(self, path)

    def decide(self):
        return gate_inputs.decide_boards(
            self.event_name, self.event, self.api, self.keys.get,
            self.whole.get, self.checked_out, "gate.yml", NOW)

    def test_the_run_its_annotation_names_gives_its_legs(self):
        reuse, why, url = self.decide()
        self.assertTrue(reuse, why)
        self.assertEqual(url, "https://example/run/1")
        self.assertIn("its legs taken from https://example/run/9", why)

    def test_a_run_from_before_the_annotation_is_found_by_its_identity(self):
        self.named = False
        reuse, why, _ = self.decide()
        self.assertTrue(reuse, why)
        self.assertIn("https://example/run/9", why)

    def test_a_dispatch_failed_in_its_timing_alone_still_follows(self):
        """Batch 24's dispatch: timing failed, legs taken."""
        self.run["conclusion"] = "failure"
        self.jobs += [{"name": gate_inputs.TIMING_LEGS[0], "conclusion": "failure"},
                      {"name": "gate", "conclusion": "failure", "steps": [
                          {"name": gate_inputs.VERDICT_STEP, "conclusion": "failure"}]}]
        self.assertTrue(self.decide()[0])

    def test_the_identity_must_be_the_dispatch_s_part_for_part(self):
        for named in (True, False):
            for part in gate_inputs.IDENTITY_PARTS:
                with self.subTest(named=named, part=part):
                    self.named = named
                    self.theirs = dict(self.IDENTITY, **{part: "other"})
                    reuse, why, _ = self.decide()
                    self.assertFalse(reuse)
                    self.assertIn("nor took them", why)
        self.theirs = None
        self.assertFalse(self.decide()[0])
        self.theirs, self.ours = dict(self.IDENTITY), None
        self.assertIn("recorded no board identity", self.decide()[1])
        #  A dispatch that timed takes only a run that timed the same images.
        self.ours = dict(self.IDENTITY, timing="t")
        self.assertFalse(self.decide()[0])
        self.theirs["timing"] = "t"
        self.assertTrue(self.decide()[0])

    def test_the_source_ran_and_passed_every_leg_itself(self):
        for index in range(len(self.source_jobs)):
            with self.subTest(job=self.source_jobs[index]["name"]):
                saved = list(self.source_jobs)
                self.source_jobs[index] = dict(saved[index], conclusion="skipped")
                self.others[self.SOURCE] = (self.source, self.source_jobs)
                self.assertFalse(self.decide()[0])
                self.source_jobs = saved
                self.others[self.SOURCE] = (self.source, self.source_jobs)
        self.assertTrue(self.decide()[0])

    def test_a_failed_old_later_branch_or_own_source_is_none(self):
        decided = NOW - timedelta(hours=20)
        for change in ({"conclusion": "failure"},
                       {"run_started_at": (decided - timedelta(days=8)).isoformat()},
                       {"run_started_at": (decided + timedelta(minutes=1)).isoformat()},
                       {"event": "push", "head_branch": "topic"},
                       {"id": 1}):
            for named in (True, False):
                with self.subTest(change=change, named=named):
                    self.named = named
                    saved = dict(self.source)
                    self.source.update(change)
                    self.assertFalse(self.decide()[0])
                    self.source.clear()
                    self.source.update(saved)
        self.assertTrue(self.decide()[0])

    def test_the_dispatch_must_have_skipped_every_leg_and_built_its_bundles(self):
        self.jobs[1]["conclusion"] = "failure"
        self.assertFalse(self.decide()[0])
        self.jobs[1]["conclusion"] = "skipped"
        self.bundles["conclusion"] = "failure"
        self.assertFalse(self.decide()[0])
        self.bundles["conclusion"] = "success"
        self.assertTrue(self.decide()[0])

    def test_a_dispatch_s_hosts_must_still_agree(self):
        self.jobs = [job for job in self.jobs if job["name"] != "determinism / agree"]
        self.assertFalse(self.decide()[0])

    def test_a_carried_over_bundles_job_is_read_from_the_attempt_that_ran_it(self):
        """A re-run of failed jobs lists a passed job in its new attempt
        under a new id, with its old start and no annotations (batch 24's
        dispatch 48247901904)."""
        copy = dict(self.bundles, id=52, run_attempt=2)
        self.jobs = [copy] + self.jobs
        self.total = len(self.jobs)
        #  The listing keeps the latest attempt: the copy, with no notes.
        reuse, why, _ = self.decide()
        self.assertTrue(reuse, why)
        self.assertIn("check-runs/52/annotations?per_page=50", self.asked)
        #  Another start is another job, not the copy.
        self.bundles["started_at"] = NOW.isoformat()
        self.assertFalse(self.decide()[0])


class EmissionKey(unittest.TestCase):
    """D6020: the emission key moves with every input of the determinism
    manifests, byte for byte, and with nothing else."""

    WORKFLOW = ("name: gate\n# a comment\non:\n  push:\njobs:\n"
                "  inputs:\n    runs-on: a\n"
                "  determinism:\n    # why\n    if: always()\n    uses: ./d.yml\n"
                "  gate:\n    runs-on: b\n")

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        git(self.root, "init", "-q")
        self.files = {"compiler/ada/src/a.adb": "a", "compiler/ada/README.md": "r",
                      "core/x.ldn": "x", "core/README.md": "c",
                      "compiler/tests/fixtures/positive/p/main.ldn": "p",
                      "docs/process.md": "d", "scripts/other.py": "o",
                      ".github/workflows/gate.yml": self.WORKFLOW}
        self.write(self.files)
        self.globs = ["compiler/ada/**", "core/**", "compiler/tests/fixtures/**",
                      ".github/workflows/gate.yml"]
        self.unread = gate_inputs.unread_markdown(
            {"sets": {"library": ["core/**"]}})
        self.before = self.commit()

    def write(self, files):
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "c")
        return git(self.root, "rev-parse", "HEAD")

    def key(self, rev):
        return gate_inputs.emission_key(rev, cwd=self.root, globs=self.globs,
                                        unread=self.unread)

    def changed(self, name, text):
        self.write({name: text})
        return self.key(self.commit()) != self.key(self.before)

    def test_a_changed_input_changes_the_key(self):
        """The control: an input changed by one byte refuses the reuse."""
        for name in ("compiler/ada/src/a.adb", "core/x.ldn",
                     "compiler/tests/fixtures/positive/p/main.ldn", "core/new.ldn"):
            with self.subTest(name=name):
                self.assertTrue(self.changed(name, "changed"))

    def test_a_mode_or_a_removal_changes_the_key(self):
        (self.root / "core/x.ldn").chmod(0o755)
        self.assertNotEqual(self.key(self.commit()), self.key(self.before))
        git(self.root, "rm", "-q", "compiler/ada/src/a.adb")
        self.assertNotEqual(self.key(self.commit()), self.key(self.before))

    def test_what_emission_does_not_read_leaves_it(self):
        for name in ("docs/process.md", "scripts/other.py", "compiler/ada/README.md",
                     "core/README.md", "README.md"):
            with self.subTest(name=name):
                self.assertFalse(self.changed(name, "changed " + name))

    def test_gate_yml_counts_by_its_determinism_job_and_its_head(self):
        self.assertFalse(self.changed(".github/workflows/gate.yml", self.WORKFLOW.replace(
            "runs-on: b", "runs-on: c").replace("# why", "# because")))
        self.assertTrue(self.changed(".github/workflows/gate.yml", self.WORKFLOW.replace(
            "if: always()", "if: never()")))
        self.assertTrue(self.changed(".github/workflows/gate.yml", self.WORKFLOW.replace(
            "  push:", "  schedule:")))


class EmissionInputs(unittest.TestCase):
    """D6020: the lane table's determinism inputs cover what emission
    reads.  Derived from what the manifest jobs run: the compiler's
    sources and build, every library root, every Landin source anywhere,
    since a fixture may make the checkout its root, the fixtures and the
    modules emit_manifest.py loads, and the workflows and pins."""

    def setUp(self):
        self.globs = gate_inputs.emission_globs()
        self.history = gate_inputs.gate_history()

    def reached(self, path):
        return self.history.reaches([path], self.globs) is not None

    def tracked(self, *patterns):
        return subprocess.run(["git", "ls-files", "--", *patterns], cwd=ROOT,
                              check=True, capture_output=True, text=True).stdout.split()

    def test_every_landin_source_and_fixture_is_an_input(self):
        sources = self.tracked("*.ldn", "compiler/tests/fixtures/positive/*",
                               "compiler/tests/cortex-m/*", "compiler/ada/*")
        self.assertGreater(len(sources), 1000)
        unread = gate_inputs.unread_markdown()
        missing = [path for path in sources
                   if not self.reached(path) and not unread.fullmatch(path)]
        self.assertEqual(missing, [], "add them to .github/gate-lanes.json's"
                         " emit-manifest set")

    def test_every_library_root_is_an_input(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import library_roots
        for root in library_roots.ROOTS:
            with self.subTest(root=root):
                self.assertTrue(self.reached("%s/any.ldn" % root))

    def test_every_module_emit_manifest_loads_is_an_input(self):
        text = (ROOT / "scripts/emit_manifest.py").read_text(encoding="utf-8")
        names = set(re.findall(r"(?m)^\s*import (\w+)", text))
        local = [where for name in sorted(names)
                 for where in ("scripts/%s.py" % name, "compiler/tests/%s.py" % name)
                 if (ROOT / where).is_file()]
        self.assertIn("compiler/tests/fixture_meta.py", local)
        for path in local + ["scripts/emit_manifest.py"]:
            with self.subTest(path=path):
                self.assertTrue(self.reached(path))

    def test_the_build_toolchain_and_workflows_are_inputs(self):
        named = re.findall(r"scripts/[\w.-]+\.(?:sh|py)",
                           (ROOT / "scripts/build.sh").read_text(encoding="utf-8"))
        for path in sorted(set(named)) + [
                "environments/pins.sh", ".github/workflows/determinism.yml",
                ".github/actions/pinned-toolchain/action.yml",
                "environments/macos-arm64/policy.json"]:
            with self.subTest(path=path):
                self.assertTrue(self.reached(path))

    def test_the_markdown_left_out_is_the_compiler_s_and_the_library_s(self):
        unread = gate_inputs.unread_markdown()
        self.assertTrue(unread.fullmatch("compiler/ada/TOOLCHAIN.md"))
        self.assertTrue(unread.fullmatch("core/README.md"))
        self.assertFalse(unread.fullmatch("compiler/tests/fixtures/positive/p/x.md"))
        self.assertFalse(unread.fullmatch("compiler/ada/src/a.adb"))


class ManifestsReuse(unittest.TestCase):
    """D6020: a boards-only dispatch takes the three hosts' manifests of a
    passed run whose emission inputs are its tree's."""

    def setUp(self):
        Decide.setUp(self)
        self.run.update(event="workflow_dispatch", head_branch="batch-1")
        self.jobs = [{"name": name, "conclusion": "success"}
                     for name in gate_inputs.AGREEMENT]
        self.emission = {BASE: "e", "HEAD": "e"}
        self.scope = gate_inputs.scope("workflow_dispatch", "refs/heads/batch-2",
                                       gate_inputs.BOARD_REPOSITORY_ID,
                                       {"inputs": {"scope": "boards"}})

    api = Decide.api

    def decide(self, event_name="workflow_dispatch", scope=None, own=99):
        return gate_inputs.decide_manifests(
            event_name, scope or self.scope, own, self.api, self.emission.get,
            "gate.yml", NOW)

    def test_a_run_of_the_same_emission_inputs_gives_its_manifests(self):
        reuse, why, url = self.decide()
        self.assertTrue(reuse, why)
        self.assertEqual(url, "https://example/run/1")
        self.assertEqual(gate_inputs.run_id_of(url), 1)

    def test_a_changed_emission_input_refuses(self):
        """The control: one input's change, by its key, runs the manifests."""
        self.emission["HEAD"] = "changed"
        reuse, why, _ = self.decide()
        self.assertFalse(reuse)
        self.assertIn("emission inputs differ", why)

    def test_a_run_that_took_its_manifests_gives_none(self):
        self.jobs = [dict(job, conclusion="skipped") for job in self.jobs]
        self.assertFalse(self.decide()[0])
        self.jobs = [{"name": name, "conclusion": "success"}
                     for name in gate_inputs.PUSH_MANIFESTS]
        self.assertFalse(self.decide()[0])

    def test_an_old_failed_or_own_run_gives_none(self):
        self.assertFalse(self.decide(own=1)[0])
        self.run["run_started_at"] = (NOW - timedelta(days=8)).isoformat()
        self.assertFalse(self.decide()[0])
        self.run["run_started_at"] = (NOW - timedelta(days=1)).isoformat()
        self.run["conclusion"] = "failure"
        self.jobs.append({"name": "compiler", "conclusion": "failure"})
        self.assertFalse(self.decide()[0])

    def test_only_a_boards_only_dispatch_takes_them(self):
        ours = gate_inputs.BOARD_REPOSITORY_ID
        for event_name, ref, event in (
                ("workflow_dispatch", "refs/heads/b", {"inputs": {"scope": "full"}}),
                ("schedule", "refs/heads/main", {}),
                ("push", "refs/heads/main", {}), ("push", "refs/heads/b", {})):
            with self.subTest(event_name=event_name, event=event):
                found = gate_inputs.scope(event_name, ref, ours, event)
                self.assertFalse(found["manifests_reusable"])
                self.assertFalse(self.decide(event_name, found)[0])
        self.assertFalse(gate_inputs.scope("workflow_dispatch", "refs/heads/b", "1",
                                           {"inputs": {"scope": "boards"}})
                         ["manifests_reusable"])


class ManifestsFollowed(unittest.TestCase):
    """D6020: main's push takes the boards of a dispatch that took its
    hosts' manifests, from the run its annotation names, and item.py's
    promotion and the aggregate read that run again."""
    SOURCE = 9
    BOARDS = gate_inputs.board_jobs()

    def setUp(self):
        BoardsReuse.setUp(self)
        self.whole["HEAD"] = "w0"
        self.jobs = [{"name": name, "conclusion": "success"}
                     for name in gate_inputs.board_jobs()] + [
            {"name": name, "conclusion": "skipped"} for name in gate_inputs.AGREEMENT] + [
            {"name": "inputs", "conclusion": "success", "id": 70}]
        self.annotations = {70: [{"title": gate_inputs.MANIFESTS_TITLE,
                                  "message": json.dumps({"run": self.SOURCE})}]}
        self.source = {"id": self.SOURCE, "head_sha": "s" * 40,
                       "event": "workflow_dispatch", "head_branch": "batch-1",
                       "conclusion": "success", "html_url": "https://example/run/9",
                       "run_started_at": (NOW - timedelta(days=2)).isoformat()}
        self.others = {self.SOURCE: (self.source, [
            {"name": name, "conclusion": "success"} for name in gate_inputs.AGREEMENT])}
        self.emission = {BASE: "e", "s" * 40: "e"}

    api = Decide.api

    def decide(self, emission=True):
        return gate_inputs.decide_boards(
            self.event_name, self.event, self.api, self.keys.get,
            self.whole.get, self.checked_out, "gate.yml", NOW,
            emission_key_of=self.emission.get if emission else None)

    def test_the_named_run_gives_the_hosts_agreement(self):
        reuse, why, _ = self.decide()
        self.assertTrue(reuse, why)
        self.assertIn("hosts' manifests taken from https://example/run/9", why)

    def test_other_emission_inputs_or_no_key_refuse(self):
        self.assertFalse(self.decide(emission=False)[0])
        self.emission["s" * 40] = "other"
        reuse, why, _ = self.decide()
        self.assertFalse(reuse)
        self.assertIn("whose emission inputs are not its own", why)

    def test_a_named_run_that_did_not_agree_or_is_old_refuses(self):
        self.others[self.SOURCE][1][-1]["conclusion"] = "failure"
        self.assertFalse(self.decide()[0])
        self.others[self.SOURCE][1][-1]["conclusion"] = "success"
        self.source["run_started_at"] = (NOW - timedelta(days=8)).isoformat()
        self.assertFalse(self.decide()[0])

    def test_no_annotation_refuses(self):
        self.annotations = {}
        reuse, why, _ = self.decide()
        self.assertFalse(reuse)
        self.assertIn("did not run and pass the three hosts' manifests", why)

    def test_the_aggregate_reads_the_named_run_again(self):
        outputs = {"manifests-reuse": "true", "manifests-from": "https://example/run/9"}
        self.assertEqual(gate_inputs.confirm_manifests(outputs, self.api), [])
        self.others[self.SOURCE][1][0]["conclusion"] = "skipped"
        self.assertTrue(gate_inputs.confirm_manifests(outputs, self.api))
        self.assertTrue(gate_inputs.confirm_manifests(
            {"manifests-reuse": "true", "manifests-from": ""}, self.api))
        self.assertEqual(gate_inputs.confirm_manifests({}, self.api), [])


class TimingReuse(unittest.TestCase):
    """D1649: a dispatch whose key its branch timed already leaves timing out."""
    def setUp(self):
        Decide.setUp(self)
        self.run.update(event="workflow_dispatch", head_branch="topic")
        self.jobs = [{"name": name, "conclusion": "success"}
                     for name in gate_inputs.TIMING_LEGS]

        #  Each commit's base as measure.py finds it: BASE's is "p",
        #  HEAD's is "q", and both bases have one key.
        self.bases = {BASE: "p", HEAD: "q"}
        self.keys.update(p="pk", q="pk")

    def api(self, path):
        if path.startswith("compare/main..."):
            sha = path.split("...", 1)[1]
            return {"base_commit": {"sha": "main-tip"},
                    "merge_base_commit": {"sha": self.bases[sha]}}
        return Decide.api(self, path)

    def decide(self, event_name="workflow_dispatch"):
        return gate_inputs.decide_timing(event_name, "topic", HEAD, self.api,
                                         self.keys.get, "gate.yml", NOW)[0]

    def test_another_base_times_again(self):
        #  The review's case: a revert gives the same key over a base that
        #  changed the code, which the timing pairs with and is held to.
        self.keys["q"] = "changed"
        self.assertFalse(self.decide())

    def test_mains_tip_is_timed_against_its_parent(self):
        asked = []

        def api(path):
            asked.append(path)
            if path.startswith("compare/main..."):
                sha = path.split("...", 1)[1]
                return {"base_commit": {"sha": sha},
                        "merge_base_commit": {"sha": sha}}
            if path.startswith("commits/"):
                return {"parents": [{"sha": "p"}]}
            return Decide.api(self, path)
        self.assertTrue(gate_inputs.decide_timing(
            "workflow_dispatch", "topic", HEAD, api, self.keys.get,
            "gate.yml", NOW)[0])
        self.assertIn("commits/%s" % HEAD, asked)

    def test_a_timed_dispatch_of_the_same_key_stands(self):
        self.assertTrue(self.decide())
        self.assertIn("actions/workflows/gate.yml/runs?event=workflow_dispatch"
                      "&branch=topic&status=success&per_page=30", self.asked)

    def test_another_key_another_branch_or_an_untimed_run_times_again(self):
        self.keys["HEAD"] = "other"
        self.assertFalse(self.decide())
        self.keys["HEAD"] = "k"
        self.run["head_branch"] = "elsewhere"
        self.assertFalse(self.decide())
        self.run["head_branch"] = "topic"
        self.jobs[0] = dict(self.jobs[0], conclusion="skipped")
        self.assertFalse(self.decide())

    def test_a_run_missing_one_shard_or_with_the_old_single_legs_times_again(self):
        """Every shard of every target must have passed: a run whose one
        shard was skipped, or one from before the shards with a leg a
        target, timed no part of what the missing shards time."""
        self.jobs[-1] = dict(self.jobs[-1], conclusion="skipped")
        self.assertFalse(self.decide())
        self.jobs[:] = [{"name": "measure-time-" + target, "conclusion": "success"}
                        for target in gate_inputs.TIMING_SHARDS]
        self.assertFalse(self.decide())

    def test_the_timing_legs_are_gate_ymls_shards(self):
        """TIMING_SHARDS is measure-time's matrix: each target's shards
        1..N, each naming N, and the lane table lists those legs."""
        text = (ROOT / ".github/workflows/gate.yml").read_text()
        block = text[text.index("\n  measure-time:\n"):]
        block = block[:block.index("\n    env:\n")]
        found = {}
        for target, shard, count in re.findall(
                r"\{target: ([\w-]+), shard: (\d+), shards: (\d+),", block):
            found.setdefault(target, []).append((int(shard), int(count)))
        self.assertEqual(found, {target: [(shard, count) for shard in range(1, count + 1)]
                                 for target, count in gate_inputs.TIMING_SHARDS.items()})
        self.assertIn("name: measure-time-${{ matrix.target }} (${{ matrix.shard }}/${{ matrix.shards }})",
                      block)
        self.assertIn("--shard ${{ matrix.shard }}/${{ matrix.shards }}", text)
        lanes = json.loads((ROOT / ".github/gate-lanes.json").read_text())["lanes"]
        self.assertEqual(lanes["measure-time"]["jobs"], list(gate_inputs.TIMING_LEGS))

    def test_only_a_dispatch_takes_an_earlier_timing(self):
        for event_name in ("schedule", "push"):
            with self.subTest(event_name=event_name):
                self.assertFalse(self.decide(event_name))


class Candidate(unittest.TestCase):
    def setUp(self):
        self.fixture = Decide()
        self.fixture.setUp()
        self.fixture.run["head_branch"] = "candidate"
        self.fixture.event_name = "push"
        self.fixture.event = {"ref": "refs/heads/main", "after": HEAD}
        self.fixture.checked_out = (HEAD, [BASE])
        # These keys represent complete trees, without document exclusions.
        self.fixture.keys = {"HEAD": "exact", BASE: "exact"}

    def decide(self):
        f = self.fixture
        return gate_inputs.decide_candidate(f.event_name, f.event, f.api,
                                            f.keys.get, f.checked_out,
                                            "gate.yml", LANES, NOW)[0]

    def test_full_branch_candidate_can_cover_main_promotion(self):
        self.assertTrue(self.decide())
        self.assertIn("actions/workflows/gate.yml/runs?event=push&status=success&per_page=30",
                      self.fixture.asked)

    def test_identical_tree_can_cover_a_trusted_pr_merge(self):
        f = self.fixture
        f.event_name = "pull_request"
        f.event = {"pull_request": {
            "author_association": "MEMBER",
            "head": {"sha": HEAD, "repo": {"full_name": "701-dev/Landin"}},
            "base": {"repo": {"full_name": "701-dev/Landin"}}}}
        f.checked_out = (MERGE, [MAIN, HEAD])
        self.assertTrue(self.decide())
        f.keys["HEAD"] = "changed merge tree"
        self.assertFalse(self.decide())
        f.event["pull_request"]["head"]["repo"]["full_name"] = "fork/Landin"
        f.asked.clear()
        self.assertFalse(self.decide())
        self.assertEqual(f.asked, [])

    def test_any_changed_tree_or_workflow_input_requires_a_full_run(self):
        self.fixture.keys[BASE] = "different"
        self.assertFalse(self.decide())
        self.assertFalse(any(p.startswith("actions/runs/") for p in self.fixture.asked))

    def test_reused_missing_failed_or_truncated_lanes_cannot_supply_a_pass(self):
        for failure in ("skipped", "failure", "cancelled"):
            with self.subTest(failure=failure):
                self.fixture.jobs[0]["conclusion"] = failure
                self.assertFalse(self.decide())
        self.fixture.jobs[0]["conclusion"] = "success"
        self.fixture.total = len(self.fixture.jobs) + 1
        self.assertFalse(self.decide())
        self.fixture.total = None
        self.fixture.jobs.pop()
        self.assertFalse(self.decide())

    def test_manual_tag_fork_event_and_wrong_checkout_do_not_reuse(self):
        f = self.fixture
        for name, event, checkout in (
                ("workflow_dispatch", {}, (HEAD, [BASE])),
                ("push", {"ref": "refs/tags/v1", "after": HEAD}, (HEAD, [BASE])),
                ("push", f.event, (MERGE, [HEAD]))):
            with self.subTest(event=name, checkout=checkout):
                f.event_name, f.event, f.checked_out = name, event, checkout
                f.asked.clear()
                self.assertFalse(self.decide())
                self.assertEqual(f.asked, [])

    def test_expired_future_and_non_push_records_are_rejected(self):
        for started in (NOW - timedelta(days=8), NOW + timedelta(seconds=1)):
            self.fixture.run["run_started_at"] = started.isoformat()
            self.assertFalse(self.decide())
        self.fixture.run["run_started_at"] = NOW.isoformat()
        self.fixture.run["event"] = "pull_request"
        self.assertFalse(self.decide())


def workflow_jobs(workflow):
    """Read job boundaries, not general YAML; unfamiliar shapes fail closed."""
    sections = re.split(r"^jobs:[ \t]*$", workflow, flags=re.M)
    if len(sections) != 2:
        raise ValueError("expected one top-level jobs mapping")
    jobs, current = {}, None
    for line in sections[1].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"  ([\w-]+):", line)
        if match:
            current = match[1]
            if current in jobs:
                raise ValueError("duplicate job: " + current)
            jobs[current] = []
        elif current and line.startswith("    "):
            jobs[current].append(line)
        else:
            raise ValueError("unsupported jobs mapping line: " + line)
    return jobs


def job_field(body, field):
    matches = [line.split(":", 1)[1].strip() for line in body
               if line.startswith("    " + field + ":")]
    if len(matches) > 1:
        raise ValueError("duplicate job field: " + field)
    return matches[0] if matches else None


def matrix_scalar(value):
    value = value.strip()
    # Deliberately exclude YAML aliases, tags, nulls and expressions. These
    # values reach job names, so accepting an unknown conversion is unsafe.
    if re.fullmatch(r"[\w./,-]+", value) and value not in ("null", "true", "false"):
        return value
    if re.fullmatch(r"'[^'\\]*'|\"[^\"\\]*\"", value):
        return value[1:-1]
    raise ValueError("unsupported matrix scalar: %s; the reader takes a plain word or"
                     " a quoted string, so write a boolean, a null or an expression"
                     " as a quoted string ('%s') or as a word naming it" % (value, value))


#  What `matrix_rows` reads, said in each refusal of a matrix that mixes
#  the forms: a matrix was once rewritten after reading this parser to
#  learn them.
MATRIX_FORMS = (
    "this reader takes a matrix in one of two forms: only axis lines "
    "`name: [a, b]`, enumerated as their product, or only one `include:` "
    "list whose rows are `- {key: value, ...}` on one line or `- key: value` "
    "with further `key: value` lines; axes beside `include`, a second "
    "`include` and `exclude` are not read, so write every leg as an "
    "`include` row")


def matrix_rows(body):
    starts = [n for n, line in enumerate(body) if line == "      matrix:"]
    if not starts:
        if job_field(body, "strategy") is not None:
            raise ValueError("strategy has no supported matrix")
        return None
    if len(starts) != 1 or job_field(body, "strategy") != "":
        raise ValueError("unsupported matrix declaration")
    lines = []
    for line in body[starts[0] + 1:]:
        if len(line) - len(line.lstrip()) <= 6:
            break
        lines.append(line)
    axes, included, row = {}, [], None
    for line in lines:
        axis = re.fullmatch(r"        ([\w-]+): \[(.*)\]", line)
        if axis:
            if included or axis[1] in axes or axis[1] in ("include", "exclude"):
                raise ValueError("mixed or duplicate matrix axes at `%s`: %s"
                                 % (line.strip(), MATRIX_FORMS))
            axes[axis[1]] = [matrix_scalar(v) for v in axis[2].split(",")]
        elif line == "        include:":
            if axes or included:
                raise ValueError("mixed or repeated matrix include: "
                                 + MATRIX_FORMS)
            included.append(None)  # Distinguish an empty include from no matrix.
        elif included and line.startswith("          - {") and line.endswith("}"):
            row = {}
            for pair in line[len("          - {"):-1].split(","):
                key, separator, value = pair.strip().partition(":")
                if not separator or not re.fullmatch(r"[\w-]+", key) or key in row:
                    raise ValueError("unsupported inline matrix row: " + line)
                row[key] = matrix_scalar(value)
            included.append(row)
        elif included:
            match = re.fullmatch(r"(          - |            )([\w-]+): (.+)", line)
            if not match:
                raise ValueError("unsupported matrix include: " + line)
            if match[1] == "          - ":
                row = {}
                included.append(row)
            if row is None or match[2] in row:
                raise ValueError("missing or duplicate matrix row field")
            row[match[2]] = matrix_scalar(match[3])
        else:
            raise ValueError("unsupported matrix line: " + line)
    if included:
        if len(included) == 1:
            raise ValueError("empty matrix include")
        return included[1:]
    if not axes or any(not values for values in axes.values()):
        raise ValueError("empty matrix")
    return [dict(zip(axes, values)) for values in itertools.product(*axes.values())]


def rendered_job_name(name, row):
    def expression(match):
        text = match[1].strip()
        variable = re.fullmatch(r"matrix\.([\w-]+)", text)
        if variable:
            if variable[1] not in row:
                raise ValueError("missing matrix name field: " + variable[1])
            return row[variable[1]]
        # gate.yml's FreeBSD suffix: absent part omits the entire suffix.
        if text == "matrix.part && format('-{0}', matrix.part) || ''":
            part = row.get("part", "")
            if part and not re.fullmatch(r"[1-9][0-9]*", part):
                raise ValueError("unsupported conditional matrix part: " + part)
            return "-" + part if part else ""
        raise ValueError("unsupported job-name expression: " + text)

    result = re.sub(r"\$\{\{(.*?)\}\}", expression, name)
    if "${" in result or not result:
        raise ValueError("unsupported job name: " + name)
    return result


def job_needs(body):
    value = job_field(body, "needs")
    if value is None:
        return []
    if value.startswith("["):
        # The aggregate's inline list wraps across source lines.
        start = next(n for n, line in enumerate(body) if line.startswith("    needs:"))
        text = body[start].split(":", 1)[1].strip()
        for line in body[start + 1:]:
            if text.endswith("]"):
                break
            if not line.startswith("      "):
                raise ValueError("unsupported multiline needs")
            text += " " + line.strip()
        if not text.endswith("]"):
            raise ValueError("unterminated needs list")
        values = text[1:-1].split(",")
    else:
        values = [value]
    needs = [name.strip() for name in values]
    if not needs or any(not re.fullmatch(r"[\w-]+", name) for name in needs):
        raise ValueError("unsupported needs list: " + str(needs))
    if len(set(needs)) != len(needs):
        raise ValueError("duplicate needed job")
    return needs


def required_workflow_names(workflow, called, physical=()):
    """Every job name the aggregate needs; with PHYSICAL, also those jobs' names apart."""
    jobs = workflow_jobs(workflow)
    names, physical_names = [], []

    def expand(identity, body, prefix="", stack=()):
        name = job_field(body, "name")
        rows = matrix_rows(body)
        if rows is not None and name is None:
            raise ValueError("matrix jobs must explicitly name their legs: " + identity)
        uses = job_field(body, "uses")
        for row in rows if rows is not None else [{}]:
            rendered = prefix + rendered_job_name(name if name is not None else identity, row)
            if uses is None:
                names.append(rendered)
                if not prefix and identity in physical:
                    physical_names.append(rendered)
            else:
                if not re.fullmatch(r"\./\.github/workflows/[\w-]+\.yml", uses):
                    raise ValueError("unsupported called workflow: " + uses)
                path = uses[2:]
                if path not in called or path in stack:
                    raise ValueError("missing or cyclic called workflow: " + path)
                for child, source in workflow_jobs(called[path]).items():
                    expand(child, source, rendered + " / ", stack + (path,))

    # Only aggregate dependencies count. Suspended physical jobs outside
    # this closure must not become mandatory reuse evidence.
    needed, seen = ["gate"], set()
    while needed:
        identity = needed.pop()
        if identity in seen or identity == "inputs":
            continue
        seen.add(identity)
        if identity not in jobs:
            raise ValueError("aggregate needs an absent job: " + identity)
        body = jobs[identity]
        expand(identity, body)
        needed.extend(job_needs(body))
    if len(set(names)) != len(names):
        raise ValueError("matrix legs have duplicate job names")
    if physical:
        return set(names), set(physical_names)
    return set(names)


def workflow_reuse_gaps(workflow, called,
                        physical=gate_inputs.PHYSICAL + gate_inputs.TIMING):
    """(missing, extra): reuse names the aggregate needs and the list lacks,
    and names the list has that the aggregate does not need or that are
    physical or timing jobs, which are never reused."""
    inputs = "\n".join(workflow_jobs(workflow)["inputs"])
    commands = re.findall(r"gate_inputs\.py reuse gate\.yml(.*?)>>", inputs, re.S)
    if len(commands) != 1:
        raise ValueError("expected one literal gate reuse command")
    required = shlex.split(commands[0].replace("\\\n", " "))
    if len(set(required)) != len(required) or any("${" in name for name in required):
        raise ValueError("reuse names must be unique literals")
    expected, never = required_workflow_names(workflow, called, physical or ("",))
    expected -= never
    #  The other hosts' manifests and `agree` run only where the boards do
    #  (D4178), so a push's pass never holds them.
    if called:
        expected -= set(gate_inputs.HOSTS_COMPARED)
    return expected - set(required), set(required) - expected


SIZE = "compiler/tests/measure/baselines/t.size.json"
MOVED = {"size": {"t": 1}}


def size_figures(**entries):
    return ("size", {"class": "size", "environments": {"t": "env"}, "targets": {"t": {
        name: {"sections": {".text": value}} for name, value in entries.items()}}})


def size_baseline(**entries):
    return json.dumps({"schema": 1, "target": "t", "environment": "env", "entries": {
        name: {"sections": {".text": value}} for name, value in entries.items()}})


class Figures(unittest.TestCase):
    """D2854: a branch's pass that reported figures no baseline records is
    reused only by the commit that records them, and main refuses a tree
    whose last pass reported one not recorded since."""

    def setUp(self):
        self.files = {BASE: {SIZE: size_baseline(a=10, b=20)},
                      "HEAD": {SIZE: size_baseline(a=11, b=20)}}

    def read(self, rev, path):
        return self.files[rev].get(path)

    def recorded(self, figures, moved, changed=(SIZE,)):
        return gate_inputs.figures_record(self.read, BASE, figures, moved, list(changed))

    def test_a_commit_recording_the_run_s_figures_records_them(self):
        ok, why = self.recorded([size_figures(a=11, b=20)], {"size": {"t a"}})
        self.assertTrue(ok, why)

    def test_a_moved_key_left_unrecorded_is_not_recorded(self):
        self.files["HEAD"][SIZE] = self.files[BASE][SIZE]
        ok, why = self.recorded([size_figures(a=11, b=20)], {"size": {"t a"}}, ())
        self.assertFalse(ok)
        self.assertIn("t a does not record the run's figure", why)

    def test_a_figure_the_run_did_not_measure_is_refused(self):
        self.files["HEAD"][SIZE] = size_baseline(a=12, b=20)
        ok, why = self.recorded([size_figures(a=11, b=20)], {"size": {"t a"}})
        self.assertFalse(ok)
        self.files["HEAD"][SIZE] = size_baseline(a=11, b=21)
        ok, why = self.recorded([size_figures(a=11, b=20)], {"size": {"t a"}})
        self.assertFalse(ok)
        self.assertIn("t b holds a figure the run did not measure", why)

    def test_a_key_no_workload_measures_may_go_and_a_measured_one_may_not(self):
        self.files[BASE][SIZE] = size_baseline(a=10, b=20, gone=5)
        ok, why = self.recorded([size_figures(a=11, b=20)], {"size": {"t a"}})
        self.assertTrue(ok, why)
        self.files["HEAD"][SIZE] = size_baseline(a=11)
        ok, why = self.recorded([size_figures(a=11, b=20)], {"size": {"t a"}})
        self.assertFalse(ok)
        self.assertIn("is gone", why)

    def test_a_changed_baseline_the_run_did_not_measure_is_refused(self):
        ok, why = self.recorded([size_figures(a=11, b=20)], {"size": {"t a"}},
                                (SIZE, "compiler/tests/measure/baselines/u.size.json"))
        self.assertFalse(ok)
        self.assertIn("u.size.json changed", why)

    def test_cycles_are_recorded_as_timing_py_records_them(self):
        cycles = "compiler/tests/measure/baselines/esp32.cycles.json"
        figure = {"figure": 120, "placement": "p", "clock": "c"}
        figures = {"figures": {"esp32/l/size-auto/w": figure}}
        self.files["HEAD"][cycles] = json.dumps({"entries": {
            "l/size-auto/w": {"cycles": 120, "placement": "p", "clock": "c"}}})
        self.assertTrue(gate_inputs.cycles_recorded(
            self.read, figures, {"esp32/l/size-auto/w"})[0])
        self.files["HEAD"][cycles] = json.dumps({"entries": {
            "l/size-auto/w": {"cycles": 100, "placement": "p", "clock": "c"}}})
        self.assertFalse(gate_inputs.cycles_recorded(
            self.read, figures, {"esp32/l/size-auto/w"})[0])

    def test_the_aggregate_counts_each_moved_key_once(self):
        where = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, where)
        for copy in ("one", "two"):
            (where / copy).mkdir()
            (where / copy / "moves.json").write_text(json.dumps({
                "class": "size", "undeclared": ["t a", "u a"], "unrecorded": ["t b"]}))
        (where / "moves.json").write_text(json.dumps({
            "class": "cycles", "undeclared": ["esp32/l/size-auto/w"], "unrecorded": []}))
        found = gate_inputs.moves_in([str(where), str(where / "absent")])
        self.assertEqual(found, {"size": {"t": 2, "u": 1}, "cycles": {"esp32": 1}})
        self.assertEqual(gate_inputs.merged_moves(found, {"size": {"t": 3}})["size"],
                         {"t": 3, "u": 1})

    def run_moves(self, directory, inherited=""):
        environment = dict(os.environ, INHERITED=inherited, GITHUB_STEP_SUMMARY="",
                           GITHUB_RUN_ID="77")
        return subprocess.run([sys.executable, str(ROOT / "scripts/gate_inputs.py"), "moves",
                               directory], capture_output=True, text=True, env=environment)

    def test_the_moves_command_writes_one_annotation_or_none(self):
        where = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, where)
        done = self.run_moves(str(where))
        self.assertEqual(done.returncode, 0)
        self.assertNotIn("::warning", done.stdout)
        done = self.run_moves(str(where), json.dumps(MOVED))
        self.assertIn("::warning title=unrecorded figures::" + json.dumps(
            MOVED, separators=(",", ":")), done.stdout)
        self.assertIn("record --from-run 77", done.stdout)

    def test_the_annotation_is_read_from_the_gate_job(self):
        notes = {9: [{"title": "other"}, {"title": gate_inputs.MOVES_TITLE,
                                           "message": json.dumps(MOVED)}]}
        api = lambda path: notes[int(path.split("/")[1])]  # noqa: E731
        listing = {"jobs": [{"name": "compiler", "id": 3}, {"name": "gate", "id": 9}]}
        self.assertEqual(gate_inputs.reported_moves(api, listing), MOVED)
        notes[9][1]["message"] = "not json"
        self.assertIn("unreadable", gate_inputs.reported_moves(api, listing))
        self.assertEqual(gate_inputs.reported_moves(api, {"jobs": [
            {"name": "compiler", "id": 3}]}), {})


class FiguresReuse(unittest.TestCase):
    """The reuse rules with a run that reported figures no baseline records."""

    api = Decide.api

    def setUp(self):
        Decide.setUp(self)
        self.run["head_branch"] = "topic"
        self.event_name = "push"
        self.event = {"ref": "refs/heads/topic", "after": HEAD}
        self.checked_out = (HEAD, [BASE])
        self.histories = {HEAD: [EXPLANATORY]}
        self.statuses = {HEAD: "ahead"}
        self.moves = MOVED
        self.answer = (True, True, "recorded")
        self.recordings = []

    def moves_of(self, run, listing):
        return self.moves

    def recording(self, run, base, moves):
        self.recordings.append(base)
        self.assertEqual(moves, self.moves)
        return self.answer

    def decide(self):
        return gate_inputs.decide(self.event_name, self.event, self.api,
                                  self.keys.get, self.checked_out, "gate.yml",
                                  LANES, NOW, self.moves_of, self.recording)

    def candidate(self):
        return gate_inputs.decide_candidate(self.event_name, self.event, self.api,
                                            self.keys.get, self.checked_out,
                                            "gate.yml", LANES, NOW, self.moves_of)

    def main(self):
        self.event = {"ref": "refs/heads/main", "after": HEAD}

    def test_a_branch_s_identical_tree_takes_the_pass_with_its_moves(self):
        reuse, why, moves = self.candidate()
        self.assertTrue(reuse)
        self.assertEqual(moves, MOVED)
        self.assertIn("still unrecorded", why)

    def test_main_refuses_an_identical_tree_whose_pass_reported_moves(self):
        self.main()
        with self.assertRaisesRegex(gate_inputs.Unrecorded, "main refuses the tree"):
            self.candidate()
        self.moves = {}
        self.assertEqual(self.candidate()[:1], (True,))

    def test_an_explanatory_commit_does_not_take_a_pass_that_reported_moves(self):
        self.answer = (True, False, "t a does not record the run's figure")
        reuse, why = self.decide()
        self.assertFalse(reuse)
        self.assertIn("does not record", why)
        self.main()
        with self.assertRaisesRegex(gate_inputs.Unrecorded, "main refuses it"):
            self.decide()

    def test_the_commit_recording_them_takes_it_on_a_branch_and_on_main(self):
        self.keys["HEAD"] = "recorded"
        for event in ("topic", "main"):
            self.event = {"ref": "refs/heads/" + event, "after": HEAD}
            reuse, why = self.decide()
            self.assertTrue(reuse, why)
            self.assertIn("whose figures this tree's baselines record", why)

    def test_a_recording_still_needs_every_commit_declared(self):
        self.keys["HEAD"] = "recorded"
        self.histories[HEAD] = ["Record the figures"]
        self.assertFalse(self.decide()[0])

    def test_a_commit_recording_the_baselines_alone_needs_no_declaration(self):
        """A commit that changes only size and instruction baselines is
        recognised by what it changes, its bytes held to the run's figures."""
        self.keys["HEAD"] = "recorded"
        self.histories[HEAD] = ["Record the figures"]
        sha = "%040d" % 0
        self.files[sha] = ["compiler/tests/measure/baselines/x86-64.size.json",
                           "compiler/tests/measure/baselines/rv64.instructions.json"]
        reuse, why = self.decide()
        self.assertTrue(reuse, why)
        #  Not when the figures it records are not the run's.
        self.answer = (True, False, "t a does not record the run's figure")
        self.assertFalse(self.decide()[0])
        self.answer = (True, True, "recorded")
        #  Nor when it changes anything else, or more than GitHub lists.
        for files in (self.files[sha] + ["README.md"],
                      ["compiler/tests/measure/baselines/x86-64.cycles.json"],
                      ["compiler/tests/measure/baselines/t%d.size.json" % n
                       for n in range(gate_inputs.COMMIT_FILES)], []):
            with self.subTest(files=files[:2]):
                self.files[sha] = files
                self.assertFalse(self.decide()[0])

    def test_a_tree_differing_in_more_than_the_baselines_is_no_recording(self):
        self.keys["HEAD"] = "other"
        self.answer = (False, False, "")
        reuse, why = self.decide()
        self.assertFalse(reuse)
        self.assertIn("more than the explanatory files differ", why)
        self.moves = {}
        self.assertFalse(self.decide()[0])

    def test_a_run_whose_moves_cannot_be_read_is_no_pass_to_reuse(self):
        """V6-17: the unreadable sentinel is never taken as recorded, and
        main runs every lane rather than refusing a tree no commit could
        make recorded."""
        self.moves = {"unreadable": {"annotation": 1}}
        self.keys["HEAD"] = "recorded"
        for event in ("topic", "main"):
            self.event = {"ref": "refs/heads/" + event, "after": HEAD}
            reuse, why = self.decide()
            self.assertFalse(reuse)
            self.assertIn("could not be read", why)
        self.assertEqual(self.recordings, [])

    def test_moves_the_artifacts_do_not_hold_are_no_recording(self):
        """V6-17: a run whose annotation reports figures its artifacts do
        not hold is no pass for a recording commit, on main either."""
        self.keys["HEAD"] = "recorded"
        self.answer = (True, None, "its artifacts do not hold figures (1 size on t)")
        for event in ("topic", "main"):
            self.event = {"ref": "refs/heads/" + event, "after": HEAD}
            reuse, why = self.decide()
            self.assertFalse(reuse)
            self.assertIn("do not hold", why)

    def test_the_artifacts_must_hold_every_move_the_annotation_reports(self):
        figures = [size_figures(a=11, b=20)]
        self.assertEqual(gate_inputs.unheld_moves(MOVED, figures, {"size": {"t a"}}), [])
        self.assertEqual(gate_inputs.unheld_moves(MOVED, figures, {}), ["1 size on t"])
        self.assertEqual(gate_inputs.unheld_moves(MOVED, [], {"size": {"t a"}}),
                         ["1 size on t"])
        self.assertEqual(gate_inputs.unheld_moves(
            {"size": {"t": 2}, "instructions": {"u": 1}}, figures, {"size": {"t a"}}),
            ["1 instructions on u", "2 size on t"])
        #  Cycles are the boards' to judge, not this reuse's.
        self.assertEqual(gate_inputs.unheld_moves({"cycles": {"esp32": 1}}, [], {}), [])

    def test_a_run_without_moves_and_the_same_key_needs_no_recording(self):
        self.moves = {}
        self.assertTrue(self.decide()[0])
        self.assertEqual(self.recordings, [])

    def test_boards_with_cycles_no_baseline_records_are_main_s_refusal(self):
        self.run.update(event="workflow_dispatch")
        self.jobs = [{"name": name, "conclusion": "success"}
                     for name in gate_inputs.board_jobs() + gate_inputs.AGREEMENT]
        self.main()
        whole = {BASE: "w0", "HEAD": "w1"}

        def boards(answer):
            return gate_inputs.decide_boards(
                self.event_name, self.event, self.api, self.keys.get, whole.get,
                self.checked_out, "gate.yml", NOW, self.moves_of, lambda run: answer)
        self.assertTrue(boards((False, "unrecorded"))[0])  # size moves do not count here
        self.moves = {"cycles": {"esp32": 2}}
        self.assertTrue(boards((True, "recorded"))[0])
        with self.assertRaisesRegex(gate_inputs.Unrecorded, "reported cycles"):
            boards((False, "esp32/k does not record the run's figure"))


class Workflow(unittest.TestCase):
    """Hold every required matrix leg to the literal reuse inventory."""

    def test_crypto_runs_the_batch_evidence_and_the_schedule_on_a_full_gate(self):
        self.assertIn("crypto", gate_inputs.TIER2_CORE)
        self.assertNotIn("crypto-schedule", gate_inputs.TIER2_CORE)
        self.assertIn("crypto-schedule", gate_inputs.FULL_ONLY)
        jobs = workflow_jobs((ROOT / ".github/workflows/gate.yml").read_text())
        for name, group in (("crypto", "batch"), ("crypto-schedule", "schedule")):
            job = " ".join(line.strip() for line in jobs[name])
            self.assertIn("needs: [inputs, linux-debug-build]", job)
            self.assertIn("python3 scripts/crypto/evidence.py "
                          "--refine compiler/ada/build/linux-amd64/debug/bin/refine "
                          '--summary "$GITHUB_STEP_SUMMARY" ' + group, job)
        batch = " ".join(line.strip() for line in jobs["crypto"])
        self.assertIn("packages: z3", batch)
        self.assertNotIn("schedule", batch.replace("crypto-schedule", ""))
        schedule = " ".join(line.strip() for line in jobs["crypto-schedule"])
        self.assertIn("packages: wolfssl", schedule)
        self.assertIn("&& needs.inputs.outputs.tier != 'lean'", schedule)
        self.assertNotIn("selected", schedule)
        names = gate_inputs.reuse_jobs(GATE.read_text())
        self.assertIn("crypto", names)
        self.assertIn("crypto-schedule", names)

    def test_crypto_timing_runs_both_hosts_on_a_full_gate(self):
        #  D7197: the native timing runs, never on a lean gate, one leg a host.
        self.assertIn("crypto-timing", gate_inputs.FULL_ONLY)
        self.assertNotIn("crypto-timing", gate_inputs.TIER2_CORE)
        jobs = workflow_jobs(GATE.read_text())
        job = " ".join(line.strip() for line in jobs["crypto-timing"])
        self.assertIn("needs: [inputs, linux-debug-build, arm64-debug-build]", job)
        self.assertIn("&& needs.inputs.outputs.tier != 'lean'", job)
        self.assertIn("python3 scripts/crypto/timing.py run --run schedule --core 1", job)
        self.assertIn("--allow-inconclusive", job)
        names = gate_inputs.reuse_jobs(GATE.read_text())
        self.assertIn("crypto-timing-x86-64", names)
        self.assertIn("crypto-timing-arm64", names)

    def test_wasm_runs_all_corpora_with_both_builds_in_the_lean_gate(self):
        self.assertIn("wasm", gate_inputs.TIER2_CORE)
        lanes = json.loads((ROOT / ".github/gate-lanes.json").read_text())["lanes"]
        self.assertIn("runtime/browser/**", lanes["wasm"]["inputs"])
        jobs = workflow_jobs((ROOT / ".github/workflows/gate.yml").read_text())
        job = " ".join(line.strip() for line in jobs["wasm"])
        self.assertIn("needs: [inputs, linux-debug-build, linux-release-build]", job)
        self.assertIn("hashFiles('scripts/wasm_tools.py')", job)
        self.assertIn("python3 scripts/wasm_tools.py", job)
        self.assertIn("CHROMIUM=$RUNNER_TEMP/wasm-tools/", job)
        self.assertIn("name: wasm-browser path: | ${{ runner.temp }}/browser.log "
                      "${{ runner.temp }}/frames/*.rgba", job)
        for example in ("gpu/coverage.sh", "gpu/run.sh", "window/test.sh --graphics",
                        "gpu/compute/run.sh --browser"):
            self.assertIn("examples/" + example, job)
        self.assertIn("examples/gpu/metal/run.sh", " ".join(jobs["darwin-host"]))
        for driver in ("wasm", "wasi", "browser"):
            self.assertIn(f"python3 compiler/tests/{driver}.py "
                          "compiler/ada/build/linux-amd64/debug/bin/refine "
                          "compiler/ada/build/linux-amd64/release/bin/refine", job)

    def test_every_comparison_reports_on_a_branch_and_keeps_what_it_reported(self):
        #  D2854: each measurement comparison the gate runs reports a move
        #  and passes on every event but main's, and the artifact its
        #  figures go to carries the report to the aggregate's annotation.
        source = (ROOT / ".github/workflows/gate.yml").read_text()
        branch = "${{ github.ref != 'refs/heads/main' && 'yes' || '' }}"
        compares = re.findall(r"(?:measure|timing)\.py compare( \$\{REPORT:\+--report\})?",
                              source)
        self.assertEqual(len(compares), 5)
        self.assertEqual(compares, [" ${REPORT:+--report}"] * 5)
        self.assertEqual(source.count("REPORT: " + branch), 4)
        self.assertIn("--output=\"$RUNNER_TEMP/freebsd-evidence\" \\\n            ${{ matrix.kind"
                      " == 'size' && github.ref != 'refs/heads/main' && '--report' || '' }}",
                      source)
        uploads = re.findall(r"name: (measure-(?:size|instructions|cycles)[^\n]*)\n"
                             r"\s+path: \|\n((?:\s+\$\{\{[^\n]*\n)+)", source)
        self.assertEqual(len(uploads), 5, uploads)
        for name, paths in uploads:
            with self.subTest(artifact=name):
                self.assertEqual(paths.count("/moves.json"),
                                 paths.count("/size.json") + paths.count("/instructions.json")
                                 + paths.count("/figures.json"))
        self.assertIn("python3 scripts/gate_inputs.py moves", source)
        self.assertIn("INHERITED: ${{ needs.inputs.outputs.moves }}", source)
        self.assertIn("moves: ${{ steps.reuse.outputs.moves }}", source)

    def test_the_aggregate_s_figure_and_noise_downloads_fail_the_run(self):
        """V6-02: a lost transfer of the figures or the noise retries fails
        the aggregate rather than recording no unrecorded figure and no
        noise regression; a pattern no artifact matches is no failure."""
        source = (ROOT / ".github/workflows/gate.yml").read_text()
        for pattern in ("measure-size-*", "measure-instructions-*", "noise-retries-*"):
            with self.subTest(pattern=pattern):
                steps = re.findall(r"\n      - name: [^\n]*\n((?:        [^\n]*\n)+?)"
                                   r"(?:          [^\n]*\n)*?          pattern: "
                                   + re.escape(pattern) + "\n", source)
                self.assertEqual(len(steps), 1, steps)
                self.assertNotIn("continue-on-error", steps[0])

    def test_a_step_piping_into_tee_keeps_the_command_s_status(self):
        """V6-16: a failed build piped into `tee` fails its step."""
        source = (ROOT / ".github/workflows/gate.yml").read_text()
        blocks = re.findall(r"\n        run: \|\n((?:          [^\n]*\n|\n)+)", source)
        piped = [block for block in blocks if re.search(r"\| tee\b", block)]
        self.assertTrue(piped)
        for block in piped:
            with self.subTest(block=block.splitlines()[0]):
                self.assertRegex(block.lstrip(), r"^set -[a-z]*o pipefail\b")

    def test_every_needed_job_is_required_for_reuse(self):
        directory = ROOT / ".github/workflows"
        called = {".github/workflows/" + path.name: path.read_text()
                  for path in directory.glob("*.yml")}
        self.assertEqual(workflow_reuse_gaps((directory / "gate.yml").read_text(), called),
                         (set(), set()))

    def test_each_actual_reuse_name_is_independently_required(self):
        directory = ROOT / ".github/workflows"
        source = (directory / "gate.yml").read_text()
        called = {".github/workflows/" + path.name: path.read_text()
                  for path in directory.glob("*.yml")}
        commands = list(re.finditer(r"gate_inputs\.py reuse gate\.yml(.*?)>>", source, re.S))
        self.assertEqual(len(commands), 1)
        command = commands[0]
        arguments = shlex.split(command[1].replace("\\\n", " "))
        for name in arguments:
            with self.subTest(name=name):
                changed = (source[:command.start(1)] + " "
                           + shlex.join([other for other in arguments if other != name])
                           + " " + source[command.end(1):])
                self.assertEqual(workflow_reuse_gaps(changed, called), ({name}, set()))

    @staticmethod
    def sample(names="compiler-1 compiler-2"):
        return """jobs:
  inputs:
    steps:
      - run: |
          python3 scripts/gate_inputs.py reuse gate.yml \
            %s gate >> "$GITHUB_OUTPUT"
  compiler:
    name: compiler-${{ matrix.shard }}
    strategy:
      matrix:
        shard: [1, 2]
  suspended:
    if: false
    strategy:
      matrix: ${{ fromJSON(inputs.dynamic) }}
  gate:
    needs: [inputs, compiler]
""" % names

    def test_removing_one_reuse_leg_cannot_hide_behind_the_other(self):
        self.assertEqual(workflow_reuse_gaps(self.sample("compiler-1"), {}),
                         ({"compiler-2"}, set()))

    def test_adding_a_matrix_leg_requires_its_exact_name(self):
        source = self.sample().replace("shard: [1, 2]", "shard: [1, 2, 3]")
        self.assertEqual(workflow_reuse_gaps(source, {}), ({"compiler-3"}, set()))

    def test_removing_a_matrix_leg_or_changing_its_name_exposes_stale_reuse(self):
        source = self.sample().replace("shard: [1, 2]", "shard: [1]")
        self.assertEqual(workflow_reuse_gaps(source, {}), (set(), {"compiler-2"}))
        source = self.sample().replace("name: compiler-", "name: renamed-")
        self.assertEqual(workflow_reuse_gaps(source, {}),
                         ({"renamed-1", "renamed-2"}, {"compiler-1", "compiler-2"}))

    def test_ordinary_and_transitively_needed_jobs_count(self):
        source = self.sample().replace("  compiler:\n", "  build:\n    runs-on: ubuntu-24.04\n  compiler:\n    needs: build\n")
        self.assertEqual(workflow_reuse_gaps(source, {}), ({"build"}, set()))

    def test_unknown_matrix_shapes_and_name_expressions_fail_closed(self):
        for source in (
                self.sample().replace("shard: [1, 2]", "shard: ${{ fromJSON(inputs.parts) }}"),
                self.sample().replace("matrix.shard", "matrix.unknown"),
                self.sample().replace("matrix.shard", "format('leg-{0}', matrix.shard)"),
                self.sample().replace("        shard: [1, 2]", "        exclude: [{shard: 2}]"),
                self.sample().replace("    name: compiler-${{ matrix.shard }}\n", ""),
                self.sample().replace("shard: [1, 2]", "shard: [1, 1]")):
            with self.subTest(source=source), self.assertRaises(ValueError):
                workflow_reuse_gaps(source, {})

    def test_a_matrix_mixing_forms_is_refused_naming_the_forms_read(self):
        combined = self.sample().replace(
            "        shard: [1, 2]",
            "        shard: [1, 2]\n        include:\n          - {shard: 3}")
        reversed_ = self.sample().replace(
            "        shard: [1, 2]",
            "        include:\n          - {shard: 3}\n        shard: [1, 2]")
        for source, first in ((combined, "mixed or repeated matrix include: "),
                              (reversed_, "mixed or duplicate matrix axes at "
                                          "`shard: [1, 2]`: ")):
            with self.subTest(first=first), \
                    self.assertRaises(ValueError) as raised:
                workflow_reuse_gaps(source, {})
            self.assertTrue(str(raised.exception).startswith(first),
                            raised.exception)
            for form in ("only axis lines `name: [a, b]`",
                         "only one `include:` list",
                         "`- {key: value, ...}` on one line",
                         "axes beside `include`",
                         "write every leg as an `include` row"):
                self.assertIn(form, str(raised.exception))

    def test_cartesian_axes_enumerate_every_combination(self):
        source = self.sample().replace("name: compiler-${{ matrix.shard }}",
            "name: compiler-${{ matrix.shard }}-${{ matrix.mode }}").replace(
            "        shard: [1, 2]", "        shard: [1, 2]\n        mode: [debug, release]")
        missing, extra = workflow_reuse_gaps(source, {})
        self.assertEqual(missing, {"compiler-1-debug", "compiler-1-release",
                                   "compiler-2-debug", "compiler-2-release"})
        self.assertEqual(extra, {"compiler-1", "compiler-2"})

    def test_inline_include_and_optional_freebsd_part_are_exact(self):
        source = self.sample("'freebsd-amd64-runtime' 'freebsd-arm64-runtime-1'").replace(
            "name: compiler-${{ matrix.shard }}",
            "name: freebsd-${{ matrix.arch }}-${{ matrix.kind }}"
            "${{ matrix.part && format('-{0}', matrix.part) || '' }}").replace(
            "        shard: [1, 2]", """        include:
          - {arch: amd64, kind: runtime}
          - {arch: arm64, kind: runtime, part: 1}""")
        self.assertEqual(workflow_reuse_gaps(source, {}), (set(), set()))
        source = source.replace("part: 1}", "part: 2}")
        self.assertEqual(workflow_reuse_gaps(source, {}),
                         ({"freebsd-arm64-runtime-2"}, {"freebsd-arm64-runtime-1"}))

    def test_called_workflow_names_every_manifest_leg_and_aggregate(self):
        source = self.sample("'compiler / manifest (linux 1)' 'compiler / agree'").replace(
            "    name: compiler-${{ matrix.shard }}\n    strategy:\n      matrix:\n        shard: [1, 2]",
            "    uses: ./.github/workflows/determinism.yml")
        path = ".github/workflows/determinism.yml"
        called = {path: """jobs:
  manifest:
    name: manifest (${{ matrix.platform }} ${{ matrix.part }})
    strategy:
      matrix:
        include:
          - platform: linux
            part: 1
  agree:
    needs: manifest
"""}
        self.assertEqual(workflow_reuse_gaps(source, called), (set(), set()))
        called[path] = called[path].replace("            part: 1", "            part: 1\n          - platform: linux\n            part: 2")
        self.assertEqual(workflow_reuse_gaps(source, called),
                         ({"compiler / manifest (linux 2)"}, set()))
        with self.assertRaises(ValueError):
            workflow_reuse_gaps(source, {})


GATE = ROOT / ".github/workflows/gate.yml"
SOFTWARE_IF = ("needs.inputs.outputs.software == 'true'",
               "needs.inputs.outputs.reuse != 'true'")
BOARDS_IF = "needs.inputs.outputs.boards == 'true'"
#  The flake jobs run under a release's flake-hash reuse too (D4339), and
#  no other job does.
FLAKE_IF = ("needs.inputs.outputs.software == 'true' && (needs.inputs.outputs.reuse"
            " != 'true' && (needs.inputs.outputs.tier != 'lean' || contains(fromJSON("
            "needs.inputs.outputs.selected || '[]'), 'flake')) || needs.inputs.outputs.release-hashes == 'true')")
ALWAYS_RUN = ("documents", "scripts")
DETERMINISM_IF = ("!cancelled() && needs.inputs.result == 'success'",
                  "&& !contains(needs.*.result, 'failure')",
                  "&& (%s" % BOARDS_IF,
                  "|| %s && %s" % SOFTWARE_IF,
                  "&& !contains(fromJSON(needs.inputs.outputs.kept || '[]'), 'determinism'))")


def gate_closure(workflow):
    """The aggregate's needed job identities, `inputs` and `gate` among them."""
    jobs = workflow_jobs(workflow)
    needed, seen = ["gate"], set()
    while needed:
        identity = needed.pop()
        if identity not in seen:
            seen.add(identity)
            needed.extend(job_needs(jobs[identity]))
    return jobs, seen


TIMING_IF = "needs.inputs.outputs.timing == 'true'"
LEGS_IF = "needs.board-bundles.outputs.legs-reuse != 'true'"


def scope_gaps(workflow):
    """Jobs whose condition does not follow the event's scope, with why."""
    jobs, needed = gate_closure(workflow)
    gaps = []
    for identity in sorted(needed):
        body = jobs[identity]
        condition = job_field(body, "if") or ""
        text = "\n".join(body)
        if identity in ("inputs", "gate") + ALWAYS_RUN:
            wanted = "always()" if identity == "gate" else ""
            if condition != wanted:
                gaps.append("%s: if is %r, not %r" % (identity, condition, wanted))
        elif identity in gate_inputs.TIMING:
            if condition != TIMING_IF:
                gaps.append("%s: a timing job runs by the timing scope alone" % identity)
        elif identity in gate_inputs.PHYSICAL:
            #  The legs alone may skip, and only for board-bundles' word that
            #  a passed run of their board identity stands in (D2774).
            if identity == "board":
                condition = condition.replace(" && " + LEGS_IF, "", 1)
            if BOARDS_IF not in condition or "reuse" in condition or "software" in condition:
                gaps.append("%s: a physical job runs by the boards scope alone" % identity)
            if "secrets." in text:
                gaps.append("%s: a physical job reads a secret" % identity)
        elif identity == gate_inputs.DETERMINISM:
            #  Every host's where the boards run, x86-64's on any other run
            #  of the software lanes (D4178): it runs on either scope,
            #  past build jobs a boards-only event skips.
            if condition != ">-" or not all(
                    "      %s" % part in text for part in DETERMINISM_IF) \
                    or "      hosts: ${{ %s && 'all' || 'x86_64-linux' }}" % BOARDS_IF \
                    not in text:
                gaps.append("%s: the hosts' manifests run by the boards scope, "
                            "x86-64's by the software scope" % identity)
        elif identity == gate_inputs.FLAKE_JOB:
            if condition != FLAKE_IF:
                gaps.append("%s: the flake jobs skip for a reused pass but a "
                            "release's hashes, and for a boards-only event" % identity)
        elif not all(part in condition for part in SOFTWARE_IF) \
                or "release-hashes" in text:
            gaps.append("%s: a software lane must skip for a reused pass and a "
                        "boards-only event" % identity)
    for identity in gate_inputs.PHYSICAL + gate_inputs.TIMING:
        if identity not in needed:
            gaps.append("%s: the aggregate does not need a physical job" % identity)
    for identity, body in jobs.items():
        on_rig = any("landin-rig" in line for line in body)
        if on_rig and (identity not in gate_inputs.PHYSICAL
                       or job_field(body, "runs-on") != "[landin-rig]"):
            gaps.append("%s: only a physical job runs on the rig" % identity)
    return gaps


#  Where docs/process.md names the controls that hold gate.yml's jobs.
INVENTORY_HEADING = "### The controls that hold the job inventory"


def gate_readers():
    """The test files that name gate.yml: scripts/tests and each
    environment's own tests."""
    found = []
    for path in (sorted((ROOT / "scripts/tests").glob("*.py"))
                 + sorted((ROOT / "environments").glob("*/test.py"))):
        if "gate.yml" in path.read_text(encoding="utf-8"):
            found.append(path.relative_to(ROOT).as_posix())
    return found


class Inventory(unittest.TestCase):
    """The gate's inventory controls are named in one place.

    They are in five files, and a scope change once found each by failing
    it.  The gate reference lists them, and this holds the list to every
    test file that names the workflow, so a new control is added to it.
    """

    def section(self):
        text = (ROOT / "docs/process.md").read_text(encoding="utf-8")
        self.assertEqual(text.count(INVENTORY_HEADING + "\n"), 1)
        return text.split(INVENTORY_HEADING + "\n", 1)[1].split("\n#", 1)[0]

    def test_every_test_file_naming_the_gate_is_in_the_reference(self):
        section = self.section()
        readers = gate_readers()
        self.assertIn("scripts/tests/test_gate_inputs.py", readers)
        self.assertIn("environments/cortex-m/test.py", readers)
        for name in readers:
            self.assertIn("`%s`" % name, section,
                          "%s names gate.yml and docs/process.md's \"%s\" "
                          "does not name it; say there what it holds of the "
                          "workflow, or that it holds nothing"
                          % (name, INVENTORY_HEADING.lstrip("# ")))

    def test_the_reference_names_no_file_that_is_gone(self):
        named = re.findall(r"`((?:scripts/tests|environments)/[\w./-]+\.py)`",
                           self.section())
        self.assertGreaterEqual(len(named), 5)
        for name in named:
            self.assertTrue((ROOT / name).is_file(), name)
            self.assertIn(name, gate_readers())

    def test_the_scope_condition_is_held_in_one_control(self):
        #  The conjuncts of the event's scope are spelt in this file and in
        #  no other test, so a scope change edits one control.
        for name in gate_readers():
            if name == "scripts/tests/test_gate_inputs.py":
                continue
            text = (ROOT / name).read_text(encoding="utf-8")
            for conjunct in SOFTWARE_IF + (BOARDS_IF,):
                self.assertNotIn(conjunct, text, name)


class Physical(unittest.TestCase):
    """Hold the physical jobs to their own category: never reused, by scope."""

    def setUp(self):
        self.source = GATE.read_text()

    def test_every_job_follows_the_events_scope(self):
        self.assertEqual(scope_gaps(self.source), [])

    def test_a_software_lane_without_the_scope_is_refused(self):
        source = self.source.replace(
            "  scaling:\n    needs: [inputs, linux-release-build]\n"
            "    if: needs.inputs.outputs.software == 'true' && needs.inputs.outputs.reuse != 'true'"
            " && !contains(fromJSON(needs.inputs.outputs.kept || '[]'), 'scaling')"
            " && (needs.inputs.outputs.tier != 'lean' || contains(fromJSON(needs.inputs.outputs.selected || '[]'), 'scaling'))\n",
            "  scaling:\n    needs: [inputs, linux-release-build]\n"
            "    if: needs.inputs.outputs.reuse != 'true'\n")
        self.assertNotEqual(source, self.source)
        self.assertEqual(scope_gaps(source), [
            "scaling: a software lane must skip for a reused pass and a boards-only event"])

    def test_a_board_job_skipped_by_reuse_is_refused(self):
        source = self.source.replace(
            "    if: needs.inputs.outputs.boards == 'true'\n    runs-on: ubuntu-24.04\n",
            "    if: needs.inputs.outputs.boards == 'true' && needs.inputs.outputs.reuse != 'true'\n"
            "    runs-on: ubuntu-24.04\n")
        self.assertNotEqual(source, self.source)
        self.assertEqual(scope_gaps(source),
                         ["board-bundles: a physical job runs by the boards scope alone"])

    def test_a_secret_on_the_rig_is_refused(self):
        source = self.source.replace(
            "          PORT: ${{ matrix.port }}\n          MANIFEST:",
            "          PORT: ${{ matrix.port }}\n          TOKEN: ${{ secrets.RIG }}\n          MANIFEST:")
        self.assertNotEqual(source, self.source)
        self.assertEqual(scope_gaps(source), ["board: a physical job reads a secret"])

    def test_the_rig_runs_physical_jobs_alone(self):
        source = self.source.replace("  scaling:\n    needs: [inputs, linux-release-build]\n",
                                     "  scaling:\n    needs: [inputs, linux-release-build]\n"
                                     "    runs-on: [landin-rig]\n", 1)
        self.assertIn("scaling: only a physical job runs on the rig", scope_gaps(source))

    def test_the_physical_names_are_every_board_leg_and_never_in_the_reuse_list(self):
        called = {".github/workflows/" + path.name: path.read_text()
                  for path in GATE.parent.glob("*.yml")}
        _, never = required_workflow_names(self.source, called, gate_inputs.PHYSICAL)
        self.assertEqual(never, {"board-bundles"} | {"board-" + port
                                                     for port in gate_inputs.BOARD_PORTS})
        inputs = "\n".join(workflow_jobs(self.source)["inputs"])
        command = re.search(r"gate_inputs\.py reuse gate\.yml(.*?)>>", inputs, re.S)
        for name in sorted(never):
            with self.subTest(name=name):
                changed = self.source.replace(command[1], " " + name + command[1], 1)
                self.assertEqual(workflow_reuse_gaps(changed, called), (set(), {name}))

    def test_the_boards_are_timed_by_the_timing_scope_alone(self):
        """The timing images are built, run and compared only on an event
        that times the boards, and the comparison only once every leg
        passed: the legs give gate.py the timing bundle under the scope's
        flag, and the aggregate reads the base's baselines from history."""
        jobs = workflow_jobs(self.source)
        bundles = "\n".join(jobs["board-bundles"])
        step = bundles.split("- name: Build the timing runs' images", 1)[1].split("- name:", 1)[0]
        self.assertIn("if: " + TIMING_IF + "\n", step)
        self.assertIn('--output "$RUNNER_TEMP/board-bundles/timing"', step)
        leg = "\n".join(jobs["board"])
        self.assertIn("TIMING: ${{ needs.inputs.outputs.timing }}", leg)
        self.assertIn('timing="--timing=$RUNNER_TEMP/board-bundles/timing"', leg)
        aggregate = "\n".join(jobs["gate"])
        self.assertIn("fetch-depth: 0", aggregate)
        compared = aggregate.split("- name: Every port's cycles", 1)[1].split("- name:", 1)[0]
        condition = " ".join(compared.split("run:", 1)[0].split())
        for part in ("always()", TIMING_IF, BOARDS_IF, "needs.board.result == 'success'"):
            self.assertIn(part, condition)
        self.assertIn("timing.py figures --evidence", compared)
        self.assertIn("timing.py compare", compared)

    def test_the_board_matrix_is_every_port_once(self):
        rows = matrix_rows(workflow_jobs(self.source)["board"])
        self.assertEqual(tuple(row["port"] for row in rows), gate_inputs.BOARD_PORTS)
        self.assertEqual({row["port"]: row["timeout"] for row in rows if row["timeout"] != "50"},
                         {"pico2": "70"})

    def test_the_board_legs_need_no_host_tool_the_rig_runner_lacks(self):
        # The rig's runner carries git, python3, coreutils, findutils, sed and
        # the board tools; a missing diffutils once made a leg's file-list
        # check report a mismatch for a command it could not find.
        board = "\n".join(workflow_jobs(self.source)["board"])
        for tool in ("cmp", "diff", "jq", "curl", "wget"):
            with self.subTest(tool=tool):
                self.assertIsNone(re.search(r"(^|[\s|;(!])%s\s" % tool, board), tool)

    def test_a_busy_rig_ends_in_its_own_outcome_inside_every_timeout(self):
        # A lock wait the job's timeout cuts short would be a killed job,
        # not the board gate's rig-busy outcome; exec lets the runner's
        # cancel signal reach the board gate rather than its shell.
        board = "\n".join(workflow_jobs(self.source)["board"])
        step = re.search(r"exec python3 environments/boards/gate\.py .*?--lock-wait=(\d+)", board, re.S)
        self.assertIsNotNone(step, "the board step must exec gate.py with an explicit --lock-wait")
        for row in matrix_rows(workflow_jobs(self.source)["board"]):
            with self.subTest(port=row["port"]):
                self.assertLessEqual(int(step[1]) + 20 * 60, int(row["timeout"]) * 60)

    def test_the_aggregate_keeps_documents_and_scripts_always(self):
        gate = "\n".join(workflow_jobs(self.source)["gate"])
        self.assertIn("verdict", gate)
        self.assertIn("--always documents scripts", gate)

    def test_the_events_and_their_concurrency(self):
        head = self.source.split("\njobs:\n", 1)[0]
        self.assertIn("    - cron: '0 4 * * *'", head)
        self.assertIn("        options: [full, boards]\n        default: full", head)
        self.assertIn("cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}", head)
        self.assertIn("format('main-{0}', github.run_id)", head)


def job(result, **outputs):
    return {"result": result, "outputs": outputs}


class Verdict(unittest.TestCase):
    ALWAYS = ("inputs", "documents", "scripts")

    def needs(self, reuse, lanes):
        return {"inputs": job("success", reuse=reuse),
                "documents": job("success"), "scripts": job("success"),
                "compiler": job(lanes), "cortex-m": job(lanes)}

    def test_every_lane_ran_and_passed(self):
        self.assertEqual(gate_inputs.verdict(self.needs("false", "success"), self.ALWAYS), [])

    def test_every_lane_skipped_for_a_reused_pass(self):
        self.assertEqual(gate_inputs.verdict(self.needs("true", "skipped"), self.ALWAYS), [])

    def test_a_skipped_lane_without_a_reuse_fails(self):
        self.assertTrue(gate_inputs.verdict(self.needs("false", "skipped"), self.ALWAYS))

    def test_a_failed_lane_fails(self):
        self.assertTrue(gate_inputs.verdict(self.needs("false", "failure"), self.ALWAYS))

    def test_a_lane_that_ran_under_a_reuse_fails(self):
        self.assertTrue(gate_inputs.verdict(self.needs("true", "success"), self.ALWAYS))

    def test_documents_and_scripts_are_never_excused(self):
        needs = self.needs("true", "skipped")
        needs["documents"] = job("skipped")
        self.assertTrue(gate_inputs.verdict(needs, self.ALWAYS))

    def test_a_failed_inputs_job_fails(self):
        needs = self.needs("true", "skipped")
        needs["inputs"]["result"] = "failure"
        self.assertTrue(gate_inputs.verdict(needs, self.ALWAYS))
        self.assertTrue(gate_inputs.verdict({}, self.ALWAYS))


PASSED = {port: "passed" for port in gate_inputs.BOARD_PORTS}


class BoardVerdict(unittest.TestCase):
    """The verdict on each event's scope, its board jobs and their outcomes."""
    ALWAYS = ("inputs", "documents", "scripts")
    OURS = gate_inputs.BOARD_REPOSITORY_ID
    MAIN = gate_inputs.scope("push", "refs/heads/main", OURS, {}, head_message="Gate: complete")
    BRANCH = gate_inputs.scope("push", "refs/heads/topic", OURS, {}, head_message="Gate: complete")
    BOARDS = gate_inputs.scope("workflow_dispatch", "refs/heads/topic", OURS,
                               {"inputs": {"scope": "boards"}})
    SCHEDULE = gate_inputs.scope("schedule", "refs/heads/main", OURS, {})

    def needs(self, scope, lanes, boards, reuse="false", timing=None):
        outputs = {"reuse": reuse, "software": gate_inputs.flag(scope["software"]),
                   "boards": gate_inputs.flag(scope["boards"]),
                   "timing": gate_inputs.flag(scope["timing"]),
                   "tier": scope["tier"]}
        if timing is None:
            timing = "success" if scope["timing"] else "skipped"
        return {"inputs": {"result": "success", "outputs": outputs},
                "documents": job("success"), "scripts": job("success"),
                "compiler": job(lanes), "cortex-m": job(lanes),
                "board-bundles": job(boards), "board": job(boards),
                "measure-time": job(timing)}

    def verdict(self, scope, lanes, boards, reuse="false", evidence=PASSED, timing=None):
        return gate_inputs.verdict(self.needs(scope, lanes, boards, reuse, timing),
                                   self.ALWAYS, scope, evidence)

    def test_the_hosts_are_compared_where_the_boards_run(self):
        """D4178: every host's manifests and `agree` on an event that runs
        its boards, x86-64's alone on another that runs the software lanes,
        none where a passed run stands in for both."""
        def verdict(scope, lanes, boards, determinism, hosts, reuse="false",
                    taken=None):
            needs = self.needs(scope, lanes, boards, reuse)
            if taken:
                needs = self.reused(scope, "boards", "true", lanes=lanes,
                                    timing="skipped" if scope["timing"] else None)
            needs["determinism"] = job(determinism, hosts=hosts)
            return gate_inputs.verdict(needs, self.ALWAYS, scope,
                                       {} if taken else PASSED)
        self.assertEqual(verdict(self.BRANCH, "success", "skipped", "success",
                                 "x86_64-linux"), [])
        self.assertEqual(verdict(self.BOARDS, "skipped", "success", "success", "all"), [])
        self.assertEqual(verdict(self.SCHEDULE, "success", "success", "success", "all"), [])
        #  Main's push that runs its own boards compares the hosts even
        #  when it takes the software pass.
        self.assertEqual(verdict(self.MAIN, "skipped", "success", "success", "all",
                                 reuse="true"), [])
        self.assertEqual(verdict(self.MAIN, "skipped", "skipped", "skipped", "",
                                 reuse="true", taken=True), [])
        for scope in (self.BOARDS, self.SCHEDULE, self.MAIN):
            with self.subTest(scope=scope):
                lanes = "success" if scope["software"] else "skipped"
                problems = verdict(scope, lanes, "success", "success", "x86_64-linux")
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("not every host's", problems[0])
                self.assertTrue(verdict(scope, lanes, "success", "skipped", ""))
        self.assertTrue(verdict(self.BRANCH, "success", "skipped", "skipped", ""))

    def test_timing_runs_on_the_schedule_and_a_dispatch_alone(self):
        self.assertTrue(self.SCHEDULE["timing"] and self.BOARDS["timing"])
        self.assertFalse(self.MAIN["timing"] or self.BRANCH["timing"])
        self.assertTrue(self.verdict(self.SCHEDULE, "success", "success", timing="skipped"))
        self.assertTrue(self.verdict(self.BOARDS, "skipped", "success", timing="failure"))
        self.assertTrue(self.verdict(self.BRANCH, "success", "skipped", evidence={},
                                     timing="success"))

    def test_a_timing_failure_is_not_named_a_board_failure(self):
        problems = self.verdict(self.BOARDS, "skipped", "success", timing="failure")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("timing evidence, not a board failure", problems[0])
        self.assertNotIn("physical evidence missing", problems[0])
        summary = gate_inputs.report(
            self.needs(self.BOARDS, "skipped", "success", timing="failure"),
            problems, self.BOARDS, PASSED)
        self.assertIn("- timing, judged apart from the boards: measure-time not passed",
                      summary)
        self.assertIn("board-pico2: passed", summary)

    def reused(self, scope, what, said, lanes="skipped", boards="skipped", timing=None):
        needs = self.needs(scope, lanes, boards, reuse="true", timing=timing)
        needs["inputs"]["outputs"].update({what: "false", what + "-reuse": said,
                                           what + "-from": "https://example/run/9"})
        return needs

    def test_a_main_push_may_take_its_boards_from_a_passed_run(self):
        needs = self.reused(self.MAIN, "boards", "true")
        self.assertEqual(gate_inputs.verdict(needs, self.ALWAYS, self.MAIN, {}), [])
        summary = gate_inputs.report(needs, [], self.MAIN, {})
        self.assertIn("taken from https://example/run/9", summary)
        #  Without the reuse, skipped boards on main are missing evidence.
        needs["inputs"]["outputs"]["boards-reuse"] = "false"
        self.assertTrue(gate_inputs.verdict(needs, self.ALWAYS, self.MAIN, {}))

    def test_a_dispatch_never_takes_boards(self):
        needs = self.reused(self.BOARDS, "boards", "true", timing="skipped")
        self.assertTrue(gate_inputs.verdict(needs, self.ALWAYS, self.BOARDS, {}))

    def test_an_unmoved_schedule_takes_its_boards_and_timing_together(self):
        """D2775: the schedule leaves both out on a commit a passed
        schedule run ran; either alone is missing evidence."""
        needs = self.reused(self.SCHEDULE, "boards", "true", timing="skipped")
        self.assertTrue(gate_inputs.verdict(needs, self.ALWAYS, self.SCHEDULE, {}))
        needs["inputs"]["outputs"].update({"timing": "false", "timing-reuse": "true"})
        self.assertEqual(gate_inputs.verdict(needs, self.ALWAYS, self.SCHEDULE, {}), [])
        needs["inputs"]["outputs"]["boards-reuse"] = "false"
        self.assertTrue(gate_inputs.verdict(needs, self.ALWAYS, self.SCHEDULE, {}))

    def test_a_dispatch_may_take_its_timing_from_a_timed_run(self):
        needs = self.reused(self.BOARDS, "timing", "true", boards="success",
                            timing="skipped")
        self.assertEqual(gate_inputs.verdict(needs, self.ALWAYS, self.BOARDS,
                                             PASSED), [])
        self.assertIn("- timing: taken from https://example/run/9",
                      gate_inputs.report(needs, [], self.BOARDS, PASSED))

    def test_a_main_push_with_every_board_passed(self):
        self.assertEqual(self.verdict(self.MAIN, "success", "success"), [])

    def test_a_main_push_whose_boards_did_not_pass_fails(self):
        for result in ("failure", "skipped", "cancelled"):
            with self.subTest(result=result):
                problems = self.verdict(self.MAIN, "success", result)
                self.assertTrue(problems)
                self.assertTrue(all("physical evidence missing is not a pass" in problem
                                    for problem in problems), problems)

    def test_a_main_push_with_one_leg_not_passed_fails(self):
        for label in ("rig-busy", "needs-setup: power-only port", "no outcome"):
            with self.subTest(label=label):
                evidence = dict(PASSED, pico2=label)
                self.assertEqual(self.verdict(self.MAIN, "success", "success", evidence=evidence),
                                 ["board-pico2: %s: physical evidence missing is not a pass"
                                  % label])

    def test_a_main_push_reusing_software_still_needs_fresh_boards(self):
        self.assertEqual(self.verdict(self.MAIN, "skipped", "success", reuse="true"), [])
        self.assertTrue(self.verdict(self.MAIN, "skipped", "skipped", reuse="true"))

    def test_a_branch_push_skips_the_boards(self):
        self.assertEqual(self.verdict(self.BRANCH, "success", "skipped", evidence={}), [])
        self.assertEqual(self.verdict(self.BRANCH, "skipped", "skipped", reuse="true",
                                      evidence={}), [])

    def test_boards_that_ran_for_a_branch_push_fail(self):
        problems = self.verdict(self.BRANCH, "success", "success", evidence={})
        self.assertEqual(problems, [
            "board is success, not skipped: a board job ran for an event outside board scope",
            "board-bundles is success, not skipped: a board job ran for an event outside board scope"])

    def test_a_boards_only_dispatch_runs_no_software_lane(self):
        self.assertEqual(self.verdict(self.BOARDS, "skipped", "success"), [])
        self.assertTrue(self.verdict(self.BOARDS, "success", "success"))
        self.assertTrue(self.verdict(self.BOARDS, "skipped", "failure"))
        needs = self.needs(self.BOARDS, "skipped", "success")
        needs["scripts"] = job("skipped")
        self.assertTrue(gate_inputs.verdict(needs, self.ALWAYS, self.BOARDS, PASSED))

    def test_a_full_dispatch_runs_both(self):
        full = gate_inputs.scope("workflow_dispatch", "refs/heads/topic", self.OURS,
                                 {"inputs": {"scope": "full"}})
        self.assertEqual(self.verdict(full, "success", "success"), [])
        self.assertTrue(self.verdict(full, "skipped", "success"))

    def test_the_schedule_is_full_tier(self):
        self.assertEqual(self.verdict(self.SCHEDULE, "success", "success"), [])
        self.assertTrue(self.verdict(self.SCHEDULE, "skipped", "success"))
        self.assertTrue(self.verdict(self.SCHEDULE, "success", "cancelled"))

    def test_inputs_must_agree_with_the_event(self):
        needs = self.needs(self.BRANCH, "success", "skipped")
        self.assertEqual(gate_inputs.verdict(needs, self.ALWAYS, self.MAIN, PASSED)[0],
                         "inputs says boards=false, but this event's scope is boards=true")

    def test_a_boards_only_run_in_a_fork_has_nothing_to_pass(self):
        #  A fork has a repository identity of its own, whatever its name.
        fork = gate_inputs.scope("workflow_dispatch", "refs/heads/main", "1",
                                 {"inputs": {"scope": "boards"}})
        self.assertTrue(self.verdict(fork, "skipped", "skipped", evidence={}))

    def test_the_summary_names_the_scope_and_every_leg(self):
        needs = self.needs(self.BOARDS, "skipped", "success")
        text = gate_inputs.report(needs, [], self.BOARDS, dict(PASSED, esp32="rig-busy"))
        self.assertIn("boards only: no software lanes", text)
        self.assertIn("board-esp32: rig-busy", text)
        self.assertIn("board-rp2040: passed", text)
        text = gate_inputs.report(self.needs(self.BRANCH, "success", "skipped"), [],
                                  self.BRANCH, None)
        self.assertIn("physical boards: not run for this event", text)

    def test_the_command_writes_the_summary_and_judges_the_event(self):
        directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, directory)
        event = directory / "event.json"
        event.write_text('{"inputs": {"scope": "boards"}}')
        summary = directory / "summary.md"
        needs = self.needs(self.BOARDS, "skipped", "success")
        environment = dict(os.environ, NEEDS=json.dumps(needs), GITHUB_EVENT_PATH=str(event),
                           GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF="refs/heads/topic",
                           GITHUB_REPOSITORY="701-dev/Landin",
                           GITHUB_REPOSITORY_ID=self.OURS, GITHUB_STEP_SUMMARY=str(summary))
        evidence = directory / "evidence"
        for port in gate_inputs.BOARD_PORTS:
            leg = evidence / ("board-evidence-" + port) / port
            (leg / "evidence").mkdir(parents=True)
            (leg / "transfer.json").write_text("{}")
            (leg / "evidence/outcome.json").write_text('{"outcome": "passed"}')
        command = [sys.executable, str(ROOT / "scripts/gate_inputs.py"), "verdict",
                   "--evidence", str(evidence), "--always", "documents", "scripts"]
        done = subprocess.run(command, env=environment, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("boards only: no software lanes", summary.read_text())
        self.assertIn("::notice title=%s::[]\n" % gate_inputs.VERDICT_TITLE, done.stdout)
        (evidence / "board-evidence-esp32/esp32/evidence/outcome.json").write_text(
            '{"outcome": "rig-busy"}')
        done = subprocess.run(command, env=environment, capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("board-esp32: rig-busy: physical evidence missing is not a pass",
                      done.stderr)
        #  V6-07: the problems are recorded for the readers that call a
        #  failure timing alone, so a verdict that found more is not one.
        recorded = re.search(r"::notice title=%s::(.*)\n" % gate_inputs.VERDICT_TITLE,
                             done.stdout)
        self.assertEqual(json.loads(recorded.group(1)),
                         ["board-esp32: rig-busy: physical evidence missing is not a pass"])

    def test_the_watch_reads_the_verdict_s_own_words(self):
        """V6-07: gate_watch names the annotation and the timing need as the
        verdict writes them, and calls its timing problem timing alone."""
        sys.path.insert(0, str(ROOT / "scripts"))
        import gate_watch
        self.assertEqual(gate_watch.VERDICT_TITLE, gate_inputs.VERDICT_TITLE)
        self.assertEqual((gate_watch.TIMING_NEED,), gate_inputs.TIMING)
        problems = gate_inputs.verdict(
            {"inputs": {"result": "success", "outputs": {
                "software": "true", "boards": "false", "timing": "true"}},
             "measure-time": {"result": "failure"}, "documents": {"result": "success"}},
            ("inputs", "documents"))
        self.assertTrue(problems)
        self.assertTrue(gate_watch.timing_alone(problems), problems)
        self.assertFalse(gate_watch.timing_alone(problems + ["board-esp32: rig-busy"]))
        self.assertFalse(gate_watch.timing_alone([]))


class Scope(unittest.TestCase):
    def scope(self, event_name, ref="refs/heads/main", repository=gate_inputs.BOARD_REPOSITORY_ID,
              event=None):
        found = gate_inputs.scope(event_name, ref, repository, event or {})
        return found["software"], found["boards"]

    def test_main_pushes_run_lean_unless_complete(self):
        self.assertEqual(self.scope("push"), (True, False))
        complete = gate_inputs.scope("push", "refs/heads/main",
                                     gate_inputs.BOARD_REPOSITORY_ID, {},
                                     head_message="Phase gate\n\nGate: complete\n")
        self.assertEqual((complete["software"], complete["boards"], complete["tier"]),
                         (True, True, "full"))

    def test_branches_tags_and_pull_requests_run_software_only(self):
        self.assertEqual(self.scope("push", "refs/heads/topic"), (True, False))
        self.assertEqual(self.scope("push", "refs/tags/v1"), (True, False))
        self.assertEqual(self.scope("pull_request", "refs/pull/7/merge"), (True, False))

    def test_dispatch_runs_boards_with_or_without_software(self):
        self.assertEqual(self.scope("workflow_dispatch", "refs/heads/topic"), (True, True))
        self.assertEqual(self.scope("workflow_dispatch", "refs/heads/topic",
                                    event={"inputs": {"scope": "full"}}), (True, True))
        self.assertEqual(self.scope("workflow_dispatch", "refs/heads/topic",
                                    event={"inputs": {"scope": "boards"}}), (False, True))

    def test_the_schedule_is_full_tier(self):
        self.assertEqual(self.scope("schedule"), (True, True))

    def test_a_fork_never_reaches_the_boards(self):
        self.assertEqual(self.scope("push", repository="1"), (True, False))
        self.assertEqual(self.scope("workflow_dispatch", repository="1"),
                         (True, False))

    def test_dispatch_and_schedule_never_reuse(self):
        for event_name in ("workflow_dispatch", "schedule"):
            with self.subTest(event_name=event_name):
                self.assertIsNone(gate_inputs.tips_of(event_name, {}, ("a", []))[0])


class Outcomes(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def leg(self, base, port, outcome=None, attempt=None):
        leg = base / port
        leg.mkdir(parents=True)
        (leg / "transfer.json").write_text(
            "{}" if attempt is None else json.dumps({"port": port, "run_attempt": str(attempt)}))
        if outcome is not None:
            (leg / "evidence").mkdir()
            (leg / "evidence/outcome.json").write_text(outcome)

    def test_each_port_is_read_from_its_own_artifact(self):
        self.leg(self.root / "board-evidence-rp2040", "rp2040", '{"outcome": "passed"}')
        self.leg(self.root / "board-evidence-pico2", "pico2", '{"outcome": "needs-setup"}')
        self.leg(self.root / "board-evidence-esp32", "esp32")
        self.leg(self.root / "board-evidence-esp32s3", "esp32s3", "not json")
        found = gate_inputs.outcomes(self.root)
        self.assertEqual(found["rp2040"], "passed")
        self.assertEqual(found["pico2"], "needs-setup")
        self.assertTrue(found["esp32"].startswith("no outcome"))
        self.assertTrue(found["esp32s3"].startswith("no outcome"))
        self.assertTrue(found["stm32h753"].startswith("no evidence"))

    def test_a_single_artifact_downloads_without_its_directory(self):
        self.leg(self.root, "esp32c3", '{"outcome": "passed"}')
        self.assertEqual(gate_inputs.outcomes(self.root)["esp32c3"], "passed")

    def test_two_evidence_directories_for_one_port_are_ambiguous(self):
        self.leg(self.root, "esp32c3", '{"outcome": "passed"}')
        self.leg(self.root / "board-evidence-esp32c3", "esp32c3", '{"outcome": "passed"}')
        self.assertTrue(gate_inputs.outcomes(self.root)["esp32c3"].startswith("ambiguous"))

    def test_a_rerun_leg_is_judged_by_its_latest_attempt(self):
        # A rerun leaves the failed attempt's evidence in the run beside the
        # passing one's; the aggregate once read the stale failure.
        self.leg(self.root / "board-evidence-stm32h753-1", "stm32h753", '{"outcome": "failed"}', 1)
        self.leg(self.root / "board-evidence-stm32h753-2", "stm32h753", '{"outcome": "passed"}', 2)
        self.leg(self.root / "board-evidence-rp2040-1", "rp2040", '{"outcome": "passed"}', 1)
        found = gate_inputs.outcomes(self.root)
        self.assertEqual((found["stm32h753"], found["rp2040"]), ("passed", "passed"))
        self.leg(self.root / "board-evidence-stm32h753-3", "stm32h753", '{"outcome": "cancelled"}', 3)
        self.assertEqual(gate_inputs.outcomes(self.root)["stm32h753"], "cancelled")
        self.leg(self.root / "board-evidence-stm32h753-3b", "stm32h753", '{"outcome": "passed"}', 3)
        self.assertTrue(gate_inputs.outcomes(self.root)["stm32h753"].startswith("ambiguous"))

    def test_each_attempt_of_a_leg_keeps_its_own_artifact(self):
        board = "\n".join(workflow_jobs(GATE.read_text())["board"])
        self.assertIn("name: board-evidence-${{ matrix.port }}-${{ github.run_attempt }}", board)

    def test_an_absent_directory_has_no_evidence_for_any_port(self):
        found = gate_inputs.outcomes(self.root / "absent")
        self.assertEqual(set(found), set(gate_inputs.BOARD_PORTS))
        self.assertTrue(all(label.startswith("no evidence") for label in found.values()))


class Identity(unittest.TestCase):
    """D2774: the board identity is every byte the legs' verdict depends on,
    and an image, the harness, a record or the board jobs' text each breaks
    it, while what only names another commit does not."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.bundles = self.root / "bundles"
        for board, mode in (("rp2040", "boot"), ("rp2040", "ram")):
            directory = self.bundles / board / mode
            directory.mkdir(parents=True)
            (directory / "board.elf").write_bytes(b"image " + mode.encode())
            (directory / "board.elf.ld").write_text("MEMORY {}\n")
            (directory / "build.json").write_text('{"crc": 1}\n')
            (directory / "bundle.json").write_text(json.dumps({
                "board": board, "mode": mode, "files": {"elf": {"sha256": "e"}},
                "compiler_identity": {"sha256": "c1"},
                "source_identity": {"sha256": "s1", "files": {"core/a.ldn": "1"}}}))
        (self.bundles / "summary.json").write_text("[]\n")
        (self.bundles / "provenance.json").write_text('{"commit": "a", "run_id": "1"}')
        (self.bundles / "files.sha256").write_text("x  provenance.json\n")
        self.tree = [(b"100644", b"blob", b"1" * 40, b"environments/boards/gate.py"),
                     (b"100644", b"blob", b"2" * 40, b"environments/boards/rp2040/record.json"),
                     (b"100644", b"blob", b"3" * 40, b"compiler/tests/board/rp2040/app/main.ldn"),
                     (b"100644", b"blob", b"4" * 40, b"core/io/io.ldn"),
                     (b"100644", b"blob", b"5" * 40, b"README.md")]
        self.workflow = GATE.read_text()
        self.base = self.identity()

    def identity(self):
        return gate_inputs.board_identity(self.bundles, self.workflow, self.tree)

    def timing(self, seconds="1.0", compiler="c1"):
        timing = self.bundles / "timing"
        (timing / "images/rp2040").mkdir(parents=True, exist_ok=True)
        (timing / "images/rp2040/sieve.elf").write_bytes(b"timed")
        (timing / "timing.json").write_text(json.dumps({
            "format": "landin-board-timing-1", "boards": {"rp2040": {"images": []}},
            "source_identity": "s1", "compiler": {"sha256": compiler},
            "build_seconds": seconds}))
        (timing / "commands.json").write_text(json.dumps([
            {"name": "compile-rp2040", "argv": ["refine"], "seconds": float(seconds)}]))

    def differ(self):
        return gate_inputs.identity_differences(self.base, self.identity())

    def test_the_parts(self):
        self.assertEqual(set(self.base), {"format", "timing"} | set(gate_inputs.IDENTITY_PARTS))
        self.assertIsNone(self.base["timing"])
        self.assertEqual(self.differ(), [])

    def test_an_image_or_a_link_script_breaks_it(self):
        for name in ("board.elf", "board.elf.ld", "build.json"):
            with self.subTest(name=name):
                path = self.bundles / "rp2040/ram" / name
                saved = path.read_bytes()
                path.write_bytes(saved + b"!")
                self.assertEqual(self.differ(), ["images"])
                path.write_bytes(saved)
        (self.bundles / "rp2040/ram/extra.bin").write_bytes(b"")
        self.assertEqual(self.differ(), ["images"])

    def test_what_a_bundle_says_beyond_the_tree_breaks_it(self):
        path = self.bundles / "rp2040/boot/bundle.json"
        value = json.loads(path.read_text())
        value["files"]["elf"]["sha256"] = "f"
        path.write_text(json.dumps(value))
        self.assertEqual(self.differ(), ["images"])

    def test_the_harness_breaks_it(self):
        self.tree[0] = self.tree[0][:2] + (b"9" * 40,) + self.tree[0][3:]
        self.assertEqual(self.differ(), ["harness"])
        self.tree[0] = (b"100755",) + self.tree[0][1:]
        self.assertEqual(self.differ(), ["harness"])

    def test_a_board_source_is_harness(self):
        self.tree[2] = self.tree[2][:2] + (b"9" * 40,) + self.tree[2][3:]
        self.assertEqual(self.differ(), ["harness"])

    def test_a_record_breaks_it(self):
        self.tree[1] = self.tree[1][:2] + (b"9" * 40,) + self.tree[1][3:]
        self.assertEqual(self.differ(), ["records"])
        self.tree.append((b"100644", b"blob", b"6" * 40,
                          b"environments/boards/rp2040/ram-record.json"))
        self.assertEqual(self.differ(), ["records"])

    def test_the_board_jobs_text_breaks_it(self):
        for job, line in (("board-bundles", "--mode=both --records=strict --output"),
                          ("board", "      max-parallel: 1")):
            with self.subTest(job=job):
                self.workflow = GATE.read_text()
                self.assertEqual(self.workflow.count(line), 1)
                self.workflow = self.workflow.replace(line, line + "0")
                self.assertEqual(self.differ(), ["workflow"])

    def test_what_names_another_commit_does_not(self):
        path = self.bundles / "rp2040/boot/bundle.json"
        value = json.loads(path.read_text())
        value["compiler_identity"]["sha256"] = "c2"
        value["source_identity"] = {"sha256": "s2", "files": {"core/a.ldn": "2"}}
        path.write_text(json.dumps(value, indent=3))
        (self.bundles / "provenance.json").write_text('{"commit": "b", "run_id": "2"}')
        (self.bundles / "files.sha256").write_text("y  provenance.json\n")
        #  The library sources reach a board through its images alone, and
        #  the rest of the tree not at all.
        self.tree[3] = self.tree[3][:2] + (b"9" * 40,) + self.tree[3][3:]
        self.tree[4] = self.tree[4][:2] + (b"9" * 40,) + self.tree[4][3:]
        #  Another job's text, and a comment in the board jobs.
        self.workflow = self.workflow.replace(
            "  board-bundles:\n", "  board-bundles:\n    # a comment\n", 1).replace(
            "    timeout-minutes: 30\n", "    timeout-minutes: 31\n", 1)
        self.assertEqual(self.differ(), [])

    def test_the_timing_images_are_their_own_part(self):
        self.timing()
        self.base = self.identity()
        self.assertIsNotNone(self.base["timing"])
        self.timing(seconds="9.5", compiler="c2")
        self.assertEqual(self.differ(), [])
        (self.bundles / "timing/images/rp2040/sieve.elf").write_bytes(b"other")
        self.assertEqual(self.differ(), ["timing"])

    def test_a_timed_run_takes_only_timed_legs_and_an_untimed_one_any(self):
        untimed = dict(self.base)
        self.timing()
        timed = self.identity()
        self.assertEqual(gate_inputs.identity_differences(timed, untimed),
                         ["timing (it did not time)"])
        self.assertEqual(gate_inputs.identity_differences(untimed, timed), [])
        self.assertEqual(gate_inputs.identity_differences(untimed, {"format": 2}),
                         ["the identity's format"])

    def test_the_board_jobs_are_read_from_the_workflow(self):
        lines = gate_inputs.workflow_jobs_text(GATE.read_text())
        self.assertEqual(lines[0], "  board-bundles:")
        self.assertIn("  board:", lines)
        self.assertNotIn("  gate:", lines)
        self.assertFalse([line for line in lines if line.lstrip().startswith("#")])
        with self.assertRaises(ValueError):
            gate_inputs.workflow_jobs_text("jobs:\n  board:\n    runs-on: x\n")

    def test_the_identity_of_a_real_checkout(self):
        """`identity` reads this checkout's tree and workflow."""
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/gate_inputs.py"), "identity",
             str(self.bundles)], cwd=ROOT, stdout=subprocess.PIPE, text=True,
            check=True, timeout=HANG)
        found = json.loads(result.stdout)
        self.assertEqual(found["images"], self.base["images"])
        self.assertEqual(len(found["harness"]), 64)


class LegsReuse(unittest.TestCase):
    """D2774: a dispatch or main's push takes its legs from a passed run of
    the same board identity, and only from one that ran them."""

    IDENTITY = {"format": 1, "images": "i", "timing": None, "harness": "h",
                "records": "r", "workflow": "w"}

    def setUp(self):
        self.run = {"id": 7, "head_sha": BASE, "event": "workflow_dispatch",
                    "head_branch": "topic", "conclusion": "success",
                    "html_url": "https://example/run/7",
                    "run_started_at": (NOW - timedelta(days=1)).isoformat()}
        self.jobs = [{"name": name, "conclusion": "success", "id": 100 + n}
                     for n, name in enumerate(gate_inputs.board_jobs())]
        self.theirs = dict(self.IDENTITY)
        self.ours = dict(self.IDENTITY)
        self.event_name, self.ref = "workflow_dispatch", "refs/heads/other"
        self.asked = []

    def api(self, path):
        self.asked.append(path)
        if path.startswith("actions/workflows/"):
            return {"workflow_runs": [self.run]}
        if path.startswith("actions/runs/7/jobs"):
            return {"total_count": len(self.jobs), "jobs": self.jobs}
        if path.startswith("check-runs/100/annotations"):
            notes = [{"title": "other", "message": "x"}]
            if self.theirs is not None:
                notes.append({"title": gate_inputs.IDENTITY_TITLE,
                              "message": json.dumps(self.theirs)})
            return notes
        raise AssertionError(path)

    def decide(self):
        return gate_inputs.decide_legs(self.event_name, self.ref, 8, self.ours,
                                       self.api, "gate.yml", NOW)

    def test_a_dispatch_of_the_same_identity_takes_the_legs(self):
        reuse, why, run, url = self.decide()
        self.assertTrue(reuse, why)
        self.assertEqual((run, url), ("7", "https://example/run/7"))
        self.assertIn("taking the legs of https://example/run/7", why)

    def test_mains_push_takes_them_too(self):
        self.event_name, self.ref = "push", "refs/heads/main"
        self.assertTrue(self.decide()[0])

    def test_the_schedule_and_a_branch_push_never_take_them(self):
        for name, ref in (("schedule", "refs/heads/main"), ("push", "refs/heads/topic"),
                          ("pull_request", "refs/pull/1/merge")):
            with self.subTest(event=name):
                self.event_name, self.ref = name, ref
                self.assertFalse(self.decide()[0])

    def test_each_part_that_differs_runs_the_legs_and_is_named(self):
        for part in gate_inputs.IDENTITY_PARTS:
            with self.subTest(part=part):
                self.theirs = dict(self.IDENTITY, **{part: "other"})
                reuse, why, run, _ = self.decide()
                self.assertFalse(reuse)
                self.assertEqual(run, "")
                self.assertIn("run 7: %s differ" % part, why)

    def test_a_timed_run_needs_the_same_timing_images(self):
        self.ours["timing"] = "t"
        self.assertFalse(self.decide()[0])
        self.theirs["timing"] = "u"
        self.assertFalse(self.decide()[0])
        self.theirs["timing"] = "t"
        self.assertTrue(self.decide()[0])

    def test_a_run_that_did_not_run_every_leg_is_no_source(self):
        for index in range(len(self.jobs)):
            with self.subTest(job=self.jobs[index]["name"]):
                saved = list(self.jobs)
                self.jobs[index] = dict(self.jobs[index], conclusion="skipped")
                reuse, why, _, _ = self.decide()
                self.assertFalse(reuse)
                self.assertIn("did not run and pass every board job", why)
                self.jobs = saved

    def test_a_run_without_an_identity_old_failed_or_its_own_is_none(self):
        self.theirs = None
        self.assertIn("recorded no board identity", self.decide()[1])
        self.theirs = dict(self.IDENTITY)
        self.run["run_started_at"] = (NOW - timedelta(days=8)).isoformat()
        self.assertFalse(self.decide()[0])
        self.run["run_started_at"] = (NOW - timedelta(days=1)).isoformat()
        self.run["conclusion"] = "failure"
        self.assertFalse(self.decide()[0])
        self.run["conclusion"] = "success"
        self.assertTrue(gate_inputs.decide_legs(
            self.event_name, self.ref, 8, self.ours, self.api, "gate.yml", NOW)[0])
        self.assertFalse(gate_inputs.decide_legs(
            self.event_name, self.ref, 7, self.ours, self.api, "gate.yml", NOW)[0])

    def test_a_branch_push_run_is_no_source(self):
        self.run.update(event="push", head_branch="topic")
        self.assertFalse(self.decide()[0])


class Unmoved(unittest.TestCase):
    """D2775: the daily schedule leaves out a commit it ran and passed."""

    def setUp(self):
        self.run = {"id": 5, "head_sha": HEAD, "event": "schedule",
                    "head_branch": "main", "conclusion": "success",
                    "html_url": "https://example/run/5",
                    "run_started_at": (NOW - timedelta(days=1)).isoformat()}
        self.jobs = [{"name": name, "conclusion": "success"}
                     for name in gate_inputs.board_jobs() + gate_inputs.TIMING_LEGS
                     + gate_inputs.AGREEMENT]

    def api(self, path):
        if path.startswith("actions/workflows/"):
            self.assertIn("event=schedule", path)
            return {"workflow_runs": [self.run]}
        if path.startswith("actions/runs/5/jobs"):
            return {"total_count": len(self.jobs), "jobs": self.jobs}
        raise AssertionError(path)

    def decide(self, event="schedule", sha=HEAD):
        return gate_inputs.decide_unmoved(event, sha, self.api, "gate.yml", NOW)[0]

    def test_an_unmoved_main_is_left_out(self):
        self.assertTrue(self.decide())

    def test_a_moved_main_runs(self):
        self.assertFalse(self.decide(sha=MAIN))

    def test_only_the_schedule_and_only_a_run_that_ran_its_legs(self):
        self.assertFalse(self.decide(event="workflow_dispatch"))
        self.jobs[1]["conclusion"] = "skipped"
        self.assertFalse(self.decide())

    def test_a_week_old_run_runs_it_again(self):
        self.run["run_started_at"] = (NOW - timedelta(days=8)).isoformat()
        self.assertFalse(self.decide())

    def test_a_run_whose_hosts_did_not_agree_runs_it_again(self):
        self.jobs = [found for found in self.jobs if found["name"] != "determinism / agree"]
        self.assertFalse(self.decide())


class LegsVerdict(unittest.TestCase):
    """The aggregate accepts taken legs on an event that takes them, with
    the taken run's evidence, and names that run."""

    ALWAYS = BoardVerdict.ALWAYS
    MAIN, BOARDS, SCHEDULE = BoardVerdict.MAIN, BoardVerdict.BOARDS, BoardVerdict.SCHEDULE

    def needs(self, scope, taken="true", board="skipped"):
        needs = BoardVerdict.needs(BoardVerdict(), scope, "skipped" if not scope["software"]
                                   else "success", "success")
        needs["board"] = job(board)
        needs["board-bundles"] = job("success", **{
            "legs-reuse": taken, "legs-run": "7", "legs-from": "https://example/run/7"})
        return needs

    def test_a_dispatch_and_mains_push_take_legs(self):
        for scope in (self.BOARDS, self.MAIN):
            with self.subTest(scope=scope["scope"]):
                needs = self.needs(scope)
                self.assertEqual(gate_inputs.verdict(needs, self.ALWAYS, scope, PASSED), [])
                summary = gate_inputs.report(needs, [], scope, PASSED)
                self.assertIn("legs taken from https://example/run/7", summary)
                self.assertIn("board-rp2040: passed", summary)

    def test_taken_legs_still_need_every_port_passed(self):
        evidence = dict(PASSED, esp32="evidence of run 8, not of run 7")
        problems = gate_inputs.verdict(self.needs(self.BOARDS), self.ALWAYS,
                                       self.BOARDS, evidence)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("board-esp32: evidence of run 8", problems[0])

    def test_the_schedule_never_takes_legs(self):
        problems = gate_inputs.verdict(self.needs(self.SCHEDULE), self.ALWAYS,
                                       self.SCHEDULE, PASSED)
        self.assertIn("board-bundles took its legs from another run on an event"
                      " that runs its own", problems)
        self.assertIn("board is skipped, not success: physical evidence missing is not a pass",
                      problems)

    def test_legs_that_ran_beside_a_taken_run_fail(self):
        problems = gate_inputs.verdict(self.needs(self.BOARDS, board="success"),
                                       self.ALWAYS, self.BOARDS, PASSED)
        self.assertTrue(problems)

    def test_skipped_legs_without_the_word_fail(self):
        problems = gate_inputs.verdict(self.needs(self.BOARDS, taken="false"),
                                       self.ALWAYS, self.BOARDS, PASSED)
        self.assertTrue(problems)

    def test_the_evidence_is_held_to_its_run(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root)
        for port, run in (("rp2040", "7"), ("esp32", "8")):
            leg = root / ("board-evidence-%s-1" % port) / port
            (leg / "evidence").mkdir(parents=True)
            (leg / "transfer.json").write_text(json.dumps(
                {"port": port, "run_id": run, "run_attempt": "1"}))
            (leg / "evidence/outcome.json").write_text('{"outcome": "passed"}')
        found = gate_inputs.outcomes(root, "7")
        self.assertEqual(found["rp2040"], "passed")
        self.assertEqual(found["esp32"], "evidence of run 8, not of run 7")
        self.assertEqual(gate_inputs.outcomes(root)["esp32"], "passed")

    def test_the_workflow_wires_the_taken_run(self):
        jobs = workflow_jobs(GATE.read_text())
        bundles = "\n".join(jobs["board-bundles"])
        self.assertIn("legs-run: ${{ steps.legs.outputs.legs-run }}", bundles)
        self.assertIn("gate_inputs.py legs gate.yml", bundles)
        self.assertLess(bundles.index("id: provenance"), bundles.index("id: legs"))
        for permission in ("actions: read", "checks: read"):
            self.assertIn("      " + permission, bundles)
        self.assertIn(LEGS_IF, gate_inputs_job_if(jobs["board"]))
        aggregate = "\n".join(jobs["gate"])
        taken = aggregate.split("- name: The evidence of the run whose legs", 1)[1].split(
            "- name:", 1)[0]
        self.assertIn("run-id: ${{ needs.board-bundles.outputs.legs-run }}", taken)
        self.assertIn('--evidence-run "${LEGS_RUN:-$GITHUB_RUN_ID}"', aggregate)


def gate_inputs_job_if(body):
    return job_field(body, "if") or ""


class Bundles(unittest.TestCase):
    """The provenance and file list the rig checks before a board runs."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        git(self.checkout, "init", "-q")
        (self.checkout / "a").write_text("a\n")
        git(self.checkout, "add", "a")
        git(self.checkout, "commit", "-q", "-m", "a")
        self.commit = git(self.checkout, "rev-parse", "HEAD")
        self.refine = self.root / "refine"
        self.refine.write_bytes(b"compiler")
        self.compiler = gate_inputs.sha256_file(self.refine)
        self.bundles = self.root / "bundles"
        rows = []
        for board, mode in (("rp2040", "boot"), ("rp2040", "ram"), ("esp32", "boot")):
            directory = self.bundles / board / mode
            directory.mkdir(parents=True)
            (directory / "board.elf").write_bytes(board.encode() + mode.encode())
            self.manifest(board, mode, "source", self.compiler)
            rows.append({"board": board, "mode": mode, "status": "matches",
                         "differences": [], "bundle": str(directory)})
        self.summary(rows)
        self.environ = {"GITHUB_SHA": self.commit, "GITHUB_RUN_ID": "41",
                        "GITHUB_RUN_ATTEMPT": "1", "GITHUB_EVENT_NAME": "push",
                        "GITHUB_REF": "refs/heads/main", "GITHUB_REPOSITORY": "701-dev/Landin"}

    def manifest(self, board, mode, source, compiler):
        (self.bundles / board / mode / "bundle.json").write_text(json.dumps({
            "source_identity": {"sha256": source, "files": {}},
            "compiler_identity": {"name": "refine", "sha256": compiler}}))

    def summary(self, rows):
        (self.bundles / "summary.json").write_text(json.dumps(rows))

    def provenance(self, environ=None):
        return gate_inputs.bundle_provenance(self.bundles, self.refine,
                                             environ or self.environ, self.checkout)

    def test_the_list_covers_every_file_and_checks_with_coreutils(self):
        digest = self.provenance()
        listing = (self.bundles / "files.sha256").read_bytes()
        self.assertEqual(digest, hashlib.sha256(listing).hexdigest())
        names = [line.split("  ", 1)[1] for line in listing.decode().splitlines()]
        self.assertEqual(names, sorted(names))
        self.assertIn("provenance.json", names)
        self.assertIn("rp2040/ram/board.elf", names)
        self.assertIn("summary.json", names)
        if shutil.which("sha256sum"):
            subprocess.run(["sha256sum", "--check", "--strict", "--quiet", "files.sha256"],
                           cwd=self.bundles, check=True)
        provenance = json.loads((self.bundles / "provenance.json").read_text())
        self.assertEqual((provenance["commit"], provenance["run_id"], provenance["source_identity"],
                          provenance["compiler"]["sha256"]),
                         (self.commit, "41", "source", self.compiler))
        self.assertEqual(provenance["tree"], git(self.checkout, "rev-parse", "HEAD^{tree}"))
        self.assertEqual(len(provenance["bundles"]), 3)

    def test_a_record_mismatch_is_refused(self):
        rows = json.loads((self.bundles / "summary.json").read_text())
        rows[1]["status"] = "mismatch"
        self.summary(rows)
        with self.assertRaisesRegex(ValueError, "rp2040 ram is mismatch"):
            self.provenance()

    def test_another_compiler_or_a_second_source_is_refused(self):
        self.manifest("esp32", "boot", "source", "0" * 64)
        with self.assertRaisesRegex(ValueError, "another compiler"):
            self.provenance()
        self.manifest("esp32", "boot", "other", self.compiler)
        with self.assertRaisesRegex(ValueError, "one source identity"):
            self.provenance()

    def test_a_checkout_that_is_not_the_runs_commit_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not this run's commit"):
            self.provenance(dict(self.environ, GITHUB_SHA="0" * 40))

    def test_no_bundle_is_refused(self):
        self.summary([])
        with self.assertRaisesRegex(ValueError, "one source identity"):
            self.provenance()

    def timing(self, source="source", compiler=None):
        timing = self.bundles / "timing"
        timing.mkdir(exist_ok=True)
        (timing / "timing.json").write_text(json.dumps({
            "format": "landin-board-timing-1", "source_identity": source,
            "compiler": {"name": "refine", "sha256": compiler or self.compiler},
            "boards": {"esp32": {"images": [{"elf": "images/esp32/a.elf"}, {}]}}}))
        return timing

    def test_a_timing_bundle_is_listed_and_bound_to_the_same_compiler_and_source(self):
        timing = self.timing()
        self.provenance()
        provenance = json.loads((self.bundles / "provenance.json").read_text())
        self.assertEqual(provenance["timing"], {
            "sha256": gate_inputs.sha256_file(timing / "timing.json"), "images": 2})
        self.assertIn("timing/timing.json", (self.bundles / "files.sha256").read_text())
        for source, compiler in (("other", None), ("source", "0" * 64)):
            self.timing(source, compiler)
            with self.assertRaisesRegex(ValueError, "another compiler or source"):
                self.provenance()

    def test_without_a_timing_bundle_the_provenance_names_none(self):
        self.provenance()
        self.assertNotIn("timing", json.loads((self.bundles / "provenance.json").read_text()))


#  Every tracked file that names one of the four documents or reads
#  Markdown by pattern, and why no lane gate_inputs lets skip runs it.  A
#  name is what this can see; a lane that walked the whole checkout would
#  read them without naming them, which is why the lanes were also run
#  with the four emptied and gave the same verdicts and bytes.
READERS = {
    "scripts/manager.py": "roadmap manager state tool; no gate lane runs it",
    "scripts/projectlib.py": "process config/roadmap reader; no gate lane runs it",
    "check.py": "the documents job",
    "scripts/tests/": "the scripts job",
    "docs/site/": "pages.yml and scripts/site.sh",
    "assets/fonts.py": "the licensed fonts' own README, which --fetch takes "
                       "from object storage beside the faces in pages.yml",
    "scripts/context_pack.py": "a developer tool; its test is in scripts/tests",
    "scripts/activations.py": "a developer tool for closing an item; its test is in scripts/tests",
    "scripts/roadmap_register.py": "the register's one-time move into files, run by hand; its test is in scripts/tests",
    "scripts/register_next.py": "allocates register identities, run by hand when a row is filed; its test is in scripts/tests",
    "scripts/item.py": "runs a roadmap item's steps by hand, reading ROADMAP.md and the pointers; its test is in scripts/tests",
    "scripts/gate_inputs.py": "the inputs job",
    ".github/gate-lanes.json": "the lanes' path globs, read by item.py's routing, the "
                               "local selection and the inputs job's keep step, which "
                               "names README.md as a path whose change reaches lanes",
    #  The gate's flake job builds it, skipped with the other lanes under
    #  reuse; README.md's status line gives the package only its version
    #  string, which falls back to 0 rather than failing.
    "flake.nix": "nix develop, nix build and the gate's flake job",
    ".github/workflows/gate.yml": "a comment describing this policy",
    ".github/workflows/links.yml": "its own workflow",
    ".github/workflows/freebsd-arm64-host.yml": "its own workflow, outside the gate; the names are the paths it ignores and a comment",
    ".github/workflows/pages.yml": "its own publishing workflow",
    "scripts/links_inputs.py": "links.yml scope selection; controls always run",
    ".github/workflows/release.yml": "a v* tag",
    ".github/DISCUSSION_TEMPLATE/": "GitHub's discussion forms, and the documents job's target check",
    "lychee.toml": "links.yml",
    "highlight/pyproject.toml": "a comment naming ROADMAP.md",
    "highlight/textmate/package.json": "the extension's own README",
    "environments/cortex-m/validation.json": "names its own README",
    "environments/cortex-m/abi-validation.json": "names its own README",
    "environments/cortex-m/memory-validation.json": "names its own README",
    "environments/cortex-m/packed-validation.json": "names its own README",
    #  The release leg names its archive from README.md's status line, as
    #  the release workflow names every archive; the name is no verdict.
    "compiler/tests/freebsd/host.py": "the freebsd-host release leg's archive name",
}
MENTION = re.compile(r"(?<![\w./-])(?:README|ROADMAP|handoff|AGENTS)\.md"
                     r"|\*\*?\.md\b|(?<![\w./-])roadmap/")


def mentioned_by(name, text):
    """NAME, or, for the generated citations.txt, the constructs and
    decisions whose copied text names a document: the passage to reword
    is theirs, in tour.md or spec.md, not the generated line."""
    if name != "citations.txt":
        return name
    entries = []
    for line in text.splitlines():
        fields = line.split("\t")
        if len(fields) > 2 and MENTION.search(line):
            number = ("D" + fields[1] if fields[0] == "D"
                      else "[%04d]" % int(fields[1]))
            entries.append("%s (%s)" % (number, fields[2]))
    return ("citations.txt, which check.py --generate copies from %s;"
            " reword that text in tour.md or spec.md" % "; ".join(entries))


class Readers(unittest.TestCase):
    def test_a_generated_citation_names_its_decision(self):
        text = ("landin-citations 1\nsource x\n"
                "C\t10\tLine comments\ttour.md\tpage\tplain\n"
                "D\t7\tA rule\tDecisions: x\tpage\tChosen: as ROADMAP.md says\n")
        said = mentioned_by("citations.txt", text)
        self.assertIn("D7 (A rule)", said)
        self.assertNotIn("Line comments", said)
        self.assertEqual(mentioned_by("scripts/x.py", text), "scripts/x.py")

    def test_no_lane_reads_the_four_documents(self):
        tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                                 stdout=subprocess.PIPE, text=True).stdout
        unexplained = []
        for name in tracked.split("\0"):
            path = ROOT / name
            if not name or name.endswith(".md") or not path.is_file():
                continue
            if any(name == known or (known.endswith("/") and name.startswith(known))
                   for known in READERS):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if MENTION.search(text):
                unexplained.append(mentioned_by(name, text))
        self.assertEqual(unexplained, [],
                         "these name one of %s bare, so a lane gate_inputs.py "
                         "may skip could read it.  A file that only names "
                         "another README, its own directory's say, names it by "
                         "its path (environments/x/README.md), which this does "
                         "not match; one that names a top-level document without "
                         "reading it gets an entry in READERS saying why; and one "
                         "a lane really reads takes the document out of "
                         "CONTENT_FREE" % ", ".join(gate_inputs.CONTENT_FREE
                                                    + gate_inputs.CONTENT_FREE_TREES))


#  Every tracked file that names one of the guides DOCUMENTS lists, the site's
#  renderer or the cycles baselines, and why no lane that gate_inputs.py may
#  skip reads it through that name (D1648, D1650).  A scripts/tests module
#  counts only when a lane runs it, as test_cli_native runs in
#  compiler-checks and release: the scripts job runs the rest every time.
COMMENT = "a comment or message that names it, which reads nothing"
DOCUMENT_READERS = {
    "scripts/projectlib.py": "process config/roadmap reader; no gate lane runs it",
    "check.py": "the documents job",
    ".github/workflows/pages.yml": "the site's own publishing workflow",
    ".github/workflows/freebsd-arm64-host.yml": "its own workflow, outside the gate, which ignores the site's paths",
    "compiler/tests/hosts.json": "the documents job's check_host_matrix and the site's build; its text names the reader",
    ".github/workflows/gate.yml": COMMENT,
    ".github/workflows/determinism.yml": COMMENT,
    ".github/workflows/release.yml": COMMENT,
    ".github/workflows/gate-rerun.yml": COMMENT,
    ".github/gate-lanes.json": "the lanes' path globs, read by item.py's routing and the local selection, which decide no job",
    "scripts/gate_history.py": COMMENT,
    ".github/actions/nix-tools/action.yml": COMMENT,
    ".gitignore": "the rendered site's output directory",
    "lychee.toml": "links.yml, which always runs",
    "citations.txt": "decisions' text that names a guide, copied from spec.md",
    "flake.nix": "comments; the flake copies the tree and builds only the compiler",
    "assets/landin_icon.py": COMMENT,
    "highlight/": "comments on the renderer that imports the highlighter",
    "highlight/zed/src/landin.rs": "a message pointing a user at docs/server.md",
    "compiler/ada/src/": COMMENT,
    "compiler/ada/tests/src/landin-tests-backend_suite.adb": COMMENT,
    "compiler/ada/tests/src/landin-tests-commands_suite.adb": COMMENT,
    "compiler/tests/fixtures/runtime/measure-fibre-switches/": COMMENT,
    "compiler/tests/fixtures/runtime/measure-thread-switches/": COMMENT,
    "compiler/tests/freebsd/check.py": COMMENT,
    "compiler/tests/measure/": "comments and data notes naming the contract",
    "compiler/tests/wasm.py": "the docstring points to the measurement guide",
    "compiler/tests/wasi.py": "the docstring points to the measurement guide",
    "environments/boards/ram-run/main.rs": COMMENT,
    "environments/boards/timing.py": "the cycles baselines' one reader, in the"
                                     " aggregate of a timing event, from the"
                                     " base commit; its docstring names the guide",
    "scripts/agent_env.sh": COMMENT,
    "scripts/agent_hook.py": "the agent session hook, run by a harness and"
                             " never by a lane; its test is in scripts/tests",
    "scripts/session_hook.py": "the reopen, background and checkout hooks, run by a"
                               " harness and never by a lane; its docstring"
                               " names the guide that gives their commands",
    "scripts/nix_tools.py": COMMENT,
    "scripts/measurebox.py": "the docstring points to the measurement guide",
    "scripts/benchmarks.py": "measures the Benchmarks Game ports by hand; no"
                             " lane runs it, and it names its method's guide",
    "scripts/library_costs.py": "times the library against its references by"
                                " hand; no lane runs it, and it names its"
                                " method's guide",
    "scripts/firmware_c.py": "compares Landin and C firmware images by hand;"
                             " no lane runs it, and it names its method's guide",
    "scripts/build.sh": COMMENT,
    "scripts/dev-build.sh": COMMENT,
    "scripts/env.sh": COMMENT,
    "scripts/linux-loop.sh": COMMENT,
    "scripts/gate_inputs.py": "the inputs job, which names them to leave them out",
    "scripts/gate_watch.py": COMMENT,
    "scripts/item.py": "runs an item's steps by hand; its test is in scripts/tests",
    "scripts/measure.py": COMMENT,
    "scripts/measure_count.py": COMMENT,
    "scripts/site.sh": "renders the site by hand, as pages.yml does",
}


def lane_modules(workflow):
    """The scripts/tests modules a gate lane runs, by name."""
    named = set(re.findall(r"scripts\.tests\.(\w+)", workflow))
    for group in re.findall(r"script_tests\.py((?: test_\w+)+)", workflow):
        named.update(group.split())
    return named


class DocumentReaders(unittest.TestCase):
    def test_no_lane_reads_the_unread_guides_the_site_or_the_cycles(self):
        names = "|".join(re.escape(path.split("/", 1)[1])
                         for path in gate_inputs.DOCUMENTS)
        mention = re.compile(r"(?<![\w-])(?:%s)\b|(?<![\w./-])docs/site\b"
                             r"|\w\.cycles\.json" % names)
        workflow = (ROOT / ".github/workflows/gate.yml").read_text()
        lanes = lane_modules(workflow)
        self.assertIn("test_cli_native", lanes)
        tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                                 stdout=subprocess.PIPE, text=True).stdout
        unexplained = []
        for name in tracked.split("\0"):
            path = ROOT / name
            if not name or name.endswith(".md") or not path.is_file() \
                    or name.startswith(gate_inputs.CONTENT_FREE_TREES):
                continue
            if name.startswith("scripts/tests/") and \
                    Path(name).stem not in lanes:
                continue
            if any(name == known or (known.endswith("/") and name.startswith(known))
                   for known in DOCUMENT_READERS):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if mention.search(text):
                unexplained.append(name)
        self.assertEqual(unexplained, [],
                         "these name a guide, the site or the cycles baselines"
                         " that gate_inputs.py leaves out of the key, so a lane"
                         " it may skip could read one: give each an entry in"
                         " DOCUMENT_READERS saying why it does not, or take"
                         " what it reads out of the set")

    def test_the_guides_a_lane_reads_are_not_in_the_set(self):
        for name in ("docs/commands.md", "docs/library.md"):
            self.assertIn(name, (ROOT / "scripts/tests/test_cli_native.py")
                          .read_text())
            self.assertNotIn(name, gate_inputs.CONTENT_FREE)
        for name in ("docs/format.md", "docs/from-c.md"):
            self.assertNotIn(name, gate_inputs.CONTENT_FREE)


#  Every tracked file a lane may run that opens spec.md, and what it reads
#  there (D5980): the key counts the register's prose by its runs alone,
#  so a reader of that prose would be skipped by a reused pass.
SPEC_OPENERS = {
    "process.toml": "lists spec.md under review.always; never opens it",
    "bindings/test.py": "the keyword production, in the grammar before the register",
    "compiler/ada/tests/src/landin-tests-targets_suite.adb":
        "D255's table, a decision gate_inputs.py holds",
    ".github/gate-lanes.json": "the lanes' path globs, which read no file",
    ".github/workflows/gate.yml": "hashes spec.md only for documents' grammar corpus cache key",
    ".github/workflows/pages.yml": "the site's own publishing workflow",
    "scripts/activations.py": "the closing checklist's activations, run by no lane",
    "scripts/agent_hook.py": "the agent session hook, run by a harness and never by a lane",
    "scripts/gate_inputs.py": "the key itself",
    "scripts/register_next.py": "decision numbers, for an item's reservation; run by no lane",
}
#  A decision a lane-run file names by number that no lane reads the
#  register's words of.
NOT_READ = {
    ("compiler/ada/src/stages/landin-stages-checking.adb", 949):
        "a refusal's text that cites it",
    ("compiler/ada/src/stages/landin-stages-checking.adb", 3235):
        "a refusal's text that cites it",
    ("compiler/ada/tests/src/landin-tests-driver_suite.adb", 7):
        "asked of a fake citations file the test writes",
    ("compiler/ada/tests/src/landin-tests-driver_suite.adb", 8):
        "asked of a fake citations file the test writes",
    ("scripts/outside_user.py", 364): "its docstring cites it",
}
SPEC_OPENS = re.compile(r"""["'/](?:\.\./)*spec\.md["']""")
BY_HEADING = re.compile(r"### D(\d+)")
ASKED = re.compile(r"""["'][Dd](\d+)["']""")


def lane_files():
    """(name, text) of every tracked file a gate lane may run or read
    that is not Markdown, check.py, or one of the two documents."""
    lanes = lane_modules((ROOT / ".github/workflows/gate.yml").read_text())
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                             stdout=subprocess.PIPE, text=True).stdout
    for name in tracked.split("\0"):
        path = ROOT / name
        if not name or name.endswith(".md") or not path.is_file() \
                or name in ("check.py", gate_inputs.CITATIONS) \
                or name.startswith(gate_inputs.CONTENT_FREE_TREES):
            continue
        if name.startswith("scripts/tests/") and Path(name).stem not in lanes:
            continue
        try:
            yield name, path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue


class DecisionReaders(unittest.TestCase):
    def test_every_opener_of_the_specification_is_named(self):
        unexplained = sorted({
            name for name, text in lane_files() for line in text.splitlines()
            if SPEC_OPENS.search(line)
            and not line.strip().startswith(("--", "#", "//", "*"))
            and name not in SPEC_OPENERS})
        self.assertEqual(unexplained, [],
                         "these name spec.md as a file a lane may read; the"
                         " gate's key counts its decision register's prose"
                         " by runs alone (D5980), so give each an entry in"
                         " SPEC_OPENERS saying what it reads, and hold in"
                         " gate_inputs.HELD a decision whose words it reads")

    def test_a_decision_a_lane_reads_by_number_is_held(self):
        decisions = {int(number) for number in re.findall(
            r"(?m)^### D(\d+) ", (ROOT / "spec.md").read_text(encoding="utf-8"))}
        unheld = []
        for name, text in lane_files():
            numbers = set(BY_HEADING.findall(text))
            if "explain" in text:
                numbers |= set(ASKED.findall(text))
            for number in sorted(int(each) for each in numbers):
                if number in decisions and number not in gate_inputs.HELD \
                        and (name, number) not in NOT_READ:
                    unheld.append("%s: D%d" % (name, number))
        self.assertEqual(unheld, [],
                         "a lane may read these decisions' words by number,"
                         " from spec.md or through `refine explain`, and the"
                         " gate's key leaves those words out (D5980): add the"
                         " number to gate_inputs.HELD, or to NOT_READ saying"
                         " why its words are not read")

    def test_the_held_decisions_are_in_the_register(self):
        text = (ROOT / "spec.md").read_text(encoding="utf-8")
        for number in gate_inputs.HELD:
            dec = ROOT / "docs" / "decisions" / ("D%d.md" % number)
            if dec.exists():
                self.assertTrue(
                    dec.read_text(encoding="utf-8").startswith("# D%d " % number))
            else:
                self.assertIn("\n### D%d " % number, text)
        self.assertIsNotNone(gate_inputs.register_free(text))
        self.assertIsNotNone(gate_inputs.citations_free(
            (ROOT / gate_inputs.CITATIONS).read_text(encoding="utf-8")))


# ------------------------------------------- jobs kept across a fix push

def keep_table():
    """A lane table in the gate's shape: a debug build, the test program
    over everything, a Cortex-M job over the corpus but Xtensa's tests, an
    Xtensa job over its own, and a size job that measures."""
    return {"sets": {"build": ["compiler/ada/**"],
                     "corpus": ["compiler/tests/**", "!compiler/tests/xtensa/**"]},
            "lanes": {
                "documents": {"jobs": ["documents"], "job": "documents",
                              "inputs": ["**"], "always": True},
                "linux-debug-build": {"jobs": ["linux-debug-build"],
                                      "job": "linux-debug-build", "inputs": ["@build"]},
                "compiler": {"jobs": ["compiler-1", "compiler-2"], "job": "compiler",
                             "needs": ["linux-debug-build"],
                             "inputs": ["@build", "compiler/tests/**"]},
                "cortex-m-corpus": {"jobs": ["cortex-m-corpus"], "job": "cortex-m",
                                    "needs": ["linux-debug-build"],
                                    "inputs": ["@build", "@corpus"]},
                "xtensa-esp32": {"jobs": ["xtensa-esp32-1"], "job": "xtensa",
                                 "needs": ["linux-debug-build"],
                                 "inputs": ["@build", "compiler/tests/xtensa/**"]},
                "measure-size": {"jobs": ["measure-size"], "job": "measure-size",
                                 "inputs": ["compiler/tests/measure/**"]}}}


def keep_run(number, sha, **results):
    """(run, listing): RESULTS by job name, every other job skipped."""
    names = ["documents", "linux-debug-build", "compiler-1", "compiler-2",
             "cortex-m-corpus", "xtensa-esp32-1", "measure-size"]
    jobs = [{"name": name, "conclusion": results.get(name.replace("-", "_"), "success"),
             "started_at": "2026-12-04T10:00:00Z", "completed_at": "2026-12-04T10:10:00Z"}
            for name in names]
    return ({"id": number, "head_sha": sha, "html_url": "run/%d" % number},
            {"total_count": len(jobs), "jobs": jobs})


class Keep(unittest.TestCase):
    """D4318's controls: a fix push keeps a job whose lanes its diff does
    not reach, runs one it reaches, keeps nothing from a run that kept or
    failed it, and main keeps nothing."""

    def setUp(self):
        self.units = gate_inputs.units(keep_table())

    def plan(self, candidates, changed, moves=None):
        return gate_inputs.plan_keep(self.units, candidates, lambda sha: changed,
                                     lambda run, listing: (moves or {}).get(run["id"], {}))

    def test_a_job_the_diff_does_not_reach_is_kept(self):
        kept, why = self.plan([keep_run(1, "a")], ["compiler/tests/xtensa/x.ldn"])
        self.assertEqual(sorted(kept), ["cortex-m", "measure-size"])
        self.assertIn("changed since run 1", why["xtensa"])
        self.assertIn("changed since run 1", why["compiler"])
        #  Xtensa runs, so the build it needs runs with it.
        self.assertIn("linux-debug-build", why)
        self.assertEqual(why["documents"], "never kept")

    def test_a_path_git_would_quote_reaches_its_lane(self):
        """V6-14: keep reads the changed paths NUL-separated, so a path
        core.quotePath escapes is the tree's own and reaches its lane."""
        with tempfile.TemporaryDirectory() as directory:
            def run(*arguments):
                subprocess.run(["git", *arguments], cwd=directory, check=True,
                               env=environment(), capture_output=True)
            run("init", "-q")
            run("config", "core.quotePath", "true")
            run("commit", "-q", "--allow-empty", "-m", "base")
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=directory, check=True,
                                  capture_output=True, text=True).stdout.strip()
            Path(directory, "compiler/tests/xtensa").mkdir(parents=True)
            Path(directory, "compiler/tests/xtensa/ä b.ldn").write_text("x\n")
            run("add", "-A")
            run("commit", "-q", "-m", "a quoted path")
            changed = gate_inputs.changed_paths(base, cwd=directory)
        self.assertEqual(changed, ["compiler/tests/xtensa/ä b.ldn"])
        kept, why = self.plan([keep_run(1, "a")], changed)
        self.assertIn("xtensa", why)
        self.assertNotIn("xtensa", kept)

    def test_a_job_the_diff_reaches_runs(self):
        kept, why = self.plan([keep_run(1, "a")], ["compiler/ada/src/x.adb"])
        self.assertEqual(sorted(kept), ["measure-size"])
        self.assertIn("compiler/ada/src/x.adb changed", why["cortex-m"])

    def test_a_needed_job_that_runs_runs_every_job_needing_it(self):
        kept, why = self.plan([keep_run(1, "a", linux_debug_build="failure")],
                              ["roadmap/x.md"])
        self.assertEqual(sorted(kept), ["measure-size"])
        self.assertEqual(why["cortex-m"], "runs with a job it needs or that needs it")

    def test_a_job_failed_in_the_newest_run_that_ran_it_runs(self):
        kept, why = self.plan([keep_run(2, "b", cortex_m_corpus="failure"), keep_run(1, "a")],
                              [])
        self.assertNotIn("cortex-m", kept)
        self.assertIn("did not pass in run 2", why["cortex-m"])

    def test_nothing_is_kept_from_a_run_that_kept_it(self):
        skipped = keep_run(2, "b", cortex_m_corpus="skipped")
        kept, why = self.plan([skipped], [])
        self.assertNotIn("cortex-m", kept)
        self.assertEqual(why["cortex-m"], "no earlier run of the branch ran it")
        #  An older run that ran it is where it is taken from, its diff
        #  measured from that run's commit.
        kept, _ = self.plan([skipped, keep_run(1, "a")], [])
        self.assertEqual(kept["cortex-m"]["id"], 1)

    def test_a_measuring_job_is_not_kept_from_a_run_that_reported_moves(self):
        kept, why = self.plan([keep_run(1, "a")], [], moves={1: {"size": {"x": 1}}})
        self.assertNotIn("measure-size", kept)
        self.assertIn("reported figures", why["measure-size"])
        #  The Cortex-M job counts instructions, so it measures too.
        self.assertIn("reported figures", why["cortex-m"])
        self.assertIn("compiler", kept)

    def test_main_a_dispatch_and_a_complete_gate_keep_nothing(self):
        branch = {"ref": "refs/heads/batch-20"}
        self.assertIsNone(gate_inputs.keeping_event("push", branch, "fix\n"))
        self.assertIn("main", gate_inputs.keeping_event(
            "push", {"ref": "refs/heads/main"}, "fix\n"))
        self.assertTrue(gate_inputs.keeping_event("workflow_dispatch", branch, ""))
        self.assertTrue(gate_inputs.keeping_event("pull_request", branch, ""))
        self.assertTrue(gate_inputs.keeping_event("push", {"ref": "refs/tags/v1"}, ""))
        self.assertTrue(gate_inputs.keeping_event(
            "push", branch, "R22: the phase gate\n\nGate: complete\n"))

    def test_candidates_are_the_branchs_ancestors_under_a_week(self):
        old = (NOW - timedelta(days=8)).isoformat()
        runs = {"workflow_runs": [
            {"id": 9, "status": "completed", "head_branch": "b", "head_sha": "own",
             "event": "push", "run_started_at": NOW.isoformat()},
            {"id": 8, "status": "in_progress", "head_branch": "b", "head_sha": "p",
             "event": "push", "run_started_at": NOW.isoformat()},
            {"id": 7, "status": "completed", "head_branch": "b", "head_sha": "rebased",
             "event": "push", "run_started_at": NOW.isoformat()},
            {"id": 6, "status": "completed", "head_branch": "b", "head_sha": "a",
             "event": "push", "run_started_at": NOW.isoformat()},
            {"id": 5, "status": "completed", "head_branch": "b", "head_sha": "o",
             "event": "push", "run_started_at": old}]}

        def api(path):
            if path.startswith("actions/workflows/"):
                self.assertIn("branch=b&", path)
                return runs
            return {"total_count": 0, "jobs": []}

        found = gate_inputs.branch_candidates(api, "gate.yml", "b", 9,
                                              lambda sha: sha != "rebased", NOW)
        self.assertEqual([run["id"] for run, _ in found], [6, 5][:1])

    def test_the_corpus_leaves_out_what_it_excepts(self):
        history = gate_inputs.gate_history()
        corpus = history.expand(["@corpus"], keep_table()["sets"])
        self.assertTrue(history.reaches(["compiler/tests/fixtures/a"], corpus))
        self.assertFalse(history.reaches(["compiler/tests/xtensa/a"], corpus))
        both = history.expand(["@corpus", "compiler/tests/xtensa/**"], keep_table()["sets"])
        self.assertTrue(history.reaches(["compiler/tests/xtensa/a"], both))


class KeptVerdict(unittest.TestCase):
    ALWAYS = ("inputs", "documents", "scripts")

    def needs(self, kept, cortex="skipped", **outputs):
        return {"inputs": job("success", reuse="false",
                              **{"kept-from": json.dumps(kept)}, **outputs),
                "documents": job("success"), "scripts": job("success"),
                "compiler": job("success"), "cortex-m": job(cortex)}

    def test_a_kept_job_skipped_passes(self):
        self.assertEqual(gate_inputs.verdict(self.needs({"cortex-m": 1}), self.ALWAYS), [])
        self.assertIn("kept from run 1", gate_inputs.report(
            self.needs({"cortex-m": 1}), [], {"software": True, "boards": False}, None))

    def test_a_kept_job_that_ran_fails(self):
        self.assertTrue(gate_inputs.verdict(self.needs({"cortex-m": 1}, "success"),
                                            self.ALWAYS))

    def test_a_job_skipped_but_not_kept_fails(self):
        self.assertTrue(gate_inputs.verdict(self.needs({}), self.ALWAYS))

    def test_a_kept_job_its_run_does_not_confirm_fails(self):
        self.assertTrue(gate_inputs.verdict(self.needs({"cortex-m": 1}), self.ALWAYS,
                                            kept_problems=["cortex-m did not pass"]))

    def test_keeping_on_a_board_event_fails(self):
        needs = self.needs({"cortex-m": 1}, boards="true")
        self.assertTrue(any("keeps nothing" in problem for problem in gate_inputs.verdict(
            needs, self.ALWAYS, {"software": True, "boards": True, "timing": False})))

    def test_confirm_reads_the_run_again(self):
        units = gate_inputs.units(keep_table())
        passed = keep_run(1, "a")[1]
        failed = keep_run(2, "b", cortex_m_corpus="failure")[1]
        listings = {1: passed, 2: failed}

        def api(path):
            number = int(re.search(r"runs/(\d+)/", path)[1])
            return listings[number] if "page=1&" in path or path.endswith("page=1") \
                else {"total_count": listings[number]["total_count"], "jobs": []}

        self.assertEqual(gate_inputs.confirm_kept({"cortex-m": 1}, units, api), [])
        self.assertTrue(gate_inputs.confirm_kept({"cortex-m": 2}, units, api))
        self.assertTrue(gate_inputs.confirm_kept({"documents": 1}, units, api))


class KeptReuse(unittest.TestCase):
    """A pass with kept jobs (D4318) is a full pass for reuse: each kept
    job is read from the run it was kept from, which must be an earlier
    push of the branch, an ancestor, under a week before, where it passed."""

    api = Decide.api
    SOURCE = "s" * 40

    def setUp(self):
        Decide.setUp(self)
        self.run.update(head_branch="topic", id=1)
        self.event_name = "push"
        self.event = {"ref": "refs/heads/topic", "after": HEAD}
        self.checked_out = (HEAD, [BASE])
        self.histories = {HEAD: [EXPLANATORY]}
        self.statuses = {HEAD: "ahead"}
        self.jobs = [{"name": "inputs", "id": 50, "conclusion": "success"},
                     {"name": "compiler", "conclusion": "skipped"},
                     {"name": "darwin-host (debug)", "conclusion": "success"},
                     {"name": "darwin-host (release)", "conclusion": "success"}]
        self.note({"compiler": 2})
        self.source = {"id": 2, "event": "push", "head_branch": "topic",
                       "head_sha": self.SOURCE, "conclusion": "failure",
                       "run_started_at": (NOW - timedelta(days=2)).isoformat()}
        self.others[2] = (self.source, [{"name": "compiler", "conclusion": "success"},
                                        {"name": "darwin-host (debug)",
                                         "conclusion": "failure"}])
        self.ancestry = {(self.SOURCE, BASE): "ahead"}
        directory = tempfile.mkdtemp(prefix="kept-reuse-")
        self.addCleanup(shutil.rmtree, directory)
        lanes = Path(directory) / "gate-lanes.json"
        lanes.write_text(json.dumps({"lanes": {
            "compiler": {"jobs": ["compiler"], "job": "compiler", "inputs": []},
            "darwin-host": {"jobs": ["darwin-host (debug)", "darwin-host (release)"],
                            "job": "darwin-host", "inputs": []}}}))
        patcher = mock.patch.object(gate_inputs, "LANES", lanes)
        patcher.start()
        self.addCleanup(patcher.stop)

    def note(self, jobs):
        self.annotations[50] = [{"title": "reused pass", "message": "{}"},
                                {"title": gate_inputs.KEPT_TITLE,
                                 "message": json.dumps({"jobs": jobs, "minutes": 9})}]

    def decide(self):
        return gate_inputs.decide(self.event_name, self.event, self.api,
                                  self.keys.get, self.checked_out, "gate.yml",
                                  LANES, NOW)

    def test_a_pass_with_a_kept_job_is_reused(self):
        reuse, why = self.decide()
        self.assertTrue(reuse, why)
        #  Its source's other job failed there, which is why the fix push
        #  ran it again: only the kept job is read from it.
        self.assertIn("reusing", why)

    def test_a_kept_matrix_job_listed_by_its_unexpanded_name_is_reused(self):
        """GitHub lists a skipped matrix job once, under its unexpanded name,
        so a kept matrix job's legs are absent: batch 24's gate 48194955891."""
        self.jobs[2:] = [{"name": "darwin-host (${{ matrix.mode }})",
                          "conclusion": "skipped"}]
        self.jobs[1]["conclusion"] = "success"
        self.note({"darwin-host": 2})
        self.others[2][1][1]["conclusion"] = "success"
        self.others[2][1].append({"name": "darwin-host (release)", "conclusion": "success"})
        reuse, why = self.decide()
        self.assertTrue(reuse, why)
        #  The control: a leg it ran is no kept job.
        self.jobs.append({"name": "darwin-host (release)", "conclusion": "success"})
        self.assertFalse(self.decide()[0])

    def test_a_skipped_job_the_note_does_not_name_is_no_pass(self):
        self.note({})
        self.assertFalse(self.decide()[0])
        self.annotations[50] = []
        self.assertFalse(self.decide()[0])
        self.annotations[50] = [{"title": gate_inputs.KEPT_TITLE, "message": "{"}]
        self.assertFalse(self.decide()[0])

    def test_the_kept_job_must_have_passed_where_it_was_kept_from(self):
        for conclusion in ("failure", "skipped", "cancelled"):
            with self.subTest(conclusion=conclusion):
                self.others[2][1][0]["conclusion"] = conclusion
                self.assertFalse(self.decide()[0])

    def test_the_run_kept_from_is_an_earlier_push_of_the_branch(self):
        for field, value in (("event", "workflow_dispatch"), ("head_branch", "other"),
                             ("id", 1),
                             ("run_started_at", (NOW - timedelta(days=9)).isoformat()),
                             ("run_started_at", (NOW + timedelta(hours=1)).isoformat())):
            with self.subTest(field=field, value=value):
                saved = self.source[field]
                self.source[field] = value
                self.assertFalse(self.decide()[0])
                self.source[field] = saved
        self.assertTrue(self.decide()[0])

    def test_the_run_kept_from_is_an_ancestor(self):
        self.ancestry[(self.SOURCE, BASE)] = "diverged"
        self.assertFalse(self.decide()[0])

    def test_a_job_that_is_never_kept_is_no_kept_job(self):
        self.note({"compiler": 2, "documents": 2})
        self.assertFalse(self.decide()[0])

    def test_a_kept_job_that_ran_is_no_kept_job(self):
        self.note({"compiler": 2, "darwin-host": 2})
        self.jobs[1]["conclusion"] = "success"
        #  Every job ran, so the run is full without the note.
        self.assertTrue(self.decide()[0])
        self.jobs[1]["conclusion"] = "skipped"
        self.assertFalse(self.decide()[0])


class LocalApi(unittest.TestCase):
    """`would_reuse` asks the gate's deciders before a push: what GitHub
    cannot know of an unpushed commit is read from the clone."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        git(self.root, "init", "-q")
        self.shas = []
        for path, message in (("a.txt", "base"),
                              ("compiler/tests/measure/baselines/t.size.json", "sizes"),
                              ("README.md", "Done\n\nGate: explanatory\n")):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(message)
            git(self.root, "add", "-A")
            git(self.root, "commit", "-q", "-m", message)
            self.shas.append(git(self.root, "rev-parse", "HEAD"))
        git(self.root, "checkout", "-q", "-b", "side", self.shas[0])
        (self.root / "b.txt").write_text("b")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "side")
        self.side = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", self.shas[-1])
        self.asked = []

    def remote(self, path):
        self.asked.append(path)
        return {"workflow_runs": [{"head_sha": sha} for sha in
                                  (self.shas[0], self.side, "f" * 40)]}

    def test_predict_lean_explanatory_push_and_complete_escalation(self):
        cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, cwd)
        workflow = Path(".github/workflows/gate.yml")
        workflow.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / workflow, workflow)
        git(self.root, "update-ref", "refs/remotes/origin/main", self.shas[0])
        Path("README.md").write_text("Recorded pass")
        git(self.root, "commit", "-qam", "Record\n\nGate: explanatory")
        run = {"id": 1, "head_sha": self.shas[-1], "event": "push",
               "head_branch": "batch", "conclusion": "success",
               "html_url": "https://example/run/1", "run_started_at": NOW.isoformat()}
        required = gate_inputs.reuse_jobs(workflow.read_text())
        table = gate_inputs.units(json.loads(gate_inputs.LANES.read_text()))
        lean = gate_inputs.lean_required_jobs(required, gate_inputs.TIER2_CORE, table)
        jobs = [{"name": name, "conclusion": "success"} for name in lean]

        def api(path):
            if path.startswith("actions/workflows/"):
                return {"workflow_runs": [run]}
            self.assertTrue(path.startswith("actions/runs/1/jobs?"), path)
            return {"total_count": len(jobs), "jobs": jobs}

        def predictions():
            with mock.patch.object(gate_inputs, "decide_boards", return_value=(False, "", {})):
                rows = gate_inputs.would_reuse("batch", api=api, now=NOW)
            return [reuse for _, reuse, _ in rows[:2]]

        self.assertEqual(predictions(), [True, True])
        # A target change on main alone affects the promotion diff, but
        # the branch push still compares against the common ancestor.
        git(self.root, "checkout", "-q", "side")
        target = Path("compiler/tests/server/example")
        target.parent.mkdir(parents=True)
        target.write_text("changed")
        git(self.root, "add", str(target))
        git(self.root, "commit", "-qm", "Server change on main")
        git(self.root, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.root, "checkout", "-q", "-")
        self.assertEqual(predictions(), [True, False])
        git(self.root, "update-ref", "refs/remotes/origin/main", self.shas[0])
        jobs[0]["conclusion"] = "skipped"
        self.assertEqual(predictions(), [False, False])
        jobs[0]["conclusion"] = "success"
        git(self.root, "commit", "--allow-empty", "-qm",
            "Escalate\n\nGate: explanatory\nGate: complete")
        self.assertEqual(predictions(), [False, False])
        jobs[:] = [{"name": name, "conclusion": "success"} for name in required]
        self.assertEqual(predictions(), [True, True])

    def test_comparisons_and_files_are_the_clone_s(self):
        cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, cwd)
        api = gate_inputs.local_api(self.remote)
        compared = api("compare/%s...%s" % (self.shas[0], self.shas[-1]))
        self.assertEqual(compared["status"], "ahead")
        self.assertEqual([commit["sha"] for commit in compared["commits"]], self.shas[1:])
        self.assertEqual(gate_inputs.undeclared(compared), [self.shas[1][:12]])
        self.assertEqual(gate_inputs.undeclared(
            compared, recognised=gate_inputs.records_only(api)), [])
        self.assertEqual(api("compare/%s...%s" % (self.side, self.shas[-1]))["status"],
                         "diverged")
        self.assertEqual(api("commits/%s" % self.shas[2])["files"],
                         [{"filename": "README.md", "status": "added"}])
        #  Only runs on HEAD's ancestors are offered; GitHub is asked the rest.
        runs = api("actions/workflows/gate.yml/runs?event=push")["workflow_runs"]
        self.assertEqual([run["head_sha"] for run in runs], [self.shas[0]])
        self.assertEqual(len(self.asked), 1)


# (scanning file, mentioned file). run_covers recognises a wrapper in a
# recorded command so it cannot count as evidence for the forwarded work.
# The wrapper itself is never loaded or run by the selector.
COMMAND_MENTIONS = {
    ("scripts/local_selection.py", "scripts/build_host.py"),
}


def check_command_mention(source, scanner, mentioned):
    """Only the basename comparison and the selector's help may name it.
    Checking the literal at its origin also catches commands assembled in
    a variable before being passed to subprocess or run_logged."""
    module = Path(mentioned).stem
    tree = ast.parse(source, filename=scanner)
    comparisons = set()
    prose = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports = [alias.name for alias in node.names]
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
            if any(module in name.split(".") for name in imports):
                raise AssertionError(f"{scanner}:{node.lineno} imports {mentioned}")
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "ends" and len(node.args) == 2
                and isinstance(node.args[1], ast.Constant)
                and node.args[1].value == Path(mentioned).name):
            comparisons.add(node.args[1])
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "HOW_RUNS_COUNT"):
            prose.add(node.value)
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and Path(mentioned).name in node.value
                and node not in comparisons and node not in prose):
            raise AssertionError(f"{scanner}:{node.lineno} may execute or load {mentioned}")
    if not comparisons:
        raise AssertionError(f"stale command mention: {scanner} no longer compares {mentioned}")


def scripts_run(text, tracked, read=None):
    """The tracked scripts TEXT, a job's steps, names, and every Python
    module those import or load from a literal name beside them, resolved
    beside the importer and in scripts/, where the lane programs find them."""
    read = read or (lambda path: (ROOT / path).read_text(errors="replace"))
    named = re.compile(r"(?<![\w./-])(?:\./)?((?:[\w.-]+/)*[\w.-]+\.(?:py|sh))\b")
    stack = [match[1] for match in named.finditer(text) if match[1] in tracked]
    found = set()
    while stack:
        path = stack.pop()
        if path in found:
            continue
        found.add(path)
        if not path.endswith(".py"):
            continue
        source, here = read(path), str(Path(path).parent)
        names = re.findall(r"""["']([\w.-]+)\.py["']""", source)
        for match in re.finditer(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w., ]+))",
                                 source, re.M):
            names += [match[1]] if match[1] else \
                [name.strip().split(" ")[0] for name in match[2].split(",")]
        for name in names:
            for base in (here, "scripts"):
                module = "%s/%s.py" % (base, name.split(".")[0])
                if module in tracked and (path, module) not in COMMAND_MENTIONS:
                    stack.append(module)
    return found


class KeptWorkflow(unittest.TestCase):
    """Every job a lane names is the workflow's job holding its legs, and
    every job that may be kept says so in its `if`, the rest do not."""

    def test_each_lane_names_the_job_holding_its_legs(self):
        workflow = GATE.read_text()
        called = {".github/workflows/" + path.name: path.read_text()
                  for path in (ROOT / ".github/workflows").glob("*.yml")}
        jobs = workflow_jobs(workflow)
        table = json.loads(gate_inputs.LANES.read_text())
        header = workflow.split("\njobs:\n")[0]
        for lane, row in table["lanes"].items():
            with self.subTest(lane=lane):
                body = [line for line in jobs[row["job"]]
                        if not line.startswith("    needs:")]
                alone = "%s\njobs:\n  %s:\n%s\n  gate:\n    needs: [%s]\n" % (
                    header, row["job"], "\n".join(body), row["job"])
                self.assertLessEqual(set(row["jobs"]),
                                     required_workflow_names(alone, called))
                for need in row.get("needs", []):
                    need_job = table["lanes"][need]["job"]
                    if need_job != row["job"]:
                        self.assertIn(need_job, job_needs(jobs[row["job"]]))

    def test_every_keepable_job_reads_kept_and_no_other_does(self):
        workflow = GATE.read_text()
        jobs = workflow_jobs(workflow)
        units = gate_inputs.units(json.loads(gate_inputs.LANES.read_text()))
        for identity, body in jobs.items():
            if identity == "inputs":
                continue
            text = "\n".join(body)
            clause = "!contains(fromJSON(needs.inputs.outputs.kept || '[]'), '%s')" % identity
            with self.subTest(job=identity):
                keepable = identity in units and identity not in gate_inputs.NEVER_KEPT \
                    and not units[identity]["always"]
                if keepable:
                    self.assertIn(clause, text)
                else:
                    self.assertNotIn("outputs.kept ||", text)

    def test_citations_leave_the_library(self):
        table = json.loads(gate_inputs.LANES.read_text())
        self.assertNotIn("citations.txt", table["sets"]["library"])
        history = gate_inputs.gate_history()
        for lane in ("compiler", "release", "outside-user-stock", "flake-compiler"):
            globs = history.expand(table["lanes"][lane]["inputs"], table["sets"])
            self.assertTrue(history.reaches(["citations.txt"], globs), lane)
        globs = history.expand(table["lanes"]["cortex-m-corpus"]["inputs"], table["sets"])
        self.assertFalse(history.reaches(["citations.txt"], globs))

    def test_a_fix_changing_only_a_script_a_job_runs_runs_that_job(self):
        #  A fix push changing only scripts/test.sh, which runs the compiler
        #  shards, kept their earlier pass, and main reused it.
        units = gate_inputs.units(json.loads(gate_inputs.LANES.read_text()))
        names = sorted(name for unit in units.values() for name in unit["names"])
        listing = {"total_count": len(names),
                   "jobs": [{"name": name, "conclusion": "success"} for name in names]}
        for path, job in (("scripts/test.sh", "compiler"),
                          ("compiler/tests/crypto/controls.py", "compiler"),
                          ("compiler/tests/crypto/ct.py", "compiler"),
                          ("compiler/tests/crypto/leaks.ldn", "compiler"),
                          ("compiler/tests/crypto/control.ldn", "compiler"),
                          ("compiler/tests/crypto/assembly/xtensa.txt", "compiler"),
                          ("scripts/noise.py", "cortex-m"),
                          ("scripts/scaling.py", "darwin-host"),
                          ("scripts/library_roots.py", "build-modes")):
            with self.subTest(path=path):
                kept, why = gate_inputs.plan_keep(units, [({"id": 1, "head_sha": "a"}, listing)],
                                                  lambda sha: [path])
                self.assertNotIn(job, kept)
                self.assertIn(job, why)

    def test_every_script_a_job_runs_reaches_its_lanes(self):
        """Every tracked script a keepable job's steps, the actions it uses
        and the workflow it calls name, and every Python module one of them
        imports or loads beside it, is reached by the inputs of the job's
        lanes or of a job it needs, whose rerun runs it again (`closed`).
        A script missing there lets a fix push changing only it keep the
        job's earlier pass, and main reuse it."""
        table = json.loads(gate_inputs.LANES.read_text())
        units = gate_inputs.units(table)
        history = gate_inputs.gate_history()
        jobs = workflow_jobs(GATE.read_text())
        tracked = set(subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                                     capture_output=True, text=True,
                                     timeout=HANG).stdout.split("\0"))
        for scanner, mentioned in COMMAND_MENTIONS:
            self.assertIn(scanner, tracked)
            self.assertIn(mentioned, tracked)
            check_command_mention((ROOT / scanner).read_text(), scanner, mentioned)
        for identity, unit in sorted(units.items()):
            if unit["always"] or identity in gate_inputs.NEVER_KEPT:
                continue
            with self.subTest(job=identity):
                text = "\n".join(jobs[identity])
                for used in re.findall(r"uses:\s*\./(\.github/[\w./-]+)", text):
                    path = ROOT / used
                    text += "\n" + ((path / "action.yml") if path.is_dir() else path).read_text()
                globs, stack, seen = list(unit["globs"]), list(unit["needs"]), set()
                while stack:
                    need = stack.pop()
                    if need not in seen:
                        seen.add(need)
                        globs.extend(units[need]["globs"])
                        stack.extend(units[need]["needs"])
                missing = sorted(path for path in scripts_run(text, tracked)
                                 if not history.reaches([path], globs))
                self.assertEqual(missing, [], "add them to the lane's inputs in "
                                 ".github/gate-lanes.json")

    def test_command_mentions_cannot_hide_real_dependencies(self):
        scanner, mentioned = "scripts/local_selection.py", "scripts/build_host.py"
        comparison = 'ends(word, "build_host.py")\n'
        for use in ("import build_host as host", "from scripts import build_host",
                    "from scripts.build_host import main",
                    'subprocess.run(["python3", "scripts/build_host.py"])',
                    'run_logged.run([HERE / "build_host.py"])',
                    'argv = ["build_host.py"]\nsubprocess.Popen(argv)'):
            with self.subTest(use=use), self.assertRaises(AssertionError):
                check_command_mention(comparison + use, scanner, mentioned)
        with self.assertRaisesRegex(AssertionError, "stale"):
            check_command_mention("", scanner, mentioned)
        files = {scanner: comparison + 'load("other.py")', mentioned: "",
                 "scripts/other.py": "", "scripts/caller.py": 'load("build_host.py")'}
        self.assertEqual(scripts_run(scanner, files, files.__getitem__),
                         {scanner, "scripts/other.py"})
        self.assertEqual(scripts_run("scripts/caller.py", files, files.__getitem__),
                         {"scripts/caller.py", mentioned})

    def test_the_scripts_a_job_runs_are_found(self):
        tracked = {"scripts/a.py", "scripts/b.py", "scripts/c.py", "scripts/d.py",
                   "scripts/e.sh", "scripts/f.sh", "tools/g.py", "tools/h.py"}
        files = {"scripts/a.py": "import b, os\nfrom c import x\n",
                 "scripts/b.py": "spec_from_file_location('d', HERE / 'd.py')\n",
                 "scripts/c.py": "", "scripts/d.py": "",
                 "scripts/e.sh": "./scripts/f.sh\n", "scripts/f.sh": "",
                 "tools/g.py": "import h\n", "tools/h.py": ""}
        found = scripts_run("run: python3 scripts/a.py && ./scripts/e.sh tools/g.py",
                            tracked, files.__getitem__)
        #  A shell script's own text is not followed: what it names is
        #  mostly prose, and what it runs is in @build-scripts.
        self.assertEqual(sorted(found), sorted(tracked - {"scripts/f.sh"}))


RELEASE = "Move the flake to the published archives\n\nGate: release hashes\n"


class ReleaseKey(unittest.TestCase):
    """D4338, D4339: a release's declaration and its flake-hash commit
    change nothing a lane reads, so they reuse a complete pass."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        git(self.root, "init", "-q")
        #  The real files a declaration and a flake-hash commit edit, and
        #  those that name no version since D4338, with one a lane reads.
        for name in (DECLARED + UNNUMBERED + ("flake.nix", "spec.md")):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text((ROOT / name).read_text(encoding="utf-8"))
        self.first = self.commit()
        self.version = re.search(r"^\*\*Status: version ([0-9.]+)\.",
                                 (ROOT / "README.md").read_text(), re.M).group(1)

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "x")
        return git(self.root, "rev-parse", "HEAD")

    def rewrite(self, name, change):
        path = self.root / name
        text = path.read_text(encoding="utf-8")
        changed = change(text)
        self.assertNotEqual(changed, text, name)
        path.write_text(changed, encoding="utf-8")

    def keys(self, rev, **options):
        return gate_inputs.key(rev, self.root, **options)

    def test_the_declaration_edits_only_files_the_key_leaves_out(self):
        for name in DECLARED:
            self.assertTrue(name in gate_inputs.CONTENT_FREE
                            or name.startswith(gate_inputs.CONTENT_FREE_TREES), name)
        #  Every place check.py holds to the README's version is one of them.
        checker = (ROOT / "check.py").read_text(encoding="utf-8")
        body = checker[checker.index("def check_specification_version"):]
        body = body[:body.index("\ndef ")]
        places = re.findall(r'^        \("([^"]+)",$', body, re.M)
        self.assertEqual(sorted(places), sorted(set(DECLARED) - {"README.md",
                                                                 "docs/capabilities.md"}))

    def test_a_declaration_reuses_a_complete_pass(self):
        for name in DECLARED:
            self.rewrite(name, lambda text: text.replace(self.version, "99.0.0"))
        self.assertEqual(self.keys(self.first), self.keys(self.commit()))

    def test_a_version_in_a_file_a_lane_reads_does_not(self):
        for name in UNNUMBERED:
            with self.subTest(name=name):
                self.rewrite(name, lambda text: text + "\nVersion 99.0.0\n")
                self.assertNotEqual(self.keys(self.first), self.keys(self.commit()))
                git(self.root, "reset", "-q", "--hard", self.first)

    def test_a_flake_hash_commit_differs_only_in_the_release_key(self):
        def moved(text):
            text = re.sub(r'(releaseVersion = )"[^"]*"', r'\1"99.0.0"', text)
            return re.sub(r'"[0-9a-f]{64}"', '"%s"' % ("0" * 64), text)
        self.rewrite("flake.nix", moved)
        self.rewrite("README.md", lambda text: text + "\nexplained\n")
        second = self.commit()
        self.assertNotEqual(self.keys(self.first), self.keys(second))
        self.assertEqual(self.keys(self.first, release=True),
                         self.keys(second, release=True))

    def test_any_other_change_to_the_flake_differs_in_the_release_key(self):
        self.rewrite("flake.nix", lambda text: text.replace(
            "releaseHashes = {", "releaseHashes = {\n            # moved", 1))
        self.assertEqual(self.keys(self.first, release=True),
                         self.keys(self.commit(), release=True))
        self.rewrite("flake.nix", lambda text: text + "\n# any other line\n")
        self.assertNotEqual(self.keys(self.first, release=True),
                            self.keys(self.commit(), release=True))
        self.rewrite("spec.md", lambda text: text + "\na rule\n")
        self.assertNotEqual(self.keys(self.first, release=True),
                            self.keys(self.commit(), release=True))

    def test_a_flake_with_a_pin_written_twice_or_not_at_all_is_keyed_whole(self):
        text = (ROOT / "flake.nix").read_text()
        self.assertIsNotNone(gate_inputs.release_free(text))
        self.assertIsNone(gate_inputs.release_free(
            text.replace("releaseVersion = ", "version = ", 1)))
        self.assertIsNone(gate_inputs.release_free(
            text + '\n releaseVersion = "1";\n'))


#  The files a declaration edits (docs/process.md, "Releasing a version")
#  and those that state no version since D4338.
DECLARED = ("README.md", "handoff.md", "docs/capabilities.md",
            "docs/site/render_html.py")
UNNUMBERED = ("tour.md", "prototype-1-driver.md", "prototype-2-parser.md",
              "prototype-3-containers.md", "prototype-4-app.md",
              "prototype-5-server.md")


class ReleaseDecide(unittest.TestCase):
    """D4339: a flake-hash commit reuses a complete pass, its flake jobs
    running, only when declared and only for a run without moves."""

    api = Decide.api

    def setUp(self):
        Decide.setUp(self)
        self.event_name = "push"
        self.event = {"ref": "refs/heads/main", "after": HEAD}
        self.checked_out = (HEAD, [BASE])
        self.histories = {HEAD: [EXPLANATORY, RELEASE]}
        self.statuses = {HEAD: "ahead"}
        self.keys = {BASE: "k", "HEAD": "other"}
        self.release = {BASE: "r", "HEAD": "r"}
        self.moves = {}

    def decide(self):
        return gate_inputs.decide_release(
            self.event_name, self.event, self.api, self.release.get,
            self.checked_out, "gate.yml", LANES, NOW,
            lambda run, listing: self.moves)

    def test_a_declared_flake_hash_commit_reuses_the_pass(self):
        reuse, why = self.decide()
        self.assertTrue(reuse, why)
        self.assertIn("https://example/run/1", why)
        self.assertIn("the flake jobs run", why)

    def test_an_undeclared_commit_runs_everything(self):
        self.histories[HEAD] = [RELEASE, "Move the flake"]
        self.assertFalse(self.decide()[0])

    def test_a_tree_differing_beyond_the_pins_runs_everything(self):
        self.release["HEAD"] = "s"
        self.assertFalse(self.decide()[0])

    def test_a_run_that_reported_moves_or_missed_a_lane_runs_everything(self):
        self.moves = {"size": {"t": 1}}
        self.assertFalse(self.decide()[0])
        self.moves = {}
        self.jobs = self.jobs[1:]
        self.assertFalse(self.decide()[0])

    def test_a_tag_or_dispatch_never_reuses(self):
        self.event_name = "workflow_dispatch"
        self.assertFalse(self.decide()[0])

    def test_the_reason_names_the_run_it_reused(self):
        self.assertEqual(gate_inputs.reused_run(
            "no; release hashes: reusing https://github.com/o/r/actions/runs/42,"
            " which ran every lane"), 42)
        self.assertIsNone(gate_inputs.reused_run("no recent push run ran every lane"))

    def test_main_takes_the_boards_of_the_pin_s_base(self):
        board = BoardsReuse()
        board.setUp = lambda: None
        BoardsReuse.setUp(board)
        board.histories[HEAD] = [RELEASE]
        board.keys["HEAD"] = "other"

        def boards(release):
            return gate_inputs.decide_boards(
                board.event_name, board.event, board.api, board.keys.get,
                board.whole.get, board.checked_out, "gate.yml", NOW,
                release_key_of=release)[0]
        self.assertFalse(boards(None))
        self.assertTrue(boards({BASE: "r", "HEAD": "r"}.get))
        self.assertFalse(boards({BASE: "r", "HEAD": "s"}.get))
        board.histories[HEAD] = [RELEASE, "undeclared"]
        self.assertFalse(boards({BASE: "r", "HEAD": "r"}.get))


class ReleaseVerdict(unittest.TestCase):
    ALWAYS = Verdict.ALWAYS

    def needs(self, flake, lanes="skipped", release="true", reuse="true"):
        needs = Verdict.needs(None, reuse, lanes)
        needs["inputs"]["outputs"]["release-hashes"] = release
        needs["flake"] = job(flake)
        return needs

    def test_the_flake_jobs_run_and_pass_under_a_release_s_reuse(self):
        self.assertEqual(gate_inputs.verdict(self.needs("success"), self.ALWAYS), [])
        self.assertIn("the flake jobs run", gate_inputs.report(
            self.needs("success"), [], {"software": True, "boards": False}, None))

    def test_a_skipped_or_failed_flake_job_fails_it(self):
        self.assertTrue(gate_inputs.verdict(self.needs("skipped"), self.ALWAYS))
        self.assertTrue(gate_inputs.verdict(self.needs("failure"), self.ALWAYS))

    def test_the_other_lanes_still_skip(self):
        self.assertTrue(gate_inputs.verdict(self.needs("success", lanes="success"),
                                            self.ALWAYS))

    def test_release_hashes_without_a_reuse_fails(self):
        self.assertTrue(gate_inputs.verdict(
            self.needs("success", lanes="success", reuse="false"), self.ALWAYS))

    def test_without_it_the_flake_jobs_skip_with_every_lane(self):
        self.assertEqual(gate_inputs.verdict(
            self.needs("skipped", release="false"), self.ALWAYS), [])
        self.assertTrue(gate_inputs.verdict(
            self.needs("success", release="false"), self.ALWAYS))

    def test_the_reuse_list_is_read_as_the_workflow_writes_it(self):
        names = gate_inputs.reuse_jobs(GATE.read_text())
        self.assertIn("flake-compiler", names)
        self.assertEqual(names[-1], "gate")
        with self.assertRaises(ValueError):
            gate_inputs.reuse_jobs("no command")


class ThreeTier(unittest.TestCase):
    """Three-tier gate selection, reuse filtering, and verdict checks."""

    def setUp(self):
        self.units = gate_inputs.units(json.loads(gate_inputs.LANES.read_text()))

    def test_lean_selection_defaults_to_tier2_core(self):
        selected = gate_inputs.select_lean(["compiler/ada/src/checking/landin-checking.adb"], self.units)
        self.assertEqual(set(selected), set(gate_inputs.TIER2_CORE))

    def test_lean_selection_triggers_target_lanes_and_their_needs(self):
        selected = gate_inputs.select_lean(["compiler/tests/windows/run.py"], self.units)
        self.assertTrue({"windows-emit", "windows-runtime", "windows-microsoft",
                         "windows-debugger", "windows-arm64-emit", "windows-arm64-runtime",
                         "arm64-release-build"}.issubset(selected), selected)
        self.assertNotIn("darwin-host", selected)
        self.assertNotIn("freebsd", selected)

    def test_metal_peer_selects_its_native_build(self):
        selected = gate_inputs.select_lean(["examples/gpu/metal/peer.m"], self.units)
        self.assertTrue({"darwin-debug-build", "darwin-host"}.issubset(selected), selected)

    def test_lean_selection_triggers_darwin_and_flake(self):
        selected = gate_inputs.select_lean(["compiler/tests/darwin/check.py", "scripts/nix_route.py"], self.units)
        self.assertTrue({"darwin-debug-build", "darwin-host", "darwin-release-build",
                         "darwin-release-clean", "darwin-release-compare", "flake"}.issubset(selected),
                        selected)
        self.assertNotIn("windows-runtime", selected)

    def test_ci_and_toolchain_pins_select_all_software_jobs(self):
        for path in (".github/workflows/gate.yml", ".github/actions/nix-tools/action.yml",
                     "environments/pins.sh", "flake.nix", "flake.lock"):
            with self.subTest(path=path):
                selected = gate_inputs.select_lean([path], self.units)
                self.assertTrue({"darwin-host", "windows-runtime", "freebsd",
                                 "cortex-m", "rv64-qemu", "flake"}.issubset(selected), selected)

    def test_a_lean_gate_never_runs_the_full_only_jobs(self):
        #  D6817: even a workflow or pin change, which selects every other
        #  software job, leaves crypto-schedule to the full gate, so a lean
        #  pass (which skips it) is never the full pass a reuse requires.
        for paths in ([".github/workflows/gate.yml"], ["flake.lock"],
                      ["scripts/crypto/evidence.py"]):
            with self.subTest(paths=paths):
                selected = gate_inputs.select_lean(paths, self.units)
                self.assertIn("crypto", selected)
                self.assertNotIn("crypto-schedule", selected)
        lean = [{"name": name, "conclusion": "success"}
                for name in gate_inputs.reuse_jobs(GATE.read_text()) if name != "crypto-schedule"]
        lean.append({"name": "crypto-schedule", "conclusion": "skipped"})
        self.assertFalse(gate_inputs.passed_every(lean, ["crypto", "crypto-schedule"]))

    def test_backend_and_platform_triggers(self):
        sf = gate_inputs.select_lean(["compiler/ada/src/backend/landin-backend-soft_float.adb"], self.units)
        self.assertTrue({"cortex-m", "xtensa"}.issubset(sf), sf)
        arm64 = gate_inputs.select_lean(["compiler/ada/src/backend/landin-backend-arm64.adb"], self.units)
        self.assertTrue({"darwin-host", "windows-arm64-runtime"}.issubset(arm64), arm64)
        plat = gate_inputs.select_lean(["compiler/ada/src/platform/landin-platform.ads"], self.units)
        self.assertTrue({"darwin-host", "freebsd", "windows-runtime"}.issubset(plat), plat)

    def test_every_tier_trigger_glob_matches_a_tracked_file(self):
        tracked = [p for p in subprocess.run(
            ["git", "ls-files", "-z"], cwd=ROOT, check=True,
            capture_output=True, text=True).stdout.split("\0") if p]
        history = gate_inputs.gate_history()
        for glob in gate_inputs.TIER3_FULL_PATHS:
            with self.subTest(glob=glob):
                self.assertIsNotNone(history.reaches(tracked, [glob]), glob)
        for job_name, globs in gate_inputs.TIER2_TRIGGERS.items():
            for glob in globs:
                with self.subTest(job=job_name, glob=glob):
                    self.assertIsNotNone(history.reaches(tracked, [glob]),
                                         "%s: dead glob %s" % (job_name, glob))

    def test_lean_required_jobs_filters_to_selected(self):
        all_jobs = gate_inputs.reuse_jobs(GATE.read_text())
        selected = sorted(gate_inputs.TIER2_CORE)
        filtered = gate_inputs.lean_required_jobs(all_jobs, selected, self.units)
        self.assertIn("compiler-1", filtered)
        self.assertIn("arm64-compiler-1", filtered)
        self.assertIn("measure-size", filtered)
        self.assertIn("documents", filtered)
        self.assertIn("scripts", filtered)
        self.assertIn("gate", filtered)
        self.assertNotIn("darwin-host-1", filtered)
        self.assertNotIn("windows-runtime", filtered)

    def test_lean_verdict_requires_selected_and_skips_unselected(self):
        lean = gate_inputs.scope("push", "refs/heads/topic",
                                 gate_inputs.BOARD_REPOSITORY_ID, {})
        self.assertEqual(lean["tier"], "lean")
        selected = sorted(gate_inputs.TIER2_CORE)
        outputs = {"reuse": "false", "software": "true", "boards": "false",
                   "timing": "false", "tier": "lean",
                   "selected": json.dumps(selected)}
        needs = {"inputs": {"result": "success", "outputs": outputs},
                 "documents": job("success"), "scripts": job("success"),
                 "darwin-host": job("skipped"), "windows-runtime": job("skipped"),
                 "board-bundles": job("skipped"), "board": job("skipped"),
                 "measure-time": job("skipped")}
        for name in selected:
            needs[name] = job("success")
        self.assertEqual(gate_inputs.verdict(needs, ("inputs", "documents", "scripts"), lean, {}), [])
        # Unselected Tier 3 job running on lean fails verdict
        bad = dict(needs, **{"darwin-host": job("success")})
        self.assertTrue(gate_inputs.verdict(bad, ("inputs", "documents", "scripts"), lean, {}))
        # Omitting a Tier 2 core job from selected fails verdict
        bad_outputs = dict(outputs, selected=json.dumps([s for s in selected if s != "bindings"]))
        bad_core = dict(needs, inputs={"result": "success", "outputs": bad_outputs},
                        bindings=job("skipped"))
        problems = gate_inputs.verdict(bad_core, ("inputs", "documents", "scripts"), lean, {})
        self.assertTrue(any("omitted Tier 2 core" in p for p in problems), problems)

    def test_an_unknown_base_selects_no_full_only_job_and_the_verdict_holds(self):
        #  D6817: with no merge base the lean gate selects every software
        #  job, but never crypto-schedule, which gate.yml skips on lean; a
        #  selection naming it would fail the verdict as skipped.
        lean = gate_inputs.scope("push", "refs/heads/topic",
                                 gate_inputs.BOARD_REPOSITORY_ID, {})
        with mock.patch.object(gate_inputs, "lean_base_changed", return_value=None):
            selected = gate_inputs.lean_selection("push", "refs/heads/topic", {}, self.units)
        self.assertEqual(selected, gate_inputs.every_software_job(self.units))
        self.assertIn("crypto", selected)
        self.assertNotIn("crypto-schedule", selected)
        outputs = {"reuse": "false", "software": "true", "boards": "false",
                   "timing": "false", "tier": "lean", "selected": json.dumps(selected)}
        needs = {"inputs": {"result": "success", "outputs": outputs},
                 "documents": job("success"), "scripts": job("success"),
                 "board-bundles": job("skipped"), "board": job("skipped"),
                 "measure-time": job("skipped"), "crypto-schedule": job("skipped")}
        for name in selected:
            needs[name] = job("success")
        always = ("inputs", "documents", "scripts")
        self.assertEqual(gate_inputs.verdict(needs, always, lean, {}), [])
        #  The defect it replaces: crypto-schedule selected yet skipped.
        wrong = dict(outputs, selected=json.dumps(sorted(selected + ["crypto-schedule"])))
        problems = gate_inputs.verdict(
            dict(needs, inputs={"result": "success", "outputs": wrong}), always, lean, {})
        self.assertTrue(any("crypto-schedule" in p for p in problems), problems)

    def test_fetch_http_error_matches_download_py_504(self):
        table = json.loads(gate_inputs.LANES.read_text())
        sig = next(s for s in table["signatures"] if s["name"] == "fetch-http-error")
        sample = ("gnat-16.1.0-1: cannot fetch https://github.com/alire-project/"
                  "GNAT-FSF-builds/releases/download/gnat-16.1.0-1/gnat.tar.gz: "
                  "HTTP 504 Gateway Time-out after 4 attempts")
        self.assertRegex(sample, sig["pattern"])


if __name__ == "__main__":
    unittest.main()
