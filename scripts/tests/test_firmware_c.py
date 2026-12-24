"""firmware_c.py's fetching, its startup subtraction, its report and its inputs."""

import hashlib
import http.client
import io
import json
import struct
import sys
import tarfile
import tempfile
import unittest
import urllib.error
from unittest import mock
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import firmware_c  # noqa: E402


def archive(members: dict[str, bytes], links: dict[str, str] | None = None) -> bytes:
    """A gzipped tar of MEMBERS, path to contents, and LINKS, path to target."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for name, target in (links or {}).items():
            info = tarfile.TarInfo(name)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tar.addfile(info)
    return out.getvalue()


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def opener_of(*answers):
    """An opener answering each call with the next of ANSWERS: bytes, or an
    exception to raise; the calls are counted in its `calls`."""
    queue = list(answers)

    def opener(url, timeout=None):
        opener.calls += 1
        answer = queue.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return Response(answer)
    opener.calls = 0
    return opener


def http_error(code):
    return urllib.error.HTTPError("https://example.invalid/x.tar.gz", code, "Gone", {},
                                  io.BytesIO(b""))


GOOD = archive({"lib-1.0/src/lib.c": b"int lib(void) { return 1; }\n",
                "lib-1.0/inc/lib.h": b"int lib(void);\n"})


def reference(data: bytes = GOOD, **extra) -> dict:
    return {"version": "1.0", "url": "https://example.invalid/lib-1.0.tar.gz",
            "file": "lib-1.0.tar.gz", "sha256": hashlib.sha256(data).hexdigest(),
            "root": "lib-1.0", "sources": ["src/*.c"], "include": ["inc"], **extra}


class Fetching(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.cache = Path(self.scratch.name)

    def tearDown(self):
        self.scratch.cleanup()

    def test_fetches_unpacks_and_reuses_the_pinned_archive(self):
        opener = opener_of(GOOD)
        root = firmware_c.fetch("lib", reference(), self.cache, opener)
        self.assertEqual((root / "src/lib.c").read_bytes(), b"int lib(void) { return 1; }\n")
        self.assertEqual(firmware_c.fetch("lib", reference(), self.cache, opener), root)
        self.assertEqual(opener.calls, 1)

    def test_refuses_bytes_of_another_digest_and_keeps_nothing(self):
        wrong = archive({"lib-1.0/src/lib.c": b"int lib(void) { return 2; }\n"})
        with self.assertRaises(firmware_c.Failure) as raised:
            firmware_c.fetch("lib", reference(), self.cache, opener_of(wrong))
        self.assertIn(hashlib.sha256(wrong).hexdigest(), str(raised.exception))
        self.assertIn("not the pinned", str(raised.exception))
        self.assertEqual(list((self.cache / "downloads").iterdir()), [])
        #  The next fetch downloads again and recovers.
        root = firmware_c.fetch("lib", reference(), self.cache, opener_of(GOOD))
        self.assertTrue((root / "src/lib.c").is_file())

    def test_replaces_a_cached_archive_whose_bytes_changed(self):
        firmware_c.fetch("lib", reference(), self.cache, opener_of(GOOD))
        cached = firmware_c.archive_path(self.cache, reference())
        cached.write_bytes(b"truncated")
        tree = firmware_c.tree_path(self.cache, "lib", reference())
        (tree / ".complete").unlink()
        opener = opener_of(GOOD)
        firmware_c.fetch("lib", reference(), self.cache, opener)
        self.assertEqual(opener.calls, 1)
        self.assertEqual(cached.read_bytes(), GOOD)

    def test_an_http_refusal_is_one_message_not_a_traceback(self):
        with self.assertRaises(firmware_c.Failure) as raised:
            firmware_c.fetch("lib", reference(), self.cache, opener_of(http_error(404)))
        self.assertIn("HTTP 404", str(raised.exception))
        self.assertIn("lib", str(raised.exception))
        self.assertFalse(any((self.cache / "downloads").iterdir()))

    def test_a_response_cut_short_fails_cleanly_and_keeps_no_partial_file(self):
        class Short(Response):
            def read(self, *args):
                raise http.client.IncompleteRead(b"x", 10)

        def opener(url, timeout=None):
            return Short(GOOD)
        with self.assertRaises(firmware_c.Failure) as raised:
            firmware_c.fetch("lib", reference(), self.cache, opener, sleep=lambda _: None)
        self.assertIn("IncompleteRead", str(raised.exception))
        self.assertEqual(list((self.cache / "downloads").iterdir()), [])
        root = firmware_c.fetch("lib", reference(), self.cache, opener_of(GOOD))
        self.assertTrue((root / "src/lib.c").is_file())

    def test_a_transient_failure_is_retried(self):
        opener = opener_of(http_error(503), GOOD)
        firmware_c.fetch("lib", reference(), self.cache, opener, sleep=lambda _: None)
        self.assertEqual(opener.calls, 2)

    def test_refuses_members_outside_the_cache_and_missing_sources(self):
        for data in (archive({"lib-1.0/src/lib.c": b"", "../evil.c": b""}),
                     archive({"lib-1.0/src/lib.c": b""}, {"lib-1.0/up": "../../outside"})):
            with self.assertRaises(firmware_c.Failure):
                firmware_c.fetch("lib", reference(data), self.cache, opener_of(data))
        self.assertFalse((self.cache.parent / "evil.c").exists())
        missing = archive({"lib-1.0/inc/lib.h": b""})
        with self.assertRaises(firmware_c.Failure) as raised:
            firmware_c.fetch("lib", reference(missing), self.cache, opener_of(missing))
        self.assertIn("src/*.c", str(raised.exception))

    def test_main_reports_a_fetch_failure_without_a_traceback(self):
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            status = firmware_c.main(["fetch", "--cache", str(self.cache),
                                      "--library", "no-such-library"])
        self.assertEqual(status, 1)
        self.assertTrue(err.getvalue().startswith("firmware_c.py: no reference"))
        self.assertNotIn("Traceback", err.getvalue())


def figure(flash, instructions, **extra):
    return {"flash": flash, "instructions": instructions, "status": 42, "digest": 7, **extra}


WORKLOADS = [
    {"name": "empty", "tier": "-", "what": "startup", "digest": 7,
     "c": [{"library": None, "driver": "empty.c", "what": "startup"}]},
    {"name": "hash", "tier": "T2", "what": "a hash", "digest": 7,
     "c": [{"library": "one", "driver": "a.c", "what": "One 1.0"},
           {"library": "two", "driver": "b.c", "what": "Two 2.0"}]},
]


class Subtraction(unittest.TestCase):
    def figures(self):
        return {("empty", "rv32", "landin", None): figure(600, 200),
                ("empty", "rv32", "c", None): figure(100, 40),
                ("hash", "rv32", "landin", None): figure(4600, 10200),
                ("hash", "rv32", "c", "one"): figure(2100, 5040, toolchain_flash=300),
                ("hash", "rv32", "c", "two"): figure(40100, 2040)}

    def test_each_side_less_its_own_startup_and_the_ratios_of_what_remains(self):
        rows = firmware_c.assemble(WORKLOADS, ["rv32"], self.figures(), {})
        self.assertEqual([row["name"] for row in rows], ["hash"])
        per = rows[0]["targets"]["rv32"]
        self.assertEqual(per["landin"]["flash_net"], 4000)
        self.assertEqual(per["landin"]["instructions_net"], 10000)
        one = per["references"]["one"]
        self.assertEqual((one["flash_net"], one["instructions_net"]), (2000, 5000))
        self.assertEqual((one["flash_ratio"], one["instructions_ratio"]), (2.0, 2.0))
        self.assertEqual(one["toolchain_flash"], 300)
        two = per["references"]["two"]
        self.assertEqual(two["flash_ratio"], 0.1)
        self.assertFalse(two["fits_reference_flash"])
        self.assertTrue(per["landin"]["fits_reference_flash"])

    def test_a_missing_startup_or_image_is_an_error_not_a_figure(self):
        figures = self.figures()
        del figures[("empty", "rv32", "c", None)]
        del figures[("hash", "rv32", "landin", None)]
        failures = {("hash", "rv32", "landin", None): "did not build"}
        per = firmware_c.assemble(WORKLOADS, ["rv32"], figures, failures)[0]["targets"]["rv32"]
        self.assertEqual(per["landin"], {"error": "did not build"})
        self.assertEqual(per["references"]["one"]["error"], "startup not measured")
        self.assertNotIn("flash_ratio", per["references"]["one"])

    def test_an_image_is_held_to_its_status_and_digest(self):
        image = Path(tempfile.mkdtemp()) / "image"
        image.write_bytes(elf([(1, 4, 4)]))
        cases = {(42, 9): None, (1, 9): "returned 1", ((1 << 32) - 2, 9): "returned -2",
                 (42, 8): "left digest 8"}
        original = firmware_c.count
        try:
            for (status, digest), refusal in cases.items():
                firmware_c.count = (lambda *args, s=status, d=digest:
                                    {"instructions": 5, "bench_status": s, "bench_digest": d})
                if refusal is None:
                    got = firmware_c.measured(None, "rv32", image, "stop", image.parent, 9, "w")
                    self.assertEqual((got["flash"], got["instructions"]), (4, 5))
                else:
                    with self.assertRaises(firmware_c.Failure) as raised:
                        firmware_c.measured(None, "rv32", image, "stop", image.parent, 9, "w")
                    self.assertIn(refusal, str(raised.exception))
        finally:
            firmware_c.count = original


class Archives(unittest.TestCase):
    def test_an_archive_is_built_once_and_again_when_what_builds_it_changes(self):
        out = Path(tempfile.mkdtemp())
        source = out / "src"
        source.mkdir()
        (source / "a.c").write_text("int a;\n")
        commands = []

        def run(command, cwd=None, what=""):
            commands.append(command)
            Path(command[command.index("-o") + 1] if "-o" in command
                 else command[2]).write_bytes(b"x")
        lib = reference(sources=["a.c"], include=[])
        with mock.patch.object(firmware_c, "run", run), \
                mock.patch.object(firmware_c, "tool_version", lambda command: "gcc 1"):
            first = firmware_c.library_archive(out, "rv32", "lib", lib, source, out)
            again = firmware_c.library_archive(out, "rv32", "lib", lib, source, out)
            self.assertEqual((first, len(commands)), (again, 2))
            other = firmware_c.library_archive(out, "rv32", "lib", {**lib, "defines": ["X"]},
                                               source, out)
        self.assertNotEqual(other.parent, first.parent)
        self.assertEqual(len(commands), 4)
        self.assertEqual(sorted(p.name for p in (out / "libraries/rv32").iterdir()),
                         sorted([first.parent.name, other.parent.name]))

    def test_a_c_image_needs_its_archive_built_beforehand(self):
        choice = {"library": "bearssl", "driver": "sha256.c", "what": "BearSSL"}
        with mock.patch.object(firmware_c, "run", lambda *a, **k: None):
            with self.assertRaises(firmware_c.Failure) as raised:
                firmware_c.build_c(Path("/tools"), "rv32", {"name": "sha256"}, choice,
                                   {"bearssl": Path("/src")}, Path(tempfile.mkdtemp()),
                                   {("rv32", "bearssl"): "bearssl for rv32 failed: x"})
        self.assertIn("was not built: bearssl for rv32 failed", str(raised.exception))


def elf(segments) -> bytes:
    """A 32-bit little-endian ELF header with SEGMENTS, (type, filesz, memsz)."""
    header = bytearray(52)
    header[:6] = b"\x7fELF\x01\x01"
    struct.pack_into("<I", header, 0x1C, 52)
    struct.pack_into("<HH", header, 0x2A, 32, len(segments))
    for kind, filesz, memsz in segments:
        header += struct.pack("<IIIIIIII", kind, 0, 0, 0, filesz, memsz, 5, 4)
    return bytes(header)


class Images(unittest.TestCase):
    def test_flash_is_the_loadable_segments_file_bytes(self):
        path = Path(tempfile.mkdtemp()) / "image"
        path.write_bytes(elf([(1, 568, 568), (1, 4, 12), (1, 0, 4096), (4, 30, 30)]))
        self.assertEqual(firmware_c.flash_bytes(path), 572)
        path.write_bytes(b"\x7fELF\x02" + bytes(60))
        with self.assertRaises(firmware_c.Failure):
            firmware_c.flash_bytes(path)

    def test_the_toolchain_share_counts_flash_sections_from_its_libraries(self):
        text = "\n".join([
            "Discarded input sections",
            " .text.gone     0x00000000      0x999 /x/libc.a(libc_a-gone.o)",
            "Linker script and memory map",
            " .text          0x0000126c     0x120c /t/lib/libc.a(libc_a-strtod.o)",
            " .rodata.str1.4",
            "                0x000091dc      0x11b /t/lib/libc.a(libc_a-strtod.o)",
            " .text.__udivsi3",
            "                0x00000100       0x10 /t/lib/gcc/libgcc.a(_udivsi3.o)",
            " .bss           0x20000000      0x400 /t/lib/libc.a(libc_a-impure.o)",
            " .data          0x20000400       0x40 /t/lib/libc.a(libc_a-impure.o)",
            " .text.cJSON_Parse",
            "                0x00000200      0x300 /cache/libcjson.a(000-cJSON.o)",
            " .debug_info    0x00000000     0x5000 /t/lib/libc.a(libc_a-strtod.o)",
            "                0x0000126c                _strtod_l"])
        self.assertEqual(firmware_c.toolchain_share(text), 0x120C + 0x11B + 0x10 + 0x40)
        with self.assertRaises(firmware_c.Failure):
            firmware_c.toolchain_share("no map here")

    def test_an_rv32_session_gives_its_count_and_words_or_says_why_not(self):
        text = ("COUNT-PC 4096\nCOUNT-RETIRED 123456\nCOUNT-WORD bench_status 42\n"
                "COUNT-WORD bench_digest 77\n")
        got = firmware_c.parse_rv32_session(text, 4096, Path("i"), "stop", Path("w"))
        self.assertEqual(got, {"instructions": 123456, "bench_status": 42, "bench_digest": 77})
        for broken in (text.replace("4096", "4100", 1), text.replace("COUNT-RETIRED", "X"),
                       text.replace("COUNT-WORD bench_digest 77\n", "")):
            with self.assertRaises(firmware_c.Failure):
                firmware_c.parse_rv32_session(broken, 4096, Path("i"), "stop", Path("w"))

    def test_a_failed_command_is_summed_up_by_its_first_error(self):
        self.assertEqual(firmware_c.first_problem("note\nld: undefined reference to `x'\nend"),
                         "ld: undefined reference to `x'")
        self.assertEqual(firmware_c.first_problem("a\nlast\n"), "last")
        self.assertEqual(firmware_c.first_problem(""), "no output")


def result():
    rows = firmware_c.assemble(WORKLOADS, ["rv32"], Subtraction().figures(), {})
    rows[0]["targets"]["rv32"]["references"]["two"] = {"error": "did not link",
                                                       "reference": "Two 2.0"}
    return {"date": "2026-12-24", "commit": "0123456789abcdef", "optimize": "size",
            "specialize": "auto", "c_flags": ["-Os"],
            "startup": {"rv32": {"landin": figure(600, 200), "c": figure(100, 40)}},
            "workloads": rows, "failures": {"hash rv32 c two": "did not link"}}


class Report(unittest.TestCase):
    def test_the_report_names_both_sides_their_ratio_and_each_failure(self):
        text = firmware_c.report(result())
        self.assertIn("Measured 2026-12-24 on 0123456789ab", text)
        self.assertIn("Startup on RV32 (`rv32imac`, sifive_e): landin 600 bytes, 200"
                      " instructions; c 100 bytes, 40 instructions.", text)
        self.assertIn("| T2 | `hash` | One 1.0 | 4,000 | 2,000 | 300 | 2.00 | 10,000 | 5,000"
                      " | 2.00 |", text)
        self.assertIn("| T2 | `hash` | Two 2.0 | not measured: did not link |", text)
        over = result()
        over["workloads"][0]["targets"]["rv32"]["references"]["two"] = firmware_c.net(
            figure(40100, 2040), figure(100, 40)) | {"reference": "Two 2.0", "flash_ratio": 0.1,
                                                     "instructions_ratio": 5.0}
        self.assertIn("| Two 2.0 | 4,000 | 40,000 (over 32 KiB) |", firmware_c.report(over))
        self.assertIn("- hash rv32 c two: did not link", text)

    def test_report_writes_the_markdown_again_from_results(self):
        where = Path(tempfile.mkdtemp())
        (where / "results.json").write_text(json.dumps(result()))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(firmware_c.main(["report", str(where)]), 0)
        self.assertEqual((where / "report.md").read_text(), firmware_c.report(result()))
        (where / "results.json").write_text("{")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(firmware_c.main(["report", str(where)]), 1)
        self.assertIn("is not JSON", err.getvalue())


#  The published outputs the crypto workloads compute: RFC 7748 5.2's
#  first X25519 result, RFC 8032 TEST 2's signature, RFC 8439 2.8.2's
#  ciphertext and tag, and NIST CAVS 14's GCM count's.
X25519 = "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552"
SIGNATURE = ("92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
             "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")
CHACHA = ("d31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d63dbea45e"
          "8ca9671282fafb69da92728b1a71de0a9e060b2905d6a5b67ecd3b3692ddbd7f2d778b8c"
          "9803aee328091b58fab324e4fad675945585808b4831d7bc3ff4def08e4b7a9de576d265"
          "86cec64b6116", "1ae10b594f09e26a7e902ecbd0600691",
          "4c616469657320616e642047656e746c656d656e206f662074686520636c617373206f66"
          "202739393a204966204920636f756c64206f6666657220796f75206f6e6c79206f6e6520"
          "74697020666f7220746865206675747572652c2073756e73637265656e20776f756c6420"
          "62652069742e")
GCM = ("a51425b0608d3b4b46d4ec05ca1ddaf02bdd2089ae0554ecfb2a1c84c63d82dc71ddb9ab"
       "1b1f0b49de2ad27c2b5173e7000aa6", "bd9b5efca48008cd973a4f7d2c723844",
       "edd0a8f82833e919740fe2bf9edecf4ac86c72dc89490cef7b6983aaaf99fc856c5cc87d"
       "63f98a7c861bf3271fea6da86a15ab")


class Workloads(unittest.TestCase):
    def test_each_digest_is_the_published_or_generated_outputs(self):
        def joined(parts):
            return b"".join(bytes.fromhex(part) for part in parts)
        expected = {
            "x25519": firmware_c.fnv(bytes.fromhex(X25519)),
            "ed25519-sign": firmware_c.fnv(bytes.fromhex(SIGNATURE)),
            "ed25519-verify": firmware_c.fnv(b"\1\0"),
            "chacha-poly": firmware_c.fnv(joined(CHACHA)),
            "aes-gcm": firmware_c.fnv(joined(GCM)),
            "sha256": firmware_c.fnv(hashlib.sha256(
                bytes((i * 31 + 7) & 255 for i in range(1024))).digest()),
            **firmware_c.expected_digests()}
        listed = {w["name"]: w["digest"] for w in firmware_c.workloads()}
        self.assertEqual(listed, expected)

    def test_each_workload_names_sources_that_exist_and_known_references(self):
        known = firmware_c.references()
        for workload in firmware_c.workloads():
            for one in workload["landin"]:
                self.assertTrue((firmware_c.HERE / one).is_file(), one)
            for choice in workload["c"]:
                self.assertTrue((firmware_c.HERE / "c" / choice["driver"]).is_file())
                self.assertTrue(choice["library"] is None or choice["library"] in known)
        for name, reference in known.items():
            self.assertRegex(reference["sha256"], "^[0-9a-f]{64}$", name)
            self.assertTrue(reference["url"].startswith("https://"), name)

    def test_the_generated_inputs_are_current(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(firmware_c.main(["inputs", "--check"]), 0)

    def test_the_inputs_decode_to_what_the_digests_hash(self):
        self.assertEqual(firmware_c.zlib.decompress(firmware_c.deflated()),
                         firmware_c.text_input())
        self.assertEqual(json.loads(firmware_c.json_document())["search_metadata"]["count"],
                         firmware_c.JSON_COUNT)
        encoded = firmware_c.qoi_encode(firmware_c.qoi_pixels(), 32, 16)
        self.assertEqual(encoded[:4], b"qoif")
        self.assertLess(len(encoded), 32 * 16 * 4)


if __name__ == "__main__":
    unittest.main()
