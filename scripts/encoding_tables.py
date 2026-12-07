#!/usr/bin/env python3
"""Write strings/encoding's tables, and its fixtures, from pinned mapping tables.

    scripts/encoding_tables.py --fetch [DIR]
    scripts/encoding_tables.py --inputs DIR
    scripts/encoding_tables.py --inputs DIR --check
    scripts/encoding_tables.py --check

The tables come from ICU's mapping tables at the commit ICU pins below and
Unicode's ISO 8859-16 table, both under the Unicode License V3, read and
never typed by hand, and are laid out as the Encoding Standard's indexes
are, so that strings/encoding's decoders and encoders follow the standard's
algorithms over them (D3241).  The standard's own indexes, at the commit
WHATWG pins, and the web-platform-tests' cases, at WPT's, are the fixtures'
oracle only: scripts/encoding_oracle.py runs the standard's algorithms over
its indexes with scripts/encoding_differences.json applied, the pointers
where strings/encoding's mappings differ, so that each fixture expects every
difference by name.  `--fetch` downloads every pinned file into DIR, or
the inputs cache, $LANDIN_INPUTS or ~/.cache/landin/inputs, keeping those
already there; `--inputs` names a directory holding them.  Each file's
SHA-256 must be the pinned one before a byte of it is read.

It writes the tables of strings/encoding and of its submodules chinese,
japanese and korean, each a tables.ldn private to its module, the
`encoding-*` runtime fixtures under compiler/tests/fixtures/runtime/ and
the differences.  `--check` compares every one of those files with what
the inputs give instead of writing them.  With no inputs named, `--check`
holds each file to having been written under the pins below.
scripts/tests/test_encoding_tables.py runs that check, and holds the
oracle to the web-platform-tests' expected results.

A table is a `[]u8` literal of little-endian 16-bit entries, which the
compiler reads far faster than an array of numbers (D3237).  An index for
decoding holds each pointer's code point, zero for none; an order for
encoding holds the pointers the encoder writes, ordered by their code
points, so that a binary search through the decoding table finds a code
point's pointer without a second copy of the code points.

Standard library only, so it runs wherever check.py does.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import encoding_oracle as oracle  # noqa: E402

MODULE = ROOT / "strings/encoding"
FIXTURES = ROOT / "compiler/tests/fixtures/runtime"

WHATWG = "7d2e3e08e11f57ba1b080390b490d53648c6f69c"
WHATWG_URL = "https://raw.githubusercontent.com/whatwg/encoding/%s/%s"
WPT = "5b995ec7ca0b229bebf7af721340a314fd28cf3b"
WPT_URL = ("https://raw.githubusercontent.com/web-platform-tests/wpt/%s/"
           "encoding/%s")

#  Every input, by the name it is kept under, with its SHA-256.
WHATWG_FILES = {
    "LICENSE":
        "85dc6f5ccb57a6fe8c33d158f9fc8fc7ee5655a5d3db2cdd131c6a3d0f48a864",
}
WPT_FILES = {
    "iso-2022-jp-decoder.any.js":
        "58a1d6da949d4bd09f966dc5c311624efba887474fa26310127d8e07417a704d",
    "legacy-mb-schinese/gb18030/gb18030-decoder.any.js":
        "c7871d3d6fcf91b59519ae299ca620d912760f4d47d4656026f73d4a207ec11d",
}
INDEXES = (
    "big5", "euc-kr", "gb18030-ranges", "gb18030", "ibm866",
    "iso-2022-jp-katakana", "iso-8859-10", "iso-8859-13", "iso-8859-14",
    "iso-8859-15", "iso-8859-16", "iso-8859-2", "iso-8859-3", "iso-8859-4",
    "iso-8859-5", "iso-8859-6", "iso-8859-7", "iso-8859-8", "jis0208",
    "jis0212", "koi8-r", "koi8-u", "macintosh", "windows-1250",
    "windows-1251", "windows-1252", "windows-1253", "windows-1254",
    "windows-1255", "windows-1256", "windows-1257", "windows-1258",
    "windows-874", "x-mac-cyrillic")
INDEX_SHA256 = {
    "big5":
        "08e24270c8e95d998c994c03f907e972480dc01f58743e078654cc466203c8ff",
    "euc-kr":
        "89af20dd867c84cefb710b1790229786cfef2bf11916361a210d81b90381e267",
    "gb18030-ranges":
        "874c6b6f6f74cf7d427ad228d5b41ddd9354fffd92a2259bf429f86e6baa7a1e",
    "gb18030":
        "746b3c55f1a8ec4b90b451f384437a17fd37cd51cd668456a28071a758d10784",
    "ibm866":
        "1796f4955dbc5c94e3951a940e9250c819580ce5dd1c9ac396ef73a26e938264",
    "iso-2022-jp-katakana":
        "185c3c20c896eca514cde0aabf570523d3ae3624d0a3d39f71455f2d3ff0e207",
    "iso-8859-10":
        "6c1863fca2ad99eed23cc77cce075fcd3cac6bd7b50a584d3067456c2180f16e",
    "iso-8859-13":
        "5c5fe48042ef633a88d1aeed72dd3a2e1fb5202b70c5b7696b53e76ac5e56752",
    "iso-8859-14":
        "310ec047fbd33d8c02de309f0bc8562e453e7d873cc2093005a5d954fc8f0032",
    "iso-8859-15":
        "1171d20bd7c98b5755e8802480d2799527a99847531284cd8d860ffda7cde449",
    "iso-8859-16":
        "e7bee177fdf60c5167b7c44351cd25f51caf9780889493c7855c0eb222a31660",
    "iso-8859-2":
        "86a09a772c5ff8631dc47b8838f0b7751dc31d53fd2eb4262f0fc858e638468b",
    "iso-8859-3":
        "d49c03f3e8cab4fbf861b4471ce121beb937dbd56dfd3106b997326c4b97da0d",
    "iso-8859-4":
        "d93b8b6606e1a12ccf28418a629911b497cb7a354c8a740207992059c50917b3",
    "iso-8859-5":
        "b42bf0bb8d49701efbd8c0fb2bc7330985ce84c576ac51efe86aeff6b47aea5d",
    "iso-8859-6":
        "84b979a90c6a4fb2a2dffe37994647cd4836f918550b46d329b0d798f4b84d52",
    "iso-8859-7":
        "fc1d4295d73dfd0dd6e1b2c2ee3de7a52c6e94ddb09358161d02a2adb08a5151",
    "iso-8859-8":
        "25a8f4366e7935f2c5d59f34e59c400683a1df86546776e7d4e527ae7235cc9e",
    "jis0208":
        "341dcde7e8b984e9c7bbf5ed75c8da7c6087d47083a1a2b3ed558bfd5bef9468",
    "jis0212":
        "6ac698a473822b282ff4f4d4f17873b970612ef9bd232e03941854c09b67c7ee",
    "koi8-r":
        "482889b92f244a03fd33ceee13a248a5fd479a3d1633019cc3b21910b8824f52",
    "koi8-u":
        "3b8bfcaa2b7fb125e9790cc4964c4c9e51eee2c9c6e2a80ba7dfd8901546a2c6",
    "macintosh":
        "5e2b0aa162f3032cf6c96a119f59f698da80c16d58014080a6bd246d7ade3c38",
    "windows-1250":
        "857f28be0681aae376f1671ab388d8e141cff9648a68803b53887bfdf950f464",
    "windows-1251":
        "bf29b6293d8b5f8011804c575b78a3b589a3fd6a4ace29ff788e3445157a13c0",
    "windows-1252":
        "2c5fa192d566f92b8b9e6e116255b1f94016b4ece5b9dacb3b98be70b8c60795",
    "windows-1253":
        "38390cd918ac2c78c47be62bd486598e7d129e0adceb140c8a7f0165ddbbf3f5",
    "windows-1254":
        "88b7acb81b616bec879521d371eee5766b9306eb050b814e4dce9468e0725822",
    "windows-1255":
        "4a3ca10dd8ef4ce06b929f6bf66d7ea8932ab3c06e07162b0f8a9536a692e6ac",
    "windows-1256":
        "a3e9e6fcf4c3eda90275c791d5d7dad08700374ebe67b17cabdfff1e48f984c1",
    "windows-1257":
        "7e56420f3460befff856365b37733f9eabc1342e82be5999ce34c5eb518fddda",
    "windows-1258":
        "2236cdac45f5970629881d09908d13af96965f1c67617160734cbefb54aa3176",
    "windows-874":
        "81b42398e8bef2acc004f38ed6ae2c4d162dfdc367e5ddfcb1cb752ac8814a1e",
    "x-mac-cyrillic":
        "a01be0035d0cfbb8da0af780eeb6e7c6169ab26d748d03d15ccd4cd969c5b786",
}


#  The sources of strings/encoding's tables (D3241): ICU's mapping tables and
#  Unicode's ISO 8859-16 table, both under the Unicode License V3, which
#  D2814 admits.  The WHATWG files above are the fixtures' oracle only.
ICU = "9125b24c717865ec53c258a3fd48a7a2fb1ca365"
ICU_URL = ("https://raw.githubusercontent.com/unicode-org/icu/%s/icu4c/source/"
           "data/mappings/%s")
ICU_FILES = {
    "euc-jp-2007.ucm":
        "f1ccde011c48db8670930174bf4003d1b6d447d38d5dbffb514132f167005617",
    "gb18030-2022.ucm":
        "50b16dfde5438f4c63ff59adcf3a5a6d8d3e6987f2b7c31e4383aaa5a6f6b6e8",
    "ibm-1089_P100-1995.ucm":
        "9916a3efd22de110e21424d3e1ee6b006c4376ef4bab93feaf3d69fa53f919b9",
    "ibm-1168_P100-2002.ucm":
        "bd0313d52113a6cff6ef7b8b61c3a534337331bddf5fdb35617b5673160c2f51",
    "ibm-1375_P100-2008.ucm":
        "de7a6afbaa2d4a26bd6f3e6e9203f8939cc19686f213383de46c2a02c827122a",
    "ibm-5012_P100-1999.ucm":
        "425c915b6b0fedfb6d81c9b6529d78cd79a9ecd8af12b229eeaffb014e5c503b",
    "ibm-5346_P100-1998.ucm":
        "71a4989c294fd558ab0ad0bbaf675921fe0a69780a4768717fbc01ef0fa04523",
    "ibm-5347_P100-1998.ucm":
        "d6aaee1a97b0b1ba6a160aa782621c23a5bc69ab2f968f1ee4d70a3abd630896",
    "ibm-5348_P100-1997.ucm":
        "0cb78df441abe93cdd36332fd032344821460b09337f89fbf8f69da72a3ea818",
    "ibm-5349_P100-1998.ucm":
        "1df643311c1f25399a039f71525068e659bcbe3eff68c620190b75906212d1fa",
    "ibm-5350_P100-1998.ucm":
        "c7fb7d076cf2d79c9db2e8ca102781df2e24aef9380231431ff634c0d37dccd8",
    "ibm-5351_P100-1998.ucm":
        "1677d749b88d2b409a3a10471f5baa05d7cdc0e7211ee4ea854fa0cbb38203a0",
    "ibm-5352_P100-1998.ucm":
        "db1d3983738fbc5db26ff6e6c5d3ce43c44545f42f76abe5c6803519c383221a",
    "ibm-5353_P100-1998.ucm":
        "7c23e055744ef6f0f5436b6e8a83f3694c5c4ecc51d9bfdb5a30146634b6bdc0",
    "ibm-5354_P100-1998.ucm":
        "a1aa3fc2b8a771aeed7f169bcbf6bc92d475f3fd17aa614f258afdb221488bfa",
    "ibm-866_P100-1995.ucm":
        "6924cddc54590c8be982c79a5784cde236fb7c65061c006f83f12fa89e241c2c",
    "ibm-878_P100-1996.ucm":
        "8ab0e540305de1712a6329da7a03d2320919f8772c2809ae1088008e86851147",
    "ibm-9005_X110-2007.ucm":
        "f103a0c2043b658323884026f5f4328dc10a451ccccfe521018e88d88b17e5f3",
    "ibm-912_P100-1995.ucm":
        "f93db72a786d8af2924178cc8423e79c4b6219f4ea9ff66523adf1cb4194ece0",
    "ibm-913_P100-2000.ucm":
        "4914424df9ada96ae17eae68754f19701d7c1f6124693fc5b7889843119a8da2",
    "ibm-914_P100-1995.ucm":
        "48fc704bb597b0a7ee50265d1120b11aec82509ed7f4b09f813ff9299eebcf9b",
    "ibm-915_P100-1995.ucm":
        "0dd1b9dbe2345aa647df12bbc790f5169e32e3c125b86adca1d81a6baa41ef3e",
    "ibm-921_P100-1995.ucm":
        "d2dd80d6fe706f886f1dac76dd7d43fa38c43769fc5589a655f4a76d4a0afa87",
    "ibm-923_P100-1998.ucm":
        "6808d8015c0c7b979192d3a9438d214ef2e77f377f8b960bb5b235ae2085b895",
    "ibm-943_P15A-2003.ucm":
        "6fe621b57d4d9f7aa13ba9629fbdbda11467c4e9a74d3ae79ba3dedc876bfd8f",
    "iso-8859_10-1998.ucm":
        "6d4fa724622cd2828aaa476e5a48af27f97cb1024b1c569d736c600141edbcda",
    "iso-8859_14-1998.ucm":
        "d219441ef482ce23f96c9542e79c94b6b932915c766cf05b6c18e14c361095f8",
    "macos-0_2-10.2.ucm":
        "540581e47f329cd534849d42a80816db34b37c731e4cb0e399aff37f8d028c77",
    "macos-7_3-10.2.ucm":
        "de819fcdee071431ef80bb394dc9334a3a5fb2d60c50f10644bdf38a69d75fb7",
    "windows-874-2000.ucm":
        "852cedb7949991c60c4d9e37fbea31110919a46761e35e702e9b26889029d204",
    "windows-949-2000.ucm":
        "954a3fe3c8e3d0cbd7559dd8c7c3c4ca1fa7ffdfd7374f7259fa0f237908cb16",
}
UNICODE_8859_16 = "https://www.unicode.org/Public/MAPPINGS/ISO8859/8859-16.TXT"
UNICODE_8859_16_SHA256 = (
    "9164ce844b2bf3f56805c2e9ab8453cc53868757e7f75c4b8dcee7376894d55c")


class GeneratorError(Exception):
    """An input the generator refuses, and why."""


# ---------------------------------------------------------------- inputs

def pinned():
    """Every pinned file: (kept name, URL, SHA-256)."""
    files = []
    for name, digest in sorted(WHATWG_FILES.items()):
        files.append((name, WHATWG_URL % (WHATWG, name), digest))
    for index in INDEXES:
        name = "index-%s.txt" % index
        files.append((name, WHATWG_URL % (WHATWG, name),
                      INDEX_SHA256[index]))
    for path, digest in sorted(WPT_FILES.items()):
        files.append(("wpt-" + path.rsplit("/", 1)[-1], WPT_URL % (WPT, path),
                      digest))
    for name, digest in sorted(ICU_FILES.items()):
        files.append(("icu-" + name, ICU_URL % (ICU, name), digest))
    files.append(("unicode-8859-16.TXT", UNICODE_8859_16,
                  UNICODE_8859_16_SHA256))
    return files


def cached_inputs():
    """Where `--fetch` without a directory puts the pinned files."""
    named = os.environ.get("LANDIN_INPUTS")
    root = (pathlib.Path(named) if named
            else pathlib.Path.home() / ".cache/landin/inputs")
    return root / ("encoding-%s-%s" % (ICU[:8], WHATWG[:8]))


class Inputs:
    """The pinned files of one directory, each checked before it is read."""

    def __init__(self, directory):
        self.directory = pathlib.Path(directory)
        self.digests = {name: digest for name, _, digest in pinned()}
        self.texts = {}

    def read(self, name):
        if name not in self.texts:
            if name not in self.digests:
                raise GeneratorError("%s is not a pinned input" % name)
            path = self.directory / name
            if not path.exists():
                raise GeneratorError("%s is missing; run"
                                     " scripts/encoding_tables.py --fetch"
                                     % path)
            data = path.read_bytes()
            found = hashlib.sha256(data).hexdigest()
            if found != self.digests[name]:
                raise GeneratorError("%s has SHA-256 %s, not the pinned %s"
                                     % (path, found, self.digests[name]))
            self.texts[name] = data.decode("latin-1" if name.endswith(".ucm")
                                           else "utf-8")
        return self.texts[name]


def fetch(directory=None):
    """Download every pinned file DIRECTORY lacks, then check them all."""
    directory = pathlib.Path(directory) if directory else cached_inputs()
    directory.mkdir(parents=True, exist_ok=True)
    for name, url, _ in pinned():
        if (directory / name).exists():
            continue
        with urllib.request.urlopen(url) as response:
            (directory / name).write_bytes(response.read())
    inputs = Inputs(directory)
    for name, _, _ in pinned():
        inputs.read(name)
    return directory


# ---------------------------------------------------------------- the data

#  The ICU table each single-byte encoding's mappings come from; ISO-8859-16
#  comes from Unicode's own table, and ISO-8859-8-I reads ISO-8859-8's.
SINGLE_BYTE_SOURCES = {
    "IBM866": "ibm-866_P100-1995", "ISO-8859-2": "ibm-912_P100-1995",
    "ISO-8859-3": "ibm-913_P100-2000", "ISO-8859-4": "ibm-914_P100-1995",
    "ISO-8859-5": "ibm-915_P100-1995", "ISO-8859-6": "ibm-1089_P100-1995",
    "ISO-8859-7": "ibm-9005_X110-2007", "ISO-8859-8": "ibm-5012_P100-1999",
    "ISO-8859-10": "iso-8859_10-1998", "ISO-8859-13": "ibm-921_P100-1995",
    "ISO-8859-14": "iso-8859_14-1998", "ISO-8859-15": "ibm-923_P100-1998",
    "KOI8-R": "ibm-878_P100-1996", "KOI8-U": "ibm-1168_P100-2002",
    "macintosh": "macos-0_2-10.2", "windows-874": "windows-874-2000",
    "windows-1250": "ibm-5346_P100-1998", "windows-1251": "ibm-5347_P100-1998",
    "windows-1252": "ibm-5348_P100-1997", "windows-1253": "ibm-5349_P100-1998",
    "windows-1254": "ibm-5350_P100-1998", "windows-1255": "ibm-5351_P100-1998",
    "windows-1256": "ibm-5352_P100-1998", "windows-1257": "ibm-5353_P100-1998",
    "windows-1258": "ibm-5354_P100-1998", "x-mac-cyrillic": "macos-7_3-10.2",
}
#  The multi-byte indexes: the ICU table and how a sequence of its bytes
#  is the index's pointer.
GB18030_SOURCE = "gb18030-2022"
BIG5_SOURCE = "ibm-1375_P100-2008"
EUC_KR_SOURCE = "windows-949-2000"
JIS0208_SOURCE = "ibm-943_P15A-2003"
JIS0212_SOURCE = "euc-jp-2007"

UCM_LINE = re.compile(r"^((?:<U[0-9A-F]+>)+)\s+((?:\\x[0-9A-F]{2})+)\s+\|(\d)",
                      re.MULTILINE)


def ucm(text):
    """(scalars, bytes, flag) of each mapping line of an ICU .ucm table."""
    for scalars, data, flag in UCM_LINE.findall(text):
        yield ([int(value, 16) for value in re.findall(r"U([0-9A-F]+)",
                                                       scalars)],
               bytes(int(value, 16) for value in data.split("\\x")[1:]),
               int(flag))


def decodes(text):
    """The bytes -> scalar mappings a decoder reads from a .ucm table: its
    round trips, |0, and its decoding-only mappings, |3."""
    found = {}
    for scalars, data, flag in ucm(text):
        if flag in (0, 3) and len(scalars) == 1:
            found.setdefault(data, scalars[0])
    return found


def two_byte_pointer(kind, data):
    """The index pointer of a two-byte sequence, as the encoding's decoder
    computes it, or None."""
    if len(data) != 2:
        return None
    lead, trail = data
    if kind == "gb18030" and 0x81 <= lead <= 0xFE and (
            0x40 <= trail <= 0x7E or 0x80 <= trail <= 0xFE):
        return (lead - 0x81) * 190 + trail - (0x40 if trail < 0x7F else 0x41)
    if kind == "big5" and 0x81 <= lead <= 0xFE and (
            0x40 <= trail <= 0x7E or 0xA1 <= trail <= 0xFE):
        return (lead - 0x81) * 157 + trail - (0x40 if trail < 0x7F else 0x62)
    if kind == "euc-kr" and 0x81 <= lead <= 0xFE and 0x41 <= trail <= 0xFE:
        return (lead - 0x81) * 190 + trail - 0x41
    if kind == "jis0208" and (0x81 <= lead <= 0x9F or 0xE0 <= lead <= 0xFC) \
            and (0x40 <= trail <= 0x7E or 0x80 <= trail <= 0xFC):
        pointer = ((lead - (0x81 if lead < 0xA0 else 0xC1)) * 188 + trail
                   - (0x40 if trail < 0x7F else 0x41))
        #  Shift_JIS's user-defined area, which the decoder maps by
        #  arithmetic, is no part of index jis0208.
        return None if 8836 <= pointer <= 10715 else pointer
    return None


class Sources:
    """strings/encoding's indexes, in the layout of the standard's index files,
    built from the ICU and Unicode tables (D3241)."""

    def __init__(self, inputs):
        self.inputs = inputs
        self.texts = {}

    def icu(self, name):
        return self.inputs.read("icu-%s.ucm" % name)

    def index(self, name):
        """{pointer: code point} of the index NAME."""
        if name in SINGLE_INDEX_NAMES:
            return self.single_byte(SINGLE_INDEX_NAMES[name])
        if name == "gb18030-ranges":
            return self.ranges()
        if name == "iso-2022-jp-katakana":
            return self.katakana()
        if name == "jis0212":
            found = {}
            for data, point in decodes(self.icu(JIS0212_SOURCE)).items():
                if len(data) == 3 and data[0] == 0x8F and 0xA1 <= data[1] \
                        <= 0xFE and 0xA1 <= data[2] <= 0xFE:
                    found[(data[1] - 0xA1) * 94 + data[2] - 0xA1] = point
            return found
        source = {"gb18030": GB18030_SOURCE, "big5": BIG5_SOURCE,
                  "euc-kr": EUC_KR_SOURCE, "jis0208": JIS0208_SOURCE}[name]
        found = {}
        for data, point in decodes(self.icu(source)).items():
            pointer = two_byte_pointer(name, data)
            if pointer is not None:
                found[pointer] = point
        return found

    def single_byte(self, name):
        if name == "ISO-8859-16":
            found = {}
            for line in self.inputs.read("unicode-8859-16.TXT").splitlines():
                parts = line.split("#", 1)[0].split()
                if len(parts) >= 2 and int(parts[0], 16) >= 0x80:
                    found[int(parts[0], 16) - 0x80] = int(parts[1], 16)
            return found
        found = {}
        for data, point in decodes(self.icu(SINGLE_BYTE_SOURCES[name])).items():
            if len(data) == 1 and data[0] >= 0x80:
                found[data[0] - 0x80] = point
        return found

    def ranges(self):
        """Index gb18030 ranges, from the four-byte sequences GB 18030
        defines: those ICU's table lists, and the rest of the code points
        below U+10000 that no one- or two-byte sequence maps either way,
        in order, from pointer 0 to 39419; then plane 1 on from 189000."""
        listed, near = {}, set()
        for scalars, data, flag in ucm(self.icu(GB18030_SOURCE)):
            if len(data) <= 2:
                near.add(scalars[0])
            elif len(data) == 4 and flag in (0, 3):
                pointer = ((data[0] - 0x81) * 12600 + (data[1] - 0x30) * 1260
                           + (data[2] - 0x81) * 10 + data[3] - 0x30)
                listed[pointer] = scalars[0]
        taken = set(listed.values())
        rest = iter(point for point in range(0x80, 0x10000)
                    if not 0xD800 <= point <= 0xDFFF and point not in near
                    and point not in taken)
        points = [listed[pointer] if pointer in listed else next(rest)
                  for pointer in range(39420)]
        if next(rest, None) is not None:
            raise GeneratorError("gb18030's four-byte sequences leave code"
                                 " points below U+10000 unmapped")
        #  Pointer 7457 is U+E7C7 by the decoder's and the encoder's own
        #  rule, the 2005 edition's change; the table keeps the run through
        #  it, so that both its columns ascend and a search finds a range.
        if points[7457] == 0xE7C7:
            points[7457] = points[7456] + 1
        found = {}
        for pointer, point in enumerate(points):
            if pointer == 0 or point != points[pointer - 1] + 1:
                found[pointer] = point
        found[189000] = 0x10000
        starts = sorted(found)
        if any(found[left] >= found[right]
               for left, right in zip(starts, starts[1:])):
            raise GeneratorError("index gb18030 ranges' code points do not"
                                 " ascend with its pointers")
        return found

    def side(self):
        """gb18030's two-byte sequences that encode a Private Use scalar the
        2005 edition gave them: the table's encoding-only mappings, |1."""
        return sorted((scalars[0], (data[0], data[1]))
                      for scalars, data, flag in ucm(self.icu(GB18030_SOURCE))
                      if flag == 1 and len(data) == 2)

    def katakana(self):
        """Half-width katakana as their full-width forms, by their
        compatibility decompositions, but U+FF9E and U+FF9F as the spacing
        marks U+309B and U+309C, as ISO-2022-JP's encoder writes them."""
        import unicodedata
        found = {}
        for point in range(0xFF61, 0xFFA0):
            if point in (0xFF9E, 0xFF9F):
                found[point - 0xFF61] = 0x309B + point - 0xFF9E
                continue
            found[point - 0xFF61] = ord(unicodedata.normalize(
                "NFKC", chr(point)))
        return found

    def read(self, name):
        """The text of index file NAME, rendered as the standard writes it,
        so that encoding_oracle.Indexes reads it."""
        if name not in self.texts:
            match = re.fullmatch(r"index-(.+)\.txt", name)
            if match is None:
                raise GeneratorError("%s is no index" % name)
            self.texts[name] = "".join(
                "%d\t0x%04X\n" % (pointer, point)
                for pointer, point in sorted(self.index(match.group(1)).items()))
        return self.texts[name]


