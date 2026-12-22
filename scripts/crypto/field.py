#!/usr/bin/env python3
"""Prove the mixed-radix Curve25519 arithmetic with the Z3 executable.

Match the Landin loops exactly and read their constants into the models.
The 32-bit path takes ten normalized digits. On the 64-bit path a
product accepts five digits each below 6*2^51, including the unreduced
sums and differences in the curve formulas. The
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
M = 1 << 255
P = M - 19
WORD = 1 << 32
B = 1 << 25  # smallest radix in either representation
CARRY = 4096  # common induction bound for every carry pass


# Match the entire arithmetic section, including the read/write order,
# scratch initialization, and fixed inversion schedule. Fail closed
# on changes to the loop structure or operators. Capture decimal operands
# whose values matter to the identities and range checks below.
ARITHMETIC = """
import core/mem
fixed if compiler.word_size == 64 then
    fe_word: type = u64
    fe_count: usize = 5
    fe_bits: fe_word = 51
    fe_alternate: fe_word = 0
    fe_mask: [5]u64 = [2251799813685247, 2251799813685247, 2251799813685247, 2251799813685247, 2251799813685247]
else
    fe_word: type = u32
    fe_count: usize = 10
    fe_bits: fe_word = 26
    fe_alternate: fe_word = 1
    fe_mask: [10]u32 = [67108863, 33554431, 67108863, 33554431, 67108863, 33554431, 67108863, 33554431, 67108863, 33554431]
end if
fixed if compiler.word_size == 64 then
    fe_reduce: (inout dst: [fe_count]fe_word) -> none =
        mask: u64 = 2251799813685247
        a := dst[0]
        b := dst[1] +% (a >> 51)
        c := dst[2] +% (b >> 51)
        d := dst[3] +% (c >> 51)
        e := dst[4] +% (d >> 51)
        fold := (e >> 51) *% 19
        lo := (a & mask) +% fold
        probe := (lo +% 19) >> 51
        top := (b & c & d & e & mask) +% probe
        x := lo +% ((top >> 51) *% 19)
        y := (b & mask) +% (x >> 51)
        z := (c & mask) +% (y >> 51)
        t := (d & mask) +% (z >> 51)
        dst[0] = x & mask
        dst[1] = y & mask
        dst[2] = z & mask
        dst[3] = t & mask
        dst[4] = (e +% (t >> 51)) & mask
    end fe_reduce
else
    fe_reduce: (inout dst: [fe_count]fe_word) -> none =
        unchecked begin
            mut carry: fe_word = 0
            for i in usize(0)..<fe_count do
                total := dst[i] +% carry
                dst[i] = total & fe_mask[i]
                carry = total >> (fe_bits - (fe_word(i) & fe_alternate))
            end for
            fold := carry *% @fold
            carry = fold +% @test
            for i in usize(0)..<fe_count do
                carry = (dst[i] +% carry) >> (fe_bits - (fe_word(i) & fe_alternate))
            end for
            carry = fold +% (carry *% @select)
            for i in usize(0)..<fe_count do
                total := dst[i] +% carry
                dst[i] = total & fe_mask[i]
                carry = total >> (fe_bits - (fe_word(i) & fe_alternate))
            end for
        end unchecked
    end fe_reduce
end if
fixed if compiler.word_size == 64 then
    fe_add: (inout dst: [fe_count]fe_word, a: []fe_word, b: []fe_word) -> none =
        dst[0] = a[0] +% b[0]
        dst[1] = a[1] +% b[1]
        dst[2] = a[2] +% b[2]
        dst[3] = a[3] +% b[3]
        dst[4] = a[4] +% b[4]
    end fe_add
else
    fe_add: (inout dst: [fe_count]fe_word, a: []fe_word, b: []fe_word) -> none =
        unchecked begin
            for i in usize(0)..<fe_count do
                dst[i] = a[i] +% b[i]
            end for
            fe_reduce(dst)
        end unchecked
    end fe_add
end if
fixed if compiler.word_size == 64 then
    fe_sub: (inout dst: [fe_count]fe_word, a: []fe_word, b: []fe_word) -> none =
        dst[0] = a[0] +% 6755399441055687 -% b[0]
        dst[1] = a[1] +% 6755399441055741 -% b[1]
        dst[2] = a[2] +% 6755399441055741 -% b[2]
        dst[3] = a[3] +% 6755399441055741 -% b[3]
        dst[4] = a[4] +% 6755399441055741 -% b[4]
    end fe_sub
