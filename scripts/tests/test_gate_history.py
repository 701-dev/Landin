#!/usr/bin/env python3
"""The failure causes, the lane table and the re-run of an outside failure.

Lanes holds `.github/gate-lanes.json` to the gate: every job the
aggregate needs is in exactly one lane, every lane's needs and sets
resolve, every outside signature matches its own example and compiles,
and no lane keeps a field of the retired selection.  Causes holds the
study's mechanical rule; Rerun when a branch run is re-run once; Wiring
that the aggregate records the signatures without ever failing for it,
and that no step selects a gate.
"""
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


history = load("gate_history", ROOT / "scripts/gate_history.py")
sys.path.insert(0, str(ROOT / "scripts/tests"))
inputs_tests = load("test_gate_inputs_for_history", ROOT / "scripts/tests/test_gate_inputs.py")


def workflows():
    directory = ROOT / ".github/workflows"
    called = {".github/workflows/" + path.name: path.read_text()
              for path in directory.glob("*.yml")}
    return (directory / "gate.yml").read_text(), called


class Lanes(unittest.TestCase):
    def setUp(self):
        self.table = history.load_table()

    def test_every_gate_job_is_in_exactly_one_lane(self):
        gate, called = workflows()
        needed = inputs_tests.required_workflow_names(gate, called) - {"gate"}
        listed = [job for row in self.table["lanes"].values() for job in row["jobs"]]
        self.assertEqual(len(listed), len(set(listed)), "a job is in two lanes")
        self.assertEqual(set(listed) - needed, set(), "lanes name jobs the gate does not run")
        self.assertEqual(needed - set(listed), set(),
                         "gate jobs no lane names: add each to .github/gate-lanes.json")

    def test_needs_and_sets_resolve(self):
        sets = self.table["sets"]
        for lane, row in self.table["lanes"].items():
            with self.subTest(lane=lane):
                for need in row.get("needs", []):
                    self.assertIn(need, self.table["lanes"])
                history.expand(row.get("inputs", []), sets)
                self.assertTrue(row.get("inputs") or row.get("always"),
                                "a lane declares its inputs or runs always")

    def test_signatures_match_their_examples(self):
        names = [row["name"] for row in self.table["signatures"]]
        self.assertEqual(len(names), len(set(names)))
        for row in self.table["signatures"]:
            with self.subTest(signature=row["name"]):
                self.assertTrue(re.search(row["pattern"], row["example"]))
                self.assertIn("rerun", row)
                self.assertEqual(history.signature_of(
                    "2026-11-26T10:00:00.1234567Z " + row["example"],
                    history.signatures(self.table)), row["name"])

    def test_a_signature_counts_only_where_the_job_failed(self):
        patterns = history.signatures(self.table)
        retried = "\n".join(["E: Failed to fetch http://m/x  503  Service Unavailable"]
                             + ["building"] * 100
                             + ["##[error]Process completed with exit code 1."])
        self.assertIsNone(history.signature_of(retried, patterns))
        near = "\n".join(["E: Failed to fetch http://m/x  503  Service Unavailable"]
                          + ["building"] * 10
                          + ["##[error]Process completed with exit code 100."])
        self.assertEqual(history.signature_of(near, patterns), "apt-mirror-failure")
        self.assertIsNone(history.signature_of(
            "curl: (22) The requested URL returned error: 404", patterns),
            "a removed pin is the change's, not outside")

    def test_no_lane_keeps_a_field_of_the_retired_selection(self):
        #  The selected gate was retired on 2026-12-03: nothing reads a
        #  lane's figures, emission targets or standing reasons.
        allowed = {"jobs", "job", "inputs", "needs", "always", "note", "local", "noise"}
        self.assertNotIn("rules", self.table)
        self.assertNotIn("shadow", self.table)
        for lane, row in self.table["lanes"].items():
            with self.subTest(lane=lane):
                self.assertEqual(set(row) - allowed, set())


def run(number, branch, sha, tree, created, jobs, event="push", gates=()):
    return {"run": number, "event": event, "branch": branch, "sha": sha, "tree": tree,
            "created": created, "status": "COMPLETED", "conclusion": None,
            "jobs": [list(job) for job in jobs], "gates": [list(gate) for gate in gates]}


def job(number, name, conclusion, end="2026-11-20T10:10:00Z"):
    return (number, name, conclusion, "2026-11-20T10:00:00Z", end)


