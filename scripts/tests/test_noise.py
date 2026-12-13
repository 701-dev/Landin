#!/usr/bin/env python3
"""Noise retried inside its job, and reported (scripts/noise.py).

Retry holds the bounded retry: a part failing once passes on its retry
and is recorded, a part failing every retry is recorded failed and
returned failed, no retry runs where the gate allows none (main's push,
the schedule, a developer's host) or past the job's limit.  Aggregate
holds the gate job's count: one annotation by lane, and a lane past what
its noise rate allows named a regression and failed.  Wiring holds the
workflow to it: retries off on main and the schedule, every job that
retries reports and keeps its record, the aggregate counts them, and
gate_history.py reads the count back as causes.
"""
import importlib.util
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


noise = load("noise", ROOT / "scripts/noise.py")
history = load("gate_history_for_noise", ROOT / "scripts/gate_history.py")


class Clock:
    def __init__(self, step=1.0):
        self.now, self.step = 0.0, step

    def __call__(self):
        self.now += self.step
        return self.now


class Retry(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.record = Path(self.scratch.name) / "retries.jsonl"
        self.log = io.StringIO()

    def tearDown(self):
        self.scratch.cleanup()

    def environ(self, retries):
        return {noise.RETRIES: str(retries), noise.RECORD: str(self.record)}

    def rows(self):
        return noise.read_records([self.record]) if self.record.exists() else []

    def run_with(self, results, retries=2, deadline=None):
        results, calls = list(results), []

        def attempt():
            calls.append(1)
            return results.pop(0)
        last = noise.retry("rv64-qemu", "runtime/slow", attempt, lambda r: r == "timed out",
                           deadline=deadline, environ=self.environ(retries),
                           clock=Clock(), log=self.log)
        return last, len(calls)

    def test_a_part_failing_once_passes_on_its_retry_and_is_named(self):
        last, calls = self.run_with(["timed out", "passed"])
        self.assertEqual((last, calls), ("passed", 2))
        [row] = self.rows()
        self.assertEqual((row["lane"], row["part"], row["first"], row["retries"], row["passed"]),
                         ("rv64-qemu", "runtime/slow", "timed out", ["passed"], True))
        self.assertIn("passed on retry 1", self.log.getvalue())

    def test_a_part_failing_every_retry_fails(self):
        last, calls = self.run_with(["timed out"] * 5)
        self.assertEqual((last, calls), ("timed out", 3))
        [row] = self.rows()
        self.assertEqual((row["retries"], row["passed"]), (["timed out"] * 2, False))

    def test_a_pass_is_not_retried_or_recorded(self):
        self.assertEqual(self.run_with(["passed"]), ("passed", 1))
        self.assertEqual(self.rows(), [])

    def test_no_retry_where_the_gate_allows_none(self):
        self.assertEqual(self.run_with(["timed out", "passed"], retries=0), ("timed out", 1))
        self.assertEqual(self.rows(), [])
        self.assertEqual(noise.retries_allowed({}), 0)
        self.assertEqual(noise.retries_allowed({noise.RETRIES: "9"}), noise.MAX_RETRIES)
        self.assertEqual(noise.retries_allowed({noise.RETRIES: "x"}), 0)

    def test_no_retry_past_the_jobs_limit(self):
        #  The first attempt takes one tick; a retry starting at tick 2
        #  would end at 3, past a deadline of 2.5.
        self.assertEqual(self.run_with(["timed out", "passed"], deadline=2.5), ("timed out", 1))
        self.assertIn("past the job's limit", self.log.getvalue())

    def test_report_writes_the_summary_and_one_annotation_a_part(self):
        self.run_with(["timed out", "passed"])
        summary, out = Path(self.scratch.name) / "summary.md", io.StringIO()
        noise.command_report(self.record, {"GITHUB_STEP_SUMMARY": str(summary)}, out)
        self.assertEqual(out.getvalue().count("::warning title=Noise retried::"), 1)
        self.assertIn("| rv64-qemu | runtime/slow | timed out | passed | passed on retry 1 |",
                      summary.read_text())


class ToolCancellation(unittest.TestCase):
    """compiler/tests/test_tool_cancellation.py's handler race, the one
    case run again; any other failure is not."""
    cancellation = load("tool_cancellation_for_noise", ROOT / "compiler/tests/test_tool_cancellation.py")

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.record = Path(self.scratch.name) / "retries.jsonl"
        self.environ = {noise.RETRIES: "2", noise.RECORD: str(self.record),
                        "LANDIN_NOISE_LANE": "darwin-host"}

    def attempts(self, outcomes):
        outcomes = list(outcomes)

        def attempt():
            outcome = outcomes.pop(0)
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome
        return attempt

    def retried(self, outcomes):
        from unittest import mock
        with mock.patch.dict("os.environ", self.environ), \
                mock.patch.object(sys, "stderr", io.StringIO()):
            return self.cancellation.retried("unheld-check-SIGINT", self.attempts(outcomes))

    def rows(self):
        return noise.read_records([self.record]) if self.record.exists() else []

    def test_a_race_once_passes_on_its_retry_and_is_named(self):
        race = self.cancellation.HandlerRace("refine ended before it installed its handlers: exit 0")
        self.assertEqual(self.retried([race, "ran"]), "ran")
        [row] = self.rows()
        self.assertEqual((row["lane"], row["part"], row["passed"]),
                         ("darwin-host", "unheld-check-SIGINT", True))

    def test_a_race_on_every_retry_fails(self):
        race = self.cancellation.HandlerRace("refine ended before it installed its handlers: exit 0")
        with self.assertRaises(self.cancellation.HandlerRace):
            self.retried([race, race, race])
        [row] = self.rows()
        self.assertFalse(row["passed"])

    def test_any_other_failure_is_not_retried(self):
        with self.assertRaises(TimeoutError):
            self.retried([TimeoutError("no handler"), "ran"])
        self.assertEqual(self.rows(), [])


class Aggregate(unittest.TestCase):
    TABLE = {"lanes": {"scripts": {"jobs": ["scripts"], "noise": {"rate": 0.02, "allowed": 1}},
                       "rv64-qemu": {"jobs": ["rv64-qemu-1"]}}}

    def aggregate(self, rows):
        with tempfile.TemporaryDirectory() as scratch:
            leg = Path(scratch) / "noise-retries-scripts-0-1"
            leg.mkdir()
            (leg / "retries.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
            table = Path(scratch) / "lanes.json"
            table.write_text(json.dumps(self.TABLE))
            summary, out = Path(scratch) / "summary.md", io.StringIO()
            status = noise.command_aggregate(scratch, table, {"GITHUB_STEP_SUMMARY": str(summary)}, out)
            return status, out.getvalue(), summary.read_text()

    def row(self, lane, part, passed=True):
        return {"lane": lane, "part": part, "first": "failed", "retries": ["passed"],
                "passed": passed}

    def test_one_annotation_counts_the_runs_retries_by_lane(self):
        status, out, _ = self.aggregate([self.row("scripts", "a"), self.row("rv64-qemu", "b"),
                                         self.row("rv64-qemu", "c", passed=False)])
        self.assertEqual(status, 0)
        [note] = [line for line in out.splitlines() if line.startswith("::notice")]
        counted = json.loads(note.split("::", 2)[2])
        self.assertEqual(counted["rv64-qemu"], {"passed": 1, "failed": 1, "parts": ["b", "c"]})
        self.assertIn("title=%s" % noise.NOTE, note)

    def test_a_lane_past_its_noise_rate_is_a_regression(self):
        status, out, summary = self.aggregate([self.row("scripts", "a"), self.row("scripts", "b")])
        self.assertEqual(status, 1)
        self.assertIn("::error title=Noise past its rate::scripts retried 2 parts", out)
        self.assertIn("**Regression:**", summary)

    def test_no_retries_no_annotation(self):
        status, out, summary = self.aggregate([])
        self.assertEqual((status, out), (0, ""))
        self.assertIn("No job retried a part", summary)


class History(unittest.TestCase):
    def test_retries_are_causes_beside_the_reruns_and_held_to_the_rate(self):
        note = json.dumps({"scripts": {"passed": 2, "failed": 0, "parts": ["a", "b"]}})
        runs = [{"run": number, "event": "push", "created": "2026-12-0%dT00:00:00Z" % number,
                 "branch": "b%d" % number, "sha": "s%d" % number, "tree": "t%d" % number,
                 "jobs": [[number, "scripts", "SUCCESS", None, None]],
                 "gates": [["x", {history.RETRY_NOTE: note}]] if number == 1 else []}
                for number in (1, 2, 3, 4)]
        rows = history.causes(runs)
        [row] = rows
        self.assertEqual((row["cause"], row["by"], row["job"], row["parts"]),
                         ("noise", "retry", "scripts", ["a", "b"]))
        table = {"lanes": {"scripts": {"jobs": ["scripts"], "noise": {"rate": 0.0}}}}
        rate = history.retry_rates(runs, rows, table)["scripts"]
        self.assertEqual((rate["retried"], rate["runs"], rate["bound"], rate["regression"]),
                         (2, 4, 1, True))
        table["lanes"]["scripts"]["noise"]["rate"] = 0.25
        self.assertFalse(history.retry_rates(runs, rows, table)["scripts"]["regression"])

    def test_the_bound_grows_with_the_expected_count(self):
        self.assertEqual(history.retry_bound(0.0, 500), 1)
        self.assertEqual(history.retry_bound(0.01, 400), 4 + 6 + 1)


class Wiring(unittest.TestCase):
    gate = (ROOT / ".github/workflows/gate.yml").read_text()

    def test_retries_run_off_main_and_off_the_schedule_only(self):
        self.assertIn("LANDIN_NOISE_RETRIES: ${{ (github.ref == 'refs/heads/main'"
                      " || github.event_name == 'schedule') && '0' || '2' }}", self.gate)

    def test_the_aggregate_counts_the_jobs_records(self):
        self.assertIn("pattern: noise-retries-*", self.gate)
        self.assertIn('python3 scripts/noise.py aggregate "$RUNNER_TEMP/noise-retries"', self.gate)

    def test_every_lane_with_a_noise_rate_reports_its_retries(self):
        table = json.loads((ROOT / ".github/gate-lanes.json").read_text())
        jobs = re.split(r"\n  (?=[a-z0-9-]+:\n)", self.gate.split("\njobs:\n", 1)[1])
        reporting = {block.split(":", 1)[0] for block in jobs
                     if "noise-retries" in block}
        for lane, entry in table["lanes"].items():
            if entry.get("noise"):
                job = entry.get("job") or lane
                self.assertIn(job, reporting, "%s keeps a noise rate and reports no retry" % lane)

    def test_aggregate_counts_only_latest_attempt_per_leg(self):
        import contextlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a1 = root / "noise-retries-measure-time-13-1"
            a2 = root / "noise-retries-measure-time-13-2"
            a1.mkdir()
            a2.mkdir()
            row = {"lane": "scripts", "part": "test_x", "first": "fail",
                   "retries": ["ok"], "passed": True}
            (a1 / "retries.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
            # Attempt 2 passed cleanly with 0 retries (empty retries.jsonl).
            (a2 / "retries.jsonl").write_text("", encoding="utf-8")
            out = io.StringIO()
            summary_out = io.StringIO()
            with contextlib.redirect_stdout(summary_out):
                status = noise.command_aggregate(root, environ={}, out=out)
            self.assertEqual(status, 0)
            self.assertIn("No job retried a part", summary_out.getvalue())


if __name__ == "__main__":
    unittest.main()
