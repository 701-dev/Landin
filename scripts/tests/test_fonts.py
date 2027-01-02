#!/usr/bin/env python3
"""Exercise the stylesheet parser and the vendored site fonts."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assets"))
import fonts  # noqa: E402

HEADER = "/*! Example. @preserve */\n"
FACE = """@font-face {
  font-family: 'Maple Mono';
  font-style: %(style)s;
  font-weight: 100 900;
  src: url(%(url)s) format('woff2');
  unicode-range: U+0000-00FF, U+26??;
%(more)s}
"""


class Stylesheet(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root
        self.addCleanup(setattr, fonts, "VENDOR", fonts.VENDOR)
        self.addCleanup(setattr, fonts, "FAMILIES", fonts.FAMILIES)
        fonts.VENDOR = self.root
        fonts.FAMILIES = (fonts.FAMILIES[1],)

    def family(self, header=HEADER, url="/woff2/Example.woff2", more="",
               style="normal", files=("Example.woff2",)):
        folder = self.source / "maple-mono"
        (folder / "woff2").mkdir(parents=True, exist_ok=True)
        for name in files:
            (folder / "woff2" / name).write_bytes(b"wOF2 " + name.encode())
        (folder / "maple-mono.css").write_text(
            header + FACE % dict(url=url, more=more, style=style))

    def refused(self, words):
        with self.assertRaises(ValueError) as raised:
            fonts.css()
        self.assertIn(words, str(raised.exception))

    def test_a_plain_stylesheet_is_rebuilt_from_its_descriptors(self):
        self.family()
        block = fonts.css()
        self.assertIn(HEADER.strip(), block)
        self.assertIn('@font-face{src:url(fonts/Example.woff2) format("woff2");'
                      "font-family:'Maple Mono';font-style:normal;"
                      "font-weight:100 900;unicode-range:U+0000-00FF, U+26??;"
                      "font-display:swap}", block)
        self.assertNotIn("<", block)

    def test_a_header_that_would_end_the_style_element_is_refused(self):
        self.family(header="/*! licence </style><script>alert(1)</script><style> */\n")
        self.refused("preserved header holds a '<'")

    def test_a_value_that_is_more_than_a_value_is_refused(self):
        self.family(style="normal</style><script>alert(1)</script><style>")
        self.refused("font-style is")
        self.family(more="  font-display: swap} body{display:none;\n")
        self.assertNotIn("body", fonts.css())
        self.family(more="  font-stretch: url(https://example.org/x);\n")
        self.refused("font-stretch is")

    def test_a_declaration_the_pages_do_not_carry_is_refused(self):
        self.family(more="  background: red;\n")
        self.refused("declares background")

    def test_a_face_named_outside_the_fonts_directory_is_refused(self):
        for url in ("../../../docs/site/render_html.py", "/woff2/..woff2", "/woff2/a b.woff2",
                    "/woff2/x.woff2?</style>"):
            self.family(url=url)
            self.refused("a face's file is named")

    def test_missing_face_stops_the_render(self):
        self.family(files=())
        with self.assertRaises(FileNotFoundError):
            fonts.css()


class Vendored(unittest.TestCase):
    def test_code_styles_and_weights_ship_together(self):
        self.assertTrue(fonts.stack("mono").startswith('"Maple Mono",'))
        self.assertEqual({(f.decls["font-style"], f.decls["font-weight"])
                          for f in fonts.faces("mono")},
                         {(style, weight) for style in ("normal", "italic")
                          for weight in ("400", "500", "600", "700")})
        self.assertEqual({path for _, path in fonts.files()},
                         set(fonts.VENDOR.glob("*/woff2/*.woff2")))

    def test_the_vendored_family_reads_and_carries_no_markup(self):
        block = fonts.css()
        self.assertIn("@font-face{src:url(fonts/", block)
        self.assertIn("The Maple Mono Project Authors. SIL Open Font License 1.1", block)
        self.assertNotIn("<", block)


if __name__ == "__main__":
    unittest.main()
