#!/usr/bin/env python3
"""What the cryptography leaves behind on the stack, generated and measured.

    python3 scripts/crypto/erasure.py write
    python3 scripts/crypto/erasure.py check
    python3 scripts/crypto/erasure.py [--refine REFINE] report [--target T ...] [--level L | --accelerated]
    python3 scripts/crypto/erasure.py [--refine REFINE] control [--level L | --accelerated]

Each family below is one runtime fixture, `crypto-erasure-FAMILY`.  Its
program paints the stack below a probe, calls one public entry with
recognisable secrets held in module storage, copies the painted region to
module storage without a call, and searches the copy and the entry's
returned state for any sixteen bytes in a row of a secret: the key or
message, a clamped scalar, AES round keys and chaining words, each in the
byte order the library keeps it in memory.  The patterns come from the
reference code here, not from the library.  Entry 0 is a control that
copies the key into a local and does not wipe it; the program fails unless
the scan finds it.  A program returns 42 when every entry is clean, 2
when the control went unseen, 30 + E when entry E's call did not end as
expected (a refusal accepted, a success refused), 60 + E when it reached
the bottom of the painted region, 100 + E for a residue in the region and
150 + E for one in the returned state.  An entry records its outcome
without a call and the program checks it after the snapshot.  Every
hosted and firmware lane runs it at the four standard profiles, except
where a corpus row records a lane's capacity limit.

`write` regenerates the fixtures and `check` fails when one differs from
what the generator writes.  `report` builds a variant that prints every
match, by entry, pattern, place and depth below the top of the region, and
runs it on the hosted Linux targets at the four profiles (arm64 and rv64
through qemu-user).  `control` copies the library, removes one wipe the
fixtures rely on, and requires the scan to find what it leaves: the gate's
`crypto` job runs it as `erasure-control`.  docs/crypto-verification.md
says what the scan cannot see.
"""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "compiler/tests/fixtures/runtime"
PROFILES = ("none/off", "size/off", "size/auto", "speed/auto")
TARGETS = ("linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64",
           "freebsd-x86-64", "freebsd-arm64", "windows-x86-64", "windows-arm64",
           "cortex-m0", "rv32", "xtensa")
HOSTED = {"linux-x86-64": [], "linux-arm64": ["qemu-aarch64"],
          "linux-rv64": ["qemu-riscv64"]}
ACCELERATED = (("linux-x86-64", "x86-64-v3-crypto"),
               ("linux-arm64", "armv8-a+crypto"),
               ("linux-arm64", "armv8-a+crypto+sha3"),
               ("linux-rv64", "rv64gc_zkn"),
               ("linux-rv64", "rv64gcv_zvkn"))


def configurations(args):
    targets = getattr(args, "target", None)
    if getattr(args, "accelerated", False):
        return [(t, level) for t, level in ACCELERATED if not targets or t in targets]
    level = getattr(args, "level", None)
    if level is not None:
        if not level:
            raise ValueError("--level requires a nonempty CPU level")
        if __package__:
            from .machine_flow import LEVELS
        else:
            from machine_flow import LEVELS
        matches = [t for t in HOSTED if level in LEVELS[t]]
        if not matches or (targets and set(targets) != set(matches)):
            raise ValueError(f"{level}: expected a level of the selected hosted Linux target")
        return [(t, level) for t in matches]
    return [(t, None) for t in targets or HOSTED]


#  A residue is sixteen bytes in a row of a secret: two u64 or four u32
#  words, more than one spilled scalar.  The report also prints the
#  eight-byte matches, which a single spilled word makes.
WINDOW = 16
REPORT_WINDOW = 8
M32, M64 = (1 << 32) - 1, (1 << 64) - 1


def secret(label, size):
    """SIZE recognisable bytes, the same on every run."""
    out = b""
    counter = 0
    while len(out) < size:
        out += hashlib.sha256(f"landin erasure {label} {counter}".encode()).digest()
        counter += 1
    return out[:size]


def words32(values):
    return b"".join(struct.pack("<I", v & M32) for v in values)


def words64(values):
    return b"".join(struct.pack("<Q", v & M64) for v in values)


def be_words32(data):
    """Big-endian words as a little-endian target stores them."""
    return b"".join(data[i:i + 4][::-1] for i in range(0, len(data), 4))


def be_words64(data):
    return b"".join(data[i:i + 8][::-1] for i in range(0, len(data), 8))


# --- SHA-2 ---------------------------------------------------------------

def primes(count):
    found, n = [], 2
    while len(found) < count:
        if all(n % p for p in found):
            found.append(n)
        n += 1
    return found


