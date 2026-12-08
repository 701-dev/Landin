"""level_refusal.py's reading of what an entry runs before its level check."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import level_refusal  # noqa: E402

ENTRY = """\t.text
\t.globl _landin_start
_landin_start:
\tpushq %rbp
\tcall start_main
\tud2
start_main:
\tpushq %rbp
\tcall lay
\tcall check_level
\tcall main
\tvmovdqu %xmm0, (%rdi)
\tret
lay:
\tmovq %rax, %rbx
\tret
check_level:
\tcall missing
.L4_1:
\tcall write_all
\tret
missing:
\tmovl $0, %eax
\tret
write_all:
\tmovq %rdi, %rax
\tret
main:
\tvaddpd %ymm0, %ymm1, %ymm2
\tshlx %rax, %rbx, %rcx
\tret
"""


class BeforeTheCheck(unittest.TestCase):
    def test_what_runs_after_the_check_and_main_are_not_read(self):
        found, reached = level_refusal.before_check(ENTRY, "_landin_start", "check_level")
        self.assertTrue(reached)
        self.assertEqual(found, [])

    def test_a_vex_move_in_a_routine_called_on_the_way_is_found(self):
        text = ENTRY.replace("lay:\n\tmovq %rax, %rbx", "lay:\n\tvmovdqu (%rsi), %xmm0")
        found, _ = level_refusal.before_check(text, "_landin_start", "check_level")
        self.assertEqual(found, ["lay: vmovdqu (%rsi), %xmm0"])

    def test_one_in_what_the_check_reaches_is_found(self):
        text = ENTRY.replace("write_all:\n\tmovq %rdi, %rax", "write_all:\n\tvmovups %xmm6, 16(%rsp)")
        found, _ = level_refusal.before_check(text, "_landin_start", "check_level")
        self.assertEqual(found, ["write_all: vmovups %xmm6, 16(%rsp)"])

    def test_one_in_the_entry_before_its_call_is_found(self):
        text = ENTRY.replace("start_main:\n\tpushq %rbp", "start_main:\n\tpopcnt %rax, %rbx")
        found, _ = level_refusal.before_check(text, "_landin_start", "check_level")
        self.assertEqual(found, ["start_main: popcnt %rax, %rbx"])

    def test_an_entry_that_reaches_no_check_says_so(self):
        _, reached = level_refusal.before_check(ENTRY, "_landin_start", "absent_check")
        self.assertFalse(reached)

    def test_freebsd_starts_at_main_itself(self):
        text = ("main:\n\tpushq %rbp\n\tpushq %rdi\n\tcall _landin_host_check_level\n"
                "\tvaddpd %ymm0, %ymm1, %ymm2\n\tret\n"
                "_landin_host_check_level:\n\tmovl $1, %eax\n\tret\n")
        found, reached = level_refusal.before_check(text, "main", "_landin_host_check_level")
        self.assertTrue(reached)
        self.assertEqual(found, [])


class Instructions(unittest.TestCase):
    def test_the_baseline_is_not_above_itself(self):
        for one in ("movdqu (%rsi), %xmm0", "movq %rax, %rbx", "cpuid", "xgetbv", "shlq %cl, %rax"):
            self.assertFalse(level_refusal.above_baseline(one), one)

    def test_each_later_extension_is(self):
        for one in ("vmovdqu (%rsi), %xmm0", "vzeroupper", "shlx %rax, %rbx, %rcx",
                    "popcnt %rax, %rbx", "pshufb %xmm1, %xmm0", "lzcnt %rax, %rbx"):
            self.assertTrue(level_refusal.above_baseline(one), one)


if __name__ == "__main__":
    unittest.main()