class Causes(unittest.TestCase):
    def rows(self, runs, seeded=None):
        return {(row["run"], row["job"], row["attempt"]): (row["cause"], row["by"])
                for row in history.causes(runs, seeded)}

    def test_the_next_push_changing_the_tree_makes_a_defect(self):
        runs = [run(1, "b", "s1", "t1", "2026-11-20T10:00:00Z", [job(10, "compiler-1", "FAILURE")]),
                run(2, "b", "s2", "t2", "2026-11-20T11:00:00Z", [job(20, "compiler-1", "SUCCESS")])]
        self.assertEqual(self.rows(runs), {(1, "compiler-1", 1): ("defect", "next-push")})

    def test_a_passed_rerun_or_identical_tree_is_outside(self):
        runs = [run(1, "b", "s1", "t1", "2026-11-20T10:00:00Z",
                    [job(10, "compiler-1", "FAILURE"), job(11, "compiler-1", "SUCCESS"),
                     job(12, "scripts", "FAILURE")]),
                run(2, "c", "s9", "t1", "2026-11-20T10:30:00Z", [job(20, "scripts", "SUCCESS")]),
                run(3, "b", "s2", "t2", "2026-11-20T11:00:00Z", [])]
        rows = self.rows(runs)
        self.assertEqual(rows[(1, "compiler-1", 1)], ("outside", "rerun"))
        self.assertEqual(rows[(1, "scripts", 1)], ("outside", "same-tree"))

    def test_a_signature_decides_first(self):
        runs = [run(1, "b", "s1", "t1", "2026-11-20T10:00:00Z", [job(10, "compiler-1", "FAILURE")],
                    gates=[["2026-11-20T10:20:00Z",
                            {history.CAUSE_NOTE: "compiler-1=apt-mirror-failure"}]]),
                run(2, "b", "s2", "t2", "2026-11-20T11:00:00Z", [])]
        self.assertEqual(self.rows(runs), {(1, "compiler-1", 1): ("outside", "apt-mirror-failure")})
        self.assertEqual(self.rows(runs[1:] + [dict(runs[0], gates=[])], {10: "disk-full"}),
                         {(1, "compiler-1", 1): ("outside", "disk-full")})

    def test_an_aggregate_before_the_job_ended_records_nothing_of_it(self):
        runs = [run(1, "b", "s1", "t1", "2026-11-20T10:00:00Z", [job(10, "compiler-1", "FAILURE")],
                    gates=[["2026-11-20T10:05:00Z",
                            {history.CAUSE_NOTE: "compiler-1=apt-mirror-failure"}]]),
                run(2, "b", "s2", "t2", "2026-11-20T11:00:00Z", [])]
        self.assertEqual(self.rows(runs)[(1, "compiler-1", 1)][0], "defect")

    def test_no_next_push_is_pending_and_the_same_tree_unresolved(self):
        first = run(1, "b", "s1", "t1", "2026-11-20T10:00:00Z", [job(10, "compiler-1", "FAILURE")])
        self.assertEqual(self.rows([first]), {(1, "compiler-1", 1): ("pending", "no-next-push")})
        again = run(2, "b", "s2", "t1", "2026-11-20T11:00:00Z", [job(20, "compiler-1", "FAILURE")])
        self.assertEqual(self.rows([first, again])[(1, "compiler-1", 1)],
                         ("unresolved", "same-tree-pushed"))

    def test_runs_whose_branch_is_unknown_are_never_pooled(self):
        runs = [run(1, None, "s1", "t1", "2026-11-20T10:00:00Z", [job(10, "compiler-1", "FAILURE")]),
                run(2, None, "s2", "t2", "2026-11-20T11:00:00Z", [job(20, "scripts", "FAILURE")]),
                run(3, None, "s3", "t3", "2026-11-20T12:00:00Z", [])]
        self.assertEqual(self.rows(runs), {(1, "compiler-1", 1): ("pending", "no-branch"),
                                           (2, "scripts", 1): ("pending", "no-branch")})

    def test_a_deleted_branchs_runs_take_rests_head_branch(self):
        import tempfile
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            (directory / "runs").mkdir()
            for number, branch in ((1, None), (2, "kept"), (3, None)):
                (directory / "runs" / ("%d.json" % number)).write_text(json.dumps(
                    run(number, branch, "s", "t", "2026-11-20T10:00:00Z", [])))
            asked = []

            def rest(path):
                asked.append(path)
                return {"head_branch": {"actions/runs/1": "batch-9"}.get(path)}

            self.assertEqual(history.fill_branches(rest, directory), 1)
            self.assertEqual(asked, ["actions/runs/1", "actions/runs/3"])
            branches = {run["run"]: (run["branch"], run.get("branch_from"))
                        for run in history.cached_runs(directory)}
            self.assertEqual(branches, {1: ("batch-9", "rest"), 2: ("kept", None), 3: (None, None)})

    def test_every_command_answers_help_and_runs_nothing(self):
        import contextlib
        import io
        from unittest import mock
        for command in ("fetch", "causes", "table", "finish", "rerun"):
            with self.subTest(command=command), \
                    mock.patch.object(history, "fetch") as fetched, \
                    mock.patch.object(history, "cached_runs") as read, \
                    mock.patch.object(history, "load_table") as loaded, \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(history.main([command, "--help"]), 0)
                self.assertIn("rerun RUN", out.getvalue())
                for called in (fetched, read, loaded):
                    called.assert_not_called()

    def test_fetch_and_table_take_only_their_own_arguments(self):
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(history.main(["fetch", "--sinse", "2026-01-01"]), 2)
            self.assertEqual(history.main(["table", "--wirte"]), 2)

    def test_the_aggregate_and_skipped_jobs_are_no_cause(self):
        runs = [run(1, "b", "s1", "t1", "2026-11-20T10:00:00Z",
                    [job(10, "gate", "FAILURE"), job(11, "compiler-1", "SKIPPED"),
                     job(12, "compiler-2", "CANCELLED")])]
        self.assertEqual(self.rows(runs), {})