else
    fe_sub: (inout dst: [fe_count]fe_word, a: []fe_word, b: []fe_word) -> none =
        unchecked begin
            dst[0] = a[0] +% ((fe_mask[0] -% 18) << 1) -% b[0]
            for i in usize(1)..<fe_count do
                dst[i] = a[i] +% (fe_mask[i] << 1) -% b[i]
            end for
            fe_reduce(dst)
        end unchecked
    end fe_sub
end if
fixed if compiler.word_size == 64 then
    fe_mul: (inout dst: [fe_count]fe_word, a: []fe_word, b: []fe_word) -> none =
        mut t: [5]u64 = zeroed
        for i in usize(0)..<5 do
            x := a[4 - i]
            y4 := b[4]
            hi4 := (x >> 32) *% (y4 >> 32)
                   +% (((x >> 32) *% (y4 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y4 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y4 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y4 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y4 >> 32)) >> 32)
            lo4 := x *% y4
            upper4 := (hi4 << 13) | (lo4 >> 51)
            fold := (t[4] +% upper4) *% 19
            y3 := b[3]
            hi3 := (x >> 32) *% (y3 >> 32)
                   +% (((x >> 32) *% (y3 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y3 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y3 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y3 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y3 >> 32)) >> 32)
            lo3 := x *% y3
            upper3 := (hi3 << 13) | (lo3 >> 51)
            t[4] = t[3] +% upper3 +% (lo4 & 2251799813685247)
            y2 := b[2]
            hi2 := (x >> 32) *% (y2 >> 32)
                   +% (((x >> 32) *% (y2 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y2 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y2 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y2 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y2 >> 32)) >> 32)
            lo2 := x *% y2
            upper2 := (hi2 << 13) | (lo2 >> 51)
            t[3] = t[2] +% upper2 +% (lo3 & 2251799813685247)
            y1 := b[1]
            hi1 := (x >> 32) *% (y1 >> 32)
                   +% (((x >> 32) *% (y1 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y1 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y1 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y1 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y1 >> 32)) >> 32)
            lo1 := x *% y1
            upper1 := (hi1 << 13) | (lo1 >> 51)
            t[2] = t[1] +% upper1 +% (lo2 & 2251799813685247)
            y0 := b[0]
            hi0 := (x >> 32) *% (y0 >> 32)
                   +% (((x >> 32) *% (y0 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y0 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y0 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y0 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y0 >> 32)) >> 32)
            lo0 := x *% y0
            upper0 := (hi0 << 13) | (lo0 >> 51)
            t[1] = t[0] +% upper0 +% (lo1 & 2251799813685247)
            t[0] = fold +% (lo0 & 2251799813685247)
        end for
        dst = t
        for i in usize(0)..<5 do
            compiler.volatile_store(addr t[i], 0)
        end for
        compiler.compiler_barrier()
        fe_reduce(dst)
    end fe_mul
else
    fe_mul: (inout dst: [fe_count]fe_word, a: []fe_word, b: []fe_word) -> none =
        mut t: [20]u32 = zeroed
        for i in usize(0)..<10 do
            x := a[i] & 8191
            y := a[i] >> 13
            for j in usize(0)..<10 do
                u := b[j] & 8191
                v := b[j] >> 13
                twice := u32(i & j & 1)
                shift := u32((i | j) & 1)
                cross := (x *% v) +% (y *% u)
                low := (x *% u) +% ((cross & 8191) << 13)
                high := (y *% v) +% (cross >> 13)
                t[i + j] = t[i + j] +% (low << twice)
                t[i + j + 1] = t[i + j + 1] +% (high << shift)
            end for
        end for
        mut carry: u32 = 0
        for i in usize(0)..<10 do
            top := t[i + 10] +% carry
            dst[i] = t[i] +% ((top & fe_mask[i]) *% 19)
            carry = top >> (fe_bits - (fe_word(i) & fe_alternate))
        end for
        raw: ptr mut [80]u8 = ptr(usize(addr t))
        mem.zero_explicit(raw.val[0..<80])
        fe_reduce(dst)
    end fe_mul
end if
fe_sq: (inout dst: [fe_count]fe_word, a: []fe_word) -> none =
    fe_mul(dst, a, a)
end fe_sq
fixed if compiler.os == freestanding then
    fe_inv: (inout dst: [fe_count]fe_word, a: []fe_word) -> none =
        mut x: [fe_count]fe_word = zeroed
        mut y: [fe_count]fe_word = zeroed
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
        raw_x: ptr mut [40]u8 = ptr(usize(addr x))
        raw_y: ptr mut [40]u8 = ptr(usize(addr y))
        mem.zero_explicit(raw_x.val[0..<40])
        mem.zero_explicit(raw_y.val[0..<40])
    end fe_inv
