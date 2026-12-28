"""Adversarial one-file programs for the semantic comparison reader."""


RESOLUTION = {
    "scalar-family-head": """marker: type = concept (t: type)
end marker
(t: type) i32(t) is marker ()
""",
    "missing-family-head": """marker: type = concept (t: type)
end marker
(t: type) nope(t) is marker ()
""",
    "declared-family-head": """marker: type = concept (t: type)
end marker
box: type (t: type) = struct
    item: t
end box
(t: type) box(t) is marker ()
""",
    "wrong-family-head-sort": """marker: type = concept (t: type)
end marker
value: i32 = 1
(t: type) value(t) is marker ()
""",
    "unreachable-collection": """public main: () -> (code: i32) =
    for x in compiler.unreachable() do code = 1 end for
    code = 2
end main
""",
    "noreturn-collection": """stop: () -> noreturn =
    compiler.unreachable()
end stop

public main: () -> (code: i32) =
    for x, i in stop() do code = 1 end for
    code = 2
end main
""",
    "none-collection": """nothing: () -> none =
end nothing

public main: () -> (code: i32) =
    for x in nothing() do code = 1 end for
    code = 2
end main
""",
    "collection-control-leaves": """choose: (c: bool) -> (code: i32) =
    code = 7
    for x in (if c then return else return end if) do
        code = 1
    end for
    code = 2
end choose

public main: () -> (code: i32) =
    code = choose(true)
end main
""",
    "ordinary-collection": """public main: () -> (code: i32) =
    items: [2]i32 = [5, 6]
    code = 0
    for item in items do
        code = code + item
    end for
end main
""",
}


TEMPLATE = """g: (t: type, x: t) -> (v: i32) =
    y: t = 300
    v = 1
end g
"""
TIES = {
    f"tied-{left}-{right}": TEMPLATE
    + f"public run: (x: {left}, y: {right}) -> (v: i32) = v = g(x) + g(y) end run\n"
    for left, right in (
        ("bool", "u8"),
        ("u8", "bool"),
        ("bool", "ptr i32"),
        ("ptr i32", "bool"),
    )
}


DEFERRED = {
    "deferred-memory-order": """public main: () -> (code: i32) =
    mut first: u32 = 0
    mut second: u32 = 0
    _ = compiler.atomic_add(addr first, 1, compiler.relaxed)
    saved := compiler.atomic_exchange(addr second, 2, compiler.relaxed)
    code = i32(compiler.atomic_add(addr first,
        compiler.atomic_add(addr second, saved, compiler.relaxed),
        compiler.relaxed))
end main
""",
}


record = """rec: type = struct
    y: i32
    a: u64
end rec
"""

AGGREGATES = {
    "array-add-update": """run: (x: [4]i32) -> (r: i32) =
    mut y := x
    y += x
    r = y[0]
end run
public main: () -> (code: i32) =
    x: [4]i32 = [1, 2, 3, 4]
    code = run(x)
end main
""",
    "slice-equality": """public run: (x: []u8) -> (r: bool) =
    r = x == x
end run
""",
    "slice-comparison-right": """public run: (x: []u8, y: u8) -> (r: bool) =
    r = y < x
end run
""",
    "slice-to-u8": """public run: (x: []u8) -> (r: u8) =
    r = u8(x)
end run
""",
    "slice-formal-literal-span": """g: (t: type, x: t) -> (v: i32) =
    y: t = 300
    v = 1
end g
public run: (x: []u8) -> (r: i32) =
    r = g(x)
end run
""",
    "struct-construction-expression-return": record + """make: (x: i32) -> (r: rec) = rec(y: x, a: 5) end make
public main: () -> (code: i32) =
    g: rec = make(2)
    code = g.y
end main
""",
    "struct-construction-tail-return": record + """public make: (x: i32) -> (r: rec) =
    n := x
    rec(y: n, a: 5)
end make
""",
    "struct-construction-explicit-result": record + """make: (x: i32) -> (r: rec) =
    r = rec(y: x, a: 5)
end make
public main: () -> (code: i32) =
    g: rec = make(2)
    code = g.y
end main
""",
    "struct-construction-distinct-operand": record + """f: type = distinct rec
public main: () -> (code: i32) =
    l: f = f(rec(y: 1, a: 2))
    code = 0
end main
""",
    "struct-construction-arithmetic-operand": record + """public main: () -> (code: i32) =
    code = rec(y: 1, a: 2) + 1
end main
""",
    "slice-to-bool": """public run: (x: []u8) -> (r: bool) =
    r = bool(x)
end run
""",
    "slice-to-f64": """public run: (x: []u8) -> (r: f64) =
    r = f64(x)
end run
""",
    "slice-text-view": """public run: (x: utf8) -> (r: i32) =
    z: []u8 = []u8(x)
    r = 1
end run
""",
    "struct-construction-nested-operand": record + """public main: () -> (code: i32) =
    code = -rec(y: 1, a: 2) + 1
end main
""",
    "struct-construction-comparison": record + """public run: () -> (r: bool) =
    r = rec(y: 1, a: 2) == rec(y: 1, a: 2)
end run
""",
    "struct-construction-ordinary-argument": record + """get: (q: rec) -> (r: i32) = r = q.y end get
public run: () -> (r: i32) =
    r = get(rec(y: 1, a: 2))
end run
""",
    "distinct-conversion-stored-struct": record + """f: type = distinct rec
public run: (x: rec) -> (r: i32) =
    z: f = f(x)
    r = x.y
end run
""",
}

