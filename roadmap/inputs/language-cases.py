"""Executable examples for language-design.md. No compiler or host ABI assumed."""

from fractions import Fraction
from itertools import product
from math import copysign, frexp, isinf, isnan, ldexp
from struct import pack
import unittest


def checked(n, bits, signed=False):
    low = -(1 << (bits - 1)) if signed else 0
    if not low <= n < low + (1 << bits):
        raise OverflowError(n)
    return n


def narrow(x, kind):
    if kind == "f16":
        return 0x7e00 if isnan(x) else int.from_bytes(pack(">e", x), "big")
    if kind != "bf16":
        raise TypeError(kind)
    if isnan(x):
        return 0x7fc0
    sign = 0x8000 if copysign(1, x) < 0 else 0
    if x == 0:
        return sign
    if isinf(x):
        return sign | 0x7f80
    # Round in units of the destination spacing, without a binary32 step.
    exponent = max(-126, frexp(x)[1] - 1)
    bits = ((exponent + 126) << 7) + round(ldexp(abs(x), 7 - exponent))
    if bits >= 0x7f80:
        raise OverflowError(x)
    return sign | bits


def add(a, b):
    if a[1:] != b[1:]:
        raise TypeError("incompatible radix or scale")
    return (checked(a[0] + b[0], 64, True), *a[1:])


def load(data, mask, lanes):
    if len(mask) != lanes:
        raise TypeError("mask shape")
    return [data[i] if active else 0 for i, active in enumerate(mask)]


def offsets(length, start, shape, strides, bits=32):
    """Enumerate small examples after validating extrema in target isize."""
    if len(shape) != len(strides):
        raise TypeError("rank")
    for n in shape:
        checked(n, bits)
    for s in strides:
        checked(s, bits, True)
    low = high = checked(start, bits, True)
    if 0 in shape:
        if not 0 <= start <= length:
            raise IndexError(start)
        return []
    for n, s in zip(shape, strides):
        delta = checked((n - 1) * s, bits, True)
        low = checked(low + min(delta, 0), bits, True)
        high = checked(high + max(delta, 0), bits, True)
    if low < 0 or high >= length:
        raise IndexError((low, high))
    return [start + sum(i * s for i, s in zip(index, strides))
            for index in product(*map(range, shape))]


def coverage(paths, arms):
    remaining = set(paths)
    for arm in arms:
        selected = {p for p in paths if p[:len(arm)] == arm}
        if not selected or not selected <= remaining:
            raise ValueError("unknown or overlapping arm")
        remaining -= selected
    if remaining:
        raise ValueError("missing " + repr(sorted(remaining)))


def update_point(subject):
    tag, payload = subject()
    if tag == "spot":
        point, weight = payload
        point["x"] += weight


def check_join(paths, consumed, restored):
    for path in paths:
        if path in consumed and path not in restored:
            raise ValueError(f"read after sink on {path}")


def read_row(step, column):
    if step == "busy":
        raise RuntimeError("busy")
    if step == "end":
        return ("absent",)
    return ("some", ("absent",) if column is None else ("some", column))


class Candidates(unittest.TestCase):
    def test_wide(self):
        top = (1 << 128) - 1
        self.assertEqual(checked(((1 << 64) - 1) ** 2, 128), top - (1 << 65) + 2)
        self.assertEqual((top + 1) & top, 0)
        self.assertEqual(checked(-2**127, 128, True), -2**127)
        for n, width, signed in [(top + 1, 128, False), (2**127, 128, True),
                                 (top, 64, False)]:
            self.assertRaises(OverflowError, checked, n, width, signed)

    def test_reduced(self):
        for kind, precision, tiny in [("f16", 11, -24), ("bf16", 8, -133)]:
            one = narrow(1, kind)
            self.assertEqual(narrow(1 + 2**-precision, kind), one)
            self.assertEqual(narrow(1 + 3 * 2**-precision, kind), one + 2)
            self.assertEqual(narrow(2**tiny, kind), 1)
            self.assertEqual(narrow(-0.0, kind), 0x8000)
            self.assertEqual(narrow(1 + 2**-precision + 2**-52, kind), one + 1)
        self.assertEqual(narrow(-float("nan"), "f16"), 0x7e00)
        self.assertRaises(OverflowError, narrow, float.fromhex("0x1.ffp127"), "bf16")
        self.assertEqual(narrow(float("nan"), "bf16"), 0x7fc0)
        self.assertRaises(OverflowError, narrow, 65536.0, "f16")

    def test_scales(self):
        self.assertEqual(add((125, 10, 2), (25, 10, 2)), (150, 10, 2))
        self.assertEqual(round(Fraction(1005, 1000) * 100), 100)
        self.assertEqual(round(Fraction(-3, 8) * 4), -2)
        self.assertRaises(TypeError, add, (125, 10, 2), (25, 10, 3))
        self.assertRaises(OverflowError, add, (2**63 - 1, 2, 8), (1, 2, 8))

    def test_lanes(self):
        tail = load([4, 5], [True, True, False, False], 4)
        self.assertEqual(tail, [4, 5, 0, 0])
        self.assertEqual(sum(tail), 9)
        self.assertRaises(IndexError, load, [4, 5], [True] * 4, 4)
        self.assertRaises(TypeError, load, [4, 5], [True] * 2, 4)

    def test_views(self):
        self.assertEqual(offsets(6, 0, (3, 2), (1, 3)), [0, 3, 1, 4, 2, 5])
        self.assertEqual(offsets(6, 5, (2, 2), (-3, -1)), [5, 4, 2, 1])
        self.assertEqual(offsets(6, 6, (0, 4), (1, 2**30)), [])
        self.assertRaises(OverflowError, offsets, 6, 0, (4,), (2**30,))
        self.assertRaises(IndexError, offsets, 6, 0, (2,), (-1,))

    def test_patterns(self):
        paths = [("leaf",), ("branch", "left"), ("branch", "right")]
        point = {"x": 1, "y": 2}
        calls = iter([("spot", (point, 3))])
        update_point(lambda: next(calls))
        self.assertEqual(point, {"x": 4, "y": 2})
        check_join(paths, paths[1:], paths[1:])
        self.assertRaisesRegex(ValueError, "sink.*right", check_join,
                               paths, paths[1:], paths[1:2])
        coverage(paths, paths)
        coverage(paths, [("leaf",), ("branch",)])
        self.assertRaisesRegex(ValueError, "missing.*right", coverage, paths, paths[:2])
        self.assertRaisesRegex(ValueError, "overlap", coverage, paths,
                               [("branch",), ("branch", "left")])

    def test_optional(self):
        self.assertEqual(read_row("end", None), ("absent",))
        self.assertEqual(read_row("row", None), ("some", ("absent",)))
        self.assertEqual(read_row("row", 0), ("some", ("some", 0)))
        self.assertRaisesRegex(RuntimeError, "busy", read_row, "busy", None)
        paths = [("absent",), ("some", "absent"), ("some", "some")]
        self.assertRaisesRegex(ValueError, "missing.*absent", coverage, paths, paths[::2])


if __name__ == "__main__":
    unittest.main()
