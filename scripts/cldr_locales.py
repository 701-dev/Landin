#!/usr/bin/env python3
"""Write strings/locale's locales, and its CLDR fixtures, from a pinned CLDR.

    scripts/cldr_locales.py --fetch [DIR]
    scripts/cldr_locales.py --zip cldr-common-VERSION.zip
    scripts/cldr_locales.py --zip cldr-common-VERSION.zip --check
    scripts/cldr_locales.py --check

The data is the Unicode Common Locale Data Repository's own, read out of
the release's cldr-common zip named by VERSION, URL and SHA256 below and
never typed by hand.  `--fetch` downloads that archive into DIR, which
must be new or empty, and `--zip` names one already downloaded; either way
its SHA-256 must be the pinned one before a byte of it is read.  `--fetch`
without a DIR downloads it into the inputs cache, $LANDIN_INPUTS or
~/.cache/landin/inputs, as cldr-VERSION/cldr-common-VERSION.zip, where the
script test finds it and then holds every generated file to it.  Nothing
is extracted.

The locales generated are every locale CLDR's own decimal-format test data
names (common/testData/decimal), which are its modern-coverage locales.
For each it writes into strings/locale/locales.ldn what strings/locale reads: the
digits and symbols of the locale's default numbering system, its minimum
grouping digits, its decimal and percent patterns and its short and long
compact patterns as CLDR writes them, and its cardinal plural rules as
CLDR states them, each item resolved through CLDR's inheritance: the
locale, its parents, root, and the aliases on the way.  It writes the
`locale-cldr-*` runtime fixtures from that test data, every row of it, and
`locale-plural-samples` from the samples CLDR gives with each plural rule.
`--check` compares every one of those files with what the archive gives
instead of writing them.  With no archive named, `--check` holds
locales.ldn to having been written under the pin named below.
scripts/tests/test_cldr_locales.py runs that check, and the generator on a
small repository of its own.  The decision that settles the layout is
D3256.

Standard library only, so it runs wherever check.py does.
"""

import argparse
import hashlib
import os
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ElementTree
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "strings/locale/locales.ldn"
FIXTURES = ROOT / "compiler/tests/fixtures/runtime"

VERSION = "49"
URL = ("https://github.com/unicode-org/cldr/releases/download/release-49/"
       "cldr-common-49.zip")
SHA256 = "78403d8d6fb1fed6e208bf9001bf5be00bb5abfd9f8110dae062bf49309d6a89"

#  The attributes that tell two elements of one name apart in a path.
DISTINGUISHING = ("type", "numberSystem", "count", "alt")
CATEGORIES = ("zero", "one", "two", "few", "many", "other")
TEST_FILES = ("decimals.tsv", "decimals_modern_locales.tsv",
              "decimals_extended_numbers.tsv")
#  Each style of the test data, as the fixtures' rows code it.
STYLES = {("decimal", ""): 0, ("percent", ""): 1, ("scientific", ""): 2,
          ("decimal", "short"): 3, ("decimal", "long"): 4}
#  Rows a fixture holds at most, so that each compiles and runs quickly.
ROWS_PER_FIXTURE = 1500
#  Words the language reserves, which a locale's value cannot be named.
KEYWORDS = set("""addr alignof and any atom begin break continue dec defer do
else elsif end escaping extern fail false fixed for from if import in inc
inout loop match mut none not or ptr public return sink sizeof struct then
true try type unchecked undo uninit when while zeroed""".split())
#  Scalars a generated literal writes as an escape, so that what a reader
#  sees is what the program holds: spaces and marks that print as nothing
#  or as a plain space, and the literal's own quote and backslash.
ESCAPED = {0x22, 0x5C, 0xA0, 0xAD, 0x61C, 0x200B, 0x200C, 0x200D, 0x200E,
           0x200F, 0x202A, 0x202B, 0x202C, 0x202D, 0x202E, 0x202F, 0x2009,
           0x2060, 0x2066, 0x2067, 0x2068, 0x2069, 0xFEFF}


class GeneratorError(Exception):
    """An archive or a member the generator refuses, and why."""


# ---------------------------------------------------------------- reading

