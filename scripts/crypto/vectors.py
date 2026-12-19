"""Run NIST byte-oriented SHA-256 and Wycheproof HMACSHA256 and HMACSHA512 vectors.

With no files, run the embedded excerpts. Supply either or both full files
to run those instead. The command checks the runner using standard-library
controls. Pass a digest or a tag verifier to the run_* functions to test a
new implementation. A verifier takes (key, message, tag) and returns bool.
"""
import argparse
import ctypes
import hashlib
import hmac
import json
from pathlib import Path


# NIST CAVP shabytetestvectors.zip, SHA-256 of each file with LF endings.
NIST_COUNTS = {
    "aaf8115ef18263c52a7d2478d72b37dea30b25a1f7d0497136fbf7950715c587": 65,  # ShortMsg
    "b1f63358201511b72aa8e21234df37cf3287e95337dc2adb3d219968bedfa6a2": 64,  # LongMsg
}

# SHA256ShortMsg.rsp, first two cases.
NIST = """[L = 32]

Len = 0
Msg = 00
MD = e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

Len = 8
Msg = d3
MD = 28969cdfa74a12c82f3bad960b0b000aca2ac329deea5c2328ebc6f2ba9802c1
"""

# C2SP/wycheproof testvectors_v1/hmac_sha256_test.json, cases 1 and 28.
# Source file SHA-256 2d201cfa61d1bf95e6f5d07d96634b4a348b31e8eaa277ad7c8d09677b7a743f
WYCHEPROOF = {
    "algorithm": "HMACSHA256", "numberOfTests": 2,
    "testGroups": [{
        "type": "MacTest", "keySize": 256, "tagSize": 256,
        "tests": [
            {
                "tcId": 1, "msg": "", "result": "valid",
                "key": "1e225cafb90339bba1b24076d4206c3e79c355805d851682bc818baa4f5a7779",
                "tag": "b175b57d89ea6cb606fb3363f2538abd73a4c00b4a1386905bac809004cf1933",
            },
            {
                "tcId": 28, "msg": "", "result": "invalid",
                "key": "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
                "tag": "d28b42096d80f45f826b44a9d5607de72496a415d3f4a1a8c88e3bb9da8dc1cb",
            },
        ],
    }],
}

# C2SP/wycheproof cb2308fa39a7451e03405ef4796d62dc9924d82d, testvectors_v1.
FILES = {
    "hmac_sha256_test.json": "2d201cfa61d1bf95e6f5d07d96634b4a348b31e8eaa277ad7c8d09677b7a743f",
    "hmac_sha512_test.json": "b6c90477bdb4a6fc8ee3d1f7b2c0b69a8dfffab34718abaa6cabd71cc2ba1207",
}
WIDTHS = {"HMACSHA256": 256, "HMACSHA512": 512}
# Accepted full tags, refused full tags, refused truncated tags, per file.
FULL_TAG_COUNTS = (33, 54, 87)


def run_nist(text, digest, *, excerpt=False):
    if not excerpt:
        fingerprint = hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()
        if fingerprint not in NIST_COUNTS:
            raise ValueError("expected complete CAVP SHA256ShortMsg.rsp or SHA256LongMsg.rsp")
    lines = (line.strip() for line in text.splitlines())
    data = iter(line for line in lines if line and not line.startswith("#"))
    if next(data, None) != "[L = 32]":
        raise ValueError("expected NIST SHA-256 header [L = 32]")

    def field(line, name):
        key, sep, value = line.partition("=")
        if not sep or key.strip() != name:
            raise ValueError(f"expected {name} in case {count}")
        return value.strip()

    count = 0
    for count, line in enumerate(data, 1):
        bits = int(field(line, "Len"))
        message = bytes.fromhex(field(next(data, ""), "Msg"))
        expected = bytes.fromhex(field(next(data, ""), "MD"))
        if bits == 0 and message == b"\0":
            message = b""  # CAVP placeholder for zero bits
        if bits != 8 * len(message) or len(expected) != 32:
            raise ValueError(f"invalid or non-byte-aligned NIST case {count}")
        if digest(message) != expected:
            raise ValueError(f"NIST SHA-256 mismatch at case {count}")
    if not count:
        raise ValueError("empty NIST file")
    if not excerpt and count != NIST_COUNTS[fingerprint]:
        raise ValueError("incomplete NIST case coverage")
    return count


