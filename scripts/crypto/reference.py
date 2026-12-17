"""Differential SHA-256 smoke and end-to-end throughput against wolfSSL.

The optional candidate library exports
int candidate_sha256(const unsigned char *msg, uint32_t len, unsigned char *out)
and writes 32 bytes on success (return code zero). The default hashlib control
checks the machinery before a Landin implementation is available. Measurements
include wrapper and allocation costs and are unsuitable for leakage tests.
"""
import argparse
import ctypes
import hashlib
from pathlib import Path
import random
from statistics import median
import timeit


def native_hash(function):
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    function.restype = ctypes.c_int

    def digest(message):
        if len(message) > 0xffffffff:
            raise ValueError("message too long for the one-shot adapter")
        # A native write must never alter the Python bytes shared by the callers.
        source = ctypes.create_string_buffer(message)
        output = ctypes.create_string_buffer(32)
        status = function(source, len(message), output)
        if source.raw != message + b"\0":
            raise ValueError(f"{function.__name__} modified its input")
        if status:
            raise ValueError(f"{function.__name__} returned {status}")
        return output.raw

    return digest


def differential(reference, candidate):
    rng = random.Random(0)
    lengths = [0, 1, 55, 56, 63, 64, 65, 119, 120, 127, 128, 129, 65536]
    lengths.extend(rng.randrange(4097) for _ in range(100))
    for index, length in enumerate(lengths):
        message = rng.randbytes(length)
        expected = reference(message)
        if candidate(message) != expected:
            raise ValueError(f"SHA-256 mismatch at case {index}, {length} bytes")
    return len(lengths)


def benchmark(name, digest):
    message = bytes(range(256)) * 256
    count = 256
    times = timeit.repeat(lambda: digest(message), repeat=5, number=count)
    rate = len(message) * count / median(times) / (1024 * 1024)
    print(f"{name} SHA-256 median {rate:.2f} MiB/s (5 x {count} x 64 KiB, wrappers included)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wolfssl", type=Path, required=True, help="wolfSSL shared library")
    parser.add_argument("--candidate", type=Path, help="shared library exporting candidate_sha256")
    args = parser.parse_args()
    try:
        wolf = ctypes.CDLL(str(args.wolfssl.resolve()))
        wolf.wolfSSL_lib_version.restype = ctypes.c_char_p
        version = wolf.wolfSSL_lib_version().decode()
        reference = native_hash(wolf.wc_Sha256Hash)
        if args.candidate:
            candidate = native_hash(ctypes.CDLL(str(args.candidate.resolve())).candidate_sha256)
            label = str(args.candidate)
        else:
            def candidate(message):
                return hashlib.sha256(message).digest()

            label = "hashlib control"
        count = differential(reference, candidate)
        print(f"PASS {count} SHA-256 comparisons with wolfSSL {version} against {label}")
        benchmark("wolfSSL", reference)
        benchmark(label, candidate)
    except (OSError, AttributeError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
