"""One LDC1 frame per message. A schema is an ordered string of q/d codes."""

from struct import Struct

_HEADER = Struct("<4sQQ")
_TYPES = {"q": Struct("<q"), "d": Struct("<d")}


def _schema(schema):
    if not schema or any(tag not in _TYPES for tag in schema):
        raise ValueError("expected one or more q/d column types")
    return schema.encode("ascii")


def encode(schema, columns):
    """Pack equal-length sequences, using None for a missing cell."""
    tags = _schema(schema)
    if len(columns) != len(tags):
        raise ValueError("wrong number of columns")
    rows = len(columns[0])
    result = bytearray(_HEADER.pack(b"LDC1", len(tags), rows))
    result.extend(tags)
    for tag, column in zip(schema, columns):
        if len(column) != rows:
            raise ValueError("unequal column lengths")
        result.extend(value is not None for value in column)
        for value in column:
            result.extend(_TYPES[tag].pack(0 if value is None else value))
    return bytes(result)


def decode(schema, frame):
    """Return lists of nullable cells only after the whole frame succeeds."""
    tags = _schema(schema)
    frame = memoryview(frame).cast("B")
    if len(frame) < _HEADER.size:
        raise EOFError("truncated header")
    magic, count, rows = _HEADER.unpack_from(frame)
    if magic != b"LDC1" or count != len(tags):
        raise ValueError("unexpected format or column count")
    at = _HEADER.size + count
    if len(frame) < at:
        raise EOFError("truncated schema")
    if frame[_HEADER.size:at] != tags:
        raise ValueError("wrong schema")
    size = at + 9 * rows * count
    if len(frame) < size:
        raise EOFError("truncated columns")
    if len(frame) != size:
        raise ValueError("trailing bytes")
    columns = []
    for tag in schema:
        mask = frame[at:at + rows]
        if any(bit > 1 for bit in mask):
            raise ValueError("invalid presence byte")
        values = _TYPES[tag].iter_unpack(frame[at + rows:at + 9 * rows])
        columns.append([value if valid else None
                        for valid, (value,) in zip(mask, values)])
        at += 9 * rows
    return columns
