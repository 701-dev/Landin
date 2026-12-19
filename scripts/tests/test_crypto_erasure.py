"""scripts/crypto/erasure.py: the scan's patterns, fixtures and report."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.crypto import erasure  # noqa: E402


class References(unittest.TestCase):
    """The patterns come from reference code the library does not share."""

    def test_sha2_chains_end_in_the_digest(self):
        message = erasure.secret("test", 200)
        for wide, digest in ((False, hashlib.sha256), (True, hashlib.sha512)):
            chains, out = erasure.sha2_chain(message, wide)
            self.assertEqual(out, digest(message).digest())
            self.assertEqual(erasure.be_words64(out) if wide else erasure.be_words32(out),
                             chains[-1])

    def test_the_sponge_matches_hashlib_and_records_each_permutation(self):
        message = erasure.secret("sponge", 300)
        trace, out = erasure.sponge(message, 136, 0x06, 32)
        self.assertEqual(out, hashlib.sha3_256(message).digest())
        self.assertEqual(len(trace), 2 * 3)
        self.assertEqual([len(t) for t in trace], [200, 40] * 3)

    def test_blake3_records_every_compression(self):
        trace, out = erasure.blake3(b"", 32)
        self.assertEqual(out.hex(),
                         "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262")
        self.assertEqual(len(trace), 1)
        # Two chunks: sixteen blocks, then two, then the root parent.
        self.assertEqual(len(erasure.blake3(bytes(1100), 32)[0]), 16 + 2 + 1)

    def test_hmac_patterns_carry_every_chaining_state_and_label(self):
        key, message = erasure.secret("k", 32), erasure.secret("m", 150)
        found, tag = erasure.hmac_secrets(key, message, False)
        labels = [label for label, _ in found]
        self.assertEqual(len(labels), len(set(labels)))
        # Three blocks of inner input: the keyed pad and two of the message.
        self.assertEqual(sum("after message block" in label for label in labels), 3)
        self.assertEqual(dict(found)["tag"], tag)

    def test_x25519_is_rfc_7748(self):
        scalar = bytes.fromhex("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4")
        u = bytes.fromhex("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")
        self.assertEqual(erasure.x25519(scalar, u).hex(),
                         "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552")


class Fixtures(unittest.TestCase):
    def test_the_fixtures_are_what_the_generator_writes(self):
        self.assertEqual(erasure.check(None), 0)

    def test_every_family_has_a_control_and_one_fixture_per_target_set(self):
        names = [f.name for f in erasure.families()]
        self.assertEqual(len(names), len(set(names)))
        for family in erasure.families():
            text = erasure.generate(family)
            self.assertIn("return when probe(0) <> 100", text)
            self.assertIn(f"window: usize = {erasure.WINDOW}\n", text)
            for entry in family.entries:
                self.assertTrue(entry.patterns, entry.name)
            report = erasure.generate(family, report=True)
            self.assertIn(f"window: usize = {erasure.REPORT_WINDOW}\n", report)

    def test_a_pattern_shorter_than_the_window_is_dropped(self):
        entry = erasure.Entry("x", "", [("short", bytes(erasure.WINDOW - 1)),
                                        ("long", bytes(erasure.WINDOW))])
        self.assertEqual([label for label, _ in entry.patterns], ["long"])


class Report(unittest.TestCase):
    """The report counts a control only as a contiguous copy in the region."""

    def run_report(self, rows):
        family = erasure.Family("only", "Only", [erasure.Entry("e", "", [])])
        args = types.SimpleNamespace(refine=None, target=["linux-x86-64"], all=False)
        with mock.patch.object(erasure, "families", return_value=[family]), \
                mock.patch.object(erasure, "report_rows", return_value=rows), \
                mock.patch("sys.stdout"):
            return erasure.report(args)

    def test_a_copy_passes(self):
        self.assertEqual(self.run_report(
            [("control", "control key", "copy in the region, 32 bytes from 90 below its top")]), 0)

    def test_a_control_that_reached_the_floor_fails(self):
        self.assertEqual(self.run_report(
            [("control", "-", "reached the bottom of the region")]), 1)

    def test_a_control_seen_only_as_a_spilled_word_fails(self):
        self.assertEqual(self.run_report(
            [("control", "control key", "spilled word in the region, 8 bytes from 90 below")]), 1)


@unittest.skipUnless(os.environ.get("LANDIN_REFINE"), "needs LANDIN_REFINE")
class Compiled(unittest.TestCase):
    """With a compiler: the control is found and the x25519 family is clean."""

    def test_the_report_finds_the_control_and_nothing_else(self):
        refine = Path(os.environ["LANDIN_REFINE"])
        family = next(f for f in erasure.families() if f.name == "x25519")
        with tempfile.TemporaryDirectory() as work:
            rows = erasure.report_rows(refine, family, "linux-x86-64", "size/auto", work)
        self.assertTrue(any(r[0] == "control" and r[2].startswith("copy") for r in rows))
        self.assertFalse([r for r in rows if r[0] != "control"
                          and not r[2].startswith("spilled")])


if __name__ == "__main__":
    unittest.main()
