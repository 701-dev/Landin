"""geometry_measure.py's rewriting of the geometry fixtures it measures."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import geometry_measure  # noqa: E402


class Rewriting(unittest.TestCase):
    def fixtures(self) -> list[Path]:
        found = sorted(geometry_measure.FIXTURES.glob("geometry-*/main.ldn"))
        self.assertTrue(found, "no geometry-* fixtures")
        return found

    def test_every_fixture_rewrites(self) -> None:
        for path in self.fixtures():
            with self.subTest(fixture=path.parent.name):
                source = path.read_text(encoding="utf-8")
                text, names = geometry_measure.program(source, 1234)
                self.assertIn("count: usize = 1234\n", text)
                self.assertNotIn("compiler.os == freestanding", text)
                self.assertIn("io.format(out,", text)
                width = "f32" if path.parent.name.endswith("-f32") else "f64"
                self.assertIn(f"run(item: {width}, eps: ", text)
                self.assertIn(f"bits: usize = {width[1:]}", text)
                self.assertTrue(text.startswith("import core/io\nimport hosted/blocking\n"))
                self.assertEqual(sorted(names), list(range(len(names))))
                self.assertGreater(len(names), 0)

    def test_a_source_without_its_blocks_is_refused(self) -> None:
        with self.assertRaises(SystemExit):
            geometry_measure.program("public main: () -> (code: i32) =\nend main\n", 10)


if __name__ == "__main__":
    unittest.main()
