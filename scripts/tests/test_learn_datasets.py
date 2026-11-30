"""learn_datasets.py's reading of UCI archives and its modules."""

import hashlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import learn_datasets  # noqa: E402

TINY = """5.1,3.5,1.4,0.2,Iris-setosa
7.0,3.2,4.7,1.4,Iris-versicolor

6.3,3.3,6.0,2.5,Iris-virginica
"""

#  A dataset shaped as the Iris entry, read from a tiny archive.
SPEC = ('iris', '53/iris.zip', 'ab' * 32, 'bezdekIris.data', ',', 4, None, (),
        ('Iris-setosa', 'Iris-versicolor', 'Iris-virginica'))


def archive(member, text):
    """A zip holding MEMBER, as the repository serves one."""
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, 'w') as out:
        out.writestr(member, text)
    return raw.getvalue()


class Reading(unittest.TestCase):
    def test_classes_count_from_zero_in_the_listed_order(self):
        features, labels, targets = learn_datasets.parse(archive('bezdekIris.data', TINY),
                                                         SPEC)
        self.assertEqual(features, [[5.1, 3.5, 1.4, 0.2], [7.0, 3.2, 4.7, 1.4],
                                    [6.3, 3.3, 6.0, 2.5]])
        self.assertEqual(labels, [0, 1, 2])
        self.assertIsNone(targets)

    def test_an_unknown_class_or_a_short_line_is_refused(self):
        with self.assertRaisesRegex(learn_datasets.DatasetError, 'not one of'):
            learn_datasets.parse(archive('bezdekIris.data', TINY.replace('setosa', 'x')),
                                 SPEC)
        with self.assertRaisesRegex(learn_datasets.DatasetError, 'fields'):
            learn_datasets.parse(archive('bezdekIris.data', TINY + '1.0,2.0\n'), SPEC)

    def test_a_target_column_and_a_left_out_column(self):
        spec = ('zoo', 'x', 'ab' * 32, 'zoo.data', ',', None, 3, (0,), None)
        features, labels, targets = learn_datasets.parse(
            archive('zoo.data', 'a,1,2,3.5\nb,4,5,6.5\n'), spec)
        self.assertEqual((features, labels, targets), ([[1.0, 2.0], [4.0, 5.0]], None,
                                                       [3.5, 6.5]))

    def test_the_archive_is_read_by_its_pinned_hash(self):
        data = archive('bezdekIris.data', TINY)
        with tempfile.TemporaryDirectory() as cache:
            path = Path(cache) / 'iris.zip'
            path.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            self.assertEqual(learn_datasets.verified(path, digest), data)
            with self.assertRaisesRegex(learn_datasets.DatasetError, 'not the pinned'):
                learn_datasets.verified(path, '0' * 64)


class Writing(unittest.TestCase):
    def test_the_module_names_its_source_and_keeps_lines_short(self):
        features, labels, targets = learn_datasets.parse(archive('bezdekIris.data', TINY),
                                                         SPEC)
        text = learn_datasets.render(SPEC, features * 30, labels * 30, targets)
        self.assertIn('https://archive.ics.uci.edu/static/public/53/iris.zip', text)
        self.assertIn('public features: [360]f64 = [', text)
        self.assertIn('public labels: [90]usize = [', text)
        self.assertIn('public classes: usize = 3', text)
        self.assertTrue(all(len(line) <= 100 for line in text.splitlines()))

    def test_every_pinned_dataset_has_its_module(self):
        for spec in learn_datasets.DATASETS:
            name = spec[0]
            self.assertTrue((learn_datasets.OUT / name / ('%s.ldn' % name)).is_file(), name)


if __name__ == '__main__':
    unittest.main()