def _check_wycheproof(document, verify, *, full_tags):
    algorithm = document["algorithm"]
    if algorithm not in WIDTHS:
        raise ValueError("expected Wycheproof HMACSHA256 or HMACSHA512")
    tag_bytes = WIDTHS[algorithm] // 8
    seen = set()
    accepted = refused = truncated = 0
    for group in document["testGroups"]:
        if group["type"] != "MacTest" or not group["tests"]:
            raise ValueError("expected nonempty MacTest group")
        for test in group["tests"]:
            case = test["tcId"]
            key, msg, tag = (bytes.fromhex(test[k]) for k in ("key", "msg", "tag"))
            if (case in seen or test["result"] not in ("valid", "invalid")
                    or 8 * len(key) != group["keySize"]
                    or 8 * len(tag) != group["tagSize"] or not 1 <= len(tag) <= tag_bytes):
                raise ValueError(f"invalid or unsupported Wycheproof case {case}")
            seen.add(case)
            short_tag = full_tags and len(tag) != tag_bytes
            valid = test["result"] == "valid" and not short_tag
            if verify(key, msg, tag) is not valid:
                raise ValueError(f"Wycheproof {algorithm} mismatch at tcId {case}")
            if short_tag:
                truncated += 1
            elif valid:
                accepted += 1
            else:
                refused += 1
    if not seen or len(seen) != document["numberOfTests"]:
        raise ValueError("empty or incomplete Wycheproof file")
    return accepted, refused, truncated


def run_wycheproof(document, verify):
    """Check Wycheproof's original verdicts and return the case count."""
    return sum(_check_wycheproof(document, verify, full_tags=False))


def pinned_wycheproof(directory, verifier):
    """Check the pinned files against an API that requires full-length tags."""
    counts = {}
    for filename, digest in FILES.items():
        raw = (directory / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"expected pinned {filename}")
        document = json.loads(raw)
        algorithm = document["algorithm"]
        result = _check_wycheproof(document, verifier(WIDTHS[algorithm]), full_tags=True)
        if result != FULL_TAG_COUNTS:
            raise ValueError(f"incomplete Wycheproof coverage for {algorithm}: {result}")
        counts[algorithm] = result
    return counts


def landin_verifier(library, width):
    function = library.candidate_hmac_verify
    pointer, length = ctypes.c_void_p, ctypes.c_uint32
    function.argtypes = [length, pointer, length, pointer, length, pointer, length]
    function.restype = ctypes.c_int32

    def verify(key, msg, tag):
        values = key, msg, tag
        if any(len(value) >= 2**32 for value in values):
            raise ValueError("input too long for the HMAC adapter")
        buffers = [ctypes.create_string_buffer(value) for value in values]
        k, m, t = buffers
        status = function(width, k, len(key), m, len(msg), t, len(tag))
        if any(buf.raw != value + b"\0" for buf, value in zip(buffers, values)):
            raise ValueError("modified HMAC input")
        if status not in (0, 1):
            raise ValueError(f"wrong HMAC verification status {status}")
        return status == 0

    return verify


def verify_control(key, msg, tag, digest="sha256"):
    return hmac.compare_digest(hmac.digest(key, msg, digest)[:len(tag)], tag)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nist", type=Path, help="SHA256ShortMsg.rsp or SHA256LongMsg.rsp")
    parser.add_argument("--wycheproof", type=Path, help="hmac_sha256_test.json or hmac_sha512_test.json")
    args = parser.parse_args()
    try:
        if args.nist or not args.wycheproof:
            text = args.nist.read_text() if args.nist else NIST
            count = run_nist(text, lambda msg: hashlib.sha256(msg).digest(),
                             excerpt=args.nist is None)
            print(f"PASS {count} NIST SHA-256 cases (hashlib control)")
        if args.wycheproof or not args.nist:
            doc = json.loads(args.wycheproof.read_text()) if args.wycheproof else WYCHEPROOF
            algorithm = doc["algorithm"]
            count = run_wycheproof(
                doc, lambda key, msg, tag: verify_control(key, msg, tag, algorithm[4:].lower())
            )
            print(f"PASS {count} Wycheproof {algorithm} cases (hmac control)")
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