CONDITIONS = {
    "array-condition": """public run: (x: [2]i32) -> (r: i32) =
    if x then
        r = 1
    else
        r = 2
    end if
end run
""",
    "struct-condition": record + """public run: (x: rec) -> (r: i32) =
    if x then
        r = 1
    else
        r = 2
    end if
end run
""",
}


TWO = "two: (a: i32, b: i32) -> (r: i32) = r = a + b end two\n"
GEN = "gen: (t: type, a: t, b: t) -> (r: t) = r = a end gen\n"
REFERENCES = """pair: (p: ptr i32) -> (x: ptr i32 from p, y: ptr i32 from p) =
    x = p
    y = p
end pair
"""


def expression(body, parameters="c: bool", result="i32"):
    return f"run: ({parameters}) -> (r: {result}) =\n    " + body.replace("\n", "\n    ") + "\nend run\n"


EXPRESSIONS = {
    "numeric-peer-operator": expression(
        "w := (if c then 1 else z end if) + x\n_ = w\nr = 0",
        "c: bool, x: i64, z: i32",
    ),
    "unary-destination": expression("r = -(if c then 1 else c end if)"),
    "generic-deferred-literal": GEN + expression("r = gen(1, c) + c"),
    "generic-deferred-literal-width": GEN + expression("r = gen(1, x)", "x: u8", "u8"),
    "generic-deferred-literal-range": GEN + expression("r = gen(256, x)", "x: u8", "u8"),
    "generic-control-with-peer": GEN + expression(
        "r = gen(if c then 1 else x end if, y)", "c: bool, x: i32, y: u8", "u8"
    ),
    "generic-control-without-peer": GEN + expression(
        "r = gen(if c then 1 else 2 end if, y)", "c: bool, y: u8", "u8"
    ),
    "numeric-peer-range-and-join": """too_large: (pick: bool, byte: u8) -> none =
    value := if pick then 256 else byte end if
    _ = value
end too_large

different_widths: (pick: bool, small: u8, large: u16) -> none =
    value := if pick then small else large end if
    _ = value
end different_widths
""",
    "arity-nested-left": TWO + expression("r = two(1) + c + 1"),
    "arity-unary-left": TWO + expression("r = -two(1) + (c + 1)"),
    "arity-literal-first": TWO + expression("r = (if c then 2 else two(1) end if) + c"),
    "arity-both-arms": TWO + expression("x := if c then two(1) else two(2) end if\n_ = x\nr = 0"),
    "list-join": (
        "pair: () -> (x: i32, y: i32) = x = 1 y = 2 end pair\n"
        "other: () -> (x: i32, z: i32) = x = 1 z = 2 end other\n"
        + expression("p := if c then pair() else other() end if\n_ = p\nr = 0")
    ),
    "escape-sibling-arm": REFERENCES + expression(
        "local: i32 = 0\np := pair(addr local)\nr = if c then p.bogus else addr local end if",
        result="ptr i32",
    ),
    "escape-separate-control": REFERENCES + expression(
        "local: i32 = 0\np := pair(addr local)\n"
        "if c then r = p.bogus end if\nif not c then r = addr local end if",
        result="ptr i32",
    ),
}


BOX = """box: type = struct x: i32 y: i32 end box
nest: (a: i32) -> (b: box, n: i32) =
    b = box(x: a, y: a)
    n = a
end nest
"""
PAIR = "pair: (a: i32) -> (x: i32, y: i32) = x = a y = a end pair\n"

def body(statements):
    return "f: () -> (r: i32) =\n    " + "\n    ".join(statements) + "\nend f\n"

PATTERNS = {
    "named-result-discard": PAIR + "f: () -> none = x := pair(1) _ = x end f\n",
    "named-result-deduction": PAIR + """
gen: (t: type, a: t, b: t) -> (r: t) = r = a end gen
f: () -> none = _ = gen(pair(1), pair(2)) end f
""",
    "nested-valid": BOX + body(["(b: (x, y), n) := nest(1)", "r = x + y + n"]),
    "nested-unused-bad-field": BOX + body(["(b: (x, q), n) := nest(1)", "r = n"]),
    "nested-scalar": BOX + body(["(n: (x)) := nest(1)", "r = 1"]),
    "named-snapshot": BOX + body(["mut v := nest(1)", "(b: (x, y), n) := v", "v = nest(2)", "r = x + y + n"]),
    "named-immutable": BOX + body(["v := nest(1)", "(b: (x, y), n) := v", "r = x + y + n"]),
    "bound-struct-valid": BOX + body(["v := box(x: 1, y: 2)", "(x, y) := v", "r = x + y"]),
    "bound-struct-deep": BOX + "outer: type = struct b: box end outer\n" + body(["v := outer(b: box(x: 1, y: 2))", "(b: (x, y)) := v", "r = x + y"]),
    "construction-source": BOX + body(["(x, y) := box(x: 1, y: 2)", "r = x + y"]),
    "construction-missing-field": BOX + body(["(x, y) := box(x: 1)", "r = 1"]),
    "construction-unknown-pattern": BOX + body(["(x, q) := box(x: 1, y: 2)", "r = 1"]),
}

