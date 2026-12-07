"""scripts/library_roots.py reads the library's roots from the compiler's
own table, so the scripts name no root the compiler does not, and a new
root is one row there."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import library_roots  # noqa: E402

FOUR = """package Landin.Library_Roots is
   Core_Name     : aliased constant String := "core";
   Hosted_Name   : aliased constant String := "hosted";
   Platform_Name : aliased constant String := "platform";
   Numeric_Name  : aliased constant String := "numeric";
   Rows : constant array (Positive range <>) of Row :=
     [(Core_Name'Access,     Everywhere),
      (Hosted_Name'Access,   Hosted),
      (Platform_Name'Access, Scoped),
      (Numeric_Name'Access,  Everywhere)];
end Landin.Library_Roots;
"""


class LibraryRootsTest(unittest.TestCase):
    def test_the_compiler_table_gives_the_five_roots(self):
        self.assertEqual(library_roots.rows(),
                         [("core", "Everywhere"), ("hosted", "Hosted"),
                          ("platform", "Scoped"), ("numeric", "Everywhere"),
                          ("strings", "Everywhere")])
        self.assertEqual(library_roots.ROOTS,
                         ("core", "hosted", "platform", "numeric", "strings"))

    def test_a_fourth_root_is_one_row(self):
        with tempfile.TemporaryDirectory() as scratch:
            table = Path(scratch) / "roots.ads"
            table.write_text(FOUR)
            rows = library_roots.rows(table)
        self.assertEqual(rows[-1], ("numeric", "Everywhere"))
        self.assertEqual(
            library_roots.listed("or", tuple(name for name, _ in rows)),
            "core, hosted, platform or numeric")

    def test_a_row_naming_an_undeclared_constant_is_refused(self):
        with tempfile.TemporaryDirectory() as scratch:
            table = Path(scratch) / "roots.ads"
            table.write_text(FOUR.replace(
                '   Numeric_Name  : aliased constant String := "numeric";\n',
                ""))
            with self.assertRaisesRegex(ValueError, "Numeric_Name"):
                library_roots.rows(table)

    def test_the_lane_scripts_name_the_same_roots(self):
        #  A lane bundle carries lane_refine.py without the compiler's
        #  table, so it names the roots itself.
        import lane_refine
        self.assertEqual(lane_refine.ROOTS, library_roots.listed())

    def test_the_prose_list_matches_the_compiler_messages(self):
        self.assertEqual(library_roots.listed(),
                         "core, hosted, platform, numeric and strings")
        self.assertEqual(library_roots.listed("or"),
                         "core, hosted, platform, numeric or strings")


if __name__ == "__main__":
    unittest.main()
