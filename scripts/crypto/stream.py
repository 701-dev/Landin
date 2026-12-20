"""Reproducible split-update comparisons with wolfCrypt and BLAKE3 vectors."""
import ctypes as c
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path
import random


SEED = 0x5EED
BLAKE3 = Path(__file__).resolve().parents[2] / "compiler/tests/crypto/blake3/test_vectors.json"
PIN = "dcb91ea8accc77e6d6e632af7cdc1a99a9f3ae78cf648da595c7d064db32f624"
# Order is the ABI of stream.ldn. Block or rate, digest bytes (zero for XOFs).
ALGORITHMS = {
    "Sha256": (64, 32), "Sha512": (128, 64),
    "Sha3_224": (144, 28), "Sha3_256": (136, 32),
    "Sha3_384": (104, 48), "Sha3_512": (72, 64),
    "Shake128": (168, 0), "Shake256": (136, 0),
    "Blake3": (64, 0),
    "Hmac256": (64, 32), "Hmac512": (128, 64),
    "Hkdf256": (64, 32), "Hkdf512": (128, 64),
}
P, U = c.c_void_p, c.c_uint32


@dataclass(frozen=True)
class Case:
    name: str
    message: bytes
    sizes: tuple
    width: int
    key: bytes = b""
    info: bytes = b""


def split(rng, length, block):
    sizes = [0]
    while length:
        size = rng.randint(1, min(length, 2 * block + 1))
        sizes.append(size)
        length -= size
    sizes.insert(rng.randrange(len(sizes) + 1), 0)
    return tuple(sizes)


def cases(name, seed=SEED):
    rng = random.Random(f"{seed}/{name}")
    block, width = ALGORITHMS[name]
    if name == "Blake3":
        raw = BLAKE3.read_bytes()
        if hashlib.sha256(raw).hexdigest() != PIN:
            raise ValueError("expected pinned BLAKE3 vectors")
        for row in json.loads(raw)["cases"]:
            size = row["input_len"]
            msg = bytes(i % 251 for i in range(size))
            expected = bytes.fromhex(row["hash"])
            for n in (32, len(expected)):
                yield Case(name, msg, split(rng, size, block), n), expected[:n]
        return

    edges = [block, 2 * block]
    if width and not name.startswith("Sha3_"):
        padding = block - block // 8
        edges.extend([padding, block + padding])
    lengths = [0, 1, *(edge + d for edge in edges for d in (-1, 0, 1))]
    lengths.extend(rng.randrange(4097) for _ in range((114 if width else 108) - len(lengths)))
    for i, size in enumerate(lengths):
        key = info = b""
        n = width
        if not width:
            n = (block - 1, block, block + 1, 2 * block + 1)[i % 4]
        if name.startswith("H"):
            key = rng.randbytes((1, block - 1, block, block + 1, 2 * block)[i % 5])
        if name.startswith("Hkdf"):
            info = rng.randbytes(rng.randrange(129))
            n = (1, width - 1, width, width + 1, 2 * width + 1)[i % 5]
        yield Case(name, rng.randbytes(size), split(rng, size, block), n, key, info), None


def wolf(library, case):
    name, msg, key = case.name, case.message, case.key
    out = c.create_string_buffer(case.width)
    if name.startswith("Hmac"):
        digest = getattr(library, "wolfSSL_EVP_sha" + name[-3:])
        digest.restype = P
        function = library.wolfSSL_HMAC
        function.argtypes = [P, P, c.c_int, P, c.c_int, P, c.POINTER(U)]
        function.restype = P
        size = U()
        result = function(digest(), key, len(key), msg, len(msg), out, c.byref(size))
        if not result or size.value != case.width:
            raise ValueError(f"wolfSSL {name} failed")
        return out.raw
    if name.startswith("Hkdf"):
        # WC_HASH_TYPE_SHA256 and WC_HASH_TYPE_SHA512 in the pinned non-FIPS build.
        kind = 6 if name == "Hkdf256" else 8
        function = library.wc_HKDF
        function.argtypes = [c.c_int, P, U, P, U, P, U, P, U]
        status = function(kind, msg, len(msg), key, len(key), case.info, len(case.info), out, case.width)
    else:
        function = getattr(library, "wc_" + name + "Hash")
        xof = name.startswith("Shake")
        function.argtypes = [P, U, P] + ([U] if xof else [])
        status = function(msg, len(msg), out, *([case.width] if xof else []))
    if status:
        raise ValueError(f"wolfSSL {name} returned {status}")
    return out.raw


def native(library):
    function = library.candidate_stream
    function.argtypes = [U, P, U, P, U, P, U, P, U, P, U]

    def call(case):
        if not case.sizes or sum(case.sizes) != len(case.message) or min(case.sizes) < 0:
            raise ValueError("invalid partition")
        values = case.message, case.key, case.info
        msg, key, info = buffers = [c.create_string_buffer(x) for x in values]
        sizes = (U * len(case.sizes))(*case.sizes)
        out = c.create_string_buffer(b"\xa5" * (case.width + 1))
        status = function(list(ALGORITHMS).index(case.name) + 1, msg, len(case.message),
                          sizes, len(sizes), key, len(case.key), info, len(case.info), out, case.width)
        if status or out.raw[case.width:] != b"\xa5\0":
            raise ValueError(f"{case.name} returned {status} or wrote past output")
        if tuple(sizes) != case.sizes or any(buf.raw != v + b"\0" for buf, v in zip(buffers, values)):
            raise ValueError(f"{case.name} modified input")
        return out.raw[:case.width]

    return call


def minimize(case, differs):
    """Keep a failing prefix, then remove redundant update boundaries."""
    if case.name != "Blake3":  # Only the published messages have an oracle.
        step = len(case.message)
        while step:
            length = len(case.message) - step
            if length >= 0:
                remaining = length
                sizes = []
                for n in case.sizes:
                    sizes.append(min(n, remaining))
                    remaining -= sizes[-1]
                shorter = replace(case, message=case.message[:length], sizes=tuple(sizes))
                if differs(shorter):
                    case = shorter
            step //= 2
    i = 0
    while i + 1 < len(case.sizes):
        s = case.sizes
        merged = replace(case, sizes=s[:i] + (s[i] + s[i + 1],) + s[i + 2:])
        if differs(merged):
            case = merged
        else:
            i += 1
    if not differs(case):
        raise ValueError(f"{case.name} mismatch did not replay")
    return case


def compare(library, candidate):
    counts = {}
    for name in ALGORITHMS:
        count = 0
        for index, (case, expected) in enumerate(cases(name)):
            def differs(test):
                return candidate(test) != (expected if expected is not None else wolf(library, test))

            if differs(case):
                small = minimize(case, differs)
                raise ValueError(f"{name} mismatch seed {SEED} case {index}, replay prefix "
                                 f"{len(small.message)}, updates {small.sizes}, output {small.width}")
            count += 1
        counts[name] = count
    return counts


def padding_control(library, broken):
    # Begin with a multi-update input just beyond the padding threshold.
    case = next(c for c, _ in cases("Sha256") if len(c.message) == 57)

    def differs(test):
        return broken(test) != wolf(library, test)

    if not differs(case):
        raise ValueError("missed SHA-256 padding fault")
    small = minimize(case, differs)
    if small.message or small.sizes != (0,):
        raise ValueError("padding fault did not replay on the empty message")
