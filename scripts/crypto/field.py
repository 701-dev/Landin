#!/usr/bin/env python3
"""Prove the mixed-radix Curve25519 arithmetic with the Z3 executable.

Match the Landin text exactly and read its constants into the models.
On the 64-bit path a product accepts five digits each below 6*2^51,
including the unreduced sums and differences in the curve formulas.
The 32-bit path takes and returns weakly reduced digits, each at most
its radix: 2^26 for even limbs, 2^25 for odd ones. Its unrolled blocks
come from scripts/crypto/field_text.py; their digests are pinned here,
and the rows' composition is read from their statements before the
generator renames each step's temporaries to one reused name.

The proof composes exact integer identities with bounds on every
intermediate of the wrapping operations. It assumes Landin semantics,
valid pointers and either identical or disjoint arrays. The inverse
check proves the exponent, taking primality and Fermat's theorem as
given. No code generation is modeled.
"""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from . import field_text
    from .limb_math import Model, Obligation, check_model
else:
    import field_text
    from limb_math import Model, Obligation, check_model


SOURCE = Path(__file__).resolve().parents[2] / "core/curve25519/field.ldn"
M = 1 << 255
P = M - 19
WORD = 1 << 32
B = 1 << 25  # smallest radix in either representation
CARRY = 4096  # common induction bound for every carry pass
RADIX = [1 << w for w in field_text.W]

# The generated blocks the models below were written for. A changed
# block fails the source match until its model is reviewed and this
# table updated.
DIGESTS = {
    "CARRY_MASKED": "96c21979f8eb5205",
    "ADD": "2da4d668ee9498bb",
    "SUB_MASKED": "852c8aaa6abdfcb2",
    "FOLD_WIDE_MASKED": "c26f0513ba2da270",
    "SETUP_WIDE_MUL": "3430c368809c78e2",
    "SETUP_WIDE_SQ": "9e23c8b9884d5416",
    "ROW_WIDE": "6ac92dbc10d12c91",
    "ROW_WIDE_HIGH": "9735346f19ad97ba",
    "FOLD_HALVES": "42722361d6ce2a6b",
    "ROW_HALVES": "0c7c57baaf042846",
    "ROW_HALVES_HIGH": "c98d3f3e4b46006a",
    "SMALL_MASKED": "91d7f6630c70390d",
}


# Match the entire arithmetic section, including the read/write order,
# scratch initialization, and fixed inversion schedule. Fail closed
# on changes to the loop structure or operators. A line @NAME@ stands
# for field_text.PARTS[NAME]. Capture decimal operands whose values
# matter to the identities and range checks below.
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
    fe_add: (inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, b: ptr [fe_count]fe_word) -> none =
        dst[0] = a.val[0] +% b.val[0]
        dst[1] = a.val[1] +% b.val[1]
        dst[2] = a.val[2] +% b.val[2]
        dst[3] = a.val[3] +% b.val[3]
        dst[4] = a.val[4] +% b.val[4]
    end fe_add
else
    fe_carry: (inout dst: [fe_count]fe_word) -> none =
        @CARRY_MASKED@
    end fe_carry
    fe_add: (inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, b: ptr [fe_count]fe_word) -> none =
        unchecked begin
            @ADD@
        end unchecked
        fe_carry(dst)
    end fe_add
end if
fixed if compiler.word_size == 64 then
    fe_sub: (inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, b: ptr [fe_count]fe_word) -> none =
        dst[0] = a.val[0] +% 6755399441055687 -% b.val[0]
        dst[1] = a.val[1] +% 6755399441055741 -% b.val[1]
        dst[2] = a.val[2] +% 6755399441055741 -% b.val[2]
        dst[3] = a.val[3] +% 6755399441055741 -% b.val[3]
        dst[4] = a.val[4] +% 6755399441055741 -% b.val[4]
    end fe_sub
else
    fe_sub: (inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, b: ptr [fe_count]fe_word) -> none =
        unchecked begin
            @SUB_MASKED@
        end unchecked
        fe_carry(dst)
    end fe_sub
end if
fixed if compiler.word_size == 64 then
    fe_wide: type = struct
        t: [5]u64
    end fe_wide
    fe_mul: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, b: ptr [fe_count]fe_word) -> none =
        w.t = zeroed
        for i in usize(0)..<5 do
            x := a.val[4 - i]
            y4 := b.val[4]
            hi4 := (x >> 32) *% (y4 >> 32)
                   +% (((x >> 32) *% (y4 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y4 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y4 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y4 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y4 >> 32)) >> 32)
            lo4 := x *% y4
            upper4 := (hi4 << 13) | (lo4 >> 51)
            fold := (w.t[4] +% upper4) *% 19
            y3 := b.val[3]
            hi3 := (x >> 32) *% (y3 >> 32)
                   +% (((x >> 32) *% (y3 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y3 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y3 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y3 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y3 >> 32)) >> 32)
            lo3 := x *% y3
            upper3 := (hi3 << 13) | (lo3 >> 51)
            w.t[4] = w.t[3] +% upper3 +% (lo4 & 2251799813685247)
            y2 := b.val[2]
            hi2 := (x >> 32) *% (y2 >> 32)
                   +% (((x >> 32) *% (y2 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y2 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y2 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y2 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y2 >> 32)) >> 32)
            lo2 := x *% y2
            upper2 := (hi2 << 13) | (lo2 >> 51)
            w.t[3] = w.t[2] +% upper2 +% (lo3 & 2251799813685247)
            y1 := b.val[1]
            hi1 := (x >> 32) *% (y1 >> 32)
                   +% (((x >> 32) *% (y1 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y1 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y1 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y1 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y1 >> 32)) >> 32)
            lo1 := x *% y1
            upper1 := (hi1 << 13) | (lo1 >> 51)
            w.t[2] = w.t[1] +% upper1 +% (lo2 & 2251799813685247)
            y0 := b.val[0]
            hi0 := (x >> 32) *% (y0 >> 32)
                   +% (((x >> 32) *% (y0 & 0xffffffff)
                        +% (((x & 0xffffffff) *% (y0 & 0xffffffff)) >> 32)) >> 32)
                   +% (((((x >> 32) *% (y0 & 0xffffffff)
                          +% (((x & 0xffffffff) *% (y0 & 0xffffffff)) >> 32))
                         & 0xffffffff)
                        +% (x & 0xffffffff) *% (y0 >> 32)) >> 32)
            lo0 := x *% y0
            upper0 := (hi0 << 13) | (lo0 >> 51)
            w.t[1] = w.t[0] +% upper0 +% (lo1 & 2251799813685247)
            w.t[0] = fold +% (lo0 & 2251799813685247)
        end for
        dst = w.t
        fe_reduce(dst)
    end fe_mul
    fe_sq: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word) -> none =
        fe_mul(w, dst, a, a)
    end fe_sq
