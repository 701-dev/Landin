"""Offline checks for the Curve25519 field model and native vector runner."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.crypto import curve, field


class FieldTests(unittest.TestCase):
    def test_source_translation(self):
        # Gate the correspondence even on hosts without Z3.
        actual = field.constants(field.SOURCE)
        self.assertEqual(actual, dict(first=65498, rest=65534, high=19,
                                      fold=19, test=19, select=19, rounds=249))
        with tempfile.TemporaryDirectory() as work:
            source = Path(work, "field.ldn")
            text = field.SOURCE.read_text()
            source.write_text(text.replace("product >> 15", "product >> 14"))
            with self.assertRaisesRegex(ValueError, "arithmetic changed"):
                field.constants(source)
            source.write_text(text.replace("fold +% 19", "fold +% 18"))
            self.assertEqual(field.constants(source)["test"], 18)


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
