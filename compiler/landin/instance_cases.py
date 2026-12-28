"""Rooted instance and evidence requests shared by the independent readers."""
from pathlib import Path

FIXTURES = Path("compiler/tests/fixtures")


def cases(host):
    for group in (
        "runtime/generic-explicit-parameterized-actuals",
        "runtime/generic-direct-descriptor-deduction",
        "runtime/generic-structural-deduction",
        "runtime/r490-generic-recovery-alias-chains",
        "negative/generic-wrong-nominal-template",
        "negative/r490-generic-error-key-cycle-nested",
        "negative/r490-generic-error-key-cycle-reordered",
        "negative/r490-generic-recovery-conflict",
        "negative/r490-conformance-input-alias-collision",
        "negative/conformance-duplicate-label",
        "negative/conformance-label-typo",
        "negative/nonzeroable-constraint",
        "negative/nonzeroable-zero-length-constraint",
        "negative/type-name-entry-is-not-a-value",
        "negative/generic-explicit-computed-pattern-mismatch",
        "negative/conformance-label-of-a-parent-concept",
        "negative/compiler-conformance-reserved",
        "negative/generic-deduction-conflict-in-one-argument",
        "runtime/generic-composed-evidence",
        "runtime/generic-fixed-array-deduction",
        "runtime/generic-identity-deduction",
        "runtime/generic-explicit-static",
        "runtime/generic-parameterized-evidence",
        "runtime/r490-generic-alias-rethrow",
        "negative/generic-computed-pattern-undeduced",
        "negative/generic-structural-repeated-conflict",
        "negative/generic-any-nominal-deduction-conflict",
        "negative/parameterized-conformance-collision",
        "negative/parameterized-conformance-entry-signature-mismatch",
        "runtime/generic-same-key-recursion",
        "runtime/r490-generic-inferred-recovery",
        "negative/r490-generic-error-key-cycle",
        "negative/generic-try-infallible-instance",
        "negative/generic-inferred-error-unhandled",
        "negative/r490-recovery-expanding-generic",
        "negative/generic-routine-undeduced-formal",
        "negative/generic-routine-repeated-deduction-conflict",
        "negative/generic-routine-repeated-fixed-deduction-conflict",
        "negative/generic-routine-infinite-expansion",
        "negative/conformance-entry-signature-mismatch",
        "negative/conformance-collision",
        "negative/constraint-not-satisfied",
        "negative/type-name-entry-has-no-conformance",
        "negative/type-name-entry-no-conformance-declares",
        "negative/type-name-entry-two-conformances",
        "negative/composed-conformance-missing-parent",
        "negative/a-missing-conformance-entry-is-one-report",
        "runtime/an-unreached-routine-is-checked-with-its-module-only",
        "runtime/generic-any-construction-evidence",
        "positive/generic-structural-deduction",
        "positive/parameterized-conformance-lookup",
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