VIEWS = """box: type = struct address: ptr i32 end box
make: (a: ptr i32, b: ptr i32) -> (outside: box from a, inside: box from b) =
    outside = box(address: a)
    inside = box(address: b)
end make
f: (x: ptr i32) -> (r: ptr i32 from x) =
    local: i32 = 1
"""
PATTERNS.update({
    "nested-origin-allowed": VIEWS + """
    (outside: (address: good), inside: (address: bad), _) := make(x, addr local)
    _ = bad
    r = good
end f
""",
    "nested-origin-refused": VIEWS + """
    (outside: (address: good), inside: (address: bad), _) := make(x, addr local)
    _ = good
    r = bad
end f
""",
    "nested-duplicate": BOX + body(["(b: (x, x: z), n) := nest(1)", "r = n"]),
    "nested-bad-field-used": BOX + body(["(b: (x, q), n) := nest(1)", "r = n + q"]),
    "relay-block": PAIR + """
relay: (a: i32) -> (x: i32, y: i32) =
    n := a + 1
    pair(n)
end relay
""",
    "relay-names-mismatch": PAIR + """
relay: (a: i32) -> (first: i32, second: i32) = pair(a) end relay
""",
    "relay-expression": PAIR + """
relay: (a: i32) -> (x: i32, y: i32) = pair(a) end relay
""",
})

VARIANTS = """side: type = struct
    tag: variant left: (n: i32) | right end tag
end side
outer: type = struct
    tag: variant both: (a: side, b: side) | empty end tag
end outer
f: (inout v: outer) -> (r: i32) =
    match v.tag
        empty: r = 0
"""
VARIANT_ARMS = """        both((tag: left(n)), b): r = n
        both((tag: right()), b): r = 1
"""
PATTERNS.update({
    "variant-nested": VARIANTS + VARIANT_ARMS + "    end match\nend f\n",
    "variant-nested-overlap": VARIANTS + VARIANT_ARMS + "        both: r = 2\n    end match\nend f\n",
    "variant-nested-gap": VARIANTS + VARIANT_ARMS.splitlines(keepends=True)[0] + "    end match\nend f\n",
    "variant-matrix": VARIANTS + """
        both((tag: left(n)), (tag: left(m))): r = n + m
        both((tag: left(n)), (tag: right())): r = n
        both((tag: right()), (tag: left(m))): r = m
        both((tag: right()), (tag: right())): r = 1
    end match
end f
""",
    "variant-matrix-sibling-overlap": VARIANTS + """
        both((tag: left(n)), b): r = n
        both(a, (tag: left(m))): r = m
        both((tag: right()), (tag: right())): r = 1
    end match
end f
""",
})

PATTERNS.update({
    "destructure-scalar-source": BOX + body(["(x, y) := 7", "r = x"]),
    "destructure-zeroed-source": BOX + body(["(x, y) := zeroed", "r = x"]),
    "destructure-anonymous-construction": BOX + body(["(x, y) := (x: 1, y: 2)", "r = x"]),
    "variant-read-only-subject": (VARIANTS + """
        both((tag: left(inout n)), b): r = n
        both((tag: right()), b): r = 1
    end match
end f
""").replace("inout v", "v"),
})

PATTERNS["named-result-generic-selected-field"] = PAIR + """
gen: (t: type, a: t, b: t) -> (r: t) = r = a end gen
f: () -> (r: i32) =
    (x, y) := pair(1)
    r = gen(x, y)
end f
"""


CONSUME = "consume: (sink value: i32) -> none = end consume\n"
MATRIX = "    mut a: [2][2]i32 = [[1, 2], [3, 4]]\n"
SINK = "    consume(a[0][0])\n"


def matrix(body, parameter=""):
    return CONSUME + f"f: ({parameter}) -> (r: i32) =\n" + MATRIX + SINK + body + "end f\n"


def inout(body, error=""):
    return CONSUME + f"f: (inout a: [2][2]i32) -> none{error} =\n" + SINK + body + "end f\n"


FIELD_PREFIX = """cell: type = struct
    pair: [2]i32
end cell
"""
FIELD_INIT = "    mut a: [2]cell = [(pair: [1, 2]), (pair: [3, 4])]\n"

CELLS = CONSUME + """cell: type = struct
    n: i32
    m: i32
end cell
eat: (sink x: cell) -> none = end eat
read: (x: cell) -> (r: i32) = r = x.n end read
index: () -> (r: usize) = r = 0 end index
"""