SINGLE_INDEX_NAMES = {oracle.single_byte_index(name): name
                      for name in oracle.SINGLE_BYTE if name != "ISO-8859-8-I"}
DIFFERENCES = ROOT / "scripts/encoding_differences.json"


def differences(sources, inputs):
    """Where strings/encoding's indexes differ from the standard's: for each
    index, each pointer whose code point differs and strings/encoding's code
    point there, null where it has none."""
    found = {}
    for index in INDEXES:
        ours = sources.index(index)
        theirs = oracle.parse_index(inputs.read("index-%s.txt" % index))
        if index == "gb18030-ranges":
            indexes = [oracle.Indexes({"index-gb18030-ranges.txt": text}
                                      .__getitem__)
                       for text in (sources.read("index-gb18030-ranges.txt"),
                                    inputs.read("index-gb18030-ranges.txt"))]
            changed = {pointer: indexes[0].ranges_point(pointer)
                       for pointer in range(39420)
                       if indexes[0].ranges_point(pointer)
                       != indexes[1].ranges_point(pointer)}
        else:
            changed = {pointer: ours.get(pointer)
                       for pointer in sorted(set(ours) | set(theirs))
                       if ours.get(pointer) != theirs.get(pointer)}
        if changed:
            found[index] = {str(pointer): point
                            for pointer, point in sorted(changed.items())}
    return found


