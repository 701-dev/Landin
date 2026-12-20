"""Compositional proofs for the loops pinned by arithmetic.sources.

Digits are little endian. In a pass, input[i] + carry[i] equals
digit[i] + radix * carry[i+1]. Negative carries represent borrows.
Column identities treat every product as an independent integer, so
the solver need not rediscover distributivity over thousands of terms.
"""
from .arithmetic import L, P, sources
from .field import declarations, fits, total
from .limb_math import Model, Obligation

B = 8192
M = B**10
W = 2**32
N = 256**32


def weighted(radix, terms):
    return total(f"(* {radix**i} {term})" for i, term in enumerate(terms))


def carry_pass(radix, count):
    d = [f"d{i}" for i in range(count)]
    c = [f"c{i}" for i in range(count+1)]
    columns = [f"(- (+ {d[i]} (* {radix} {c[i+1]})) {c[i]})" for i in range(count)]
    size = radix**count
    out = weighted(radix, d)
    return Model("QF_LIA", declarations(d+c) + "\n" + "\n".join(
        f"(assert {fits(x, radix)})" for x in d), (
        Obligation("digit range", fits(out, size)),
        Obligation("exact pass", f"(= (+ {weighted(radix, columns)} c0) "
                   f"(+ {out} (* {size} {c[-1]})))"),
    ))


def convolution(poly):
    n, radix = (10, B) if poly else (32, 256)
    products = [[f"p{i}_{j}" for j in range(n)] for i in range(n)]
    names = sum(products, [])
    exact = total(f"(* {radix**(i+j)} {products[i][j]})"
                  for i in range(n) for j in range(n))
    if poly:
        # factors[9+i-j] is r[i-j] or 5*r[10+i-j].
        columns = [total(f"(* {5 if 9+i-j < 9 else 1} {products[j][(i-j)%10]})"
                         for j in range(n)) for i in range(n)]
        high = total(f"(* {B**(i+j-n)} {products[i][j]})"
                     for i in range(n) for j in range(n) if i+j >= n)
        rhs = f"(+ {weighted(B, columns)} (* {P} {high}))"
    else:
        r = [f"r{i}" for i in range(n)]
        names += r
        columns = [total(["0", r[i] if i < n else "0"] +
                         [products[j][i-j] for j in range(n) if 0 <= i-j < n])
                   for i in range(2*n)]
        exact = f"(+ {exact} {weighted(256, r)})"
        rhs = weighted(256, columns)
    return Model("QF_LIA", declarations(names), (
        Obligation("schoolbook expansion", f"(= {exact} {rhs})"),
    ))


def poly_bounds():
    # Bound partial sums by their last value (all terms nonnegative).
    # At column nine no factor is scaled. This tighter bound closes the
    # invariant even though the next block starts with a loose digit.
    return Model("QF_NIA", f"""
(declare-const h Int)
(declare-const wide Int)
(assert {fits("wide", 16384)})
(declare-const m Int)
(declare-const x Int)
(declare-const r Int)
(declare-const c Int)
(assert {fits('h', 52*B)})
(assert {fits('m', B)})
(assert {fits('x', B+5)})
(assert {fits('r', B)})
(assert {fits('c', 51*B)})
(define-fun product () Int (* x r))
(define-fun worst () Int (+ c (* 50 product)))
(define-fun last () Int (+ c (* 10 product)))
""", (
        Obligation("finish first column", f"(< (+ h 5) {53*B})"),
        Obligation("finish subsequent columns", f"(< (+ m 52) {2*B})"),
        Obligation("loose add", f"(< (+ h m) {53*B})"),
        Obligation("next add", f"(< (+ (* 2 m) 52) {3*B})"),
        Obligation("top add with implicit bit", f"(< (+ m 4095 2) {2*B})"),
        Obligation("clamped factors", fits("(* 5 r)", W)),
        Obligation("product and column", f"(and {fits('worst', W)} (< worst {51*B*B}))"),
        Obligation("last fold restores loose bound", f"(< (+ m (* 5 (div last {B}))) {52*B})"),
        # With 14-bit digits even four wrapped products can overflow.
        # r[2..5] are taken from the clamped all-ones key.
        Obligation("14-bit digits", fits(f"(* wide {wide_column()})", W), "sat"),
    ))


def wide_column():
    key = 0x0ffffffc0ffffffc0ffffffc0fffffff
    return sum(5 * ((key >> (14*i)) & 16383) for i in range(2, 6))


def block():
    # Instantiate the two pass identities with the exact quotient witnesses.
    # 'high' is the high part in convolution, 'top' the product pass carry.
    return Model("QF_NIA", declarations(
        ["h", "message", "r", "high", "top", "d", "carry", "low"]) + f"""
(assert {fits('h', M+51*B)})
(assert {fits('message', 2**129)})
(assert {fits('d', M)})
(assert (= (+ h message) (+ d (* {M} carry))))
(define-fun added () Int (+ d (* 5 carry)))
(assert {fits('low', M)})
(assert (= (* added r) (+ low (* {M} top) (* {P} high))))
(define-fun next () Int (+ low (* 5 top)))
""", (
        Obligation("add carry", fits("carry", 2)),
        Obligation("block residue", f"(= (* (+ h message) r) "
                   f"(+ next (* {P} (+ high top (* carry r)))))"),
    ))


