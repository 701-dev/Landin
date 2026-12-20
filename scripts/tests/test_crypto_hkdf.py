"""Offline controls for the pinned HKDF runner and its native adapter."""
import ctypes
import hmac
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.crypto import hkdf

VECTORS = ROOT / "compiler/tests/crypto/wycheproof"
POINTER, LENGTH = ctypes.c_void_p, ctypes.c_uint32
NATIVE_HKDF = ctypes.CFUNCTYPE(ctypes.c_int32, LENGTH, POINTER, LENGTH, POINTER,
                              LENGTH, POINTER, LENGTH, POINTER, LENGTH)


def reference(width, key, key_size, salt, salt_size, info, info_size, output, size):
    blocks = (size + width // 8 - 1) // (width // 8)
    if blocks > 255:
        return 1
    digest = f"sha{width}"
    prk = hmac.digest(ctypes.string_at(salt, salt_size), ctypes.string_at(key, key_size), digest)
    context = ctypes.string_at(info, info_size)
    block = b""
    result = bytearray()
    for counter in range(1, blocks + 1):
        block = hmac.digest(prk, block + context + bytes([counter]), digest)
        result.extend(block)
    ctypes.memmove(output, bytes(result[:size]), size)
    return 0


class HkdfTests(unittest.TestCase):
    def test_pinned_vectors_against_reference(self):
        library = SimpleNamespace(candidate_hkdf=NATIVE_HKDF(reference))
        self.assertEqual(hkdf.check(VECTORS, library),
                         "HKDF-SHA-256 83 valid, 3 too long refused; "
                         "HKDF-SHA-512 80 valid, 3 too long refused")

    def test_changed_file_refused(self):
        filename = "hkdf_sha256_test.json"
        library = SimpleNamespace(candidate_hkdf=NATIVE_HKDF(reference))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / filename).write_bytes((VECTORS / filename).read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, f"expected pinned {filename}"):
                hkdf.check(path, library)

    def test_wrong_output_and_overlong_acceptance(self):
        def wrong_output(*args):
            status = reference(*args)
            output = args[-2]
            ctypes.c_ubyte.from_address(output).value ^= 1
            return status

        def accepts_too_long(*args):
            reference(*args)
            return 0

        for candidate, case in ((wrong_output, 1), (accepts_too_long, 25)):
            with self.subTest(candidate=candidate.__name__):
                library = SimpleNamespace(candidate_hkdf=NATIVE_HKDF(candidate))
                with self.assertRaisesRegex(ValueError, f"mismatch at tcId {case}$"):
                    hkdf.check(VECTORS, library)

    def test_adapter_checks_memory_and_status(self):
        def change_input(*args):
            ctypes.c_ubyte.from_address(args[1]).value ^= 1
            return 0

        def overrun(*args):
            output, size = args[-2:]
            ctypes.c_ubyte.from_address(output + size).value = 0
            return 0

        def failure_write(*args):
            ctypes.c_ubyte.from_address(args[-2]).value = 0
            return 1

        for candidate, message in ((change_input, "modified HKDF input"),
                                   (overrun, "write past HKDF output"),
                                   (failure_write, "HKDF wrote output on failure"),
                                   (lambda *_: -1, "unexpected HKDF status -1")):
            with self.subTest(message=message):
                library = SimpleNamespace(candidate_hkdf=NATIVE_HKDF(candidate))
                with self.assertRaisesRegex(ValueError, message):
                    hkdf.landin_call(library)(256, b"", b"", b"", 8161)


if __name__ == "__main__":
    unittest.main()
