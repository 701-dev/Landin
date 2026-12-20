#!/usr/bin/env python3
"""Prove the radix-2^15 Curve25519 arithmetic with the Z3 executable.

Match the Landin loops exactly and read their constants into the models.
All inputs with 17 digits below the radix are covered, even above p. The
proof composes exact integer identities with bounds on every intermediate
of the wrapping operations. It assumes Landin semantics, valid slices and
either identical or disjoint arrays. The inverse check proves the exponent,
taking primality and Fermat's theorem as given. No code generation is modeled.
"""

import argparse
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from .limb_math import Model, Obligation, check_model
else:
    from limb_math import Model, Obligation, check_model


SOURCE = Path(__file__).resolve().parents[2] / "core/curve25519/field.ldn"
N = 17
B = 1 << 15
M = B**N
P = M - 19
WORD = 1 << 32
COLUMN = 2 * N * B
LIMIT = COLUMN * 20
CARRY = LIMIT // B


# Match the entire arithmetic section, including the read/write order,
# scratch initialization, and fixed inversion schedule. Fail closed
# on changes to the loop structure or operators. Capture decimal operands
# whose values matter to the identities and range checks below.
ARITHMETIC = """
import core/mem
fe_reduce: (inout dst: [17]u32) -> none =
    mut carry: u32 = 0
    for i in usize(0)..<17 do
        total := dst[i] +% carry
        dst[i] = total & 32767
        carry = total >> 15
    end for
    fold := carry *% @fold
    carry = fold +% @test
    for i in usize(0)..<17 do
        carry = (dst[i] +% carry) >> 15
    end for
    carry = fold +% (carry *% @select)
    for i in usize(0)..<17 do
        total := dst[i] +% carry
        dst[i] = total & 32767
        carry = total >> 15
    end for
end fe_reduce
fe_add: (inout dst: [17]u32, a: []u32, b: []u32) -> none =
    for i in usize(0)..<17 do
        dst[i] = a[i] +% b[i]
    end for
    fe_reduce(dst)
end fe_add
fe_sub: (inout dst: [17]u32, a: []u32, b: []u32) -> none =
    dst[0] = a[0] +% @first -% b[0]
    for i in usize(1)..<17 do
        dst[i] = a[i] +% @rest -% b[i]
    end for
    fe_reduce(dst)
end fe_sub
fe_mul: (inout dst: [17]u32, a: []u32, b: []u32) -> none =
    mut t: [34]u32 = zeroed
    for i in usize(0)..<17 do
        for j in usize(0)..<17 do
            product := a[i] *% b[j]
            t[i + j] = t[i + j] +% (product & 32767)
            t[i + j + 1] = t[i + j + 1] +% (product >> 15)
        end for
    end for
    for i in usize(0)..<17 do
        dst[i] = t[i] +% (t[i + 17] *% @high)
    end for
    raw: ptr mut [136]u8 = ptr(usize(addr t))
    mem.zero_explicit(raw.val[0..<136])
    fe_reduce(dst)
end fe_mul
fixed if compiler.os == freestanding then
    fe_sq: (inout dst: [17]u32, a: []u32) -> none =
        fe_mul(dst, a, a)
    end fe_sq
    fe_inv: (inout dst: [17]u32, a: []u32) -> none =
        mut x: [17]u32 = zeroed
        mut y: [17]u32 = zeroed
        fe_sq(x, a)
        for i in usize(0)..<249 do
            fe_mul(y, x, a)
            fe_sq(x, y)
        end for
        fe_sq(y, x)
        fe_mul(x, y, a)
        fe_sq(y, x)
        fe_sq(x, y)
        fe_mul(y, x, a)
        fe_sq(x, y)
        fe_mul(dst, x, a)
        raw_x: ptr mut [68]u8 = ptr(usize(addr x))
        raw_y: ptr mut [68]u8 = ptr(usize(addr y))
        mem.zero_explicit(raw_x.val[0..<68])
        mem.zero_explicit(raw_y.val[0..<68])
    end fe_inv
else
    fe_sq: (inout dst: [17]u32, a: []u32) -> none =
        mut t: [34]u32 = zeroed
        for i in usize(0)..<17 do
            digit := a[i]
            twice := digit +% digit
            for j in usize(0)..<i do
                product := twice *% a[j]
                t[i + j] = t[i + j] +% (product & 32767)
                t[i + j + 1] = t[i + j + 1] +% (product >> 15)
            end for
            diagonal := digit *% digit
            t[i + i] = t[i + i] +% (diagonal & 32767)
            t[i + i + 1] = t[i + i + 1] +% (diagonal >> 15)
        end for
        for i in usize(0)..<17 do
            dst[i] = t[i] +% (t[i + 17] *% @sq_high)
        end for
        raw: ptr mut [136]u8 = ptr(usize(addr t))
        mem.zero_explicit(raw.val[0..<136])
        fe_reduce(dst)
    end fe_sq
    fe_inv: (inout dst: [17]u32, a: []u32) -> none =
        mut scratch: [17]u32 = zeroed
        mut x: [17]u32 = zeroed
        mut y: [17]u32 = zeroed
        mut z: [17]u32 = zeroed
        fe_sq(x, a)
        fe_sq(y, x)
        fe_sq(z, y)
        fe_mul(y, z, a)
        fe_mul(z, x, y)
        fe_sq(x, z)
        fe_mul(scratch, x, y)
        fe_sq(x, scratch)
        for i in usize(0)..<2 do
            fe_sq(dst, x)
            fe_sq(x, dst)
        end for
        fe_mul(y, x, scratch)
        fe_sq(scratch, y)
        fe_sq(dst, scratch)
        for i in usize(0)..<4 do
            fe_sq(scratch, dst)
            fe_sq(dst, scratch)
        end for
        fe_mul(x, dst, y)
        fe_sq(scratch, x)
        fe_sq(dst, scratch)
        for i in usize(0)..<9 do
            fe_sq(scratch, dst)
            fe_sq(dst, scratch)
        end for
        fe_mul(scratch, dst, x)
        fe_sq(x, scratch)
        fe_sq(dst, x)
        for i in usize(0)..<4 do
            fe_sq(x, dst)
            fe_sq(dst, x)
        end for
        fe_mul(x, dst, y)
        fe_sq(y, x)
        fe_sq(dst, y)
        for i in usize(0)..<24 do
            fe_sq(y, dst)
            fe_sq(dst, y)
        end for
        fe_mul(scratch, dst, x)
        fe_sq(y, scratch)
        fe_sq(dst, y)
        for i in usize(0)..<49 do
            fe_sq(y, dst)
            fe_sq(dst, y)
        end for
        fe_mul(y, dst, scratch)
        fe_sq(scratch, y)
        fe_sq(dst, scratch)
        for i in usize(0)..<24 do
            fe_sq(scratch, dst)
            fe_sq(dst, scratch)
        end for
        fe_mul(scratch, dst, x)
        fe_sq(y, scratch)
        for i in usize(0)..<2 do
            fe_sq(x, y)
            fe_sq(y, x)
        end for
        fe_mul(dst, y, z)
        raw_x: ptr mut [68]u8 = ptr(usize(addr x))
        raw_y: ptr mut [68]u8 = ptr(usize(addr y))
        raw_z: ptr mut [68]u8 = ptr(usize(addr z))
        mem.zero_explicit(raw_x.val[0..<68])
        mem.zero_explicit(raw_y.val[0..<68])
        mem.zero_explicit(raw_z.val[0..<68])
        temp: ptr mut [68]u8 = ptr(usize(addr scratch))
        mem.zero_explicit(temp.val[0..<68])
    end fe_inv
end if

fe_decode: (inout dst: [17]u32, bytes: []u8) -> none =
    mut packed: u32 = 0
    mut available: u32 = 0
    mut at: usize = 0
    for i in usize(0)..<17 do
        while available < 15 do
            packed = packed | (u32(bytes[at]) << available)
            available = available + 8
            at = at + 1
        end while
        dst[i] = packed & 32767
        packed = packed >> 15
        available = available - 15
    end for
    fe_reduce(dst)
end fe_decode

fe_encode: (bytes: []mut u8, a: []u32) -> none =
    mut packed: u32 = 0
    mut available: u32 = 0
    mut at: usize = 0
    for i in usize(0)..<17 do
        packed = packed | (a[i] << available)
        available = available + 15
        while available >= 8 do
            bytes[at] = u8(packed & 255)
            packed = packed >> 8
            available = available - 8
            at = at + 1
        end while
    end for
    bytes[31] = u8(packed & 127)
end fe_encode
"""


