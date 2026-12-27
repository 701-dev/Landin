"""Checked module declarations. Each request runs on both target descriptions."""
from pathlib import Path


NEGATIVE = ("type-alias-cycle", "nominal-struct-recursive-layout",
            "nominal-struct-recursive-zero-array", "nominal-struct-recursive-alias-field",
            "nominal-struct-recursive-alias-zero-array", "r440-c-layout-zero-array")


def cases():
    for name in NEGATIVE:
        source = Path("compiler/tests/fixtures/negative") / name / "program.ldn"
        yield name, [(b"program.ldn", source.read_bytes())]

    def group(*units):
        return [(f"unit{i}.ldn".encode(), (text.strip() + "\n").encode())
                for i, text in enumerate(units)]

    yield "names", group("a: type = b\nb: type = u32\nc: type = [2]a")
    yield "nominal", group("""
left: type = (n: usize)
right: type = (n: usize)
other: type = left
pair: type = (a: other, b: right)
""")
    yield "self", group("node: type = (next: ptr mut node, children: []node)")
    units = ("chain: type = link\nhead: type = (back: ptr chain, count: u8)",
             "link: type = (value: head, next: ptr link)")
    yield "forward", group(*units)
    yield "reverse", group(*reversed(units))
    yield "mutual", group("a: type = (b: b)\nb: type = (a: a)")
    yield "alias-self", group("a: type = a")
    yield "alias-pointer", group("a: type = ptr a")
    yield "signature", group("""
op: type = (x, y: i32) -> (n: i32, ok: bool)
table: type = (apply: op, next: ptr table)
use: (f: op, inout n: i32) -> none =
end use
""")
    yield "borrow", group("view: type = (p: []u8) -> (v: []u8 from p)")
    yield "callback", group("cb: type = extern(c) (v: u32) -> (r: i32)")
    yield "atoms", group("no: atom\nyes: atom\nanswer: type = no | yes\nmaybe: type = ptr u8 | no")
    yield "fallible", group("bad: atom\nread: type = () -> (v: u8) ! bad")
    yield "views", group("words: type = (a: utf8, b: utf16, c: cstring)")
    yield "distinct", group("metres: type = distinct usize\ndistance: type = metres")
    yield "padding", group("""
packet: type = (lead: u8, data: usize, tail: u8)
size: usize = sizeof packet
alignment: usize = alignof packet
position: usize = offsetof packet.data
""")
    yield "nested", group("""
leaf: type = (x: u8, y: u32)
branch: type = (flag: bool, path: leaf, matrix: [2][3]u16, empty: [0]usize)
offset: usize = offsetof branch.path.y
""")
    yield "scalar", group("record: type = (" + ", ".join(
        f"f{i}: {kind}" for i, kind in enumerate(
            "u8 u16 u32 u64 u128 i8 i16 i32 i64 i128 usize isize f32 f64 bool".split())) + ")")
    for policy in ("c", "c, packed"):
        tag = policy.replace(", ", "-")
        yield tag, group(f"packet: type = layout({policy}) (x: u8, y: u16, z: u32)")
        yield tag + "-tail", group(f"packet: type = layout({policy}) (x: u8, y: [0]u32)")
    for name, fields in (("slice", "bad: []u8"), ("wide", "bad: u128"),
                         ("tail", "bad: [0]u8, n: usize")):
        yield "invalid-c-" + name, group(f"bad: type = layout(c) ({fields})")
    yield "unaligned", group("bad: type = layout(c, packed) (x: u8, y: [2]u16)")
    for name, fields in (("holes", "a: u3 at 1..3, b: bool at 8"),
                         ("pins", "pins: [4]u2 at 8..15, flag: bool at 31"),
                         ("top", "flag: bool at 63"),
                         ("overlap", "a: u3 at 0..2, b: bool at 2"),
                         ("range", "a: u3 at 3..1"), ("past", "a: bool at 64"),
                         ("width", "a: u8 at 1..4"), ("missing", "x: bool"),
                         ("fraction", "a: [3]u2 at 0..4")):
        yield "bits-" + name, group(f"image: type = layout(packed) ({fields})")
    yield "carrier", group("image: type = layout(packed, u32) (a: bool at 1)")
    yield "carrier-short", group("image: type = layout(packed, u8) (a: bool at 8)")
    yield "object", group("item: type = (a: [4294967292]u8, b: u32)")
    yield "product", group("item: type = (a: [2147483648]u16)")
    yield "tail-overflow", group("item: type = (n: u32, a: [4294967291]u8)")
    yield "fold", group("""
n: usize = m * 3 + 2
m: usize = 0x1_0
block: type = [n]u16
size: usize = sizeof block
diff: i32 = 17 - 21
quotient: i32 = -17 / 3
ok: bool = n > m
""")
    yield "target", group("n: usize = sizeof usize * 8\nrow: type = [n]u8")
    yield "edges", group("a: i64 = -9223372036854775808\nb: u64 = 18446744073709551615")
    yield "cycle", group("a: usize = b\nb: usize = a")
    for kind, expression in (("u8", "255 + 1"), ("i8", "-129"), ("u16", "65536"),
                             ("usize", "4294967296"), ("u64", "18446744073709551615 + 1")):
        yield "overflow-" + kind, group(f"n: {kind} = {expression}")
