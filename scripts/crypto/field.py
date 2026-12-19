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
# scratch initialization, and dispatch from square to multiply. Fail closed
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
fe_sq: (inout dst: [17]u32, a: []u32) -> none =
    fe_mul(dst, a, a)
end fe_sq
fe_inv: (inout dst: [17]u32, a: []u32) -> none =
    mut x: [17]u32 = zeroed
    mut y: [17]u32 = zeroed
    fe_sq(x, a)
    for i in usize(0)..<@rounds do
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
     (= ((_ zero_extend 32) x)
        (bvadd ((_ zero_extend 32) low)
               (bvmul ((_ zero_extend 32) high) (_ bv32768 64)))))
"""),
    ))


def limbs(c):
    checks = [
        Obligation("addition", fits("(+ a b)", LIMIT)),
        Obligation("product", fits("(* a b)", B*B)),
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

    return Model("QF_NIA", declarations(a + b), (
        Obligation("addition", f"(= {add} (+ {value(a)} {value(b)}))"),
        Obligation("subtraction", f"(= {sub} (+ (- {value(a)} {value(b)}) {2*P}))"),
        Obligation("multiply", f"(= {products(a, b)} (* {value(a)} {value(b)}))"),
        Obligation("square", f"(= {products(a, a)} (* {value(a)} {value(a)}))"),
    ))


def convolution(c):
    # Replace each exact a[i]*b[j] by low + B*high from split(). Both
    # pieces are below B since the product is below B^2. For the identity
    # they can be independent, covering square and multiply together.
    pieces, products = [], []
    columns = [[] for _ in range(2*N)]
    for i in range(N):
        for j in range(N):
            lo, hi = f"lo{i}_{j}", f"hi{i}_{j}"
            pieces.extend([lo, hi])
            products.append(f"(* {B**(i+j)} (+ {lo} (* {B} {hi})))")
            columns[i+j].append(lo)
            columns[i+j+1].append(hi)
    # Induct on the number of additions to a column, starting at zero.
    # The longest column bounds every prefix in the nested loop.
    count = max(map(len, columns))
    t = [total(column) for column in columns]
    folded = value(f"(+ {t[i]} (* {t[i+N]} {c['high']}))" for i in range(N))
    return Model("QF_LIA", declarations(pieces) + f"""
(declare-const n Int)
(declare-const partial Int)
(declare-const piece Int)
(assert {fits('n', count)})
(assert (and (<= 0 partial) (<= partial (* n {B-1}))))
(assert {fits('piece', B)})
""", (
        Obligation("all partial sums", f"(and {fits('(+ partial piece)', COLUMN)}"
                   f" (<= (+ partial piece) (* (+ n 1) {B-1})))"),
        Obligation("folded product",
                   f"(= {total(products)} (+ {folded} (* {P} {value(t[N:])})))"),
    ))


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


def inverse(c):
    # Square doubles an exponent. Multiplication by the base adds one.
    # After the initial square, n loop iterations give 2^(n+2) - 2.
    # Check that invariant and apply the seven final operations.
    if c["rounds"] > 255:
        raise ValueError("unexpected inversion loop count")
    return Model("QF_LIA", f"""
(declare-const power Int)
(define-fun x () Int (- {2**(c['rounds']+2)} 2))
(define-fun y1 () Int (* 2 x))
(define-fun x1 () Int (+ y1 1))
(define-fun y2 () Int (* 2 x1))
(define-fun x2 () Int (* 2 y2))
(define-fun y3 () Int (+ x2 1))
(define-fun x3 () Int (* 2 y3))
""", (
        Obligation("loop base and step",
                   "(and (= 2 (- 4 2)) (= (* 2 (+ (- power 2) 1)) (- (* 2 power) 2)))"),
        Obligation("Fermat exponent", f"(= (+ x3 1) {P-2})"),
    ))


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
        ("inverse", inverse(c)), ("decode", codec(True)), ("encode", codec(False)),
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