def patched(inputs, recorded):
    """The standard's index files with the recorded differences applied:
    what the oracle reads, so that each fixture expects them."""
    def read(name):
        text = inputs.read(name)
        match = re.fullmatch(r"index-(.+)\.txt", name)
        if match is None or match.group(1) not in recorded:
            return text
        if match.group(1) == "gb18030-ranges":
            return text
        entries = oracle.parse_index(text)
        for pointer, point in recorded[match.group(1)].items():
            if point is None:
                entries.pop(int(pointer), None)
            else:
                entries[int(pointer)] = point
        return "".join("%d\t0x%04X\n" % item for item in sorted(entries.items()))
    return read



class Standard:
    """What the tables and the fixtures need of the pinned inputs."""

    def __init__(self, inputs, recorded=None):
        self.inputs = inputs
        self.sources = Sources(inputs)
        self.ours = oracle.Indexes(self.sources.read)
        if recorded is None:
            recorded = json.loads(DIFFERENCES.read_text())
        self.recorded = recorded
        #  The oracle: the standard's indexes with the recorded differences.
        self.indexes = oracle.Indexes(patched(inputs, recorded))


def identifier(name):
    """The Landin name of an encoding: `Shift_JIS` is `shift_jis`."""
    return name.lower().replace("-", "_")


