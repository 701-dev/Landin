"""Offline controls for the differential and known-answer runners."""
import hashlib
import unittest

if __package__:
    from . import reference, vectors
else:
    import reference
    import vectors


def sha256(message):
    return hashlib.sha256(message).digest()


class RunnerTests(unittest.TestCase):
    def test_digest_difference(self):
        def changed(message):
            digest = sha256(message)
            return bytes([digest[0] ^ 1]) + digest[1:]

        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            reference.differential(sha256, changed)
        with self.assertRaisesRegex(ValueError, "NIST SHA-256 mismatch"):
            vectors.run_nist(vectors.NIST, changed)

    def test_verify_both_verdicts(self):
        for verdict, case in ((True, 28), (False, 1)):
            with self.subTest(verdict=verdict):
                with self.assertRaisesRegex(ValueError, f"tcId {case}$"):
                    vectors.run_wycheproof(vectors.WYCHEPROOF, lambda *_: verdict)

    def test_incomplete_files(self):
        with self.assertRaisesRegex(ValueError, "case 2"):
            vectors.run_nist(vectors.NIST[:-9], sha256)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            vectors.run_wycheproof(
                {**vectors.WYCHEPROOF, "numberOfTests": 3}, vectors.verify_control
            )

    def test_controls(self):
        self.assertEqual(vectors.run_nist(vectors.NIST, sha256), 2)
        self.assertEqual(vectors.run_wycheproof(vectors.WYCHEPROOF, vectors.verify_control), 2)


if __name__ == "__main__":
    unittest.main()