def cells(body):
    return CELLS + "f: (s: []mut cell) -> (r: i32) =\n    " + body + "\nend f\n"


def slice_array(read):
    return (CELLS + "f: (s: []mut [2]i32) -> (r: i32) =\n"
            "    consume(s[0][1])\n    r = " + read + "\nend f\n")


def slice_loop(kind, read, call):
    return CELLS + f"""f: (s: []mut {kind}) -> (r: i32) =
    r = 0
    while r < 3 do
        r += {read}
        {call}
    end while
end f
"""


SINKS = {
    "slice-loop": slice_loop("i32", "s[0]", "consume(s[0])"),
    "slice-loop-effect": slice_loop("cell", "s[index()].n", "eat(s[0])"),
    "slice-loop-array": slice_loop("[2]i32", "s[0][1]", "consume(s[0][1])"),
    "slice-loop-sibling": slice_loop("[2]i32", "s[0][0]", "consume(s[0][1])"),
    "slice-loop-restored": slice_loop("i32", "s[0]", "consume(s[0]) s[0] = 1"),
    "slice-loop-earlier": slice_loop("i32", "s[0]", "consume(s[0])").replace(
        "    r = 0", "    consume(s[1])\n    r = 0"),
    "slice-enclosing-record": CONSUME + """holder: type = struct
    s: []mut i32
    n: i32
end holder
use: (h: holder) -> (r: i32) = r = h.n end use
f: (h: holder) -> (r: i32) =
    consume(h.s[0])
    r = h.n + use(h)
end f
""",
    "slice-same": CONSUME + "f: (s: []mut i32) -> (r: i32) = consume(s[0]) r = s[0] end f\n",
    "slice-length": CONSUME + "f: (s: []mut i32) -> (r: usize) = consume(s[0]) r = lenof s end f\n",
    "slice-restored": CONSUME + "f: (s: []mut i32) -> (r: i32) = consume(s[0]) s[0] = 3 r = s[0] end f\n",
    "slice-other": CONSUME + "f: (s: []mut i32) -> (r: i32) = consume(s[0]) r = s[1] end f\n",
    "slice-field": cells("consume(s[0].n) r = s[0].n"),
    "slice-field-twice": cells("consume(s[0].n) consume(s[0].n) r = 0"),
    "slice-field-parent": cells("consume(s[0].n) r = read(s[0])"),
    "slice-field-computed": cells("consume(s[0].n) r = read(s[index()])"),
    "slice-cell": cells("eat(s[0]) r = s[0].n"),
    "slice-cell-effect": cells("eat(s[0]) r = s[index()].n"),
    "slice-array": slice_array("s[0][1]"),
    "slice-array-other": slice_array("s[0][0]"),
    "slice-array-effect": slice_array("s[index()][1]"),
    "slice-array-effect-other": slice_array("s[index()][0]"),
    "slice-descriptor-dead": (
        "eat: (sink s: []mut i32) -> none = end eat\n"
        "f: (s: []mut i32) -> (r: i32) = eat(s) r = s[0] end f\n"
    ),
    "descriptor-field": (
        CELLS + "take: (sink x: []mut cell) -> none = end take\n"
        "f: (s: []mut cell) -> (r: i32) = take(s) r = s[0].n end f\n"
    ),
    "descriptor-field-effect": (
        CELLS + "take: (sink x: []mut cell) -> none = end take\n"
        "f: (s: []mut cell) -> (r: i32) = take(s) r = s[index()].n end f\n"
    ),
    "descriptor-array": (
        CELLS + "take: (sink x: []mut [2]i32) -> none = end take\n"
        "f: (s: []mut [2]i32) -> (r: i32) = take(s) r = s[0][1] end f\n"
    ),
    "descriptor-array-effect": (
        CELLS + "take: (sink x: []mut [2]i32) -> none = end take\n"
        "f: (s: []mut [2]i32) -> (r: i32) = take(s) r = s[index()][1] end f\n"
    ),
    "immutable-local": CONSUME + "f: () -> (r: i32) = x: i32 = 1 consume(x) x = 2 r = x end f\n",
    "immutable-field": CELLS + "f: (x: cell) -> (r: i32) = consume(x.n) x.n = 2 r = x.n end f\n",
    "immutable-row": matrix("    a[0] = [9, 8]\n    r = a[0][0]\n").replace("mut a:", "a:"),
    "immutable-slice": CONSUME + "f: (s: []i32) -> (r: i32) = consume(s[0]) s[0] = 3 r = s[0] end f\n",
    "immutable-descriptor": (
        CONSUME + "f: (s: []mut i32, t: []mut i32) -> (r: i32) =\n"
        "    consume(s[0]) s = t r = s[0]\nend f\n"
    ),
    "element-dead": matrix("    r = a[0][0]\n"),
    "row-dead": matrix("    row: [2]i32 = a[0]\n    r = row[0]\n"),
    "whole-dead": matrix("    copy: [2][2]i32 = a\n    r = copy[0][0]\n"),
    "sibling-write-stays-dead": matrix("    a[0][1] = 9\n    r = a[0][0]\n"),
    "sibling-in-same-row": matrix("    r = a[0][1]\n"),
    "sibling-row": matrix("    row: [2]i32 = a[1]\n    r = row[0]\n"),
    "restore-element": matrix("    a[0][0] = 9\n    row: [2]i32 = a[0]\n    r = row[0]\n"),
    "restore-row": matrix("    a[0] = [9, 8]\n    r = a[0][0]\n"),
    "restore-whole": matrix("    a = [[9, 8], [7, 6]]\n    r = a[0][0]\n"),
    "restore-row-leaves-other-row-dead": matrix(
        "    consume(a[1][0])\n    a[0] = [9, 8]\n    r = a[1][0]\n"
    ),
    "branch-may-consume": (
        CONSUME + "f: (take: bool) -> (r: i32) =\n" + MATRIX +
        "    if take then\n        consume(a[0][0])\n    end if\n"
        "    r = a[0][0]\nend f\n"
    ),
    "branch-both-live": matrix(
        "    if restore then\n        a[0][0] = 9\n"
        "    else\n        a[0] = [9, 8]\n    end if\n    r = a[0][0]\n",
        "restore: bool",
    ),
    "child-write-stays-dead": (
        "consume: (sink value: [2]i32) -> none = end consume\n"
        "f: () -> (r: i32) =\n" + MATRIX +
        "    consume(a[0])\n    a[0][0] = 9\n    r = a[0][0]\nend f\n"
    ),
    "computed-inner-read": matrix("    r = a[0][j]\n", "j: usize"),
    "computed-outer-read": matrix("    r = a[i][0]\n", "i: usize"),
    "computed-outer-disjoint": matrix("    r = a[i][1]\n", "i: usize"),
    "computed-inner-disjoint": matrix("    r = a[1][j]\n", "j: usize"),
    "computed-write-stays-dead": matrix("    a[0][j] = 9\n    r = a[0][0]\n", "j: usize"),
    "effectful-outer-disjoint": (
        "index: () -> (i: usize) = i = 0 end index\n" + matrix("    r = a[index()][1]\n")
    ),
    "field-between-indices": (
        FIELD_PREFIX + CONSUME + "f: () -> (r: i32) =\n" + FIELD_INIT +
        "    consume(a[0].pair[0])\n    r = a[0].pair[0]\nend f\n"
    ),
    "field-between-restore": (
        FIELD_PREFIX + CONSUME + "f: () -> (r: i32) =\n" + FIELD_INIT +
        "    consume(a[0].pair[0])\n    a[0].pair = [9, 8]\n    r = a[0].pair[0]\nend f\n"
    ),
    "field-after-indices-disjoint": (
        "cell: type = struct\n    left: i32\n    right: i32\nend cell\n" +
        CONSUME + "f: () -> (r: i32) =\n"
        "    mut a: [1][1]cell = [[(left: 1, right: 2)]]\n"
        "    consume(a[0][0].left)\n    r = a[0][0].right\nend f\n"
    ),
    "third-index-dead": (
        CONSUME + "f: () -> (r: i32) =\n"
        "    mut a: [1][1][2]i32 = [[[1, 2]]]\n"
        "    consume(a[0][0][0])\n    r = a[0][0][0]\nend f\n"
    ),
    "third-index-sibling": (
        CONSUME + "f: () -> (r: i32) =\n"
        "    mut a: [1][1][2]i32 = [[[1, 2]]]\n"
        "    consume(a[0][0][0])\n    r = a[0][0][1]\nend f\n"
    ),
    "inout-fallthrough-dead": inout(""),
    "inout-return-dead": inout("    return\n"),
    "inout-failure-dead": "failed: atom\n" + inout("    fail failed\n", " ! failed"),
    "inout-restored-element": inout("    a[0][0] = 9\n"),
    "inout-restored-row": inout("    a[0] = [9, 8]\n    return\n"),
    "inout-restored-whole": inout("    a = [[9, 8], [7, 6]]\n"),
    "inout-sibling-write-stays-dead": inout("    a[0][1] = 9\n"),
    "inout-entry-overlaps-row": (
        "mixed: (sink item: i32, inout row: [2]i32) -> none = end mixed\n"
        "f: () -> none =\n" + MATRIX + "    mixed(a[0][0], a[0])\nend f\n"
    ),
    "inout-entry-disjoint": (
        "mixed: (inout item: i32, sink other: i32) -> none = end mixed\n"
        "f: () -> none =\n" + MATRIX + "    mixed(a[0][1], a[0][0])\nend f\n"
    ),
}
REFUSED = {
    "descriptor-field", "descriptor-field-effect", "descriptor-array", "descriptor-array-effect",
    "element-dead", "row-dead", "whole-dead", "sibling-write-stays-dead",
    "restore-row-leaves-other-row-dead", "branch-may-consume",
    "child-write-stays-dead", "computed-inner-read", "computed-outer-read",
    "computed-write-stays-dead", "field-between-indices", "third-index-dead",
    "inout-fallthrough-dead", "inout-return-dead", "inout-failure-dead",
    "inout-sibling-write-stays-dead", "inout-entry-overlaps-row",
}