def read_archive(path, digest=SHA256):
    """The verified archive's members, by name."""
    data = pathlib.Path(path).read_bytes()
    found = hashlib.sha256(data).hexdigest()
    if found != digest:
        raise GeneratorError(
            "%s has SHA-256 %s, not the pinned %s" % (path, found, digest))
    import io
    archive = zipfile.ZipFile(io.BytesIO(data))
    return {name: archive.read(name) for name in archive.namelist()
            if not name.endswith("/")}


def cached_archive():
    """Where `--fetch` without a directory puts the pinned archive."""
    named = os.environ.get("LANDIN_INPUTS")
    root = (pathlib.Path(named) if named
            else pathlib.Path.home() / ".cache/landin/inputs")
    return root / ("cldr-%s" % VERSION) / ("cldr-common-%s.zip" % VERSION)


def fetch(directory=None):
    """Download the pinned archive into DIRECTORY, new or empty."""
    directory = (pathlib.Path(directory) if directory
                 else cached_archive().parent)
    if directory.exists() and any(directory.iterdir()):
        raise GeneratorError("%s is not empty" % directory)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / ("cldr-common-%s.zip" % VERSION)
    with urllib.request.urlopen(URL) as response:
        target.write_bytes(response.read())
    read_archive(target)
    return target


class Repository:
    """What the generator reads of one CLDR release."""

    def __init__(self, members):
        self.members = members
        self.flat_of = {}
        supplemental = self.xml("common/supplemental/supplementalData.xml")
        self.parents = {}
        for parent in supplemental.iter("parentLocale"):
            if parent.get("component"):
                continue
            for name in parent.get("locales").split():
                self.parents[name] = parent.get("parent")
        systems = self.xml("common/supplemental/numberingSystems.xml")
        self.numbering = {system.get("id"): system.get("digits")
                          for system in systems.iter("numberingSystem")
                          if system.get("type") == "numeric"}
        self.plurals = {}
        for plurals in self.xml("common/supplemental/plurals.xml").iter(
                "plurals"):
            if plurals.get("type") != "cardinal":
                continue
            for rules in plurals.iter("pluralRules"):
                body = [(rule.get("count"), rule.text or "")
                        for rule in rules.iter("pluralRule")]
                for name in rules.get("locales").split():
                    self.plurals[name] = body
        self.likely = {}
        for subtag in self.xml(
                "common/supplemental/likelySubtags.xml").iter("likelySubtag"):
            self.likely[subtag.get("from")] = subtag.get("to")
        self.aliases = {}
        for alias in self.xml(
                "common/supplemental/supplementalMetadata.xml").iter(
                    "languageAlias"):
            self.aliases[alias.get("type")] = alias.get("replacement")
        english = self.xml("common/main/en.xml").find("localeDisplayNames")
        self.names = {}
        for kind in ("languages", "scripts", "territories"):
            self.names[kind] = {item.get("type"): item.text
                                for item in english.find(kind)
                                if item.get("alt") is None}
        self.tests = []
        for name in TEST_FILES:
            lines = self.text("common/testData/decimal/" + name).splitlines()
            for line in lines[1:]:
                if line.strip():
                    self.tests.append((name, line.split("\t")))

    def member(self, name):
        if name not in self.members:
            raise GeneratorError("the archive has no %s" % name)
        return self.members[name]

    def xml(self, name):
        return ElementTree.fromstring(self.member(name))

    def text(self, name):
        return self.member(name).decode("utf-8")

    def flat(self, locale):
        """A locale file's number data: {path: value} and {path: alias}."""
        if locale in self.flat_of:
            return self.flat_of[locale]
        values, aliases = {}, {}

        def walk(element, above):
            key = element.tag + "".join(
                "[%s=%s]" % (name, element.get(name))
                for name in DISTINGUISHING if element.get(name) is not None)
            path = above + (key,)
            children = list(element)
            for child in children:
                if child.tag == "alias":
                    aliases[path] = child.get("path")
                else:
                    walk(child, path)
            if not children and element.text is not None:
                values[path] = element.text

        name = "common/main/%s.xml" % locale
        if name in self.members:
            for child in self.xml(name):
                if child.tag == "numbers":
                    walk(child, ())
        self.flat_of[locale] = (values, aliases)
        return values, aliases

    def parent(self, locale):
        """CLDR's parent of a locale: parentLocales, or truncation."""
        if locale in self.parents:
            return self.parents[locale]
        if locale == "root":
            return None
        if "_" in locale:
            return locale.rsplit("_", 1)[0]
        return "root"

    def chain(self, locale):
        found = []
        while locale:
            found.append(locale)
            locale = self.parent(locale)
        return found

    @staticmethod
    def aliased(prefix, target, rest):
        path = list(prefix)
        for part in target.split("/"):
            if part == "..":
                path.pop()
                continue
            tag, predicates = re.match(r"(\w+)(.*)", part).groups()
            given = dict(re.findall(r"\[@(\w+)='([^']*)'\]", predicates))
            path.append(tag + "".join("[%s=%s]" % (name, given[name])
                                      for name in DISTINGUISHING
                                      if name in given))
        return tuple(path) + rest

    def resolve(self, locale, path, depth=0):
        """The value at PATH for LOCALE, inherited as CLDR inherits it: the
        first of the locale and its parents that holds it, an alias on the
        way read again from the locale itself."""
        if depth > 20:
            raise GeneratorError("%s: an alias loop at %s" % (locale, path))
        for level in self.chain(locale):
            values, aliases = self.flat(level)
            value = values.get(path)
            if value is not None and value != "↑↑↑":
                return value
            for cut in range(len(path), 0, -1):
                if path[:cut] in aliases:
                    return self.resolve(
                        locale, self.aliased(path[:cut], aliases[path[:cut]],
                                             path[cut:]), depth + 1)
        return None


