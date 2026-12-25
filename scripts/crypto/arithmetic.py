"""Source anchors and independent integer checks for the private arithmetic."""
import ctypes
import hashlib
from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / "core"
P = 2**130 - 5
L = 2**252 + 27742317777372353535851937790883648493


def sources(core=CORE):
    """Pin the exact routines compiled below, including types and loop bounds."""
    chacha = (core / "chacha/chacha.ldn").read_text()
    start = chacha.index("unaligned_words: bool")
    poly = chacha[start:chacha.index("end poly_finish\n", start) + len("end poly_finish\n")]
    scalar = (core / "curve25519/scalar.ldn").read_text()
    for name, body, digest in (
        ("Poly1305", poly, "f4568b69106b570d896bffa91a25e824a3ee7f5e4512c924168ff120861f73a4"),
        ("Ed25519", scalar, "f8427577a598fedf36e64998cd98106763d5cc461daa5c3d6865281ded498275"),
    ):
        if hashlib.sha256(body.encode()).hexdigest() != digest:
            raise ValueError(f"{name} source changed: review the arithmetic model against it")
    return poly, scalar


# Compile the private routines verbatim in a test module. The caller supplies
# disjoint, fixed-size buffers. A zero block count exercises finish alone.
CALLERS = """
public extern(c) test_poly: (
    h: ptr mut [poly_digits]u32, v: ptr [16]u32, data: ptr [1024]u8,
    count: u32, tag: ptr mut [16]u8) -> none =
    mut s: poly_state = zeroed
    poly_init(s, v)
    for i in usize(0)..<poly_digits do
        s.h[i] = h.val[i]
    end for
    poly_feed(s, data.val[0..<usize(count) * 16])
    for i in usize(0)..<poly_digits do
        h.val[i] = s.h[i]
    end for
    poly_finish(s, v, tag.val[0..<16])
end test_poly

public extern(c) test_scalar: (
    r: ptr [32]u8, k: ptr [32]u8, s: ptr [32]u8,
    wide: ptr mut [64]u8, output: ptr mut [32]u8) -> (borrow: u32) =
    borrow = ed_borrow(r.val[0..<32])
    ed_mul_add(wide.val[0..<64], r.val[0..<32], k.val[0..<32], s.val[0..<32])
    ed_reduce(output.val[0..<32], wide.val[0..<64])
end test_scalar

public extern(c) test_reduce: (wide: ptr [64]u8, output: ptr mut [32]u8) -> none =
    ed_reduce(output.val[0..<32], wide.val[0..<64])
end test_reduce

public main: () -> (code: i32) =
    code = 0
end main
"""


def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label}: got {actual}, expected {expected}")


def buffer(value, size=32):
    return ctypes.create_string_buffer(value.to_bytes(size, "little"), size)


def integer(data):
    return int.from_bytes(data.raw, "little")


def compiled(lib, bits):
    ptr = ctypes.c_void_p
    lib.test_poly.argtypes = [ptr, ptr, ptr, ctypes.c_uint32, ptr]
    lib.test_poly.restype = None
    lib.test_scalar.argtypes = [ptr] * 5
    lib.test_scalar.restype = ctypes.c_uint32
    lib.test_reduce.argtypes = [ptr, ptr]
    lib.test_reduce.restype = None

    top = 2**256 - 1
    values = (0, 1, L-1, L, L+1, 2**248-1, top)
    products = [(r, top, top) for r in values] + [(0, 0, 0), (top, 1, 1), (1, L, L)]
    for r, k, s in products:
        wide, out = buffer(0, 64), buffer(0)
        borrow = lib.test_scalar(buffer(r), buffer(k), buffer(s), wide, out)
        check(f"borrow {r}", borrow, int(r < L))
        check(f"multiply-add {r,k,s}", integer(wide), r+k*s)
        check("reduced product", integer(out), (r+k*s) % L)
    reductions = (*values, 2*L-1, 2*L, 2*L+1, L << 259, 2**512-1)
    for x in reductions:
        out = buffer(0)
        lib.test_reduce(buffer(x, 64), out)
        check(f"reduce {x}", integer(out), x % L)

    radix, count = 1 << bits, 130 // bits
    full = 2**128 - 1
    states = [0, 1, P-1, P, P+1, P+4, P+5, P+5+50*radix]
    cases = [(x, 0, pad, []) for x in states for pad in (0, full)]
    cases += [(x, key, full, blocks) for x in states for key in (0, 1, full)
              for blocks in ([full], [0, 1, full], [full]*64)]
    for x, key, pad, blocks in cases:
        digits = [(x >> (bits*i)) & (radix-1) for i in range(count)]
        if x >= 2**130:
            digits = [x - (2**130 - radix)] + [radix-1]*(count-1)
        h = (ctypes.c_uint32 * count)(*digits)
        data = b"".join(b.to_bytes(16, "little") for b in blocks)
        tag = buffer(0, 16)
        lib.test_poly(h, buffer(key + (pad << 128), 64),
                      ctypes.create_string_buffer(data, 1024), len(blocks), tag)
        acc = x
        for b in blocks:
            acc = ((acc + b + 2**128) * (key & 0x0ffffffc0ffffffc0ffffffc0fffffff)) % P
        check(f"block {x,key,len(blocks)}", sum(d << (bits*i) for i, d in enumerate(h)) % P,
              acc % P)
        if h[0] >= 52*radix or max(h[1:]) >= radix:
            raise ValueError(f"loose limb bound exceeded: {list(h)}")
        check(f"tag {x,key,pad,len(blocks)}", integer(tag), (acc % P + pad) & full)
    # Exercise the third pass independently of the block invariant.
    # This represents 2*2^130-1. The first carry adds five to 2^130-1,
    # leaving four and another carry. Only the third pass gives nine.
    h = (ctypes.c_uint32 * count)(*([radix-1]*(count-1) + [2*radix-1]))
    tag = buffer(0, 16)
    lib.test_poly(h, buffer(0, 64), buffer(0, 1024), 0, tag)
    check("extended finish", integer(tag), (2**131-1) % P)
    return f"{len(cases)+1} Poly1305 radix 2^{bits}, {len(products)} scalar products, {len(reductions)} reductions"


def oracle(args, candidate):
    poly, scalar = sources()
    results = []
    for bits, width in ((13, 32), (26, 64)):
        # Compile the native version verbatim. Exercise the other set
        # of declarations on this host by selecting just its two arms.
        body = poly
        if width != ctypes.sizeof(ctypes.c_void_p) * 8:
            body = body.replace("fixed if compiler.word_size == 64 then",
                                f"fixed if {width} == 64 then")
        path = Path(args.work) / f"arithmetic{bits}.ldn"
        path.write_text("\n".join((scalar, body, CALLERS)))
        results.append(compiled(ctypes.CDLL(str(candidate(args, path).resolve())), bits))
    return "; ".join(results)