else
    fe_inv: (inout dst: [fe_count]fe_word, a: []fe_word) -> none =
        mut scratch: [fe_count]fe_word = zeroed
        mut x: [fe_count]fe_word = zeroed
        mut y: [fe_count]fe_word = zeroed
        mut z: [fe_count]fe_word = zeroed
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
        raw_x: ptr mut [40]u8 = ptr(usize(addr x))
        raw_y: ptr mut [40]u8 = ptr(usize(addr y))
        raw_z: ptr mut [40]u8 = ptr(usize(addr z))
        mem.zero_explicit(raw_x.val[0..<40])
        mem.zero_explicit(raw_y.val[0..<40])
        mem.zero_explicit(raw_z.val[0..<40])
        temp: ptr mut [40]u8 = ptr(usize(addr scratch))
        mem.zero_explicit(temp.val[0..<40])
    end fe_inv
end if
fe_decode: (inout dst: [fe_count]fe_word, bytes: []u8) -> none =
    unchecked begin
        mut packed: fe_word = 0
        mut available: fe_word = 0
        mut at: usize = 0
        for i in usize(0)..<fe_count do
            width := fe_bits - (fe_word(i) & fe_alternate)
            while available < width do
                packed = packed | (fe_word(bytes[at]) << available)
                available = available + 8
                at = at + 1
            end while
            dst[i] = packed & fe_mask[i]
            packed = packed >> width
            available = available - width
        end for
        fe_reduce(dst)
    end unchecked
end fe_decode
fe_encode: (bytes: []mut u8, a: []fe_word) -> none =
    unchecked begin
        mut packed: fe_word = 0
        mut available: fe_word = 0
        mut at: usize = 0
        for i in usize(0)..<fe_count do
            packed = packed | (a[i] << available)
            available = available + fe_bits - (fe_word(i) & fe_alternate)
            while available >= 8 do
                bytes[at] = u8(packed & 255)
                packed = packed >> 8
                available = available - 8
                at = at + 1
            end while
        end for
        bytes[31] = u8(packed & 127)
    end unchecked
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


def fits(term, limit=WORD):
    return f"(and (<= 0 {term}) (< {term} {limit}))"


def widths(n):
    return [51] * 5 if n == 5 else [26, 25] * 5


def wide_product():
    # a,b,c,d are the four unsigned 32-bit-half products, in order
    # low*low, high*low, low*high, high*high. Their separate bounds
    # overapproximate the attainable tuples. The low product wraps.
    half, word, digit = 1 << 32, 1 << 64, 1 << 51
    small, large = 6*(1 << 19)-1, half-1
    return Model("QF_LIA", declarations("abcd") + f"""
(assert {fits('a', large*large+1)})
(assert {fits('b', small*large+1)})
(assert {fits('c', large*small+1)})
(assert {fits('d', small*small+1)})
(define-fun product () Int (+ a (* {half} (+ b c)) (* {word} d)))
(define-fun t () Int (+ b (div a {half})))
(define-fun u () Int (+ (mod t {half}) c))
(define-fun hi () Int (+ d (div t {half}) (div u {half})))
(define-fun lo () Int (mod product {word}))
(define-fun carry () Int (+ (* hi 8192) (div lo {digit})))
""", (
        Obligation("partial sums", f"(and {fits('t', word)} {fits('u', word)} {fits('hi', 36 << 38)})"),
        Obligation("upper word", f"(= hi (div product {word}))"),
        Obligation("disjoint carry pieces", f"(and {fits(f'(div lo {digit})', 8192)} {fits('carry', 36*digit)})"),
        Obligation("radix split", f"(= (+ lo (* {word} hi)) (+ (mod lo {digit}) (* {digit} carry)))"),
    ))


def split():
    # The low and high halves are independent nonnegative integers.
    # Split the cross term at the complement of the low half's width.
    half, cut = 13, 13
    a, b = 1 << half, 1 << cut
    return Model("QF_NIA", declarations("xyuv") + f"""
(define-fun cross () Int (+ (* x v) (* y u)))
(define-fun low () Int (+ (* x u) (* {a} (mod cross {b}))))
(define-fun high () Int (+ (* {a//b} y v) (div cross {b})))
""", (Obligation("partial product identity",
                 f"(= (* (+ x (* {a} y)) (+ u (* {a} v))) (+ low (* {a*b} high)))"),))