def poly_finish():
    # First pass yields d + M*k. Allow independent d and k here, even
    # though for reachable states k=1 implies a small d.
    return Model("QF_LIA", f"""
(declare-const d Int)
(declare-const k Int)
(assert {fits('d', M)})
(assert {fits('k', 2)})
(define-fun second () Int (+ d (* 5 k)))
(define-fun low () Int (mod second {M}))
(define-fun high () Int (div second {M}))
(define-fun third () Int (+ low (* 5 high)))
(define-fun bit () Int (div (+ third 5) {M}))
(define-fun result () Int (ite (= bit 1) (mod (+ third 5) {M}) third))
""", (
        Obligation("pass bounds", f"(and {fits('high', 2)} {fits('third', M)} {fits('bit', 2)})"),
        Obligation("canonical subtraction", f"(and {fits('result', P)} "
                   f"(= (+ d (* {M} k)) (+ result (* {P} (+ k high bit)))))"),
        Obligation("reachable second carry", f"(=> (< (+ d (* {M} k)) {M+51*B}) (= high 0))"),
        Obligation("lost first carry within loose bound",
                   f"(=> (< (+ d (* {M} k)) {M+51*B}) (= d third))", "sat"),
        Obligation("dropped third pass", "(= low third)", "sat"),
    ))


def scalar_words(radix):
    # The only intentional wraps are subtraction and construction of
    # masks. Check both subtractions including the intermediate wrap.
    return Model("QF_LIA", f"""
(declare-const a Int)
(declare-const b Int)
(declare-const c Int)
(assert {fits('a', radix)})
(assert {fits('b', radix)})
(assert {fits('c', 2)})
(define-fun delta () Int (- a b c))
(define-fun diff () Int (mod (- (mod (- a b) {W}) c) {W}))
(define-fun borrow () Int (div diff {2**31}))
(define-fun shift () Int (+ (* 2 a) c))
""", (
        Obligation("wrapped borrow", "(= borrow (ite (< delta 0) 1 0))"),
        Obligation("difference digit", f"(= delta (- (mod diff {radix}) (* {radix} borrow)))"),
        Obligation("shift carry", fits("shift", 2 * radix)),
        Obligation("tag byte plus pad and carry", fits("(+ a b c)", 2 * radix)),
    ))


def scalar_columns():
    return Model("QF_NIA", f"""
(declare-const a Int)
(declare-const b Int)
(declare-const r Int)
(declare-const carry Int)
(assert {fits('a', 256)})
(assert {fits('b', 256)})
(assert {fits('r', 256)})
(assert {fits('carry', 8192)})
(define-fun column () Int (+ carry r (* 32 a b)))
(declare-const nonce Int)
(declare-const k Int)
(declare-const s Int)
(assert {fits('nonce', N)})
(assert {fits('k', N)})
(assert {fits('s', N)})
""", (
        Obligation("column and next carry", fits("column", 256*8192)),
        Obligation("exact wide sum has no carry out", fits("(+ nonce (* k s))", N*N)),
    ))


def scalar_step(order):
    # The byte comparison and the 16-bit subtraction both yield
    # a-order = low - N*borrow. A final borrow selects the shifted input.
    return Model("QF_LIA", f"""
(declare-const a Int)
(declare-const low Int)
(declare-const borrow Int)
(assert {fits('a', N)})
(assert {fits('low', N)})
(assert {fits('borrow', 2)})
(assert (= (- a {order}) (- low (* {N} borrow))))
(declare-const prefix Int)
(declare-const quotient Int)
(declare-const bit Int)
(assert {fits('prefix', L)})
(assert {fits('bit', 2)})
(define-fun shifted () Int (+ (* 2 prefix) bit))
(define-fun take () Int (ite (< shifted {order}) 0 1))
(define-fun result () Int (- shifted (* take {order})))
""", (
        Obligation("order comparison", f"(= borrow (ite (< a {L}) 1 0))"),
        Obligation("no shift carry or final borrow", f"(and {fits('shifted', N)} "
                   f"{fits('result', N)})"),
        Obligation("canonical prefix", f"(and {fits('result', L)} "
                   f"(= (+ (* 2 (+ prefix (* quotient {L}))) bit) "
                   f"(+ result (* (+ (* 2 quotient) take) {L}))))"),
    ))