SINK_CODES = {name: [302] for name in REFUSED}
for name in ("slice-same", "slice-cell", "slice-cell-effect", "slice-array", "slice-array-effect"):
    SINK_CODES[name] = [337, 302]
for name in ("slice-length", "slice-restored", "slice-other", "slice-enclosing-record",
             "slice-field", "slice-field-parent", "slice-field-computed",
             "slice-array-other", "slice-array-effect-other"):
    SINK_CODES[name] = [337]
for name in ("slice-loop", "slice-loop-effect", "slice-loop-array"):
    SINK_CODES[name] = [302, 302, 337]
SINK_CODES["slice-loop-sibling"] = [302, 337]
SINK_CODES["slice-loop-restored"] = [337]
SINK_CODES["slice-loop-earlier"] = [337, 302, 302, 337]
SINK_CODES["slice-field-twice"] = [337, 337]
SINK_CODES["slice-descriptor-dead"] = [302]
for name in ("immutable-local", "immutable-field", "immutable-row"):
    SINK_CODES[name] = [303, 302]
for name in ("immutable-slice", "immutable-descriptor"):
    SINK_CODES[name] = [337, 303, 302]


def routine(body):
    return "public main: () -> (code: i32) =\n" + ''.join(
        "    " + line + "\n" for line in body.splitlines()) + "end main\n"


