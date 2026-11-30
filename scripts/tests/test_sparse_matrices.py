"""sparse_matrices.py's reading of Matrix Market files and its modules."""

import gzip
import hashlib
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sparse_matrices  # noqa: E402

SYMMETRIC = """%%MatrixMarket matrix coordinate real symmetric
% a comment
3 3 4
1 1 4.0
2 1 -1e-05
2 2 2.5e+16
3 3 3
"""


def archive(name, text):
    """A gzipped tar holding NAME/NAME.mtx, as the collection serves one."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:") as tar:
        data = text.encode("ascii")
        member = tarfile.TarInfo("%s/%s.mtx" % (name, name))
        member.size = len(data)
        tar.addfile(member, io.BytesIO(data))
    return gzip.compress(raw.getvalue())


class Reading(unittest.TestCase):
    def test_a_symmetric_file_gives_its_lower_triangle_from_zero(self):
        order, symmetric, triplets = sparse_matrices.parse(SYMMETRIC, "tiny")
        self.assertEqual((order, symmetric), (3, True))
        self.assertEqual(triplets, [(0, 0, 4.0), (1, 0, -1e-05), (1, 1, 2.5e16),
                                    (2, 2, 3.0)])

    def test_an_entry_above_a_symmetric_diagonal_is_refused(self):
        with self.assertRaisesRegex(sparse_matrices.MatrixError, "lower triangle"):
            sparse_matrices.parse(SYMMETRIC.replace("2 1 -1e-05", "1 2 -1e-05"), "tiny")

    def test_a_pattern_or_complex_file_is_refused(self):
        with self.assertRaisesRegex(sparse_matrices.MatrixError, "not a real"):
            sparse_matrices.parse(SYMMETRIC.replace("real", "complex"), "tiny")

    def test_the_archive_is_read_by_its_pinned_hash(self):
        data = archive("tiny", SYMMETRIC)
        with tempfile.TemporaryDirectory() as cache:
            path = Path(cache) / "HB-tiny.tar.gz"
            path.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            self.assertEqual(sparse_matrices.verified(path, digest), data)
            with self.assertRaisesRegex(sparse_matrices.MatrixError, "not the pinned"):
                sparse_matrices.verified(path, "0" * 64)
        self.assertEqual(sparse_matrices.market_text(data, "tiny"), SYMMETRIC)


class Writing(unittest.TestCase):
    def test_floats_are_landin_literals_that_read_back(self):
        for value, text in ((4.0, "4.0"), (-1e-05, "-1.0e-5"), (2.5e16, "2.5e16"),
                            (2832268.51852, "2832268.51852")):
            self.assertEqual(sparse_matrices.literal(value), text)

    def test_the_module_names_its_source_and_keeps_lines_short(self):
        order, symmetric, triplets = sparse_matrices.parse(SYMMETRIC, "tiny")
        text = sparse_matrices.render("HB", "tiny", "ab" * 32, order, symmetric,
                                      triplets * 30)
        self.assertIn("https://sparse.tamu.edu/MM/HB/tiny.tar.gz", text)
        self.assertIn("public rows: [120]usize = [", text)
        self.assertIn("public symmetric: bool = true", text)
        self.assertTrue(all(len(line) <= 100 for line in text.splitlines()))

    def test_every_pinned_matrix_has_its_module(self):
        for group, name, _ in sparse_matrices.MATRICES:
            module = sparse_matrices.OUT / sparse_matrices.module_name(group, name)
            self.assertTrue((module / "matrix.ldn").is_file(), module)


if __name__ == "__main__":
    unittest.main()