def masks():
    return Model("QF_BV", """
(declare-const bit (_ BitVec 32))
(assert (bvule bit (_ bv1 32)))
(declare-const x (_ BitVec 32))
(declare-const y (_ BitVec 32))
(define-fun mask () (_ BitVec 32) (bvsub (_ bv0 32) bit))
""", (
        Obligation("finish selection",
                   "(= (bvxor x (bvand (bvxor x y) mask)) (ite (= bit (_ bv1 32)) y x))"),
        Obligation("select difference unless borrowed",
                   "(= (bvxor x (bvand (bvxor x y) (bvsub bit (_ bv1 32)))) "
                   "(ite (= bit (_ bv0 32)) y x))"),
        Obligation("masked order",
                   "(= (bvand x (bvsub bit (_ bv1 32))) (ite (= bit (_ bv0 32)) x (_ bv0 32)))"),
        Obligation("shift inserts low bit",
                   "(= (bvor (bvshl x (_ bv1 32)) bit) (bvadd (bvadd x x) bit))"),
    ))


def extract(x, lo, width):
    return f"((_ extract {lo+width-1} {lo}) {x})"


def join(parts):
    return "(concat " + " ".join(reversed(parts)) + ")"


def codecs():
    # Check the two little-endian word loads, byte clamps, implicit bit,
    # 24-bit windows, and the finish loop's pending-bit buffer.
    definitions = """
(declare-const v (_ BitVec 256))
(declare-const msg (_ BitVec 128))
(declare-const digits (_ BitVec 130))
"""
    claims = []
    for name, offset in (("key", 0), ("pad", 4)):
        parts = []
        for i in range(16):
            word = extract("v", 32*(offset+(i >> 2)), 32)
            byte = extract(word, (i & 3) << 3, 8)
            if name == "key":
                if i % 4 == 3:
                    byte = f"(bvand {byte} #x0f)"
                if i in (4, 8, 12):
                    byte = f"(bvand {byte} #xfc)"
            parts.append(byte)
        definitions += f"(define-fun {name} () (_ BitVec 128) {join(parts)})\n"
    claims.append(Obligation("clamp", "(= key (bvand ((_ extract 127 0) v) "
                             "#x0ffffffc0ffffffc0ffffffc0fffffff))"))
    claims.append(Obligation("pad bytes", "(= pad ((_ extract 255 128) v))"))
    for name, top in (("key", "#x00"), ("msg", "#x01")):
        block = f"(concat {top} {name})"
        limbs = [extract(extract(block, 8*((13*i) >> 3), 24), (13*i) & 7, 13)
                 for i in range(10)]
        claims.append(Obligation(name+" digits", f"(= {join(limbs)} {extract(block, 0, 130)})"))
    words = [f"(concat {extract('v', i+8, 8)} {extract('v', i, 8)})"
             for i in range(0, 256, 16)]
    claims.append(Obligation("order words", f"(= {join(words)} v)"))
    result = [extract(word, shift, 8) for word in words for shift in (0, 8)]
    claims.append(Obligation("residue bytes", f"(= {join(result)} v)"))
    packed, available, output = "#x00000000", 0, []
    for i in range(10):
        digit = f"((_ zero_extend 19) {extract('digits', 13*i, 13)})"
        packed = f"(bvor {packed} (bvshl {digit} (_ bv{available} 32)))"
        available += 13
        while available >= 8:
            output.append(extract(packed, 0, 8))
            packed = f"(bvlshr {packed} (_ bv8 32))"
            available -= 8
    claims.append(Obligation("tag input", f"(= {join(output)} {extract('digits', 0, 128)})"))
    return Model("QF_BV", definitions, tuple(claims))


def input_bits():
    # Concatenating the bits in processing order recovers the input.
    bits = []
    for step in range(512):
        bit = 511 - step
        byte = extract("wide", 8*(bit >> 3), 8)
        bits.append(extract(byte, bit & 7, 1))
    return Model("QF_BV", "(declare-const wide (_ BitVec 512))", (
        Obligation("prefix order", f"(= {join(bits[::-1])} wide)"),
    ))


def models():
    _, scalar = sources()
    order = bytearray(map(int, scalar.split("= [", 1)[1].split("]", 1)[0].split(",")))
    correct = scalar_step(int.from_bytes(order, "little"))
    order[0] ^= 1
    mutant = scalar_step(int.from_bytes(order, "little"))
    return [
        ("block", block()), ("poly bounds", poly_bounds()), ("poly expansion", convolution(True)),
        ("poly pass", carry_pass(B, 10)), ("poly finish", poly_finish()),
        ("poly codec", codecs()), ("tag pass", carry_pass(256, 16)),
        ("byte differences", scalar_words(256)),
        ("scalar words", scalar_words(65536)), ("word pass", carry_pass(65536, 16)), ("scalar columns", scalar_columns()),
        ("scalar expansion", convolution(False)), ("wide pass", carry_pass(256, 64)),
        ("scalar pass", carry_pass(256, 32)), ("scalar step", correct),
        ("scalar control", Model(mutant.logic, mutant.definitions, (
            Obligation("changed order byte", mutant.obligations[-1].claim, "sat"),))),
        ("masks", masks()), ("input bits", input_bits()),
    ]