CONVERSIONS = {
    "ptr-direct-u128": routine("address: u128 = 1\np: ptr u8 = ptr(address)\ncode = 42"),
    "ptr-direct-i128": routine("address: i128 = 1\np: ptr u8 = ptr(address)\ncode = 42"),
    "ptr-to-u128": routine("cell: u8 = 0\ncode = i32(u128(addr cell))"),
    "ptr-to-f64": routine("cell: u8 = 0\ncode = i32(f64(addr cell))"),
    "ptr-to-bool": routine("cell: u8 = 0\ncode = 0\nif bool(addr cell) then\n    code = 42\nend if"),
    "ptr-from-f32": routine("p: ptr u8 = ptr(1.0)\ncode = 42"),
    "ptr-no-context": routine("p := ptr(1)\ncode = 42"),
    "ptr-known-zero": routine("p: ptr u8 = ptr(1 - 1)\ncode = 42"),
    "ptr-zero-after-narrowing": routine("address: u64 = 4294967296\np: ptr u8 = ptr(address)\ncode = 42"),
    "ptr-known-wide": routine("address: u64 = 4294967297\np: ptr u8 = ptr(address)\ncode = i32(usize(p))"),
    "ptr-complement-literal": routine("p: ptr u8 = ptr(~1)\ncode = i32(usize(p))"),
    "ptr-literal-width": routine("p: ptr u8 = ptr(4294967297)\ncode = i32(usize(p))"),
    "text-same-type-call": routine('text: utf8 = "hi"\nagain: utf8 = utf8(text)\ncode = 42'),
    "text-from-mutable": routine('mut raw: [2]u8 = [65, 66]\nview: []mut u8 = raw[0..<2]\ntext: utf8 = utf8(view)\ncode = 42'),
    "text-to-mutable": routine('text: utf8 = "hi"\nview: []mut u8 = []mut u8(text)\ncode = 42'),
    "text-to-integer": routine('text: utf8 = "hi"\ncode = i32(text)'),
    "text-to-bool": routine('text: utf8 = "hi"\ncode = 0\nif bool(text) then\n    code = 42\nend if'),
    "text-scalar-to-utf8": routine('text: utf8 = utf8(1)\ncode = 42'),
    "text-array-to-utf8": routine('raw: [1]u8 = [65]\ntext: utf8 = utf8(raw)\ncode = 42'),
    "text-cstring-to-u128": routine('text: cstring = "hi"\ncode = i32(u128(text))'),
    "text-explicit-pointer-head": routine('p: ptr u8 = ptr(1)\nq: ptr u8 = ptr u8(p)\ncode = 42'),
    "text-byte-alias-same-type": 'bytes: type = []u8\n' + routine('p: bytes = "hi"\nq: bytes = bytes(p)\ncode = 42'),
    "text-traverse-break": routine('text: cstring = "éあ😊"\ncode = 0\nfor scalar, index in text do\n    code += i32(scalar)\n    break when index == 1\nend for'),
}




DISTINCT = {}


def main(body, declarations=''):
    return declarations + 'public main: () -> (code: i32) =\n' + body + '\nend main\n'


