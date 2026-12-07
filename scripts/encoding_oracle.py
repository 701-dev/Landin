#!/usr/bin/env python3
"""The Encoding Standard's decoders and encoders, step for step, in Python.

scripts/encoding_tables.py computes the `encoding-*` fixtures' expected
results with these, and scripts/tests/test_encoding_tables.py holds them
to the web-platform-tests' own expected results.  They follow the
standard's algorithms as it writes them, an I/O queue with items restored
to its front included, rather than strings/encoding's routines, so that the
fixtures compare two independent readings of one text:
https://encoding.spec.whatwg.org/ at the commit encoding_tables.py pins.

`Indexes` reads the standard's index files; `decode` and `encode` run one
encoding's decoder or encoder over a whole input with an error mode, as
the standard's "process a queue" does.  Standard library only.
"""

import bisect

END = None          # end-of-queue
CONTINUE = "continue"
FINISHED = "finished"


class Error:
    """A handler's error, with the code point an encoder could not write."""

    def __init__(self, point=None):
        self.point = point


class Fatal(Exception):
    """A decoder's or an encoder's error in the "fatal" error mode."""


class Queue:
    """An I/O queue: items read from the front, restored to the front."""

    def __init__(self, items):
        self.items = list(items)
        self.at = 0
        self.ended = False

    def read(self):
        if self.at < len(self.items):
            item = self.items[self.at]
            self.at += 1
            return item
        return END

    def restore(self, items):
        self.items[self.at:self.at] = list(items)


def parse_index(text):
    """The pointer -> code point entries of one index file's text."""
    entries = {}
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        entries[int(parts[0])] = int(parts[1], 16)
    return entries


class Indexes:
    """The standard's indexes, by name, read through `read(name) -> text`."""

    def __init__(self, read):
        self.read = read
        self.cache = {}

    def get(self, name):
        if name not in self.cache:
            self.cache[name] = parse_index(self.read("index-%s.txt" % name))
        return self.cache[name]

    def pointer(self, name, point, exclude=None, tag=None):
        """The first pointer of `point` in the index, or None; `exclude`
        leaves out pointers, and `tag` names that reading of the index."""
        key = (name, tag)
        if key not in self.cache:
            first = {}
            for pointer in sorted(self.get(name)):
                if exclude and exclude(pointer):
                    continue
                first.setdefault(self.get(name)[pointer], pointer)
            self.cache[key] = first
        return self.cache[key].get(point)

    def ranges(self):
        if "ranges" not in self.cache:
            self.cache["ranges"] = sorted(self.get("gb18030-ranges").items())
            self.cache["range pointers"] = [p for p, _ in self.cache["ranges"]]
            self.cache["range points"] = [c for _, c in self.cache["ranges"]]
        return self.cache["ranges"]

    def ranges_point(self, pointer):
        if (39419 < pointer < 189000) or pointer > 1237575:
            return None
        if pointer == 7457:
            return 0xE7C7
        ranges = self.ranges()
        offset, point = ranges[bisect.bisect_right(
            self.cache["range pointers"], pointer) - 1]
        return point + pointer - offset

    def ranges_pointer(self, point):
        if point == 0xE7C7:
            return 7457
        ranges = self.ranges()
        pointer, offset = ranges[bisect.bisect_right(
            self.cache["range points"], point) - 1]
        return pointer + point - offset

    def shift_jis_pointer(self, point):
        return self.pointer("jis0208", point,
                            exclude=lambda p: 8272 <= p <= 8835,
                            tag="Shift_JIS")

    def big5_pointer(self, point):
        low = (0xA1 - 0x81) * 157
        if point in (0x2550, 0x255E, 0x2561, 0x256A, 0x5341, 0x5345):
            last = None
            for pointer, value in sorted(self.get("big5").items()):
                if pointer >= low and value == point:
                    last = pointer
            return last
        return self.pointer("big5", point, exclude=lambda p: p < low,
                            tag="Big5")


