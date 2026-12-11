"""lapack_timing.py's parsing, its threshold and its report."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lapack_timing  # noqa: E402


class Parsing(unittest.TestCase):
    def test_the_lines_both_programs_print(self):
        found = lapack_timing.parse("lu nanoseconds 178000000 residual 0.005543\n"
                                    "qr-pivoted nanoseconds 9 residual 0.000564\n")
        self.assertEqual(found, {"lu": (178000000, 0.005543), "qr-pivoted": (9, 0.000564)})

    def test_anything_else_is_refused(self):
        with self.assertRaisesRegex(lapack_timing.Failure, "unexpected output"):
            lapack_timing.parse("lu nanoseconds 178000000\n")

    def test_a_factorization_twice_is_refused(self):
        with self.assertRaisesRegex(lapack_timing.Failure, "twice"):
            lapack_timing.parse("lu nanoseconds 1 residual 0.1\nlu nanoseconds 2 residual 0.1\n")

    def test_the_programs_are_in_the_tree(self):
        for name in ("timing.ldn", "timing.c", "README.md"):
            self.assertTrue((lapack_timing.LAPACK / name).is_file(), name)


class Report(unittest.TestCase):
    def test_the_median_and_multiple(self):
        landin = lapack_timing.summary([400_000_000, 500_000_000, 450_000_000], [0.1, 0.2, 0.1])
        lapack = lapack_timing.summary([50_000_000, 50_000_000, 60_000_000], [0.1, 0.1, 0.1])
        self.assertEqual(landin["median_seconds"], 0.45)
        self.assertEqual(landin["largest_residual"], 0.2)
        results = {"runs": 3, "factorizations": {
            "lu": {"landin": landin, "lapack": lapack, "multiple": 9.0}}}
        text = lapack_timing.report(results)
        self.assertIn("median of 3 runs", text)
        self.assertIn("9.0x", text)


class CoreLoad(unittest.TestCase):
    def test_checks_core_before_and_between_runs(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as directory:
            checks = []
            with mock.patch.object(lapack_timing.dense_timing, "openblas",
                                   return_value=(Path("/l"), Path("/h"))), \
                    mock.patch.object(lapack_timing, "build", return_value={
                        "landin": [Path("/a")], "lapack": [Path("/b")], "commands": {}}), \
                    mock.patch.object(lapack_timing.dense_timing, "check_core_idle",
                                      side_effect=lambda c, **kw: checks.append(c)), \
                    mock.patch.object(lapack_timing, "run_once",
                                      return_value={"lu": (100, 0.1)}), \
                    mock.patch("sys.stdout"):
                status = lapack_timing.main([
                    "--refine", "/r", "--core", "7", "--runs", "3", "--output", directory])
            self.assertEqual(status, 0)
            self.assertEqual(checks, [7, 7, 7])

    def test_omitted_core_picks_idle_core_and_checks_between_runs(self):
        import json
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as directory:
            checks = []
            pinned = []
            with mock.patch.object(lapack_timing.dense_timing, "openblas",
                                   return_value=(Path("/l"), Path("/h"))), \
                    mock.patch.object(lapack_timing, "build", return_value={
                        "landin": [Path("/a")], "lapack": [Path("/b")], "commands": {}}), \
                    mock.patch.object(lapack_timing.dense_timing, "choose_idle_core",
                                      return_value=9), \
                    mock.patch.object(lapack_timing.dense_timing, "check_core_idle",
                                      side_effect=lambda c, **kw: checks.append(c)), \
                    mock.patch.object(lapack_timing, "run_once",
                                      side_effect=lambda imgs, core: (pinned.append(core), {"lu": (100, 0.1)})[1]), \
                    mock.patch("sys.stdout"):
                status = lapack_timing.main([
                    "--refine", "/r", "--runs", "3", "--output", directory])
            self.assertEqual(status, 0)
            self.assertEqual(checks, [9, 9])
            self.assertEqual(pinned, [9] * 6)
            results = json.loads((Path(directory) / "results.json").read_text())
            self.assertEqual(results["host"]["core"], 9)


if __name__ == "__main__":
    unittest.main()
