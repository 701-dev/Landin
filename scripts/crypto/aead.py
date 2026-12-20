"""Check Landin AEAD against Wycheproof and wolfSSL, then time sealing.

Supply the directory containing both unmodified testvectors_v1 JSON files
from C2SP/wycheproof commit cb2308fa39a7451e03405ef4796d62dc9924d82d.
Only 96-bit nonces and 128-bit tags are in scope.
"""
import argparse
import ctypes as c
import hashlib
import json
from pathlib import Path
import random
from statistics import median
import timeit


FILES = {
    "chacha20_poly1305_test.json": "fe61d25f90e1bde4461d00eafe61049e5f29bd999f36b766df9cda90906ad53d",
    "aes_gcm_test.json": "985e5ecc172e181eaf49e89508b9470dcf478002eb7e8559c707eb42dc97dfe7",
}
# Algorithm zero denotes ChaCha20-Poly1305, otherwise AES key bytes.
COUNTS = {0: (256, 60), 16: (40, 27), 24: (37, 27), 32: (39, 27)}
P, U = c.c_void_p, c.c_uint32


def name(algorithm):
    return f"AES-{8 * algorithm}-GCM" if algorithm else "ChaCha20-Poly1305"


def wolf_seal(library):
    library.wc_ChaCha20Poly1305_Encrypt.argtypes = [P, P, P, U, P, U, P, P]
    library.wc_AesNew.argtypes = [P, c.c_int, c.POINTER(c.c_int)]
    library.wc_AesNew.restype = P
    library.wc_AesDelete.argtypes = [P, c.POINTER(P)]
    library.wc_AesGcmSetKey.argtypes = [P, P, U]
    library.wc_AesGcmEncrypt.argtypes = [P, P, P, U, P, U, P, U, P, U]

    def seal(algorithm, key, nonce, aad, message, size, output, tag):
        if not algorithm:
            return library.wc_ChaCha20Poly1305_Encrypt(
                key, nonce, aad, len(aad) - 1, message, size, output, tag)
        status = c.c_int()
        aes = library.wc_AesNew(None, -2, c.byref(status))  # INVALID_DEVID
        if not aes:
            raise ValueError(f"wc_AesNew failed ({status.value})")
        try:
            return (library.wc_AesGcmSetKey(aes, key, algorithm) or
                    library.wc_AesGcmEncrypt(aes, output, message, size, nonce, 12,
                                              tag, 16, aad, len(aad) - 1))
        finally:
            library.wc_AesDelete(aes, None)

    return seal


def landin_call(library, decrypt):
    function = library.candidate_aead
    function.argtypes = [U, U, P, P, P, U, P, U, P, P]

    def call(algorithm, key, nonce, aad, message, size, output, tag):
        return function(algorithm, decrypt, key, nonce, aad, len(aad) - 1,
                        message, size, output, tag)

    return call


def invoke(function, algorithm, key, nonce, aad, data, tag=None):
    if (len(key) != (algorithm or 32) or len(nonce) != 12 or
            (tag is not None and len(tag) != 16) or max(len(data), len(aad)) >= 2**32):
        raise ValueError("unexpected AEAD input dimensions")
    inputs = key, nonce, aad, data
    # create_string_buffer appends a zero, even for an empty byte string.
    buffers = [c.create_string_buffer(value) for value in inputs]
    sentinel = b"\xa5" * len(data)
    output = c.create_string_buffer(sentinel)
    mac = c.create_string_buffer(tag if tag is not None else bytes(16))
    status = function(algorithm, *buffers, len(data), output, mac)
    if any(buf.raw != value + b"\0" for buf, value in zip(buffers, inputs)):
        raise ValueError("modified AEAD input")
    if output.raw[-1] or mac.raw[-1]:
        raise ValueError("write past AEAD output")
    if tag is None:
        if status:
            raise ValueError(f"seal returned {status}")
        return output.raw[:-1], mac.raw[:-1]
    if mac.raw[:-1] != tag or status not in (0, 1):
        raise ValueError(f"invalid open result ({status})")
    if status and output.raw[:-1] != sentinel:
        raise ValueError("open wrote output on failure")
    return None if status else output.raw[:-1]