#  Where each encoding's scheme is, and its Landin expression.
SUBMODULE = {"GBK": "chinese", "gb18030": "chinese", "Big5": "chinese",
             "EUC-JP": "japanese", "ISO-2022-JP": "japanese",
             "Shift_JIS": "japanese", "EUC-KR": "korean"}


def expression(name):
    return "%s.%s" % (SUBMODULE.get(name, "encoding"), identifier(name))


# ---------------------------------------------------------------- rendering

def literal(data):
    """A `[]u8` literal of DATA: printable ASCII as itself, the rest escaped."""
    out = []
    for byte in data:
        if 0x20 <= byte < 0x7F and byte not in (0x22, 0x5C):
            out.append(chr(byte))
        else:
            out.append("\\x%02x" % byte)
    return '"' + "".join(out) + '"'


def pairs(values):
    """Little-endian 16-bit entries."""
    data = bytearray()
    for value in values:
        if not 0 <= value <= 0xFFFF:
            raise GeneratorError("%r does not fit 16 bits" % value)
        data += bytes((value & 0xFF, value >> 8))
    return bytes(data)


def rows(values, indent="    ", limit=79):
    """Comma-separated VALUES wrapped as the generator lays arrays out."""
    lines, line = [], indent
    for index, value in enumerate(values):
        piece = str(value) + ("," if index + 1 < len(values) else "]")
        if len(line) + len(piece) + 1 > limit and line.strip():
            lines.append(line.rstrip())
            line = indent
        line += piece + " "
    lines.append(line.rstrip())
    return lines


def array(name, element, values):
    return ["%s: [%d]%s = [" % (name, len(values), element)] + rows(values)


def header(what):
    return [
        "--  %s, generated by scripts/encoding_tables.py from ICU's" % what,
        "--  mapping tables at commit %s" % ICU,
        "--  and Unicode's ISO 8859-16 table, in the layout of the Encoding",
        "--  Standard's indexes (D3241).",
        "--  Do not edit it: change the pin in the generator and run it again.",
        "--  The mappings are Unicode, Inc.'s and others', under the Unicode",
        "--  License V3, whose notice is strings/encoding/LICENSE.unicode.",
    ]


def wrap(text, prefix="--- ", limit=79):
    words, lines, line = text.split(), [], prefix
    for word in words:
        if len(line) + len(word) > limit and line.strip() != prefix.strip():
            lines.append(line.rstrip())
            line = prefix
        line += word + " "
    lines.append(line.rstrip())
    return lines


