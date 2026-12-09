"""library_costs.py's part descriptions, its comparisons and its ranked list."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import library_costs  # noqa: E402

WORKLOADS = library_costs.MEASURE / "workloads.json"


class Parts(unittest.TestCase):
    def test_each_part_names_its_fixture_reference_and_operations(self):
        found = library_costs.parts([])
        self.assertEqual(sorted(part["part"] for part in found),
                         ["data", "linalg", "methods", "numbers", "text"])
        for part in found:
            fixture = library_costs.FIXTURES / part["fixture"]
            self.assertTrue((fixture / "fixture.meta").is_file(), part["part"])
            reference = part["reference"]
            self.assertTrue((library_costs.PARTS / reference["source"]).is_file())
            self.assertIn(reference.get("language", "c"), ("c", "c++"))
            names = [op["name"] for op in part["operations"]]
            names += [op["second_reference"]["name"] for op in part["operations"]
                      if "second_reference" in op]
            self.assertEqual(len(names), len(set(names)), part["part"])
            for op in part["operations"]:
                self.assertRegex(op["name"], r"^[a-z0-9]+(-[a-z0-9]+)*(@[a-z0-9]+)?$")
                for rule in [op.get("compare", "none")] + (
                        [op["second_reference"].get("compare", "none")]
                        if "second_reference" in op else []):
                    self.assertRegex(rule, r"^(exact|none|relative [0-9.e+-]+)$",
                                     op["name"])
                self.assertTrue(op.get("stated"), op["name"])
                self.assertTrue(op.get("reference"), op["name"])

    def test_every_part_is_a_hosted_workload_timed_at_all_1(self):
        hosted = {one["name"]: one for one in json.loads(WORKLOADS.read_text())["hosted"]}
        for part in library_costs.parts([]):
            workload = hosted[f"library-{part['part']}"]
            self.assertEqual(workload["fixture"], part["fixture"])
            self.assertEqual(workload["timing"]["args"], ["all", "1"])

    def test_every_operation_is_in_its_program(self):
        for part in library_costs.parts([]):
            source = "\n".join(
                path.read_text() for path in
                (library_costs.FIXTURES / part["fixture"]).glob("*.ldn"))
            reference = (library_costs.PARTS / part["reference"]["source"]).read_text()
            for op in part["operations"]:
                self.assertIn(f'"{op["name"]}"', source, op["name"])
                self.assertIn(op["name"], reference, op["name"])


class Comparing(unittest.TestCase):
    def test_rules(self):
        agree = library_costs.agree
        self.assertTrue(agree("exact", "42", "42"))
        self.assertFalse(agree("exact", "42", "43"))
        self.assertTrue(agree("exact", "3145728.0", "3145728"))
        self.assertFalse(agree("exact", "abc", "abd"))
        self.assertIsNone(agree("none", "1", "2"))
        self.assertIsNone(agree("exact", "1", "-"))
        self.assertTrue(agree("relative 1e-9", "1.0000000001", "1.0"))
        self.assertFalse(agree("relative 1e-12", "1.0000000001", "1.0"))
        self.assertTrue(agree("relative 1e-12", "0", "0"))
        with self.assertRaises(library_costs.Failure):
            agree("roughly", "1", "1")

    def test_result_of_finds_the_operation_line(self):
        output = "a-b 1\na-bc 2\n"
        self.assertEqual(library_costs.result_of(output, "a-bc"), "2")
        with self.assertRaises(library_costs.Failure):
            library_costs.result_of(output, "a")


class Report(unittest.TestCase):
    def test_ranks_each_part_by_its_multiple(self):
        def op(ratio, landin=1e-3):
            return {"stated": "s", "reference": "r", "landin": {"per_rep": landin},
                    "reference_run": None if ratio is None else {"per_rep": landin / ratio},
                    "ratio": ratio}
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine", "parts": {"p": {"operations": {
                   "slow": op(9.0), "fast": op(1.5), "alone": op(None)}}}}
        text = library_costs.report([run])
        rows = [line for line in text.splitlines() if line.startswith("| p |")]
        self.assertEqual([re.search(r"`([a-z]+)`", row).group(1) for row in rows],
                         ["slow", "fast", "alone"])
        self.assertIn("9.00", rows[0])
        self.assertIn("—", rows[2])
        self.assertNotIn("Landin built", text)

    def test_names_the_level_and_options_the_landin_side_was_built_with(self):
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine", "level": "x86-64-v3",
               "options": ["library_kernels=false"], "parts": {}}
        self.assertIn("Landin built at x86-64-v3 --option=library_kernels=false",
                      library_costs.report([run]))

    def test_names_the_commit_refine_was_built_from(self):
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine dev (0123abcd, dirty)", "parts": {},
               "built_from": {"revision": "0123abcd" * 5, "source_digest": "d",
                              "dirty": True}}
        self.assertIn("built from %s with edits" % ("0123abcd" * 5),
                      library_costs.report([run]))
        run["built_from"] = None
        self.assertNotIn("built from", library_costs.report([run]))

    def test_records_what_refine_says_it_was_built_from(self):
        with mock.patch.object(library_costs.refine_revision, "binary_identity",
                               return_value=("f" * 40, "e" * 64, False)):
            self.assertEqual(library_costs.built_from("refine"),
                             {"revision": "f" * 40, "source_digest": "e" * 64,
                              "dirty": False})

    def test_builds_at_the_level_and_options_asked(self):
        seen = {}

        def compile_(command, **_):
            seen["command"] = command
            return subprocess.CompletedProcess(command, 0, "", "")
        part = {"part": "dense", "fixture": "runtime/measure-library-linalg"}
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.object(library_costs.subprocess, "run", compile_):
            library_costs.build_landin("refine", part, Path(out), "x86-64-v3",
                                       ["library_kernels=false"])
        self.assertIn("--level=x86-64-v3", seen["command"])
        self.assertIn("--option=library_kernels=false", seen["command"])


if __name__ == "__main__":
    unittest.main()
