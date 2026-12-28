"""Checked module declarations. Each request runs on both target descriptions."""
from pathlib import Path


NEGATIVE = ("type-alias-cycle", "nominal-struct-recursive-layout",
            "nominal-struct-recursive-zero-array", "nominal-struct-recursive-alias-field",
            "nominal-struct-recursive-alias-zero-array", "r440-c-layout-zero-array",
            "nominal-struct-recursive-payload", "nominal-struct-recursive-alias-payload",
            "module-scalar-fold-overflow", "fixed-array-bound-invalid", "c-packed-aligned-part")


def count_cases():
    """Compare the same array declarations with and without a rooted body."""
    for name, binding in (("named", "j := x"), ("plus", "j := x + 1"),
                          ("written", "j: usize = x")):
        array = "x: [j]u8 = zeroed"
        yield "count-cycle-" + name, f"{binding}\n{array}\n"
        yield "count-back-" + name, f"{array}\n{binding}\n"

    yield "count-cycle-pointer", "j := x\nx: ptr [j]u8 = zeroed\n"
    for name, declaration in (("alias", "t: type = [j]u8"),
                              ("field", "t: type = struct a: [j]u8 end t")):
        bindings = "j := x\nx: t = zeroed"
        yield "count-cycle-" + name, f"{declaration}\n{bindings}\n"
        yield "count-back-" + name, f"{bindings}\n{declaration}\n"
    yield "count-whole-sum", "j: usize = x + 1\nx: [2]u8 = zeroed\ny: [j]u8 = zeroed\n"
    yield "count-whole-array", "j: usize = x\nx: [2]u8 = zeroed\ny: [j]u8 = zeroed\n"

    record = "s: type = struct a: [2]u8 end s\nv: s = zeroed\n"
    yield "count-field-copy", record + "j := v.a\ny: [j]u8 = zeroed\n"
    yield "count-field-scalar", record + "j: usize = v.a\ny: [j]u8 = zeroed\n"
    yield "count-field-direct", record + "y: [v.a]u8 = zeroed\n"

    for name, prefix, local in (
        ("module", "j := 2\n", ""), ("inferred", "", "j := 2"),
        ("typed", "", "j: usize = 2"), ("mutable", "", "mut j: usize = 2"),
    ):
        yield "count-storage-" + name, prefix + f"f: () -> none = {local} mut x: [j + 1]u8 end f\n"

    wide = "k: u128 = 18446744073709551616\n"
    for name, prefix, count in (
        ("plain", "", "2"), ("negative", "m: i32 = -1\n", "m"),
        ("wide", wide, "k"), ("inferred", wide + "j := k + 1\n", "j"),
        ("product", "", "5000000000 * 5000000000"),
        ("literal", "", "1 / 0"), ("computed", "", "1 / (2 - 2)"),
    ):
        yield "local-count-" + name, prefix + f"f: () -> none = mut x: [{count}]u8 end f\n"


def aggregate_cases():
    record = """q: type = struct n: usize end q
s: type = struct
    a: [2]u8
    n: usize
    b: q
end s
v: s = zeroed
"""
    for name, binding in (
        ("addition", "j: usize = v.n + 1"), ("negation", "j := -v.n"),
        ("chain", "j := v.b.n"), ("conversion", "j := usize(v.n)"),
        ("record", "j: q = v.b"), ("inferred", "j := v.b"),
        ("array", "j := v.a"), ("length", "j: usize = lenof v.a"),
        ("length-add", "j: usize = lenof v.a + 1"),
        ("length-pair", "j := lenof v.a + lenof v.a"),
        ("length-scalar", "j := lenof v.n"), ("length-record", "j := lenof v.b"),
        ("offset-value", "j: usize = offsetof v.n"), ("offset-copy", "j := offsetof v.a"),
        ("offset-missing", "j := offsetof s.unknown"), ("offset-past", "j := offsetof s.n.a"),
        ("type-path", "j: v.n = 1"), ("size-path", "j := sizeof v.a"),
        ("convert-array", "j := u8(v.a)"), ("index-add", "j: usize = v.a[0] + 1"),
        ("compare-fields", "j: bool = v.a == v.a"), ("mix", "j: usize = v.n + v.a"),
        ("index", "j: usize = v.a[0]"), ("scalar", "j: u8 = v"),
        ("compare", "j: bool = v == v"), ("compare-inferred", "j := v <> v"),
        ("arithmetic", "j: usize = v.a + 1"), ("pointer", "p: ptr s = zeroed\nj: usize = p.n"),
        ("two", "j := v.n + v.n"), ("count", "j := v.n + 1\ny: [j]u8 = zeroed"),
    ):
        yield "module-field-" + name, record + binding + "\n"
    for name, binding in (
        ("typed", "j: [2]u8 = x + 1"), ("inferred", "j := x + 1"),
        ("negated", "j := -x"), ("overflow", "j: u8 = x + 300"),
        ("pointer", "j: ptr u8 = x + 1"), ("logical", "j: usize = x and x"),
        ("length-index", "j := lenof x[0]"), ("offset", "j := offsetof x.a"),
        ("convert", "j := u8(x)"), ("convert-add", "j := u8(x + 1)"),
        ("zeroed", "j := x + zeroed"), ("zeroed-written", "j: [2]u8 = x + zeroed"),
        ("index-invalid", "j: usize = x[true]"), ("index-past", "j: usize = x[5]"),
        ("equal", "j: bool = x == x"), ("order", "j := x < x"),
    ):
        yield "module-array-" + name, f"x: [2]u8 = zeroed\n{binding}\n"


