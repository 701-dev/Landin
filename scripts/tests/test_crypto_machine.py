"""The emitted-code secret-flow check (scripts/crypto/machine_flow.py) on
hand-written code, without a compiler: each kind of leak it must refuse,
the forms it must accept, the reviewed records and the WebAssembly reader.
The compiled matrix and controls run as scripts/crypto/evidence.py checks."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "crypto"))
sys.path.insert(0, str(ROOT / "compiler" / "tests" / "crypto"))

import machine as M  # noqa: E402
import machine_flow as F  # noqa: E402


class VectorTests(unittest.TestCase):
    def test_xor_sources(self):
        isa = F.isa_for("linux-x86-64")
        for code in ("xorl %eax, %eax", "pxor %xmm1, %xmm1",
                     "vpxor %ymm1, %ymm1, %ymm3"):
            with self.subTest(code=code):
                self.assertIn("set", [op.kind for op in isa.decode(code, {})[0].ops])
        for code, width in (("pxor (%rdi), %xmm1", 16),
                            ("vpxor (%rdi), %xmm1, %xmm1", 16),
                            ("vpxor (%rdi), %ymm1, %ymm1", 32)):
            with self.subTest(code=code):
                load, combine = isa.decode(code, {})[0].ops
                self.assertEqual((load.kind, load.width, combine.kind), ("load", width, "alu"))
                self.assertIn(load.dst, combine.srcs)
                self.assertIn("xmm1", combine.srcs)

    def test_bare_memory_operands_are_refused(self):
        isa = F.isa_for("linux-x86-64")
        for code in ("xorl secret, %eax", "pxor secret, %xmm1",
                     "vpxor secret, %ymm1, %ymm1", "vmovdqu secret, %ymm1"):
            with self.subTest(code=code), self.assertRaisesRegex(M.Refusal, "bare memory"):
                isa.decode(code, {})
        self.assertEqual(isa.decode("jmp destination", {})[0].ops[0].target, "destination")

    def test_upper_half_of_ymm_memory_reaches_result(self):
        region = M.Region("input", lambda lo, hi, w: M.SEC if hi + w > 16 else M.PUB,
                          writable=False, extent=32)
        code = ("vpxor %ymm1, %ymm1, %ymm1\nvpxor (%rdi), %ymm1, %ymm1\n"
                "vmovq %xmm1, %rax\ntestq %rax, %rax\njne .L1\n.L1:\nret\n")
        # Vector taint covers the whole register, including the upper lanes.
        self.assertIn("secret branch", run("linux-x86-64", code, [M.pointer("input")],
                                           {"input": region}))

    def test_empty_filter_fails(self):
        for filters in (["--target", "linux-arm64", "--level", "x86-64-v3"],
                        ["--routine", "missing"], ["--target", "rv32", "--routine", "four_512"]):
            with self.subTest(filters=filters), patch("sys.stderr") as err:
                self.assertEqual(F.main(["unused", *filters]), 1)
                self.assertIn("no routines selected", str(err.write.call_args_list))

    def test_portable_levels(self):
        for level, op in (("x86-64-v4", "aesenc"), ("x86-64-v3", "sha256msg2"),
                          ("armv8-a", "pmull"), ("armv8-a+crypto", "eor3"),
                          ("rv64gc_zkn", "vsha2ch.vv"), ("rv64gcv_zvkn", "sha512sum1"),
                          ("rv32imac", "rori")):
            with self.subTest(level=level), self.assertRaises(M.Refusal):
                F.check_level(level, f"  {op} operands")

    def test_chacha_level(self):
        narrow = "pxor %xmm9, %xmm8"
        wide = "vpxor %ymm9, %ymm8, %ymm8"
        F.check_chacha_xor("x86-64-v1", narrow)
        F.check_chacha_xor("x86-64-v3", wide)
        F.check_chacha_xor("armv8-a", "eor v18.16b, v18.16b, v19.16b")
        for level, body in (("x86-64-v2", narrow + "\n" + wide),
                            ("x86-64-v4", narrow),
                            ("x86-64-v1", "pxor %xmm0, %xmm0"),
                            ("armv8.1-a", "eor v2.16b, v1.16b, v1.16b")):
            with self.subTest(level=level), self.assertRaises(M.Refusal):
                F.check_chacha_xor(level, body)


class ParameterTests(unittest.TestCase):
    def test_fixed_alternatives(self):
        name = "core.curve25519.fe_sq"
        for word in (4, 8):
            self.assertEqual(F.source_params(name, word),
                             [("w", True, None), ("dst", True, None), ("a", False, None)])
        with patch.object(Path, "read_text", return_value=(
                "    fe_sq: (a: []u32) -> none\n    fe_sq: (a: []mut u32) -> none")):
            with self.assertRaisesRegex(M.Refusal, "parameter lists differ"):
                F.source_params(name, 4)


def run(target, code, args, regions=None, calls=None, policy=frozenset()):
    """Interpret CODE for TARGET with ARGS in its argument registers."""
    isa = F.isa_for(target)
    locations = isa.locations([None] * len(args), isa.ABI.word)
    regs, stack = isa.entry([None] * len(args), locations, args, isa.ABI.word)
    instructions = isa.decode(code, {})
    blocks, entry = M.blocks_of(instructions)
    machine = M.Machine("test", blocks, entry, isa.ABI, regions or {}, regs, stack,
                        calls or {}, policy)
    return [f.what for f in machine.run()]


def table(secret=True):
    return {"arg2": M.Region("arg2", lambda lo, hi, w: M.SEC if secret else M.PUB,
                             writable=False, extent=16)}


class Leaks(unittest.TestCase):
    def test_mulx_both_halves_and_flags(self):
        for result in ("%rdx", "%rdi"):
            code = ("cmpq $0, %rsi\nmulxq %rdi, %rdx, %rdi\n"
                    f"testq {result}, {result}\njne .L1\n.L1:\nret\n")
            for args in ([M.SEC, M.PUB, M.PUB], [M.PUB, M.PUB, M.SEC]):
                self.assertIn("secret branch", run("linux-x86-64", code, args))
        code = "cmpq $0, %rsi\nmulxq %rdi, %rdx, %rdi\njne .L1\n.L1:\nret\n"
        self.assertIn("secret branch", run("linux-x86-64", code, [M.PUB, M.SEC, M.PUB]))

    def test_stack_probe(self):
        code = """stp x29, x30, [sp, #-16]!
mov x29, sp
movz x15, #2
cbz x15, .L1_tail
.L1:
sub sp, sp, #1, lsl #12
str xzr, [sp]
subs x15, x15, #1
b.ne .L1
.L1_tail:
"""
        decode = F.isa_for("linux-arm64").decode
        def stores(body):
            return sum(ins.text.strip() == "str xzr, [sp]" for ins in decode(body, {}))
        self.assertEqual(stores(code), 2)
        self.assertEqual(stores(code.replace("subs x15, x15, #1", "subs x15, x15, #2")), 1)

    def test_copy_arms_fold(self):
        code = """orr x11, x9, x10
tst x11, #7
b.ne .L5_bytes
movz x11, #2
.L5_words:
ldr x12, [x10], #8
str x12, [x9], #8
subs x11, x11, #1
b.ne .L5_words
movz x11, #0
b .L5_tail
.L5_bytes:
movz x11, #16
.L5_tail:
cbz x11, .L5_end
.L5:
ldrb w12, [x10], #1
strb w12, [x9], #1
subs x11, x11, #1
b.ne .L5
.L5_end:
"""
        decode = F.isa_for("linux-arm64").decode
        def folded(body):
            return any(not ins.ops and not ins.label and ins.text.strip() == "b.ne .L5_bytes"
                       for ins in decode(body, {}))
        self.assertTrue(folded(code))
        # Arms that copy different lengths stay apart.
        self.assertFalse(folded(code.replace("movz x11, #16", "movz x11, #24")))

    def test_branch_on_a_secret(self):
        code = "\tcmpl $1, %edi\n\tjne .L1\n\tmovl $7, %eax\n.L1:\n\tret\n"
        self.assertIn("secret branch", run("linux-x86-64", code, [M.SEC]))
        self.assertEqual(run("linux-x86-64", code, [M.PUB]), [])

    def test_address_from_a_secret(self):
        code = "\tandq $15, %rdi\n\tmovzbl (%rsi,%rdi), %eax\n\tret\n"
        found = run("linux-x86-64", code, [M.SEC, M.pointer("arg2")], table())
        self.assertIn("secret address", found)
        self.assertEqual(run("linux-x86-64", code, [M.PUB, M.pointer("arg2")], table()), [])

    def test_division_by_a_secret(self):
        code = "\tmovl %edi, %eax\n\txorl %edx, %edx\n\tdivl %esi\n\tret\n"
        self.assertIn("secret division", run("linux-x86-64", code, [M.PUB, M.SEC]))

    def test_variable_shift_by_a_secret(self):
        code = "\tmovl %esi, %ecx\n\tshll %cl, %edi\n\tmovl %edi, %eax\n\tret\n"
        self.assertIn("secret shift count", run("linux-x86-64", code, [M.PUB, M.SEC]))
        self.assertEqual(run("linux-x86-64", code, [M.SEC, M.PUB]), [])

    def test_truth_value_made_by_a_branch(self):
        # A backend without a flag-to-register instruction: Cortex-M0.
        code = ("\tcmp r0, r1\n\tbcc .L2\n\tmovs r0, #0\n\tb .L3\n"
                ".L2:\n\tmovs r0, #1\n.L3:\n\tbx lr\n")
        self.assertIn("secret branch", run("cortex-m0", code, [M.SEC, M.SEC]))
        # The same truth value from a flag: no branch, nothing to refuse.
        self.assertEqual(run("linux-x86-64", "\tcmpl %esi, %edi\n\tsetb %al\n\tret\n",
                             [M.SEC, M.SEC]), [])

    def test_variable_latency_multiply(self):
        code = "\tumull r0, r1, r2, r3\n\tbx lr\n"
        policy = F.isa_for("cortex-m0").variable_latency("armv7-m")
        found = run("cortex-m0", code, [M.PUB, M.PUB, M.SEC, M.SEC], policy=policy)
        self.assertIn("secret operand of variable-latency umull", found)
        self.assertEqual(run("cortex-m0", code, [M.PUB, M.PUB, M.SEC, M.SEC]), [])

    def test_unknown_callee_is_refused(self):
        code = "\tcall opaque\n\tret\n"
        with self.assertRaisesRegex(M.Refusal, "unknown callee opaque"):
            run("linux-x86-64", code, [M.SEC])

    def test_checked_narrowing_of_a_secret(self):
        # u8(x): the range check traps on the secret itself.
        code = "\tcmpl $255, %edi\n\tja .Ltrap\n\tmovl %edi, %eax\n\tret\n.Ltrap:\n\tud2\n"
        self.assertIn("secret branch", run("linux-x86-64", code, [M.SEC]))
        # A range the code proves first decides the check: no branch on it.
        proved = "\tandl $255, %edi\n" + code
        self.assertEqual(run("linux-x86-64", proved, [M.SEC]), [])


class Soundness(unittest.TestCase):
    """Forms whose result a first version of the checker got wrong."""

    def test_carry_chain_reads_the_flags(self):
        # The carry of a secret comparison, materialised by a carry chain.
        cases = (("linux-x86-64", "\tcmpq %rsi, %rdi\n\tsbbq %rax, %rax\n"
                  "\ttestq %rax, %rax\n\tjne .L1\n\tmovl $7, %eax\n.L1:\n\tret\n"),
                 ("linux-arm64", "\tcmp x0, x1\n\tadc x2, xzr, xzr\n"
                  "\tcbnz x2, .L1\n\tmov x0, #7\n.L1:\n\tret\n"),
                 ("cortex-m0", "\tcmp r0, r1\n\tmovs r2, #0\n\tsbcs r2, r2\n"
                  "\tcmp r2, #0\n\tbne .L1\n\tmovs r0, #7\n.L1:\n\tbx lr\n"))
        for target, code in cases:
            with self.subTest(target=target):
                self.assertIn("secret branch", run(target, code, [M.SEC, M.SEC]))
                self.assertEqual(run(target, code, [M.PUB, M.PUB]), [])

    def test_conditional_increment_is_not_its_operand(self):
        # csinc makes zero or one from two zeros: the range is not (0, 0).
        code = ("\tcmp x0, x1\n\tcsinc x2, xzr, xzr, eq\n"
                "\tcbnz x2, .L1\n\tmov x0, #7\n.L1:\n\tret\n")
        self.assertIn("secret branch", run("linux-arm64", code, [M.SEC, M.SEC]))
        code = ("\tcmp x0, x1\n\tcinc x2, xzr, eq\n"
                "\tcbnz x2, .L1\n\tmov x0, #7\n.L1:\n\tret\n")
        self.assertIn("secret branch", run("linux-arm64", code, [M.SEC, M.SEC]))

    def test_arithmetic_shift_of_a_possibly_negative_word(self):
        # sar of a word that may have its sign bit set is no logical shift:
        # the result can be all ones, so the check against zero is real.
        a = M.V(True, num=(0, 2 ** 32 - 1))
        machine = M.Machine("test", {}, None, F.isa_for("linux-x86-64").ABI, {}, {}, {}, {},
                            frozenset())
        st = M.State({"r": a}, {}, M.PUB)
        v = machine.alu(st, None, M.Op("alu", dst="d", srcs=("r", 31), detail="sar",
                                       extra={"bits": 32}))
        self.assertNotEqual(v.num, (0, 1))
        v = machine.alu(st, None, M.Op("alu", dst="d", srcs=("r", 31), detail="shr",
                                       extra={"bits": 32}))
        self.assertEqual(v.num, (0, 1))

    def test_two_disclosures_that_read_alike_are_two(self):
        import machine_disclose
        code = ("\ttestq %rdi, %rdi\n\tjne .L1\n\tmovl $1, %eax\n"
                ".L1:\n\ttestq %rsi, %rsi\n\tjne .L2\n\tmovl $2, %eax\n"
                ".L2:\n\tret\n")
        isa = F.isa_for("linux-x86-64")
        locations = isa.locations([None] * 2, isa.ABI.word)
        regs, stack = isa.entry([None] * 2, locations, [M.SEC, M.SEC], isa.ABI.word)
        blocks, entry = M.blocks_of(isa.decode(code, {}))
        disclosure = machine_disclose.Disclosure(None, None, {})
        machine = M.Machine("test", blocks, entry, isa.ABI, {}, regs, stack, {},
                            frozenset(), disclosure)
        self.assertEqual(machine.run(), [])
        self.assertEqual([f.what for f in disclosure.verdict(machine)],
                         ["more than one disclosed status"])

    def test_narrow_argument_is_its_low_part(self):
        # A bool argument written as its low byte: the stale high bits of
        # the register are not the callee's.  The whole register is.
        isa = F.isa_for("linux-x86-64")
        require = F.Contract("core.panic.require", [("scalar", False, None, None)], (), False,
                             "none", False, 8, isa, (1,))
        code = "\tmovb $1, %dil\n\tcall require\n\tret\n"
        self.assertEqual(run("linux-x86-64", code, [M.SEC], calls={"require": require}), [])
        whole = F.Contract("core.panic.require", [("scalar", False, None, None)], (), False,
                           "none", False, 8, isa, (8,))
        self.assertIn("secret argument 1 to core.panic.require",
                      run("linux-x86-64", code, [M.SEC], calls={"require": whole}))

    def test_thumb_fill_across_literal_pool(self):
        isa = F.isa_for("cortex-m0")
        code = """.Lhead:
    b .Lbody
    .balign 4
.Lpool:
    .word 299
.Lbody:
    str r5, [r0]
    adds r0, #4
    subs r4, #1
    bne .Lhead
"""
        decoded = isa.decode(code, {})
        self.assertEqual([ins.label for ins in decoded if ins.label], [".Lhead", ".Lbody"])
        self.assertEqual([op.kind for ins in decoded for op in ins.ops][:2], ["jump", "copy"])
        for branch in ("bne .Lbody", "b .Lother"):
            altered = isa.decode(code.replace("b .Lbody", branch), {})
            self.assertNotIn("copy", [op.kind for ins in altered for op in ins.ops])

    def test_block_loop_pointer_advances_by_bytes(self):
        # rep stosq over two words leaves rdi 16 bytes on, not 2.
        code = "\tmovl $2, %ecx\n\txorl %eax, %eax\n\trep stosq\n\tret\n"
        isa = F.isa_for("linux-x86-64")
        ops = [op for ins in isa.decode(code, {}) for op in ins.ops
               if op.kind == "alu" and op.dst == "rdi"]
        self.assertEqual([op.extra.get("scale") for op in ops], [8])


class Records(unittest.TestCase):
    key = ("linux-x86-64", "x86-64-v1", "speed/auto", "core.x.f")

    def test_no_record_keeps_findings(self):
        found = [M.Finding("core.x.f", "secret branch")]
        self.assertEqual(F.judge(self.key, "aa", found, {}), found)

    def test_matching_record_clears_a_reviewed_body(self):
        found = [M.Finding("core.x.f", "secret branch")]
        self.assertEqual(F.judge(self.key, "aa", found, {self.key: "aa"}), [])

    def test_changed_body_invalidates_its_record(self):
        found = [M.Finding("core.x.f", "secret branch")]
        (stands,) = F.judge(self.key, "bb", found, {self.key: "aa"})
        self.assertIn("changed body bb invalidates its reviewed record aa", stands.what)

    def test_record_for_a_clean_body_is_stale(self):
        (stands,) = F.judge(self.key, "aa", [], {self.key: "aa"})
        self.assertIn("stale reviewed record", stands.what)

    def test_record_file_parses(self):
        self.assertEqual(F.read_records(), {})


class CurveSelection(unittest.TestCase):
    CURVE = next(iter(F.CURVE))
    FIELD32 = {"core.curve25519." + n for n in ("fe_carry", "fe_fold", "fe_sq_rows")}
    COMB = {"core.curve25519." + n for n in ("ed_recode", "ed_select")}
    ROWS = {"core.curve25519.fe_rows"}

    def selected(self, target):
        names = set(F.select(F.CURVE[self.CURVE], target, F.LEVELS[target][0]))
        self.assertEqual(len(names), len(F.select(F.CURVE[self.CURVE], target,
                                                  F.LEVELS[target][0])))
        return names

    def test_each_target_audits_the_curve_routines_it_compiles(self):
        # The 32-bit field on every 32-bit word, the comb where the target
        # is freestanding, the shared rows on RV32: by name, every target.
        extra = {
            "cortex-m0": self.FIELD32 | self.COMB, "xtensa": self.FIELD32 | self.COMB,
            "rv32": self.FIELD32 | self.COMB | self.ROWS, "wasm32": self.FIELD32 | self.COMB,
            "wasm32-wasi": self.FIELD32, "wasm32-browser": self.FIELD32,
        }
        shared = self.selected("linux-x86-64")
        self.assertFalse(shared & (self.FIELD32 | self.COMB | self.ROWS))
        self.assertIn("core.curve25519.ed_sign", shared)
        self.assertIn("core.curve25519.x25519", shared)
        self.assertIn("core.bits.ct_eq", shared)
        for target in F.LEVELS:
            with self.subTest(target=target):
                self.assertEqual(self.selected(target), shared | extra.get(target, set()))
                self.assertEqual(F.curve_extra(target), len(extra.get(target, ())))

    def test_every_target_audits_the_hash_stream(self):
        # A hash's update, finalization and digest store take secret words
        # (HMAC keys, Ed25519's seed and nonce prefix) on every target.
        for width, source in (("256", "library-shared-hkdf"), ("512", "crypto-hkdf-512")):
            (names,) = [n for s, n in F.HASH.items() if s.parent.name == source]
            stream = {f"core.sha2.{f}_{width}" for f in ("new", "update", "finalize", "store")}
            for target in F.LEVELS:
                for level in F.LEVELS[target]:
                    with self.subTest(target=target, level=level, width=width):
                        self.assertLessEqual(stream, set(F.select(names, target, level)))
        self.assertEqual(F.SECRET_SCALARS["core.sha2.store_512"], (3,))
        self.assertEqual(F.SECRET_SCALARS["core.sha2.store_256"], (3,))

    def test_a_state_named_by_reference_keeps_its_name(self):
        F.NAMED["context_256"] = "struct ([8]u32,[64]u8,bool,usize,u64)"
        state = F.parse_type("struct context_256")
        self.assertEqual(state.name, "context_256")
        self.assertEqual(F.kept_public(state, 4), ((96, 97), (100, 104), (104, 112)))

    def test_a_hash_state_keeps_its_counts_public(self):
        word = 4
        state = F.parse_type("struct ([8]u64, [128]u8, bool, usize, u64, u64) nominal 3 context_512")
        cell, size = F.contents(state, word)
        self.assertEqual(size, 64 + 128 + 1 + 3 + 4 + 8 + 8)
        self.assertIs(cell(0, 0, 8), F.M.SEC)          # a chaining word
        self.assertIs(cell(64, 64, 1), F.M.SEC)        # a buffered byte
        for offset, width in ((192, 1), (196, 4), (200, 8), (208, 8)):
            self.assertIs(cell(offset, offset, width), F.M.PUB)


class PublicFields(unittest.TestCase):
    class Probe:
        def __init__(self):
            self.found = []

        def find(self, ins, what):
            self.found.append(what)

    def test_a_secret_stored_in_a_public_field_is_a_finding(self):
        state = F.parse_type("struct ([8]u64, [128]u8, bool, usize, u64, u64) nominal 3 context_512")
        region = F.M.Region("arg1", F.contents(state, 4)[0], extent=216,
                            kept=F.kept_public(state, 4))
        self.assertEqual(region.kept, ((192, 193), (196, 200), (200, 208), (208, 216)))
        probe = self.Probe()
        F.M.Machine.keep(probe, None, region, 64, 192, F.M.SEC)     # the buffered bytes
        F.M.Machine.keep(probe, None, region, 196, 200, F.M.PUB)    # a public count
        self.assertEqual(probe.found, [])
        F.M.Machine.keep(probe, None, region, 196, 200, F.M.SEC)
        F.M.Machine.keep(probe, None, region, 64, 200, F.M.SEC)     # a range reaching one
        self.assertEqual(probe.found, ["secret store to a public field"] * 2)


class WebAssembly(unittest.TestCase):
    def check(self, body, args):
        import machine_wasm as W
        target = W.Target("wasm32")

        class Module:
            globals = ["i32", "i32"]
        target.module = Module()
        locations = target.locations([None] * len(args), 4)
        regs, stack = target.entry([None] * len(args), locations, args, 4)
        blocks, entry = M.blocks_of(W.translate(body, []))
        machine = M.Machine("test", blocks, entry, W.ABI, {}, regs, stack, {}, frozenset())
        return [f.what for f in machine.run()]

    def test_branch_and_select_on_a_secret(self):
        branch = "func (i32) -> (i32)\nlocal.get 0\ni32.const 1\ni32.eq\nif\ni32.const 7\nreturn\nend\ni32.const 0\nend"
        self.assertIn("secret branch", self.check(branch, [M.SEC]))
        self.assertEqual(self.check(branch, [M.PUB]), [])
        select = "func (i32) -> (i32)\ni32.const 1\ni32.const 2\nlocal.get 0\nselect\nend"
        self.assertIn("secret select condition", self.check(select, [M.SEC]))

    def test_a_check_its_ranges_decide_is_no_branch(self):
        # u8(x & 255): the conversion's check compares a proved range.
        body = ("func (i32) -> (i32)\nlocal.get 0\ni32.const 255\ni32.and\nlocal.tee 0\n"
                "i32.const 255\ni32.gt_u\nif\nunreachable\nend\nlocal.get 0\nend")
        self.assertEqual(self.check(body, [M.SEC]), [])


class WipeStores(unittest.TestCase):
    def test_zero_stores_follow_constants(self):
        from controls import zero_stores
        body = "local.get 1\ni32.const 0\ni32.const 255\ni32.and\nlocal.set 8\nlocal.get 7\nlocal.get 8\ni32.store8 offset=0"
        self.assertEqual(zero_stores(body), 1)
        self.assertEqual(zero_stores(body.replace("i32.const 0\n", "i32.const 1\n")), 0)
        # A branch between forgets what the local held.
        self.assertEqual(zero_stores(body.replace("local.get 7", "br 0\nlocal.get 7")), 0)


class FoldStatus(unittest.TestCase):
    """Open's one status is the bit mem.equal_constant_time returns for the
    whole tag: called, or inlined as its fold's one zero test."""
    head = "7 ROUTINE open result bool signature 1 params 0 slots 9 blocks 1 values 6\n"
    inline = ("  inline 1 callee 4 core.mem.equal_constant_time\n"
              "  block 0 BLOCK length 1\n  block 1 BLOCK length 3 inline 1\n"
              "  block 2 BLOCK length 1\n")

    def test_the_comparison_called(self):
        from aead_flow import equality_status
        body = self.head + "    1 CALL bool callee 3 equal_constant_time signature 2 <- 9 9\n"
        self.assertIsNone(equality_status(body))

    def test_the_comparison_inlined(self):
        from aead_flow import equality_status
        body = self.head + self.inline + (
            "    1 LOAD u32 slot 4\n    2 LOAD u32 slot 5\n    3 NUMBER u32 0\n"
            "    4 EQUAL_TO bool <- 2 3\n    5 LEAVE <- 4\n")
        self.assertEqual(equality_status(body), "4")

    def test_status_before_the_whole_fold_is_refused(self):
        from aead_flow import equality_status
        # A zero test of a partial difference outside the comparison: an
        # early exit in the wrapper itself, and no comparison at all.
        body = self.head + ("    1 LOAD u32 slot 4\n    2 NUMBER u32 0\n"
                            "    3 NOT_EQUAL_TO bool <- 1 2\n")
        with self.assertRaisesRegex(ValueError, "expected one comparison of the whole tag"):
            equality_status(body)
        # Inlined, with a second zero test inside: a status taken before
        # the fold is complete.
        body = self.head + self.inline + (
            "    1 LOAD u32 slot 4\n    2 NUMBER u32 0\n    3 EQUAL_TO bool <- 1 2\n"
            "    4 NOT_EQUAL_TO bool <- 1 2\n    5 LEAVE <- 3\n")
        with self.assertRaisesRegex(ValueError, "found 2"):
            equality_status(body)
        # Two comparisons: a status from part of the tag, then the rest.
        body = self.head + ("    1 CALL bool callee 3 equal_constant_time signature 2 <- 9 9\n"
                            "    2 CALL bool callee 3 equal_constant_time signature 2 <- 9 9\n")
        with self.assertRaisesRegex(ValueError, "found 2"):
            equality_status(body)

    def test_seal_may_not_compare(self):
        from aead_flow import check_wrapper
        # Seal discloses nothing: a call of the comparison there is a new
        # call to review, not a public status.
        dump = ("item " + self.head.replace("open", "seal") +
                "  block 0 BLOCK length 2\n"
                "    1 CALL bool callee 3 equal_constant_time signature 2 <- 9 9\n"
                "    2 LEAVE <- 1\n")
        with self.assertRaisesRegex(ValueError, "seal: review new call"):
            check_wrapper(dump, "chacha", "seal")


if __name__ == "__main__":
    unittest.main()