for base in ('u16', 'u128'):
    declarations = f'inner: type = distinct {base}\nouter: type = distinct inner\n'
    wrap = '    mut a: outer = outer(inner(1))\n'
    result = f'    code = i32({base}(inner(a)))'
    DISTINCT[f'nested-{base}-extract'] = main(wrap + result, declarations)
    DISTINCT[f'nested-{base}-update'] = main(wrap + '    a |= outer(inner(2))\n' + result, declarations)
    DISTINCT[f'nested-{base}-equality'] = main(
        wrap + '    code = i32(a == outer(inner(2)))', declarations)
    DISTINCT[f'nested-{base}-skip-inner'] = main(wrap + f'    code = i32({base}(a))', declarations)
    DISTINCT[f'nested-{base}-module-zero'] = main(
        '    code = i32(extracted)',
        declarations + f'stored: outer = zeroed\npart: inner = inner(stored)\nextracted: {base} = {base}(part)\n')

record = 'rec: type = struct\n    y: i32\nend rec\nf: type = distinct rec\n'
for name, setup, source in (
    ('local', '    a: f = f((y: 42))\n', 'a'),
    ('index', '    a: [1]f = [f((y: 42))]\n    mut i: usize = 0\n', 'a[i]'),
    ('field', '    a: holder = (value: f((y: 42)))\n', 'a.value'),
    ('pointer', '    a: f = f((y: 42))\n    p: ptr f = addr a\n', 'p.val'),
):
    DISTINCT[f'nominal-extract-{name}'] = main(
        setup + f'    mut out: rec = (y: 0)\n    out = rec({source})\n    code = out.y',
        record + 'holder: type = struct\n    value: f\nend holder\n')
DISTINCT['nominal-extract-inout'] = main(
    '    mut out: rec = (y: 0)\n    put(out, f((y: 42)))\n    code = out.y',
    record + 'put: (inout out: rec, value: f) -> none =\n    out = rec(value)\nend put\n')
DISTINCT['nominal-constructor-stays-labelled'] = main('    a: rec = rec(y: 42)\n    code = a.y', record)
DISTINCT['distinct-module-address'] = main(
    '    code = i32(g == g)',
    'f: type = distinct ptr u32\nword: u32 = 5\nmut g: f = f(addr word)\n')
DISTINCT['distinct-local-address-permission'] = main(
    '    mut word: u32 = 42\n    g: f = f(addr word)\n    p: ptr u32 = view(g)\n    code = i32(p.val)',
    'view: type = ptr u32\nf: type = distinct view\n')

# Keep both refusals in source order.
DISTINCT['distinct-module-address-review'] = main(
    '    x: ptr u32 = addr word\n    a: f = f(addr word)\n    mut i2: i32 = 1\n    g = f(x)\n    code = 4',
    'f: type = distinct ptr u32\nword: u32 = 5\nholder: type = struct\n    k: i32\n    a: f\nend holder\n'
    'mut g: f = f(addr word)\nmk: (x: ptr u32) -> (r: f) = f(x) end mk\n')

for carrier, value in (('u16', '42'), ('u128', '18446744073709551658'),
                       ('bool', 'true'), ('f64', '2.5')):
    generic = ('tag: type (t: type, fixed label: u32) = distinct t\n'
               f'inner: type = tag({carrier}, 8)\n'
               'outer: type = tag(inner, 8)\n')
    DISTINCT[f'generic-nested-{carrier}-local'] = main(
        f'    a: outer = outer(inner({value}))\n'
        f'    code = if {carrier}(inner(a)) == {value} then 42 else 1 end if',
        generic)
    DISTINCT[f'generic-nested-{carrier}-module'] = main(
        f'    code = if plain == {value} then 42 else 1 end if',
        generic + f'wrapped: outer = outer(inner({value}))\n'
                  f'extracted: inner = inner(wrapped)\nplain: {carrier} = {carrier}(extracted)\n')

DISTINCT['distinct-flag-module-image'] = main(
    '    code = i32(u16(value))',
    'fl: type = distinct u16\nleft: fl = fl(40)\nright: fl = fl(2)\nvalue: fl = left | right\n')
DISTINCT['distinct-explicit-zero-construction'] = main(
    '    value: fl = fl(zeroed)\n    code = i32(u16(value))',
    'fl: type = distinct u16\n')
DISTINCT['distinct-array-no-equality'] = main(
    '    a: fl = fl([42])\n    code = i32(a == a)',
    'fl: type = distinct [1]i32\n')
DISTINCT['distinct-slice-no-equality'] = main(
    '    a: fl = fl([])\n    code = i32(a == a)',
    'fl: type = distinct []i32\n')
DISTINCT['nominal-extract-control'] = main(
    '    a: f = f((y: 42))\n    b: f = f((y: 1))\n'
    '    mut yes: bool = true\n    out: rec = rec(if yes then a else b end if)\n    code = out.y',
    record)
DISTINCT['nominal-extract-result'] = main(
    '    out: rec = rec(make())\n    code = out.y',
    record + 'make: () -> (r: f) = f((y: 42)) end make\n')

DISTINCT['distinct-declaration-use'] = main(
    '    value: meter = meter(42)\n    code = i32(u32(value))',
    'meter: type = distinct u32\n')