# ---------------------------------------------------------------- locales

def subpatterns(pattern):
    """A pattern's positive subpattern, and its negative one or None."""
    parts, current, quoted = [], "", False
    for character in pattern:
        if character == "'":
            quoted = not quoted
        if character == ";" and not quoted:
            parts.append(current)
            current = ""
        else:
            current += character
    parts.append(current)
    return parts[0], (parts[1] if len(parts) > 1 else None)


def zeros(pattern):
    """How many digits a compact pattern writes before its magnitude."""
    positive, _ = subpatterns(pattern)
    count, quoted = 0, False
    for character in positive:
        if character == "'":
            quoted = not quoted
        elif character == "0" and not quoted:
            count += 1
    return count


class Locale:
    """What strings/locale holds of one CLDR locale."""

    def __init__(self, repository, name):
        self.name = name
        self.tag = name.replace("_", "-")
        number = lambda *path: repository.resolve(name, ("numbers",) + path)
        system = number("defaultNumberingSystem")
        if system not in repository.numbering:
            raise GeneratorError("%s: numbering system %s has no digits"
                                 % (name, system))
        self.digits = repository.numbering[system]
        self.minimum_grouping = int(number("minimumGroupingDigits"))
        self.symbols = {}
        for field, element in (
                ("decimal", "decimal"), ("group", "group"),
                ("plus", "plusSign"), ("minus", "minusSign"),
                ("percent", "percentSign"), ("exponent", "exponential"),
                ("infinity", "infinity"), ("nan", "nan")):
            value = number("symbols[numberSystem=%s]" % system, element)
            if value is None:
                raise GeneratorError("%s has no %s" % (name, element))
            self.symbols[field] = value
        patterns = {}
        for kind in ("decimal", "percent"):
            patterns[kind] = number(
                "%sFormats[numberSystem=%s]" % (kind, system),
                "%sFormatLength" % kind, "%sFormat" % kind, "pattern")
            if patterns[kind] is None:
                raise GeneratorError("%s has no %s pattern" % (name, kind))
        self.decimal_pattern = patterns["decimal"]
        self.percent_pattern = patterns["percent"]
        self.rules = plural_rules(repository, name)
        categories = [category for category, _ in self.rules] + ["other"]
        self.compact = {}
        for length in ("short", "long"):
            entries = []
            for magnitude in range(3, 15):
                other = None
                found = {}
                for category in CATEGORIES:
                    value = number(
                        "decimalFormats[numberSystem=%s]" % system,
                        "decimalFormatLength[type=%s]" % length,
                        "decimalFormat",
                        "pattern[type=%d][count=%s]" % (10 ** magnitude,
                                                        category))
                    if value is not None:
                        found[category] = value
                if not found:
                    continue
                if "other" not in found:
                    raise GeneratorError("%s: %s pattern of 10^%d has no"
                                         " other" % (name, length, magnitude))
                other = found["other"]
                for category in CATEGORIES:
                    if category not in categories or category not in found:
                        continue
                    if category != "other" and found[category] == other:
                        continue
                    entries.append((magnitude, category, found[category]))
            self.compact[length] = entries
        self.language, self.script, self.region = subtags(repository, name)
        self.description = described(repository, name)

    def identifier(self):
        """The public value's name."""
        name = self.name.lower()
        return name + "_" if name in KEYWORDS else name


