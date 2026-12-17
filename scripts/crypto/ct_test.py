"""Small backend-input controls for loops and unsupported operations."""

import unittest

if __package__:
    from .ct import findings
else:
    from ct import findings


LOOP = """item 1 ROUTINE f result none signature 1 link f params 2 slots 3 blocks 3 values 8
  slot 1 key bool param 1
  slot 2 flag bool param 2
  slot 3 saved bool
  block 1 scope 1 BLOCK length 3
    1 LOAD bool slot 2
    2 STORE slot 3 <- 1
    3 JUMP target 2
  block 2 scope 1 BLOCK length 2
    4 LOAD bool slot 3
    5 BRANCH target 3 alternative 2 <- 4
  block 3 scope 1 BLOCK length 3
    6 LOAD bool slot 1
    7 STORE slot 3 <- 6
    8 JUMP target 2
"""


class FlowTests(unittest.TestCase):
    def test_back_edge(self):
        self.assertEqual(findings(LOOP, "f", ["key"]),
                         ["f:5: secret branch (BRANCH)"])

    def test_public_branch(self):
        public = LOOP.replace("7 STORE slot 3 <- 6", "7 STORE slot 3 <- 1")
        self.assertEqual(findings(public, "f", ["key"]), [])
        self.assertTrue(findings(public, "f", ["flag"]))

    def test_returned_secret_boolean(self):
        for op in ("EQUAL_TO", "NOT_EQUAL_TO", "LESS_THAN", "GREATER_THAN",
                   "LESS_OR_EQUAL", "GREATER_OR_EQUAL", "LOGICAL_NOT"):
            args = "1" if op == "LOGICAL_NOT" else "1 2"
            dump = f"""item 1 ROUTINE same result bool signature 1 link same params 2 slots 2 blocks 1 values 4
  slot 1 x bool param 1
  slot 2 y bool param 2
  block 1 scope 1 BLOCK length 4
    1 LOAD bool slot 1
    2 LOAD bool slot 2
    3 {op} bool <- {args}
    4 LEAVE <- 3
"""
            with self.subTest(op=op):
                self.assertEqual(findings(dump, "same", ["x"]),
                                 [f"same:3: secret comparison ({op})"])

    def test_refusals(self):
        for dump in (LOOP + LOOP, LOOP.replace("LOAD", "CALL"),
                     LOOP.split("    8 JUMP")[0], LOOP.replace("key", "other")):
            with self.assertRaises(ValueError):
                findings(dump, "f", ["key"])


if __name__ == "__main__":
    unittest.main()
