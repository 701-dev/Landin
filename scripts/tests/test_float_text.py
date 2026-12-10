#!/usr/bin/env python3
"""core/text's generated float tables are what scripts/float_text.py writes.

The checked-in powers.ldn and tens.ldn are held to being the generator's
output, the table of powers of ten to Go's detailedPowersOfTen at
entries known by hand, and the generator's model of Eisel and Lemire's
step, which decimal.ldn follows line for line, to never giving a float
other than the one exact arithmetic rounds to.
"""
from fractions import Fraction
import importlib.util
from pathlib import Path
import random
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "float_text", ROOT / "scripts/float_text.py")
float_text = importlib.util.module_from_spec(spec)
spec.loader.exec_module(float_text)
big_oracle = float_text.big_oracle


def exact(significand, exponent, single):
    form = big_oracle.SINGLE if single else big_oracle.DOUBLE
    return big_oracle.float_bits(Fraction(significand) * Fraction(10) ** exponent, form)


class Tables(unittest.TestCase):
    def test_the_checked_in_tables_are_the_generators(self):
        self.assertEqual(float_text.POWERS.read_text(), float_text.powers_source())
        self.assertEqual(float_text.TENS.read_text(), float_text.tens_source())

    def test_the_powers_of_ten_are_gos(self):
        #  Go's strconv/eisel_lemire.go, the entries for 1e-342, 1e-1, 1e0,
        #  1e1 and 1e308, its low word second here.
        known = {-342: (0xeef453d6923bd65a, 0x113faa2906a13b3f),
                 -1: (0xcccccccccccccccc, 0xcccccccccccccccc),
                 0: (0x8000000000000000, 0x0000000000000000),
                 1: (0xa000000000000000, 0x0000000000000000),
                 308: (0x8e679c2f5e44ff8f, 0x570f09eaa7ea7648)}
        words = float_text.ten_powers()
        for exponent, (high, low) in known.items():
            at = 2 * (exponent - float_text.LEAST_TEN)
            self.assertEqual((words[at], words[at + 1]), (high, low), exponent)
        self.assertEqual(len(words),
                         2 * (float_text.GREATEST_TEN - float_text.LEAST_TEN + 1))


class EiselLemire(unittest.TestCase):
    def test_a_decided_float_is_the_exact_one(self):
        draw = random.Random(107)
        decided = 0
        for index in range(6000):
            single = index % 3 == 0
            count = draw.randrange(1, 20)
            significand = draw.randrange(10 ** (count - 1), 10 ** count)
            exponent = draw.randrange(-64, 39) if single \
                else draw.randrange(float_text.LEAST_TEN, float_text.GREATEST_TEN + 1)
            got = float_text.eisel_lemire(significand, exponent, single)
            if got is not None:
                decided += 1
                self.assertEqual(got, exact(significand, exponent, single),
                                 (significand, exponent, single))
        self.assertGreater(decided, 5000)

    def test_a_halfway_point_is_left_to_the_exact_path(self):
        #  2^53 + 1 lies halfway between two f64s and 2^24 + 1 between two
        #  f32s; the step cannot tell a tie from a value just past it.
        self.assertIsNone(float_text.eisel_lemire(2 ** 53 + 1, 0))
        self.assertIsNone(float_text.eisel_lemire(2 ** 24 + 1, 0, single=True))
        self.assertEqual(float_text.eisel_lemire(2 ** 53 + 2, 0),
                         exact(2 ** 53 + 2, 0, False))

    def test_subnormals_and_overflow_are_left_to_the_exact_path(self):
        self.assertIsNone(float_text.eisel_lemire(5, -324))
        self.assertIsNone(float_text.eisel_lemire(2, 308))
        self.assertIsNone(float_text.eisel_lemire(1, -45, single=True))
        self.assertIsNone(float_text.eisel_lemire(4, 38, single=True))
        self.assertEqual(float_text.eisel_lemire(17976931348623157, 292),
                         exact(17976931348623157, 292, False))


if __name__ == "__main__":
    unittest.main()