def subtags(repository, name):
    """The language, the script, likely or written, and the written region
    of a locale."""
    parts = name.split("_")
    language = parts[0]
    script = region = ""
    for part in parts[1:]:
        if len(part) == 4:
            script = part
        else:
            region = part
    if not script:
        script = likely_script(repository, language, region)
    return language, script, region


def likely_script(repository, language, region):
    """The script CLDR's likely subtags give a language in a region."""
    for key in (language + "_" + region if region else None, language):
        if key and key in repository.likely:
            parts = repository.likely[key].split("_")
            if len(parts) > 1 and len(parts[1]) == 4:
                return parts[1]
    raise GeneratorError("%s has no likely script" % language)


def described(repository, name):
    """A locale's English name, as CLDR's English names it."""
    languages = repository.names["languages"]
    if name in languages:
        return languages[name]
    parts = name.split("_")
    words = languages.get(parts[0], parts[0])
    more = []
    for part in parts[1:]:
        kind = "scripts" if len(part) == 4 else "territories"
        more.append(repository.names[kind].get(part, part))
    if more:
        words += " (%s)" % ", ".join(more)
    return words


def plural_rules(repository, name):
    """A locale's cardinal plural rules, by language: [(category,
    condition)] in CLDR's order, `other` left out."""
    locale = name
    while locale and locale not in repository.plurals:
        locale = locale.rsplit("_", 1)[0] if "_" in locale else None
    body = repository.plurals[locale or "root"]
    rules = []
    for category, text in body:
        condition = " ".join(text.split("@", 1)[0].split())
        if category == "other":
            if condition:
                raise GeneratorError("%s: other has a condition" % name)
            continue
        if category not in CATEGORIES:
            raise GeneratorError("%s: no category %s" % (name, category))
        rules.append((category, condition))
    return rules


def plural_samples(repository, name):
    """CLDR's samples for each category: (category, text) for every integer
    and decimal sample, ranges written out, those with an exponent left
    out."""
    locale = name
    while locale and locale not in repository.plurals:
        locale = locale.rsplit("_", 1)[0] if "_" in locale else None
    samples = []
    for category, text in repository.plurals[locale or "root"]:
        for part in text.split("@")[1:]:
            kind, _, listed = part.partition(" ")
            for item in listed.split(","):
                item = item.strip()
                if not item or item in ("…", "...") or "c" in item \
                        or "e" in item:
                    continue
                if "~" in item:
                    low, high = item.split("~")
                    places = len(low.partition(".")[2])
                    step = 10 ** places
                    first = round(float(low) * step)
                    last = round(float(high) * step)
                    for value in range(first, last + 1):
                        samples.append((category, decimal_text(value,
                                                               places)))
                else:
                    samples.append((category, item))
    return samples


def decimal_text(value, places):
    if not places:
        return str(value)
    whole, part = divmod(value, 10 ** places)
    return "%d.%0*d" % (whole, places, part)


def locale_names(repository):
    """The locales CLDR's decimal tests name, in their order."""
    names = []
    for _, fields in repository.tests:
        if fields[0] not in names:
            names.append(fields[0])
    return sorted(names)


# ---------------------------------------------------------------- writing

def literal(value):
    """A Landin text literal of VALUE."""
    out = []
    for character in value:
        scalar = ord(character)
        if scalar in ESCAPED or scalar < 0x20 or 0x7F <= scalar < 0xA0:
            out.append("\\u{%x}" % scalar)
        else:
            out.append(character)
    return '"%s"' % "".join(out)


