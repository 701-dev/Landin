"""Small rooted programs for expression, binding and routine comparisons."""
from type_cases import aggregate_cases, count_cases


def cases(host):
    for name, kind, low, high in (
        ("byte", "u8", 0, 255), ("signed", "i8", -128, 127),
        ("default", "i32", -(2**31), 2**31 - 1),
        ("word", "usize", 0, 2**32 - 1), ("long", "u64", 0, 2**64 - 1),
        ("wide", "u128", 0, 2**128 - 1), ("signed-wide", "i128", -(2**127), 2**127 - 1),
    ):
        for edge, n in (("low", low), ("high", high), ("below", low - 1), ("above", high + 1)):
            yield f"{name}-{edge}", host(f"a: {kind} = {n}\n")
            yield f"{name}-call-{edge}", host(
                f"take: (n: {kind}) -> none = end take\nf: () -> none = take({n}) end f\n")

    for name, expr in (
        ("infer", "1 + 2 * 3"), ("minimum", "-2147483648"), ("below", "-2147483649"),
        ("too-big", "2147483648"), ("hex", "0xff"), ("binary", "0b1010"),
        ("left", "u8(1) + 2"), ("right", "1 + u8(2)"), ("nested", "(2 * 3) + i64(1)"),
        ("mix", "u8(1) + u16(1)"), ("compare", "u8(1) == u16(1)"),
        ("inverse", "not (1 < 3)"), ("both", "true and false or true"),
        ("wrong-not", "not 1"), ("wrong-and", "true and 1"),
        ("wrong-sum", "true + 1"), ("wrong-sum-right", "u8(1) + true"),
        ("cross", "1.0 + 1"), ("wrap", "u8(255) +% 1"), ("shift", "1 << 2"),
        ("complement", "~1"), ("fold", "u8(255) + 1"), ("zero", "1 / 0"),
        ("narrow", "u8(255 + 1)"), ("intermediate", "u8(u16(256))"),
        ("negative", "u8(-1)"), ("wrong-arity", "u8()"), ("too-many", "u8(1,2)"),
        ("bit", "bool(1)"), ("bad-bit", "bool(2)"), ("bool", "bool(true)"),
        ("from-bool", "u8(true)"), ("size", "sizeof i32"), ("align", "alignof usize"),
        ("decimal", "1.5 + 2.5"), ("float", "f64(1.0 + 2.0)"),
        ("single-over", "1.0e39"), ("double-max", "f64(1.0e308)"),
        ("double-over", "f64(1.0e309)"), ("binary-max", "0x1.fffffep127"),
        ("binary-over", "0x1.0p128"), ("tie-zero", "bool(0x1.0p-150)"),
        ("tie-even", "bool(1.00000001)"), ("fraction", "bool(2.5)"),
        ("truncate", "i8(-128.99)"), ("lost-bit", "u32(16777217.0)"),
        ("round-up", "u8(255.9999999)"), ("range", "u32(4294967296.0)"),
        ("float-sum", "bool(1.1 + 1.2)"), ("float-difference", "bool(1.5 - 0.5)"),
        ("float-product", "u8(1.0e30 * 1.0e30)"), ("float-infinite", "u8(1.0 / 0.0)"),
        ("subnormal-division", "bool(1.0e-40 / 1.0e-40)"),
        ("float-tiny", "bool(1.0 + 1.0e-39)"), ("float-call", "bool(f64(1.00000001))"),
        ("float-quotient", "u8(f64(256.0) / 2.0)"), ("float-cast", "u8(f64(257.0))"),
        ("wide-from-float", "u128(1.0)"), ("float-from-wide", "f64(i128(1))"),
        ("float-shift", "1 << f64(1.0)"), ("float-neg", "1.0 + -1"),
        ("bool-neg", "true == -1"), ("negative-shift", "u8(1) << -1"),
        ("array", "[1,2]"), ("first", "[u8(1),2]"), ("second", "[1,u8(2)]"),
        ("repeat", "[3 of 1]"), ("empty", "[]"), ("zeroed", "zeroed"),
        ("anonymous", "(x: 2)"), ("control", "if true then 1 else 2 end if"),
    ):
        yield "value-" + name, host(f"x := {expr}\n")

    for name, source in (
        ("forward", "a := b + 1\nb := u16(2)"),
        ("cycle", "a := b\nb := a"), ("cycle-self", "a := a + 1"),
        ("declared-cycle", "a: i32 = b\nb: i32 = a"),
        ("mixed-cycle", "a: i32 = b\nb := a"), ("short", "a: bool = false and a"),
        ("cycle-errors", "a: u8 = u8(u16(300 + 70000) +% a)"),
        ("refused-call", "a := f()\nf: () -> (r: i32) = r = 2 end f"),
        ("array-size", "a := [1,2]\nb := lenof a"), ("repeat", "a: [3]u8 = [3 of 1]"),
        ("zero-count", "x := [0 of 1]"), ("empty-repeat", "x: [0]i32 = [0 of 1]"),
        ("wrong-count", "x: [1]i32 = [2 of 1]"), ("omitted-count", "x: [3]i32 = [of 1]"),
        ("no-count", "x := [of 1]"), ("prefix", "x: [3]u8 = [1, of 2]"),
        ("prefix-full", "x: [1]u8 = [1, of 2]"), ("prefix-unknown", "x := [1, of 2]"),
        ("empty-fixed", "x: [0]u8 = []"), ("empty-slice", "x: []u8 = []"),
        ("wrong-array", "x: i32 = [1,2]"), ("zero-ptr", "x: ptr i32 = zeroed"),
        ("zero-slice", "x: []u8 = zeroed"), ("uninit", "x: u8 = uninit"),
        ("float-complement", "x := ~1.0"), ("float-rem", "x := 1.0 % 1.0"),
        ("float-wrap", "x := f32(1.0) +% 1.0"),
        ("array-context", "a: [2]i32 = [1,2]"), ("length", "a: [3]i32 = [1,2]"),
        ("pointer", "a: ptr [4294967296]u8"), ("missing", "a: i32"),
        ("mismatched", "a: u16 = u8(255) + 1"), ("different", "a: u8 = u8(1) + u16(2)"),
        ("negated", "a: i8 = -i16(1)"), ("conversion", "a: u8 = u16(65535 + 1)"),
        ("boolean", "a: bool = u8(1)"), ("bad-bound", "n: usize = 1 + true\nt: type = [n]u8"),
        ("bool-cycle", "a: bool = bool(not a)\nb: bool = not b"),
        ("float-operands", "a: usize = 1 / 0\nb: f32 = 2 / 0"),
        ("bool-operands", "a: bool = 1 / 0"), ("number", "a: bool = 1"),
        ("truth", "a: u8 = true"), ("width", "x: usize = 4294967296"),
        ("distinct", "d: type = distinct i32\nx := d(1)\ny := i32(x)"),
        ("distinct-type", "d: type = distinct u8\ne: type = distinct u8\na: d = e(3)"),
        ("distinct-operand", "d: type = distinct u8\na: d = d(255) + d(1)"),
        ("distinct-mix", "d: type = distinct u8\na: d = d(1) + 300"),
        ("distinct-convert", "d: type = distinct u8\na: u16 = u16(d(3))"),
        ("distinct-plain", "d: type = distinct u8\na: d = u8(3)"),
        ("distinct-base", "d: type = distinct u8\ne: type = distinct d\na: e = e(300)"),
        ("distinct-nested", "d: type = distinct u8\ne: type = distinct d\na: e = e(d(3))\nb: u8 = u8(a)"),
        ("named", "a := s(x: 1)"), ("context", "a: s = (x: 1)"),
        ("unknown", "a := s(y: 1)"), ("duplicate", "a := s(x: 1,x: 2)"),
        ("wrong-field", "a := s(x: true)"), ("position", "a := s(1)"),
        ("missing-field", "a := s(x: 1)"), ("member", "f: (x: s) -> (r: u8) = r = x.x end f"),
    ):
        if name in ("named", "context", "unknown", "duplicate", "wrong-field", "position",
                    "missing-field", "member"):
            fields = "x: u8 y: u8" if name == "missing-field" else "x: u8"
            source = f"s: type = struct {fields} end s\n" + source
        yield "module-" + name, host(source + "\n")

    for name, image in (("copy", "k"), ("sum", "k + 1"), ("right", "1 + k"),
                        ("small", "k - k"), ("divide", "k / 2")):
        yield "inferred-bound-" + name, host(f"""k: u128 = 18446744073709551619
m := {image}
q: type = struct
    f: [m]u8
    g: u8
end q
n: usize = offsetof q.g
""")

    for name, expr in (("wide", "k + 1"), ("small", "k - k + 1"),
                       ("right", "(18446744073709551615 + 1) - k")):
        yield "forward-count-" + name, host(f"""q: type = struct
    f: [j]u8
    g: u8
end q
j := {expr}
k: u128 = 18446744073709551616
n: usize = offsetof q.g
""")
    for name, source in count_cases():
        yield name, host(source)
    for name, value in (("length", "lenof x"), ("index", "x[0]"),
                        ("sum", "lenof x + 1"), ("chain", "y\ny := lenof x")):
        binding = "j := " + value
        array = "x: [j]u8 = zeroed"
        yield "count-cycle-" + name, host(f"{binding}\n{array}\n")
        yield "count-back-" + name, host(f"{array}\n{binding}\n")

    for name, expr in (("named", "k"), ("quotient", "k / 2")):
        yield "narrow-bound-" + name, host(
            f"k: u128 = 18446744073709551616\nj: u64 = {expr}\nq: type = [j]u8\n")
    yield "measured-count", host("j := sizeof i32\nq: type = [j]u8\n")
    yield "invalid-count-type", host("k: u128 = 4\nj := sizeof k\nq: type = [j]u8\n")
    yield "failed-count-size", host("j := sizeof [1 / 0]u8\nx: [j]u8 = zeroed\n")
    yield "negative-wide-count", host("k: u128 = 18446744073709551616\nj := 2 - k\nq: type = [j]u8\n")
    yield "both-count-operands", host("k: u128 = 18446744073709551616\nj := k + 1\nq: type = [j - k]u8\n")
    yield "literal-count", host("j := 4\nq: type = [j]u8\n")

    for name, body in (
        ("shadow", "x := 1 y := x + 2"), ("mut", "mut x := 1 x = 2 inc x dec x"),
        ("immutable", "x := 1 x = 2"), ("immutable-inc", "x := 1 inc x"),
        ("bad-inc", "mut x := true inc x"), ("wrong", "mut x: u8 = 0 x = true"),
        ("overflow", "x := u8(255) + 1"), ("computed", "x := u8(255+1)"),
        ("literal", "x := u8(256)"), ("zero", "x := 1 / 0"),
        ("index", "x := [1,2] y := x[1]"), ("bounds", "x := [1,2] y := x[2]"),
        ("index-kind", "x := [1,2] y := x[i32(1)]"), ("write", "mut x := [1,2] x[1] = 4"),
        ("unwritten-pointer", "mut x: ptr i32"), ("compound", "mut x := true x += false"),
        ("float-inc", "mut x := 1.0 inc x"), ("bad-index", "x := 1 y := x[1]"),
        ("bad-len", "x := 1 y := lenof x"),
        ("condition", "if 1 then return end if"), ("while-condition", "while 2 do return end while"),
        ("if-value", "x := if true then 1 else 2 end if"),
        ("two-errors", "x := if 1 then 1 else true end if"),
        ("while", "mut x: u8 = 0 while x < 3 do inc x end while"),
        ("loop", "mut x := 1 loop do inc x break when x > 2 end loop"),
        ("for", "mut x := 1 for i in 1..<4 do x += i end for"),
        ("for-upper", "for i in 0..<usize(3) do _ = i end for"),
        ("for-kind", "for i in u8(0)..<u16(3) do _ = i end for"),
        ("for-bool", "for i in false..<true do _ = i end for"),
        ("for-write", "for i in 0..<4 do i = 3 end for"),
        ("noncall", "x := 1 y := x(2)"), ("none", "x := f()"), ("recursive", "f()"),
    ):
        yield "local-" + name, host(f"f: () -> none = {body} end f\n")

    for name, source in (
        ("missing", "f: () -> (r: i32) = end f"),
        ("one-arm", "f: (x: bool) -> (r: i32) = if x then r = 1 end if end f"),
        ("both", "f: (x: bool) -> (r: i32) = if x then r = 1 else r = 2 end if end f"),
        ("early", "f: (x: bool) -> (r: i32) = return when x r = 3 end f"),
        ("recursive", "f: (x: i32) -> (r: i32) = r = if x == 0 then 1 else f(x-1) end if end f"),
        ("parameter", "f: (x: u8) -> (r: i32) = x = 1 end f"),
        ("inout", "f: (inout x: u8) -> none = x = 1 end f"),
        ("discard", "f: (x: u8) -> (r: u8) = r = x end f\ng: () -> none = _ = f(3) end g"),
        ("unused", "f: () -> (r: i32) = f() r = 2 end f"),
        ("arity", "f: (x: i32) -> none = f() end f"),
        ("extra", "f: (x: i32) -> none = f(1,2) end f"),
        ("argument", "f: (x: i32) -> none = f(true) end f"),
        ("label", "f: (x: i32) -> none = f(y: 1) end f"),
        ("reorder", "f: (x: u8,y:i32) -> none = f(y:1,x:2) end f"),
        ("twice", "f: (x: i32,y:i32) -> none = f(x:1,x:2) end f"),
    ):
        yield "routine-" + name, host(source + "\n")

    lib = ("public good: () -> (r: i32) = r = 1 end good\n"
           "public bad: () -> (r: i32) = r = true end bad\n"
           "public next: () -> (r: i32) = r = bad() end next\n")
    for name, call, public, extra in (
        ("unused", "2", "public ", ""), ("reached", "lib.good()", "public ", ""),
        ("error", "lib.bad()", "public ", ""), ("transitive", "lib.next()", "public ", ""),
        ("unrooted", "2", "", ""), ("signature", "2", "public ", "broken: (p: [1/0]u8) -> none = end broken\n"),
    ):
        yield "import-" + name, host(
            f"import lib\n{public}main: () -> (r: i32) = r = {call} end main\n",
            {"root/lib/util.ldn": lib + extra})
    for name, binding in (("typed", "x: i32 = true"), ("inferred", "x := 1"),
                          ("invalid", "x := true + 1"), ("bound", "x: [1/0]i32"),
                          ("chain", "x := 1 y := x + 2")):
        yield "unreached-local-" + name, host(
            "import lib\npublic main: () -> (r: i32) = r = 2 end main\n",
            {"root/lib/util.ldn": f"public unused: () -> none = {binding} end unused\n"})

    for name, binding, helper in (
        ("divide", "x := 1 / 0", ""),
        ("remainder", "x := 1 % 0", ""),
        ("typed-divide", "x: i32 = 1 / 0", ""),
        ("conversion", "x := u8(300)", ""),
        ("conversion-chain", "x := u8(3) y := x + true", ""),
        ("bad-conversion-chain", "x := u8(300) y := x + true", ""),
        ("call-argument", "x := g(true)", "g: (a: i32) -> (r: i32) = r = a end g"),
        ("call-chain", "x := g(true) y := x + true", "g: (a: i32) -> (r: i32) = r = a end g"),
        ("call-result", "x := g(1)", "g: (a: i32) -> (r: i32) = r = true end g"),
        ("generic-call", "x := identity(3)",
         "identity: (t: type, x: t) -> (r: t) = r = x end identity"),
        ("generic-body", "x := identity(3)",
         "identity: (t: type, x: t) -> (r: t) = r = true end identity"),
        ("generic-deduction", "x := f()", "f: (t: type) -> (r: t) = r = zeroed end f"),
        ("traversal", "for i in usize(0)..<3 do y := i + true end for", ""),
        ("traversal-result", "for i in usize(0)..<3 do y := i + 1 end for", ""),
        ("recovery", "x := get() else 3",
         "bad: atom\nget: () -> (r: i32) ! bad = fail bad end get"),
    ):
        yield "unreached-local-" + name, host(
            "import lib\npublic main: () -> (r: i32) = r = 2 end main\n",
            {"root/lib/util.ldn": f"{helper}\npublic unused: () -> none = {binding} end unused\n"})
    for name, binding in (("divide", "x := 1 / 0"), ("remainder", "x := 1 % 0"),
                          ("typed-divide", "x: i32 = 1 / 0")):
        yield "reached-local-" + name, host(
            "import lib\npublic main: () -> (r: i32) = lib.use() r = 2 end main\n",
            {"root/lib/util.ldn": f"public use: () -> none = {binding} end use\n"})

    for name, binding, helper in (
        ("none", "x := g()", "g: () -> none = return end g"),
        ("none-chain", "x := g() y := x", "g: () -> none = return end g"),
        ("array-none", "x := [g()]", "g: () -> none = return end g"),
        ("array-none-chain", "x := g() y := [x]", "g: () -> none = return end g"),
        ("none-argument", "x := g(1)", "g: (a: i32) -> none = return end g"),
        ("none-generic", "x := g(3)", "g: (t: type, v: t) -> none = return end g"),
    ):
        for reach, call in (("unreached", ""), ("reached", "lib.use() ")):
            yield f"{reach}-local-{name}", host(
                f"import lib\npublic main: () -> (r: i32) = {call}r = 2 end main\n",
                {"root/lib/util.ldn": f"{helper}\npublic use: () -> none = {binding} end use\n"})

    for reach, call in (("unreached", ""), ("reached", "lib.use(true) ")):
        yield f"{reach}-local-none-arms", host(
            f"import lib\npublic main: () -> (r: i32) = {call}r = 2 end main\n",
            {"root/lib/util.ldn": """g: () -> none = return end g
public use: (c: bool) -> none = x := g() y := if c then x else x end if end use
"""})

    yield "reached-local-recovery", host(
        "import lib\npublic main: () -> (r: i32) = r = lib.use() end main\n",
        {"root/lib/util.ldn": """bad: atom
get: () -> (n: i32) ! bad = fail bad end get
public use: () -> (r: i32) =
    x := get() else 3
    r = x
end use
"""})

    # An unused routine can be skipped. An unused module value cannot.
    main = "public main: () -> (r: i32) = r = 2 end main\n"
    for name, binding in (
        ("valid", "j: u8 = 2"), ("wrong", "j: u8 = true"),
        ("large", "j: u8 = 300"), ("inferred", "j := 1 / 0"),
        ("computed", "j := 1 / (2 - 2)"), ("mutable", "mut j: u8 = true"),
        ("public", "public j: u8 = true"), ("pointer", "j: ptr u8"),
        ("bound", "j := 1 / 0\nx: [j]u8 = zeroed"),
        ("shift", "j := 1 << -1\nx: [j]u8 = zeroed"),
    ):
        yield "unused-value-" + name, host(main + binding + "\n")
        yield "unused-import-" + name, host(
            "import lib\n" + main, {"root/lib/util.ldn": binding + "\n"})

    for name, source in aggregate_cases():
        yield name, host(source)
    for name, expr in (
        ("add", "x + 1"), ("subtract", "x - 1"), ("pair", "x + x"),
        ("left", "1 + x"), ("product", "x * 2"), ("divide", "x / 2"),
        ("remainder", "x % 2"), ("wrap", "x +% 2"), ("negative", "-x"),
        ("nested", "(x + 1) + 1"), ("typed", "u8(1) + x"),
        ("width", "x + i32(1)"), ("length", "x + y"), ("element", "x + z"),
        ("overflow", "x + 300"), ("zero", "x / 0"), ("shift", "x << 1"),
        ("bit", "x & 1"), ("bool", "x + true"), ("equal", "x == x"),
        ("unequal", "x <> x"), ("order", "x < x"), ("scalar", "1 == x"),
        ("convert", "u8(x)"), ("convert-bool", "bool(x)"), ("convert-add", "u8(x + 1)"),
        ("zeroed", "x + zeroed"), ("zeroed-left", "zeroed * x"),
        ("zeroed-equal", "x == zeroed"), ("float-mismatch", "x + 1.5"),
        ("offset-value", "offsetof v.n"), ("offset-invalid", "offsetof x.a"),
        ("record", "v == v"), ("stored", "x + 1 mut k: [2]u8 = j"),
    ):
        yield "vector-" + name, host(
            "s: type = struct n: usize end s\nv: s = zeroed\n"
            "x: [2]u8 = zeroed\ny: [3]u8 = zeroed\nz: [2]i32 = zeroed\n"
            f"f: () -> none = j := {expr} end f\n")
    for name, element, expr in (
        ("scale", "f32", "x * 2.0"), ("minus", "f64", "1.0 - x"),
        ("float-zero", "f32", "x / 0.0"), ("float-wrap", "f64", "x +% x"),
        ("invalid", "bool", "x + x"),
    ):
        yield "vector-" + name, host(f"f: (x: [2]{element}) -> none = j := {expr} end f\n")
    for name, body in (
        ("inner", "j := n * x - x"), ("right", "j := x + n * x"),
        ("chain", "j := n * x * n"), ("unary", "j := -(n * x)"),
        ("written", "j: [2]u8 = n * x - x"),
        ("assign", "mut j: [2]u8 = zeroed j = n * x - x"),
        ("zeroed", "j: [2]u8 = x + zeroed"), ("scalar-zeroed", "j := n + zeroed"),
        ("logical-zeroed", "j := not zeroed"), ("mismatch", "j := u16(1) + x"),
    ):
        yield "product-" + name, host(f"f: (x: [2]u8, n: u8) -> none = {body} end f\n")
    yield "product-result", host("f: (x: [2]f64, n: f64) -> (r: [2]f64) = r = n * x - x end f\n")
    yield "product-float-convert", host("f: (x: [2]f64) -> none = j := f64(x) end f\n")
    for name, path in (("type", "s.n"), ("value", "v.a"), ("routine", "g.n"), ("missing", "s.z")):
        yield "import-offset-" + name, host("import lib\nj := offsetof lib." + path + "\n", {
            "root/lib/util.ldn": "public s: type = struct a: [2]u8 n: usize end s\n"
                                 "public v: s = zeroed\npublic g: () -> none = end g\n"})
    yield "vector-local", host("f: () -> none = mut x: [2]u8 = zeroed j := x + 1 end f\n")
    yield "vector-condition", host("f: (x: [2]u8) -> none = if x == x then end if end f\n")
    yield "import-array-field", host("import lib\n" + main + "k := lib.v.a\n", {
        "root/lib/util.ldn": "public s: type = struct a: [2]u8 end s\npublic v: s = zeroed\n"})
    yield "import-routine-type", host("import lib\n" + main + "y: lib.g = 2\n", {
        "root/lib/util.ldn": "public g: () -> none = end g\n"})
