#!/usr/bin/env python3
"""strings/locale's locales are the pinned CLDR release's own.

scripts/cldr_locales.py reads CLDR out of a pinned cldr-common zip and
writes strings/locale/locales.ldn and the locale-* fixtures' programs.  These
cases run it on a small repository of their own, so what it reads, how it
inherits and what it refuses are held without the 37 MB archive; and they
hold the checked-in locales.ldn to the pin.  When the pinned archive is in
the inputs cache, as `cldr_locales.py --fetch` leaves it, they also hold
every generated file to being exactly what the archive gives.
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
    "cldr_locales", ROOT / "scripts/cldr_locales.py")
cldr_locales = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cldr_locales)

SUPPLEMENTAL = """<supplementalData>
<parentLocales><parentLocale parent="root" locales="ar_EG_X"/>
<parentLocale parent="de" locales="gsw"/></parentLocales>
</supplementalData>"""
NUMBERING = """<supplementalData><numberingSystems>
<numberingSystem id="latn" type="numeric" digits="0123456789"/>
<numberingSystem id="arab" type="numeric" digits="٠١٢٣٤٥٦٧٨٩"/>
</numberingSystems></supplementalData>"""
PLURALS = """<supplementalData><plurals type="cardinal">
<pluralRules locales="root"><pluralRule count="other"> @integer 0~2</pluralRule></pluralRules>
<pluralRules locales="de en"><pluralRule count="one">i = 1 and v = 0 @integer 1</pluralRule>
<pluralRule count="other"> @integer 0, 2~3 @decimal 0.0~0.2</pluralRule></pluralRules>
</plurals></supplementalData>"""
LIKELY = """<supplementalData><likelySubtags>
<likelySubtag from="de" to="de_Latn_DE"/><likelySubtag from="en" to="en_Latn_US"/>
<likelySubtag from="ar" to="ar_Arab_EG"/>
</likelySubtags></supplementalData>"""
METADATA = """<supplementalData><metadata><alias>
<languageAlias type="ger" replacement="de" reason="overlong"/>
</alias></metadata></supplementalData>"""
ROOT_XML = """<ldml><numbers>
<defaultNumberingSystem>latn</defaultNumberingSystem>
<minimumGroupingDigits>1</minimumGroupingDigits>
<symbols numberSystem="arab"><alias source="locale" path="../symbols[@numberSystem='latn']"/></symbols>
<symbols numberSystem="latn"><decimal>.</decimal><group>,</group><plusSign>+</plusSign>
<minusSign>-</minusSign><percentSign>%</percentSign><exponential>E</exponential>
<infinity>∞</infinity><nan>NaN</nan></symbols>
<decimalFormats numberSystem="arab"><alias source="locale" path="../decimalFormats[@numberSystem='latn']"/></decimalFormats>
<decimalFormats numberSystem="latn">
<decimalFormatLength><decimalFormat><pattern>#,##0.###</pattern></decimalFormat></decimalFormatLength>
<decimalFormatLength type="long"><alias source="locale" path="../decimalFormatLength[@type='short']"/></decimalFormatLength>
<decimalFormatLength type="short"><decimalFormat>
<pattern type="1000" count="other">0K</pattern></decimalFormat></decimalFormatLength>
</decimalFormats>
<percentFormats numberSystem="arab"><alias source="locale" path="../percentFormats[@numberSystem='latn']"/></percentFormats>
<percentFormats numberSystem="latn"><percentFormatLength><percentFormat>
<pattern>#,##0%</pattern></percentFormat></percentFormatLength></percentFormats>
</numbers></ldml>"""
EN_XML = """<ldml><localeDisplayNames>
<languages><language type="de">German</language><language type="en">English</language>
<language type="ar">Arabic</language></languages>
<scripts><script type="Latn">Latin</script></scripts>
<territories><territory type="CH">Switzerland</territory><territory type="EG">Egypt</territory></territories>
</localeDisplayNames></ldml>"""
DE_XML = """<ldml><numbers>
<symbols numberSystem="latn"><decimal>,</decimal><group>.</group></symbols>
<decimalFormats numberSystem="latn"><decimalFormatLength type="long"><decimalFormat>
<pattern type="1000" count="one">0 Tausend</pattern>
<pattern type="1000" count="other">0 Tausend</pattern>
<pattern type="1000000" count="one">0 Million</pattern>
<pattern type="1000000" count="other">0 Millionen</pattern>
</decimalFormat></decimalFormatLength></decimalFormats>
<percentFormats numberSystem="latn"><percentFormatLength><percentFormat>
<pattern>#,##0 %</pattern></percentFormat></percentFormatLength></percentFormats>
</numbers></ldml>"""
DE_CH_XML = """<ldml><numbers>
<symbols numberSystem="latn"><decimal>.</decimal><group>’</group></symbols>
</numbers></ldml>"""
AR_EG_XML = """<ldml><numbers>
<defaultNumberingSystem>arab</defaultNumberingSystem>
</numbers></ldml>"""
HEAD = "locale\tnumber_format\tformat_length\tinput\texpected\n"
MEMBERS = {
    "common/supplemental/supplementalData.xml": SUPPLEMENTAL,
    "common/supplemental/numberingSystems.xml": NUMBERING,
    "common/supplemental/plurals.xml": PLURALS,
    "common/supplemental/likelySubtags.xml": LIKELY,
    "common/supplemental/supplementalMetadata.xml": METADATA,
    "common/main/root.xml": ROOT_XML,
    "common/main/en.xml": EN_XML,
    "common/main/de.xml": DE_XML,
    "common/main/de_CH.xml": DE_CH_XML,
    "common/main/ar.xml": "<ldml/>",
    "common/main/ar_EG.xml": AR_EG_XML,
    "common/testData/decimal/decimals.tsv":
        HEAD + "de\tdecimal\t\t1234.5\t1.234,5\n"
        "de_CH\tpercent\t\t0.5\t50 %\n",
    "common/testData/decimal/decimals_modern_locales.tsv":
        HEAD + "en\tdecimal\tshort\t1200.0\t1.2K\n",
    "common/testData/decimal/decimals_extended_numbers.tsv":
        HEAD + "ar_EG\tdecimal\t\t-0.0\t-٠\n",
}


def archive(members=None):
    """A cldr-common zip of MEMBERS in memory, and its digest."""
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

    def repository(self, members=None):
        data, digest = archive(members)
        path = self.directory / "cldr.zip"
        path.write_bytes(data)
        return cldr_locales.Repository(
            cldr_locales.read_archive(path, digest))

    def test_an_archive_with_another_digest_is_refused_unread(self):
        data, _ = archive()
        path = self.directory / "cldr.zip"
        path.write_bytes(data)
        with self.assertRaisesRegex(cldr_locales.GeneratorError,
                                    "not the pinned"):
            cldr_locales.read_archive(path)

    def test_a_missing_member_is_refused(self):
        members = dict(MEMBERS)
        del members["common/supplemental/plurals.xml"]
        with self.assertRaisesRegex(cldr_locales.GeneratorError,
                                    "has no common/supplemental/plurals"):
            self.repository(members)

    def test_the_locales_are_those_the_tests_name(self):
        repository = self.repository()
        self.assertEqual(cldr_locales.locale_names(repository),
                         ["ar_EG", "de", "de_CH", "en"])

    def test_an_item_is_inherited_through_parents_and_aliases(self):
        repository = self.repository()
        swiss = cldr_locales.Locale(repository, "de_CH")
        self.assertEqual(swiss.symbols["group"], "’")
        self.assertEqual(swiss.symbols["minus"], "-")
        self.assertEqual(swiss.percent_pattern, "#,##0 %")
        self.assertEqual(swiss.decimal_pattern, "#,##0.###")
        self.assertEqual((swiss.language, swiss.script, swiss.region),
                         ("de", "Latn", "CH"))
        egypt = cldr_locales.Locale(repository, "ar_EG")
        self.assertEqual(egypt.digits[0], "٠")
        self.assertEqual(egypt.symbols["decimal"], ".")
        self.assertEqual(egypt.decimal_pattern, "#,##0.###")
        english = cldr_locales.Locale(repository, "en")
        self.assertEqual(english.compact["long"], [(3, "other", "0K")])

    def test_a_pattern_the_other_category_has_is_left_out(self):
        german = cldr_locales.Locale(self.repository(), "de")
        self.assertEqual(german.compact["long"],
                         [(3, "other", "0 Tausend"),
                          (6, "one", "0 Million"),
                          (6, "other", "0 Millionen")])
        self.assertEqual(german.rules, [("one", "i = 1 and v = 0")])

    def test_the_samples_are_written_out(self):
        samples = cldr_locales.plural_samples(self.repository(), "de")
        self.assertIn(("one", "1"), samples)
        self.assertIn(("other", "0.2"), samples)
        self.assertIn(("other", "3"), samples)

    def test_a_parent_language_and_an_alias_are_read_as_the_language(self):
        repository = self.repository()
        locales = [cldr_locales.Locale(repository, name)
                   for name in cldr_locales.locale_names(repository)]
        self.assertEqual(cldr_locales.alias_table(repository, locales),
                         [("ger", "de"), ("gsw", "de")])

    def test_what_is_rendered_names_each_locale(self):
        repository = self.repository()
        written = cldr_locales.generate(repository)
        text = written[cldr_locales.OUTPUT]
        self.assertIn("public de_ch: locale = (conventions:"
                      " de_ch_conventions)", text)
        self.assertIn('"0 Millionen"', text)
        self.assertIn("\\u{a0}%", text)
        decimals = written[cldr_locales.FIXTURES / "locale-cldr-decimals"
                           / "main.ldn"]
        self.assertIn('expected: "1.234,5"', decimals)
        self.assertIn("locale.de_ch", decimals)

    def test_a_keyword_is_never_a_locale_name(self):
        repository = self.repository()
        odia = cldr_locales.Locale(repository, "de")
        odia.name = "or"
        self.assertEqual(odia.identifier(), "or_")


class CheckedIn(unittest.TestCase):
    def test_the_locales_are_rendered_under_the_pin(self):
        self.assertEqual(cldr_locales.check_form(), 0)

    def test_every_file_is_what_the_cached_archive_gives(self):
        cached = cldr_locales.cached_archive()
        if not cached.exists():
            self.skipTest("%s is not cached; `scripts/cldr_locales.py"
                          " --fetch` puts it there and this then holds every"
                          " file to it" % cached)
        self.assertEqual(cldr_locales.main(["--zip", str(cached),
                                            "--check"]), 0)


if __name__ == "__main__":
    unittest.main()