def ascii(byte):
    return byte is not END and byte < 0x80


#  The decoders.  Each is a class whose `handle(queue, byte)` is the
#  standard's handler and returns CONTINUE, FINISHED, an Error or a list
#  of code points.

class Utf8Decoder:
    def __init__(self, indexes):
        self.point = self.seen = self.needed = 0
        self.lower, self.upper = 0x80, 0xBF

    def handle(self, queue, byte):
        if byte is END and self.needed != 0:
            self.needed = 0
            return Error()
        if byte is END:
            return FINISHED
        if self.needed == 0:
            if byte <= 0x7F:
                return [byte]
            if 0xC2 <= byte <= 0xDF:
                self.needed = 1
                self.point = byte & 0x1F
            elif 0xE0 <= byte <= 0xEF:
                if byte == 0xE0:
                    self.lower = 0xA0
                if byte == 0xED:
                    self.upper = 0x9F
                self.needed = 2
                self.point = byte & 0xF
            elif 0xF0 <= byte <= 0xF4:
                if byte == 0xF0:
                    self.lower = 0x90
                if byte == 0xF4:
                    self.upper = 0x8F
                self.needed = 3
                self.point = byte & 0x7
            else:
                return Error()
            return CONTINUE
        if not self.lower <= byte <= self.upper:
            self.point = self.needed = self.seen = 0
            self.lower, self.upper = 0x80, 0xBF
            queue.restore([byte])
            return Error()
        self.lower, self.upper = 0x80, 0xBF
        self.point = (self.point << 6) | (byte & 0x3F)
        self.seen += 1
        if self.seen != self.needed:
            return CONTINUE
        point = self.point
        self.point = self.needed = self.seen = 0
        return [point]


class SingleByteDecoder:
    def __init__(self, indexes, name):
        self.index = indexes.get(name)

    def handle(self, queue, byte):
        if byte is END:
            return FINISHED
        if byte < 0x80:
            return [byte]
        point = self.index.get(byte - 0x80)
        return Error() if point is None else [point]


class Gb18030Decoder:
    def __init__(self, indexes):
        self.indexes = indexes
        self.index = indexes.get("gb18030")
        self.first = self.second = self.third = 0

    def handle(self, queue, byte):
        if byte is END and self.first == self.second == self.third == 0:
            return FINISHED
        if byte is END:
            self.first = self.second = self.third = 0
            return Error()
        if self.third != 0:
            if not 0x30 <= byte <= 0x39:
                queue.restore([self.second, self.third, byte])
                self.first = self.second = self.third = 0
                return Error()
            point = self.indexes.ranges_point(
                (self.first - 0x81) * (10 * 126 * 10)
                + (self.second - 0x30) * (10 * 126)
                + (self.third - 0x81) * 10 + byte - 0x30)
            self.first = self.second = self.third = 0
            return Error() if point is None else [point]
        if self.second != 0:
            if 0x81 <= byte <= 0xFE:
                self.third = byte
                return CONTINUE
            queue.restore([self.second, byte])
            self.first = self.second = 0
            return Error()
        if self.first != 0:
            if 0x30 <= byte <= 0x39:
                self.second = byte
                return CONTINUE
            leading = self.first
            self.first = 0
            pointer = None
            offset = 0x40 if byte < 0x7F else 0x41
            if 0x40 <= byte <= 0x7E or 0x80 <= byte <= 0xFE:
                pointer = (leading - 0x81) * 190 + (byte - offset)
            point = None if pointer is None else self.index.get(pointer)
            if point is not None:
                return [point]
            if byte < 0x80:
                queue.restore([byte])
            return Error()
        if byte < 0x80:
            return [byte]
        if byte == 0x80:
            return [0x20AC]
        if 0x81 <= byte <= 0xFE:
            self.first = byte
            return CONTINUE
        return Error()


