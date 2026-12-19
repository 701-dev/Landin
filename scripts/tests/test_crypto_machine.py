"""The emitted-code secret-flow check (scripts/crypto/machine_flow.py) on
hand-written code, without a compiler: each kind of leak it must refuse,
the forms it must accept, the reviewed records and the WebAssembly reader.
The compiled matrix and controls run as scripts/crypto/evidence.py checks."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "crypto"))
sys.path.insert(0, str(ROOT / "compiler" / "tests" / "crypto"))

import machine as M  # noqa: E402
import machine_flow as F  # noqa: E402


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
    head = "7 ROUTINE open result bool signature 1 params 0 slots 9 blocks 1 values 6\n"

    def test_one_zero_test_of_the_whole_fold(self):
        from aead_flow import fold_status
        body = self.head + ("    1 CALL u32 callee 3 chacha_diff signature 2 <- 9 9\n"
                            "    2 NUMBER u32 0\n    3 EQUAL_TO bool <- 1 2\n")
        self.assertEqual(fold_status("", body, "chacha_diff"), "3")

    def test_status_before_the_whole_fold_is_refused(self):
        from aead_flow import fold_status
        # A zero test of a partial difference, not the fold routine's result.
        body = self.head + ("    1 LOAD u32 slot 4\n    2 NUMBER u32 0\n"
                            "    3 NOT_EQUAL_TO bool <- 1 2\n")
        with self.assertRaisesRegex(ValueError, "expected one zero test"):
            fold_status("", body, "chacha_diff")
        # Two tests: the result and something else.
        body = self.head + ("    1 CALL u32 callee 3 chacha_diff signature 2 <- 9 9\n"
                            "    2 NUMBER u32 0\n    3 EQUAL_TO bool <- 1 2\n"
                            "    4 NOT_EQUAL_TO bool <- 1 2\n")
        with self.assertRaisesRegex(ValueError, "found 2"):
            fold_status("", body, "chacha_diff")


if __name__ == "__main__":
    unittest.main()
