"""Offline regression controls for the compiler and reference harnesses."""
import os
from pathlib import Path
import shutil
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


class CurveFlowTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("LANDIN_REFINE"), "set LANDIN_REFINE for compiled leaks")
    def test_compiled_curve_leaks(self):
        from scripts.crypto.curve_flow import MODULE, TARGETS, check_kernel, routines

        root = Path(__file__).resolve().parents[2]
        fixture = root / "scripts/crypto/curve.ldn"
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for tree in ("core", "platform"):
                shutil.copytree(root / tree, folder / tree)
            module = folder / "core/curve25519"

            def change(file, original, replacement):
                source = module / file
                text = source.read_text()
                self.assertIn(original, text)
                source.write_text(text.replace(original, replacement, 1))

            # One compile per target. Each independent leak must fail in
            # its own kernel even if a different leak also gets inlined.
            change("x.ldn", "mask: u32) -> none =",
                   "renamed: u32) -> none =\n    if renamed == 7 then return end if")
            change("x.ldn", "fe_word(mask & 1)", "fe_word(renamed & 1)")
            change("x.ldn", "        diff = diff |",
                   "        if output[i] == 1 then ok = false return end if\n        diff = diff |")
            change("ed.ldn", "ed_point: type", "mut leak: [2]u32 = zeroed\ned_point: type")
            # The comb's table select on 32-bit targets, the masked
            # affine table on 64-bit ones: a secret digit as an index.
            change("ed.ldn", "            delta :=",
                   "            leak[usize(flip & 1)] = flip\n            delta :=")
            change("ed.ldn", "            unit :=",
                   "            leak[usize(digit & 1)] = digit\n            unit :=")
            change("ed.ldn", "    ed_base_encoded(s.w, s.expanded[0..<32], s.key)",
                   "    if s.expanded[0] == 7 then return end if\n"
                   "    ed_base_encoded(s.w, s.expanded[0..<32], s.key)")
            for bias in ("6755399441055687", "low_bias"):
                start = "    dst[0] = a.val[0] +% " + bias
                change("field.ldn", start, "    leak[0] = u32(a.val[0] & 1)\n" + start)
            # RV32's rows read the whole digit, the other 32-bit rows
            # its halves; the first match is in RV32's fe_rows and the
            # halves' fe_mul.
            change("field.ldn", "x := a.val[i]\n",
                   "x := u32((u64(a.val[i]) *% u64(w.b[0])) & 0xffffffff)\n")
            change("field.ldn", "x := a.val[i] & 8191",
                   "x := u32((u64(a.val[i]) *% u64(b.val[0])) & 8191)")
            change("field.ldn", "x := a.val[4 - i]", "x := a.val[4 - i] / b.val[0]")
            change("scalar.ldn", "u32(ed_order[i])", "u32(ed_order[usize(a[i] & 31)])")
            change("scalar.ldn", "total +% u32(r[i])", "total / u32(r[i])")

            ir = folder / "test.ir"
            for target in TARGETS:
                subprocess.run([os.environ["LANDIN_REFINE"], "compile", "--target=" + target,
                                "--library=" + work, "--optimize=speed", "--emit=ir-annotated",
                                fixture, "-o", ir], check=True)
                kernels = dict(routines(ir.read_text()))
                narrow = target in ("rv32", "xtensa", "cortex-m0")
                for name, sink in (("x_swap", "EQUAL_TO"), ("x25519", "EQUAL_TO"),
                                   ("ed_select" if narrow else "ed_base",
                                    "unresolved secret store .*STORE_ELEMENT"),
                                   ("ed_sign", "EQUAL_TO"),
                                   ("fe_sub", "unresolved secret store .*STORE_FIELD datum"),
                                   ("fe_rows" if target == "rv32" else "fe_mul",
                                    "WRAPPING_MULTIPLY u64" if narrow else "DIVIDE"),
                                   ("ed_borrow", "LOAD_ELEMENT"), ("ed_mul_add", "DIVIDE")):
                    with self.subTest(target=target, routine=name):
                        body = kernels[MODULE + name]
                        if name == "ed_sign":
                            # The planted branch reads a byte of the expanded seed.
                            self.assertRegex(body, r"LOAD_(?:FIELD|ELEMENT) u8 slot ")
                        with self.assertRaisesRegex(ValueError, sink):
                            check_kernel(body, scratch={"rv32": "rv32", "xtensa": "halves",
                                                        "cortex-m0": "halves"}.get(target, "wide"))

    def test_mask_signature_and_sinks(self):
        from scripts.crypto.curve_flow import check_kernel

        prefix = ("1 ROUTINE core.curve25519.x_swap result none signature 1 params 3 values 2\n"
                  "  slot 1 - address of [10]u32 param 1\n"
                  "  slot 2 - address of [10]u32 param 2\n"
                  "  slot 7 renamed u32 param 3\n"
                  "    1 LOAD u32 slot 7\n    2 ")
        check_kernel(prefix + "BITWISE_XOR u32 <- 1 1")
        with self.assertRaisesRegex(ValueError, "signature"):
            check_kernel(prefix.replace("u32 param 3", "u64 param 3") + "LEAVE")
        for op in ("BRANCH target 1 alternative 2 <- 1",
                   "LOAD_ELEMENT u32 slot 3 <- 1",
                   "STORE_ELEMENT slot 3 <- 1 1",
                   "STORE slot 9 <- 1",
                   "STORE_FIELD datum 4 t field 1 <- 1",
                   "STORE_VARIANT_FIELD destination slot 3 field 1 case 1 payload field 1 <- 1",
                   "STORE_INDIRECT address slot 9 <- 1 1",
                   "CALL none callee 1 core.curve25519.x_swap signature 1 <- 1 1 1",
                   "CALL none callee 2 other.x_swap signature 1 <- 1 1 1"):
            with self.subTest(op=op), self.assertRaises(ValueError):
                check_kernel(prefix + op)

    def test_field_and_multiply(self):
        from scripts.crypto.curve_flow import check_kernel

        prefix = ("1 ROUTINE core.curve25519.fe_reduce result none signature 1 params 1 values 2\n"
                  "  slot 1 - address of [10]u32 param 1\n"
                  "    1 LOAD_FIELD u32 slot 2 field 1\n    2 ")
        check_kernel(prefix + "WRAPPING_MULTIPLY u32 <- 1 1")
        for op in ("WRAPPING_MULTIPLY u64", "MULTIPLY u32", "DIVIDE u32", "EQUAL_TO bool"):
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, op):
                check_kernel(prefix + op + " <- 1 1")

    def test_inventory_and_public_calls(self):
        from scripts.crypto.curve_flow import check_dump, check_kernel

        with self.assertRaisesRegex(ValueError, "missing kernels"):
            check_dump("")
        with self.assertRaisesRegex(ValueError, "unexpected or duplicate"):
            check_dump("item 1 ROUTINE core.curve25519.unknown result none")

        body = ("1 ROUTINE core.curve25519.fe_inv result none signature 1 params 3 values 1\n"
                "  slot 1 - address of struct ([15]u32,[21]u32) nominal fe_wide param 1\n"
                "  slot 2 - address of [10]u32 param 2\n"
                "  slot 3 - pointer to [10]u32 param 3\n"
                "    1 CALL none callee 2 core.curve25519.fe_mul signature 2 <- 1 2 3 3")
        check_kernel(body)
        with self.assertRaisesRegex(ValueError, "new call"):
            check_kernel(body.replace("fe_mul", "ed_verify"))
        with self.assertRaisesRegex(ValueError, "inline call"):
            check_kernel(body + "\n  inline 1 callee 3 core.curve25519.ed_decode_negative")

    def test_field_store_reaches_reload(self):
        from scripts.crypto.curve_flow import check_kernel

        body = ("1 ROUTINE core.curve25519.fe_reduce result none signature 1 params 1 values 5\n"
                "  slot 1 - address of [10]u32 param 1\n"
                "  slot 2 - elements 2 of usize\n"
                "    1 LOAD_INDIRECT u32 address slot 3 <- 9\n"
                "    2 CONVERSION usize <- 1\n"
                "    3 STORE_FIELD slot 2 field 1 <- 2\n"
                "    4 LOAD_FIELD usize slot 2 field 1\n"
                "    5 EQUAL_TO bool <- 4 9")
        with self.assertRaisesRegex(ValueError, "EQUAL_TO"):
            check_kernel(body)
        with self.assertRaisesRegex(ValueError, "unresolved secret store"):
            check_kernel(body.replace("elements 2 of usize", "address of [2]usize"))

    def test_hoisted_store_destination(self):
        from scripts.crypto.hash_flow import audit

        body = ("1 ROUTINE compress values 8\n"
                "  slot 1 - elements 2 of usize\n"
                "  slot 2 - address of [2]usize\n"
                "  slot 3 - address of [2]usize\n"
                "    1 STORAGE_ADDRESS usize storage slot 1\n"
                "    2 STORE slot 2 <- 1\n"
                "    3 STORE slot 3 <- 1\n"
                "    4 LOAD_INDIRECT u32 address slot 4 <- 9\n"
                "    5 CONVERSION usize <- 4\n"
                "    6 STORE_ELEMENT slot 2 <- 9 5 unchecked\n"
                "    7 LOAD_ELEMENT usize slot 3 <- 9 unchecked\n"
                "    8 EQUAL_TO bool <- 7 9")
        with self.assertRaisesRegex(ValueError, "EQUAL_TO"):
            audit(body)
        with self.assertRaisesRegex(ValueError, "unresolved secret store"):
            audit(body.replace("storage slot 1", "storage datum 1 table"))


class HashFlowTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("LANDIN_REFINE"), "set LANDIN_REFINE for compiled leaks")
    def test_compiled_aead_leaks(self):
        from scripts.crypto.aead_flow import (BLOCK_KERNELS, HELPERS, KERNELS, NARROW, TARGETS,
                                              WIDE_TARGETS, audit, audit_equality, routine)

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
        # The 32-bit kernels' counterparts of the renamed argument and the
        # secret index (D8001); the early exit above reaches gcm_encrypt2.
        for old, new in (
                ("gcm_subword32: (inout q: [8]u32, x: u32) -> (result: u32) =\n",
                 "gcm_subword32: (inout q: [8]u32, renamed: u32) -> (result: u32) =\n"
                 "        x := renamed\n        if renamed == 7 then q[0] = 0 end if\n"),
                ("            x := c[i]\n            y := s.hb[i]\n",
                 "            x := c[i]\n            y := s.hb[i] ^ c[usize(x & 1)]\n")):
            self.assertEqual(source.count(old), 1, old)
            source = source.replace(old, new)
        # The one-block primitive and its 32-bit adapter, which only it
        # calls: an exit on the cipher's output and one on the input block.
        for old, new in (
                ("        gcm_encrypt2(s, rounds, q)\n        for i in usize(0)..<4 do\n"
                 "            s.block[i] = q[2 * i]\n",
                 "        gcm_encrypt2(s, rounds, q)\n        if q[0] == 7 then return end if\n"
                 "        for i in usize(0)..<4 do\n            s.block[i] = q[2 * i]\n"),
                ("    gcm_encrypt(s, rounds)\n    for i in usize(0)..<16 do\n",
                 "    return when input[0] == 7\n    gcm_encrypt(s, rounds)\n"
                 "    for i in usize(0)..<16 do\n")):
            self.assertEqual(source.count(old), 1, old)
            source = source.replace(old, new)
        block = root / "compiler/tests/fixtures/runtime/library-shared-aes-block/main.ldn"
        comparison = (root / "core/mem/equal.ldn").read_text()
        self.assertIn("        diff = diff |", comparison)
        comparison = comparison.replace("        diff = diff |",
                                        "        if a[i] == 0 then return end if\n"
                                        "        diff = diff |")
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for tree in ("core", "platform"):
                shutil.copytree(root / tree, folder / tree)
            (folder / "core/gcm/gcm.ldn").write_text(source)
            (folder / "core/mem/equal.ldn").write_text(comparison)
            ir = folder / "test.ir"
            for target in TARGETS:
                subprocess.run([os.environ["LANDIN_REFINE"], "compile", "--target=" + target,
                                "--library=" + work, "--optimize=speed",
                                "--emit=ir", fixture, "-o", ir], check=True)
                dump = ir.read_text()
                wide = target in WIDE_TARGETS
                controls = ((("gcm_multiply", "EQUAL_TO"),
                             ("gcm_double", "unresolved secret store"),
                             ("gcm_mix", "LOAD_ELEMENT"),
                             ("gcm_encrypt", "EQUAL_TO")) if wide else
                            (("gcm_subword32", "EQUAL_TO"),
                             ("gcm_double", "unresolved secret store"),
                             ("gcm_product", "LOAD_ELEMENT"),
                             ("gcm_encrypt2", "EQUAL_TO")))
                for name, sink in controls:
                    with self.subTest(target=target, routine=name):
                        body = routine(dump, "@" + name)
                        if name in ("gcm_encrypt", "gcm_encrypt2"):
                            self.assertIn("LOAD_FIELD u32", body)
                        with self.assertRaisesRegex(ValueError, sink):
                            audit(body, kernels=KERNELS["gcm"] if wide else NARROW["gcm"],
                                  products=() if wide else ("gcm_product",))
                with self.subTest(target=target, routine="equal_constant_time"):
                    with self.assertRaisesRegex(ValueError, "EQUAL_TO"):
                        audit_equality(routine(dump, "@equal_constant_time"))
                subprocess.run([os.environ["LANDIN_REFINE"], "compile", "--target=" + target,
                                "--library=" + work, "--optimize=speed",
                                "--emit=ir", block, "-o", ir], check=True)
                dump = ir.read_text()
                for name in ("encrypt_block",) if wide else ("gcm_encrypt", "encrypt_block"):
                    with self.subTest(target=target, routine=name, program="block"):
                        with self.assertRaisesRegex(ValueError, "EQUAL_TO"):
                            audit(routine(dump, "@" + name), kernels=BLOCK_KERNELS[wide],
                                  helpers=HELPERS["gcm"] if name == "encrypt_block" else ())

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
    def test_compiled_digest_store_leak(self):
        # The emitted-code check reads store_512, which serializes the
        # secret digest words Ed25519 signing hashes: a branch on one fails
        # on every kind of target, and the library's own body passes.
        from scripts.crypto import machine_flow as F

        root = Path(__file__).resolve().parents[2]
        fixture = Path("compiler/tests/fixtures/runtime/crypto-hkdf-512/main.ldn")
        names = ("core.sha2.store_512",)
        inventory = set(n for v in F.INVENTORIES.values() for ns in v.values() for n in ns)
        saved = F.LIBRARY
        with tempfile.TemporaryDirectory() as work:
            for tree in ("core", "platform"):
                shutil.copytree(root / tree, Path(work) / tree)
            source = Path(work) / "core/sha2/sha512.ldn"
            text = source.read_text()
            clean = "    low := u32(value & 0xffffffff)\n"
            self.assertIn(clean, text)
            try:
                for target in ("linux-x86-64", "cortex-m0", "rv32", "xtensa", "wasm32"):
                    level = F.LEVELS[target][0]
                    for mutant in (False, True):
                        source.write_text(text.replace(
                            clean, clean + "    if high == 7 then return end if\n") if mutant else text)
                        F.LIBRARY = work
                        with self.subTest(target=target, mutant=mutant):
                            (dig, findings), = F.check_source(
                                os.environ["LANDIN_REFINE"], fixture, names, target, level,
                                "speed/auto", work, inventory).values()
                            if mutant:
                                self.assertTrue(any("secret branch" in f.what for f in findings),
                                                findings)
                            else:
                                self.assertEqual(findings, [])
            finally:
                F.LIBRARY = saved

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
            #  compress writes its words through the caller's block, and a
            #  secret indirect u32 store taints every u32 load, flags among
            #  them; the public index is the usize size so the control
            #  still reaches the comparison through the local array.
            indexed = ("t[size & 1] = usize(words.val[2])\n"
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

    def test_chacha_vector_xor(self):
        from scripts.crypto.hash_flow import audit

        for lanes in (2, 4):
            body = ("1 ROUTINE chacha_xor values 3\n"
                    "  slot 1 - address of u64\n"
                    f"    1 LOAD_INDIRECT array lanes {lanes} u64 address slot 1 <- 9\n"
                    f"    2 LANEWISE array lanes {lanes} u64 BITWISE_XOR <- 9 1\n"
                    f"    3 STORE_INDIRECT lanes {lanes} u64 address slot 1 <- 9 2")
            audit(body)
            with self.assertRaisesRegex(ValueError, "secret address"):
                audit(body.replace("<- 9 2", "<- 2 9"))
            with self.assertRaisesRegex(ValueError, "LANEWISE"):
                audit(body.replace("BITWISE_XOR", "SHIFT_LEFT"))

    def test_hash_sinks(self):
        from scripts.crypto.hash_flow import audit

        prefix = ("1 ROUTINE permute values 4\n"
                  "  slot 1 - address of u32\n"
                  "  slot 2 - u32\n"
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
