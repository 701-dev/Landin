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


if __name__ == "__main__":
    unittest.main()