def constants(path):
    source = re.sub(r"--[^\n]*", "", path.read_text())
    pattern = re.sub(r"@(\w+)", r"(?P<\1>[0-9]+)", re.escape(" ".join(ARITHMETIC.split())))
    match = re.fullmatch(pattern, " ".join(source.split()))
    if not match:
        raise ValueError(f"{path}: arithmetic changed, review the SMT translation")
    return {key: int(value) for key, value in match.groupdict().items()}


def declarations(names):
    return "\n".join(f"(declare-const {name} Int)" for name in names)


def total(terms):
    return "(+ " + " ".join(terms) + ")"


def value(limbs):
    return total(f"(* {B**i} {x})" for i, x in enumerate(limbs))


def fits(term, limit=WORD):
    return f"(and (<= 0 {term}) (< {term} {limit}))"


def split():
    # The same two instructions split a product and a carry-pass sum.
    # Prove this for all u32 words, reconstructing in a wider type.
    return Model("QF_BV", """
(declare-const x (_ BitVec 32))
(define-fun low () (_ BitVec 32) (bvand x #x00007fff))
(define-fun high () (_ BitVec 32) (bvlshr x #x0000000f))
""", (
        Obligation("mask and shift", """
(and (bvult low #x00008000)
     (=> (bvult x #x40000000) (bvult high #x00008000))
     (=> (bvult x #x80000000) (bvult high #x00010000))
     (= ((_ zero_extend 32) x)
        (bvadd ((_ zero_extend 32) low)
               (bvmul ((_ zero_extend 32) high) (_ bv32768 64)))))
"""),
    ))