def wrapped(opening, items, closing, indent, alone=False):
    """OPENING, the items separated by commas, and CLOSING, broken into
    lines of at most 79 columns; with ALONE the items begin on the line
    after OPENING."""
    lines = []
    current = opening
    if alone:
        lines.append(opening)
        current = indent
    for index, item in enumerate(items):
        piece = item + ("," if index + 1 < len(items) else closing)
        if len(current) + 1 + len(piece) > 79 and current.strip() not in (
                opening.strip(), ""):
            lines.append(current.rstrip())
            current = indent + piece
        else:
            joiner = "" if current.endswith(("(", "[")) else " "
            if current == indent:
                joiner = ""
            current += joiner + piece
    lines.append(current)
    return lines


HEADER = """\
--  strings/locale's locales, generated by scripts/cldr_locales.py from the
--  Unicode Common Locale Data Repository {version}:
--  {url}
--  SHA-256 {sha256}.
--  Do not edit it: change the pin in the generator and run it again.
--  The values are Unicode, Inc.'s, copyright 1991-2026, under the Unicode
--  License V3, whose notice is strings/locale/LICENSE.unicode.
--
--  Each locale is a public value whose `conventions` function returns its
--  data, and a program links the data only of the locales it names
--  (D296): one that names `de` carries German's patterns and nobody
--  else's.  The patterns and the plural rules are CLDR's own text, read
--  when a number is written (D3256).
"""


def alias_table(repository, locales):
    """(alias, language) for each language subtag CLDR replaces by one of
    the locales' languages alone, "iw" by "he", or whose parent locale is
    one of them, "nb" by "no"."""
    languages = {locale.language for locale in locales}
    found = {alias: replacement
             for alias, replacement in repository.aliases.items()
             if replacement in languages and alias.isalpha()
             and alias.islower()}
    #  A language CLDR keeps as a locale of its own whose parent is one of
    #  the locales' languages, Norwegian Bokmål's "nb" under "no", takes
    #  that language's data.
    for child, parent in repository.parents.items():
        if child.isalpha() and child not in languages and parent in languages:
            found.setdefault(child, parent)
    return sorted(found.items())