def render_single_byte(standard):
    lines = header("strings/encoding's single-byte tables") + [
        "--",
        "--  Each table holds the code point of each byte from 0x80 to 0xFF,",
        "--  zero for a byte the encoding leaves out.  A program links only",
        "--  the tables of the schemes it names (D296).",
        "",
    ]
    for name in oracle.SINGLE_BYTE:
        index = standard.ours.get(oracle.single_byte_index(name))
        table = identifier(name) + "_table"
        lines.append("%s: []u8 = %s" % (
            table, literal(pairs(index.get(at, 0) for at in range(128)))))
        lines += wrap("%s." % name)
        opening = "public %s: scheme = (" % identifier(name)
        under = " " * len(opening)
        lines += [opening + "name: \"%s\", decode: single_decode," % name,
                  under + "encode: single_encode,",
                  under + "table: %s, drops_bom: false)" % table, ""]
    return "\n".join(lines[:-1]) + "\n"


def order(points, pointers):
    """POINTERS ordered by their code points in POINTS, as entries."""
    return sorted(pointers, key=lambda pointer: (points[pointer], pointer))


def first_pointers(index, exclude=None):
    first = {}
    for pointer in sorted(index):
        if exclude and exclude(pointer):
            continue
        first.setdefault(index[pointer], pointer)
    return first


def dense(index, start=0):
    top = max(index) + 1
    return [index.get(pointer, 0) for pointer in range(start, top)]


