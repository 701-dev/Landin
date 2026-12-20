"""Check Landin HKDF-SHA-256 and HKDF-SHA-512 against pinned Wycheproof vectors."""
import ctypes
import hashlib
import json
from pathlib import Path


# C2SP/wycheproof cb2308fa39a7451e03405ef4796d62dc9924d82d, testvectors_v1.
FILES = {
    "hkdf_sha256_test.json": "bb2b462a38b251cb52a2aede706d6d4b62b26864f4e80c95497507ddb07c5f1e",
    "hkdf_sha512_test.json": "bb9a21f4e86041caf5d7792b030349f8ff289087f195b2fbc0fc0afc39deca6f",
}
COUNTS = {256: (83, 3), 512: (80, 3)}


def landin_call(library):
    function = library.candidate_hkdf
    pointer, length = ctypes.c_void_p, ctypes.c_uint32
    function.argtypes = [length, pointer, length, pointer, length, pointer, length,
                         pointer, length]
    function.restype = ctypes.c_int32

    def derive(width, ikm, salt, info, size):
        values = ikm, salt, info
        if not 0 <= size < 2**32 or any(len(value) >= 2**32 for value in values):
            raise ValueError("unsupported HKDF adapter lengths")
        # The extra byte gives even an empty input an address. The output's
        # extra byte lets us detect a one-byte overrun, including a zero write.
        buffers = [ctypes.create_string_buffer(value) for value in values]
        key, seed, context = buffers
        sentinel = b"\xa5" * (size + 1)
        output = ctypes.create_string_buffer(sentinel, len(sentinel))
        status = function(width, key, len(ikm), seed, len(salt), context, len(info),
                          output, size)
        if any(buffer.raw != value + b"\0" for buffer, value in zip(buffers, values)):
            raise ValueError("modified HKDF input")
        result = output.raw
        if result[-1:] != sentinel[-1:]:
            raise ValueError("write past HKDF output")
        if status == 0:
            return result[:-1]
        if status != 1:
            raise ValueError(f"unexpected HKDF status {status}")
        if result != sentinel:
            raise ValueError("HKDF wrote output on failure")
        return None

    return derive


def check_file(document, width, derive):
    algorithm = f"HKDF-SHA-{width}"
    if (document["algorithm"] != algorithm
            or document["schema"] != "hkdf_test_schema_v1.json"):
        raise ValueError(f"expected Wycheproof {algorithm}")
    limit = 255 * (width // 8)
    accepted = refused = 0
    seen = set()
    for group in document["testGroups"]:
        if group["type"] != "HkdfTest" or not group["tests"]:
            raise ValueError("expected nonempty HkdfTest group")
        for test in group["tests"]:
            case, size = test["tcId"], test["size"]
            ikm, salt, info, okm = (bytes.fromhex(test[k]) for k in ("ikm", "salt", "info", "okm"))
            valid = 0 <= size <= limit and len(okm) == size and test["result"] == "valid"
            too_long = (size == limit + 1 and not okm and test["result"] == "invalid"
                        and test["flags"] == ["SizeTooLarge"])
            if case in seen or len(ikm) * 8 != group["keySize"] or not (valid or too_long):
                raise ValueError(f"unsupported or duplicate tcId {case}")
            seen.add(case)
            try:
                result = derive(width, ikm, salt, info, size)
            except ValueError as error:
                raise ValueError(f"tcId {case}: {error}") from error
            if result != (okm if valid else None):
                raise ValueError(f"mismatch at tcId {case}")
            accepted += valid
            refused += too_long
    if (accepted, refused) != COUNTS[width] or seen != set(range(1, document["numberOfTests"] + 1)):
        raise ValueError(f"incomplete coverage ({accepted} valid, {refused} too long)")
    return accepted, refused


def check(directory: Path, library: ctypes.CDLL) -> str:
    """Return the accepted and overlong-refusal counts for each pinned file."""
    derive = landin_call(library)
    summary = []
    for width in COUNTS:
        filename = f"hkdf_sha{width}_test.json"
        raw = (directory / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != FILES[filename]:
            raise ValueError(f"expected pinned {filename}")
        try:
            accepted, refused = check_file(json.loads(raw), width, derive)
        except ValueError as error:
            raise ValueError(f"{filename}: {error}") from error
        summary.append(f"HKDF-SHA-{width} {accepted} valid, {refused} too long refused")
    return "; ".join(summary)
