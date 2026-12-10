"""big_oracle.py's reading of each width's constants, its layout of the
32-bit tables, and its numerators that add the divisor back."""

import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import big_oracle  # noqa: E402

SOURCE = '''\
fixed if compiler.os == freestanding then
    other: usize = 1
else
    fixed if compiler.word_size == 64 then
        split_from: usize = 8
    else
        split_from: usize = 16
    end if
    shared: usize = 3
end if

fixed if compiler.word_size <> 64 then
    chunk: u32 = 9
    routine: () -> none =
        if true then
            x := 1
        else
            x := 2
        end if
    end routine
else
    chunk: u64 = 0x13
end if
'''


class Constants(unittest.TestCase):
    def read(self, name, width):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'limbs.ldn').write_text(SOURCE, encoding='utf-8')
            with mock.patch.object(big_oracle, 'ROOT', Path(root)):
                return width.constant('limbs.ldn', name)

    def test_each_width_reads_its_own_arm(self):
        self.assertEqual(self.read('split_from', big_oracle.W64), 8)
        self.assertEqual(self.read('split_from', big_oracle.W32), 16)

    def test_an_else_inside_a_routine_flips_no_arm(self):
        self.assertEqual(self.read('chunk', big_oracle.W32), 9)
        self.assertEqual(self.read('chunk', big_oracle.W64), 0x13)

    def test_an_arm_on_anything_else_is_taken(self):
        self.assertEqual(self.read('shared', big_oracle.W64), 3)

    def test_a_missing_constant_is_refused(self):
        with self.assertRaisesRegex(big_oracle.Failure, 'no missing for 64-bit'):
            self.read('missing', big_oracle.W64)

    def test_the_library_has_a_threshold_for_each_width(self):
        for width in big_oracle.WIDTHS:
            karatsuba, toom = width.thresholds()
            self.assertLess(0, karatsuba)
            self.assertLess(karatsuba, toom)


class Layout(unittest.TestCase):
    def test_a_32_bit_table_in_its_arm_keeps_the_lines_after_it(self):
        draw = random.Random(5)
        for count in (40, 97, 600, 1995):
            words = [draw.getrandbits(32) for _ in range(count)]
            alone = big_oracle.landin_array('cases', words)
            armed = big_oracle.arm_32(big_oracle.table_32('cases', words, 'limbs.limb', 2))
            self.assertEqual(alone.count('\n'), armed.count('\n'), count)
            self.assertEqual(
                [int(x, 16) for x in armed.split('= [')[1].replace(']', '').replace(
                    'end if', '').replace(',', ' ').split()], words)

    def test_too_few_words_for_the_lines_are_refused(self):
        with self.assertRaises(big_oracle.Failure):
            big_oracle.table_32('cases', [1, 2], 'u32', 2)


class AddBack(unittest.TestCase):
    def test_every_numerator_adds_back(self):
        big_oracle.check_add_back()

    def test_a_quotient_estimated_exactly_adds_nothing_back(self):
        self.assertEqual(big_oracle.add_backs([0, 0, 1], [0, 1], big_oracle.W64), [])


class Draws(unittest.TestCase):
    def test_a_64_bit_limb_is_a_whole_draw(self):
        source = big_oracle.Generator(3)
        whole = big_oracle.Generator(3).next()
        self.assertEqual(big_oracle.draw_limb(source, big_oracle.W64), whole)
        self.assertEqual(big_oracle.draw_limb(big_oracle.Generator(3), big_oracle.W32),
                         whole >> 32)


if __name__ == '__main__':
    unittest.main()