def render(locales, likely, aliases, version=VERSION, url=URL,
           sha256=SHA256):
    lines = HEADER.format(version=version, url=url, sha256=sha256).split(
        "\n")[:-1]
    shared = {}
    arrays = []

    def array_of(kind, owner, element, items):
        key = (kind, tuple(items))
        if key in shared:
            return shared[key]
        name = "%s_%s" % (owner, kind)
        shared[key] = (name, len(items))
        arrays.append((name, element, items))
        return shared[key]

    for locale in locales:
        name = locale.identifier()
        rules = array_of("rules", name, "plural_rule", [
            "(category: %s, condition: %s)" % (category, literal(condition))
            for category, condition in locale.rules])
        short = array_of("short", name, "compact_pattern", [
            "(magnitude: %d, category: %s, pattern: %s)"
            % (magnitude, category, literal(pattern))
            for magnitude, category, pattern in locale.compact["short"]])
        long = array_of("long", name, "compact_pattern", [
            "(magnitude: %d, category: %s, pattern: %s)"
            % (magnitude, category, literal(pattern))
            for magnitude, category, pattern in locale.compact["long"]])
        lines.append("")
        lines.append("--- %s: %s." % (locale.tag, locale.description))
        lines.append("public %s: locale = (conventions: %s_conventions)"
                     % (name, name))
        lines.append("")
        lines.append("%s_conventions: () -> (result: conventions) ="
                     % name)
        fields = [
            "tag: %s" % literal(locale.tag),
            "language: %s" % literal(locale.language),
            "script: %s" % literal(locale.script),
            "region: %s" % literal(locale.region),
            "digits: %s" % literal(locale.digits)]
        fields += ["%s: %s" % (field, literal(locale.symbols[field]))
                   for field in ("decimal", "group", "plus", "minus",
                                 "percent", "exponent", "infinity", "nan")]
        fields += [
            "minimum_grouping: %d" % locale.minimum_grouping,
            "decimal_pattern: %s" % literal(locale.decimal_pattern),
            "percent_pattern: %s" % literal(locale.percent_pattern),
            "short_patterns: %s" % sliced(short),
            "long_patterns: %s" % sliced(long),
            "plural_rules: %s" % sliced(rules)]
        lines += wrapped("    result = (", fields, ")", " " * 14)
        lines.append("end %s_conventions" % name)
    lines.append("")
    for name, element, items in arrays:
        if not items:
            continue
        lines += wrapped("%s: [%d]%s = [" % (name, len(items), element),
                         items, "]", "    ", alone=True)
    lines.append("")
    lines.append("--  Every locale, in the order of their tags.")
    lines += wrapped("every_locale: [%d]locale = [" % len(locales),
                     [locale.identifier() for locale in locales], "]",
                     "    ", alone=True)
    lines.append("")
    lines.append("--- Every locale this module holds, from CLDR %s, in the"
                 % version)
    lines.append("--- order of their tags: what `choose` takes to choose"
                 " among them all.")
    lines.append("--- A program that names it carries every locale's"
                 " data.")
    lines.append("public every: () -> (result: []locale) =")
    lines.append("    result = every_locale[0..<%d]" % len(locales))
    lines.append("end every")
    lines.append("")
    lines.append("--  The script CLDR's likely subtags give a language that"
                 " more than one")
    lines.append("--  of the locales writes in more than one script, alone"
                 " and in a region.")
    lines += wrapped("likely_scripts: [%d]likely_script = [" % len(likely),
                     ["(language: %s, region: %s, script: %s)"
                      % (literal(language), literal(region), literal(script))
                      for language, region, script in likely], "]", "    ",
                     alone=True)
    lines.append("")
    lines.append("--  The language subtags CLDR replaces by one of the"
                 " locales' languages:")
    lines.append("--  deprecated, overlong and macrolanguage codes, \"iw\""
                 " for \"he\", and")
    lines.append("--  the languages whose parent locale is one of them,"
                 " \"nb\" for \"no\".")
    lines += wrapped("language_aliases: [%d]language_alias = [" % len(aliases),
                     ["(alias: %s, language: %s)" % (literal(alias),
                                                     literal(language))
                      for alias, language in aliases], "]", "    ",
                     alone=True)
    return "\n".join(lines) + "\n"


def sliced(array):
    name, count = array
    if count == 0:
        return "[]"
    return "%s[0..<%d]" % (name, count)


def likely_table(repository, locales):
    """(language, region, script) for each language whose locales here are
    written in more than one script: the language alone, and each region
    CLDR's likely subtags name for it."""
    scripts = {}
    for locale in locales:
        scripts.setdefault(locale.language, set()).add(locale.script)
    table = []
    for language in sorted(scripts):
        if len(scripts[language]) < 2:
            continue
        for key, target in sorted(repository.likely.items()):
            parts = key.split("_")
            if parts[0] != language or len(parts) > 2:
                continue
            region = parts[1] if len(parts) == 2 else ""
            if len(region) == 4:
                continue
            found = target.split("_")
            table.append((language, region, found[1]))
    return table


# ---------------------------------------------------------------- fixtures

def float_bits(text):
    import struct
    return struct.unpack("<Q", struct.pack("<d", float(text)))[0]


FIXTURE_HELPERS = """
--  The f64 whose bits are `bits`.
float_of: (bits: u64) -> (value: f64) =
    view: ptr f64 = ptr(usize(addr bits))
    value = view.val
end float_of

--  The number a row's style writes.
number_of: (style: u8, using: locale.locale, value: f64)
           -> (result: locale.number) =
    result = if style == 0 then locale.decimal(using, value)
             elsif style == 1 then locale.percent(using, value)
             elsif style == 2 then locale.scientific(using, value)
             elsif style == 3 then locale.compact(using, value)
             else locale.compact_long(using, value) end if
end number_of

public main: () -> (code: i32) =
    code = 1
    mut storage: [256]u8 = zeroed
    for each in rows do
        mut line := text.over(storage[0..<256])
        value: locale.number = number_of(each.style,
                                         locales[usize(each.index)],
                                         float_of(each.bits))
        locale.append(line, value) else begin
            return
        end
        return when cmp.compare(text.used(line), text.bytes(each.expected))
          <> cmp.equal
    end for
    code = 42
end main
"""