def cases():
    for name in NEGATIVE:
        source = Path("compiler/tests/fixtures/negative") / name / "program.ldn"
        yield name, [(b"program.ldn", source.read_bytes())]

    def group(*units):
        return [(f"unit{i}.ldn".encode(), (text.strip() + "\n").encode())
                for i, text in enumerate(units)]

    yield "names", group("a: type = b\nb: type = u32\nc: type = [2]a")
    yield "nominal", group("""
left: type = struct
    n: usize
end left
right: type = struct
    n: usize
end right
other: type = left
pair: type = struct
    a: other
    b: right
end pair
""")
    yield "self", group("node: type = struct\n    next: ptr mut node\n    children: []node\nend node")
    units = ("chain: type = link\nhead: type = struct\n    back: ptr chain\n    count: u8\nend head",
             "link: type = struct\n    value: head\n    next: ptr link\nend link")
    yield "forward", group(*units)
    yield "reverse", group(*reversed(units))
    yield "mutual", group("a: type = struct\n    b: b\nend a\nb: type = struct\n    a: a\nend b")
    yield "alias-self", group("a: type = a")
    yield "alias-pointer", group("a: type = ptr a")
    yield "signature", group("""
op: type = (x, y: i32) -> (n: i32, ok: bool)
table: type = struct
    apply: op
    next: ptr table
end table
use: (f: op, inout n: i32) -> none =
end use
""")
    yield "borrow", group("view: type = (p: []u8) -> (v: []u8 from p)")
    yield "callback", group("cb: type = extern(c) (v: u32) -> (r: i32)")
    yield "atoms", group("no: atom\nyes: atom\nanswer: type = no | yes\nmaybe: type = ptr u8 | no")
    yield "fallible", group("bad: atom\nread: type = () -> (v: u8) ! bad")
    yield "views", group("words: type = struct\n    a: utf8\n    b: utf16\n    c: cstring\nend words")
    yield "distinct", group("metres: type = distinct usize\ndistance: type = metres")
    yield "padding", group("""
packet: type = struct
    lead: u8
    data: usize
    tail: u8
end packet
size: usize = sizeof packet
alignment: usize = alignof packet
position: usize = offsetof packet.data
""")
    yield "nested", group("""
leaf: type = struct
    x: u8
    y: u32
end leaf
branch: type = struct
    flag: bool
    path: leaf
    matrix: [2][3]u16
    empty: [0]usize
end branch
offset: usize = offsetof branch.path.y
""")
    yield "scalar", group("record: type = struct\n    " + "\n    ".join(
        f"f{i}: {kind}" for i, kind in enumerate(
            "u8 u16 u32 u64 u128 i8 i16 i32 i64 i128 usize isize f32 f64 bool".split())) + "\nend record")

    def record(name, policy, fields):
        rows = "\n    ".join(fields.split(", "))
        return group(f"{name}: type = layout({policy}) struct\n    {rows}\nend {name}")

    for policy in ("c", "c, packed"):
        tag = policy.replace(", ", "-")
        yield tag, record("packet", policy, "x: u8, y: u16, z: u32")
        yield tag + "-tail", record("packet", policy, "x: u8, y: [0]u32")
    for name, fields in (("slice", "bad: []u8"), ("wide", "bad: u128"),
                         ("tail", "bad: [0]u8, n: usize")):
        yield "invalid-c-" + name, record("bad", "c", fields)
    yield "unaligned", group("bad: type = layout(c, packed) struct\n    x: u8\n    y: [2]u16\nend bad")
    for name, fields in (("holes", "a: u3 at 1..3, b: bool at 8"),
                         ("pins", "pins: [4]u2 at 8..15, flag: bool at 31"),
                         ("top", "flag: bool at 63"),
                         ("overlap", "a: u3 at 0..2, b: bool at 2"),
                         ("range", "a: u3 at 3..1"), ("past", "a: bool at 64"),
                         ("width", "a: u8 at 1..4"), ("missing", "x: bool"),
                         ("fraction", "a: [3]u2 at 0..4")):
        yield "bits-" + name, record("image", "packed", fields)
    yield "carrier", group("image: type = layout(packed, u32) struct\n    a: bool at 1\nend image")
    yield "carrier-short", group("image: type = layout(packed, u8) struct\n    a: bool at 8\nend image")
    yield "object", group("item: type = struct\n    a: [4294967292]u8\n    b: u32\nend item")
    yield "product", group("item: type = struct\n    a: [2147483648]u16\nend item")
    yield "tail-overflow", group("item: type = struct\n    n: u32\n    a: [4294967291]u8\nend item")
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

    yield "variant", group("""
event: type = struct
    prefix: u8
    kind: variant
        idle |
        small: (flag: bool, value: u16) |
        large: (value: usize, tail: u8)
    end kind
    trailer: u16
end event
""")
    yield "encoded", group("""
a: atom
b: atom
c: atom
mode: type = u4 (a = 0 | b = 1 | c = 4)
image: type = layout(packed, u32) struct
    mode: mode at 1..4
    pins: [4]u2 at 8..15
    flag: bool at 31
end image
""")
    yield "wide", group("a: u128 = 18446744073709551616\nb: u128 = a + 1")
    yield "divzero", group("a: i32 = 8 / 0")
    yield "negative", group("a: type = [1 - 2]u16")
    yield "multiply", group("a: u64 = 4294967296 * 4294967296")
    yield "cast", group("a: u32 = u32(4) + 2")
    yield "shift", group("a: u32 = 2 << 3")
    yield "bitwise", group("a: u32 = (15 & 7) | 16")
    yield "reordered", group("a: atom\nb: atom\nchoice: type = b | a")
    yield "atom-fields", group("""
a: atom
b: atom
mode: type = u3 (a = 1 | b = 4)
data: type = struct
    tag: a
    choice: a | b
    field: mode
end data
""")
    yield "unpacked-width", group("a: type = struct\n    x: u3\nend a")
    yield "alias-width", group("a: type = u3")
    yield "alias-signature", group("a: type = (x: a) -> none")
    yield "alias-array", group("a: type = [1]b\nb: type = [2]a")
    yield "alias-slice", group("a: type = []a")
    yield "limit", group("a: type = [18446744073709551615]u8")
    yield "product64", group("a: type = [9223372036854775808]u16")
    yield "object64", group("""
a: type = struct
    x: [18446744073709551615]u8
    y: u8
end a
""")
    yield "edges128", group("""
a: u128 = 340282366920938463463374607431768211455
b: i128 = -170141183460469231731687303715884105728
""")
    yield "overflow128", group("a: u128 = 340282366920938463463374607431768211455 + 1")
    yield "operations", group("""
a: u8 = 255 +% 1
b: i8 = 127 +% 1
c: u8 = 2 -% 3
d: u8 = 255 *% 5
e: i32 = -17 % 3
f: i32 = -8 >> 2
g: u8 = 1 << 8
h: u32 = 0xff ^ 1
i: u8 = ~0
j: u8 = 200 + 100 - 100
""")
    yield "before-wrap", group("a: u8 = 256 +% 1")
    yield "before-shift", group("a: u8 = 1 >> -1")
    yield "intermediate", group("a: u8 = (200 + 100) -% 2")
    yield "short-circuit", group("a: bool = false and (1 / 0 == 0)")
    for name, base in (("array", "[4]u8"), ("word", "usize"), ("ptr", "ptr u8")):
        yield "distinct-c-" + name, group(f"""
m: type = distinct {base}
p: type = layout(c) struct
    a: u8
    b: m
end p
""")
    for policy in ("c", "c, packed"):
        yield "byte-member-" + policy.replace(", ", "-"), group(f"""
m: type = layout({policy}) struct
    x: u8
end m
p: type = layout(c, packed) struct
    b: m
end p
""")
    prefix = "s: type = struct\n    p: ptr s\nend s\n"
    yield "bound-recursive", group("s: type = struct\n    p: ptr s\n    n: [sizeof ptr s]u8\nend s")
    yield "bound-scalar", group("small: type = usize\nt: type = [sizeof small + alignof u16]u8")
    for name, expr in (("size", "sizeof s"), ("alignment", "alignof s"),
                       ("offset", "offsetof s.p"), ("conversion", "usize(2)"),
                       ("shift", "1 << 2"), ("scalar", "sizeof usize")):
        yield "bound-direct-" + name, group(prefix + f"t: type = [{expr}]u8")
        yield "bound-through-" + name, group(prefix + f"k: usize = {expr}\nt: type = [k]u8")
    yield "bound-chain", group(prefix + "k: usize = sizeof s\nm: usize = k * 2\nt: type = [m]u8")
    yield "bound-mutable", group("mut n: usize = 3\nt: type = [n]u8")
    for name, kind, operand in (("unsigned", "u8", "256"), ("signed", "i8", "200"),
                                ("negative", "u8", "-1"), ("sum", "u8", "255 + 1"),
                                ("nested", "u8", "u16(256)")):
        yield "cast-" + name, group(f"a: {kind} = {kind}({operand})")
    yield "cast-add", group("a: u16 = u16(70000) + 1")
    for name, first, second in (
        ("bool", "[true]u8", "[false]u8"),
        ("div", "[1 / 0]u8", "[2 / 0]u8"),
        ("recursive", "q", "q"),
        ("mixed", "q", "[true]u8"),
    ):
        yield "fields-" + name, group(f"q: type = struct\n    a: {first}\n    b: {second}\nend q")
    yield "fields-direct", group(prefix + "q: type = struct\n    a: [sizeof s]u8\n    b: [alignof s]u8\nend q")
    yield "fields-count", group(prefix + "k: usize = sizeof s\nq: type = struct\n    a: [k]u8\n    b: [k]u8\nend q")
    yield "fields-c", record("q", "c", "a: []u8, b: [true]u8")
    yield "fields-variant", group("""
q: type = struct
    kind: variant
        idle |
        big: (a: [true]u8, b: [false]u8)
    end kind
end q
""")
    yield "inner-count", group("t: type = [1 / 0][2 / 0]u8")
    yield "inner-name", group(prefix + "k: usize = sizeof s\nt: type = [k][k]u8")
    yield "reuse-failure", group("k: u8 = 1 / 0\nm: u8 = k\nn: u8 = k + 1")
    yield "reuse-range", group("k: u8 = 300\nm: u8 = k")
    yield "reuse-forward", group("m: u8 = k\nk: u8 = 300")
    yield "reuse-sum", group("k: u8 = 200 + 100\nm: u8 = k + 1\nn: u8 = k + 2\np: u8 = k - 100")
    yield "reuse-cycle", group("a: usize = b + 1\nb: usize = a + 1\nc: usize = a")
    for name, expr in (("divide", "1 / 0 + 2 / 0"), ("cast", "u8(256) + u8(257)"),
                       ("wrap", "300 +% 301"), ("add", "300 + 301")):
        yield "operands-" + name, group("a: u8 = " + expr)
    yield "operands-bool", group("a: bool = (1 / 0 == 0) and (2 / 0 == 0)")
    yield "separate-minus", group("a: u8 = -(1)\nb: i8 = i8(-(129))")
    for name, part in (("slice", "[]u8"), ("wide", "u128"), ("array", "[4]u8"),
                       ("variadic", "u32, ..."), ("pointer", "ptr u8")):
        yield "callback-" + name, group(f"cb: type = extern(c) (v: {part}) -> (r: i32)")
    yield "callback-plain", group(prefix + "cb: type = extern(c) (v: s) -> (r: i32)")
    yield "callback-distinct", group("m: type = distinct [4]u8\ncb: type = extern(c) (v: m) -> (r: i32)")
    yield "callback-errors", group("bad: atom\ncb: type = extern(c) (v: u32) -> (r: i32) ! bad")
    yield "callback-field", group("""
bad: atom
s: type = layout(c) struct
    b: extern(c) (v: u32) -> (r: i32) ! bad
end s
""")
    yield "callback-tail", group("""
cb: type = extern(c) (v: u32, ...) -> (r: i32)
s: type = layout(c) struct
    b: cb
end s
""")
    yield "callback-result", group("cb: type = extern(c) () -> (r: []u8)")
    yield "callback-results", group("cb: type = extern(c) () -> (a: u8, b: i32)")
    yield "callback-convention", group("cb: type = extern(c) (inout v: u32) -> none")
    yield "callback-record", group("""
s: type = layout(c) struct
    x: u32
end s
cb: type = extern(c) (v: s) -> (r: s)
""")
    yield "array-referent", group("d: type = distinct ptr [4]u8")
    yield "array-signature", group(prefix + "cb: type = (x: [4]u16, y: ptr [2]s) -> (r: [3]s)")
    yield "fold-conversions", group("a: u8 = u8(255 + 1) + u8(255 + 2)")
    yield "literal-before-fold", group("a: u8 = u8(255 + 1) + u8(256)")
    for kind, value in (("u32", "1"), ("u128", "18446744073709551616")):
        for name, expr in (("named", "k"), ("quotient", "k / 2")):
            yield f"bound-carrier-{kind}-{name}", group(
                f"k: {kind} = {value}\nj: u64 = {expr}\nq: type = [j]u8")
    yield "measure-both", group("a: usize = sizeof [1 / 0]s + sizeof [2 % 0]u8\n"
                                "s: type = struct\n    x: [true]u8\nend s")
    yield "measure-sibling", group("a: usize = sizeof [a]u8 + 1 / 0")
    yield "measure-short", group("a: bool = false and (sizeof [1 / 0]u8 > 0)")
    yield "recursive-count-measurement", group("a: u8 = sizeof [a]u8")
    yield "conversion-binding", group("a: u8 = u16(255)")
    yield "distinct-bound", group("d: type = distinct usize\nk: d = d(3)\nt: type = [k]u8")
    yield "wide-bound", group("k: u128 = 4\nt: type = [k]u8\nn: usize = sizeof t")
    for name, policy, signature in (
        ("plain", "", "(v: s) -> none"),
        ("result", "", "() -> (r: s)"),
        ("packed", "layout(c, packed) ", "(v: s) -> none"),
        ("natural", "layout(c) ", "(v: s) -> none"),
        ("pointer", "", "(v: ptr s) -> none"),
    ):
        yield "callback-self-" + name, group(
            f"s: type = {policy}struct\n    a: u8\n    cb: extern(c) {signature}\nend s")
    for name, policy in (("plain", ""), ("natural", "layout(c) ")):
        yield "callback-mutual-" + name, group(
            "a: type = layout(c) struct\n    cb: extern(c) (v: b) -> none\nend a\n"
            f"b: type = {policy}struct\n    x: a\nend b")
    yield "callback-self-tail", group("""
s: type = layout(c) struct
    cb: extern(c) (v: s) -> none
    tail: [0]u8
end s
""")
    yield "callback-two-errors", group("cb: type = extern(c) (v: []u8, w: [true]u8) -> (r: i32)")
    yield "callback-invalid-first", group("cb: type = extern(c) (v: [true]u8, w: []u8) -> none")
    yield "array-invalid-body", group(
        "q: type = struct\n    f: [true]u8\nend q\nt: type = [1 / 0]q\nu: type = [2 / 0]q")
    yield "array-invalid-forward", group("t: type = [1 / 0]q\nq: type = struct\n    f: [true]u8\nend q")
    yield "oversized-field", group("""
q: type = struct
    a: [4294967295]u8
    b: [2]u8
end q
r: type = struct
    x: q
    y: [true]u8
end r
""")
    yield "bound-target-sum", group("k: u64 = 4294967295\nt: type = [k + 1]u8")
    yield "bound-target-product", group("k: u32 = 65536\nt: type = [k * k]u8\nu: type = [k * k * k * k]u8")
    yield "distinct-constructor", group("d: type = distinct u8\na: d = d(3)\nb: u8 = u8(a)")
    yield "distinct-literal", group("d: type = distinct u8\na: d = d(300)")
    yield "distinct-sum", group("d: type = distinct u8\na: d = d(255 + 1)")
    yield "alias-conversion", group("w: type = u8\na: u8 = w(1)")
    for name, arg, value in (("name", "k", "300"), ("sum", "k + 1", "200 + 100")):
        cast = f"a: u8 = u8({arg})"
        source = "k: u8 = " + value
        yield "cast-forward-" + name, group(cast + "\n" + source)
        yield "cast-backward-" + name, group(source + "\n" + cast)
    for name, expr in (
        ("complement", "~300"), ("complement-sum", "~(200 + 100)"),
        ("cast-first", "u8(255 + 1) + 300"), ("cast-last", "300 + u8(255 + 1)"),
        ("cast-wrap", "u8(200 + 100) +% 300"), ("cycle-wrap", "a +% 300"),
        ("two-sums", "(200 + 100) +% (200 + 101)"), ("chain-div", "1 / 0 / 0"),
    ):
        yield "operands-" + name, group("a: u8 = " + expr)
    yield "operands-cycle", group("a: u8 = b + 300\nb: u8 = a")
    yield "operands-negations", group("a: i8 = -(-(200))")
    for name, expr in (
        ("literal-context", "(300 + 1) + u8(300)"),
        ("complement-first", "~300 + u8(255 + 1)"),
        ("sum-first", "(200 + 100) +% 300"),
        ("literal-first", "300 +% (200 + 100)"),
        ("complement-operand", "~(300 + 1)"),
        ("nested-wrap", "(200 + 100) +% u8(255 + 1)"),
    ):
        yield "range-" + name, group("a: u8 = " + expr)
    for name, kind, value, count in (
        ("past", "u8", "1", "200 + 100"), ("zero", "u8", "0", "200 + 100"),
        ("multiple", "u8", "1", "255 + 1"), ("negative", "i8", "1", "0 - 1"),
        ("negative-unsigned", "u8", "1", "0 - 1"), ("invalid", "u8", "1", "300"),
        ("word", "u32", "1", "4294967295 + 1"), ("signed", "i8", "-1", "7"),
        ("exhausted", "i8", "-1", "8"), ("large", "i8", "-1", "100 + 100"),
    ):
        yield "shift-" + name, group(
            f"a: {kind} = {value} >> ({count})\nb: {kind} = {value} << ({count})")
    for name, expr in (
        ("cycle", "a + 300"), ("cycle-right", "300 + a"), ("cycle-wrap", "a +% 300"),
        ("sum", "(200 + 100) +% 300"), ("complement", "~(200 + 100) + 300"),
        ("nested", "u8(255 + 1) + 300"),
    ):
        yield "cast-operand-" + name, group("a: u8 = u8(" + expr + ")")
    yield "cast-mutual", group("a: u8 = u8(b + 300)\nb: u8 = a")
    yield "cast-forward-wrap", group("a: u8 = u8(k +% 300)\nk: u8 = 300")
    yield "cast-backward-wrap", group("k: u8 = 300\na: u8 = u8(k +% 300)")
    yield "divisor-range", group("a: u8 = 1 / (300 - 300)\nb: u8 = 1 % (300 - 300)")
    yield "divisor-binding", group("k: u8 = 300 - 300\na: u8 = 1 / k")
    for name, count in (("divide", "1 / 0"), ("bool", "true"), ("negative", "0 - 1")):
        yield "recursive-count-" + name, group(f"s: type = struct\n    x: [{count}]s\nend s")
    yield "recursive-count-pointer", group("s: type = struct\n    x: [1 / 0]ptr s\nend s")
    yield "recursive-count-alias", group("s: type = struct\n    x: t\nend s\nt: type = [1 / 0]s")
    yield "recursive-count-mutual", group(
        "a: type = struct\n    x: [1 / 0]b\nend a\nb: type = struct\n    y: a\nend b")
    yield "recursive-count-distinct", group("d: type = distinct [1 / 0]d")
    yield "recursive-distinct", group("a: type = distinct b\nb: type = distinct a")
    big = "q: type = struct\n    a: [4294967295]u8\n    b: [2]u8\nend q"
    before = "r: type = struct\n    x: q\nend r"
    after = "t: type = struct\n    x: q\nend t"
    yield "oversized-before", group(before + "\n" + big)
    yield "oversized-between", group("\n".join((before, big, after)))
    for name, tail in (("tag", ""), ("payload", ", z: [4]u8")):
        yield "oversized-variant-" + name, group(f"""
q: type = struct
    kind: variant
        a: (x: [4294967295]u8{tail}) |
        b: (y: u8)
    end kind
end q
{after}
""")
    for name, first, second in (
        ("copies", "b", "a"), ("first", "d(u8(b))", "a"),
        ("last", "b", "d(u8(a))"), ("both", "d(u8(b))", "d(u8(a))"),
    ):
        yield "image-cycle-" + name, group(f"d: type = distinct u8\na: d = {first}\nb: d = {second}")
    yield "image-cycle-read", group("d: type = distinct u8\na: d = d(u8(b))\nb: d = c\nc: d = b")
    yield "distinct-bool", group("d: type = distinct bool\na: d = d(true)\nb: bool = bool(a)")
    yield "distinct-bool-divide", group("d: type = distinct bool\na: d = d(1 / 0 == 1)")
    copies = "a: d = b\nb: d = a"
    for name, read in (("second", "c: u8 = u8(b)"), ("sum", "c: u8 = u8(a) + 1"),
                       ("both", "c: d = d(u8(a) + u8(b))")):
        yield "image-before-" + name, group("d: type = distinct u8\n" + copies + "\n" + read)
        yield "image-after-" + name, group("d: type = distinct u8\n" + read + "\n" + copies)
    yield "image-independent", group("d: type = distinct u8\n" + copies
                                     + "\nc: d = e\ne: d = c\nf: u8 = u8(a) + u8(c)")
    yield "cycle-fan", group("a: u8 = b + c\nb: u8 = a\nc: u8 = a")
    for name, expr in (("right", "a + u8(255 + 1)"), ("left", "u8(255 + 1) + a"),
                       ("wrap", "a +% u8(255 + 1)"), ("sum", "a + ((200 + 100) +% 1)"),
                       ("complement", "a + ~(200 + 100)"), ("literal", "u8(300) + a"),
                       ("refused", "u8(a) + u8(300)"), ("nested", "u8(u8(255 + 1) + 300 + a)"),
                       ("levels", "u8(u8(u8(a + 300) + 300) + 300)")):
        yield "cycle-operand-" + name, group("a: u8 = " + expr)
    yield "cycle-bad-call", group("a: u8 = u8(300) + b\nb: u8 = a")
    yield "cycle-negative-call", group("a: i8 = i8(-200) + a")
    yield "alias-to-distinct", group("t: type = a\na: type = distinct t")
    yield "alias-distinct-count", group("t: type = a\na: type = distinct [2]t")
    yield "alias-distinct-chain", group("t: type = c\na: type = distinct b\nb: type = distinct c\nc: type = distinct a")
    yield "binding-distinct-cycle", group("v: b\na: type = distinct b\nb: type = distinct a")
    recursive = "s: type = struct\n    x: s\nend s"
    for name, param in (("value", "[1 / 0]s"), ("pointer", "ptr [1 / 0]s"), ("bool", "[true]s")):
        yield "failed-element-" + name, group(f"f: (p: {param}) -> none =\nend f\n" + recursive)
    yield "failed-element-return", group(recursive + "\nf: () -> (r: [1 / 0]s) =\nend f")
    yield "failed-element-alias", group(recursive + "\nt: type = (p: [1 / 0]s) -> none")
    yield "failed-element-big", group(big + "\nf: (p: [1 / 0]q) -> none =\nend f")
    yield "failed-element-bad", group(
        "f: (p: [1 / 0]s) -> none =\nend f\ns: type = struct\n    x: [true]u8\nend s")
    for op in ("sizeof", "alignof"):
        yield "recursive-" + op, group(f"s: type = struct\n    x: [{op} s]u8\nend s")
    yield "recursive-measurement", group(
        "s: type = struct\n    x: [sizeof t]u8\nend s\nt: type = struct\n    y: s\nend t")
    payload = "    k: variant\n        a: (x: [4294967295]u8) |\n        b: (y: u8)\n    end k"
    for name, extra in (("invalid", "    z: [true]u8"), ("recursive", "    z: q"),
                        ("second", payload.replace("k", "m").replace("a: (", "c: (").replace("b: (", "e: ("))):
        yield "variant-excess-" + name, group("q: type = struct\n" + payload + "\n" + extra + "\nend q")
    yield "variant-excess-cases", group("""
q: type = struct
    kind: variant
        a: (x: [4294967295]u8, x2: [2]u8) |
        b: (y: [4294967295]u8, y2: [2]u8)
    end kind
end q
r: type = struct
    x: q
end r
""")
    yield "divisor-conversion", group("a: u8 = 1 / u8(300 - 300)\nb: u8 = 1 / u8(0)")
    yield "wide-subexpression", group("a: u64 = 1 / (18446744073709551615 + 1)")
    yield "wide-count-expression", group("a: u64 = 0 << (4294967296 * 4294967296)")
    yield "wide-count-literal", group("a: u8 = 1 >> (18446744073709551615 + 1)")
    yield "widest-subexpression", group("a: u128 = 1 >> (340282366920938463463374607431768211455 + 1)")
    yield "carrier-conversion", group("a: u8 = u8(u16(200) + 300 - 300)")
    yield "carrier-name", group("k: u16 = 300\na: u8 = u8(k - 300 + 300 - 100)")
    yield "carrier-overflow", group("a: u8 = u8(u16(5) + 300)")
    for name, element, alias in (
        ("array", "[1 / 0]t", "[2]s"), ("pointer", "ptr [1 / 0]t", "[2]s"),
        ("alias-count", "[1 / 0]t", "[1 / 0]s"), ("boolean", "[true]t", "[2]s"),
        ("direct", "[1 / 0][2]s", "s"), ("referent", "[1 / 0]t", "[2]ptr s"),
        ("plain", "[1 / 0]t", "s"),
    ):
        yield "signature-element-" + name, group(
            f"f: (p: {element}) -> none =\nend f\nt: type = {alias}\n" + recursive)
    yield "signature-element-result", group(
        "f: () -> (r: [1 / 0]t) =\nend f\nt: type = [2]s\n" + recursive)
    for op in ("sizeof", "alignof"):
        for name, field, tail in (
            ("distinct", "[{0} t]u8", "t: type = distinct s"),
            ("array", "[{0} [2]s]u8", ""), ("alias", "[{0} t]u8", "t: type = [2]s"),
            ("pointer", "ptr [{0} s]u8", ""), ("callback", "(p: [{0} s]u8) -> none", ""),
            ("left", "[{0} s + 1 / 0]u8", ""), ("right", "[1 / 0 + {0} s]u8", ""),
            ("repeated", "[{0} s + {0} s]u8", ""), ("mixed", "[{0} s + {0} ptr s]u8", ""),
            ("named", "[n]u8", "n: usize = {0} s"),
        ):
            yield f"measure-{op}-{name}", group(
                f"s: type = struct\n    x: {field}\nend s\n{tail}".format(op))
    yield "measure-before", group("n: usize = sizeof s\ns: type = struct\n    x: [n]u8\nend s")
    yield "measure-alias-cycle", group("a: usize = sizeof t\nt: type = [a]u8")
    yield "measure-alias-chain", group("a: usize = sizeof t\nt: type = [b]u8\nb: usize = a")
    yield "measure-inline-cycle", group("a: usize = sizeof [a]u8")
    yield "measure-inline-use", group("t: type = [a]u8\na: usize = sizeof [a]u8")
    yield "short-self", group("a: bool = false and a")
    yield "short-self-or", group("a: bool = true or a")
    yield "short-forward", group("a: bool = false and b\nb: bool = a")
    yield "short-back", group("a: bool = b\nb: bool = false and a")
    yield "short-nested", group("a: bool = false and (a and true)")
    yield "short-required", group("a: bool = true and a")
    yield "short-independent", group("a: bool = true or b\nb: bool = b")
    yield "overflow-copy", group("a: u64 = 18446744073709551615 + 1\nc: u64 = a")
    yield "overflow-chain", group("b: u64 = 18446744073709551615\na: u64 = b * 2\nc: u64 = a + 1\ne: u64 = c")
    yield "overflow-test", group("a: bool = (18446744073709551615 + 1) > 0")
    yield "short-before-fault", group("a: bool = (false and a) or (1 / 0 == 0)")
    yield "short-before-cycle", group("a: bool = (false and a) or b\nb: bool = b")
    yield "short-failed-left", group("a: bool = true and b\nb: bool = b or a")
    yield "overflow-copy-literal", group("a: u64 = 18446744073709551616\nb: bool = a > 0\nc: u64 = a")
    yield "overflow-copy-computed", group("a: u64 = 18446744073709551615 + 1\nb: bool = a > 0\nc: u64 = a")
    yield "measure-divisor", group("a: usize = sizeof [1 / 0]u8")
    for name, expr in (("divisor", "[1 / 0]s"), ("size", "[sizeof s]u8"), ("nested", "[sizeof [2]s]u8")):
        yield "measure-named-" + name, group(
            "s: type = struct\n    x: [n]u8\nend s\nn: usize = sizeof " + expr)
    beyond = "3402823669209384634633746074317682114550"
    carry = "18446744073709551615 + 1"
    yield "overflow-two-literals", group(f"a: u128 = {beyond}\nc: u128 = a + {beyond}")
    yield "overflow-bool-read", group(f"a: bool = {carry} > 0\nc: bool = a and true\ne: bool = not a")
    yield "overflow-bool-test", group(f"a: u128 = {beyond}\nb: bool = true and (a > 0)")
    yield "overflow-negated", group(f"a: i128 = -{beyond}\nc: i128 = a\ne: bool = a < 0")
    yield "overflow-sum-read", group(f"a: u128 = {beyond} + 1\nc: u128 = a")
    yield "overflow-recovered", group("a: u64 = 18446744073709551616\nc: u64 = a - 1")
    yield "overflow-read-count", group(f"a: u64 = {carry}\nb: u64 = a\nv: [b]u8\nw: [a]u8")
    yield "overflow-literal-count", group(f"v: [a]u8\na: u128 = {beyond}\nw: [a]u8")
    yield "overflow-read-size", group(f"a: u64 = {carry}\nc: usize = sizeof [a]u8")
    yield "overflow-read-field", group(f"a: u64 = {carry}\ns: type = struct\n    x: [a]u8\nend s")
    yield "overflow-read-param", group(f"a: u64 = {carry}\nf: (p: [a]u8) -> none =\nend f")
    for name, kind, value in (("wide", "u64", carry), ("small", "u8", "200 + 100"),
                              ("widest", "u128", "340282366920938463463374607431768211455 + 1")):
        yield "overflow-image-" + name, group(
            f"d: type = distinct {kind}\na: d = d({value})\nc: d = a\ne: d = c\nv: {kind} = {kind}(e)")
    yield "overflow-image-bool", group(f"d: type = distinct bool\na: d = d({carry} > 0)\nc: d = a")
    yield "overflow-to-image", group(f"d: type = distinct u64\na: u64 = {carry}\nc: d = d(a)\ne: d = c")
    yield "overflow-image-operands", group("d: type = distinct u8\na: d = d((200 + 100) +% 300)")
    for name, alias, field in (
        ("array", "[sizeof s]u8", "t"), ("pointer", "[sizeof s]u8", "ptr t"),
        ("callback", "[sizeof s]u8", "(p: t) -> none"), ("nested", "[alignof s]u8", "[2]t"),
        ("target", "ptr [sizeof s]u8", "t"), ("param", "(p: [sizeof s]u8) -> none", "t"),
        ("divide", "[sizeof s + 1 / 0]u8", "t"), ("repeated", "[sizeof s]u8", "t\n    y: t"),
        ("plain", "s", "t\n    y: t"), ("measured-array", "[sizeof [2]s]u8", "t"),
        ("named", "[n]u8", "t"),
    ):
        a = "t: type = " + alias
        b = "s: type = struct\n    x: " + field + "\nend s"
        tail = "\nn: usize = sizeof s" if name == "named" else ""
        yield "count-first-" + name, group(a + "\n" + b + tail)
        yield "record-first-" + name, group(b + "\n" + a + tail)
    yield "count-first-chain", group("t: type = [sizeof s]u8\nu: type = t\ns: type = struct\n    x: u\nend s")
    yield "count-first-record", group(
        "t: type = [sizeof s]u8\ns: type = struct\n    x: w\nend s\nw: type = struct\n    y: t\nend w")
    for name, field in (("direct", ""), ("pointer", "ptr ")):
        yield "measure-pair-" + name, group(
            f"s: type = struct\n    x: {field}[sizeof s * sizeof t]u8\nend s\nt: type = struct\n    y: s\nend t")
    large = "[4294967295]u16"
    for name, decl in (("param", "f: (p: [1 / 0]t) -> none =\nend f"), ("binding", "v: [1 / 0]t"),
                       ("bool", "f: (p: [true]t) -> none =\nend f"), ("pointer", "u: type = ptr [1 / 0]t"),
                       ("field", "s: type = struct\n    x: ptr [1 / 0]t\nend s")):
        yield "large-element-" + name, group(decl + "\nt: type = " + large)
    yield "large-inline-param", group(f"f: (p: [1 / 0]{large}) -> none =\nend f")
    yield "large-inline-result", group(f"f: (p: {large}) -> (r: {large}) =\n    r = p\nend f")
    yield "large-inline-type", group(f"t: type = (p: {large}) -> none")
    # A count is part of the type even where the target only stores a pointer.
    for name, count in (("word", "4294967296"), ("product", "65536 * 65536"),
                        ("maximum", "18446744073709551615")):
        array = f"[{count}]u8"
        for site, decl in (
            ("pointer", "t: type = ptr {}"), ("slice", "t: type = []{}"),
            ("signature", "t: type = (p: {}) -> none"),
            ("function", "f: (p: {}) -> none =\nend f"),
            ("argument", "f: (p: ptr {}) -> none =\nend f"),
            ("field", "s: type = struct\n    x: ptr {}\nend s"),
            ("callback", "s: type = struct\n    x: (p: {}) -> none\nend s"),
            ("value", "s: type = struct\n    x: {}\nend s"),
            ("empty", "t: type = [0]{}"), ("zero-size", f"t: type = [{count}][0]u8"),
            ("bad-outer", "f: (p: [1 / 0]{}) -> none =\nend f"),
            ("callback-count", "t: type = (p: [true]{}) -> none"),
            ("size", "a: usize = sizeof ptr {}"), ("align", "a: usize = alignof {}"),
            ("measured", "t: type = [sizeof {}]u8"),
        ):
            yield f"extent-{name}-{site}", group(decl.format(array))
    yield "extent-name", group("n: u64 = 4294967296\nt: type = (p: [n]u8) -> none")
    yield "extent-alias", group("t: type = (p: [sizeof u]u8) -> none\nu: type = [65536][65536]u8")
    yield "extent-invalid", group("t: type = ptr [18446744073709551616]u8")
    yield "extent-negative", group("t: type = ptr [0 - 1]u8")

    for name, source in count_cases():
        yield name, group(source)
    for name, source in aggregate_cases():
        yield name, group(source)
    yield "local-inferred-divisor", group("f: () -> none = x := 1 / 0 end f")
    yield "result-distinct-cycle", group("f: () -> (r: t) = end f\nt: type = distinct t")
    yield "local-measured-divisor", group("f: () -> none = x := sizeof [1 / 0]u8 end f")
    yield "routine-offset", group("f: () -> none = end f\nj: usize = offsetof f.a")
    yield "routine-as-type", group("f: () -> none = end f\nj: f = 2")
    yield "local-written-divisor", group("f: () -> none = mut x: u8 = 1 / 0 end f")
    yield "result-and-body", group("f: () -> (r: [1 / 0]u8) = x := 1 / 0 end f")

    # A module initializer can be wider than a count. Keep the range
    # diagnostic at the use, even when later queries demand the layout.
    for name, value in (("last", "18446744073709551615"),
                        ("next", "18446744073709551616"),
                        ("computed", "18446744073709551615 + 1")):
        yield "bound-direct-" + name, group(f"t: type = ptr [{value}]u8")
        yield "bound-named-" + name, group(f"k: u128 = {value}\nt: type = ptr [k]u8")
        yield "bound-record-" + name, group(f"""
k: u128 = {value}
q: type = struct
    f: [k]u8
    g: u8
end q
n: usize = offsetof q.g
""")
    for kind in ("u64", "u128"):
        yield "bound-intermediate-" + kind, group(f"""
k: {kind} = (18446744073709551615 + 1) / 2
q: type = struct
    f: [k]u8
    g: u8
end q
n: usize = offsetof q.g
""")
    yield "reader-ov26", group("""
a: u64 = 18446744073709551615 + 1
c: u64 = a / 0
""")
    yield "reader-di7", group("""
d: type = distinct i8
a: d = d(-3402823669209384634633746074317682114550)
c: d = a
e: i8 = i8(c)
""")
    yield "reader-di13", group("""
d: type = distinct bool
a: d = d(18446744073709551615 + 1 > 0)
c: d = a
e: bool = bool(c)
""")
    yield "reader-di16", group("""
d: type = distinct u8
e: type = distinct u16
a: d = d(200 + 100)
c: e = e(u16(u8(a)))
""")
    yield "reader-ct9", group("""
a: u128 = 18446744073709551616
v: [a - 18446744073709551615]u8
""")
    yield "reader-ct10", group("""
a: u128 = 18446744073709551616
b: u64 = 3
v: [b]u8
w: [a / a]u8
""")
    yield "reader-ct21", group("""
a: i128 = 170141183460469231731687303715884105727
v: [a + 1]u8
w: [a - a + 1]u8
""")
    yield "reader-ct22", group("""
a: u128 = 340282366920938463463374607431768211455
v: [a + 1]u8
""")
    yield "reader-pe1", group("""
f: (p: t) -> none =
end f
s: type = struct
    x: t
end s
t: type = [sizeof s]u8
""")
    yield "reader-pq2", group("""
s: type = struct
    x: t
end s
t: type = [sizeof s + sizeof w]u8
w: type = struct
    y: t
end w
""")
    yield "reader-pq3", group("""
s: type = struct
    x: t
end s
w: type = struct
    y: t
end w
t: type = [sizeof s + sizeof w]u8
""")
    yield "reader-pq4", group("""
w: type = struct
    y: t
end w
t: type = [sizeof s + sizeof w]u8
s: type = struct
    x: t
end s
""")
    yield "reader-pq5", group("""
w: type = struct
    y: t
end w
s: type = struct
    x: t
end s
t: type = [sizeof s + sizeof w]u8
""")
    yield "reader-pz4", group("""
r: type = struct
    a: t
    b: s
end r
t: type = [sizeof s]u8
s: type = struct
    x: t
end s
""")
    yield "reader-pz5", group("""
r: type = struct
    a: t
    b: s
end r
s: type = struct
    x: t
end s
t: type = [sizeof s]u8
""")
    yield "reader-dn0", group("""
d: type = distinct u8
a: d = d(200 + 100)
c: u16 = u16(u8(a))
""")
    yield "reader-dn3", group("""
d: type = distinct u8
e: type = distinct u16
a: d = d(200 + 100)
b: u8 = u8(a)
c: e = e(u16(b))
""")
    yield "reader-dn11", group("""
d: type = distinct bool
a: d = d(18446744073709551615 + 1 > 0)
e: bool = bool(a)
""")
    yield "reader-dn14", group("""
a: u64 = 18446744073709551615 + 1
c: u64 = a % 0
""")
    yield "reader-mo3", group("""
u: type = ptr t
s: type = struct
    x: t
end s
t: type = [sizeof s]u8
""")
    yield "reader-mo5", group("""
r: type = struct
    a: ptr t
end r
s: type = struct
    x: t
end s
t: type = [sizeof s]u8
""")
    yield "reader-mo6", group("""
r: type = struct
    a: t
end r
s: type = struct
    x: t
end s
t: type = [sizeof s]u8
""")
    yield "reader-mo7", group("""
r: type = struct
    a: t
end r
t: type = [sizeof s]u8
s: type = struct
    x: t
end s
""")