elsif compiler.arch == rv32 then
    fe_wide: type = struct
        b: [15]u32
        t: [40]u32
    end fe_wide
    fe_fold: (inout dst: [fe_count]fe_word, inout w: fe_wide) -> none =
        unchecked begin
            @FOLD_WIDE_MASKED@
        end unchecked
        fe_carry(dst)
    end fe_fold
    fe_rows: (inout w: fe_wide, a: ptr [fe_count]fe_word, count: usize) -> none =
        for i in usize(0)..<count do
            row: ptr mut [20]u32 = ptr(usize(addr w.t[i << 1]))
            x := a.val[i]
            xm := x *% (u32(i & 1) +% 1)
            unchecked begin
                @ROW_WIDE@
            end unchecked
        end for
    end fe_rows
    fe_mul: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, b: ptr [fe_count]fe_word) -> none =
        unchecked begin
            @SETUP_WIDE_MUL@
        end unchecked
        fe_rows(w, a, 10)
        fe_fold(dst, w)
    end fe_mul
    fe_sq_rows: (inout w: fe_wide, a: ptr [fe_count]fe_word) -> none =
        unchecked begin
            @SETUP_WIDE_SQ@
        end unchecked
        fe_rows(w, a, 5)
        unchecked begin
            for i in usize(5)..<10 do
                row: ptr mut [10]u32 = ptr(usize(addr w.t[(i + 5) << 1]))
                x := a.val[i]
                xm := x *% (u32(i & 1) +% 1)
                @ROW_WIDE_HIGH@
            end for
        end unchecked
    end fe_sq_rows
    fe_sq: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word) -> none =
        fe_sq_rows(w, a)
        fe_fold(dst, w)
    end fe_sq
else
    fe_wide: type = struct
        u: [15]u32
        t: [21]u32
    end fe_wide
    fe_fold: (inout dst: [fe_count]fe_word, inout w: fe_wide) -> none =
        unchecked begin
            @FOLD_HALVES@
        end unchecked
        fe_carry(dst)
    end fe_fold
    fe_mul: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, b: ptr [fe_count]fe_word) -> none =
        unchecked begin
            for j in usize(0)..<10 do
                w.u[j] = (b.val[j] & 8191) | ((b.val[j] >> 13) << 16)
                w.t[j] = 0
            end for
            for i in usize(0)..<10 do
                row: ptr mut [11]u32 = ptr(usize(addr w.t[i]))
                x := a.val[i] & 8191
                y := a.val[i] >> 13
                m := u32(i & 1) +% 1
                @ROW_HALVES@
            end for
        end unchecked
        fe_fold(dst, w)
    end fe_mul
    fe_sq_rows: (inout w: fe_wide, a: ptr [fe_count]fe_word) -> none =
        unchecked begin
            for j in usize(0)..<5 do
                w.u[j] = (a.val[j] & 8191) | ((a.val[j] >> 13) << 16)
                w.u[j + 5] = ((a.val[j + 5] & 8191) << 1) | ((a.val[j + 5] >> 13) << 17)
                w.u[j + 10] = (a.val[j + 5] & 8191) | ((a.val[j + 5] >> 13) << 16)
                w.t[j] = 0
                w.t[j + 5] = 0
            end for
            for i in usize(0)..<5 do
                row: ptr mut [11]u32 = ptr(usize(addr w.t[i]))
                x := a.val[i] & 8191
                y := a.val[i] >> 13
                m := u32(i & 1) +% 1
                @ROW_HALVES@
            end for
            for i in usize(5)..<10 do
                row: ptr mut [6]u32 = ptr(usize(addr w.t[i + 5]))
                x := a.val[i] & 8191
                y := a.val[i] >> 13
                m := u32(i & 1) +% 1
                @ROW_HALVES_HIGH@
            end for
        end unchecked
    end fe_sq_rows
    fe_sq: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word) -> none =
        fe_sq_rows(w, a)
        fe_fold(dst, w)
    end fe_sq
end if
fe_wipe: (inout w: fe_wide) -> none =
    fe_erase(usize(addr w), sizeof fe_wide)
end fe_wipe
fe_erase: (start: usize, size: usize) -> none =
    first: ptr mut [1]u8 = ptr(start)
    mut bytes := first.val[0..<1]
    unchecked begin
        bytes = bytes[0..<size]
    end unchecked
    mem.zero_explicit(bytes)
end fe_erase
fixed if compiler.word_size == 64 then
    fe_mul_small: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, c: u32) -> none =
        mut k: [fe_count]fe_word = zeroed
        k[0] = fe_word(c)
        fe_mul(w, dst, a, addr k)
    end fe_mul_small
