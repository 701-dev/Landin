#!/usr/bin/env python3
"""strings/unicode's tables are the pinned Unicode Character Database's own.

scripts/unicode_tables.py reads the database out of a pinned UCD.zip and
writes strings/unicode/tables.ldn and the unicode-* fixtures' programs.  These
cases run it on a small database of their own, so what it reads, how it
lays a table out and what it refuses are held without the 9 MB archive;
and they hold the checked-in tables.ldn to the pin and to being its own
rendering.  When the pinned archive is in the inputs cache, as
`unicode_tables.py --fetch` leaves it, they also hold every generated file
to being exactly what the archive gives.
"""
import hashlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location(
    "unicode_tables", ROOT / "scripts/unicode_tables.py")
unicode_tables = importlib.util.module_from_spec(spec)
spec.loader.exec_module(unicode_tables)

UNICODE_DATA = """\
0041;LATIN CAPITAL LETTER A;Lu;0;L;;;;;N;;;;0061;
0061;LATIN SMALL LETTER A;Ll;0;L;;;;;N;;;0041;;0041
00C0;LATIN CAPITAL LETTER A WITH GRAVE;Lu;0;L;0041 0300;;;;N;;;;00E0;
00DF;LATIN SMALL LETTER SHARP S;Ll;0;L;;;;;N;;;;;
00E0;LATIN SMALL LETTER A WITH GRAVE;Ll;0;L;0061 0300;;;;N;;;00C0;;00C0
0300;COMBINING GRAVE ACCENT;Mn;230;NSM;;;;;N;;;;;
0340;COMBINING GRAVE TONE MARK;Mn;230;NSM;0300;;;;N;;;;;
0316;COMBINING GRAVE ACCENT BELOW;Mn;220;NSM;;;;;N;;;;;
2460;CIRCLED DIGIT ONE;No;0;L;<circle> 0031;;1;1;N;;;;;
0031;DIGIT ONE;Nd;0;EN;;1;1;1;N;;;;;
AC00;<Hangul Syllable, First>;Lo;0;L;;;;;N;;;;;
D7A3;<Hangul Syllable, Last>;Lo;0;L;;;;;N;;;;;
"""
SPECIAL = """\
00DF; 00DF; 0053 0073; 0053 0053; # LATIN SMALL LETTER SHARP S
03A3; 03C2; 03A3; 03A3; Final_Sigma; # GREEK CAPITAL LETTER SIGMA
0049; 0069 0307; 0049; 0049; lt More_Above; # LATIN CAPITAL LETTER I
"""
FOLDING = """\
0041; C; 0061; # LATIN CAPITAL LETTER A
00C0; C; 00E0; # LATIN CAPITAL LETTER A WITH GRAVE
00DF; F; 0073 0073; # LATIN SMALL LETTER SHARP S
0049; T; 0131; # LATIN CAPITAL LETTER I
"""
MEMBERS = {
    "LineBreak.txt": "0041 ; AI\n0300 ; SA\n3041 ; CJ\n",
    "EastAsianWidth.txt": "3041 ; W\n",
    "auxiliary/LineBreakTest.txt": "× 0041 × 0300 ÷ 3041 ÷\n",
    "Scripts.txt": "0041..005A ; Latin\n",
    "ScriptExtensions.txt": "0300 ; Grek Latn\n",
    "PropertyValueAliases.txt": ("sc ; Latn ; Latin\nsc ; Grek ; Greek\n"
                                 "sc ; Zzzz ; Unknown\n"),
    "UnicodeData.txt": UNICODE_DATA,
    "PropList.txt": ("0020 ; White_Space # Zs SPACE\n"
                     "0069 ; Soft_Dotted # i\n"),
    "DerivedCoreProperties.txt": (
        "0041 ; Alphabetic\n0061 ; Alphabetic\n0041 ; Uppercase\n"
        "0061 ; Lowercase\n0041 ; Cased\n0061 ; Cased\n"
        "0300 ; Case_Ignorable\n0915 ; InCB; Consonant\n"),
    "DerivedNormalizationProps.txt":
        "0340 ; Full_Composition_Exclusion\n",
    "SpecialCasing.txt": SPECIAL,
    "CaseFolding.txt": FOLDING,
    "emoji/emoji-data.txt": "1F600 ; Extended_Pictographic\n",
    "auxiliary/GraphemeBreakProperty.txt":
        "000D ; CR\n000A ; LF\n0300 ; Extend\n",
    "auxiliary/WordBreakProperty.txt": "0041 ; ALetter\n0061 ; ALetter\n",
    "auxiliary/SentenceBreakProperty.txt": "002E ; ATerm\n",
    "NormalizationTest.txt": "@Part0\n00C0;00C0;0041 0300;00C0;0041 0300;\n",
    "auxiliary/GraphemeBreakTest.txt": "÷ 0041 × 0300 ÷ 0061 ÷\n",
    "auxiliary/WordBreakTest.txt": "÷ 0041 × 0061 ÷ 0020 ÷\n",
    "auxiliary/SentenceBreakTest.txt": "÷ 0041 × 002E ÷\n",
}