def limbs(c):
    checks = [
        Obligation("addition", fits("(+ a b)", LIMIT)),
        Obligation("product", fits("(* a b)", B*B)),
        Obligation("twice digit", fits("(+ a a)", 2*B)),
        Obligation("doubled product", fits("(* (+ a a) b)", 2*B*B)),
        # A 29-bit accumulator cannot hold every product.
        Obligation("mutated product bound", fits("(* a b)", 1 << 29), "sat"),
    ]
    for key in ("first", "rest"):
        biased = f"(+ a {c[key]})"
        checks.append(Obligation(f"subtraction {key}",
                                 f"(and {fits(biased)} {fits(f'(- {biased} b)', LIMIT)})"))
    return Model("QF_NIA", f"""
(declare-const a Int)
(declare-const b Int)
(assert {fits('a', B)})
(assert {fits('b', B)})
""", tuple(checks))


def expansion(c):
    a = [f"a{i}" for i in range(N)]
    b = [f"b{i}" for i in range(N)]
    add = value(f"(+ {x} {y})" for x, y in zip(a, b))
    biases = [c["first"]] + [c["rest"]] * (N - 1)
    sub = value(f"(- (+ {x} {k}) {y})" for x, y, k in zip(a, b, biases))

    def products(left, right):
        return total(f"(* {B**(i+j)} {x} {y})"
                     for i, x in enumerate(left) for j, y in enumerate(right))

    square = total(f"(* {B**(i+j)} {1 if i == j else 2} {a[i]} {a[j]})"
                   for i in range(N) for j in range(i+1))
    return Model("QF_NIA", declarations(a + b), (
        Obligation("addition", f"(= {add} (+ {value(a)} {value(b)}))"),
        Obligation("subtraction", f"(= {sub} (+ (- {value(a)} {value(b)}) {2*P}))"),
        Obligation("multiply", f"(= {products(a, b)} (* {value(a)} {value(b)}))"),
        Obligation("square", f"(= {square} (* {value(a)} {value(a)}))"),
    ))