DISTINCT['distinct-zeroability-constraint'] = main(
    '    saved: cell(number) = zeroed\n    code = i32(u32(saved.value))',
    'number: type = distinct u32\ncell: type (item: type is zeroable) = struct\n    value: item\nend cell\n')
DISTINCT['distinct-mismatch-returned-base'] = main(
    '    a: f = f(42)\n    code = i32(a == make())',
    'f: type = distinct u32\nmake: () -> (r: u32) = 42 end make\n')
DISTINCT['distinct-equality-storage-left'] = main(
    '    a: [1]f = [f(42)]\n    b: u32 = 42\n    code = i32(a[0] == b)',
    'f: type = distinct u32\n')
DISTINCT['distinct-flags-nested-image'] = main(
    '    code = i32(u16(fl(value)))',
    'fl: type = distinct u16\nouter: type = distinct fl\nleft: fl = fl(40)\nright: fl = fl(2)\n'
    'value: outer = outer(left | right)\n')
DISTINCT['distinct-module-extract-zero-field'] = main(
    '    code = i32(value)',
    'f: type = distinct u32\nholder: type = struct\n    item: f\nend holder\n'
    'source: holder = zeroed\nvalue: u32 = u32(source.item)\n')
DISTINCT['distinct-aggregate-image-cycle'] = main(
    '    code = 42',
    record + 'left: f = f(rec(right))\nright: f = f(rec(left))\n')

for carrier in ('[]u8', 'ptr u32', 'ptr mut u32'):
    label = carrier.replace('[]', 'slice-').replace(' ', '-')
    DISTINCT[f'distinct-zero-field-{label}'] = main(
        '    record: holder = zeroed\n    code = 42',
        f'hidden: type = distinct {carrier}\nholder: type = struct\n    item: hidden\nend holder\n')

DISTINCT['distinct-zero-field-pointer-union'] = main(
    '    record: holder = zeroed\n    code = 42',
    'missing: atom\nnullable: type = missing | ptr u32\n'
    'hidden: type = distinct nullable\nholder: type = struct\n    item: hidden\nend holder\n')
DISTINCT['distinct-module-needs-initializer'] = main(
    '    code = 42',
    'hidden: type = distinct []u8\nstored: hidden\n')
DISTINCT['distinct-generic-field-zeroed'] = main(
    '    mut box: holder(tag) = (value: tag(1))\n    box.value = zeroed\n    code = 42',
    'tag: type = distinct u32\nholder: type (t: type is zeroable) = struct\n    value: t\nend holder\n')

DISTINCT['distinct-raw-literal-comparison'] = main(
    '    a: f = f(42)\n    code = i32(a == 42)',
    'f: type = distinct u32\n')
DISTINCT['distinct-raw-literal-comparison-left'] = main(
    '    a: f = f(42)\n    code = i32(42 == a)',
    'f: type = distinct u32\n')
DISTINCT['distinct-unconstrained-zeroed-formal'] = main(
    '    value: f = blank(f(42))\n    code = i32(u32(value))',
    'f: type = distinct u32\nblank: (t: type, value: t) -> (r: t) =\n    r = zeroed\nend blank\n')

for label, abi in (('landin', ''), ('c', 'extern(c) ')):
    DISTINCT[f'generic-distinct-callback-{label}'] = main(
        '    wrapped: hidden(cb) = hidden(cb)(add)\n'
        '    restored: cb = cb(wrapped)\n    code = restored(41)',
        f'cb: type = {abi}(arg: i32) -> (result: i32)\n'
        f'{abi}add: (arg: i32) -> (result: i32) = arg + 1 end add\n'
        'hidden: type (t: type) = distinct t\n')

DISTINCT['generic-distinct-written-callback'] = main(
    '    wrapped: hidden(i32) = hidden(i32)(add)\n'
    '    restored: (arg: i32) -> (result: i32) = '
    '(arg: i32) -> (result: i32)(wrapped)\n    code = restored(41)',
    'hidden: type (t: type) = distinct (arg: t) -> (result: t)\n'
    'add: (arg: i32) -> (result: i32) = arg + 1 end add\n')

DISTINCT['generic-distinct-invalid-callback-alias'] = main(
    '    wrapped: hidden(i32) = hidden(i32)(add)\n'
    '    restored: cb(i32) = cb(i32)(wrapped)\n    code = restored(41)',
    'cb: type (t: type) = (arg: t) -> (result: t)\n'
    'add: (arg: i32) -> (result: i32) = arg + 1 end add\n'
    'hidden: type (t: type) = distinct cb(t)\n')


def rematch(field):
    return f"""anchor: i32 = 0
holder: type = struct p: ptr i32 q: ptr i32 end holder
box: type = struct tag: variant some: (item: holder) | absent end tag end box

escape: () -> (result: ptr i32) =
    local: i32 = 7
    mut value: box = (tag: some(item: holder(p: addr anchor, q: addr anchor)))
    result = addr anchor
    match value.tag
        absent: begin end
        some((p: inout second)): second = addr local
    end match
    match value.tag
        absent: begin end
        some(({field}: last)): result = last
    end match
end escape
"""
