"""Offline regression controls for the compiler and reference harnesses."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from compiler.tests.crypto import controls
from scripts.crypto.ct_test import FlowTests
from scripts.crypto.vectors_test import RunnerTests


def assembly(target, names):
    """Wrap the recorded instructions in the compiler's ELF boundaries."""
    records = controls.record_path(target).read_text()
    return "".join(f"{name}:\n" + records.split(f"[{name}]\n")[1].split("\n[", 1)[0]
                   + f"\t.size {name}, .-{name}\n" for name in names)


def wipe_ir():
    return "".join(
        f"item {index} ROUTINE {name} result none {link}params 1\n"
        "    1 MEMORY_ACCESS VOLATILE_STORE U8 NO_ORDERING NO_ORDERING <- 8 9\n"
        "    2 MEMORY_ACCESS COMPILER_BARRIER U8 NO_ORDERING NO_ORDERING\n"
        for index, name, link in ((1, "zero_explicit", ""), (2, "wipe", "link wipe "),
                                  (3, "forget", "link forget ")))


class EmissionTests(unittest.TestCase):
    def test_dead_local(self):
        target = "linux-x86-64"
        code = assembly(target, controls.WIPES)
        ir = wipe_ir()
        controls.check_wipe(target, code, ir)
        for before, after in (("jb .L4_3", "nop"), ("jb .L4_3", "jb .L4_6"),
                              ("movb %al, (%rcx)", "movb %al, (%rsp)")):
            with self.subTest(before=before, after=after), self.assertRaises(ValueError):
                controls.check_wipe(target, code.replace(before, after), ir)
        fake = code.partition("forget:")[0] + "forget:\nret\n# call zero_explicit\n.size forget, .-forget\n"
        with self.assertRaises(ValueError):
            controls.check_wipe(target, fake, ir)
        for item in ("item 2", "item 3"):
            head, tail = ir.split(item)
            for effect in ("COMPILER_BARRIER", "VOLATILE_STORE"):
                with self.subTest(item=item, effect=effect), self.assertRaises(ValueError):
                    controls.check_wipe(target, code, head + item + tail.replace(effect, "NOP", 1))

    def test_real_call(self):
        target = "xtensa"
        code = assembly(target, controls.WIPES)
        ir = wipe_ir().partition("item 2")[0] + "".join(
            f"item 2 ROUTINE {name} result none link {name} params 1\n"
            "    1 CALL none callee 1 zero_explicit signature 1 <- 2\n"
            for name in ("wipe", "forget"))
        controls.check_wipe(target, code, ir)
        with self.assertRaises(ValueError):
            controls.check_wipe(target, code.replace("call8 zero_explicit", "# call8 zero_explicit"), ir)

    def test_complete_function(self):
        for target, name, original, changes in (
                ("linux-x86-64", "ct_eq", "shrl $31, %esi",
                 ("internal:\njnz internal", ".byte 0x75, 0xfe", "shrl %cl, %esi")),
                ("xtensa", "ct_lt", "ssr a12", ("ssr a2",)),
                ("xtensa", "ct_lt", "movi a12, 31", ("mov a12, a3",))):
            code = assembly(target, [name])
            controls.check_leaf(target, code, name)
            for change in changes:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    controls.check_leaf(target, code.replace(original, change), name)


class HashFlowTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("LANDIN_REFINE"), "set LANDIN_REFINE for compiled leaks")
    def test_compiled_aead_leaks(self):
        from scripts.crypto.aead_flow import KERNELS, TARGETS, audit, routine

        root = Path(__file__).resolve().parents[2]
        fixture = root / "compiler/tests/fixtures/runtime/library-shared-gcm/main.ldn"
        source = (root / "core/gcm/gcm.ldn").read_text()
        # One build per target with independent leaks. A renamed second
        # argument, constant field, module store and early tag exit must
        # each be rejected in the routine that contains it.
        source = source.replace("gcm_state: type", "mut leak: [2]u32 = zeroed\ngcm_state: type")
        source = source.replace("x: u32, y: u32", "x: u32, renamed: u32").replace(
            "mut b := y", "mut b := renamed\n    if renamed == 7 then a = 0 end if")
        source = source.replace("    top :=", "    leak[usize(x & 1)] = x\n    top :=")
        source = source.replace("    next :=", "    xword := leak[usize(x & 1)]\n    next :=").replace(
            "    pair := x ^ next", "    pair := xword ^ next")
        source = source.replace("    for round in", """    local := s.block
    if local[0] == 7 then return end if
    for round in""")
        source = source.replace("        difference = difference |",
                                "        if tag[i] == 0 then return end if\n"
                                "        difference = difference |")
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "mutant").mkdir()
            (folder / "mutant/gcm.ldn").write_text(source)
            (folder / "main.ldn").write_text(fixture.read_text().replace(
                "import core/gcm", "import mutant as gcm"))
            ir = folder / "test.ir"
            for target in TARGETS:
                subprocess.run([os.environ["LANDIN_REFINE"], "compile", "--target=" + target,
                                "--library=" + str(root), "--root=" + work, "--optimize=speed",
                                "--emit=ir", folder / "main.ldn", "-o", ir], check=True)
                dump = ir.read_text()
                for name, sink in (("gcm_multiply", "EQUAL_TO"),
                                   ("gcm_double", "unresolved secret store"),
                                   ("gcm_mix", "LOAD_ELEMENT"),
                                   ("gcm_encrypt", "EQUAL_TO"),
                                   ("gcm_difference", "EQUAL_TO")):
                    with self.subTest(target=target, routine=name):
                        body = routine(dump, "@" + name)
                        if name == "gcm_encrypt":
                            self.assertIn("LOAD_FIELD u32", body)
                        with self.assertRaisesRegex(ValueError, sink):
                            audit(body, kernels=KERNELS["gcm"])

    def test_secret_parameters(self):
        from scripts.crypto.hash_flow import secret_parameters

        params = ("address of [16]u32", "usize", "usize", "usize", "usize", "u32", "u32")
        body = "1 ROUTINE mix params 7 slots 9\n" + "".join(
            f"  slot {i + 2} renamed{i} {kind} param {i}\n"
            for i, kind in enumerate(params, 1))
        self.assertEqual(secret_parameters(body, "mix"), {"8", "9"})
        for drift in ("u64 param 6", "u32 param 7", "u32"):
            with self.assertRaisesRegex(ValueError, "signature"):
                secret_parameters(body.replace("u32 param 6", drift), "mix")

    @unittest.skipUnless(os.environ.get("LANDIN_REFINE"), "set LANDIN_REFINE for compiled leaks")
    def test_compiled_hash_leaks(self):
        from scripts.crypto.hash_flow import audit
        from scripts.crypto.ct import routine

        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            module = folder / "mutant"
            module.mkdir()

            def compile_body(name, function, source, target="linux-x86-64"):
                (module / "kernel.ldn").write_text(source)
                fixture = root / "compiler/tests/fixtures/runtime" / ("library-shared-" + name)
                main = (fixture / "main.ldn").read_text()
                (folder / "main.ldn").write_text(
                    main.replace("import core/" + name, "import mutant as " + name))
                ir = folder / "test.ir"
                subprocess.run([os.environ["LANDIN_REFINE"], "compile", "--target=" + target,
                                "--library=" + str(root), "--root=" + work, "--optimize=speed",
                                "--emit=ir", folder / "main.ldn", "-o", ir], check=True)
                return routine(ir.read_text(), "@" + function)

            sha3 = (root / "core/sha3/sha3.ldn").read_text()
            start = sha3.index("\nabsorb:")
            end = sha3.index("end absorb", start)
            renamed = sha3[:start] + sha3[start:end].replace("byte", "octet") + sha3[end:]
            audit(compile_body("sha3", "absorb", renamed))
            leak = renamed.replace("    i := at / 8", "    if octet == 42 then return end if\n    i := at / 8")
            body = compile_body("sha3", "absorb", leak)
            self.assertIn("octet u8 param 3", body)
            with self.assertRaisesRegex(ValueError, "EQUAL_TO"):
                audit(body)

            blake3 = (root / "core/blake3/blake3.ldn").read_text()
            audit(compile_body("blake3", "compress", blake3))
            for mutant, sink in (("if m[3] == 0 then v[0] = 1 end if", "EQUAL_TO"),
                                 ("v[0] = iv[usize(m[0] & 7)]", "LOAD_ELEMENT")):
                leak = blake3.replace("    v[15] = flags",
                                      "    v[15] = flags\n    m := words.val\n    " + mutant)
                body = compile_body("blake3", "compress", leak)
                self.assertRegex(body, r"LOAD_FIELD u32 slot \d+ field ")
                with self.assertRaisesRegex(ValueError, sink):
                    audit(body)

            array = "mut t: [2]usize = zeroed"
            indexed = ("t[usize(flags & 1)] = usize(words.val[2])\n"
                       "    if t[0] == 0 then v[0] = 1 end if")
            stores = (
                ("STORE_INDIRECT", "mut t: u32 = 0\n    p := addr t\n"
                 "    p.val = words.val[3]\n    if t == 0 then v[0] = 1 end if"),
                ("STORE_ELEMENT slot", array + "\n    " + indexed),
            )
            for target in ("linux-x86-64", "cortex-m0"):
                for op, mutant in stores:
                    with self.subTest(target=target, op=op):
                        leak = blake3.replace("    v[15] = flags",
                                              "    v[15] = flags\n    " + mutant)
                        body = compile_body("blake3", "compress", leak, target)
                        self.assertIn(op, body)
                        with self.assertRaisesRegex(ValueError, "EQUAL_TO"):
                            audit(body)

                with self.subTest(target=target, op="STORE_ELEMENT datum"):
                    leak = blake3.replace("iv: [8]u32", array + "\niv: [8]u32", 1)
                    leak = leak.replace("    v[15] = flags", "    v[15] = flags\n    " + indexed)
                    body = compile_body("blake3", "compress", leak, target)
                    self.assertIn("STORE_ELEMENT datum", body)
                    with self.assertRaisesRegex(
                            ValueError, "unresolved secret store .*STORE_ELEMENT datum"):
                        audit(body)

    def test_constant_index(self):
        from scripts.crypto.hash_flow import audit

        body = ("1 ROUTINE compress values 3\n"
                "    1 LOAD_INDIRECT u32 address slot 1 <- 9\n"
                "    2 LOAD_FIELD u32 slot 3 field 4\n"
                "    3 EQUAL_TO bool <- 2 9")
        with self.assertRaisesRegex(ValueError, "EQUAL_TO"):
            audit(body)

    def test_hash_sinks(self):
        from scripts.crypto.hash_flow import audit

        prefix = ("1 ROUTINE permute values 4\n"
                  "  slot 1 - address of u32\n"
                  "    1 LOAD_INDIRECT u32 address slot 1 <- 9\n"
                  "    2 STORE slot 2 <- 1\n"
                  "    3 LOAD u32 slot 2\n    4 ")
        audit(prefix + "STORE_INDIRECT address slot 1 <- 9 3")
        for op in ("STORE datum 4 t <- 3", "STORE_FIELD datum 4 t field 1 <- 3",
                   "STORE_ELEMENT datum 4 t <- 9 3"):
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, "unresolved secret store"):
                audit(prefix + op)
        for op in ("STORE_INDIRECT address slot 1 <- 3 9",
                   "STORE_INDIRECT address slot 8 <- 9 3",
                   "LOAD_ELEMENT u32 slot 1 <- 3",
                   "STORE_ELEMENT slot 1 <- 3 9",
                   "SHIFT_LEFT u32 <- 9 3",
                   "BRANCH target 1 alternative 2 <- 3",
                   "REMAINDER u32 <- 3 9",
                   "LESS_THAN bool <- 3 9"):
            with self.subTest(op=op), self.assertRaises(ValueError):
                audit(prefix + op)


if __name__ == "__main__":
    unittest.main()