def convolution(c):
    # Model both loop nests. A doubled cross product has pieces below
    # 2*B; each diagonal or ordinary product has pieces below B. The
    # sum of their weights bounds every prefix since all are nonnegative.
    declarations_list = ["n", "partial", "piece"]
    checks = []
    for square in (False, True):
        tag = "sq" if square else "mul"
        products = []
        columns = [[] for _ in range(2*N)]
        weights = [0] * (2*N)
        for i in range(N):
            for j in range(i+1 if square else N):
                weight = 2 if square and i != j else 1
                lo, hi = f"{tag}_lo{i}_{j}", f"{tag}_hi{i}_{j}"
                declarations_list.extend((lo, hi))
                products.append(f"(* {B**(i+j)} (+ {lo} (* {B} {hi})))")
                for col, piece in ((i+j, lo), (i+j+1, hi)):
                    columns[col].append(piece)
                    weights[col] += weight
        for weight in range(1, 3 if square else 2):
            # For n=0 the partial sum is zero. At n>0 it is below n*B.
            room = f"(<= (+ n {weight}) {max(weights)})"
            pre = f"(and {room} {fits('piece', weight*B)})"
            checks.append(Obligation(f"{tag} partial sum (weight {weight})",
                          f"(=> {pre} (and {fits('(+ partial piece)', COLUMN)}"
                          f" (< (+ partial piece) (* (+ n {weight}) {B}))))"))
        t = [total(column) for column in columns]
        high = c["sq_high" if square else "high"]
        folded = value(f"(+ {t[i]} (* {t[i+N]} {high}))" for i in range(N))
        checks.append(Obligation(f"{tag} folded product",
                      f"(= {total(products)} (+ {folded} (* {P} {value(t[N:])})))"))
    return Model("QF_LIA", declarations(declarations_list) + f"""
(assert (<= 0 n))
(assert (and (<= 0 partial) (<= partial (* n {B}))))
""", tuple(checks))


def bounds(c):
    # One step suffices by induction. Pass one starts at zero. Passes
    # two and three start below B and then propagate at most one bit.
    high = f"(* column {c['high']})"
    return Model("QF_LIA", f"""
(declare-const column Int)
(declare-const low Int)
(declare-const limb Int)
(declare-const carry Int)
(declare-const digit Int)
(declare-const start Int)
(assert {fits('column', COLUMN)})
(assert {fits('low', COLUMN)})
(assert {fits('limb', LIMIT)})
(assert {fits('carry', CARRY+1)})
(assert {fits('digit', B)})
(assert {fits('start', B)})
""", (
        Obligation("u32 bounds", f"(and (< {B*B} {WORD}) (< {LIMIT} {WORD})"
                   f" (< {COLUMN} {WORD}) (< {CARRY} {B}))"),
        Obligation("same high half bound for square", f"(= {c['sq_high']} {c['high']})"),
        Obligation("high half", f"(and {fits(high)} {fits(f'(+ low {high})', LIMIT)})"),
        Obligation("first pass", f"(and {fits('(+ limb carry)')}"
                   f" (< (+ limb carry) {(CARRY+1)*B}))"),
        Obligation("last two passes", fits("(+ digit start)", 2*B)),
    ))


def carry_pass():
    # For any pass, digit[i] + B*carry[i+1] = input[i] + carry[i]
    # by split(). Eliminate input[i] with this equation. The probe pass
    # doesn't store the digits, but the same remainder exists.
    d = [f"d{i}" for i in range(N)]
    k = [f"k{i}" for i in range(N+1)]
    inputs = value(f"(- (+ {d[i]} (* {B} {k[i+1]})) {k[i]})" for i in range(N))
    return Model("QF_LIA", declarations(d + k) + "\n" + "\n".join(
        f"(assert {fits(x, B)})" for x in d), (
        Obligation("255-bit remainder", fits(value(d), M)),
        Obligation("telescoping carries",
                   f"(= (+ {inputs} {k[0]}) (+ {value(d)} (* {M} {k[-1]})))"),
    ))