def decimal_fixture(title, rows, by_name):
    """A fixture of CLDR's decimal test rows: (locale, style, length,
    input, expected)."""
    names = []
    for row in rows:
        if row[0] not in names:
            names.append(row[0])
    lines = [
        "--  Generated by scripts/cldr_locales.py from CLDR %s's" % VERSION,
        "--  common/testData/decimal; do not edit it.  %s" % title[0]]
    lines += ["--  " + line for line in title[1:]]
    lines += ["import core/cmp", "import strings/locale", "import core/text",
              "",
              "row: type = struct",
              "    index: u8",
              "    style: u8",
              "    bits: u64",
              "    expected: utf8",
              "end row",
              ""]
    lines += wrapped("locales: [%d]locale.locale = [" % len(names),
                     ["locale." + by_name[name].identifier()
                      for name in names], "]", "    ", alone=True)
    lines.append("")
    lines.append("rows: [%d]row = [" % len(rows))
    for index, (name, style, length, value, expected) in enumerate(rows):
        lines.append("    (index: %d, style: %d, bits: 0x%016x, expected: %s)%s"
                     % (names.index(name), STYLES[(style, length)],
                        float_bits(value), literal(expected),
                        "," if index + 1 < len(rows) else "]"))
    lines += FIXTURE_HELPERS.split("\n")
    return "\n".join(lines).rstrip("\n") + "\n"


def fixtures(repository, by_name):
    """{path: text} of every fixture the test data gives."""
    written = {}
    grouped = {name: [] for name in TEST_FILES}
    for name, fields in repository.tests:
        grouped[name].append(fields)
    plans = (
        ("decimals.tsv", "locale-cldr-decimals",
         ["CLDR's decimal test rows: its nine",
          "core locales, each in every style, written by strings/locale and",
          "compared byte for byte with what CLDR expects.  It exits 42 when",
          "every row agrees."]),
        ("decimals_modern_locales.tsv", "locale-cldr-modern",
         ["CLDR's decimal test rows for its",
          "modern locales, part %d of %d, written by strings/locale and",
          "compared byte for byte with what CLDR expects.  It exits 42 when",
          "every row agrees."]),
        ("decimals_extended_numbers.tsv", "locale-cldr-extended",
         ["CLDR's extended decimal test rows,",
          "part %d of %d: edge values in the nine core locales, written by",
          "strings/locale and compared byte for byte with what CLDR expects.",
          "It exits 42 when every row agrees."]))
    for source, stem, title in plans:
        rows = grouped[source]
        parts = (len(rows) + ROWS_PER_FIXTURE - 1) // ROWS_PER_FIXTURE
        for part in range(parts):
            chunk = rows[part * ROWS_PER_FIXTURE:(part + 1)
                         * ROWS_PER_FIXTURE]
            name = stem if parts == 1 else "%s-%d" % (stem, part + 1)
            lines = list(title)
            if parts > 1:
                lines[1] = lines[1] % (part + 1, parts)
            written[FIXTURES / name / "main.ldn"] = decimal_fixture(
                lines, chunk, by_name)
    written[FIXTURES / "locale-plural-samples" / "main.ldn"] = \
        samples_fixture(repository, by_name)
    return written


