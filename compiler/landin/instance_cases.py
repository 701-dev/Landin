"""Rooted instance and evidence requests shared by the independent readers."""
from pathlib import Path

FIXTURES = Path("compiler/tests/fixtures")


def cases(host):
    for group in (
        "negative/a-missing-conformance-entry-is-one-report",
        "negative/any-entry-not-bound-value",
        "negative/any-entry-not-object-safe",
        "negative/any-provider-erased-again",
        "negative/any-readonly-source-for-mutable-entry",
        "negative/compiler-conformance-reserved",
        "negative/composed-conformance-missing-parent",
        "negative/conformance-collision",
        "negative/conformance-duplicate-label",
        "negative/conformance-entry-signature-mismatch",
        "negative/conformance-label-of-a-parent-concept",
        "negative/conformance-label-typo",
        "negative/constraint-not-satisfied",
        "negative/erased-typed-call-unhandled",
        "negative/field-conformance-entry-a-field-cannot-supply",
        "negative/field-conformance-field-lacks-an-entry",
        "negative/generic-any-nominal-deduction-conflict",
        "negative/generic-atom-outside-set",
        "negative/generic-computed-pattern-undeduced",
        "negative/generic-deduction-conflict-in-one-argument",
        "negative/generic-error-set-not-atoms",
        "negative/generic-explicit-computed-pattern-mismatch",
        "negative/generic-function-type-names-nothing",
        "negative/generic-inferred-error-unhandled",
        "negative/generic-literal-is-checked-against-its-parameter",
        "negative/generic-reference-array-extent",
        "negative/generic-reference-nested-permission",
        "negative/generic-reference-pattern-permission",
        "negative/generic-reference-referent-identity",
        "negative/generic-routine-inferred-module-conflict",
        "negative/generic-routine-infinite-expansion",
        "negative/generic-routine-repeated-deduction-conflict",
        "negative/generic-routine-repeated-fixed-deduction-conflict",
        "negative/generic-routine-undeduced-formal",
        "negative/generic-routine-unused-unconditional-defect",
        "negative/generic-signature-applies-a-parameter",
        "negative/generic-signature-names-nothing",
        "negative/generic-structural-repeated-conflict",
        "negative/generic-try-infallible-instance",
        "negative/generic-wrong-nominal-template",
        "negative/nonzeroable-constraint",
        "negative/nonzeroable-zero-length-constraint",
        "negative/parameterized-conformance-collision",
        "negative/parameterized-conformance-entry-signature-mismatch",
        "negative/r490-conformance-input-alias-collision",
        "negative/r490-generic-error-key-cycle",
        "negative/r490-generic-error-key-cycle-nested",
        "negative/r490-generic-error-key-cycle-reordered",
        "negative/r490-generic-recovery-conflict",
        "negative/r490-recovery-expanding-generic",
        "negative/r491-static-entry-collision",
        "negative/type-name-entry-has-no-conformance",
        "negative/type-name-entry-is-not-a-value",
        "negative/type-name-entry-no-conformance-declares",
        "negative/type-name-entry-two-conformances",
        "positive/generic-structural-deduction",
        "positive/parameterized-conformance-lookup",
        "positive/r491-static-entry-diamond",
        "runtime/an-unreached-routine-is-checked-with-its-module-only",
        "runtime/any-composed-dispatch",
        "runtime/any-converts-to-parents",
        "runtime/any-inferred-entry-staging",
        "runtime/any-parameterized-provider-erased-entry-argument",
        "runtime/any-parameterized-provider-static-entry-argument",
        "runtime/erased-named-recovery",
        "runtime/erased-parameterized-recovery",
        "runtime/generic-any-construction-evidence",
        "runtime/generic-bound-folds-a-module-integer",
        "runtime/generic-composed-evidence",
        "runtime/generic-declared-errors",
        "runtime/generic-direct-descriptor-deduction",
        "runtime/generic-entry-recovery-refails",
        "runtime/generic-erased-aggregate-try",
        "runtime/generic-error-set-formal",
        "runtime/generic-evidence-in-recovery",
        "runtime/generic-explicit-parameterized-actuals",
        "runtime/generic-explicit-static",
        "runtime/generic-fixed-array-deduction",
        "runtime/generic-identity-deduction",
        "runtime/generic-parameterized-evidence",
        "runtime/generic-routine-inferred-errors",
        "runtime/generic-same-key-recursion",
        "runtime/generic-structural-deduction",
        "runtime/generic-try-effective-signature",
        "runtime/r480-generic-provider-entry",
        "runtime/r490-generic-alias-rethrow",
        "runtime/r490-generic-atom-identity",
        "runtime/r490-generic-erased-recovery",
        "runtime/r490-generic-erased-recovery-views",
        "runtime/r490-generic-inferred-recovery",
        "runtime/r490-generic-recovery-alias-chains",
    ):
        directory = FIXTURES / group
        main = next(directory.glob("*.ldn"))
        files = {str(f.relative_to(directory)): f.read_text()
                 for f in (directory / "root").rglob("*.ldn")}
        yield group.replace("/", "-"), host(main.read_text(), files)

    identity = "id: (t: type, x: t) -> (y: t) = y = x end id\n"
    yield "nested", host(identity + """
outer: (t: type, v: t) -> (y: t) = y = id(v) end outer
run: () -> none =
    _ = outer(1)
    _ = outer(true)
    _ = outer(2)
end run
""")
    yield "array", host("""
take: (fixed n: usize, t: type, a: [n]t) -> none = end take
run: (v: [3]i32) -> none = take(v) end run
""")
    concept = """
reader: type = concept (t: type)
    read: (self: t) -> (v: i32)
    other: (self: t) -> (v: i32)
end reader
a: (x: i32) -> (v: i32) = v = x end a
b: (x: i32) -> (v: i32) = v = x + 1 end b
"""
    provider = "i32 is reader (other: b, read: a)\n"
    yield "missing", host(concept + "i32 is reader (other: b)\n")
    yield "duplicate", host(concept + provider + provider)
    yield "direct", host(concept + provider + """
run: () -> (v: i32) = v = i32.other(42) end run
""")
    yield "constrained", host(concept + provider + """
use: (t: type is reader, u: type is reader, x: t, y: u) -> (v: i32) =
    v = t.read(x) + u.other(y)
end use
run: () -> (v: i32) = v = use(1, 2) end run
""")
    erased = """
reader: type = concept (t: type)
    read: (self: ptr t) -> (v: i32)
end reader
a: (self: ptr i32) -> (v: i32) = v = 1 end a
i32 is reader (read: a)
"""
    yield "erased", host(erased + """
run: (x: i32) -> (v: i32) =
    r: any reader = any(addr x)
    v = r.read()
end run
""")
    yield "forward", host(erased + """
use: (t: type is reader, x: ptr t) -> (v: i32) = v = t.read(x) end use
run: (r: any reader) -> (v: i32) = v = use(addr r) end run
""")
    yield "errors", host("""
bad: atom
worse: atom
one: (t: type, x: t) -> none ! ... = fail bad when true try two(x) end one
two: (t: type, x: t) -> none ! ... = fail worse when true try one(x) end two
run: () -> none ! ... = try one(1) end run
""")
    bits = Path("core/bits/bits.ldn").read_text()
    fixture = (FIXTURES / "runtime/type-name-entry-call/main.ldn").read_text()
    main = fixture.split("counter:")[0] + """
public main: () -> (code: i32) =
    code = 1
    return when swap(0x01020304, true) <> 0x04030201
    code = 0
end main
"""
    yield "reverse", host(main, {"root/core/bits/bits.ldn": bits})
    # Selecting the right table alone does not prove that the imported
    # provider's body was checked. Keep every other declaration identical.
    start = bits.index("\n", bits.index("\nreverse_bytes_u32:") + 1)
    stop = bits.index("end reverse_bytes_u32", start)
    broken = bits[:start] + "\n    result = true\n" + bits[stop:]
    yield "reverse-broken", host(main, {"root/core/bits/bits.ldn": broken})
    yield "width", host("""
count: (fixed n: usize, a: [n]u8) -> none = end count
run: (v: [sizeof usize]u8) -> none = count(v) end run
""")
    yield "full-direct", host(fixture, {"root/core/bits/bits.ldn": bits})
    yield "no-witness", host(erased.split("i32 is reader")[0] + """
run: (x: i32) -> (v: i32) =
    r: any reader = any(addr x)
    v = r.read()
end run
""")
    yield "zero", host("""
ok: (t: type is zeroable, x: t) -> none = end ok
run: () -> none = ok(42) end run
""")
    yield "self", host("""
bad: atom
observe: (t: type, x: t) -> none = end observe
self: (stop: bool) -> none ! ... =
    fail bad when stop
    self(true) else (error) observe(error) end
end self
""")
    for name, call in (
        ("duplicate-type", "id(t: i32, t: u8, x: 1)"),
        ("duplicate-value", "id(x: 2, x: 1)"),
        ("unknown", "id(x: 2, z: 1)"),
        ("missing-x", "id(t: i32)"),
        ("mismatch", "id(t: bool, x: 3)"),
        ("extra", "id(1,2)"),
        ("empty", "id()"),
    ):
        yield name, host(identity + "run: () -> none = _ = " + call + " end run\n")
    for name, text in (
        ("closed-context", "f: (t: type, x: u8, a: t) -> none = end f\nrun: () -> none = f(1,true) end run"),
        ("partial-static", "f: (t: type, fixed n: usize, x: t) -> none = end f\nrun: () -> none = f(n: 2,x: true) end run"),
        ("undeclared-error", "f: (t: type, x: t) -> none = fail x end f\nbad: atom\nrun: () -> none = f(bad) end run"),
        ("instance-return", "f: (t: type, x: t) -> (v: t) = v = true end f\nrun: () -> none = _ = f(1) end run"),
        ("empty-table", "reader: type = concept (t: type) read: (self: ptr t) -> (v: i32) end reader\nrun: (x: any reader) -> (v: i32) = v = x.read() end run"),
    ):
        yield name, host(text + "\n")
    yield "cycle-unrelated", host("""
bad: atom
relay: (t: type, x: t) -> none ! ... = fail bad end relay
self: (stop: bool) -> none ! ... =
    fail bad when stop
    self(true) else (error) try relay(1) end
end self
""")
    yield "bad-effect", host("""
bad: atom
other: atom
claim: (t: type, x: t) -> none ! bad = fail other end claim
run: () -> none ! ... = try claim(1) end run
""")
    yield "scalar-value", host(concept + provider + "run: () -> none = f := i32.read end run\n")
    yield "ambiguous", host("""
one: type = concept (t: type, u: type) end one
i32 is one (u: i32)
i32 is one (u: bool)
use: (t: type is one, x: t) -> none = end use
run: () -> none = use(1) end run
""")
    # A family covers its head even when the conflicting application
    # never occurs in a call. Exercise both declaration orders.
    box = """
box: type (t: type) = struct
    value: t
end box
reader: type = concept (t: type)
    read: (self: t) -> (v: i32)
end reader
plain: (x: box(i32)) -> (v: i32) = v = x.value end plain
general: (u: type, x: box(u)) -> (v: i32) = v = 2 end general
"""
    family = "(t: type) box(t) is reader (read: general)\n"
    concrete = "box(i32) is reader (read: plain)\n"
    yield "overlap-unused", host(box + family + concrete)
    yield "overlap-reversed", host(box + concrete + family + """
use: (t: type is reader, x: t) -> (v: i32) = v = t.read(x) end use
run: (x: box(i32)) -> none = _ = use(x) end run
""")
    yield "missing-parent-twice", host("""
ordered: type = concept (t: type)
    less: (left: t, right: t) -> (yes: bool)
end ordered
sortable: type = concept (t: type) is ordered
end sortable
i32 is sortable ()
use: (t: type is sortable, x: t) -> none = end use
run: () -> none =
    use(1)
    use(2)
end run
""")
    yield "erased-arity", host(erased + """
run: (r: any reader) -> (v: i32) = v = r.read(1) end run
""")
    for name, pattern, argument in (
        ("wrong-pointer", "ptr t", "i32"),
        ("wrong-array", "[2]t", "i32"),
        ("wrong-slice", "[]t", "i32"),
        ("slice-from-array", "[]t", "[3]i32"),
    ):
        yield name, host(f"""
use: (t: type, x: {pattern}) -> none = end use
run: (v: {argument}) -> none = use(v) end run
""")
    for name, pattern in (
        ("callback-arity", "(y: t) -> none"),
        ("callback-results", "() -> (y: t)"),
        ("callback-errors", "() -> none ! t"),
    ):
        yield name, host(f"""
use: (t: type, x: {pattern}) -> none = end use
job: () -> none = end job
run: () -> none = use(job) end run
""")
    yield "extra-recovery", host(identity + """
run: () -> none = _ = id(1) else 0 end run
""")
    yield "unconstrained", host(concept + provider + """
use: (t: type, x: t) -> none = _ = t.read(x) end use
run: () -> none = use(1) end run
""")
    for name, faults in (("absent", ""), ("wrong", " ! other"), ("both", " ! bad | other")):
        yield "try-" + name, host(f"""
bad: atom
other: atom
f: (t: type, x: t) -> none ! bad = fail bad end f
run: () -> none{faults} = try f(1) end run
""")
    # Keep a real assigned result. An inferred local can force the
    # selection early, hiding a missing edge in error discovery.
    fallible = """
oops: atom
reader: type = concept (t: type)
    read: (self: ptr t) -> (v: i32) ! oops
end reader
a: (self: ptr i32) -> (v: i32) ! oops =
    fail oops when true
    v = 1
end a
i32 is reader (read: a)
"""
    yield "direct-unhandled", host(fallible + """
run: (x: i32) -> (v: i32) = v = i32.read(addr x) end run
""")
    yield "direct-try", host(fallible + """
run: (x: i32) -> (v: i32) ! ... = v = try i32.read(addr x) end run
""")
    yield "direct-recovery", host(fallible + """
relay: (t: type, x: t) -> none ! ... = fail x end relay
run: (x: i32) -> (v: i32) ! ... =
    v = i32.read(addr x) else (err)
        try relay(err)
        0
    end
end run
""")
    diamond = erased + """
left: type = concept (t: type) is reader
    extra: (self: ptr t) -> (v: i32)
end left
right: type = concept (t: type) is reader
    last: (self: ptr t) -> (v: i32)
end right
both: type = concept (t: type) is left, right
end both
i32 is left (extra: a)
i32 is right (last: a)
i32 is both ()
run: (x: any both) -> (v: i32) = v = x.read() + x.last() end run
"""
    yield "erased-diamond", host(diamond)
    yield "erased-collision", host(diamond.replace("last:", "read:").replace(" + x.last()", ""))
    # A family must quantify its full nominal head in order. A bad
    # binder is diagnosed before overlap with a concrete application.
    pair = """
pair: type (t: type, u: type) = struct
    first: t
    second: u
end pair
marker: type = concept (t: type)
end marker
"""
    for name, target in (
        ("partial-family", "(t: type) pair(t, i32)"),
        ("nested-family", "(t: type, u: type) pair(pair(t, t), u)"),
        ("reordered-family", "(t: type, u: type) pair(u, t)"),
    ):
        yield name, host(pair + target + " is marker ()\npair(i32, i32) is marker ()\n")
    yield "erased-unhandled", host(fallible + """
run: (x: any reader) -> (v: i32) = v = x.read() end run
""")
    yield "constrained-unhandled-twice", host(fallible + """
b: (self: ptr u8) -> (v: i32) ! oops = fail oops end b
u8 is reader (read: b)
use: (t: type is reader, x: ptr t) -> (v: i32) =
    v = t.read(x) else (e)
        t.read(x)
    end
end use
run: (x: i32, y: u8) -> (v: i32) = v = use(addr x) + use(addr y) end run
""")
    yield "constrained-relay", host(fallible + """
relay: (t: type, x: t) -> none ! ... = fail x end relay
use: (t: type is reader, x: ptr t) -> (v: i32) ! ... =
    v = t.read(x) else (e)
        try relay(e)
        0
    end
end use
run: (x: i32) -> (v: i32) ! ... = v = try use(addr x) end run
""")
    yield "slice-writable", host("""
use: (t: type, x: []mut t) -> none = end use
run: () -> none =
    mut a: [3]i32 = [1, 2, 3]
    use(a)
end run
""")
    yield "slice-readonly", host("""
use: (t: type, x: []mut t) -> none = end use
run: (a: [3]i32) -> none = use(a) end run
""")
    # A family does not supply evidence until its own binder
    # requirements are satisfied. Test two actuals in one program.
    conditional = """
box: type (t: type) = struct
    value: t
end box
marker: type = concept (t: type)
end marker
other: type = concept (t: type)
end other
i32 is marker ()
(t: type is marker) box(t) is other ()
use: (t: type is other, x: t) -> none = end use
"""
    yield "conditional-family", host(conditional + """
run: (x: box(i32)) -> none = use(x) end run
""")
    yield "conditional-family-missing", host(conditional + """
run: (x: box(i32), y: box(u8)) -> none = use(x) use(y) end run
""")
    yield "family-and-body-errors", host(pair + """
(t: type) pair(t, i32) is marker ()
i32 is marker ()
i32 is marker ()
run: () -> (v: i32) = v = true end run
""")
    yield "provider-and-call-errors", host(fallible.replace(
        " ! oops =\n    fail oops when true", " =") + """
use: (t: type is reader, x: ptr t) -> (v: i32) = v = t.read(x) end use
run: (x: i32) -> (v: i32) = v = use(addr x) end run
""")
    renamed = """
reader: type = concept (t: type)
    read: (self: ptr t, n: i32) -> (v: i32)
end reader
a: (arg: ptr i32, k: i32) -> (v: i32) = v = k end a
i32 is reader (read: a)
"""
    yield "entry-labels", host(renamed + """
use: (t: type is reader, x: ptr t) -> (v: i32) = v = t.read(x, n: 2) end use
run: (x: i32, y: any reader) -> (v: i32) =
    v = use(addr x) + i32.read(addr x, n: 2) + y.read(n: 2)
end run
""")
    for name, args in (
        ("reordered", "n: 2, self: addr x"),
        ("wrong", "addr x, k: 2"),
        ("duplicate", "addr x, n: 1, n: 2"),
        ("missing", "self: addr x"),
    ):
        yield "entry-label-" + name, host(renamed + f"""
run: (x: i32) -> (v: i32) = v = i32.read({args}) end run
""")
    for name, pattern in (("read", "[]i32"), ("write", "[]mut i32")):
        yield "array-literal-" + name, host(f"""
use: (x: {pattern}) -> none = end use
run: () -> none = use([1, 2, 3]) end run
""")
    # A loan gets its shape from the parameter at the call. A nested
    # element, a local or an open deduction pattern cannot supply it.
    yield "slice-binding", host("""
run: (a: [3]i32) -> none =
    mut x: []i32 = a
    x = [1, 2, 3]
end run
""")
    yield "slice-elements", host("""
use: (x: [][]i32) -> none = end use
run: () -> none = use([[1, 2], [3, 4]]) end run
""")
    for name, pattern, argument in (
        ("bare", "t", "[1, 2, 3]"),
        ("fixed", "[3]t", "[1, 2, 3]"),
        ("repeated", "[]t", "[3 of 1]"),
        ("explicit", "[]t", "t: i32, x: [1, 2, 3]"),
    ):
        yield "literal-" + name, host(f"""
use: (t: type, x: {pattern}) -> none = end use
run: () -> none = use({argument}) end run
""")
    # Both views reach the same spans. Only the first pair has
    # the same mismatch in both views.
    for name, value in (("shared", "true"), ("distinct", "x")):
        yield "body-mismatch-" + name, host(f"""
g: (t: type, x: t) -> (v: i32) = v = {value} end g
run: (x: bool, y: u8) -> (v: i32) = v = g(x) + g(y) end run
""")
    yield "provider-parameter", host(renamed.replace(
        "k: i32) -> (v: i32) = v = k", "k: bool) -> (v: i32) = v = 1"))
    yield "missing-entry-direct", host(renamed.replace(
        "end reader", "    peek: (self: ptr t) -> (v: i32)\nend reader") + """
run: (x: i32) -> (v: i32) = v = i32.peek(addr x) + i32.read(addr x, true) end run
""")
    yield "entry-label-two-unknown", host(renamed + """
run: (x: i32) -> (v: i32) = v = i32.read(arg: addr x, k: 2) end run
""")
    # The code and both spans alone cannot tell whether the diagnostic
    # names different scalars, two pointers or no type at all.
    for name, a, b, statement in (
        ("condition", "i32", "u8", "if x then v = 2 end if"),
        ("add", "bool", "ptr i32", "_ = x + x"),
        ("negate", "bool", "ptr i32", "_ = -x"),
        ("range", "u8", "i8", "y: t = 300"),
        ("empty", "i32", "u8", "y: t = []"),
        ("member", "i32", "u8", "v = x.nope"),
        ("index", "i32", "u8", "v = x[0]"),
    ):
        yield "body-" + name, host(f"""
g: (t: type, x: t) -> (v: i32) =
    v = 1
    {statement}
end g
run: (x: {a}, y: {b}) -> (v: i32) = v = g(x) + g(y) end run
""")
    yield "body-pointer", host("""
h: (t: type, x: t) -> (v: i32) = v = x end h
g: (t: type, x: t) -> (v: i32) = v = h(x) + h(addr x) end g
run: (x: bool, y: u8) -> (v: i32) = v = g(x) + g(y) end run
""")
    yield "body-deduction", host("""
h: (t: type, x: t, y: t) -> none = end h
g: (t: type, x: t) -> none = h(x, true) end g
run: (x: i32, y: u8) -> none = g(x) g(y) end run
""")
    yield "body-fixed-deduction", host("""
h: (fixed n: usize, x: [n]i32, y: [n]i32) -> none = end h
g: (fixed n: usize, x: [n]i32, y: [4]i32) -> none = h(x, y) end g
run: (x: [2]i32, y: [3]i32, z: [4]i32) -> none = g(x, z) g(y, z) end run
""")