def archive(members=None):
    """A UCD.zip of MEMBERS in memory, and its digest."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as written:
        for name, text in (members or MEMBERS).items():
            written.writestr(name, text)
    data = buffer.getvalue()
    return data, hashlib.sha256(data).hexdigest()


class Small(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.directory))

    def database(self, members=None):
        data, digest = archive(members)
        path = self.directory / "UCD.zip"
        path.write_bytes(data)
        return unicode_tables.Database(
            unicode_tables.read_archive(path, digest))

    def test_an_archive_with_another_digest_is_refused_unread(self):
        data, _ = archive()
        path = self.directory / "UCD.zip"
        path.write_bytes(data)
        with self.assertRaisesRegex(unicode_tables.GeneratorError,
                                    "not the pinned"):
            unicode_tables.read_archive(path)

    def test_a_missing_member_is_refused(self):
        members = dict(MEMBERS)
        del members["CaseFolding.txt"]
        with self.assertRaisesRegex(unicode_tables.GeneratorError,
                                    "has no CaseFolding.txt"):
            self.database(members)

    def test_a_class_the_generator_does_not_know_is_refused(self):
        members = dict(MEMBERS)
        members["auxiliary/SentenceBreakProperty.txt"] = "002E ; Dot\n"
        with self.assertRaisesRegex(unicode_tables.GeneratorError,
                                    "unknown class Dot"):
            self.database(members)

    def test_a_language_tailoring_is_read_with_its_condition(self):
        members = dict(MEMBERS)
        members["SpecialCasing.txt"] = SPECIAL + (
            "0130; 0069; 0130; 0130; tr; # I WITH DOT ABOVE\n"
            "0130; 0069; 0130; 0130; az; # I WITH DOT ABOVE\n")
        members["PropList.txt"] = ("0020 ; White_Space # Zs SPACE\n"
                                   "0069..006A ; Soft_Dotted # i and j\n")
        database = self.database(members)
        self.assertEqual(database.tailored,
                         [(0x49, 2, 2, [0x69, 0x307], [0x49], [0x49]),
                          (0x130, 1, 0, [0x69], [0x130], [0x130])])
        self.assertEqual(database.fold_turkic, {0x49: 0x131})
        self.assertEqual(database.soft_dotted, [0x69, 0x6A])

    def test_a_language_no_tailoring_takes_is_refused(self):
        members = dict(MEMBERS)
        members["SpecialCasing.txt"] = SPECIAL + (
            "0049; 0131; 0049; 0049; nl; # I\n")
        with self.assertRaisesRegex(unicode_tables.GeneratorError,
                                    "language nl"):
            self.database(members)

    def test_what_the_database_says_is_read(self):
        found = self.database()
        index = unicode_tables.CATEGORY_INDEX
        self.assertEqual(found.category[0x41], index["Lu"])
        self.assertEqual(found.category[0xAC01], index["Lo"])
        self.assertEqual(found.category[0x42], index["Cn"])
        self.assertEqual(found.combining[0x316], 220)
        self.assertEqual(found.flags[0x20], 2)
        self.assertEqual(found.grapheme[0x915],
                         unicode_tables.CONJUNCT["Consonant"])
        self.assertEqual(found.word[0x1F600],
                         unicode_tables.PICTOGRAPHIC_WORD)
        #  A decomposition is read to the end, through a singleton; a
        #  compatibility one only when asked for.
        self.assertEqual(found.decomposed(0xC0, False), [0x41, 0x300])
        self.assertEqual(found.decomposed(0x340, False), [0x300])
        self.assertEqual(found.decomposed(0x2460, False), [0x2460])
        self.assertEqual(found.decomposed(0x2460, True), [0x31])
        self.assertEqual(found.decomposed(0xAC01, False),
                         [0x1100, 0x1161, 0x11A8])
        #  Only a primary composite the exclusions leave composes.
        self.assertEqual(found.composites(), {0x41: [(0x300, 0xC0)],
                                              0x61: [(0x300, 0xE0)]})
        #  A language's conditional mapping is not read; ß's are.
        self.assertNotIn(0x49, found.special["lower"])
        self.assertEqual(found.full("upper", 0xDF), [0x53, 0x53])
        self.assertEqual(found.full("fold", 0xDF), [0x73, 0x73])
        self.assertEqual(found.simple("upper", 0xDF), 0xDF)
        self.assertEqual(found.simple("fold", 0xC0), 0xE0)

    def test_a_trie_and_a_sparse_map_give_back_their_values(self):
        values = [(scalar * 7 // 300) % 5 for scalar in range(5000)]
        trie = unicode_tables.Trie(values, 8)
        self.assertEqual([trie.lookup(key) for key in range(5000)], values)
        self.assertEqual(trie.lookup(6000), 0)
        entries = {0x41: b"ab", 0x7F: b"c", 0x10FFFD: b"\xc3\xa9"}
        sparse = unicode_tables.Sparse(entries)
        for scalar in (0, 0x41, 0x42, 0x7F, 0x80, 0x10FFFD):
            self.assertEqual(sparse.lookup(scalar), entries.get(scalar))

    def test_what_is_rendered_reads_back(self):
        text = unicode_tables.render(self.database())
        self.assertEqual(unicode_tables.form_problems(text), [])
        changed = text.replace("categories: [30]", "categories: [31]")
        self.assertTrue(unicode_tables.form_problems(changed))
        moved = text.replace("\n    ", "\n     ", 1)
        self.assertTrue(unicode_tables.form_problems(moved))

    def test_core_texts_white_space_is_held_to_the_database(self):
        database = self.database()
        #  The small database's White_Space is the space alone.
        alone = ("white_space: (scalar: u32) -> (yes: bool) =\n"
                 "    yes = scalar == 0x20\nend white_space\n")
        self.assertEqual(unicode_tables.white_space_problems(database,
                                                             alone), "")
        widened = alone.replace("scalar == 0x20",
                                "(scalar >= 0x09 and scalar <= 0x0d)"
                                " or scalar == 0x20")
        self.assertIn("0009", unicode_tables.white_space_problems(
            database, widened))
        narrowed = alone.replace("scalar == 0x20", "false")
        self.assertIn("leaves out ['0020']",
                      unicode_tables.white_space_problems(database,
                                                          narrowed))
        self.assertIn("no white_space routine",
                      unicode_tables.white_space_problems(database, ""))

    def test_script_defaults_and_extension_overrides(self):
        db = self.database()
        self.assertEqual(db.script[0x41:0x5b], [1] * 26)
        self.assertEqual(db.script[0x300], db.script_aliases["unknown"])
        self.assertEqual(db.extensions[0x41], 0)
        self.assertEqual(db.script_sets[db.extensions[0x300] - 1], (2, 1))
        self.assertGreater(unicode_tables.sizes(db)["script"], 0)

    def test_script_boundary_masks_include_extensions_and_the_last_bit(self):
        db = self.database()
        db.extensions[0x4000] = 1
        blocks, index = unicode_tables.script_boundaries(db)
        ends = [i for i in range(0x4000)
                if blocks[index[i >> 5]][0] & (1 << (i & 31))]
        pairs = list(zip(db.script[:0x4001], db.extensions[:0x4001]))
        self.assertEqual(ends, [i for i in range(0x4000)
                                if pairs[i] != pairs[i + 1]])
        self.assertIn(0x3fff, ends)

    def test_line_resolution_and_width(self):
        db = self.database()
        code = unicode_tables.LINE.index
        self.assertEqual(db.line[0x1F600], code("ALPICT"))
        self.assertEqual(db.line[65], code("AL"))
        self.assertEqual(db.line[0x300], code("CM"))
        self.assertEqual(db.line[0x3041], 128 | code("NS"))

    def test_the_fixtures_take_their_oracle_from_the_files(self):
        import unicode_fixtures
        written = unicode_fixtures.render_all(self.database())
        graphemes = written[unicode_tables.FIXTURES / "unicode-graphemes"
                            / "main.ldn"]
        #  "A" and its grave are one cluster, ending at byte 3; "a" ends
        #  the text at byte 4.
        self.assertIn("boundaries: [2]u16 = [\n    3, 4]", graphemes)


class CheckedIn(unittest.TestCase):
    def test_the_tables_are_rendered_under_the_pin(self):
        text = unicode_tables.OUTPUT.read_text(encoding="utf-8")
        self.assertEqual(unicode_tables.form_problems(text), [])

    def test_the_fixtures_name_the_pinned_release(self):
        for name in ("category", "scripts", "properties", "case-scalars", "case-title",
                     "normalization-canonical", "normalization-compatible",
                     "normalization-sequences", "graphemes", "words-1",
                     "words-2", "sentences", "caseless-scalars-1",
                     "caseless-scalars-2", "caseless-scalars-3",
                     "caseless-scalars-4",
                     "caseless-sequences"):
            path = unicode_tables.FIXTURES / ("unicode-" + name) / "main.ldn"
            self.assertIn("Database %s;" % unicode_tables.VERSION,
                          path.read_text(encoding="utf-8"), path)

    def test_every_file_is_what_the_cached_archive_gives(self):
        cached = unicode_tables.cached_archive()
        if not cached.exists():
            self.skipTest("the pinned UCD.zip is not at %s; run"
                          " scripts/unicode_tables.py --fetch to hold the"
                          " files to it" % cached)
        # The regex parser emits the two ASCII partners directly except
        # for K and S. A new Unicode release must preserve these orbits.
        db = unicode_tables.Database(unicode_tables.read_archive(cached))
        for lower in range(ord("a"), ord("z") + 1):
            if lower not in (ord("k"), ord("s")):
                self.assertEqual({key for key, value in db.fold_simple.items()
                                  if value == lower} | {lower}, {lower - 32, lower})
                self.assertEqual(db.fold_simple.get(lower, lower), lower)
        self.assertEqual(unicode_tables.main(["--zip", str(cached),
                                              "--check"]), 0)


if __name__ == "__main__":
    unittest.main()