def samples_fixture(repository, by_name):
    lines = [
        "--  Generated by scripts/cldr_locales.py from CLDR %s's" % VERSION,
        "--  plurals.xml; do not edit it.  Every integer and decimal sample",
        "--  CLDR gives with each cardinal plural rule of the generated",
        "--  locales' languages, written as the sample is, with as many",
        "--  places as it shows, and its category asked of strings/locale.  It",
        "--  exits 42 when every sample is in the category it is listed",
        "--  under.",
        "import strings/locale",
        "import core/text",
        "",
        "sample: type = struct",
        "    index: u8",
        "    category: locale.plural_category",
        "    value: utf8",
        "end sample",
        ""]
    seen = {}
    names = []
    rows = []
    for name in sorted(by_name):
        locale = by_name[name]
        key = tuple(locale.rules)
        if key in seen:
            continue
        seen[key] = name
        names.append(name)
        for category, value in plural_samples(repository, name):
            rows.append((len(names) - 1, category, value))
    lines += wrapped("locales: [%d]locale.locale = [" % len(names),
                     ["locale." + by_name[name].identifier()
                      for name in names], "]", "    ", alone=True)
    lines.append("")
    lines.append("samples: [%d]sample = [" % len(rows))
    for index, (which, category, value) in enumerate(rows):
        lines.append("    (index: %d, category: locale.%s, value: \"%s\")%s"
                     % (which, category, value,
                        "," if index + 1 < len(rows) else "]"))
    lines += SAMPLE_MAIN.split("\n")
    return "\n".join(lines).rstrip("\n") + "\n"


SAMPLE_MAIN = """
--  The number a sample's text writes: its value, at as many places as the
--  text shows after its point.
number_of: (using: locale.locale, value: utf8) -> (result: locale.number) =
    bytes: []u8 = text.bytes(value)
    mut places: usize = 0
    mut point: bool = false
    for byte in bytes do
        if point then inc places end if
        if byte == u8('.') then point = true end if
    end for
    parsed: f64 = text.parse_f64(bytes) else begin
        compiler.unreachable()
    end
    result = locale.with_places(locale.decimal(using, parsed), places)
end number_of

public main: () -> (code: i32) =
    code = 1
    for each in samples do
        found: locale.plural_category =
            locale.plural(number_of(locales[usize(each.index)], each.value))
        return when found <> each.category
    end for
    code = 42
end main
"""


# ---------------------------------------------------------------- checking

def leftovers(written):
    """Generated fixture programs the generator no longer writes."""
    found = []
    for path in sorted(FIXTURES.glob("locale-*/main.ldn")):
        if path in written:
            continue
        if path.read_text().startswith("--  Generated by"
                                       " scripts/cldr_locales.py"):
            found.append(path)
    return found


def write_or_check(written, check):
    """Write each file, or with CHECK say which differ; 1 when any is stale."""
    left = leftovers(written)
    for path in left:
        print("cldr_locales.py: %s is a fixture the generator no longer"
              " writes; remove its directory" % path.relative_to(ROOT),
              file=sys.stderr)
    stale = []
    for path, text in sorted(written.items()):
        if check:
            if not path.exists() or path.read_text() != text:
                stale.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    for path in stale:
        print("cldr_locales.py: %s is not what the pinned release gives;"
              " run scripts/cldr_locales.py --zip cldr-common-%s.zip"
              % (path.relative_to(ROOT), VERSION), file=sys.stderr)
    return 1 if stale or left else 0


def check_form(text=None):
    """Hold locales.ldn to the pin."""
    if text is None:
        if not OUTPUT.exists():
            print("cldr_locales.py: %s is missing" % OUTPUT.relative_to(ROOT),
                  file=sys.stderr)
            return 1
        text = OUTPUT.read_text()
    header = HEADER.format(version=VERSION, url=URL, sha256=SHA256)
    if not text.startswith(header):
        print("cldr_locales.py: locales.ldn's header does not name the"
              " pinned release %s" % VERSION, file=sys.stderr)
        return 1
    return 0


def generate(repository):
    """{path: text} of every file the release gives."""
    names = locale_names(repository)
    locales = [Locale(repository, name) for name in names]
    by_name = {locale.name: locale for locale in locales}
    written = {OUTPUT: render(locales, likely_table(repository, locales),
                              alias_table(repository, locales))}
    written.update(fixtures(repository, by_name))
    return written


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--fetch", metavar="DIR", nargs="?", const="")
    source.add_argument("--zip", metavar="PATH")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    try:
        path = options.zip
        if options.fetch is not None:
            path = fetch(options.fetch or None)
        if path is None:
            if not options.check:
                parser.error("name the release with --zip or --fetch")
            return check_form()
        repository = Repository(read_archive(path))
        return write_or_check(generate(repository), options.check)
    except GeneratorError as problem:
        print("cldr_locales.py: %s" % problem, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