class Rerun(unittest.TestCase):
    RUN = {"head_branch": "r22-36", "event": "push", "run_attempt": 1, "head_sha": "abc"}
    RERUNNABLE = {"apt-mirror-failure"}

    def decide(self, found, run=None, head="abc"):
        return history.rerun_decision(run or self.RUN, found, head, self.RERUNNABLE)[0]

    def test_a_branch_run_failed_only_outside_is_rerun_once(self):
        self.assertTrue(self.decide({"compiler-1": "apt-mirror-failure"}))
        self.assertFalse(self.decide({"compiler-1": "apt-mirror-failure", "scripts": None}))
        self.assertFalse(self.decide({"compiler-1": "stale-ubuntu-qemu-8"}))
        self.assertFalse(self.decide({}))
        self.assertFalse(self.decide({"compiler-1": "apt-mirror-failure"},
                                     dict(self.RUN, run_attempt=2)))

    def test_main_a_moved_branch_and_other_events_are_never_rerun(self):
        found = {"compiler-1": "apt-mirror-failure"}
        self.assertFalse(self.decide(found, dict(self.RUN, head_branch="main")))
        self.assertFalse(self.decide(found, head="def"))
        self.assertFalse(self.decide(found, dict(self.RUN, event="workflow_dispatch")))

    def test_logs_beyond_the_limit_count_as_unmatched(self):
        jobs = [{"id": n, "name": "j%d" % n, "conclusion": "failure"} for n in range(3)]
        jobs.append({"id": 9, "name": "gate", "conclusion": "failure"})
        found = history.classify_logs(jobs, lambda _: "E: Unable to acquire the dpkg frontend lock",
                                      history.signatures(history.load_table()), limit=2)
        self.assertEqual(found, {"j0": "apt-dpkg-lock", "j1": "apt-dpkg-lock", "j2": None})


def job_body(source, name):
    match = re.search(r"^  %s:\n(.*?)(?=^  [\w-]+:\n|\Z)" % re.escape(name), source, re.S | re.M)
    return match.group(1)


def job_conditions(source):
    """Every job's `if:`, continuation lines included."""
    found, inside = [], False
    for line in source.splitlines():
        if line.startswith("    if:"):
            found.append(line)
            inside = True
        elif inside and line.startswith("      "):
            found.append(line)
        else:
            inside = False
    return found


class Wiring(unittest.TestCase):
    def test_the_signatures_are_recorded_and_no_gate_is_selected(self):
        gate, _ = workflows()
        aggregate = job_body(gate, "gate")
        self.assertIn("gate_history.py finish", aggregate)
        finish = aggregate[aggregate.rindex("- name:", 0, aggregate.index("gate_history.py finish")):]
        self.assertIn("continue-on-error: true", finish)
        #  The selection is retired: every batch runs the complete gate.
        self.assertNotIn("gate_history.py select", gate)
        self.assertNotIn("shadow", gate)

    def test_the_rerun_is_a_branch_push_first_attempt_only(self):
        source = (ROOT / ".github/workflows/gate-rerun.yml").read_text()
        self.assertIn("workflows: [gate]", source)
        for condition in ("github.event.workflow_run.conclusion == 'failure'",
                          "github.event.workflow_run.event == 'push'",
                          "github.event.workflow_run.head_branch != 'main'",
                          "github.event.workflow_run.run_attempt == 1"):
            self.assertIn(condition, source)
        self.assertIn("gate_history.py rerun", source)


if __name__ == "__main__":
    unittest.main()
