#!/usr/bin/env python3
"""strings/encoding's tables and fixtures are the pinned Encoding Standard's.

scripts/encoding_tables.py reads the standard's indexes and labels from
files pinned by SHA-256 and writes strings/encoding's tables and the
encoding-* fixtures, whose expected digests scripts/encoding_oracle.py
computes by following the standard's algorithms.  These cases hold the
oracle to the algorithms on a small index of their own and the generated
files to the pins.  When the pinned files are in the inputs cache, as
`encoding_tables.py --fetch` leaves them, they also hold the oracle to
the web-platform-tests' own expected results, the recorded differences
between ICU's mappings and the standard's indexes to what the inputs
give, and every generated file to being exactly what the inputs give.
"""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def load(name):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


oracle = load("encoding_oracle")
tables = load("encoding_tables")

#  A tiny index in the standard's file format.
SMALL = """\
# Identifier: test
# Date: 2026-11-28

    0\t0x0402\t(CYRILLIC CAPITAL LETTER DJE)
    1\t0x0403
    3\t0x0402
"""


def small_indexes():
    files = {"index-small.txt": SMALL}
    return oracle.Indexes(files.__getitem__)


class OracleTests(unittest.TestCase):
    def test_index_reads_pointers_and_first_pointer(self):
        indexes = small_indexes()
        self.assertEqual(indexes.get("small"), {0: 0x402, 1: 0x403, 3: 0x402})
        self.assertEqual(indexes.pointer("small", 0x402), 0)
        self.assertEqual(indexes.pointer("small", 0x402,
                                         exclude=lambda p: p == 0,
                                         tag="later"), 3)
        self.assertIsNone(indexes.pointer("small", 0x404))

    def test_single_byte_decoder_and_encoder(self):
        indexes = small_indexes()
        decoder = oracle.SingleByteDecoder(indexes, "small")
        out = []
        oracle.process(decoder, oracle.Queue(b"A\x80\x82\x83"),
                       "replacement", out)
        self.assertEqual(out, [0x41, 0x402, 0xFFFD, 0x402])
        encoder = oracle.SingleByteEncoder(indexes, "small")
        out = []
        oracle.process(encoder, oracle.Queue([0x402, 0x404]), "html", out)
        self.assertEqual(bytes(out), b"\x80&#1028;")
        with self.assertRaises(oracle.Fatal):
            oracle.process(encoder, oracle.Queue([0x404]), "fatal", [])

    def test_utf8_restores_the_byte_after_an_error(self):
        out = []
        oracle.process(oracle.Utf8Decoder(None),
                       oracle.Queue(b"\xe0\x41\xf0\x90\x80"), "replacement",
                       out)
        self.assertEqual(out, [0xFFFD, 0x41, 0xFFFD])

    def test_utf16_restores_the_unit_after_a_lone_surrogate(self):
        out = []
        oracle.process(oracle.Utf16Decoder(None, False),
                       oracle.Queue(b"\x00\xd8\x41\x00\x00"), "replacement",
                       out)
        self.assertEqual(out, [0xFFFD, 0x41, 0xFFFD])

    def test_text_decoder_drops_one_mark(self):
        self.assertEqual(oracle.decode(None, "UTF-8",
                                       b"\xef\xbb\xbf\xef\xbb\xbf"),
                         [0xFEFF])
        self.assertEqual(oracle.bom(b"\xff\xfe"), ("UTF-16LE", 2))
        self.assertIsNone(oracle.bom(b"\xfe"))


class RenderingTests(unittest.TestCase):
    def test_literal_escapes_all_but_printable_ascii(self):
        self.assertEqual(tables.literal(b'a"\\\x00\x7f~'),
                         '"a\\x22\\x5c\\x00\\x7f~"')

    def test_pairs_are_little_endian_and_sixteen_bits(self):
        self.assertEqual(tables.pairs([0x1234, 1]), b"\x34\x12\x01\x00")
        with self.assertRaises(tables.GeneratorError):
            tables.pairs([0x10000])

    def test_inputs_refuse_a_changed_file(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "LICENSE").write_text("changed")
            with self.assertRaisesRegex(tables.GeneratorError,
                                        "not the pinned"):
                tables.Inputs(directory).read("LICENSE")

    def test_generated_files_name_the_pin(self):
        self.assertEqual(tables.check_pins(), 0)


INPUTS = tables.cached_inputs()


@unittest.skipUnless((INPUTS / "unicode-8859-16.TXT").exists(),
                     "the pinned inputs are not in %s" % INPUTS)
class PinnedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.standard = tables.Standard(tables.Inputs(INPUTS))

    def test_oracle_gives_the_web_platform_tests_results(self):
        for file, names in (
                ("wpt-iso-2022-jp-decoder.any.js", ["ISO-2022-JP"]),
                ("wpt-gb18030-decoder.any.js", ["gb18030", "GBK"])):
            vectors = tables.wpt_vectors(self.standard, file)
            self.assertGreater(len(vectors), 30)
            for data, expected, description in vectors:
                for name in names:
                    got = "".join(map(chr, oracle.decode(
                        self.standard.indexes, name, data)))
                    self.assertEqual(got, expected,
                                     "%s %s" % (name, description))

    def test_the_differences_are_what_the_tables_give(self):
        found = tables.differences(self.standard.sources,
                                   self.standard.inputs)
        self.assertEqual(found, self.standard.recorded)
        for name in ("jis0208", "gb18030", "windows-1252"):
            self.assertNotIn(name, found)

    def test_every_generated_file_is_what_the_inputs_give(self):
        written = tables.render_all(self.standard)
        stale = [str(path.relative_to(ROOT))
                 for path, text in sorted(written.items())
                 if not path.exists() or path.read_text() != text]
        self.assertEqual(stale, [])


if __name__ == "__main__":
    unittest.main()