else
    fe_mul_small: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word, c: u32) -> none =
        unchecked begin
            @SMALL_MASKED@
        end unchecked
        fe_carry(dst)
    end fe_mul_small
end if
fixed if compiler.os == freestanding then
    fe_inv: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word) -> none =
        mut x: [fe_count]fe_word = zeroed
        mut y: [fe_count]fe_word = zeroed
        fe_sq(w, x, a)
        for i in usize(0)..<249 do
            fe_mul(w, y, addr x, a)
            fe_sq(w, x, addr y)
        end for
        fe_sq(w, y, addr x)
        fe_mul(w, x, addr y, a)
        fe_sq(w, y, addr x)
        fe_sq(w, x, addr y)
        fe_mul(w, y, addr x, a)
        fe_sq(w, x, addr y)
        fe_mul(w, dst, addr x, a)
        raw_x: ptr mut [40]u8 = ptr(usize(addr x))
        raw_y: ptr mut [40]u8 = ptr(usize(addr y))
        mem.zero_explicit(raw_x.val[0..<40])
        mem.zero_explicit(raw_y.val[0..<40])
    end fe_inv
else
    fe_inv: (inout w: fe_wide, inout dst: [fe_count]fe_word, a: ptr [fe_count]fe_word) -> none =
        mut scratch: [fe_count]fe_word = zeroed
        mut x: [fe_count]fe_word = zeroed
        mut y: [fe_count]fe_word = zeroed
        mut z: [fe_count]fe_word = zeroed
        fe_sq(w, x, a)
        fe_sq(w, y, addr x)
        fe_sq(w, z, addr y)
        fe_mul(w, y, addr z, a)
        fe_mul(w, z, addr x, addr y)
        fe_sq(w, x, addr z)
        fe_mul(w, scratch, addr x, addr y)
        fe_sq(w, x, addr scratch)
        for i in usize(0)..<2 do
            fe_sq(w, dst, addr x)
            fe_sq(w, x, addr dst)
        end for
        fe_mul(w, y, addr x, addr scratch)
        fe_sq(w, scratch, addr y)
        fe_sq(w, dst, addr scratch)
        for i in usize(0)..<4 do
            fe_sq(w, scratch, addr dst)
            fe_sq(w, dst, addr scratch)
        end for
        fe_mul(w, x, addr dst, addr y)
        fe_sq(w, scratch, addr x)
        fe_sq(w, dst, addr scratch)
        for i in usize(0)..<9 do
            fe_sq(w, scratch, addr dst)
            fe_sq(w, dst, addr scratch)
        end for
        fe_mul(w, scratch, addr dst, addr x)
        fe_sq(w, x, addr scratch)
        fe_sq(w, dst, addr x)
        for i in usize(0)..<4 do
            fe_sq(w, x, addr dst)
            fe_sq(w, dst, addr x)
        end for
        fe_mul(w, x, addr dst, addr y)
        fe_sq(w, y, addr x)
        fe_sq(w, dst, addr y)
        for i in usize(0)..<24 do
            fe_sq(w, y, addr dst)
            fe_sq(w, dst, addr y)
        end for
        fe_mul(w, scratch, addr dst, addr x)
        fe_sq(w, y, addr scratch)
        fe_sq(w, dst, addr y)
        for i in usize(0)..<49 do
            fe_sq(w, y, addr dst)
            fe_sq(w, dst, addr y)
        end for
        fe_mul(w, y, addr dst, addr scratch)
        fe_sq(w, scratch, addr y)
        fe_sq(w, dst, addr scratch)
        for i in usize(0)..<24 do
            fe_sq(w, scratch, addr dst)
            fe_sq(w, dst, addr scratch)
        end for
        fe_mul(w, scratch, addr dst, addr x)
        fe_sq(w, y, addr scratch)
        for i in usize(0)..<2 do
            fe_sq(w, x, addr y)
            fe_sq(w, y, addr x)
        end for
        fe_mul(w, dst, addr y, addr z)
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
fe_encode: (bytes: []mut u8, a: ptr [fe_count]fe_word) -> none =
    mut c: [fe_count]fe_word = zeroed
    unchecked begin
        c = a.val
        fe_reduce(c)
        mut packed: fe_word = 0
        mut available: fe_word = 0
        mut at: usize = 0
        for i in usize(0)..<fe_count do
            packed = packed | (c[i] << available)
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
    raw: ptr mut [40]u8 = ptr(usize(addr c))
    mem.zero_explicit(raw.val[0..<40])