def iroot(value, k):
    low, high = 0, 1 << (value.bit_length() // k + 1)
    while low < high:
        mid = (low + high + 1) // 2
        if mid ** k <= value:
            low = mid
        else:
            high = mid - 1
    return low


K256 = [iroot(p << 96, 3) & M32 for p in primes(64)]
IV256 = [iroot(p << 64, 2) & M32 for p in primes(8)]
K512 = [iroot(p << 192, 3) & M64 for p in primes(80)]
IV512 = [iroot(p << 128, 2) & M64 for p in primes(8)]


def sha2_chain(message, wide):
    """The chaining words after each block, and the digest."""
    size, rounds, mask = (128, 80, M64) if wide else (64, 64, M32)
    bits = 64 if wide else 32
    k, h = (K512, list(IV512)) if wide else (K256, list(IV256))
    rot = ((28, 34, 39), (14, 18, 41), (1, 8, 7), (19, 61, 6)) if wide else \
          ((2, 13, 22), (6, 11, 25), (7, 18, 3), (17, 19, 10))
    length = len(message)
    padded = message + b"\x80"
    padded += b"\0" * ((-len(padded) - size // 8) % size)
    padded += (length * 8).to_bytes(size // 8, "big")

    def r(x, n):
        return ((x >> n) | (x << (bits - n))) & mask

    chains = []
    for at in range(0, len(padded), size):
        w = [int.from_bytes(padded[at + i * size // 16:at + (i + 1) * size // 16], "big")
             for i in range(16)]
        for i in range(16, rounds):
            x, y = w[i - 15], w[i - 2]
            s0 = r(x, rot[2][0]) ^ r(x, rot[2][1]) ^ (x >> rot[2][2])
            s1 = r(y, rot[3][0]) ^ r(y, rot[3][1]) ^ (y >> rot[3][2])
            w.append((w[i - 16] + s0 + w[i - 7] + s1) & mask)
        a, b, c, d, e, f, g, hh = h
        for i in range(rounds):
            t1 = (hh + (r(e, rot[1][0]) ^ r(e, rot[1][1]) ^ r(e, rot[1][2]))
                  + (g ^ (e & (f ^ g))) + k[i] + w[i]) & mask
            t2 = ((r(a, rot[0][0]) ^ r(a, rot[0][1]) ^ r(a, rot[0][2]))
                  + ((a & b) ^ (c & (a ^ b)))) & mask
            a, b, c, d, e, f, g, hh = (t1 + t2) & mask, a, b, c, (d + t1) & mask, e, f, g
        h = [(x + y) & mask for x, y in zip(h, (a, b, c, d, e, f, g, hh))]
        chains.append((words64 if wide else words32)(h))
    digest = b"".join(v.to_bytes(bits // 8, "big") for v in h)
    assert digest == (hashlib.sha512 if wide else hashlib.sha256)(message).digest()
    return chains, digest


def hmac_secrets(key, message, wide):
    """Each secret an HMAC holds, labelled: the padded keys, both keyed
    chaining states, the inner chaining words after each block of the
    message, the inner digest and the tag."""
    size = 128 if wide else 64
    digest = hashlib.sha512 if wide else hashlib.sha256
    if len(key) > size:
        key = digest(key).digest()
    pad = key + b"\0" * (size - len(key))
    inner_pad = bytes(b ^ 0x36 for b in pad)
    outer_pad = bytes(b ^ 0x5c for b in pad)
    inner = digest(inner_pad + message).digest()
    tag = digest(outer_pad + inner).digest()
    found = [("key xor ipad", inner_pad[:len(key)]), ("key xor opad", outer_pad[:len(key)]),
             ("inner chaining words", sha2_chain(inner_pad, wide)[0][0]),
             ("outer chaining words", sha2_chain(outer_pad, wide)[0][0])]
    for i, chain in enumerate(sha2_chain(inner_pad + message, wide)[0][1:]):
        found.append((f"inner chaining words after message block {i + 1}", chain))
    found += [("inner digest", inner), ("tag", tag)]
    return found, tag


def hkdf(salt, ikm, info, length, wide):
    digest = hashlib.sha512 if wide else hashlib.sha256
    import hmac
    prk = hmac.new(salt, ikm, digest).digest()
    blocks, previous = [], b""
    for counter in range(1, -(-length // digest().digest_size) + 1):
        previous = hmac.new(prk, previous + info + bytes([counter]), digest).digest()
        blocks.append(previous)
    return prk, blocks


# --- Keccak and BLAKE3 ------------------------------------------------------

KECCAK_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808a,
             0x8000000080008000, 0x000000000000808b, 0x0000000080000001,
             0x8000000080008081, 0x8000000000008009, 0x000000000000008a,
             0x0000000000000088, 0x0000000080008009, 0x000000008000000a,
             0x000000008000808b, 0x800000000000008b, 0x8000000000008089,
             0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
             0x000000000000800a, 0x800000008000000a, 0x8000000080008081,
             0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
KECCAK_TO = [10, 7, 11, 17, 18, 3, 5, 16, 8, 21, 24, 4,
             15, 23, 19, 13, 12, 2, 20, 14, 22, 9, 6, 1]
KECCAK_ROT = [1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 2, 14,
              27, 41, 56, 8, 25, 43, 62, 18, 39, 61, 20, 44]


def keccak(a, trace):
    """Permute the 25 lanes in place as core/sha3 does; record the lanes
    after it and the row it leaves in its local."""
    row = [0] * 5
    for rc in KECCAK_RC:
        row = [a[x] ^ a[x + 5] ^ a[x + 10] ^ a[x + 15] ^ a[x + 20] for x in range(5)]
        for x in range(5):
            right = row[(x + 1) % 5]
            delta = row[(x + 4) % 5] ^ (((right << 1) | (right >> 63)) & M64)
            for y in range(5):
                a[x + 5 * y] ^= delta
        carry = a[1]
        for target, shift in zip(KECCAK_TO, KECCAK_ROT):
            saved = a[target]
            a[target] = ((carry << shift) | (carry >> (64 - shift))) & M64
            carry = saved
        for y in range(5):
            row = a[5 * y:5 * y + 5]
            for x in range(5):
                a[x + 5 * y] = row[x] ^ (~row[(x + 1) % 5] & M64 & row[(x + 2) % 5])
        a[0] ^= rc
    trace.append(words64(a))
    trace.append(words64(row))


def sponge(message, rate, suffix, length):
    """The lanes and rows of every permutation, and the output."""
    a, trace, used = [0] * 25, [], 0
    for byte in message:
        a[used // 8] ^= byte << (8 * (used % 8))
        used += 1
        if used == rate:
            keccak(a, trace)
            used = 0
    a[used // 8] ^= suffix << (8 * (used % 8))
    a[(rate - 1) // 8] ^= 0x80 << (8 * ((rate - 1) % 8))
    out, used = b"", rate
    for _ in range(length):
        if used == rate:
            keccak(a, trace)
            used = 0
        out += bytes([(a[used // 8] >> (8 * (used % 8))) & 0xff])
        used += 1
    return trace, out


B3_IV = IV256
B3_PERM = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]


def b3_compress(cv, block, counter, size, flags, trace):
    m = list(struct.unpack("<16I", block))
    v = list(cv) + B3_IV[:4] + [counter & M32, counter >> 32, size, flags]

    def g(a, b, c, d, x, y):
        v[a] = (v[a] + v[b] + x) & M32
        v[d] = ((v[d] ^ v[a]) >> 16 | (v[d] ^ v[a]) << 16) & M32
        v[c] = (v[c] + v[d]) & M32
        v[b] = ((v[b] ^ v[c]) >> 12 | (v[b] ^ v[c]) << 20) & M32
        v[a] = (v[a] + v[b] + y) & M32
        v[d] = ((v[d] ^ v[a]) >> 8 | (v[d] ^ v[a]) << 24) & M32
        v[c] = (v[c] + v[d]) & M32
        v[b] = ((v[b] ^ v[c]) >> 7 | (v[b] ^ v[c]) << 25) & M32

    for round_ in range(7):
        g(0, 4, 8, 12, m[0], m[1])
        g(1, 5, 9, 13, m[2], m[3])
        g(2, 6, 10, 14, m[4], m[5])
        g(3, 7, 11, 15, m[6], m[7])
        g(0, 5, 10, 15, m[8], m[9])
        g(1, 6, 11, 12, m[10], m[11])
        g(2, 7, 8, 13, m[12], m[13])
        g(3, 4, 9, 14, m[14], m[15])
        m = [m[i] for i in B3_PERM]
    for i in range(8):
        v[i] ^= v[i + 8]
        v[i + 8] ^= cv[i]
    trace.append(words32(v))
    return v


def blake3(message, length):
    """Every compression's sixteen words, and the output, as the reference
    hasher computes them."""
    trace = []

    def chunk_output(data, counter):
        cv = list(B3_IV)
        blocks = [data[i:i + 64] for i in range(0, len(data), 64)] or [b""]
        for i, block in enumerate(blocks):
            flags = (1 if i == 0 else 0) | (2 if i == len(blocks) - 1 else 0)
            padded = block + bytes(64 - len(block))
            if i == len(blocks) - 1:
                return cv, padded, counter, len(block), flags
            cv = b3_compress(cv, padded, counter, 64, flags, trace)[:8]

    def chaining(output):
        cv, block, counter, size, flags = output
        return b3_compress(cv, block, counter, size, flags, trace)[:8]

    def parent(left, right):
        return list(B3_IV), words32(left + right), 0, 64, 4

    chunks = [message[i:i + 1024] for i in range(0, len(message), 1024)] or [b""]
    stack = []
    for index, chunk in enumerate(chunks[:-1]):
        cv = chaining(chunk_output(chunk, index))
        total = index + 1
        while total & 1 == 0:
            cv = chaining(parent(stack.pop(), cv))
            total >>= 1
        stack.append(cv)
    output = chunk_output(chunks[-1], len(chunks) - 1)
    while stack:
        output = parent(stack.pop(), chaining(output))
    cv, block, _, size, flags = output
    out, counter = b"", 0
    while len(out) < length:
        out += words32(b3_compress(cv, block, counter, size, flags | 8, trace))
        counter += 1
    return trace, out[:length]


assert blake3(b"", 32)[1].hex() == \
    "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262"


# --- ChaCha20, Poly1305 and AES ---------------------------------------------

def chacha_block(key, nonce, counter):
    def q(v, a, b, c, d):
        v[a] = (v[a] + v[b]) & M32; v[d] ^= v[a]; v[d] = (v[d] << 16 | v[d] >> 16) & M32
        v[c] = (v[c] + v[d]) & M32; v[b] ^= v[c]; v[b] = (v[b] << 12 | v[b] >> 20) & M32
        v[a] = (v[a] + v[b]) & M32; v[d] ^= v[a]; v[d] = (v[d] << 8 | v[d] >> 24) & M32
        v[c] = (v[c] + v[d]) & M32; v[b] ^= v[c]; v[b] = (v[b] << 7 | v[b] >> 25) & M32
    start = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
             *struct.unpack("<8I", key), counter, *struct.unpack("<3I", nonce)]
    v = list(start)
    for _ in range(10):
        for a, b, c, d in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15),
                           (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)):
            q(v, a, b, c, d)
    return words32([(x + y) & M32 for x, y in zip(v, start)])


def poly_secrets(block):
    r = bytearray(block[:16])
    for i in range(4):
        r[4 * i + 3] &= 15
    for i in range(1, 4):
        r[4 * i] &= 252
    value = int.from_bytes(bytes(r), "little")
    limbs = [(value >> (13 * i)) & 8191 for i in range(10)]
    factors = [limbs[i + 1] * 5 for i in range(9)] + limbs
    wide = [(value >> (26 * i)) & 0x3ffffff for i in range(5)]
    return [bytes(r), block[16:32], words32(factors),
            words32([5 * limb for limb in wide[1:]] + wide)]


def aes_tables():
    sbox, p, q = [0] * 256, 1, 1
    while True:
        p = p ^ ((p << 1) & 0xff) ^ (0x1b if p & 0x80 else 0)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xff
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1 | q >> 7) & 0xff) ^ ((q << 2 | q >> 6) & 0xff) \
            ^ ((q << 3 | q >> 5) & 0xff) ^ ((q << 4 | q >> 4) & 0xff)
        sbox[p] = x ^ 0x63
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox


SBOX = aes_tables()
assert SBOX[0x53] == 0xed


def aes_expand(key):
    width = len(key) // 4
    rounds = width + 6
    w = [key[4 * i:4 * i + 4] for i in range(width)]
    rc = 1
    for i in range(width, 4 * (rounds + 1)):
        t = w[i - 1]
        if i % width == 0:
            t = bytes(SBOX[b] for b in t[1:] + t[:1])
            t = bytes([t[0] ^ rc]) + t[1:]
            rc = (rc << 1) ^ (0x11b if rc & 0x80 else 0)
        elif width == 8 and i % width == 4:
            t = bytes(SBOX[b] for b in t)
        w.append(bytes(x ^ y for x, y in zip(w[i - width], t)))
    return b"".join(w), rounds


def aes_encrypt(schedule, rounds, block):
    def xtime(b):
        return ((b << 1) ^ (0x1b if b & 0x80 else 0)) & 0xff
    s = bytes(x ^ y for x, y in zip(block, schedule[:16]))
    for round_ in range(1, rounds + 1):
        s = bytes(SBOX[b] for b in s)
        s = bytes(s[(i + 4 * (i % 4)) % 16] for i in range(16))
        if round_ < rounds:
            mixed = bytearray()
            for c in range(4):
                col = s[4 * c:4 * c + 4]
                total = col[0] ^ col[1] ^ col[2] ^ col[3]
                mixed += bytes(col[i] ^ total ^ xtime(col[i] ^ col[(i + 1) % 4])
                               for i in range(4))
            s = bytes(mixed)
        s = bytes(x ^ y for x, y in zip(s, schedule[16 * round_:16 * round_ + 16]))
    return s


assert aes_encrypt(*aes_expand(bytes(range(16))), bytes.fromhex(
    "00112233445566778899aabbccddeeff")).hex() == "69c4e0d86a7b0430d8cdb78070b4c55a"


def aes_planes(key):
    """Round keys 1 onward, four copies of each column in bit planes."""
    schedule, rounds = aes_expand(key)
    planes = []
    for r in range(1, rounds + 1):
        block = schedule[16 * r:16 * (r + 1)]
        for bit in range(8):
            planes.append(sum(15 << (16 * (3 - row) + 4 * col)
                              for col in range(4) for row in range(4)
                              if block[4 * col + row] & (1 << bit)))
    return words64(planes)


def aes_planes32(key):
    """Every round key as the 32-bit targets keep it: word j holds bits
    2j and 2j + 1 of byte (row, col) at bits 8*(3-row) + 2*col and one
    above, the two lanes of planes 2j and 2j + 1."""
    schedule, rounds = aes_expand(key)
    words = []
    for r in range(rounds + 1):
        block = schedule[16 * r:16 * (r + 1)]
        for j in range(4):
            words.append(sum(((block[4 * col + row] >> (2 * j)) & 3) << (8 * (3 - row) + 2 * col)
                             for col in range(4) for row in range(4)))
    return words32(words)


def paired32(first, second):
    """Two blocks as the 32-bit targets' q holds them out of the cipher:
    column words alternating between the blocks."""
    a, b = be_words32(first), be_words32(second)
    return b"".join(a[i:i + 4] + b[i:i + 4] for i in range(0, 16, 4))


# The patterns of layouts only the 64-bit kernels make: the bitsliced
# round keys and the four interleaved counter blocks in 64-bit words.
WIDE_ONLY = ("bitsliced round keys", "interleaved counters")


def gf128_multiply(x, y):
    """SP 800-38D's product of two blocks as integers, bit 0 first."""
    z, v = 0, x
    for i in range(127, -1, -1):
        if (y >> i) & 1:
            z ^= v
        v = (v >> 1) ^ (0xe1 << 120) if v & 1 else v >> 1
    return z


def ghash(h, aad, ciphertext):
    def blocks(data):
        padded = data + bytes(-len(data) % 16)
        return [padded[i:i + 16] for i in range(0, len(padded), 16)]
    lengths = (8 * len(aad)).to_bytes(8, "big") + (8 * len(ciphertext)).to_bytes(8, "big")
    y, key = 0, int.from_bytes(h, "big")
    for block in blocks(aad) + blocks(ciphertext) + [lengths]:
        y = gf128_multiply(y ^ int.from_bytes(block, "big"), key)
    return y.to_bytes(16, "big")


def gcm_secrets(key, nonce, length, aad=None, plain=None):
    schedule, rounds = aes_expand(key)
    h = aes_encrypt(schedule, rounds, bytes(16))
    # The 32-bit GHASH keeps the hash key's words last first.
    words = [int.from_bytes(h[i:i + 4], "big") for i in range(12, -1, -4)]
    found = [("key", key), ("round keys", be_words32(schedule)), ("hash key", be_words64(h)),
             ("bitsliced round keys", aes_planes(key)),
             ("32-bit planes", aes_planes32(key)),
             ("32-bit hash key", words32(words))]
    # Counter 1 masks the tag. The four-block loop starts at 2 and
    # encrypts all four lanes even when the last group is short.
    blocks = [aes_encrypt(schedule, rounds, nonce + (counter & M32).to_bytes(4, "big"))
              for counter in range(1, 2 + 4 * ((length + 63) // 64))]
    found += [(f"counter block {i}", be_words32(block))
              for i, block in enumerate(blocks[:1 + (length + 15) // 16], start=1)]
    for start in range(1, len(blocks), 4):
        # After transposition q[0..3] pair columns 0 and 2, q[4..7]
        # pair 1 and 3. Each little-endian word starts with row 3.
        group = blocks[start:start + 4]
        q = bytes(block[col + row + offset] for col in (0, 4) for block in group
                  for row in (3, 2, 1, 0) for offset in (0, 8))
        found.append((f"interleaved counters {start + 1} to {start + 4}", q))
    # The 32-bit targets encrypt the hash key beside counter 1, then the
    # counters in pairs from 2. The last pair is what the loop leaves in
    # its words for the wipe (its second lane unused when the count is
    # odd); the 32 KiB firmware images have no room for the others.
    found.append(("32-bit pair 1", paired32(h, blocks[0])))
    if length:
        last = 1 + 2 * (((length + 15) // 16 - 1) // 2)
        found.append((f"32-bit pair {last + 1}", paired32(blocks[last], blocks[last + 1])))
    if plain is not None:
        # The last product holds GHASH's result, before the tag mask, in
        # the 32-bit sum's word order.
        stream = b"".join(blocks[1:])
        sealed = bytes(a ^ b for a, b in zip(plain, stream))
        total = ghash(h, aad, sealed)
        found.append(("32-bit GHASH sum", words32(
            int.from_bytes(total[i:i + 4], "big") for i in range(12, -1, -4))))
    return found


# --- Curve25519 ---------------------------------------------------------------

P25519 = 2 ** 255 - 19
L25519 = 2 ** 252 + 27742317777372353535851937790883648493


def clamp_x(scalar):
    c = bytearray(scalar)
    c[0] &= 248
    c[31] = (c[31] & 127) | 64
    return bytes(c)


def x25519(scalar, u):
    k = int.from_bytes(clamp_x(scalar), "little")
    x1 = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in reversed(range(255)):
        bit = (k >> t) & 1
        if swap ^ bit:
            x2, x3, z2, z3 = x3, x2, z3, z2
        swap = bit
        a, b = x2 + z2, x2 - z2
        aa, bb = a * a, b * b
        e = aa - bb
        c, d = x3 + z3, x3 - z3
        da, cb = d * a, c * b
        x3, z3 = (da + cb) ** 2 % P25519, x1 * (da - cb) ** 2 % P25519
        x2, z2 = aa * bb % P25519, e * (aa + 121665 * e) % P25519
    if swap:
        x2, z2 = x3, z3
    return (x2 * pow(z2, P25519 - 2, P25519) % P25519).to_bytes(32, "little")


def ed_secrets(seed, message):
    raw = hashlib.sha512(seed).digest()
    expanded = bytearray(raw)
    expanded[0] &= 248
    expanded[31] = (expanded[31] & 63) | 64
    found = [bytes(expanded), be_words64(raw)]
    if message is None:
        return found
    wide = hashlib.sha512(raw[32:] + message).digest()
    r = int.from_bytes(wide, "little") % L25519
    found += [wide, be_words64(wide), r.to_bytes(32, "little")]
    return found


# --- The families ---------------------------------------------------------------

def literal(name, data, mutable=False):
    lines = []
    for i in range(0, len(data), 12):
        lines.append("    " + ", ".join(f"0x{b:02x}" for b in data[i:i + 12]))
    prefix = "mut " if mutable else ""
    return f"{prefix}{name}: [{len(data)}]u8 = [\n" + ",\n".join(lines) + "]\n"


class Entry:
    """One public entry: its call, the secrets it handles, the module
    storage it returns its state in, and the declarations it reads."""

    def __init__(self, name, call, patterns, state=None, decls=(), imports=()):
        self.name, self.call, self.state = name, call, state
        self.patterns = [(label, data) for label, data in patterns if len(data) >= WINDOW]
        self.decls, self.imports = decls, imports


class Family:
    """One fixture: entries that share an image.  SCRATCH32 is how many
    bytes the snapshot holds on a 32-bit target, where an entry needs it
    for something besides the scan."""

    def __init__(self, name, summary, entries, depth32=3584, scratch32=0, targets=TARGETS, depth64=16384):
        self.name, self.summary, self.entries = name, summary, entries
        self.targets = targets
        self.depth64 = depth64
        self.depth32, self.size32 = depth32, max(depth32, scratch32)
        self.imports = sorted({i for e in entries for i in e.imports})
        seen, decls = set(), []
        for entry in entries:
            for decl in entry.decls:
                if decl not in seen:
                    seen.add(decl)
                    decls.append(decl)
        self.declarations = "".join(decls)


def hash_families():
    m256, m512 = secret("sha256 message", 100), secret("sha512 message", 200)
    key, key512 = secret("hmac key", 32), secret("hmac-512 key", 64)
    body = secret("hmac message", 50)
    salt, ikm, info = secret("hkdf salt", 13), secret("hkdf ikm", 22), secret("hkdf info", 10)
    c256, _ = sha2_chain(m256, False)
    c512, _ = sha2_chain(m512, True)
    mac, _ = hmac_secrets(key, body, False)
    mac512, _ = hmac_secrets(key512, body, True)
    prk, blocks = hkdf(salt, ikm, info, 42, False)
    prk512, blocks512 = hkdf(salt, ikm, info, 74, True)
    extract, _ = hmac_secrets(salt, ikm, False)
    extract512, _ = hmac_secrets(salt, ikm, True)

    def expansion(key, outputs, wide):
        """Each expansion block's HMAC, keyed by the pseudorandom key over
        the previous block, the info and the counter; the keyed pads and
        their chaining words once."""
        found, previous = [], b""
        for i, block in enumerate(outputs, start=1):
            states, tag = hmac_secrets(key, previous + info + bytes([i]), wide)
            assert tag == block
            found += [(f"expand block {i} {n}", d) for n, d in states
                      if i == 1 or "after message block" in n or n == "inner digest"]
            previous = block
        return found
    digest = "mut digest: [64]u8 = zeroed\n"
    s256, s512 = "mut state_256: sha2.state_256 = zeroed\n", "mut state_512: sha2.state_512 = zeroed\n"
    h256, h512 = "mut mac_256: hmac.state_256 = zeroed\n", "mut mac_512: hmac.state_512 = zeroed\n"
    kdf_in = (literal("salt", salt), literal("ikm", ikm), literal("info", info),
              "mut derived: [74]u8 = zeroed\n")

    def chain(chains):
        return [(f"chaining words {i + 1}", c) for i, c in enumerate(chains)]

    #  What an HKDF holds once init and update have run: the input key
    #  material and every chaining state of the extract keyed by the salt.
    keyed = [("input key material", ikm)] + [("extract " + n, d) for n, d in extract
                                             if not n.endswith(("digest", "tag"))]
    keyed512 = [("input key material", ikm)] + [("extract " + n, d) for n, d in extract512
                                                if not n.endswith(("digest", "tag"))]
    kdf = (keyed + [("extract inner digest", dict(extract)["inner digest"]),
                    ("pseudorandom key", prk)]
           + expansion(prk, blocks, False)
           + [("output block", b) for b in blocks])
    kdf512 = (keyed512 + [("extract inner digest", dict(extract512)["inner digest"]),
                          ("pseudorandom key", prk512)]
              + expansion(prk512, blocks512, True)
              + [("output block", b) for b in blocks512])
    #  Init has hashed only the padded keys.
    opened, opened512 = mac[:4], mac512[:4]
    macs = [("key", key), ("message", body)] + mac
    macs512 = [("key", key512), ("message", body)] + mac512
    sha = ["core/sha2"]
    mac_imports = ["core/hmac"]
    kdf_imports = ["core/hkdf", "core/hmac"]
    #  One byte past HKDF-SHA-256's limit, refused before anything is
    #  written; the snapshot's storage serves, filled only after the call.
    too_much = "snapshot[0..<8161]"
    sha2 = [
        Entry("sha2.update_256, the state still live", """    state_256 = sha2.new_256()
    sha2.update_256(state_256, message_256)
""", [("message", m256)] + chain(c256[:1]), None, (literal("message_256", m256), s256), sha),
        Entry("sha2.finalize_256", """    state_256 = sha2.new_256()
    sha2.update_256(state_256, message_256)
    sha2.finalize_256(state_256, digest[0..<32])
""", [("message", m256)] + chain(c256), ("state_256", "sha2.state_256"),
              (literal("message_256", m256), digest, s256), sha),
        Entry("sha2.wipe_256", """    state_256 = sha2.new_256()
    sha2.update_256(state_256, message_256)
    sha2.wipe_256(state_256)
""", [("message", m256)] + chain(c256[:1]), ("state_256", "sha2.state_256"),
              (literal("message_256", m256), s256), sha),
        Entry("sha2.update_512, the state still live", """    state_512 = sha2.new_512()
    sha2.update_512(state_512, message_512)
""", [("message", m512)] + chain(c512[:1]), None, (literal("message_512", m512), s512), sha),
        Entry("sha2.finalize_512", """    state_512 = sha2.new_512()
    sha2.update_512(state_512, message_512)
    sha2.finalize_512(state_512, digest)
""", [("message", m512)] + chain(c512), ("state_512", "sha2.state_512"),
              (literal("message_512", m512), digest, s512), sha),
        Entry("sha2.wipe_512", """    state_512 = sha2.new_512()
    sha2.update_512(state_512, message_512)
    sha2.wipe_512(state_512)
""", [("message", m512)] + chain(c512[:1]), ("state_512", "sha2.state_512"),
              (literal("message_512", m512), s512), sha),
    ]
    m256d = (literal("mac_key", key), literal("mac_body", body), h256)
    m512d = (literal("mac_key_512", key512), literal("mac_body", body), h512)
    wrong = "mut wrong_tag: [64]u8 = zeroed\n"
    hmacs = [
        Entry("hmac.init_256, the state still live", """    hmac.init_256(mac_256, mac_key)
""", [("key", key)] + opened, None, m256d, mac_imports),
        Entry("hmac.update_256, the state still live", """    hmac.init_256(mac_256, mac_key)
    hmac.update_256(mac_256, mac_body)
""", macs, None, m256d, mac_imports),
        Entry("hmac.finalize_256", """    hmac.init_256(mac_256, mac_key)
    hmac.update_256(mac_256, mac_body)
    hmac.finalize_256(mac_256, digest[0..<32])
""", macs, ("mac_256", "hmac.state_256"), m256d + (digest,), mac_imports),
        Entry("hmac.verify_256 refusing a tag", """    hmac.init_256(mac_256, mac_key)
    hmac.update_256(mac_256, mac_body)
    ok := hmac.verify_256(mac_256, wrong_tag[0..<32])
    wrong = wrong or ok
""", macs, ("mac_256", "hmac.state_256"), m256d + (wrong,), mac_imports),
        Entry("hmac.wipe_256", """    hmac.init_256(mac_256, mac_key)
    hmac.update_256(mac_256, mac_body)
    hmac.wipe_256(mac_256)
""", macs, ("mac_256", "hmac.state_256"), m256d, mac_imports),
    ]
    hmacs512 = [
        Entry("hmac.init_512, the state still live", """    hmac.init_512(mac_512, mac_key_512)
""", [("key", key512)] + opened512, None, m512d, mac_imports),
        Entry("hmac.update_512, the state still live", """    hmac.init_512(mac_512, mac_key_512)
    hmac.update_512(mac_512, mac_body)
""", macs512, None, m512d, mac_imports),
        Entry("hmac.finalize_512", """    hmac.init_512(mac_512, mac_key_512)
    hmac.update_512(mac_512, mac_body)
    hmac.finalize_512(mac_512, digest)
""", macs512, ("mac_512", "hmac.state_512"), m512d + (digest,), mac_imports),
        Entry("hmac.verify_512 refusing a tag", """    hmac.init_512(mac_512, mac_key_512)
    hmac.update_512(mac_512, mac_body)
    ok := hmac.verify_512(mac_512, wrong_tag)
    wrong = wrong or ok
""", macs512, ("mac_512", "hmac.state_512"), m512d + (wrong,), mac_imports),
        Entry("hmac.wipe_512", """    hmac.init_512(mac_512, mac_key_512)
    hmac.update_512(mac_512, mac_body)
    hmac.wipe_512(mac_512)
""", macs512, ("mac_512", "hmac.state_512"), m512d, mac_imports),
    ]
    #  Init has keyed the extract with the salt, which is shorter than the
    #  window: only its chaining words can be found.
    salted = [(n, d) for n, d in keyed if "after message block" not in n]
    salted512 = [(n, d) for n, d in keyed512 if "after message block" not in n]
    kdfs = [
        Entry("hkdf.init_256, the state still live", """    hkdf.init_256(mac_256, salt)
""", salted, None, kdf_in + (h256,), kdf_imports),
        Entry("hkdf.update_256, the state still live", """    hkdf.init_256(mac_256, salt)
    hkdf.update_256(mac_256, ikm)
""", keyed, None, kdf_in + (h256,), kdf_imports),
        Entry("hkdf.finalize_256 refusing too_long, the state still live", f"""    hkdf.init_256(mac_256, salt)
    hkdf.update_256(mac_256, ikm)
    mut refused := false
    hkdf.finalize_256(mac_256, info, {too_much}) else begin refused = true end
    wrong = wrong or not refused
""", keyed, None, kdf_in + (h256,), kdf_imports),
        Entry("hkdf.finalize_256", """    hkdf.init_256(mac_256, salt)
    hkdf.update_256(mac_256, ikm)
    hkdf.finalize_256(mac_256, info, derived[0..<42]) else begin wrong = true end
""", kdf, ("mac_256", "hmac.state_256"), kdf_in + (h256,), kdf_imports),
        Entry("hkdf.finalize_256 refusing too_long, then a retry", f"""    hkdf.init_256(mac_256, salt)
    hkdf.update_256(mac_256, ikm)
    mut refused := false
    hkdf.finalize_256(mac_256, info, {too_much}) else begin refused = true end
    wrong = wrong or not refused
    hkdf.finalize_256(mac_256, info, derived[0..<42]) else begin wrong = true end
""", kdf, ("mac_256", "hmac.state_256"), kdf_in + (h256,), kdf_imports),
        Entry("hkdf.wipe_256 after too_long", f"""    hkdf.init_256(mac_256, salt)
    hkdf.update_256(mac_256, ikm)
    mut refused := false
    hkdf.finalize_256(mac_256, info, {too_much}) else begin refused = true end
    wrong = wrong or not refused
    hkdf.wipe_256(mac_256)
""", keyed, ("mac_256", "hmac.state_256"), kdf_in + (h256,), kdf_imports),
        Entry("hkdf.init_512, the state still live", """    hkdf.init_512(mac_512, salt)
""", salted512, None, kdf_in + (h512,), kdf_imports),
        Entry("hkdf.update_512, the state still live", """    hkdf.init_512(mac_512, salt)
    hkdf.update_512(mac_512, ikm)
""", keyed512, None, kdf_in + (h512,), kdf_imports),
        Entry("hkdf.finalize_512", """    hkdf.init_512(mac_512, salt)
    hkdf.update_512(mac_512, ikm)
    hkdf.finalize_512(mac_512, info, derived) else begin wrong = true end
""", kdf512, ("mac_512", "hmac.state_512"), kdf_in + (h512,), kdf_imports),
        Entry("hkdf.wipe_512", """    hkdf.init_512(mac_512, salt)
    hkdf.update_512(mac_512, ikm)
    hkdf.wipe_512(mac_512)
""", keyed512, ("mac_512", "hmac.state_512"), kdf_in + (h512,), kdf_imports),
    ]
    #  Each pair of families fits a 32 KiB Cortex-M0 image at none/off.
    return [Family("sha2", "SHA-2", sha2), Family("hmac", "HMAC-SHA-256", hmacs),
            Family("hmac-512", "HMAC-SHA-512", hmacs512),
            Family("hkdf", "HKDF-SHA-256", kdfs[:6], scratch32=8161),
            Family("hkdf-512", "HKDF-SHA-512", kdfs[6:])]


def sponge_families():
    m3, mshake, mb3 = secret("sha3 message", 200), secret("shake message", 100), \
        secret("blake3 message", 2100)
    t3, out3 = sponge(m3, 136, 0x06, 32)
    assert out3 == hashlib.sha3_256(m3).digest()
    tshake, out = sponge(mshake, 136, 0x1f, 300)
    assert out == hashlib.shake_256(mshake).digest(300)
    tb3, _ = blake3(mb3, 32)

    def keccak_names(trace):
        names = []
        for i in range(0, len(trace), 2):
            names += [(f"lanes after permutation {i // 2 + 1}", trace[i]),
                      (f"row left by permutation {i // 2 + 1}", trace[i + 1])]
        return names
    output = "mut output: [300]u8 = zeroed\n"
    state = "mut sponge: sha3.state = zeroed\n"
    tree = "--  Nearly two kilobytes, kept out of a firmware stack.\nmut tree: blake3.state = zeroed\n"
    b3 = [("message", mb3)] + [(f"compression {i + 1}", t) for i, t in enumerate(tb3)]
    m3_decl, b3_decl = literal("message_sha3", m3), literal("message_blake3", mb3)
    sha3 = [
        Entry("sha3.update, the state still live", """    sponge = sha3.new_256()
    sha3.update(sponge, message_sha3)
""", [("message", m3)] + keccak_names(t3[:2]), None, (m3_decl, state), ["core/sha3"]),
        Entry("sha3.finalize, SHA3-256", """    sponge = sha3.new_256()
    sha3.update(sponge, message_sha3)
    sha3.finalize(sponge, output[0..<32])
""", [("message", m3)] + keccak_names(t3), ("sponge", "sha3.state"),
              (m3_decl, output, state), ["core/sha3"]),
        Entry("sha3.finalize, 300 bytes of SHAKE256", """    sponge = sha3.shake_256()
    sha3.update(sponge, message_shake)
    sha3.finalize(sponge, output)
""", [("message", mshake)] + keccak_names(tshake), ("sponge", "sha3.state"),
              (literal("message_shake", mshake), output, state), ["core/sha3"]),
        Entry("sha3.wipe", """    sponge = sha3.new_256()
    sha3.update(sponge, message_sha3)
    sha3.wipe(sponge)
""", [("message", m3)] + keccak_names(t3[:2]), ("sponge", "sha3.state"),
              (m3_decl, state), ["core/sha3"]),
    ]
    trees = [
        Entry("blake3.update, the state still live", """    blake3.init(tree)
    blake3.update(tree, message_blake3)
""", b3, None, (b3_decl, tree), ["core/blake3"]),
        Entry("blake3.finalize", """    blake3.init(tree)
    blake3.update(tree, message_blake3)
    blake3.finalize(tree, output[0..<32])
""", b3, ("tree", "blake3.state"), (b3_decl, output, tree), ["core/blake3"]),
        Entry("blake3.wipe", """    blake3.init(tree)
    blake3.update(tree, message_blake3)
    blake3.wipe(tree)
""", b3, ("tree", "blake3.state"), (b3_decl, tree), ["core/blake3"]),
    ]
    return [Family("sha3", "SHA-3 and SHAKE", sha3), Family("blake3", "BLAKE3", trees)]


def aead_families():
    key, nonce, aad = secret("chacha key", 32), secret("chacha nonce", 12), secret("aad", 20)
    plain = secret("plaintext", 100)
    gkey, gnonce = secret("gcm key", 32), secret("gcm nonce", 12)
    chacha = [("key", key)] + [(f"keystream block {c}", chacha_block(key, nonce, c))
                               for c in range(3)]
    chacha += list(zip(("clamped r", "s", "radix 2^13 factors", "radix 2^26 factors"),
                       poly_secrets(chacha_block(key, nonce, 0))))
    gcm = gcm_secrets(gkey, gnonce, len(plain), aad, plain)
    common = (literal("aad", aad), literal("plain", plain),
              "mut sealed: [100]u8 = zeroed\nmut opened: [100]u8 = zeroed\n"
              "mut tag: [16]u8 = zeroed\nmut forged: [16]u8 = zeroed\n")
    cdecl = (literal("chacha_key", key), literal("chacha_nonce", nonce)) + common
    gdecl = (literal("gcm_key", gkey), literal("gcm_nonce", gnonce)) + common
    seal_c = "    chacha.seal(chacha_key, chacha_nonce, aad, plain, sealed, tag)\n"
    seal_g = "    gcm.seal(gcm_key, gcm_nonce, aad, plain, sealed, tag)\n"
    open_c = """    ok := chacha.open(chacha_key, chacha_nonce, aad, sealed, opened, {tag})
    wrong = wrong or ok <> {want}
"""
    open_g = """    ok := gcm.open(gcm_key, gcm_nonce, aad, sealed, opened, {tag})
    wrong = wrong or ok <> {want}
"""
    forge = "    forged = tag\n    forged[0] = forged[0] ^ 1\n"
    ci, gi = ["core/chacha"], ["core/gcm"]
    return [
        Family("chacha", "ChaCha20-Poly1305", [
            Entry("chacha.seal", seal_c, chacha, None, cdecl, ci),
            Entry("chacha.open", seal_c + open_c.format(tag="tag", want="true"),
                  chacha, None, cdecl, ci),
            Entry("chacha.open refusing a tag",
                  seal_c + forge + open_c.format(tag="forged", want="false"),
                  chacha, None, cdecl, ci)]),
        Family("gcm", "AES-256-GCM", [
            Entry("gcm.seal", seal_g, gcm, None, gdecl, gi),
            Entry("gcm.open", seal_g + open_g.format(tag="tag", want="true"),
                  gcm, None, gdecl, gi),
            Entry("gcm.open refusing a tag",
                  seal_g + forge + open_g.format(tag="forged", want="false"),
                  gcm, None, gdecl, gi)], depth64=32768),
    ]


def curve_families():
    scalar, other, seed = secret("x25519 scalar", 32), secret("x25519 other", 32), \
        secret("ed25519 seed", 32)
    message = secret("ed25519 message", 40)
    base = bytes([9]) + bytes(31)
    public = x25519(other, base)
    shared = x25519(scalar, public)
    out = "mut output: [64]u8 = zeroed\n"
    xdecl = (literal("scalar", scalar), out)
    x = [("scalar", scalar), ("clamped scalar", clamp_x(scalar))]
    ed_names = ("expanded seed", "seed digest words", "nonce digest", "nonce digest words",
                "nonce")
    imports = ["core/curve25519"]
    #  The unoptimized curve images outgrow 32 KiB on the firmware lanes,
    #  so the fixtures name only the hosted targets, as the corpus rows
    #  with a profile limit do; the firmware lanes still run them at
    #  size and speed.
    hosted = tuple(t for t in TARGETS if t not in ("cortex-m0", "rv32", "xtensa"))
    return [
        Family("x25519", "X25519", [
            Entry("x25519 with the base point", """    base[0] = 9
    ok := curve25519.x25519(scalar, base, output[0..<32])
    wrong = wrong or not ok
""", x, None, xdecl + ("mut base: [32]u8 = zeroed\n",), imports),
            Entry("x25519 with a peer", """    ok := curve25519.x25519(scalar, peer, output[0..<32])
    wrong = wrong or not ok
""", x + [("shared secret", shared)], None, xdecl + (literal("peer", public),), imports),
            Entry("x25519 refusing a zero exchange", """    ok := curve25519.x25519(scalar, zero, output[0..<32])
    wrong = wrong or ok
""", x, None, xdecl + ("mut zero: [32]u8 = zeroed\n",), imports)], depth32=3712, depth64=32768,
            targets=hosted),
        Family("ed25519-public", "Ed25519 public keys", [
            Entry("curve25519.ed_public", """    curve25519.ed_public(seed, output[0..<32])
""", [("seed", seed)] + list(zip(ed_names, ed_secrets(seed, None))), None,
                  (literal("seed", seed), out), ["core/curve25519"])], depth32=3712, depth64=32768,
            targets=hosted),
        Family("ed25519-sign", "Ed25519 signing", [
            Entry("curve25519.ed_sign", """    curve25519.ed_sign(seed, message, output)
""", [("seed", seed)] + list(zip(ed_names, ed_secrets(seed, message))), None,
                  (literal("seed", seed), literal("message", message), out),
                  ["core/curve25519"])], depth32=3712, depth64=32768,
            targets=hosted),
    ]


def families():
    return [f for make in (hash_families, sponge_families, aead_families, curve_families)
            for f in make()]


SCANNER = """
--  How far below the probe each entry's frames may reach. The paint
--  covers it before each call, and a call that changes its lowest bytes
--  fails the program rather than leaving its deepest frames unsearched.
fixed if compiler.word_size == 64 or compiler.os <> freestanding then
    scan_depth: usize = {depth64}
    snapshot_size: usize = {depth64}
else
    scan_depth: usize = {depth32}
    snapshot_size: usize = {size32}
end if
paint_value: u8 = 0x5c
floor: usize = 64
window: usize = {window}

mut region_low: usize = 0
--  An entry's unexpected outcome, kept without a call and checked only
--  after the snapshot, so no check's frame overwrites what it left.
mut wrong: bool = false
mut snapshot: [snapshot_size]u8 = zeroed

--  Paint the region just below the probe and record where it starts. It
--  is called through a mutable function value, so no profile inlines it.
paint: () -> none =
    mut area: [scan_depth]u8 = zeroed
    unchecked begin
        --  i stays below the area's length.
        for i in usize(0)..<scan_depth do
            compiler.volatile_store(addr area[i], paint_value)
        end for
    end unchecked
    region_low = usize(addr area)
end paint
mut painter: () -> none = paint

--  The control: a copy of a key left in a local, which the scan must find.
leak: () -> none =
    mut copy: [32]u8 = zeroed
    unchecked begin
        --  The key is the secrets' first 32 bytes.
        for i in usize(0)..<32 do
            compiler.volatile_store(addr copy[i], secrets[i])
        end for
    end unchecked
end leak
"""

#  A family whose entries return no state searches only the region, so
#  its search reads the snapshot directly.
REGION_FOUND = """
--  Whether window bytes in a row of secret stand in the region; the
--  generator gives no secret shorter than the window.
found: (secret: []u8) -> (hit: bool) =
    hit = false
    unchecked begin
        --  j + m and k + m stay below each length, m below the window.
        for j in usize(0)..<(scan_depth - window + 1) do
            for k in usize(0)..<(lenof secret - window + 1) do
                mut m: usize = 0
                while m < window and snapshot[j + m] == secret[k + m] do
                    m = m + 1
                end while
                if m == window then
                    hit = true
                    return
                end if
            end for
        end for
    end unchecked
end found
"""

BYTES_AT = """
--  The size bytes from base, a view of a binding this program owns.
bytes_at: (base: usize, size: usize) -> (view: []u8) =
    first: ptr [1]u8 = ptr(base)
    view = first.val[0..<1]
    unchecked begin
        --  Each caller names a binding and its whole size.
        view = view[0..<size]
    end unchecked
end bytes_at
"""

FIXTURE_RESIDUE = """
--  Whether window bytes in a row of secret stand in haystack; the
--  generator gives no secret shorter than the window.
found: (haystack: []u8, secret: []u8) -> (hit: bool) =
    hit = false
{guard}    unchecked begin
        --  j + m and k + m stay below each length, m below the window.
        for j in usize(0)..<(lenof haystack - window + 1) do
            for k in usize(0)..<(lenof secret - window + 1) do
                mut m: usize = 0
                while m < window and haystack[j + m] == secret[k + m] do
                    m = m + 1
                end while
                if m == window then
                    hit = true
                    return
                end if
            end for
        end for
    end unchecked
end found
"""

REPORT_RESIDUE = """
--  The first offset from start of window bytes in a row of secret, or
--  lenof haystack.
search: (haystack: []u8, secret: []u8, start: usize) -> (at: usize) =
    at = lenof haystack
    return when lenof haystack < window or lenof secret < window
    for j in start..<(lenof haystack - window + 1) do
        for k in usize(0)..<(lenof secret - window + 1) do
            mut m: usize = 0
            while m < window and haystack[j + m] == secret[k + m] do
                m = m + 1
            end while
            if m == window then
                at = j
                return
            end if
        end for
    end for
end search

mut records: [512][5]usize = zeroed
mut recorded: usize = 0
mut overflowed: bool = false

record: (entry: usize, pattern: usize, place: usize, depth: usize, length: usize) -> none =
    if recorded == lenof records then
        overflowed = true
        return
    end if
    records[recorded] = [entry, pattern, place, depth, length]
    recorded = recorded + 1
end record

--  The longest run of bytes from at that stands in a row of secret: the
--  fixture's predicate, one contiguous piece of the secret.
extent: (haystack: []u8, secret: []u8, at: usize) -> (length: usize) =
    length = 0
    for k in usize(0)..<lenof secret do
        mut m: usize = 0
        while at + m < lenof haystack and k + m < lenof secret
                and haystack[at + m] == secret[k + m] do
            m = m + 1
        end while
        if m > length then
            length = m
        end if
    end for
end extent

--  Record every contiguous match in the region, by depth below its top,
--  and in the state, by offset.
residue: (entry: usize, pattern: usize, secret: []u8, state: []u8) -> (code: i32) =
    code = 0
    for place in usize(0)..<2 do
        haystack: []u8 = if place == 0 then snapshot[0..<scan_depth] else state end if
        --  Every start is tried, so a longer run that overlaps a shorter
        --  one is found; a run wholly inside a recorded one is not again.
        mut finish: usize = 0
        mut at := search(haystack, secret, 0)
        while at < lenof haystack do
            length := extent(haystack, secret, at)
            if at + length > finish then
                depth: usize = if place == 0 then scan_depth - at else at end if
                record(entry, pattern, place, depth, length)
                code = 100 + i32(entry)
                finish = at + length
            end if
            at = search(haystack, secret, at + 1)
        end while
    end for
end residue

digits: (inout line: [64]u8, inout used: usize, value: usize) -> none =
    mut scratch: [20]u8 = zeroed
    mut count: usize = 0
    mut rest := value
    while count == 0 or rest <> 0 do
        scratch[count] = u8(48 + rest % 10)
        rest = rest / 10
        count = count + 1
    end while
    while count > 0 do
        count = count - 1
        line[used] = scratch[count]
        used = used + 1
    end while
    line[used] = 32
    used = used + 1
end digits
"""

PROBE = """
--  Paint, call, copy the region without a call, then search the copy.
probe: (entry: usize) -> (code: i32) =
    wrong = false
    painter()
    runner(entry)
    code = 60 + i32(entry)
    unchecked begin
        --  i stays below the painted region's length, which the snapshot
        --  holds, and the floor lies inside it.
        for i in usize(0)..<scan_depth do
            cell: ptr u8 = ptr(region_low + i)
            snapshot[i] = compiler.volatile_load(cell)
        end for
        for i in usize(0)..<floor do
            return when snapshot[i] <> paint_value
        end for
    end unchecked
    code = 30 + i32(entry)
    return when wrong
    code = check(entry)
end probe
"""


def generate(family, report=False):
    out = [f"--  GENERATED by scripts/crypto/erasure.py from its {family.name} family; edit\n"
           "--  the generator and run `python3 scripts/crypto/erasure.py write`.\n"
           f"--  {family.summary}: after each public entry, no 16 bytes in a row\n"
           "--  of a secret stay on the stack below the caller or in the returned\n"
           "--  state. Entry 0 is the control the scan must find.\n"]
    imports = list(family.imports) + (["core/io", "hosted/blocking"] if report else [])
    out.append("".join(f"import {name}\n" for name in sorted(set(imports))))
    out.append(SCANNER.format(depth64=family.depth64, depth32=family.depth32, size32=family.size32,
                              window=REPORT_WINDOW if report else WINDOW))
    out.append(family.declarations + "\n")
    #  Every secret once, in one array; a row names an entry's pattern by
    #  where it lies, so an image carries each secret's bytes once.
    #  The control's key comes first, entry 0's one row.
    key = secret(f"{family.name} control", 32)

    def table(narrow):
        blob, offsets = bytearray(key), {key: 0}
        rows, notes = [(0, 0, 0, 32)], ["--  0.0 control: control key\n"]
        for e, entry in enumerate(family.entries, start=1):
            for p, (label, data) in enumerate(entry.patterns):
                if narrow and label.startswith(WIDE_ONLY):
                    continue
                if data not in offsets:
                    offsets[data] = len(blob)
                    blob += data
                start = offsets[data]
                rows.append((e, p, start, start + len(data)))
                notes.append(f"--  {e}.{p} {entry.name}: {label}\n")
        #  A fixture's row is its entry and where the secret lies; the
        #  report's names the pattern too.
        columns = 4 if report else 3
        cells = [row if report else (row[0],) + row[2:] for row in rows]
        return ("".join(notes) + literal("secrets", bytes(blob))
                + f"rows: [{len(rows)}][{columns}]usize = [\n    "
                + ",\n    ".join("[" + ", ".join(map(str, c)) + "]" for c in cells) + "]\n")

    wide, narrow = table(False), table(True)
    if report or wide == narrow:
        out.append(wide)
    else:
        #  A 32-bit image leaves out the layouts only the 64-bit kernels
        #  make, which its 32 KiB has no room for.
        def indent(text):
            return "".join("    " + line if line.strip() else line
                           for line in text.splitlines(keepends=True))
        out.append("fixed if compiler.word_size == 32 then\n" + indent(narrow)
                   + "else\n" + indent(wide) + "end if\n")
    out.append("\nrun: (entry: usize) -> none =\n    if entry == 0 then\n        leak()\n")
    for e, entry in enumerate(family.entries, start=1):
        out.append(f"    elsif entry == {e} then\n        run_{e}()\n")
    out.append("    end if\nend run\nmut runner: (entry: usize) -> none = run\n")
    for e, entry in enumerate(family.entries, start=1):
        out.append(f"\n--  {entry.name}\nrun_{e}: () -> none =\n{entry.call}end run_{e}\n")
    stateful = [(e, entry) for e, entry in enumerate(family.entries, start=1) if entry.state]
    #  An entry that returns no state passes an empty one.
    guard = "    return when lenof haystack < window\n" if stateful else ""
    if report:
        out.append(REPORT_RESIDUE)
    elif stateful:
        out.append(FIXTURE_RESIDUE.replace("{guard}", guard))
    else:
        out.append(REGION_FOUND)
    if stateful:
        out.append(BYTES_AT)
        out.append("\n--  The state an entry returns, or none.\n"
                   "held_by: (entry: usize) -> (held: []u8) =\n    held = snapshot[0..<0]\n")
        for i, (e, entry) in enumerate(stateful):
            out.append(f"    {'if' if i == 0 else 'elsif'} entry == {e} then\n"
                       f"        held = bytes_at(usize(addr {entry.state[0]}), "
                       f"sizeof {entry.state[1]})\n")
        out.append("    end if\nend held_by\n")
    #  A family whose entries return no state searches the region alone.
    held = ("    held := held_by(entry)\n" if stateful else
            "    held := snapshot[0..<0]\n" if report else "")
    if report:
        test = """        if rows[r][0] == entry then
            code = residue(entry, rows[r][1], secrets[rows[r][2]..<rows[r][3]], held)
        end if
"""
    elif stateful:
        test = """        if rows[r][0] == entry then
            secret := secrets[rows[r][1]..<rows[r][2]]
            if found(snapshot[0..<scan_depth], secret) then
                code = 100 + i32(entry)
            elsif found(held, secret) then
                code = 150 + i32(entry)
            end if
            return when code <> 0
        end if
"""
    else:
        test = """        unchecked begin
            --  The generator writes every row inside the secrets.
            if rows[r][0] == entry and found(secrets[rows[r][1]..<rows[r][2]]) then
                code = 100 + i32(entry)
                return
            end if
        end unchecked
"""
    out.append("""
--  Nonzero when the region or the entry's state holds one of its secrets.
check: (entry: usize) -> (code: i32) =
    code = 0
""" + held + """    for r in usize(0)..<lenof rows do
""" + test + """    end for
end check
""")
    out.append(PROBE)
    count = len(family.entries)
    if report:
        out.append(f"""
public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    for entry in usize(0)..<{count + 1} do
        verdict := probe(entry)
        if verdict >= 60 and verdict < 100 then
            record(entry, 999, 2, 0, 0)
        elsif verdict >= 30 and verdict < 60 then
            record(entry, 998, 2, 0, 0)
        end if
    end for
    code = 3
    return when overflowed
    mut line: [64]u8 = zeroed
    for i in usize(0)..<recorded do
        mut used: usize = 0
        for field in records[i] do
            digits(line, used, field)
        end for
        line[used - 1] = 10
        io.write(host, io.out(host), line[0..<used]) else begin return end
    end for
    code = 0
end main
""")
    else:
        out.append(f"""
public main: () -> (code: i32) =
    --  The control's copy must be found in the region, nothing else.
    code = 2
    return when probe(0) <> 100
    for entry in usize(1)..<{count + 1} do
        code = probe(entry)
        return when code <> 0
    end for
    code = 42
end main
""")
    return "".join(out)


META = """class: runtime
profiles: standard
summary: D7158 erasure scan of {summary}: after every public entry no 16 bytes in a row of a key, clamped scalar, round key or chaining word stay below the caller or in the returned state, and the scan finds a control's unwiped copy
root: ../../../../..
constructs: 0150, 0570, 1030
program: main.ldn
status: 42
targets: {targets}
"""


def fixture_files(family):
    directory = FIXTURES / f"crypto-erasure-{family.name}"
    return {directory / "main.ldn": generate(family),
            directory / "fixture.meta": META.format(summary=family.summary,
                                                    targets=", ".join(family.targets))}


def write(_args):
    for family in families():
        for path, text in fixture_files(family).items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            print(f"wrote {path.relative_to(ROOT)}")
    return 0


def check(_args):
    stale = []
    for family in families():
        for path, text in fixture_files(family).items():
            if not path.is_file() or path.read_text() != text:
                stale.append(str(path.relative_to(ROOT)))
    if stale:
        print("stale, run `python3 scripts/crypto/erasure.py write`: " + ", ".join(stale),
              file=sys.stderr)
        return 1
    print(f"erasure fixtures current: {len(families())} families")
    return 0


def compile_run(refine, source, target, profile, work, library=None, level=None):
    """Compile SOURCE for TARGET at PROFILE and run it; (status, output)."""
    optimize, specialize = profile.split("/")
    exe = Path(work) / f"{source.parent.name}-{target}-{optimize}-{specialize}"
    command = [str(refine), "compile", "-q", "--target", target, "--optimize", optimize,
               "--specialize", specialize, "--root", str(source.parent), "-o", str(exe)]
    if level is not None:
        command.append("--level=" + level)
    if library:
        command += ["--library", str(library)]
    built = subprocess.run(command + [str(source)], cwd=ROOT,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if built.returncode != 0:
        raise RuntimeError(f"{source} does not compile for {target} at {profile}:\n"
                           + built.stdout.decode())
    runner = HOSTED[target]
    if level is not None and runner:
        runner = runner + ["-cpu", "max"]
    done = subprocess.run(runner + [str(exe)], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=600)
    return done.returncode, done.stdout.decode()


def report_rows(refine, family, target, profile, work, library=None, level=None):
    directory = Path(work) / f"report-{family.name}"
    directory.mkdir(exist_ok=True)
    source = directory / "main.ldn"
    source.write_text(generate(family, report=True))
    status, text = compile_run(refine, source, target, profile, work, library, level)
    if status == 3:
        raise RuntimeError(f"{family.name} report on {target} {profile} found more matches "
                           "than it records; the report would be partial")
    if status != 0:
        raise RuntimeError(f"{family.name} report on {target} {profile} exited {status}: {text}")
    rows = []
    for line in text.splitlines():
        entry, pattern, place, depth, length = (int(v) for v in line.split())
        name = "control" if entry == 0 else family.entries[entry - 1].name
        if pattern == 999:
            label, where = "-", "reached the bottom of the region"
        elif pattern == 998:
            label, where = "-", "the call's outcome was not the one expected"
        else:
            label = "control key" if entry == 0 else family.entries[entry - 1].patterns[pattern][0]
            kind = "copy" if length >= WINDOW else "spilled word"
            where = (f"{kind} in the region, {length} bytes from {depth} below its top"
                     if place == 0 else f"{kind} in the returned state, {length} bytes at {depth}")
        rows.append((name, label, where))
    return rows


def report(args):
    failed = False
    configs = configurations(args)
    print("| family | target | level | profile | entry | secret | where |")
    print("|---|---|---|---|---|---|---|")
    with tempfile.TemporaryDirectory(prefix="landin-erasure-") as work:
        for family in families():
            for target, level in configs:
                for profile in PROFILES:
                    rows = report_rows(args.refine, family, target, profile, work, ROOT, level)
                    #  The control counts only as a contiguous copy in the
                    #  region; a floor failure fails whichever entry it is.
                    if not any(r[0] == "control" and r[2].startswith("copy in the region")
                               for r in rows):
                        failed = True
                        rows.append(("control", "-", "NOT FOUND"))
                    others = [r for r in rows if r[0] != "control" or r[1] == "-"]
                    for row in rows if args.all else others or [("every entry", "-", "clean")]:
                        print(f"| {family.name} | {target} | {level or 'default'} | {profile} | " + " | ".join(row) + " |")
                    failed = failed or any(target != "linux-rv64" or not r[2].startswith("spilled")
                                           for r in others)
    return 1 if failed else 0


#  The namespaces a copied library holds, what refine's --library names.
LIBRARY = ("core", "hosted", "platform", "numeric", "strings")
#  The wipe each control removes, the family whose scan must find what it
#  leaves, and the secret it must be found as.
CONTROLS = (
    ("core/sha3/sha3.ldn", "        raw: ptr mut [5 * sizeof u64]u8 = ptr(usize(addr row))\n"
     "        mem.zero_explicit(raw.val[0..<5 * sizeof u64])\n", "sha3",
     "row left by permutation"),
    ("core/blake3/blake3.ldn", "    erase(usize(addr block), sizeof output_block)\n", "blake3",
     "compression"),
    ("core/blake3/blake3.ldn", "    erase(usize(addr right), sizeof output_block)\n", "blake3",
     "compression"),
    ("core/blake3/blake3.ldn", "        erase(usize(addr top), sizeof output_block)\n", "blake3",
     "compression"),
    ("core/blake3/blake3.ldn", "        erase(usize(addr next), sizeof output_block)\n", "blake3",
     "compression"),
)
#  The 32-bit AEAD wipes (D8001-D8003), each removed from a copy compiled
#  with the 32-bit arms on this host (narrow_source), RV32's ChaCha shape:
#  the wipe, the text that stays in its place, the family and the secret.
NARROW_CONTROLS = (
    ("core/gcm/gcm.ldn", """            start += count
        end while
        for i in usize(0)..<8 do
            compiler.volatile_store(addr q[i], 0)
        end for
        compiler.compiler_barrier()
    end gcm_crypt
""", """            start += count
        end while
    end gcm_crypt
""", "gcm", "32-bit pair 8"),
    ("core/gcm/gcm.ldn", """        for i in usize(0)..<18 do
            compiler.volatile_store(addr c[i], 0)
        end for
""", "", "gcm", "32-bit GHASH sum"),
)


def narrow_source(text, arch):
    """TEXT with its word-size and architecture tests decided for the
    32-bit target ARCH, so this host compiles the 32-bit arms."""
    text, sizes = re.subn(r"\bcompiler\.word_size\b", "32", text)
    text, arches = re.subn(
        r"\bcompiler\.arch (==|<>) (\w+)",
        lambda m: "1 == 1" if (m[2] == arch) == (m[1] == "==") else "1 == 0", text)
    if not sizes or not arches or "compiler.arch" in text or "compiler.word_size" in text:
        raise ValueError("the 32-bit arms are no longer selected as expected")
    return text


def control(args):
    # The batch runs natively. Cross-level checks explicitly select the
    # targets whose toolchains and QEMU runners the development shell has.
    configs = (configurations(args) if getattr(args, "level", None) is not None
               or getattr(args, "accelerated", False) or getattr(args, "target", None)
               else [("linux-x86-64", None)])
    for target, level in configs:
        control_at(args.refine, target, level)
    return 0


def control_at(refine, target, level):
    found, total = [], 0
    controls = [(path, line, "", name, label, False) for path, line, name, label in CONTROLS]
    controls += [(*control, True) for control in NARROW_CONTROLS]
    with tempfile.TemporaryDirectory(prefix="landin-erasure-control-") as work:
        for n, (path, line, rest, name, label, narrow) in enumerate(controls):
            library = Path(work) / f"library-{n}"
            for part in LIBRARY:
                if (ROOT / part).is_dir():
                    shutil.copytree(ROOT / part, library / part)
            source = library / path
            text = source.read_text()
            # Both compile-time SHA-3 permutations wipe the same row.
            if text.count(line) != (2 if name == "sha3" else 1):
                raise RuntimeError(f"{path} no longer holds the wipe {line.strip()!r}")
            text = text.replace(line, rest)
            if narrow:
                text = narrow_source(text, "rv32")
            source.write_text(text)
            shown = next(row.strip() for row in line.splitlines() if "(" in row)
            family = next(f for f in families() if f.name == name)
            # Keep the removed-wipe control independent of the compiler's
            # module policy. The final path component still names the import.
            copied = library / "core" / "control" / name
            copied.parent.mkdir()
            (library / "core" / name).rename(copied)
            family.imports = [f"core/control/{name}" if m == f"core/{name}" else m
                              for m in family.imports]
            seen = 0
            for profile in PROFILES:
                rows = report_rows(refine, family, target, profile, work, library, level)
                hits = [r for r in rows if r[0] != "control" and r[1].startswith(label)
                        and r[2].startswith("copy")]
                seen += bool(hits)
                found.append(f"{Path(path).stem} {shown} {profile}: " + (
                    f"{hits[0][0]}, {hits[0][1]}, {hits[0][2]}" if hits else
                    "not seen at this profile"))
            #  At none/off a later frame can overwrite the copy before the
            #  probe reads it; a control no profile shows is a blind scan.
            if not seen:
                raise RuntimeError(f"removing {shown!r} from {path} left nothing "
                                   "the scan found at any profile")
            total += seen
    print(target, level or "default")
    print("\n".join(found))
    print(f"erasure controls found: {total} of {len(controls) * len(PROFILES)} profiles, "
          f"each of {len(controls)} at one at least")
    return 0


def main(argv=None):
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import lane_refine
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    lane_refine.argument(parser, required=False, environment=True,
                         help="the compiler (default $LANDIN_REFINE, else this shell's debug build)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("write", help="regenerate the fixtures")
    sub.add_parser("check", help="fail when a fixture differs from the generator's")
    one = sub.add_parser("report", help="print every match on the hosted Linux targets")
    one.add_argument("--all", action="store_true", help="print the control's matches too")
    removed = sub.add_parser("control", help="remove each named wipe and require the scan to find it")
    for command in (one, removed):
        command.add_argument("--target", action="append", choices=tuple(HOSTED))
        selection = command.add_mutually_exclusive_group()
        selection.add_argument("--level", help="compile and run at this hosted CPU level")
        selection.add_argument("--accelerated", action="store_true", help="all opt-in crypto levels")
    args = parser.parse_args(argv)
    if getattr(args, "level", None) is not None:
        try:
            configurations(args)
        except ValueError as error:
            parser.error(str(error))
    if args.command in ("report", "control") and args.refine is None:
        import os
        if os.environ.get("LANDIN_BUILD_TAG"):
            args.refine = ROOT / "compiler/ada/build" / os.environ["LANDIN_BUILD_TAG"] / "debug/bin/refine"
        else:
            parser.error("name the compiler with --refine or $LANDIN_REFINE")
    return {"write": write, "check": check, "report": report, "control": control}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