def vectors(directory, seal, unseal):
    counts = {algorithm: [0, 0] for algorithm in COUNTS}
    for filename, digest in FILES.items():
        raw = (directory / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"expected pinned {filename}")
        skipped = 0
        for group in json.loads(raw)["testGroups"]:
            if group["ivSize"] != 96:
                skipped += len(group["tests"])
                continue
            algorithm = group["keySize"] // 8 if filename.startswith("aes") else 0
            for test in group["tests"]:
                key, nonce, aad, msg, ct, tag = (bytes.fromhex(test[k]) for k in
                                                ("key", "iv", "aad", "msg", "ct", "tag"))
                valid = test["result"] == "valid"
                args = algorithm, key, nonce, aad
                if ((valid and invoke(seal, *args, msg) != (ct, tag)) or
                        invoke(unseal, *args, ct, tag) != (msg if valid else None)):
                    raise ValueError(f"{filename} mismatch at tcId {test['tcId']}")
                counts[algorithm][int(not valid)] += 1
        print(f"{filename} excluded {skipped} cases with non-96-bit IVs")
    for algorithm, (valid, invalid) in counts.items():
        if (valid, invalid) != COUNTS[algorithm]:
            raise ValueError("incomplete Wycheproof coverage")
        print(f"PASS {name(algorithm)} Wycheproof {valid} valid, {invalid} invalid")
    return {name(algorithm): tuple(pair) for algorithm, pair in counts.items()}


def compare(algorithm, wolf, seal, unseal, *, corpus_seed=0):
    rng = random.Random(corpus_seed)
    lengths = [0, 1, 15, 16, 17, 31, 32, 33, 63, 64, 65, 4096]
    lengths.extend(rng.randrange(4097) for _ in range(100))
    for index, size in enumerate(lengths):
        args = (algorithm, rng.randbytes(algorithm or 32), rng.randbytes(12),
                rng.randbytes(lengths[index % 11] if index < 12 else rng.randrange(257)))
        msg = rng.randbytes(size)
        ct, tag = invoke(wolf, *args, msg)
        bad = bytearray(tag)
        bad[index % 16] ^= 1
        if (invoke(seal, *args, msg) != (ct, tag) or
                invoke(unseal, *args, ct, tag) != msg or
                invoke(unseal, *args, ct, bytes(bad)) is not None):
            raise ValueError(f"{name(algorithm)} mismatch at case {index}")
    print(f"PASS {name(algorithm)} {len(lengths)} wolfSSL comparisons")
    return len(lengths)


def benchmark(algorithm, label, seal):
    message = bytes(range(256)) * 16
    args = algorithm, bytes(algorithm or 32), bytes(12), bytes(13), message
    times = timeit.repeat(lambda: invoke(seal, *args), repeat=5, number=16)
    rate = len(message) * 16 / median(times) / (1024 * 1024)
    print(f"{name(algorithm)} {label} seal median {rate:.3f} MiB/s "
          "(5 x 16 x 4 KiB, 13 bytes AAD, wrappers included)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wolfssl", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--wycheproof", type=Path, required=True)
    args = parser.parse_args()
    library = c.CDLL(str(args.wolfssl.resolve()))
    library.wolfSSL_lib_version.restype = c.c_char_p
    print("wolfSSL", library.wolfSSL_lib_version().decode())
    wolf = wolf_seal(library)
    candidate = c.CDLL(str(args.candidate.resolve()))
    seal, unseal = landin_call(candidate, False), landin_call(candidate, True)
    vectors(args.wycheproof, seal, unseal)
    for algorithm in COUNTS:
        compare(algorithm, wolf, seal, unseal)
        benchmark(algorithm, "wolfSSL", wolf)
        benchmark(algorithm, "Landin", seal)


if __name__ == "__main__":
    main()