def limbs():
    # Keep a negative control for the product bound, now applied to a
    # pair of 26-bit digits before splitting.
    return Model("QF_NIA", declarations("ab") + f"""
(assert {fits('a', 1 << 26)})
(assert {fits('b', 1 << 26)})
""", (
        Obligation("full product", fits("(* a b)", 1 << 52)),
        Obligation("mutated product bound", fits("(* a b)", 1 << 29), "sat"),
    ))


def linear(n):
    # On the wide path either operand can be a sum of two digits
    # (ed_add). The final sum in ed_double adds a first difference
    # to a first sum. The narrow path reduces after each operation.
    w = widths(n)
    wide = n == 5
    scale = 3 if wide else 2
    a, b = ([f"{prefix}{i}" for i in range(n)] for prefix in "ab")
    assumptions = [declarations(a+b)]
    sums, differences, bounds = [], [], []
    for i, bits in enumerate(w):
        r = 1 << bits
        bias = scale * (r - 1 - (18 if i == 0 else 0))
        limit = (2 if wide else 1) * (r-1) + 1
        for digit in (a[i], b[i]):
            assumptions.append(f"(assert {fits(digit, limit)})")
        plus = f"(+ {a[i]} {b[i]})"
        biased = f"(+ {a[i]} {bias})"
        minus = f"(- {biased} {b[i]})"
        sums.append(plus)
        differences.append(minus)
        # 3*(r-1) on the narrow path is also the bound used by columns.
        result_limit = 6*r if wide else 3*(r-1)+1
        bounds.extend((fits(plus, result_limit), fits(biased, result_limit),
                       fits(minus, result_limit)))
        if wide:
            # First difference <= r-1+bias. Add the largest first sum.
            bounds.append(f"(< {r-1+bias+2*(r-1)} {result_limit})")

    def value(digits):
        return total(f"(* {1 << sum(w[:i])} {x})" for i, x in enumerate(digits))

    return Model("QF_LIA", "\n".join(assumptions), (
        Obligation("sum", f"(= {value(sums)} (+ {value(a)} {value(b)}))"),
        Obligation("biased difference",
                   f"(= {value(differences)} (+ (- {value(a)} {value(b)}) {scale*P}))"),
        Obligation("digit bounds", "(and " + " ".join(bounds) + ")"),
    ))


def horner():
    # A row reads five previous columns and five products split at bit
    # 51. The multiple of p is exactly the discarded sixth column.
    r = 1 << 51
    old, low, high = ([f"{prefix}{i}" for i in range(5)] for prefix in ("t", "l", "h"))
    def value(terms):
        return total(f"(* {r**i} {x})" for i, x in enumerate(terms))

    fold = "(+ t4 h4)"
    new = [f"(+ (* 19 {fold}) l0)"] + [f"(+ t{i-1} h{i-1} l{i})" for i in range(1, 5)]
    row = f"(+ (* {r} {value(old)}) {value(low)} (* {r} {value(high)}))"
    # Track upper bounds through exactly five shifts. In particular
    # the contribution folded at step one cannot fold again.
    bounds = [0]*5
    largest = 0
    for _ in range(5):
        bounds = [19*(bounds[4]+36*r-1)+r-1] + [v+37*r-2 for v in bounds[:4]]
        largest = max(largest, *bounds)
    bias = [6755399441055687] + [6755399441055741]*4
    return Model("QF_LIA", declarations(old+low+high), (
        Obligation("Horner step", f"(= {row} (+ {value(new)} (* {P} {fold})))"),
        Obligation("subtraction bias", f"(= {value(bias)} {3*P})"),
        Obligation("two-digit subtrahend", f"(>= {min(bias)} {2*(r-1)})"),
        Obligation("word bounds", f"(< {largest+CARRY} {1 << 64})"),
        Obligation("carry induction", f"(<= {largest+CARRY} {CARRY*r})"),
    ))


def probe():
    # For five digits, carry from the low digit propagates iff the
    # bitwise intersection of the four upper digits is all ones.
    m = (1 << 51) - 1
    return Model("QF_BV", "\n".join(f"(declare-const {x} (_ BitVec 51))" for x in "bcde"), (
        Obligation("carry propagation",
                   f"(= (= (bvand b c d e) (_ bv{m} 51)) "
                   + "(and " + " ".join(f"(= {x} (_ bv{m} 51))" for x in "bcde") + "))"),
    ))


