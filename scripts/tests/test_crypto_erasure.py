"""scripts/crypto/erasure.py: the scan's patterns, fixtures and report."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.crypto import erasure  # noqa: E402


class References(unittest.TestCase):
    """The patterns come from reference code the library does not share."""

    def test_sha2_chains_end_in_the_digest(self):
        message = erasure.secret("test", 200)
        for wide, digest in ((False, hashlib.sha256), (True, hashlib.sha512)):
            chains, out = erasure.sha2_chain(message, wide)
            self.assertEqual(out, digest(message).digest())
            self.assertEqual(erasure.be_words64(out) if wide else erasure.be_words32(out),
                             chains[-1])

    def test_the_sponge_matches_hashlib_and_records_each_permutation(self):
        message = erasure.secret("sponge", 300)
        trace, out = erasure.sponge(message, 136, 0x06, 32)
        self.assertEqual(out, hashlib.sha3_256(message).digest())
        self.assertEqual(len(trace), 2 * 3)
        self.assertEqual([len(t) for t in trace], [200, 40] * 3)

    def test_blake3_records_every_compression(self):
        trace, out = erasure.blake3(b"", 32)
        self.assertEqual(out.hex(),
                         "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262")
        self.assertEqual(len(trace), 1)
        # Two chunks: sixteen blocks, then two, then the root parent.
        self.assertEqual(len(erasure.blake3(bytes(1100), 32)[0]), 16 + 2 + 1)

    def test_gcm_interleaved_counters_include_unused_final_lanes(self):
        key = erasure.secret("gcm key", 32)
        nonce = erasure.secret("gcm nonce", 12)
        schedule, rounds = erasure.aes_expand(key)
        family = next(f for f in erasure.aead_families() if f.name == "gcm")
        # A 100-byte payload consumes counters 2 through 8. The last
        # group also stores counter 9, even though no output uses it.
        for first in (2, 6):
            expected = b"".join(erasure.aes_encrypt(schedule, rounds, nonce + i.to_bytes(4, "big"))
                                for i in range(first, first + 4))
            for entry in family.entries:
                pattern = dict(entry.patterns)[f"interleaved counters {first} to {first + 3}"]
                self.assertEqual(len(pattern), 64)
                # Read q as gcm_crypt does when consuming a partial group.
                words = [int.from_bytes(pattern[i:i + 8], "little") for i in range(0, 64, 8)]
                actual = bytes((words[(i >> 4) + (i & 4)] >> (16 * (3 - (i & 3)) + (i & 8))) & 255
                               for i in range(64))
                self.assertEqual(actual, expected, entry.name)

    def test_hmac_patterns_carry_every_chaining_state_and_label(self):
        key, message = erasure.secret("k", 32), erasure.secret("m", 150)
        found, tag = erasure.hmac_secrets(key, message, False)
        labels = [label for label, _ in found]
        self.assertEqual(len(labels), len(set(labels)))
        # Three blocks of inner input: the keyed pad and two of the message.
        self.assertEqual(sum("after message block" in label for label in labels), 3)
        self.assertEqual(dict(found)["tag"], tag)

    def test_x25519_is_rfc_7748(self):
        scalar = bytes.fromhex("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4")
        u = bytes.fromhex("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")
        self.assertEqual(erasure.x25519(scalar, u).hex(),
                         "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552")


class Fixtures(unittest.TestCase):
    def test_the_fixtures_are_what_the_generator_writes(self):
        self.assertEqual(erasure.check(None), 0)

    def test_every_family_has_a_control_and_one_fixture_per_target_set(self):
        names = [f.name for f in erasure.families()]
        self.assertEqual(len(names), len(set(names)))
        for family in erasure.families():
            text = erasure.generate(family)
            self.assertIn("return when probe(0) <> 100", text)
            # An entry's outcome is checked after the snapshot, never by a
            # call between the entry and it.
            self.assertNotIn("panic.", text)
            self.assertIn("    return when wrong\n", text)
            self.assertIn(f"window: usize = {erasure.WINDOW}\n", text)
            for entry in family.entries:
                self.assertTrue(entry.patterns, entry.name)
            report = erasure.generate(family, report=True)
            self.assertIn(f"window: usize = {erasure.REPORT_WINDOW}\n", report)

    def test_a_pattern_shorter_than_the_window_is_dropped(self):
        entry = erasure.Entry("x", "", [("short", bytes(erasure.WINDOW - 1)),
                                        ("long", bytes(erasure.WINDOW))])
        self.assertEqual([label for label, _ in entry.patterns], ["long"])


class ClearLengths(unittest.TestCase):
    """Each clear D7157 added or changed takes its length
    from `sizeof` of the type its binding is declared with, in the routine
    that declares it, so it covers the binding and nothing beside it."""

    #  (file, binding, how many clears of it)
    CLEARS = [("core/sha3/sha3.ldn", "row", 2), ("core/sha3/sha3.ldn", "s", 1),
              ("core/blake3/blake3.ldn", "right", 1), ("core/blake3/blake3.ldn", "top", 1),
              ("core/blake3/blake3.ldn", "next", 1), ("core/blake3/blake3.ldn", "block", 1),
              ("core/blake3/blake3.ldn", "s", 1), ("core/sha2/sha256.ldn", "s", 1),
              ("core/sha2/sha512.ldn", "s", 1), ("core/gcm/gcm.ldn", "s", 1),
              ("core/gcm/gcm.ldn", "q", 1), ("core/gcm/gcm.ldn", "keys", 1),
              ("core/chacha/chacha.ldn", "s", 1), ("core/curve25519/ed.ldn", "p", 1),
              ("core/curve25519/ed.ldn", "t", 1), ("core/curve25519/ed.ldn", "s", 1),
              ("core/curve25519/field.ldn", "w", 1), ("core/curve25519/x.ldn", "s", 1)]

    @staticmethod
    def size_of(declared):
        """What `sizeof` expression covers a binding of this type."""
        import re
        array = re.fullmatch(r"\[(\d+)\](\w+)", declared)
        return ({f"sizeof {declared}", f"{array[1]} * sizeof {array[2]}"} if array
                else {f"sizeof {declared}"})

    @staticmethod
    def clears(text, name):
        """Each clear of NAME in TEXT: (line, the declared type in the routine
        that holds it, every size the clear writes, in full)."""
        import re
        lines = text.splitlines()
        found = []
        for i, line in enumerate(lines):
            #  The curve clears through its own fe_erase.
            erase = re.fullmatch(rf"\s*(?:fe_)?erase\(usize\(addr {name}\), (.+)\)", line)
            view = re.fullmatch(rf"\s*(\w+): ptr mut \[(.+)\]u8 = ptr\(usize\(addr {name}\)\)",
                                line)
            if not erase and not view:
                continue
            start = max(j for j in range(i + 1)
                        if re.match(r"^ *(public )?\w+: \(", lines[j]))
            routine_name = lines[start].split(":")[0].split()[-1]
            end = next(j for j in range(i, len(lines))
                       if lines[j].strip() == "end " + routine_name)
            routine = "\n".join(lines[start:end])
            declared = re.search(rf"(?:mut |inout |\()?\b{name}: ([\w.\[\]]+)", routine)
            if erase:
                sizes = [erase[1]]
            elif view[2] == "1":
                #  A one-byte view widened under unchecked to the whole binding.
                widen = re.search(r"\w+ = \w+\[0\.\.<(.+)\]\n", "\n".join(lines[i:end]) + "\n")
                sizes = [widen[1] if widen else None]
            else:
                #  A view of the binding's size, cleared whole.
                use = re.search(rf"zero_explicit\({view[1]}\.val\[0\.\.<(.+)\]\)",
                                "\n".join(lines[i:end]))
                sizes = [view[2], use[1] if use else None]
            found.append((i + 1, declared[1] if declared else None, sizes))
        return found

    def check(self, text, path, name, count):
        clears = self.clears(text, name)
        self.assertEqual(len(clears), count, (path, name))
        for line, declared, sizes in clears:
            self.assertTrue(declared, (path, name, line))
            for size in sizes:
                self.assertIn(size, self.size_of(declared), (path, name, line, declared))

    def test_each_clear_spans_its_bindings_declared_type(self):
        for path, name, count in self.CLEARS:
            self.check((ROOT / path).read_text(), path, name, count)

    def test_a_clear_past_or_short_of_its_binding_is_refused(self):
        blake3 = (ROOT / "core/blake3/blake3.ldn").read_text()
        sha3 = (ROOT / "core/sha3/sha3.ldn").read_text()
        gcm = (ROOT / "core/gcm/gcm.ldn").read_text()
        wrong = [
            ("blake3", "right", blake3.replace("erase(usize(addr right), sizeof output_block)",
                                               "erase(usize(addr right), sizeof output_block + 1)")),
            ("sha3", "row", sha3.replace("raw.val[0..<5 * sizeof u64]",
                                         "raw.val[0..<4 * sizeof u64]")),
            ("sha3", "row", sha3.replace("ptr mut [5 * sizeof u64]u8", "ptr mut [6 * sizeof u64]u8")),
            ("gcm", "keys", gcm.replace("raw_keys.val[0..<112 * sizeof u64]",
                                        "raw_keys.val[0..<111 * sizeof u64]")),
            ("gcm", "s", gcm.replace("bytes[0..<sizeof gcm_state]",
                                     "bytes[0..<sizeof gcm_state - 8]")),
        ]
        for label, name, text in wrong:
            with self.subTest(label):
                with self.assertRaises(AssertionError):
                    self.check(text, label, name, 2 if name == "row" else 1)


class Report(unittest.TestCase):
    """The report counts a control only as a contiguous copy in the region."""

    def run_report(self, rows, target="linux-x86-64"):
        family = erasure.Family("only", "Only", [erasure.Entry("e", "", [])])
        args = types.SimpleNamespace(refine=None, target=[target], all=False)
        with mock.patch.object(erasure, "families", return_value=[family]), \
                mock.patch.object(erasure, "report_rows", return_value=rows) as scan, \
                mock.patch("sys.stdout"):
            status = erasure.report(args)
            for profile in erasure.PROFILES:
                scan.assert_any_call(args.refine, family, target, profile, mock.ANY, erasure.ROOT, None)
            return status

    def test_explicit_level_reaches_compiler_and_runner(self):
        for target, level in erasure.ACCELERATED:
            args = types.SimpleNamespace(target=None, level=level)
            self.assertEqual(erasure.configurations(args), [(target, level)])
            with self.subTest(level=level), mock.patch.object(erasure.subprocess, "run") as call:
                call.return_value = types.SimpleNamespace(returncode=0, stdout=b"")
                erasure.compile_run("refine", Path("test/main.ldn"), target, "speed/auto",
                                    ".", level=level)
                compile_cmd, runner = [c.args[0] for c in call.call_args_list]
                self.assertIn("--level=" + level, compile_cmd)
                self.assertIn(target, compile_cmd)
                if target != "linux-x86-64":
                    self.assertEqual(runner[:3], erasure.HOSTED[target] + ["-cpu", "max"])
        with self.assertRaises(ValueError):
            erasure.configurations(types.SimpleNamespace(target=["linux-rv64"], level="armv8-a"))

    def test_empty_level_is_rejected(self):
        for command in ("report", "control"):
            with self.subTest(command=command), mock.patch("sys.stderr") as err, \
                    self.assertRaises(SystemExit) as exit_status:
                erasure.main(["--refine", sys.executable, command, "--level="])
            self.assertEqual(exit_status.exception.code, 2)
            self.assertIn("--level requires a nonempty CPU level", str(err.write.call_args_list))

    def test_accelerated_controls_include_arm_sha3(self):
        with mock.patch.object(erasure, "control_at") as check:
            erasure.main(["--refine", sys.executable, "control", "--accelerated"])
            self.assertEqual([c.args[1:] for c in check.call_args_list], list(erasure.ACCELERATED))
            self.assertIn(("linux-arm64", "armv8-a+crypto+sha3"), erasure.ACCELERATED)

    def test_a_copy_passes(self):
        self.assertEqual(self.run_report(
            [("control", "control key", "copy in the region, 32 bytes from 90 below its top")]), 0)

    def test_one_spilled_word_fails_on_the_covered_targets(self):
        rows = [("control", "key", "copy in the region, 32 bytes"),
                ("entry", "key", "spilled word in the region, 8 bytes")]
        for target in erasure.HOSTED:
            self.assertEqual(self.run_report(rows, target), int(target != "linux-rv64"))

    def test_a_control_that_reached_the_floor_fails(self):
        self.assertEqual(self.run_report(
            [("control", "-", "reached the bottom of the region")]), 1)

    def test_a_control_seen_only_as_a_spilled_word_fails(self):
        self.assertEqual(self.run_report(
            [("control", "control key", "spilled word in the region, 8 bytes from 90 below")]), 1)


@unittest.skipUnless(os.environ.get("LANDIN_REFINE"), "needs LANDIN_REFINE")
class Compiled(unittest.TestCase):
    """With a compiler: the control is found and the x25519 family is clean."""

    def test_return_clears_follow_the_last_use(self):
        from scripts.crypto import machine_flow as flow

        # open returns a scalar after the tag check and a conditional
        # decrypt. write_u64 has both success and failure exits.
        with tempfile.TemporaryDirectory() as work:
            for target, clear, scratch, ret in (
                    ("linux-x86-64", "rep stosb", "xorl %r11d, %r11d", "ret"),
                    ("linux-arm64", "str xzr, [x9], #8", "mov x17, xzr", "ret"),
                    ("cortex-m0", "str r2, [r3]", "mov r3, r2", "bx lr")):
                isa = flow.isa_for(target)
                for fixture, name in (("library-shared-gcm", "core.gcm.open"),
                                      ("crypto-erasure-sha2", "core.bits.write_u64")):
                    with self.subTest(target=target, routine=name):
                        dump, code = flow.compile_source(
                            os.environ["LANDIN_REFINE"], flow.FIXTURES / fixture / "main.ldn",
                            target, flow.LEVELS[target][0], "size/auto", work)
                        body = isa.function(code, isa.symbols(code, flow.routines(dump)[0]), name)
                        lines = [line.strip() for line in body.splitlines()]
                        self.assertEqual(lines.count(ret), 1)
                        self.assertLess(lines.index(scratch), lines.index(ret))
                        finish = body.rindex(scratch)
                        start = body.rindex(clear, 0, finish)
                        self.assertLess(body.rindex("gcm_wipe" if name.endswith("open")
                                                    else "write_u32"), start)
                        self.assertNotIn("call ", body[start:finish])
                        self.assertNotIn("bl ", body[start:finish])

                        if target == "cortex-m0":
                            restore = body.rindex("ldmia r3!, {r4, r5, r6, r7}")
                            release = body.index("mov sp, r3", restore)
                            for offset in range(0, 16, 4):
                                self.assertIn(f"str r2, [sp, #{offset}]", body[restore:release])

    def test_arm64_speed_clear_covers_exact_frame(self):
        from scripts.crypto import machine_flow as flow

        target = "linux-arm64"
        isa = flow.isa_for(target)
        with tempfile.TemporaryDirectory() as work:
            dump, code = flow.compile_source(
                os.environ["LANDIN_REFINE"], ROOT / "scripts/crypto/curve.ldn",
                target, "armv8-a", "speed/auto", work)
        symbols = isa.symbols(code, flow.routines(dump)[0])
        tails = set()
        for routine in ("fe_add", "fe_mul", "fe_reduce", "fe_sub"):
            with self.subTest(routine=routine):
                body = isa.function(code, symbols, "core.curve25519." + routine)
                lines = [line.strip() for line in body.splitlines()]
                frame = next(line for line in lines if line.startswith("sub sp, sp, #"))
                size = int(frame.split("#")[1])
                pairs, tail = divmod(size, 32)
                tails.add(tail)
                self.assertIn(tail, (0, 16))
                start = lines.index("mov x9, sp")
                if lines[start + 1] == "stp xzr, xzr, [x9], #16":
                    # A short frame clears in pairs of registers, unrolled.
                    expected = ["mov x9, sp"] + ["stp xzr, xzr, [x9], #16"] * (size // 16)
                else:
                    label = lines[start + 3].removesuffix(":")
                    expected = ["mov x9, sp", "movi v16.16b, #0", f"movz x11, #{pairs}",
                                label + ":", "stp q16, q16, [x9], #32",
                                "subs x11, x11, #1", "b.ne " + label]
                    if tail:
                        expected.append("stp xzr, xzr, [x9], #16")
                self.assertEqual(lines[start:start + len(expected)], expected)
                self.assertEqual(lines[start + len(expected)], "mov x0, xzr")
                self.assertLess(start, lines.index("mov sp, x29"))
        self.assertEqual(tails, {0, 16})

    def test_thumb2_restores_high_registers_before_clearing_the_whole_frame(self):
        from scripts.crypto import machine_flow as flow

        target = "cortex-m0"
        isa = flow.isa_for(target)
        with tempfile.TemporaryDirectory() as work:
            dump, code = flow.compile_source(
                os.environ["LANDIN_REFINE"], flow.FIXTURES / "library-shared-gcm/main.ldn",
                target, "armv8-m.main", "speed/auto", work)
        body = isa.function(code, isa.symbols(code, flow.routines(dump)[0]), "core.gcm.open")
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        save = lines.index("strd r8, r10, [r6]")
        restore = lines.index("ldrd r8, r10, [r6]")
        self.assertLess(save, lines.index("bl gcm_wipe"))
        self.assertLess(lines.index("bl gcm_wipe"), restore)
        # Compare the word count with the actual prologue, including
        # high-register saves and incoming argument homes.
        frame = next(line for line in lines[:save] if line.startswith("sub sp, #"))
        words, remainder = divmod(int(frame.split("#")[1]), 4)
        self.assertEqual(remainder, 0)
        loop = lines.index(".Llandin_clear_words:")
        self.assertLess(restore, loop - 3)
        self.assertEqual(lines[loop - 3:loop], [
            f"movs r6, #{words}", "movs r2, #0", "mov r3, sp"])
        self.assertEqual(lines[loop + 1:loop + 6], [
            "str r2, [r3]", "adds r3, #4", "subs r6, #1",
            "bne .Llandin_clear_words", "mov r3, r2"])
        self.assertEqual(lines.count("bx lr"), 1)
        self.assertLess(loop, lines.index("mov sp, r6"))
        self.assertLess(lines.index("mov sp, r6"), lines.index("bx lr"))

    def test_narrow_result_and_outgoing_words(self):
        from scripts.crypto import machine_flow as flow

        with tempfile.TemporaryDirectory() as work:
            for target, store, release in (
                    ("linux-x86-64", "movq %rdx, 0(%rsp)", "addq $"),
                    ("cortex-m0", "stmia r3!, {r2}", "add sp, #")):
                isa = flow.isa_for(target)
                dump, code = flow.compile_source(
                    os.environ["LANDIN_REFINE"], flow.FIXTURES / "library-shared-blake3/main.ldn",
                    target, flow.LEVELS[target][0], "none/off", work)
                body = isa.function(code, isa.symbols(code, flow.routines(dump)[0]),
                                    "core.blake3.compress")
                for call in body.split(" mix\n")[1:]:
                    self.assertIn(store, call[:call.index(release)])
                self.assertIn(" mix\n", body)
            target = "linux-x86-64"
            isa = flow.isa_for(target)
            dump, code = flow.compile_source(
                os.environ["LANDIN_REFINE"], flow.FIXTURES / "library-shared-gcm/main.ldn",
                target, flow.LEVELS[target][0], "none/off", work)
            body = isa.function(code, isa.symbols(code, flow.routines(dump)[0]), "core.gcm.open")
            self.assertIn("movzbl %al, %edx", body[:body.rindex("rep stosb")])

    def test_the_report_finds_the_control_and_nothing_else(self):
        refine = Path(os.environ["LANDIN_REFINE"])
        family = next(f for f in erasure.families() if f.name == "x25519")
        with tempfile.TemporaryDirectory() as work:
            rows = erasure.report_rows(refine, family, "linux-x86-64", "size/auto", work)
        self.assertTrue(any(r[0] == "control" and r[2].startswith("copy") for r in rows))
        self.assertFalse([r for r in rows if r[0] != "control"])


    def test_the_report_finds_a_copy_that_overlaps_a_shorter_match(self):
        # The review's case: 8 bytes of the secret, then from the eighth
        # byte on 16 more that stand in a row of it elsewhere.
        refine = Path(os.environ["LANDIN_REFINE"])
        s = erasure.secret("sha256 message", 100)
        h = s[6:14] + s[27:42]
        self.assertEqual(h[7:], s[26:42])
        program = (erasure.SCANNER.format(depth64=16384, depth32=3584, size32=3584,
                                          window=erasure.REPORT_WINDOW)
                   + erasure.literal("secrets", s) + erasure.literal("planted", h)
                   + erasure.REPORT_RESIDUE + """
public main: () -> (code: i32) =
    for i in usize(0)..<lenof planted do
        snapshot[100 + i] = planted[i]
    end for
    _ = residue(1, 0, secrets, snapshot[0..<0])
    code = 0
    for i in usize(0)..<recorded do
        if i32(records[i][4]) > code then
            code = i32(records[i][4])
        end if
    end for
end main
""")
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "main.ldn"
            source.write_text(program)
            status, _ = erasure.compile_run(refine, source, "linux-x86-64", "size/auto", work)
        self.assertEqual(status, 16)


if __name__ == "__main__":
    unittest.main()
