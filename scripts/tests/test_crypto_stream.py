"""Offline checks for the scheduled streaming corpus and its reduction."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.crypto import evidence, stream


class StreamTests(unittest.TestCase):
    def test_schedule_and_partitions(self):
        self.assertIn("seeded", evidence.SCHEDULE)
        self.assertEqual(len(stream.ALGORITHMS), 13)
        for name, (block, width) in stream.ALGORITHMS.items():
            with self.subTest(name=name):
                cases = list(stream.cases(name))
                self.assertEqual(cases, list(stream.cases(name)))
                self.assertEqual(len(cases), 70 if name == "Blake3" else 114 if width else 108)
                lengths = set()
                for case, expected in cases:
                    lengths.add(len(case.message))
                    self.assertIn(0, case.sizes)
                    self.assertEqual(sum(case.sizes), len(case.message))
                    if name == "Blake3":
                        self.assertEqual(case.width, len(expected))
                for edge in (block, 1024 if name == "Blake3" else 2 * block):
                    self.assertTrue({edge - 1, edge, edge + 1} <= lengths)

    def test_split_dependent_mismatch_replays(self):
        case = stream.Case("Sha256", bytes(64), (0, 3, 5, 56, 0), 32)

        def fails(test):
            return sum(n > 0 for n in test.sizes) >= 2

        small = stream.minimize(case, fails)
        self.assertEqual(small.sizes, (3, 1))
        self.assertTrue(fails(small))
        with self.assertRaisesRegex(ValueError, "did not replay"):
            stream.minimize(case, lambda _: False)

    def test_control_requires_an_actual_difference(self):
        with patch.object(stream, "wolf", return_value=bytes(32)):
            with self.assertRaisesRegex(ValueError, "missed"):
                stream.padding_control(None, lambda _: bytes(32))
            stream.padding_control(None, lambda _: bytes([1]) * 32)


if __name__ == "__main__":
    unittest.main()
