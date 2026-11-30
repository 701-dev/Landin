"""sparse_timing.py's parsing, its combining of runs and its report."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sparse_timing  # noqa: E402

LINE = ("nos4 rows cg ic0 converged iterations 23 residual 3.294767014440442e-9"
        " setup 15409 solve 392864\n")


class Parsing(unittest.TestCase):
    def test_the_line_the_program_prints(self):
        cases = sparse_timing.parse(LINE)
        case = cases[("nos4", "cg", "ic0")]
        self.assertEqual((case["layout"], case["ending"], case["iterations"]),
                         ("rows", "converged", 23))
        self.assertEqual((case["setup"], case["solve"]), (15409, 392864))

    def test_anything_else_is_refused(self):
        with self.assertRaisesRegex(sparse_timing.Failure, "unexpected output"):
            sparse_timing.parse("nos4 rows cg ic0 converged\n")

    def test_the_program_and_its_readme_are_in_the_tree(self):
        for name in ("timing.ldn", "README.md", "cases/cases.ldn"):
            self.assertTrue((sparse_timing.SPARSE / name).is_file(), name)


class Combining(unittest.TestCase):
    def test_the_median_times_of_agreeing_runs(self):
        runs = [sparse_timing.parse(LINE.replace("solve 392864", "solve %d" % t))
                for t in (300, 100, 200)]
        case = sparse_timing.combine(runs)[("nos4", "cg", "ic0")]
        self.assertEqual(case["solve"], 200)
        self.assertIn("| nos4 | rows | cg | ic0 | converged | 23 |",
                      sparse_timing.report({("nos4", "cg", "ic0"): case}, 3))

    def test_runs_whose_iterations_differ_are_refused(self):
        runs = [sparse_timing.parse(LINE),
                sparse_timing.parse(LINE.replace("iterations 23", "iterations 24"))]
        with self.assertRaisesRegex(sparse_timing.Failure, "iterations differ"):
            sparse_timing.combine(runs)


if __name__ == "__main__":
    unittest.main()