class Big5Decoder:
    PAIRS = {1133: [0x00CA, 0x0304], 1135: [0x00CA, 0x030C],
             1164: [0x00EA, 0x0304], 1166: [0x00EA, 0x030C]}

    def __init__(self, indexes):
        self.index = indexes.get("big5")
        self.leading = 0

    def handle(self, queue, byte):
        if byte is END and self.leading != 0:
            self.leading = 0
            return Error()
        if byte is END:
            return FINISHED
        if self.leading != 0:
            leading = self.leading
            self.leading = 0
            pointer = None
            offset = 0x40 if byte < 0x7F else 0x62
            if 0x40 <= byte <= 0x7E or 0xA1 <= byte <= 0xFE:
                pointer = (leading - 0x81) * 157 + (byte - offset)
            if pointer in self.PAIRS:
                return list(self.PAIRS[pointer])
            point = None if pointer is None else self.index.get(pointer)
            if point is not None:
                return [point]
            if byte < 0x80:
                queue.restore([byte])
            return Error()
        if byte < 0x80:
            return [byte]
        if 0x81 <= byte <= 0xFE:
            self.leading = byte
            return CONTINUE
        return Error()


class EucJpDecoder:
    def __init__(self, indexes):
        self.jis0208 = indexes.get("jis0208")
        self.jis0212 = indexes.get("jis0212")
        self.use0212 = False
        self.leading = 0

    def handle(self, queue, byte):
        if byte is END and self.leading != 0:
            self.leading = 0
            return Error()
        if byte is END:
            return FINISHED
        if self.leading == 0x8E and 0xA1 <= byte <= 0xDF:
            self.leading = 0
            return [0xFF61 - 0xA1 + byte]
        if self.leading == 0x8F and 0xA1 <= byte <= 0xFE:
            self.use0212 = True
            self.leading = byte
            return CONTINUE
        if self.leading != 0:
            leading = self.leading
            self.leading = 0
            point = None
            if 0xA1 <= leading <= 0xFE and 0xA1 <= byte <= 0xFE:
                index = self.jis0212 if self.use0212 else self.jis0208
                point = index.get((leading - 0xA1) * 94 + byte - 0xA1)
            self.use0212 = False
            if point is not None:
                return [point]
            if byte < 0x80:
                queue.restore([byte])
            return Error()
        if byte < 0x80:
            return [byte]
        if byte in (0x8E, 0x8F) or 0xA1 <= byte <= 0xFE:
            self.leading = byte
            return CONTINUE
        return Error()


class Iso2022JpDecoder:
    def __init__(self, indexes):
        self.jis0208 = indexes.get("jis0208")
        self.state = self.output_state = "ascii"
        self.leading = 0
        self.output = False

    def handle(self, queue, byte):
        state = self.state
        if state in ("ascii", "roman", "katakana", "lead"):
            if byte == 0x1B:
                self.state = "escape start"
                return CONTINUE
            if byte is END:
                return FINISHED
            self.output = False
            if state == "ascii":
                if byte <= 0x7F and byte not in (0x0E, 0x0F):
                    return [byte]
                return Error()
            if state == "roman":
                if byte == 0x5C:
                    return [0xA5]
                if byte == 0x7E:
                    return [0x203E]
                if byte <= 0x7F and byte not in (0x0E, 0x0F):
                    return [byte]
                return Error()
            if state == "katakana":
                if 0x21 <= byte <= 0x5F:
                    return [0xFF61 - 0x21 + byte]
                return Error()
            if 0x21 <= byte <= 0x7E:
                self.leading = byte
                self.state = "trail"
                return CONTINUE
            return Error()
        if state == "trail":
            if byte == 0x1B:
                self.state = "escape start"
                return Error()
            self.state = "lead"
            if byte is not END and 0x21 <= byte <= 0x7E:
                point = self.jis0208.get(
                    (self.leading - 0x21) * 94 + byte - 0x21)
                return Error() if point is None else [point]
            return Error()
        if state == "escape start":
            if byte in (0x24, 0x28):
                self.leading = byte
                self.state = "escape"
                return CONTINUE
            if byte is not END:
                queue.restore([byte])
            self.output = False
            self.state = self.output_state
            return Error()
        leading = self.leading
        self.leading = 0
        new = None
        if leading == 0x28 and byte == 0x42:
            new = "ascii"
        elif leading == 0x28 and byte == 0x4A:
            new = "roman"
        elif leading == 0x28 and byte == 0x49:
            new = "katakana"
        elif leading == 0x24 and byte in (0x40, 0x42):
            new = "lead"
        if new is not None:
            self.state = self.output_state = new
            output = self.output
            self.output = True
            return Error() if output else CONTINUE
        queue.restore([leading] if byte is END else [leading, byte])
        self.output = False
        self.state = self.output_state
        return Error()