def reduction(c):
    # Write the first pass result as d + M*k. Apply the carry_pass
    # identity twice with the exact starting carries from the source.
    # The canonical remainder and an explicit multiple of p witness
    # equivalence. The div and mod by M are the carry and low digits.
    return Model("QF_LIA", f"""
(declare-const d Int)
(declare-const k Int)
(assert {fits('d', M)})
(assert {fits('k', CARRY+1)})
(define-fun fold () Int (* k {c['fold']}))
(define-fun probe () Int (+ fold {c['test']}))
(define-fun bit () Int (div (+ d probe) {M}))
(define-fun correction () Int (* bit {c['select']}))
(define-fun start () Int (+ fold correction))
(define-fun result () Int (mod (+ d start) {M}))
""", (
        Obligation("probe input", f"(and {fits('fold')} {fits('probe', B)})"),
        Obligation("final input", f"(and {fits('bit', 2)} {fits('correction')}"
                   f" {fits('start', B)})"),
        Obligation("canonical", fits("result", P)),
        Obligation("exact modulo p", f"(= (+ d (* {M} k)) (+ result (* {P} (+ k bit))))"),
    ))


def inverse():
    # The source match fixes both schedules, including the loop bounds.
    # Expand the loops and evaluate each call on symbolic exponents.
    definitions, claims = [], []
    for body in ARITHMETIC.split("fe_inv:")[1:]:
        values = {"a": "1"}
        body = re.sub(r"for i in usize\(0\)\.\.<(\d+) do(.*?)end for",
                      lambda m: m[2] * int(m[1]), body.split("end fe_inv")[0], flags=re.S)
        for line in map(str.strip, body.splitlines()):
            if call := re.fullmatch(r"fe_(sq|mul)\((\w+), (\w+)(?:, (\w+))?\)", line):
                op, dst, left, right = call.groups()
                term = (f"(* 2 {values[left]})" if op == "sq"
                        else f"(+ {values[left]} {values[right]})")
                name = f"e{len(definitions)}"
                definitions.append(f"(define-fun {name} () Int {term})")
                values[dst] = name
        claims.append(Obligation(f"Fermat exponent {len(claims)+1}", f"(= {values['dst']} {P-2})"))
    if len(claims) != 2:
        raise ValueError("expected both inversion schedules")
    return Model("QF_LIA", "\n".join(definitions), tuple(claims))


def codec(decode):
    # Unroll the public packing schedule. Each input chunk is the next
    # little-endian group in a symbolic 256-bit word. Decode produces
    # the input to fe_reduce. Encode starts with 17 reduced limbs.
    read, write = (8, 15) if decode else (15, 8)
    consumed = available = 0
    packed = "#x00000000"
    output = []
    for _ in range(32 if decode else N):
        top = consumed + read
        chunk = f"((_ extract {top-1} {consumed}) input)"
        word = f"((_ zero_extend {32-read}) {chunk})"
        packed = f"(bvor {packed} (bvshl {word} (_ bv{available} 32)))"
        consumed = top
        available += read
        if available > 32:
            raise ValueError("packing overflow")
        while available >= write:
            output.append(f"((_ extract {write-1} 0) {packed})")
            packed = f"(bvlshr {packed} (_ bv{write} 32))"
            available -= write
    if not decode:
        output.append(f"((_ extract 6 0) {packed})")
    if len(output) != (N if decode else 32) or available != (1 if decode else 7):
        raise ValueError("unexpected packing length")
    bits = "(concat #b0 " + " ".join(reversed(output)) + ")"
    return Model("QF_BV", "(declare-const input (_ BitVec 256))", (
        Obligation("low 255 bits", f"(= {bits} (concat #b0 ((_ extract 254 0) input)))"),
    ))


def models(source=SOURCE):
    """The ten groups of obligations, read against SOURCE's constants."""
    c = constants(source)
    return (
        ("u32", split()), ("limbs", limbs(c)), ("expansion", expansion(c)),
        ("convolution", convolution(c)), ("bounds", bounds(c)),
        ("carry", carry_pass()), ("reduction", reduction(c)),
        ("inverse", inverse()), ("decode", codec(True)), ("encode", codec(False)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--z3", default="z3", help="path to Z3")
    parser.add_argument("--timeout", type=int, default=5, help="seconds per SMT query")
    parser.add_argument("--source", type=Path, default=SOURCE, help="Landin field source")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        for name, model in models(args.source):
            if not check_model(args.z3, args.timeout, name, model):
                return 1
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError) as error:
        print(f"field check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
