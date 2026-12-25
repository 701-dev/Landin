"""Check the native curve.ldn adapter and compare with wolfSSL.

Use x25519_test.json and ed25519_test.json from C2SP/wycheproof
cb2308fa39a7451e03405ef4796d62dc9924d82d, testvectors_v1.
Run --million separately for the long RFC 7748 iteration test.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import random
from statistics import median
import timeit

if __package__:
    from .curve_rfc import ED25519, ITERATIONS, X25519
else:
    from curve_rfc import ED25519, ITERATIONS, X25519


DIGESTS = {
    "x25519_test.json": "35c3f5231cf25cc640b524d403461deee9e49441d5d915a3a25b2c8ff5adbe7d",
    "ed25519_test.json": "ea80ffebac085e21cb9d3e903e7fa2b448d96702da5b31f061d0b83b430b74b3",
}
BASE = b"\x09" + bytes(31)
P, U, I = c.c_void_p, c.c_uint32, c.c_int


@contextmanager
def buffers(key, *others, size=0):
    """Private, non-null copies even for empty messages. All data are synthetic."""
    values = (key, *others)
    if len(key) != 32 or any(len(value) >= 2**32 for value in values):
        raise ValueError("invalid input length")
    inputs = [c.create_string_buffer(value) for value in values]
    output = c.create_string_buffer(b"\xa5" * (size + 1), size + 1)
    yield (*inputs, output) if size else inputs
    if any(buf.raw != value + b"\0" for buf, value in zip(inputs, values)):
        raise ValueError("modified input")
    if output.raw[-1] != 0xa5:
        raise ValueError("write past output")


class Candidate:
    def __init__(self, path):
        self.lib = lib = c.CDLL(str(path.resolve()))
        lib.candidate_x25519.argtypes = [P, P, P]
        lib.candidate_ed_public.argtypes = [P, P]
        lib.candidate_ed_public.restype = None
        lib.candidate_ed_sign.argtypes = [P, P, U, P]
        lib.candidate_ed_sign.restype = None
        lib.candidate_ed_valid_key.argtypes = [P, U]
        lib.candidate_ed_verify.argtypes = [P, P, U, P, U]

    def exchange(self, scalar, peer):
        if len(peer) != 32:
            raise ValueError("invalid peer length")
        with buffers(scalar, peer, size=32) as (k, u, out):
            status = self.lib.candidate_x25519(k, u, out)
            result = out.raw[:-1]
            if status != int(result == bytes(32)):
                raise ValueError(f"wrong X25519 status {status}")
            return result

    def public(self, seed):
        with buffers(seed, size=32) as (s, out):
            self.lib.candidate_ed_public(s, out)
            return out.raw[:-1]

    def sign(self, seed, message):
        with buffers(seed, message, size=64) as (s, m, out):
            self.lib.candidate_ed_sign(s, m, len(message), out)
            return out.raw[:-1]

    def valid_key(self, key):
        if len(key) > 32:
            raise ValueError("key too large for the test buffer")
        with buffers(key.ljust(32, b"\0")) as (k,):
            status = self.lib.candidate_ed_valid_key(k, len(key))
            if status not in (0, 1):
                raise ValueError(f"wrong Ed25519 key status {status}")
            return status == 0

    def verify(self, key, message, signature):
        with buffers(key, message, signature) as (k, m, sig):
            status = self.lib.candidate_ed_verify(k, m, len(message), sig, len(signature))
            if status not in (0, 1):
                raise ValueError(f"wrong Ed25519 status {status}")
            return status == 0


def check(status):
    if status:
        raise ValueError(f"wolfSSL error {status}")


class Wolf:
    def __init__(self, path):
        self.lib = lib = c.CDLL(str(path.resolve()))
        lib.wolfSSL_lib_version.restype = c.c_char_p
        print("wolfSSL", lib.wolfSSL_lib_version().decode())
        lib.wc_curve25519_generic.argtypes = [I, P, I, P, I, P]
        lib.wc_ed25519_new.argtypes = [P, I, c.POINTER(I)]
        lib.wc_ed25519_new.restype = P
        lib.wc_ed25519_delete.argtypes = [P, c.POINTER(P)]
        lib.wc_ed25519_import_private_only.argtypes = [P, U, P]
        lib.wc_ed25519_make_public.argtypes = [P, P, U]
        lib.wc_ed25519_import_public_ex.argtypes = [P, U, P, I]
        lib.wc_ed25519_sign_msg.argtypes = [P, U, P, c.POINTER(U), P]
        lib.wc_ed25519_verify_msg.argtypes = [P, U, P, U, c.POINTER(I), P]

    def exchange(self, scalar, peer):
        # The generic wolfCrypt entry point expects a clamped scalar.
        if len(scalar) != 32 or len(peer) != 32:
            raise ValueError("invalid X25519 dimensions")
        k = bytearray(scalar)
        k[0] &= 248
        k[31] = (k[31] & 127) | 64
        # Decode the u-coordinate as RFC 7748 requires, ignoring bit 255.
        u_bytes = peer[:31] + bytes([peer[31] & 127])
        with buffers(bytes(k), u_bytes, size=32) as (secret, u, out):
            check(self.lib.wc_curve25519_generic(32, out, 32, secret, 32, u))
            return out.raw[:-1]

    @contextmanager
    def key(self):
        status = I()
        key = self.lib.wc_ed25519_new(None, -2, c.byref(status))  # INVALID_DEVID
        if not key:
            raise ValueError(f"wc_ed25519_new failed ({status.value})")
        try:
            yield key
        finally:
            check(self.lib.wc_ed25519_delete(key, None))

    def public(self, seed):
        with self.key() as key, buffers(seed, size=32) as (s, out):
            check(self.lib.wc_ed25519_import_private_only(s, 32, key))
            check(self.lib.wc_ed25519_make_public(key, out, 32))
            return out.raw[:-1]

    def sign(self, seed, message):
        with self.key() as key, buffers(seed, message, size=64) as (s, m, out):
            public = c.create_string_buffer(32)
            check(self.lib.wc_ed25519_import_private_only(s, 32, key))
            check(self.lib.wc_ed25519_make_public(key, public, 32))
            # The public key just derived from this seed is trusted.
            check(self.lib.wc_ed25519_import_public_ex(public, 32, key, 1))
            length = U(64)
            check(self.lib.wc_ed25519_sign_msg(m, len(message), out, c.byref(length), key))
            if length.value != 64:
                raise ValueError("wrong signature size")
            return out.raw[:-1]

    def verify(self, public, message, signature):
        with self.key() as key, buffers(public, message, signature) as (k, m, sig):
            check(self.lib.wc_ed25519_import_public_ex(k, 32, key, 0))
            valid = I()
            status = self.lib.wc_ed25519_verify_msg(
                sig, len(signature), m, len(message), c.byref(valid), key)
            if (status, valid.value) == (-229, 0):  # SIG_VERIFY_E
                return False
            check(status)
            if valid.value != 1:
                raise ValueError("unexpected wolfSSL verification result")
            return True


def chain(impl, state, start, end):
    k, u = state
    for i in range(start + 1, end + 1):
        k, u = impl.exchange(k, u), k
        if i in ITERATIONS and k.hex() != ITERATIONS[i]:
            raise ValueError(f"RFC 7748 iteration {i} mismatch")
    return k, u


def million(candidate, wolf):
    # Split the serial chain at independently computed checkpoints. Both
    # state words at each boundary must match, so each segment starts with
    # exactly the previous segment's Landin outputs.
    state = BASE, BASE
    jobs = []
    with ThreadPoolExecutor(max_workers=min(12, os.cpu_count() or 1)) as workers:
        for start in range(0, 1_000_000, 10_000):
            end = start + 10_000
            job = workers.submit(chain, candidate, state, start, end)
            state = chain(wolf, state, start, end)
            jobs.append((end, job, state))
        for end, job, expected in jobs:
            if job.result() != expected:
                raise ValueError(f"RFC 7748 state mismatch at {end}")
    print("PASS RFC 7748 iterations 1, 1000, 1000000 and 100 wolfSSL checkpoints")
    return len(jobs)


def rfc(impl):
    if len(X25519) != 6 or len(ED25519) != 5:
        raise ValueError("incomplete RFC vectors")
    for i, vector in enumerate(X25519, 1):
        scalar, peer, expected = map(bytes.fromhex, vector)
        if impl.exchange(scalar, peer) != expected:
            raise ValueError(f"RFC 7748 vector {i} mismatch")
    chain(impl, (BASE, BASE), 0, 1000)
    print("PASS RFC 7748 two X25519 vectors, both key pairs and exchanges, iterations 1 and 1000")
    for vector in ED25519:
        seed, key, msg, sig = map(bytes.fromhex, vector)
        if (impl.public(seed) != key or impl.sign(seed, msg) != sig or
                not impl.verify(key, msg, sig)):
            raise ValueError(f"RFC 8032 mismatch at {len(msg)} message bytes")
    print("PASS RFC 8032 section 7.1 five public keys, signatures and verifications")
    return len(X25519), len(ED25519)


def cases(directory, filename):
    raw = (directory / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGESTS[filename]:
        raise ValueError(f"expected pinned {filename}")
    document = json.loads(raw)
    seen = set()
    for group in document["testGroups"]:
        for test in group["tests"]:
            if test["tcId"] in seen:
                raise ValueError(f"duplicate {filename} tcId {test['tcId']}")
            seen.add(test["tcId"])
            yield group, test
    if len(seen) != document["numberOfTests"]:
        raise ValueError(f"incomplete {filename}")


def wycheproof(candidate, directory):
    counts = Counter()
    zero = 0
    for _, test in cases(directory, "x25519_test.json"):
        scalar, peer, expected = (bytes.fromhex(test[k]) for k in ("private", "public", "shared"))
        if candidate.exchange(scalar, peer) != expected:
            raise ValueError(f"X25519 mismatch at tcId {test['tcId']}")
        counts[test["result"]] += 1
        zero += expected == bytes(32)
    print(f"PASS X25519 Wycheproof {counts['valid']} valid, {counts['acceptable']} acceptable, "
          f"{zero} zero results refused")
    x25519 = sum(counts.values()), zero

    # Of the 29 acceptable cases the 21 under a mixed-order key satisfy
    # the cofactorless equation with the challenge reduced modulo L
    # (D7942); the eight under a small-order key are refused.
    mixed = set(range(160, 181))
    counts.clear()
    accepted = 0
    for group, test in cases(directory, "ed25519_test.json"):
        public = bytes.fromhex(group["publicKey"]["pk"])
        msg, sig = (bytes.fromhex(test[k]) for k in ("msg", "sig"))
        optional = test["result"] == "acceptable"
        expected = test["result"] == "valid" or (optional and test["tcId"] in mixed)
        if candidate.verify(public, msg, sig) != expected:
            raise ValueError(f"Ed25519 mismatch at tcId {test['tcId']}")
        counts[test["result"]] += 1
        accepted += optional and expected
    print(f"PASS Ed25519 Wycheproof {counts['valid']} valid, {counts['invalid']} invalid, "
          f"{counts['acceptable']} acceptable ({accepted} accepted, "
          f"{counts['acceptable'] - accepted} refused)")
    return x25519, dict(counts), accepted


def compare(candidate, wolf, *, corpus_seed=0):
    rng = random.Random(corpus_seed)
    lengths = [0, 1, 47, 48, 79, 80, 111, 112, 127, 128, 129, 4096]
    lengths.extend(rng.randrange(4097) for _ in range(100))
    for i, size in enumerate(lengths):
        secret, other = rng.randbytes(32), rng.randbytes(32)
        peer = wolf.exchange(other, BASE)
        public = wolf.exchange(secret, BASE)
        shared = wolf.exchange(secret, peer)
        if (candidate.exchange(secret, BASE) != public or
                candidate.exchange(secret, peer) != shared or
                candidate.exchange(other, public) != shared):
            raise ValueError(f"X25519 mismatch at case {i}")
        seed, msg = rng.randbytes(32), rng.randbytes(size)
        key = wolf.public(seed)
        sig = wolf.sign(seed, msg)
        # Flip a bit of R, leaving S canonical.
        bad = bytearray(sig)
        bad[i % 32] ^= 1 << ((i // 32) % 8)
        bad = bytes(bad)
        if (candidate.public(seed) != key or candidate.sign(seed, msg) != sig or
                not wolf.verify(key, msg, sig) or not candidate.verify(key, msg, sig) or
                wolf.verify(key, msg, bad) or candidate.verify(key, msg, bad)):
            raise ValueError(f"Ed25519 mismatch at case {i}")
    print(f"PASS {len(lengths)} wolfSSL comparisons per algorithm "
          "(key derivation, exchange both ways, signing, valid and corrupted signatures)")
    return len(lengths)


def benchmark(candidate, wolf):
    seed, msg = bytes(range(32)), bytes(range(64))
    peer = wolf.exchange(bytes(32), BASE)
    key, sig = wolf.public(seed), wolf.sign(seed, msg)
    print("Median microseconds per call, 5 x 16 calls, 64-byte message, wrappers included")
    for operation, args in (("exchange", (seed, peer)), ("public", (seed,)),
                            ("sign", (seed, msg)), ("verify", (key, msg, sig))):
        for label, impl in (("wolfSSL", wolf), ("Landin", candidate)):
            function = getattr(impl, operation)
            if function(*args) != getattr(wolf, operation)(*args):
                raise ValueError(f"{operation} benchmark input mismatch")
            samples = timeit.repeat(lambda: function(*args), repeat=5, number=16)
            print(f"{operation} {label} {median(samples) * 1e6 / 16:.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wolfssl", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--wycheproof", type=Path)
    parser.add_argument("--million", action="store_true", help="run only RFC 7748's long chain")
    args = parser.parse_args()
    if not args.million and not args.wycheproof:
        parser.error("--wycheproof is required unless running --million")
    candidate, wolf = Candidate(args.candidate), Wolf(args.wolfssl)
    if args.million:
        million(candidate, wolf)
    else:
        rfc(candidate)
        wycheproof(candidate, args.wycheproof)
        compare(candidate, wolf)
        benchmark(candidate, wolf)


if __name__ == "__main__":
    main()