def columns():
    n = 10
    # Propagate inclusive upper bounds through every nonnegative partial
    # sum, checking products before each shift and both column stores.
    # Check the weights independently of the bounds. All t entries are
    # nonnegative, so the upper half alone is below M*M: normalizing it
    # cannot produce a carry at bit 510 (the full product is < M*M).
    w = widths(n)
    radix = [1 << bits for bits in w]
    weights = [1 << sum((w+w)[:i]) for i in range(2*n+1)]
    word = 1 << 32
    half = cut = 13
    base = 1 << 26
    t = [0] * (2*n)
    bounds, identities = [], []
    for i, ri in enumerate(radix):
        for j, rj in enumerate(radix):
            x = u = (1 << half) - 1
            y, v = (ri >> half) - 1, (rj >> half) - 1
            cross = x*v + y*u
            bounds.append(cross)
            low = x*u + (((1 << cut)-1) << half)
            high = y*v + (cross >> cut)
            twice = (i & j & 1)
            shift = ((i | j) & 1)
            k = i+j
            t[k] += low << twice
            t[k+1] += high << shift
            bounds.extend([low, high, t[k], t[k+1]])
            identities.extend([(weights[k] << twice, weights[i]*weights[j]),
                               (weights[k+1] << shift, weights[i]*weights[j]*base)])
    bias = sum(2*(r-1)*weights[i] for i, r in enumerate(radix)) - 36
    identities.append((bias, 2*P))
    carry = 0
    carry_bounds = []
    for i, r in enumerate(radix):
        top = t[n+i] + carry
        bounds.append(top)
        carry = top // r
        folded = t[i] + 19*(r-1)
        largest = max(folded, 3*(r-1)) + CARRY
        bounds.append(largest)
        carry_bounds.append(largest // r)
        identities.append((weights[n+i], weights[i]*(P+19)))
    return Model("QF_LIA", "", (
        Obligation("column weights and bias", "(and " + " ".join(
            f"(= {x} {y})" for x, y in identities) + ")"),
        Obligation("word bounds", f"(< {max(bounds)} {word})"),
        Obligation("carry induction", f"(<= {max(carry_bounds)} {CARRY})"),
    ))


def carry_pass():
    claims = []
    for n in (5, 10):
        w = widths(n)
        d = [f"d{i}" for i in range(n)]
        k = [f"k{i}" for i in range(n+1)]
        def value(terms):
            return total(f"(* {1 << sum(w[:i])} {x})" for i, x in enumerate(terms))
        inputs = value(f"(- (+ {d[i]} (* {1 << w[i]} {k[i+1]})) {k[i]})" for i in range(n))
        claims.append(Obligation(f"telescoping {n} limbs",
                                 f"(= (+ {inputs} k0) (+ {value(d)} (* {M} {k[n]})))"))
    return Model("QF_LIA", declarations(d+k), tuple(claims))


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



def codec(n):
    claims = []
    for decode in (True, False):
        reads = [8]*32 if decode else widths(n)
        writes = widths(n) if decode else [8]*31
        consumed = available = 0
        word_bits = 64 if n == 5 else 32
        packed = f"(_ bv0 {word_bits})"
        output = []
        for read in reads:
            top = consumed + read
            chunk = f"((_ extract {top-1} {consumed}) input)"
            word = f"((_ zero_extend {word_bits-read}) {chunk})"
            packed = f"(bvor {packed} (bvshl {word} (_ bv{available} {word_bits})))"
            consumed = top
            available += read
            if available > word_bits:
                raise ValueError("packing overflow")
            while writes and available >= writes[0]:
                write = writes.pop(0)
                output.append(f"((_ extract {write-1} 0) {packed})")
                packed = f"(bvlshr {packed} (_ bv{write} {word_bits}))"
                available -= write
        if not decode:
            output.append(f"((_ extract 6 0) {packed})")
        if writes or available != (1 if decode else 7):
            raise ValueError("unexpected packing length")
        bits = "(concat #b0 " + " ".join(reversed(output)) + ")"
        claims.append(Obligation("decode" if decode else "encode",
                                 f"(= {bits} (concat #b0 ((_ extract 254 0) input)))"))
    return Model("QF_BV", "(declare-const input (_ BitVec 256))", tuple(claims))


def models(source=SOURCE):
    c = constants(source)
    return (
        ("split51", wide_product()), ("split26", split()), ("limbs", limbs()),
        ("linear51", linear(5)), ("linear26", linear(10)),
        ("columns51", horner()), ("columns26", columns()), ("probe", probe()),
        ("carry", carry_pass()), ("reduction", reduction(c)),
        ("inverse", inverse()), ("codec51", codec(5)), ("codec26", codec(10)),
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