class ShiftJisDecoder:
    def __init__(self, indexes):
        self.jis0208 = indexes.get("jis0208")
        self.leading = 0

    def handle(self, queue, byte):
        if byte is END and self.leading != 0:
            self.leading = 0
            return Error()
        if byte is END:
            return FINISHED
        if self.leading != 0:
            leading = self.leading
            self.leading = 0
            pointer = None
            offset = 0x40 if byte < 0x7F else 0x41
            leading_offset = 0x81 if leading < 0xA0 else 0xC1
            if 0x40 <= byte <= 0x7E or 0x80 <= byte <= 0xFC:
                pointer = (leading - leading_offset) * 188 + byte - offset
            if pointer is not None and 8836 <= pointer <= 10715:
                return [0xE000 - 8836 + pointer]
            point = None if pointer is None else self.jis0208.get(pointer)
            if point is not None:
                return [point]
            if byte < 0x80:
                queue.restore([byte])
            return Error()
        if byte <= 0x80:
            return [byte]
        if 0xA1 <= byte <= 0xDF:
            return [0xFF61 - 0xA1 + byte]
        if 0x81 <= byte <= 0x9F or 0xE0 <= byte <= 0xFC:
            self.leading = byte
            return CONTINUE
        return Error()


class EucKrDecoder:
    def __init__(self, indexes):
        self.index = indexes.get("euc-kr")
        self.leading = 0

    def handle(self, queue, byte):
        if byte is END and self.leading != 0:
            self.leading = 0
            return Error()
        if byte is END:
            return FINISHED
        if self.leading != 0:
            leading = self.leading
            self.leading = 0
            pointer = None
            if 0x41 <= byte <= 0xFE:
                pointer = (leading - 0x81) * 190 + (byte - 0x41)
            point = None if pointer is None else self.index.get(pointer)
            if point is not None:
                return [point]
            if byte < 0x80:
                queue.restore([byte])
            return Error()
        if byte < 0x80:
            return [byte]
        if 0x81 <= byte <= 0xFE:
            self.leading = byte
            return CONTINUE
        return Error()


class ReplacementDecoder:
    def __init__(self, indexes):
        self.returned = False

    def handle(self, queue, byte):
        if byte is END:
            return FINISHED
        if not self.returned:
            self.returned = True
            return Error()
        return FINISHED


class Utf16Decoder:
    def __init__(self, indexes, big):
        self.big = big
        self.leading_byte = None
        self.surrogate = None

    def handle(self, queue, byte):
        if byte is END and (self.leading_byte is not None
                            or self.surrogate is not None):
            self.leading_byte = self.surrogate = None
            return Error()
        if byte is END:
            return FINISHED
        if self.leading_byte is None:
            self.leading_byte = byte
            return CONTINUE
        if self.big:
            unit = (self.leading_byte << 8) + byte
        else:
            unit = (byte << 8) + self.leading_byte
        self.leading_byte = None
        if self.surrogate is not None:
            leading = self.surrogate
            self.surrogate = None
            if 0xDC00 <= unit <= 0xDFFF:
                return [0x10000 + ((leading - 0xD800) << 10)
                        + (unit - 0xDC00)]
            high, low = unit >> 8, unit & 0xFF
            queue.restore([high, low] if self.big else [low, high])
            return Error()
        if 0xD800 <= unit <= 0xDBFF:
            self.surrogate = unit
            return CONTINUE
        if 0xDC00 <= unit <= 0xDFFF:
            return Error()
        return [unit]


