"""Offline checks for the Curve25519 field model and native vector runner."""
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.crypto import curve, field, field_text


class FieldTests(unittest.TestCase):
    def test_source_translation(self):
        # Gate the correspondence even on hosts without Z3.
        actual = field.constants(field.SOURCE)
        self.assertEqual(actual, dict(fold=19, test=19, select=19))
        with tempfile.TemporaryDirectory() as work:
            source = Path(work, "field.ldn")
            text = field.SOURCE.read_text()
            source.write_text(text.replace("cross >> 13", "cross >> 14"))
            with self.assertRaisesRegex(ValueError, "arithmetic changed"):
                field.constants(source)
            source.write_text(text.replace("fold +% 19", "fold +% 18"))
            self.assertEqual(field.constants(source)["test"], 18)

    def test_generated_blocks(self):
        # The source holds exactly the generator's blocks, and a changed
        # block is refused until its digest, after review, is updated.
        text = field.SOURCE.read_text()
        self.assertEqual(field_text.regenerate(text), text)
        rows = field_text.PARTS["ROW_HALVES"]
        with patch.dict(field_text.PARTS, ROW_HALVES=rows[:-1] + ["row.val[10] = 0"]):
            with self.assertRaisesRegex(ValueError, "generated blocks \\['ROW_HALVES'\\] changed"):
                field.constants(field.SOURCE)

    def test_comb_entries(self):
        # Reconstruct the three cached affine points from the RFC 8032
        # base point, independently of the extended-coordinate kernels.
        p = 2**255 - 19
        d = -121665 * pow(121666, -1, p) % p
        base = (15112221349535400772501151409588531511454012693041857206046113283949847762202,
                4 * pow(5, -1, p) % p)

        def add(a, b):
            x, y = a
            u, v = b
            t = d*x*y*u*v
            return ((x*v+y*u)*pow(1+t, -1, p) % p, (y*v+x*u)*pow(1-t, -1, p) % p)

        high = base
        for _ in range(128):
            high = add(high, high)
        text = field.SOURCE.with_name("ed.ldn").read_text()
        for i, (x, y) in enumerate((base, high, add(base, high)), 1):
            for name, value in (("minus", y-x), ("plus", y+x), ("product", 2*d*x*y)):
                rows = re.findall(rf"ed_comb_{name}_{i}: \[fe_count\]fe_word = \[([^]]+)\]", text)
                self.assertEqual(len(rows), 2)
                for n, row in zip((5, 10), rows):
                    offsets = [(255*j+n-1)//n for j in range(n+1)]
                    self.assertEqual(list(map(int, row.split(","))),
                                     [(value % p >> a) & ((1 << (b-a))-1)
                                      for a, b in zip(offsets, offsets[1:])])

    def test_teeth_entries(self):
        # Reconstruct firmware's eight signed comb entries (D7944):
        # entry e is [2^192]B plus or minus [2^(64t)]B for t = 0, 1, 2,
        # plus where bit t of e is set, as y-x, y+x and 2dxy in ten
        # 26/25-bit digits.
        p = 2**255 - 19
        d = -121665 * pow(121666, -1, p) % p
        base = (15112221349535400772501151409588531511454012693041857206046113283949847762202,
                4 * pow(5, -1, p) % p)

        def add(a, b):
            x, y = a
            u, v = b
            t = d*x*y*u*v
            return ((x*v+y*u)*pow(1+t, -1, p) % p, (y*v+x*u)*pow(1-t, -1, p) % p)

        teeth = [base]
        for _ in range(3):
            point = teeth[-1]
            for _ in range(64):
                point = add(point, point)
            teeth.append(point)
        text = field.SOURCE.with_name("ed.ldn").read_text()
        table = re.findall(r"ed_teeth: \[240\]u32 = \[([^]]+)\]", text)
        self.assertEqual(len(table), 1)
        digits = list(map(int, table[0].replace("\n", " ").split(",")))
        offsets = [(255*j+9)//10 for j in range(11)]
        expected = []
        for entry in range(8):
            x, y = teeth[3]
            for t in range(3):
                u, v = teeth[t]
                (x, y) = add((x, y), (u, v) if entry >> t & 1 else (-u % p, v))
            for value in (y-x, y+x, 2*d*x*y):
                expected += [(value % p >> a) & ((1 << (b-a))-1)
                             for a, b in zip(offsets, offsets[1:])]
        self.assertEqual(digits, expected)


class CurveTests(unittest.TestCase):
    def setUp(self):
        with patch.object(curve.c, "CDLL"):
            self.candidate = curve.Candidate(Path("test.so"))

    def test_buffers(self):
        def modify(seed, output):
            seed[0] = 0

        def overrun(seed, output):
            output[32] = 0

        for call, reason in ((modify, "modified input"), (overrun, "write past output")):
            self.candidate.lib.candidate_ed_public.side_effect = call
            with self.assertRaisesRegex(ValueError, reason):
                self.candidate.public(curve.BASE)

    def test_exchange_status(self):
        for result, status in ((bytes(32), 0), (curve.BASE, 1), (curve.BASE, -1)):
            def bad(scalar, peer, out):
                out[:32] = result
                return status

            self.candidate.lib.candidate_x25519.side_effect = bad
            with self.assertRaisesRegex(ValueError, "wrong X25519 status"):
                self.candidate.exchange(curve.BASE, curve.BASE)

    def test_verifier_receives_malformed_lengths(self):
        verify = self.candidate.lib.candidate_ed_verify
        verify.return_value = 1
        for size in (0, 63, 65, 96):
            self.assertFalse(self.candidate.verify(curve.BASE, b"", bytes(size)))
            self.assertEqual(verify.call_args.args[2::2], (0, size))
        verify.return_value = -1
        with self.assertRaisesRegex(ValueError, "wrong Ed25519 status"):
            self.candidate.verify(curve.BASE, b"", bytes(64))

    def test_chain_state(self):
        first = bytes.fromhex(curve.ITERATIONS[1])
        impl = Mock()
        impl.exchange.side_effect = [first, b"a" * 32, b"b" * 32]
        end = curve.chain(impl, (curve.BASE, curve.BASE), 0, 3)
        self.assertEqual(end, (b"b" * 32, b"a" * 32))
        impl.exchange.assert_called_with(b"a" * 32, first)
        impl.exchange.side_effect = [bytes(32)]
        with self.assertRaisesRegex(ValueError, "iteration 1000000"):
            curve.chain(impl, end, 999_999, 1_000_000)

    def test_file_pins(self):
        with tempfile.TemporaryDirectory() as work:
            for name in curve.DIGESTS:
                Path(work, name).write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "expected pinned"):
                    list(curve.cases(Path(work), name))


if __name__ == "__main__":
    unittest.main()