def render_chinese(standard):
    indexes = standard.ours
    gb = indexes.get("gb18030")
    if any(point > 0xFFFF for point in gb.values()):
        raise GeneratorError("index gb18030 holds a scalar above U+FFFF")
    big5 = indexes.get("big5")
    base = min(big5)
    astral = [point for point in big5.values() if point > 0xFFFF]
    if any(not 0x20000 <= point <= 0x2FFFF for point in astral):
        raise GeneratorError("index Big5 holds a scalar outside planes 0"
                             " and 2")
    low = [point & 0xFFFF for point in dense(big5, base)]
    bits = bytearray((len(low) + 7) // 8)
    for at, pointer in enumerate(range(base, max(big5) + 1)):
        if big5.get(pointer, 0) > 0xFFFF:
            bits[at // 8] |= 1 << (at % 8)
    #  The pointer the standard's "index Big5 pointer" gives each code point.
    written = {}
    for point in set(big5.values()):
        pointer = indexes.big5_pointer(point)
        if pointer is not None:
            written[point] = pointer
    big5_order = sorted(written.values(), key=lambda p: (big5[p], p))
    gb_first = first_pointers(gb)
    ranges = indexes.ranges()
    side = standard.sources.side()
    lines = header("strings/encoding/chinese's tables") + [
        "--",
        "--  gb18030_points holds index gb18030's code point of each pointer",
        "--  and gb18030_order the first pointer of each code point, ordered",
        "--  by code point; ranges_pointers and ranges_points are index",
        "--  gb18030 ranges.  big5_points holds the low sixteen bits of index",
        "--  Big5's code point of each pointer from big5_base on, and",
        "--  big5_astral a bit for each that is in plane 2; big5_order holds",
        "--  the pointer the standard's index Big5 pointer gives each code",
        "--  point, ordered by code point.",
        "",
        "import strings/encoding",
        "",
        "gb18030_points: []u8 = %s" % literal(pairs(dense(gb))),
        "gb18030_order: []u8 = %s" % literal(pairs(
            sorted(gb_first.values(), key=lambda p: (gb[p], p)))),
    ]
    lines += array("ranges_pointers", "u32", [p for p, _ in ranges])
    lines += array("ranges_points", "u32", [c for _, c in ranges])
    lines += array("side_points", "u32", [c for c, _ in side])
    lines += array("side_bytes", "u32",
                   [(first << 8) | second for _, (first, second) in side])
    lines += [
        "big5_base: u32 = %d" % base,
        "big5_points: []u8 = %s" % literal(pairs(low)),
        "big5_astral: []u8 = %s" % literal(bytes(bits)),
        "big5_order: []u8 = %s" % literal(pairs(big5_order)),
    ]
    return "\n".join(lines) + "\n"


def render_japanese(standard):
    indexes = standard.ours
    jis = indexes.get("jis0208")
    first = first_pointers(jis)
    moved = []
    for point, pointer in sorted(first.items()):
        if 8272 <= pointer <= 8835:
            again = indexes.shift_jis_pointer(point)
            moved.append((point, 0xFFFF if again is None else again))
    katakana = indexes.get("iso-2022-jp-katakana")
    lines = header("strings/encoding/japanese's tables") + [
        "--",
        "--  jis0208_points and jis0212_points hold the indexes' code point",
        "--  of each pointer, and jis0208_order the first pointer of each",
        "--  code point, ordered by code point.  moved_points and",
        "--  moved_pointers name the pointer Shift_JIS writes for each code",
        "--  point whose first pointer is one of the NEC selection of IBM",
        "--  extensions, 8272 to 8835, which Shift_JIS does not write; 65535",
        "--  is none.  katakana is index ISO-2022-JP katakana.",
        "",
        "jis0208_points: []u8 = %s" % literal(pairs(dense(jis))),
        "jis0212_points: []u8 = %s" % literal(pairs(
            dense(indexes.get("jis0212")))),
        "jis0208_order: []u8 = %s" % literal(pairs(
            sorted(first.values(), key=lambda p: (jis[p], p)))),
    ]
    lines += array("moved_points", "u16", [point for point, _ in moved])
    lines += array("moved_pointers", "u16", [pointer for _, pointer in moved])
    lines += array("katakana", "u16",
                   [katakana[at] for at in range(len(katakana))])
    return "\n".join(lines) + "\n"


def render_korean(standard):
    index = standard.ours.get("euc-kr")
    first = first_pointers(index)
    lines = header("strings/encoding/korean's tables") + [
        "--",
        "--  euc_kr_points holds index EUC-KR's code point of each pointer,",
        "--  and euc_kr_order the first pointer of each code point, ordered",
        "--  by code point.",
        "",
        "euc_kr_points: []u8 = %s" % literal(pairs(dense(index))),
        "euc_kr_order: []u8 = %s" % literal(pairs(
            sorted(first.values(), key=lambda p: (index[p], p)))),
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- fixtures

def fnv(state, data):
    for byte in data:
        state = ((state ^ byte) * 0x01000193) & 0xFFFFFFFF
    return state


FNV_START = 0x811C9DC5


def decode_digest(standard, name, inputs):
    """The digest of decoding each input alone; an input may name its own
    encoding as (name, bytes)."""
    state = FNV_START
    for data in inputs:
        which = name
        if isinstance(data, tuple):
            which, data = data
        out = oracle.decode(standard.indexes, which, data)
        state = fnv(state, "".join(map(chr, out)).encode("utf-8"))
        state = fnv(state, b"\xff")
    return state


def encode_digest(standard, name, points):
    """The digest of encoding each scalar alone; a scalar may name its own
    encoding as (name, scalar)."""
    state = FNV_START
    for point in points:
        which = name
        if isinstance(point, tuple):
            which, point = point
        try:
            out = oracle.encode(standard.indexes, which, [point])
        except oracle.Fatal:
            state = fnv(state, b"\xfe")
            continue
        state = fnv(state, bytes([len(out)]) + out)
    return state


def walk(count, stride):
    return range(0, count, stride)


def scalars(stride):
    return [point for point in range(0, 0x110000, stride)
            if not 0xD800 <= point <= 0xDFFF]


#  A fixture part: the Landin loop that walks it and the inputs it walks.
#  `kind` is "decode" or "encode"; `inputs(stride)` the byte strings or the
#  scalars in the order the loop takes them.
class Part:
    def __init__(self, title, kind, scheme, count, hosted, firmware, make,
                 loop):
        self.title, self.kind, self.scheme = title, kind, scheme
        self.count, self.hosted, self.firmware = count, hosted, firmware
        self.make, self.loop = make, loop

    def inputs(self, stride):
        return [self.make(at) for at in walk(self.count, stride)]

    def digest(self, standard, stride):
        if self.kind == "encode":
            return encode_digest(standard, self.scheme,
                                 [p for p in self.inputs(stride)
                                  if p is not None and (
                                      not isinstance(p, tuple)
                                      or p[1] is not None)])
        return decode_digest(standard, self.scheme, self.inputs(stride))


def pair_part(scheme, prefix=b"", title=None, firmware=61):
    def make(at):
        return prefix + bytes((at >> 8, at & 0xFF))
    head = "".join("%d, " % byte for byte in prefix)
    loop = [
        "        input: [%d]u8 = [%su8(at >> 8), u8(at & 0xff)]"
        % (len(prefix) + 2, head),
        "        decoded(%s, input[0..<%d], state)"
        % (expression(scheme), len(prefix) + 2),
    ]
    return Part(title or "every two-byte input", "decode", scheme, 0x10000, 1,
                firmware, make, loop)


def scalar_part(scheme, firmware=4099):
    def make(at):
        return None if 0xD800 <= at <= 0xDFFF else at
    loop = [
        "        if at < 0xd800 or at > 0xdfff then",
        "            encoded(%s, at, state)" % expression(scheme),
        "        end if",
    ]
    return Part("every scalar", "encode", scheme, 0x110000, 1, firmware,
                make, loop)


def quad_part(half=None):
    """Every four-byte gb18030 sequence, or with HALF 1 or 2 those whose
    first byte is in that half of 0x81 to 0xFE."""
    total = 126 * 10 * 126 * 10
    count = total if half is None else total // 2
    base = 0 if half in (None, 1) else total // 2

    def make(at):
        at += base
        fourth, at = at % 10, at // 10
        third, at = at % 126, at // 126
        second, first = at % 10, at // 10
        return bytes((first + 0x81, second + 0x30, third + 0x81,
                      fourth + 0x30))
    sequence = "at" if base == 0 else "q"
    loop = [] if base == 0 else ["        q: u32 = at + %d" % base]
    loop += [
        "        input: [4]u8 = [u8(%s / 12600 + 0x81),"
        " u8(%s / 1260 %% 10 + 0x30)," % (sequence, sequence),
        "                        u8(%s / 10 %% 126 + 0x81),"
        " u8(%s %% 10 + 0x30)]" % (sequence, sequence),
        "        decoded(chinese.gb18030, input[0..<4], state)",
    ]
    title = {None: "every four-byte sequence",
             1: "every four-byte sequence from 0x81 to 0xBF",
             2: "every four-byte sequence from 0xC0 to 0xFE"}[half]
    return Part(title, "decode", "gb18030", count, 1, 2003, make, loop)


def javascript_string(text):
    out, at = [], 0
    while at < len(text):
        char = text[at]
        if char != "\\":
            out.append(char)
            at += 1
            continue
        escape = text[at + 1]
        if escape == "u" and text[at + 2] == "{":
            end = text.index("}", at)
            out.append(chr(int(text[at + 3:end], 16)))
            at = end + 1
        elif escape == "u":
            out.append(chr(int(text[at + 2:at + 6], 16)))
            at += 6
        elif escape == "x":
            out.append(chr(int(text[at + 2:at + 4], 16)))
            at += 4
        else:
            out.append({"n": "\n", "r": "\r", "t": "\t"}.get(escape, escape))
            at += 2
    return "".join(out)


VECTOR = re.compile(r'decode\(\s*\[([^\]]*)\],\s*"((?:[^"\\]|\\.)*)",'
                    r'\s*"((?:[^"\\]|\\.)*)"', re.S)


def wpt_vectors(standard, name):
    """(input bytes, expected text, description) of a WPT decoder file."""
    found = []
    for match in VECTOR.finditer(standard.inputs.read(name)):
        data = bytes(int(value, 0) & 0xFF for value in
                     match.group(1).replace("\n", " ").split(",")
                     if value.strip())
        found.append((data, javascript_string(match.group(2)),
                      javascript_string(match.group(3))))
    return found


def text_literal(text):
    out = []
    for char in text:
        point = ord(char)
        if 0x20 <= point < 0x7F and char not in '"\\':
            out.append(char)
        else:
            out.append("\\u{%x}" % point)
    return '"' + "".join(out) + '"'


FIXTURE_HELPERS = """\
--  FNV-1a, 32 bits: fold one byte into the digest.
feed: (inout state: u32, value: u8) -> none =
    state = (state ^ u32(value)) *% 0x01000193
end feed

--  Decode `input` alone, replacing what is malformed, and fold the text
--  and 0xFF into the digest; 0xFE if the decoder fails.
decoded: (which: encoding.scheme, input: []u8, inout state: u32) -> none =
    mut buffer: [64]u8 = zeroed
    mut into := text.utf8_over(buffer[0..<64])
    mut decoding := encoding.decoder_new(which, encoding.replacing)
    encoding.decode(decoding, into, input, true) else (problem)
        _ = problem
        feed(state, 0xfe)
        return
    end
    for byte in text.utf8_bytes(into) do
        feed(state, byte)
    end for
    feed(state, 0xff)
end decoded

--  Encode the one scalar `scalar`, refusing what is unmappable, and fold
--  the count of bytes and the bytes into the digest, or 0xFE.
encoded: (which: encoding.scheme, scalar: u32, inout state: u32) -> none =
    mut text_buffer: [4]u8 = zeroed
    mut source := text.utf8_over(text_buffer[0..<4])
    text.utf8_append_scalar(source, scalar) else (problem)
        _ = problem
        feed(state, 0xfd)
        return
    end
    mut buffer: [32]u8 = zeroed
    mut into := text.over(buffer[0..<32])
    mut encoding_state := encoding.encoder_new(which, encoding.refusing)
    encoding.encode(encoding_state, into, text.utf8_used(source), true) else (
        problem)
        _ = problem
        feed(state, 0xfe)
        return
    end
    written: []u8 = text.used(into)
    feed(state, u8(lenof written))
    for byte in written do
        feed(state, byte)
    end for
end encoded
"""


def render_fixture(standard, name, summary, description, imports, parts,
                   vectors=(), targets=None, declarations=(),
                   vector_scheme=None, extra=()):
    """A walk fixture's program and its fixture.meta: PARTS' walks, then
    VECTORS decoded by VECTOR_SCHEME, then the statements EXTRA."""
    lines = [
        "--  Generated by scripts/encoding_tables.py from the Encoding",
        "--  Standard at commit %s; do not" % WHATWG[:12],
        "--  edit it.",
    ]
    lines += ["--  " + line for line in description]
    lines += [""] + ["import %s" % module for module in imports] + [""]
    if parts:
        lines += ["--  Firmware walks every Nth input of each part, within"
                  " the",
                  "--  emulator's session; a hosted target walks them all.",
                  "fixed if compiler.os == freestanding then"]
        for number, part in enumerate(parts, 1):
            lines += ["    stride_%d: u32 = %d" % (number, part.firmware),
                      "    expected_%d: u32 = 0x%08x"
                      % (number, part.digest(standard, part.firmware))]
        lines.append("else")
        for number, part in enumerate(parts, 1):
            lines += ["    stride_%d: u32 = %d" % (number, part.hosted),
                      "    expected_%d: u32 = 0x%08x"
                      % (number, part.digest(standard, part.hosted))]
        lines += ["end if", ""]
    lines += list(declarations)
    if vectors:
        lines += ["--  The web-platform-tests' cases: each input and the text"
                  " it",
                  "--  decodes to."]
        lines += array("vector_inputs", "[]u8",
                       [literal(data) for data, _, _ in vectors])
        lines += array("vector_outputs", "utf8",
                       [text_literal(text) for _, text, _ in vectors])
        lines.append("")
    lines += FIXTURE_HELPERS.split("\n")
    lines += ["public main: () -> (code: i32) =", "    code = 1"]
    for number, part in enumerate(parts, 1):
        first = number == 1
        lines += [
            "    --  %s." % (part.title[0].upper() + part.title[1:]),
            "    mut state: u32 = 0x811c9dc5" if first
            else "    state = 0x811c9dc5",
            "    mut at: u32 = 0" if first else "    at = 0",
        ]
        lines += ["    while at < %d do" % part.count]
        lines += part.loop
        lines += ["        at += stride_%d" % number,
                  "    end while",
                  "    return when state <> expected_%d" % number,
                  "    code = %d" % (number + 1)]
    if vectors:
        lines += [
            "    --  The web-platform-tests' cases.",
            "    mut case: usize = 0",
            "    while case < lenof vector_inputs do",
            "        mut buffer: [64]u8 = zeroed",
            "        mut into := text.utf8_over(buffer[0..<64])",
            "        mut decoding := encoding.decoder_new(%s,"
            " encoding.replacing)" % expression(vector_scheme),
            "        encoding.decode(decoding, into, vector_inputs[case], true)"
            " else (",
            "            problem)",
            "            _ = problem",
            "            return",
            "        end",
            "        return when not text.equal(text.utf8_used(into),"
            " vector_outputs[case])",
            "        inc case",
            "    end while",
        ]
    lines += list(extra)
    lines += ["    code = 42", "end main"]
    program = "\n".join(lines) + "\n"
    meta = "\n".join([
        "class: runtime",
        "profiles: standard",
        "summary: " + summary,
        "program: main.ldn",
        "root: ../../../../..",
        "status: 42",
        "targets: " + (targets or (HOSTED_TARGETS if name in OUTSIZED
                                   else ALL_TARGETS)),
        "constructs: 0600, 1140",
    ]) + "\n"
    return program, meta


HOSTED_TARGETS = ("linux-x86-64, linux-arm64, darwin-arm64, freebsd-x86-64,"
                  " freebsd-arm64, linux-rv64, windows-x86-64, windows-arm64")
ALL_TARGETS = HOSTED_TARGETS + ", cortex-m0"
#  The fixtures whose images Cortex-M0's 32 KiB cannot hold; the corpus
#  records their limit and the lanes with room run them (D3236).
OUTSIZED = ("encoding-big5", "encoding-euc-jp", "encoding-euc-kr",
            "encoding-gb18030-1", "encoding-gb18030-2", "encoding-gb18030-3",
            "encoding-gb18030-4", "encoding-iso-2022-jp",
            "encoding-shift-jis")


def fixture_specs(standard):
    """Each walk fixture: (name, summary, description, imports, parts,
    vectors)."""
    specs = []
    euc_jp_triples = Part(
        "every three-byte input after 0x8F", "decode", "EUC-JP", 0x10000, 1,
        61, lambda at: bytes((0x8F, at >> 8, at & 0xFF)),
        ["        input: [3]u8 = [0x8f, u8(at >> 8), u8(at & 0xff)]",
         "        decoded(japanese.euc_jp, input[0..<3], state)"])
    for name, module, extra in (
            ("Big5", "chinese", []),
            ("EUC-JP", "japanese", [euc_jp_triples]),
            ("Shift_JIS", "japanese", []),
            ("EUC-KR", "korean", [])):
        fixture = "encoding-" + name.lower().replace("_", "-")
        parts = [pair_part(name)] + extra + [scalar_part(name)]
        specs.append(dict(
            name=fixture,
            summary="strings/encoding's %s decoder gives every one- and two-byte input"
            " the Encoding Standard's text, and its encoder every scalar the"
            " standard's bytes, by digest; firmware walks every Nth" % name,
            description=[
                "Every two-byte input decodes alone, every scalar encodes",
                "alone, as scripts/encoding_oracle.py computes the standard's",
                "algorithms over its indexes to give them; the digests are"
                " its."],
            imports=["strings/encoding", "strings/encoding/" + module,
                     "core/text"],
            parts=parts))
    gb_triples = Part(
        "every three-byte input of a four-byte sequence's shape", "decode",
        "gb18030", 126 * 10 * 256, 1, 401,
        lambda at: bytes((at // 2560 + 0x81, at // 256 % 10 + 0x30,
                          at % 256)),
        ["        input: [3]u8 = [u8(at / 2560 + 0x81),"
         " u8(at / 256 % 10 + 0x30),",
         "                        u8(at % 256)]",
         "        decoded(chinese.gb18030, input[0..<3], state)"])
    gb_parts = ([pair_part("gb18030"), gb_triples, quad_part(1)],
                [quad_part(2)], [scalar_part("gb18030")], [scalar_part("GBK")])
    for number, parts in enumerate(gb_parts, 1):
        first = number == 1
        specs.append(dict(
            name="encoding-gb18030-%d" % number,
            summary="strings/encoding's gb18030 and GBK give every two-byte input,"
            " every four-byte sequence and every scalar the Encoding"
            " Standard's results, by digest, and the web-platform-tests'"
            " gb18030 decoder cases their text, part %d of %d: %s%s;"
            " firmware walks every Nth"
            % (number, len(gb_parts),
               ", ".join(part.title for part in parts)
               .replace("every scalar", "every scalar in "
                        + parts[0].scheme),
               ", and the decoder cases" if first else ""),
            description=[
             "Every two-byte input and every four-byte sequence decodes alone,",
             "every scalar encodes alone in gb18030 and in GBK, as",
             "scripts/encoding_oracle.py computes the standard's algorithms to",
             "give them, and each case of the web-platform-tests'",
             "gb18030-decoder.any.js decodes to its text.  This is part %d of"
             % number,
             "%d of them." % len(gb_parts)],
            imports=["strings/encoding", "strings/encoding/chinese", "core/text"],
            parts=parts,
            vectors=(wpt_vectors(standard, "wpt-gb18030-decoder.any.js")
                     if first else ()),
            vector_scheme="gb18030"))
    states = (("", "ASCII"), (b"\x1b(J", "Roman"), (b"\x1b(I", "katakana"),
              (b"\x1b$B", "JIS X 0208"), (b"\x1b$@", "JIS X 0208 by $@"))
    iso_parts = []
    for prefix, state in states:
        prefix = prefix.encode() if isinstance(prefix, str) else prefix
        iso_parts.append(pair_part(
            "ISO-2022-JP", prefix,
            "every two-byte input in the %s state" % state))
    iso_parts.append(pair_part("ISO-2022-JP", b"\x1b",
                               "every escape sequence"))
    iso_parts.append(scalar_part("ISO-2022-JP"))
    specs.append(dict(
        name="encoding-iso-2022-jp",
        summary="strings/encoding's ISO-2022-JP gives every two-byte input in each"
        " state, every escape sequence and every scalar the Encoding"
        " Standard's results, by digest, and the web-platform-tests'"
        " ISO-2022-JP decoder cases their text; firmware walks every Nth",
        description=["Every two-byte input decodes alone after each escape sequence",
         "that selects a state, every escape sequence decodes, and every",
         "scalar encodes alone, as scripts/encoding_oracle.py computes the",
         "standard's algorithms to give them, and each case of the",
         "web-platform-tests' iso-2022-jp-decoder.any.js decodes to its",
         "text."],
        imports=["strings/encoding", "strings/encoding/japanese", "core/text"],
        parts=iso_parts,
        vectors=wpt_vectors(standard, "wpt-iso-2022-jp-decoder.any.js"),
        vector_scheme="ISO-2022-JP"))
    specs += [single_byte_spec(standard, part, SINGLE_BYTE_PARTS)
              for part in range(1, SINGLE_BYTE_PARTS + 1)]
    specs += utf_specs(standard)
    return specs


#  How many fixtures share the single-byte encodings, each a run of
#  consecutive encodings as long as the others'.  At none/off one fixture
#  of all 28 took 10.8 seconds natively on x86-64, 55 under user emulation
#  of RV64 and 61 under user emulation of arm64, and timed out on the
#  gate's RV64 and FreeBSD arm64 lanes, whose limits are 120 and 60
#  seconds a program; nearly all of it is the walk of the scalars, which
#  costs the same in each encoding, so a quarter of the encodings holds
#  each lane to well under half its limit.
SINGLE_BYTE_PARTS = 4


def single_byte_spec(standard, part, parts):
    every = oracle.SINGLE_BYTE
    size = len(every) // parts
    assert size * parts == len(every)
    names = every[(part - 1) * size:part * size]
    count = len(names)
    which = "%s to %s" % (names[0], names[-1])

    def byte(at):
        return (names[at // 256], bytes((at % 256,)))

    def scalar(at):
        point = at % 0x10000
        return (names[at // 0x10000],
                None if 0xD800 <= point <= 0xDFFF else point)
    parts_of = [
        Part("every byte in each of these encodings", "decode", None,
             count * 256, 1, 7, byte,
             ["        input: [1]u8 = [u8(at % 256)]",
              "        decoded(schemes[usize(at / 256)], input[0..<1], state)"]),
        Part("every scalar below U+10000 in each of these encodings",
             "encode", None, count * 0x10000, 1, 997, scalar,
             ["        point: u32 = at % 0x10000",
              "        if point < 0xd800 or point > 0xdfff then",
              "            encoded(schemes[usize(at / 0x10000)], point, state)",
              "        end if"]),
    ]
    return dict(
        name="encoding-single-byte-%d" % part,
        summary="strings/encoding's single-byte encodings %s, part %d of %d of"
        " the 28, give every byte and every scalar below U+10000 the"
        " Encoding Standard's results, by digest; firmware walks every Nth"
        % (which, part, parts),
        description=[
            "Every byte decodes alone and every scalar below U+10000",
            "encodes alone in each single-byte encoding from %s" % names[0],
            "to %s, part %d of %d of the 28, as" % (names[-1], part, parts),
            "scripts/encoding_oracle.py computes the standard's algorithms",
            "over its indexes to give them."],
        imports=["strings/encoding", "core/text"],
        declarations=array("schemes", "encoding.scheme",
                           [expression(name) for name in names]) + [""],
        parts=parts_of)


def utf_specs(standard):
    parts = [
        pair_part("UTF-8", title="every two-byte input in UTF-8"),
        Part("every three-byte input in UTF-8 that starts 0xE0 to 0xF4",
             "decode", "UTF-8", 21 * 0x10000, 1, 2003,
             lambda at: bytes((0xE0 + at // 0x10000, (at >> 8) & 0xFF,
                               at & 0xFF)),
             ["        input: [3]u8 = [u8(0xe0 + at / 0x10000),"
              " u8((at >> 8) & 0xff),",
              "                        u8(at & 0xff)]",
              "        decoded(encoding.utf_8, input[0..<3], state)"]),
        scalar_part("UTF-8"),
        pair_part("UTF-16LE", title="every unit in UTF-16LE"),
        pair_part("UTF-16LE", b"\x00\xd8",
                  "every unit after a leading surrogate in UTF-16LE"),
        pair_part("UTF-16LE", b"\x3d\xd8\x00",
                  "every two bytes after a leading surrogate and a byte in"
                  " UTF-16LE"),
        scalar_part("UTF-16LE"),
        pair_part("UTF-16BE", title="every unit in UTF-16BE"),
        pair_part("UTF-16BE", b"\xdb\xff",
                  "every unit after a leading surrogate in UTF-16BE"),
        scalar_part("UTF-16BE"),
        pair_part("x-user-defined",
                  title="every two-byte input in x-user-defined"),
        scalar_part("x-user-defined"),
        pair_part("replacement", title="every two-byte input in"
                  " replacement"),
        scalar_part("replacement"),
    ]
    groups = list(zip((0,) + UTF_GROUPS, UTF_GROUPS + (len(parts),)))
    specs = []
    for number, (first, last) in enumerate(groups, 1):
        specs.append(dict(
            name="encoding-utf-%d" % number,
            summary="strings/encoding's UTF-8, UTF-16LE, UTF-16BE, x-user-defined"
            " and replacement give every short input and every scalar the"
            " Encoding Standard's results, by digest, part %d of %d: %s;"
            " firmware walks every Nth"
            % (number, len(groups), sides(parts[first:last])),
            description=[
                "Short inputs decode alone and every scalar encodes alone in",
                "UTF-8, UTF-16LE, UTF-16BE, x-user-defined and replacement, as",
                "scripts/encoding_oracle.py computes the standard's algorithms",
                "to give them; a leading byte order mark is dropped, as",
                "TextDecoder drops it.  This is part %d of %d of the walks."
                % (number, len(groups))],
            imports=["strings/encoding", "core/text"],
            parts=parts[first:last]))
    return specs


def sides(parts):
    """Which encodings' decoders and encoders PARTS walk, in their order."""
    named = []
    for part in parts:
        side = "%s's %s" % (part.scheme, part.kind + "r")
        if side not in named:
            named.append(side)
    return ", ".join(named)


#  Where encoding-utf's walks are cut into fixtures: each number is the
#  first walk of a fixture after the first.  At none/off the walks of one
#  fixture took 44 seconds under user emulation of arm64 on the build
#  host, and timed out in the gate's FreeBSD arm64 guest, whose limit is
#  60 seconds a program; UTF-8's three-byte inputs took 10 of them and
#  each walk of the scalars 4 to 8, so five runs of consecutive walks
#  hold each to under a fifth of that limit.
UTF_GROUPS = (2, 6, 9, 11)


def render_all(standard):
    """Every generated file, by path."""
    written = {
        MODULE / "tables.ldn": render_single_byte(standard),
        MODULE / "chinese/tables.ldn": render_chinese(standard),
        MODULE / "japanese/tables.ldn": render_japanese(standard),
        MODULE / "korean/tables.ldn": render_korean(standard),
    }
    for spec in fixture_specs(standard):
        name = spec["name"]
        program, meta = render_fixture(standard, **spec)
        written[FIXTURES / name / "main.ldn"] = program
        written[FIXTURES / name / "fixture.meta"] = meta
    return written


# ---------------------------------------------------------------- checking

def write_or_check(written, check):
    """Write each file, or with CHECK say which differ; 1 when any is stale."""
    stale = []
    for path, text in sorted(written.items()):
        if check:
            if not path.exists() or path.read_text() != text:
                stale.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    for path in stale:
        print("encoding_tables.py: %s is not what the pinned inputs give;"
              " run scripts/encoding_tables.py --fetch, then --inputs DIR"
              % path.relative_to(ROOT), file=sys.stderr)
    return 1 if stale else 0


def generated_paths():
    paths = [MODULE / "tables.ldn"] + [
        MODULE / module / "tables.ldn"
        for module in ("chinese", "japanese", "korean")]
    paths += sorted(FIXTURES.glob("encoding-*/main.ldn"))
    return paths


def check_pins():
    """Hold every generated file to having been written under the pins."""
    problems = []
    for path in generated_paths():
        if not path.exists():
            problems.append("%s is missing" % path.relative_to(ROOT))
            continue
        head = path.read_text()[:400]
        if not head.startswith("--  Generated by") and (
                "generated by scripts/encoding_tables.py" not in head):
            continue
        commit = WHATWG if path.name == "main.ldn" else ICU
        if commit not in head and commit[:12] not in head:
            problems.append("%s does not name the pinned commit %s"
                            % (path.relative_to(ROOT), commit))
    for problem in problems:
        print("encoding_tables.py: %s" % problem, file=sys.stderr)
    return 1 if problems else 0


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--fetch", metavar="DIR", nargs="?", const="")
    source.add_argument("--inputs", metavar="DIR")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    try:
        directory = options.inputs
        if options.fetch is not None:
            directory = fetch(options.fetch or None)
        if directory is None:
            if not options.check:
                parser.error("name the inputs with --inputs or --fetch")
            return check_pins()
        inputs = Inputs(directory)
        found = differences(Sources(inputs), inputs)
        standard = Standard(inputs, found)
        written = render_all(standard)
        written[DIFFERENCES] = json.dumps(found, indent=1, sort_keys=True) + "\n"
        return write_or_check(written, options.check)
    except GeneratorError as problem:
        print("encoding_tables.py: %s" % problem, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