class UserDefinedDecoder:
    def __init__(self, indexes):
        pass

    def handle(self, queue, byte):
        if byte is END:
            return FINISHED
        if byte < 0x80:
            return [byte]
        return [0xF780 + byte - 0x80]


#  The encoders, whose `handle(queue, point)` is the standard's handler
#  and returns FINISHED, an Error with its code point or a list of bytes.

class Utf8Encoder:
    def __init__(self, indexes):
        pass

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        return list(chr(point).encode("utf-8"))


class SingleByteEncoder:
    def __init__(self, indexes, name):
        self.indexes, self.name = indexes, name

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        if point < 0x80:
            return [point]
        pointer = self.indexes.pointer(self.name, point)
        return Error(point) if pointer is None else [pointer + 0x80]


class Gb18030Encoder:
    SIDE = {0xE78D: (0xA6, 0xD9), 0xE78E: (0xA6, 0xDA), 0xE78F: (0xA6, 0xDB),
            0xE790: (0xA6, 0xDC), 0xE791: (0xA6, 0xDD), 0xE792: (0xA6, 0xDE),
            0xE793: (0xA6, 0xDF), 0xE794: (0xA6, 0xEC), 0xE795: (0xA6, 0xED),
            0xE796: (0xA6, 0xF3), 0xE81E: (0xFE, 0x59), 0xE826: (0xFE, 0x61),
            0xE82B: (0xFE, 0x66), 0xE82C: (0xFE, 0x67), 0xE832: (0xFE, 0x6D),
            0xE843: (0xFE, 0x7E), 0xE854: (0xFE, 0x90), 0xE864: (0xFE, 0xA0)}

    def __init__(self, indexes, gbk=False):
        self.indexes, self.gbk = indexes, gbk

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        if point < 0x80:
            return [point]
        if point == 0xE5E5:
            return Error(point)
        if self.gbk and point == 0x20AC:
            return [0x80]
        if point in self.SIDE:
            return list(self.SIDE[point])
        pointer = self.indexes.pointer("gb18030", point)
        if pointer is not None:
            trailing = pointer % 190
            offset = 0x40 if trailing < 0x3F else 0x41
            return [pointer // 190 + 0x81, trailing + offset]
        if self.gbk:
            return Error(point)
        pointer = self.indexes.ranges_pointer(point)
        byte1, pointer = divmod(pointer, 10 * 126 * 10)
        byte2, pointer = divmod(pointer, 10 * 126)
        byte3, byte4 = divmod(pointer, 10)
        return [byte1 + 0x81, byte2 + 0x30, byte3 + 0x81, byte4 + 0x30]


class Big5Encoder:
    def __init__(self, indexes):
        self.indexes = indexes

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        if point < 0x80:
            return [point]
        pointer = self.indexes.big5_pointer(point)
        if pointer is None:
            return Error(point)
        trailing = pointer % 157
        offset = 0x40 if trailing < 0x3F else 0x62
        return [pointer // 157 + 0x81, trailing + offset]


class EucJpEncoder:
    def __init__(self, indexes):
        self.indexes = indexes

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        if point < 0x80:
            return [point]
        if point == 0xA5:
            return [0x5C]
        if point == 0x203E:
            return [0x7E]
        if 0xFF61 <= point <= 0xFF9F:
            return [0x8E, point - 0xFF61 + 0xA1]
        if point == 0x2212:
            point = 0xFF0D
        pointer = self.indexes.pointer("jis0208", point)
        if pointer is None:
            return Error(point)
        return [pointer // 94 + 0xA1, pointer % 94 + 0xA1]


class Iso2022JpEncoder:
    def __init__(self, indexes):
        self.indexes = indexes
        self.katakana = indexes.get("iso-2022-jp-katakana")
        self.state = "ascii"

    def handle(self, queue, point):
        if point is END and self.state != "ascii":
            self.state = "ascii"
            return [0x1B, 0x28, 0x42]
        if point is END:
            return FINISHED
        if self.state in ("ascii", "roman") and point in (0x0E, 0x0F, 0x1B):
            return Error(0xFFFD)
        if self.state == "ascii" and point < 0x80:
            return [point]
        if self.state == "roman" and (
                (point < 0x80 and point not in (0x5C, 0x7E))
                or point in (0xA5, 0x203E)):
            if point < 0x80:
                return [point]
            return [0x5C] if point == 0xA5 else [0x7E]
        if point < 0x80:
            queue.restore([point])
            self.state = "ascii"
            return [0x1B, 0x28, 0x42]
        if point in (0xA5, 0x203E):
            queue.restore([point])
            self.state = "roman"
            return [0x1B, 0x28, 0x4A]
        if point == 0x2212:
            point = 0xFF0D
        if 0xFF61 <= point <= 0xFF9F:
            point = self.katakana[point - 0xFF61]
        pointer = self.indexes.pointer("jis0208", point)
        if pointer is None:
            if self.state == "jis0208":
                queue.restore([point])
                self.state = "ascii"
                return [0x1B, 0x28, 0x42]
            return Error(point)
        if self.state != "jis0208":
            queue.restore([point])
            self.state = "jis0208"
            return [0x1B, 0x24, 0x42]
        return [pointer // 94 + 0x21, pointer % 94 + 0x21]


class ShiftJisEncoder:
    def __init__(self, indexes):
        self.indexes = indexes

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        if point <= 0x80:
            return [point]
        if point == 0xA5:
            return [0x5C]
        if point == 0x203E:
            return [0x7E]
        if 0xFF61 <= point <= 0xFF9F:
            return [point - 0xFF61 + 0xA1]
        if point == 0x2212:
            point = 0xFF0D
        pointer = self.indexes.shift_jis_pointer(point)
        if pointer is None:
            return Error(point)
        leading = pointer // 188
        leading_offset = 0x81 if leading < 0x1F else 0xC1
        trailing = pointer % 188
        offset = 0x40 if trailing < 0x3F else 0x41
        return [leading + leading_offset, trailing + offset]


class EucKrEncoder:
    def __init__(self, indexes):
        self.indexes = indexes

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        if point < 0x80:
            return [point]
        pointer = self.indexes.pointer("euc-kr", point)
        if pointer is None:
            return Error(point)
        return [pointer // 190 + 0x81, pointer % 190 + 0x41]


class UserDefinedEncoder:
    def __init__(self, indexes):
        pass

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        if point < 0x80:
            return [point]
        if 0xF780 <= point <= 0xF7FF:
            return [point - 0xF780 + 0x80]
        return Error(point)


class Utf16Encoder:
    """Not the standard's, which gives UTF-16BE/LE no encoder: strings/encoding
    writes each scalar's UTF-16 code units in the encoding's byte order."""

    def __init__(self, indexes, big):
        self.big = big

    def handle(self, queue, point):
        if point is END:
            return FINISHED
        units = [point] if point < 0x10000 else [
            0xD800 + ((point - 0x10000) >> 10),
            0xDC00 + ((point - 0x10000) & 0x3FF)]
        out = []
        for unit in units:
            out += [unit >> 8, unit & 0xFF] if self.big else [
                unit & 0xFF, unit >> 8]
        return out


SINGLE_BYTE = (
    "IBM866", "ISO-8859-2", "ISO-8859-3", "ISO-8859-4", "ISO-8859-5",
    "ISO-8859-6", "ISO-8859-7", "ISO-8859-8", "ISO-8859-8-I", "ISO-8859-10",
    "ISO-8859-13", "ISO-8859-14", "ISO-8859-15", "ISO-8859-16", "KOI8-R",
    "KOI8-U", "macintosh", "windows-874", "windows-1250", "windows-1251",
    "windows-1252", "windows-1253", "windows-1254", "windows-1255",
    "windows-1256", "windows-1257", "windows-1258", "x-mac-cyrillic")


def single_byte_index(name):
    """The index a single-byte encoding reads: ISO-8859-8-I reads 8859-8's."""
    if name == "ISO-8859-8-I":
        return "iso-8859-8"
    return name.lower()


def decoder(indexes, name):
    if name in SINGLE_BYTE:
        return SingleByteDecoder(indexes, single_byte_index(name))
    return {
        "UTF-8": Utf8Decoder, "GBK": Gb18030Decoder,
        "gb18030": Gb18030Decoder, "Big5": Big5Decoder,
        "EUC-JP": EucJpDecoder, "ISO-2022-JP": Iso2022JpDecoder,
        "Shift_JIS": ShiftJisDecoder, "EUC-KR": EucKrDecoder,
        "replacement": ReplacementDecoder,
        "UTF-16BE": lambda i: Utf16Decoder(i, True),
        "UTF-16LE": lambda i: Utf16Decoder(i, False),
        "x-user-defined": UserDefinedDecoder,
    }[name](indexes)


def encoder(indexes, name):
    if name in SINGLE_BYTE:
        return SingleByteEncoder(indexes, single_byte_index(name))
    return {
        "UTF-8": Utf8Encoder, "replacement": Utf8Encoder,
        "GBK": lambda i: Gb18030Encoder(i, gbk=True),
        "gb18030": Gb18030Encoder, "Big5": Big5Encoder,
        "EUC-JP": EucJpEncoder, "ISO-2022-JP": Iso2022JpEncoder,
        "Shift_JIS": ShiftJisEncoder, "EUC-KR": EucKrEncoder,
        "UTF-16BE": lambda i: Utf16Encoder(i, True),
        "UTF-16LE": lambda i: Utf16Encoder(i, False),
        "x-user-defined": UserDefinedEncoder,
    }[name](indexes)


def process(coder, queue, mode, out):
    """The standard's "process a queue" until its end; raises Fatal."""
    while True:
        result = coder.handle(queue, queue.read())
        if result is FINISHED:
            return
        if result is CONTINUE:
            continue
        if isinstance(result, Error):
            if mode == "fatal":
                raise Fatal()
            if mode == "replacement":
                out.append(0xFFFD)
            else:
                out.extend(b"&#%d;" % result.point)
            continue
        out.extend(result)


BOM_STRIPPED = ("UTF-8", "UTF-16BE", "UTF-16LE")


def decode(indexes, name, data, mode="replacement", strip_bom=True):
    """The code points `name`'s decoder gives `data`, as TextDecoder gives
    them: a leading U+FEFF of UTF-8 and UTF-16 is dropped unless
    `strip_bom` is false.  Raises Fatal in the "fatal" mode."""
    out = []
    process(decoder(indexes, name), Queue(data), mode, out)
    if strip_bom and name in BOM_STRIPPED and out[:1] == [0xFEFF]:
        out = out[1:]
    return out


def encode(indexes, name, points, mode="fatal"):
    """The bytes `name`'s encoder gives the scalars `points`; "html" writes
    a numeric character reference for each it cannot.  Raises Fatal."""
    out = []
    process(encoder(indexes, name), Queue(points), mode, out)
    return bytes(out)


def bom(data):
    """The standard's BOM sniff: the encoding and the BOM's length, or None."""
    if data[:3] == b"\xef\xbb\xbf":
        return "UTF-8", 3
    if data[:2] == b"\xfe\xff":
        return "UTF-16BE", 2
    if data[:2] == b"\xff\xfe":
        return "UTF-16LE", 2
    return None
