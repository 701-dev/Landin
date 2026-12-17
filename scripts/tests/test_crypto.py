"""Offline regression controls for the compiler and reference harnesses."""
from pathlib import Path
import sys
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
    def test_hash_sinks(self):
        from scripts.crypto.hash_flow import audit

        prefix = ("1 ROUTINE mix values 4\n"
                  "    1 LOAD_INDIRECT u32 address slot 1 <- 9\n"
                  "    2 STORE slot 2 <- 1\n"
                  "    3 LOAD u32 slot 2\n    4 ")
        audit(prefix + "STORE_INDIRECT address slot 1 <- 9 3")
        for op in ("STORE_INDIRECT address slot 1 <- 3 9",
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