end fe_encode
"""


def renamed(stmts):
    """Whether reuse() of these statements keeps every value.

    Each use of nameN must read nameN's latest definition, so no other
    nameM is defined between the two; a reused name must not already
    be a name of the block.
    """
    bases = {m[1] for st in stmts if (m := re.match(r"([a-z]+)\d+ := ", st))}
    plain = {m[1] for st in stmts for m in re.finditer(r"\b([a-z_]+)\b(?!\d)", st)}
    if bases & plain:
        return False
    live = {}
    for st in stmts:
        definition = re.match(r"([a-z]+)(\d+) := (.*)$", st)
        used = st if not definition else definition[3]
        for base, index in re.findall(r"\b([a-z]+)(\d+)\b", used):
            if base in bases and live.get(base) != index:
                return False
        if definition:
            live[definition[1]] = definition[2]
    return True


def digest(name):
    return hashlib.sha256("\n".join(field_text.PARTS[name]).encode()).hexdigest()[:16]


def constants(path):
    changed = sorted(name for name in field_text.PARTS if digest(name) != DIGESTS.get(name))
    if changed or set(DIGESTS) != set(field_text.PARTS):
        raise ValueError(f"generated blocks {changed or sorted(DIGESTS)} changed,"
                         " review the SMT translation")
    for name in field_text.REUSED:
        if not renamed(field_text.RAW[name]) or \
                field_text.PARTS[name] != field_text.reuse(field_text.RAW[name]):
            raise ValueError(f"{name}: reused temporaries change a value")
    source = re.sub(r"--[^\n]*", "", path.read_text())
    expected = " ".join(field_text.expand_markers(ARITHMETIC).split())
    pattern = re.sub(r"@([a-z]\w*)", r"(?P<\1>[0-9]+)", re.escape(expected))
    match = re.fullmatch(pattern, " ".join(source.split()))
    if not match:
        raise ValueError(f"{path}: arithmetic changed, review the SMT translation")
    return {key: int(value) for key, value in match.groupdict().items()}


def declarations(names):
    return "\n".join(f"(declare-const {name} Int)" for name in names)


def total(terms):
    terms = list(terms)
    return "(+ " + " ".join(terms) + ")" if len(terms) > 1 else terms[0]


def fits(term, limit=WORD):
    return f"(and (<= 0 {term}) (< {term} {limit}))"


def within(term, low, high):
    return f"(and (<= {low} {term}) (<= {term} {high}))"


def every(claims):
    return "(and " + " ".join(claims) + ")"


def widths(n):
    return [51] * 5 if n == 5 else list(field_text.W)


def weight(k):
    """2^ceil(25.5 k), the weight of 32-bit limb or column k."""
    return 1 << ((51 * k + 1) // 2)


def weighted(terms):
    return total(f"(* {weight(k)} {x})" for k, x in enumerate(terms))


def wide_product(half_bits=32):
    """The high word from four products of halves, and its radix split.

    a, b, c, d are the four unsigned half products, in order
    low*low, high*low, low*high, high*high. Their separate bounds
    overapproximate the attainable tuples. The low product wraps.
    With 32-bit halves (the 64-bit path) the digits' high halves are
    below 6*2^19 and the product is split at bit 51; with 16-bit halves
    (RV32's rows) the operands are any two words; the low word is the
    wrapping product itself.
    """
    half = 1 << half_bits
    word = half * half
    large = half - 1
    small = 6*(1 << 19)-1 if half_bits == 32 else large
    obligations = [
        Obligation("partial sums", f"(and {fits('t', word)} {fits('u', word)} {fits('hi', word)})"),
        Obligation("upper word", f"(= hi (div product {word}))"),
    ]
    extra = ""
    if half_bits == 32:
        digit = 1 << 51
        extra = f"""
(define-fun carry () Int (+ (* hi 8192) (div lo {digit})))"""
        obligations[0] = Obligation(
            "partial sums", f"(and {fits('t', word)} {fits('u', word)} {fits('hi', 36 << 38)})")
        obligations += [
            Obligation("disjoint carry pieces", f"(and {fits(f'(div lo {digit})', 8192)} {fits('carry', 36*digit)})"),
            Obligation("radix split", f"(= (+ lo (* {word} hi)) (+ (mod lo {digit}) (* {digit} carry)))"),
        ]
    return Model("QF_LIA", declarations("abcd") + f"""
(assert {fits('a', large*large+1)})
(assert {fits('b', small*large+1)})
(assert {fits('c', large*small+1)})
(assert {fits('d', small*small+1)})
(define-fun product () Int (+ a (* {half} (+ b c)) (* {word} d)))
(define-fun t () Int (+ b (div a {half})))
(define-fun u () Int (+ (mod t {half}) c))
(define-fun hi () Int (+ d (div t {half}) (div u {half})))
(define-fun lo () Int (mod product {word})){extra}
""", tuple(obligations))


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


def words():
    """The bit operations of the 32-bit path, on 32-bit vectors.

    The halves rows pack a digit's 13-bit halves, doubled in squaring,
    as low | high << 16 and take them apart again. RV32's rows take a
    sum's carry from an unsigned comparison, and its fold reads a
    column's quotient by its radix from both words.
    """
    bv = "(_ BitVec 32)"
    def c(n):
        return f"(_ bv{n} 32)"
    def pack(doubled):
        low = f"(bvand a {c(8191)})"
        high = f"(bvlshr a {c(13)})"
        if doubled:
            word = f"(bvor (bvshl {low} {c(1)}) (bvshl {high} {c(17)}))"
            low, high = f"(bvmul {c(2)} {low})", f"(bvmul {c(2)} {high})"
        else:
            word = f"(bvor {low} (bvshl {high} {c(16)}))"
        return (f"(and (= (bvlshr (bvshl {word} {c(16)}) {c(16)}) {low})"
                f" (= (bvlshr {word} {c(16)}) {high}))")
    claims = [Obligation("packed halves", pack(False)),
              Obligation("packed doubled halves", pack(True)),
              Obligation("doubled digit", f"(= (bvshl a {c(1)}) (bvmul {c(2)} a))"),
              Obligation("comparison carry is the add's",
                         "(= (ite (bvult (bvadd lo l) l) #b1 #b0) ((_ extract 32 32)"
                         " (bvadd ((_ zero_extend 1) lo) ((_ zero_extend 1) l))))")]
    for w in (25, 26):
        full = "(concat hi lo)"
        q = f"(bvlshr {full} (_ bv{w} 64))"
        claims.append(Obligation(
            f"quotient by 2^{w}",
            f"(=> (bvult hi {c(1 << w)}) (and (= ((_ extract 63 32) {q}) {c(0)})"
            f" (= ((_ extract 31 0) {q}) (bvor (bvlshr lo {c(w)}) (bvshl hi {c(32 - w)})))"
            f" (= ((_ extract {w - 1} 0) {full}) ((_ extract {w - 1} 0) (bvand lo {c((1 << w) - 1)})))))"))
    return Model("QF_BV", f"""
(declare-const a {bv})
(declare-const lo {bv})
(declare-const hi {bv})
(declare-const l {bv})
(assert (bvule a {c(1 << 26)}))
""", tuple(claims))


def linear():
    # On the wide path either operand can be a sum of two digits
    # (ed_add). The final sum in ed_double adds a first difference
    # to a first sum.
    n = 5
    w = widths(n)
    a, b = ([f"{prefix}{i}" for i in range(n)] for prefix in "ab")
    assumptions = [declarations(a+b)]
    sums, differences, bounds = [], [], []
    for i, bits in enumerate(w):
        r = 1 << bits
        bias = 3 * (r - 1 - (18 if i == 0 else 0))
        limit = 2 * (r-1) + 1
        for digit in (a[i], b[i]):
            assumptions.append(f"(assert {fits(digit, limit)})")
        plus = f"(+ {a[i]} {b[i]})"
        biased = f"(+ {a[i]} {bias})"
        minus = f"(- {biased} {b[i]})"
        sums.append(plus)
        differences.append(minus)
        result_limit = 6*r
        bounds.extend((fits(plus, result_limit), fits(biased, result_limit),
                       fits(minus, result_limit)))
        # First difference <= r-1+bias. Add the largest first sum.
        bounds.append(f"(< {r-1+bias+2*(r-1)} {result_limit})")

    def value(digits):
        return total(f"(* {1 << sum(w[:i])} {x})" for i, x in enumerate(digits))

    return Model("QF_LIA", "\n".join(assumptions), (
        Obligation("sum", f"(= {value(sums)} (+ {value(a)} {value(b)}))"),
        Obligation("biased difference",
                   f"(= {value(differences)} (+ (- {value(a)} {value(b)}) {3*P}))"),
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


def linear32():
    """fe_add and fe_sub's limbs before their carry pass."""
    a, b = ([f"{prefix}{i}" for i in range(10)] for prefix in "ab")
    bias = field_text.BIAS
    assumptions = [declarations(a + b)]
    for i, r in enumerate(RADIX):
        assumptions += [f"(assert {within(a[i], 0, r)})", f"(assert {within(b[i], 0, r)})"]
    sums = [f"(+ {a[i]} {b[i]})" for i in range(10)]
    biased = [f"(+ {a[i]} {bias[i]})" for i in range(10)]
    differences = [f"(- {biased[i]} {b[i]})" for i in range(10)]
    return Model("QF_LIA", "\n".join(assumptions), (
        Obligation("sum", f"(= {weighted(sums)} (+ {weighted(a)} {weighted(b)}))"),
        Obligation("bias is 2p", f"(= {weighted(bias)} {2*P})"),
        Obligation("biased difference",
                   f"(= {weighted(differences)} (+ (- {weighted(a)} {weighted(b)}) {2*P}))"),
        Obligation("sums within twice the radix",
                   every(within(s, 0, 2*r) for s, r in zip(sums, RADIX))),
        Obligation("differences nonnegative, within three radixes",
                   every(f"(and {within(d, 0, 3*r - 2)} {fits(x)})"
                         for d, x, r in zip(differences, biased, RADIX))),
    ))


# Where each row reads its digits: w.u[k] or w.b[k] holds digit
# (index, multiple), as the template's set-up loops and blocks write it.
def _pairs(squaring):
    if not squaring:
        return {k: (k, 1) for k in range(10)}
    table = {j: (j, 1) for j in range(5)}
    table.update({j + 5: (j + 5, 2) for j in range(5)})
    table.update({j + 10: (j + 5, 1) for j in range(5)})
    return table


def _halves_row(statements, count):
    """Each column's digit slot, low and high factors, and the reads."""
    lines = iter(statements)
    def take(pattern):
        line = next(lines)
        match = re.fullmatch(pattern, line)
        if not match:
            raise ValueError(f"halves row: unexpected statement {line!r}")
        return match
    take(r"mut carry: u32 = row\.val\[0\]")
    reads, columns = [0], []
    for j in range(count):
        slot = int(take(rf"pk{j} := w\.u\[(\d+)\]")[1])
        take(rf"bl{j} := \(pk{j} << 16\) >> 16")
        take(rf"bh{j} := pk{j} >> 16")
        take(rf"cross{j} := x \*% bh{j} \+% y \*% bl{j}")
        take(rf"low{j} := x \*% bl{j} \+% \(\(cross{j} & 8191\) << 13\)")
        take(rf"high{j} := y \*% bh{j} \+% \(cross{j} >> 13\)")
        low = take(rf"row\.val\[{j}\] = carry \+% low{j}( \*% m)?")
        high = take(rf"carry = (row\.val\[{j + 1}\] \+% )?(\(high{j} << 1\)|high{j} \*% m)")
        if high[1]:
            reads.append(j + 1)
        columns.append((slot, "m" if low[1] else 1, 2 if "<<" in high[2] else "m"))
    take(rf"row\.val\[{count}\] = carry")
    if next(lines, None) is not None:
        raise ValueError("halves row: trailing statements")
    return columns, reads


def _wide_row(statements, count):
    lines = iter(statements)
    def take(pattern):
        line = next(lines)
        match = re.fullmatch(pattern, line)
        if not match:
            raise ValueError(f"wide row: unexpected statement {line!r}")
        return match
    reads, columns = [], []
    for j in range(count):
        slot = int(take(rf"y{j} := w\.b\[(\d+)\]")[1])
        x = take(rf"q{j} := \((xm?) >> 16\) \*% \(y{j} & 0xffff\) \+% \(\(\((xm?) & 0xffff\)"
                 rf" \*% \(y{j} & 0xffff\)\) >> 16\)")
        y = take(rf"r{j} := \(q{j} & 0xffff\) \+% \((xm?) & 0xffff\) \*% \(y{j} >> 16\)")
        z = take(rf"h{j} := \((xm?) >> 16\) \*% \(y{j} >> 16\) \+% \(q{j} >> 16\) \+% \(r{j} >> 16\)")
        v = take(rf"l{j} := (xm?) \*% y{j}")
        names = {x[1], x[2], y[1], z[1], v[1]}
        if len(names) != 1:
            raise ValueError(f"wide row: column {j} mixes operands {sorted(names)}")
        lo, hi = 2 * j, 2 * j + 1
        if j == count - 1:
            take(rf"row\.val\[{lo}\] = l{j}")
            take(rf"row\.val\[{hi}\] = h{j}")
        else:
            take(rf"s{j} := row\.val\[{lo}\] \+% l{j}")
            take(rf"row\.val\[{hi}\] = row\.val\[{hi}\] \+% h{j} \+% u32\(s{j} < l{j}\)")
            take(rf"row\.val\[{lo}\] = s{j}")
            reads.append(j)
        columns.append((slot, "m" if names == {"xm"} else 1))
    if next(lines, None) is not None:
        raise ValueError("wide row: trailing statements")
    return columns, reads


def _rows(wide):
    """(row digit, first column, columns, reads) for fe_mul and fe_sq.

    The template's loops: fe_mul's ten rows start at column i; fe_sq's
    rows 0 to 4 take all ten slots from column i, and rows 5 to 9 the
    five slots from 10 at column i + 5.
    """
    parse = _wide_row if wide else _halves_row
    full = parse(field_text.RAW["ROW_WIDE" if wide else "ROW_HALVES"], 10)
    high = parse(field_text.RAW["ROW_WIDE_HIGH" if wide else "ROW_HALVES_HIGH"], 5)
    return {
        "product": [(i, i, *full) for i in range(10)],
        "square": [(i, i, *full) for i in range(5)] + [(i, i + 5, *high) for i in range(5, 10)],
    }


def columns(wide):
    """Every pair's column and factor, column bounds and initialization.

    A halves pair adds its low product times the low factor at its
    column and its high product times the high factor at the next; the
    pair's value is low + 2^26 high. A wide pair adds the whole product
    times its factor at its column. Every pair of digits is counted
    once (a product) or once per unordered pair, doubled off the
    diagonal (a square); each pair's weight is its digits' weight.
    A column is read only after the set-up zeroed it or an earlier row
    wrote it, and a row's last column, written rather than added, was
    written by no earlier row.
    """
    claims, identities, bounds = [], [], []
    for kind, rows in _rows(wide).items():
        if wide:
            # Columns whose two words the generated set-up zeroes.
            setup = field_text.PARTS["SETUP_WIDE_SQ" if kind == "square" else "SETUP_WIDE_MUL"]
            words = {int(m[1]) for line in setup if (m := re.fullmatch(r"w\.t\[(\d+)\] = 0", line))}
            zeroed = {k for k in range(20) if {2 * k, 2 * k + 1} <= words}
        else:
            # The template's set-up loops zero columns 0 to 9.
            zeroed = set(range(10))
        slots = _pairs(kind == "square")
        written = set(zeroed)
        limit = [0] * 20
        count = {}
        for digit, start, row, reads in rows:
            m = (digit & 1) + 1
            for j in reads:
                if start + j not in written:
                    raise ValueError(f"{kind}: row {digit} reads column {start + j} before a write")
            touched = range(start, start + len(row) + (0 if wide else 1))
            for k in touched:
                if k - start not in reads and k in written:
                    raise ValueError(f"{kind}: row {digit} overwrites column {k}")
                written.add(k)
            for j, entry in enumerate(row):
                other, multiple = slots[entry[0]]
                key = tuple(sorted((digit, other))) if kind == "square" else (digit, other)
                count[key] = count.get(key, 0) + multiple
                k = start + j
                product = weight(digit) * weight(other)
                if wide:
                    factor = m if entry[1] == "m" else 1
                    identities.append((weight(k) * factor, product))
                    x = RADIX[digit % 10] * factor
                    y = RADIX[other % 10] * multiple
                    bounds += [x, y]
                    limit[k] += x * y
                else:
                    low_factor = m if entry[1] == "m" else 1
                    high_factor = m if entry[2] == "m" else 2
                    identities += [(weight(k) * low_factor, product),
                                   (weight(k + 1) * high_factor, product << 26)]
                    x, y = 8191, RADIX[digit % 10] >> 13
                    u, v = 8191 * multiple, (RADIX[other % 10] >> 13) * multiple
                    cross = x * v + y * u
                    low = x * u + 8191 * 8192
                    high = y * v + (cross >> 13)
                    bounds += [u + (v << 16), cross, low, high, low * low_factor, high * high_factor]
                    limit[k] += low * low_factor
                    limit[k + 1] += high * high_factor
        expected = ({(i, j): 1 for i in range(10) for j in range(10)} if kind == "product" else
                    {(i, j): 1 if i == j else 2 for i in range(10) for j in range(i, 10)})
        if count != expected:
            raise ValueError(f"{kind}: the rows do not count every pair of digits once")
        if wide:
            if limit[19]:
                raise ValueError(f"{kind}: a row writes column 19, which the fold ignores")
            claims.append(Obligation(
                f"{kind} columns below 2^32 times their radix",
                every(f"(< {limit[k]} {WORD * RADIX[k % 10]})" for k in range(19))))
        else:
            claims.append(Obligation(f"{kind} columns fit a word",
                                     every(f"(< {x} {WORD})" for x in limit)))
        LIMITS[(wide, kind)] = limit
    claims.insert(0, Obligation("pair weights", every(f"(= {x} {y})" for x, y in identities)))
    claims.insert(1, Obligation("operands and partial products fit a word",
                                every(f"(< {x} {WORD})" for x in bounds)))
    return Model("QF_LIA", "", tuple(claims))


# Column bounds of each product, filled by columns() for the folds.
LIMITS = {}


def _chain(prefix, inputs, start=None):
    """A carry pass over ten limbs as linear constraints.

    inputs[i] plus carry c_i equals digit d_i plus radix times c_{i+1},
    the digit below its radix: exactly the mask and shift of the code.
    """
    lines = []
    carry = start or "0"
    carries = [carry]
    for i, r in enumerate(RADIX):
        d, c = f"{prefix}d{i}", f"{prefix}c{i + 1}"
        lines += [f"(declare-const {d} Int)", f"(declare-const {c} Int)",
                  f"(assert {fits(d, r)})", f"(assert (<= 0 {c}))",
                  f"(assert (= (+ {inputs[i]} {carries[-1]}) (+ {d} (* {r} {c}))))"]
        carries.append(c)
    return lines, carries


def _pass_limits(limits, start=0):
    """Largest digit and carry of a carry pass over these limits."""
    carry, digits, carries = start, [], [start]
    for limit, r in zip(limits, RADIX):
        total = limit + carry
        digits.append(min(r - 1, total))
        carry = total // r
        carries.append(carry)
    return digits, carries


def fold(wide):
    """fe_fold: columns to ten limbs, congruent modulo p, and bounds.

    The halves fold adds column 10 + i, normalized by a carry pass,
    times 19 = 2^255 - p to column i; the pass's last carry has weight
    2^510 = 361 modulo p. The wide fold first splits each column at its
    radix, so the low digit stays and the quotient (the fold's word
    lemma) joins the next column; columns 10 to 18 then fold the same
    way, and column 18's quotient alone is column 19.
    """
    worst = [max(LIMITS[(wide, kind)][k] for kind in ("product", "square")) for k in range(20)]
    lines, claims = [], []
    if wide:
        cols = [f"k{k}" for k in range(19)]
        lines.append(declarations(cols + [f"r{k}" for k in range(19)] + [f"q{k}" for k in range(19)]))
        qmax = []
        for k in range(19):
            r = RADIX[k % 10]
            lines += [f"(assert {within(cols[k], 0, worst[k])})",
                      f"(assert {fits(f'r{k}', r)})", f"(assert (<= 0 q{k}))",
                      f"(assert (= {cols[k]} (+ r{k} (* {r} q{k}))))"]
            qmax.append(worst[k] // r)
        first = [f"(+ r{k} q{k - 1})" if k else "r0" for k in range(10)]
        tops = [f"(+ r{10 + i} q{9 + i})" for i in range(9)] + ["q18"]
        first_limit = [RADIX[k] - 1 + (qmax[k - 1] if k else 0) for k in range(10)]
        top_limit = [RADIX[i] - 1 + qmax[9 + i] for i in range(9)] + [qmax[18]]
        value = weighted(cols)
        claims.append(Obligation("quotients and split limbs fit a word",
                                 every([f"(< q{k} {WORD})" for k in range(19)]
                                       + [f"(< {x} {WORD})" for x in first])))
        claims.append(Obligation("each column below 2^32 times its radix",
                                 every(f"(< {cols[k]} {WORD * RADIX[k % 10]})" for k in range(19))))
    else:
        cols = [f"k{k}" for k in range(20)]
        lines.append(declarations(cols))
        lines += [f"(assert {within(cols[k], 0, worst[k])})" for k in range(20)]
        first = cols[:10]
        tops = cols[10:]
        first_limit = worst[:10]
        top_limit = worst[10:]
        value = weighted(cols)
    chain, carries = _chain("f", tops)
    lines += chain
    digits, top_carries = _pass_limits(top_limit)
    out = [f"(+ {first[i]} (* 19 fd{i}))" for i in range(10)]
    out[0] = f"(+ {out[0]} (* 361 {carries[10]}))"
    limits = [first_limit[i] + 19 * digits[i] for i in range(10)]
    limits[0] += 361 * top_carries[10]
    FOLDED[wide] = limits
    multiple = f"(+ {weighted([f'fd{i}' for i in range(10)])} (* {M + 19} {carries[10]}))"
    claims += [
        Obligation("congruent modulo p", f"(= (- {value} {weighted(out)}) (* {P} {multiple}))"),
        Obligation("folded columns fit a word",
                   every([f"(< (+ {tops[i]} {carries[i]}) {WORD})" for i in range(10)]
                         + [f"(< (+ {first[i]} (* 19 fd{i})) {WORD})" for i in range(10)])),
        Obligation("limbs within their bounds",
                   every(within(o, 0, x) for o, x in zip(out, limits))),
        Obligation("bounds fit a word", every(f"(< {x} {WORD})" for x in limits)),
    ]
    return Model("QF_LIA", "\n".join(lines), tuple(claims))


# Largest limb each fold hands to fe_carry, filled by fold().
FOLDED = {}


def small():
    """fe_mul_small's limbs: digit times c below 2^17, split at the radix.

    x is the digit's low 13 bits and z the rest, so digit*c is
    x*c + 2^13 z*c; the products are taken as independent integers in
    their bounds. y = z*c splits at 2^(w-13), so low + 2^w high is the
    limb's product; the high part joins the next limb, and limb 9's
    times 19 joins limb 0.
    """
    c_limit = (1 << 17) - 1
    lines, out, limits, low_limits, high_limits = [], [], [], [], []
    names = []
    for i, w in enumerate(field_text.W):
        r = 1 << w
        cut = 1 << (w - 13)
        xc, y, s, h = f"xc{i}", f"y{i}", f"s{i}", f"h{i}"
        names += [xc, y, s, h]
        y_limit = (r >> 13) * c_limit
        lines += [f"(assert {within(xc, 0, 8191 * c_limit)})", f"(assert {within(y, 0, y_limit)})",
                  f"(assert {fits(s, cut)})", f"(assert (<= 0 {h}))",
                  f"(assert (= {y} (+ {s} (* {cut} {h}))))"]
        low_limits.append(8191 * c_limit + (cut - 1) * 8192)
        high_limits.append(y_limit // cut)
    lows = [f"(+ xc{i} (* 8192 s{i}))" for i in range(10)]
    out = [f"(+ {lows[0]} (* 19 h9))"] + [f"(+ {lows[i]} h{i - 1})" for i in range(1, 10)]
    limits = [low_limits[0] + 19 * high_limits[9]] + [low_limits[i] + high_limits[i - 1]
                                                      for i in range(1, 10)]
    FOLDED["small"] = limits
    products = weighted(f"(+ xc{i} (* 8192 y{i}))" for i in range(10))
    return Model("QF_LIA", declarations(names) + "\n" + "\n".join(lines), (
        Obligation("congruent modulo p", f"(= (- {products} {weighted(out)}) (* {P} h9))"),
        Obligation("products and limbs fit a word",
                   every([f"(< {8191 * c_limit} {WORD})"]
                         + [f"(< {(RADIX[i] >> 13) * c_limit} {WORD})" for i in range(10)]
                         + [fits(x) for x in lows + out])),
        Obligation("limbs within their bounds", every(within(o, 0, x) for o, x in zip(out, limits))),
    ))


def carry32():
    """fe_carry, from each caller's largest limbs to weakly reduced ones.

    One pass, then the carry out of bit 255 joins limb 0 times 19, and
    limb 0's and limb 1's carries go one limb up. Limb 2 can reach its
    radix exactly; the strict bound has a counterexample. fe_reduce's
    first pass over weakly reduced digits leaves a carry of at most 1.
    """
    radix = RADIX
    callers = {
        "add": [2 * r for r in radix],
        "sub": [3 * r - 2 for r in radix],
        "halves fold": FOLDED[False],
        "wide fold": FOLDED[True],
        "small": FOLDED["small"],
    }
    lines, claims = [], []
    for caller, limits in callers.items():
        tag = re.sub(r"\W", "", caller)
        ins = [f"{tag}i{i}" for i in range(10)]
        lines.append(declarations(ins))
        lines += [f"(assert {within(x, 0, limit)})" for x, limit in zip(ins, limits)]
        chain, carries = _chain(tag, ins)
        lines += chain
        top = carries[10]
        names = [f"{tag}{x}" for x in ("f0", "e1", "f1", "e2")]
        lines.append(declarations(names))
        f0, e1, f1, e2 = names
        lines += [f"(assert {fits(f0, radix[0])})", f"(assert {fits(f1, radix[1])})",
                  f"(assert (<= 0 {e1}))", f"(assert (<= 0 {e2}))",
                  f"(assert (= (+ {tag}d0 (* 19 {top})) (+ {f0} (* {radix[0]} {e1}))))",
                  f"(assert (= (+ {tag}d1 {e1}) (+ {f1} (* {radix[1]} {e2}))))"]
        out = [f0, f1, f"(+ {tag}d2 {e2})"] + [f"{tag}d{i}" for i in range(3, 10)]
        sums = [f"(+ {ins[i]} {carries[i]})" for i in range(10)]
        claims += [
            Obligation(f"{caller}: congruent modulo p",
                       f"(= (- {weighted(ins)} {weighted(out)}) (* {P} {top}))"),
            Obligation(f"{caller}: no sum wraps",
                       every([fits(s) for s in sums]
                             + [fits(f"(+ {tag}d0 (* 19 {top}))"), fits(f"(+ {tag}d1 {e1})"),
                                fits(out[2])])),
            Obligation(f"{caller}: weakly reduced",
                       every([within(o, 0, r) for o, r in zip(out, radix)]
                             + [f"(< {o} {r})" for i, (o, r) in enumerate(zip(out, radix)) if i != 2])),
        ]
    claims.append(Obligation("add: limb 2 below its radix",
                             f"(< (+ addd2 adde2) {radix[2]})", "sat"))
    weak = [f"w{i}" for i in range(10)]
    lines.append(declarations(weak))
    lines += [f"(assert {within(x, 0, r)})" for x, r in zip(weak, radix)]
    chain, carries = _chain("reduce", weak)
    lines += chain
    claims.append(Obligation("fe_reduce: weak digits carry at most 1", f"(<= {carries[10]} 1)"))
    return Model("QF_LIA", "\n".join(lines), tuple(claims))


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
            if call := re.fullmatch(r"fe_(sq|mul)\(w, (\w+), (?:addr )?(\w+)(?:, (?:addr )?(\w+))?\)", line):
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
    halves, wide = columns(False), columns(True)
    return (
        ("split51", wide_product()), ("product32", wide_product(16)), ("split26", split()),
        ("words", words()), ("limbs", limbs()),
        ("linear51", linear()), ("linear26", linear32()),
        ("columns51", horner()), ("columns26", halves), ("wide26", wide),
        ("fold26", fold(False)), ("widefold26", fold(True)), ("small26", small()),
        ("carry26", carry32()), ("probe", probe()),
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
