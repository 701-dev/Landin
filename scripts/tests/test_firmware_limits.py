#!/usr/bin/env python3
"""firmware_limits.py: which fixtures a change calls to be judged, and the
judgement of recorded limits from each place's image verdicts.  The images
themselves are the lanes' own build, which their corpus runs hold; these
cases need no embedded tools."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import firmware_limits  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts/tests"))
from temporary_git import environment  # noqa: E402

ROWS = {
    "runtime/plain": {"mode": "execute"},
    "runtime/reference-limit": {"mode": "execute", "profile_limit": "selected-image",
                                "reason": "r"},
    "runtime/lane-limit": {"mode": "execute", "lanes": {
        "esp32c3": {"mode": "limit", "reason": "r"}}},
    "runtime/refused": {"mode": "refuse", "codes": ["L0001"], "reason": "r"},
    "runtime/xtensa-limit": {"mode": "execute", "targets": {
        "xtensa": {"profile_limit": "selected-image", "reason": "r"}}},
}


def verdict(name, place, state, optimize="none", what=""):
    return (name, place, "armv6-m", optimize, "off", state, what)


class WhichFixtures(unittest.TestCase):

    def test_a_fixtures_own_change_selects_it_alone(self):
        chosen = firmware_limits.fixtures_of(
            ROWS, ROWS, ["compiler/tests/fixtures/runtime/plain/main.ldn", "docs/x.md"])
        self.assertEqual(list(chosen), ["runtime/plain"])

    def test_a_counterpart_or_a_changed_row_selects_it(self):
        old = dict(ROWS, **{"runtime/plain": {"mode": "refuse", "codes": ["L1"]}})
        chosen = firmware_limits.fixtures_of(
            ROWS, old, ["compiler/tests/cortex-m/cases/refused/main.ldn"])
        self.assertIn("runtime/refused", chosen)
        self.assertEqual(chosen["runtime/plain"], "its corpus row changed")

    def test_a_compiler_change_selects_every_limited_row(self):
        #  Batch 23: a member made code smaller and left limits on other
        #  lanes stale; every row that records a limit is judged.
        chosen = firmware_limits.fixtures_of(
            ROWS, ROWS, ["compiler/ada/src/backend/landin-backend-x86_64.adb"])
        self.assertEqual(set(chosen), {"runtime/reference-limit", "runtime/lane-limit",
                                       "runtime/xtensa-limit"})
        #  The control: a document moves no image.
        self.assertEqual(firmware_limits.fixtures_of(ROWS, ROWS, ["README.md"]), {})

    def test_all_selects_every_executing_row(self):
        chosen = firmware_limits.fixtures_of(ROWS, ROWS, [], every=True)
        self.assertNotIn("runtime/refused", chosen)
        self.assertIn("runtime/plain", chosen)


class Judgement(unittest.TestCase):

    def test_a_limit_every_image_fits_is_a_stale_candidate(self):
        findings, notes, candidates, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/lane-limit", "esp32c3", "fits", what="FLASH 30000/32768"),
            verdict("runtime/lane-limit", "esp32c3", "fits", "size", "FLASH 20000/32768"),
            verdict("runtime/lane-limit", "sifive-e", "fits", what="FLASH 30000/32768")])
        self.assertEqual(findings, [])
        self.assertEqual([(name, place) for name, place, _, _ in candidates],
                         [("runtime/lane-limit", "esp32c3")])
        self.assertIn("FLASH 30000/32768", candidates[0][3])

    def test_a_limit_one_profile_meets_holds(self):
        findings, _, candidates, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/lane-limit", "esp32c3", "over", what="FLASH over by 3220"),
            verdict("runtime/lane-limit", "esp32c3", "fits", "size")])
        self.assertEqual((findings, candidates), ([], []))

    def test_an_image_past_the_map_with_no_limit_is_a_finding(self):
        #  Batch 23 push 3: complex-sqrt-f64's limit dropped on the M0
        #  lane's advice, while RV32 still did not fit at none/off.
        findings, _, _, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/lane-limit", "sifive-e", "over", what="FLASH over by 564"),
            verdict("runtime/plain", "reference", "fits")])
        self.assertEqual(len(findings), 1)
        self.assertIn("runtime/lane-limit none/off on sifive-e", findings[0])
        self.assertIn("records no limit there", findings[0])

    def test_a_lane_takes_the_reference_limit_but_judges_only_its_own_stale(self):
        #  The first replay of batch 23's tree called an image on a lane
        #  past its map with no limit, where the row's reference limit
        #  holds it there too, as the lane's harness does.
        findings, _, candidates, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/reference-limit", "sifive-e", "over", what="FLASH over by 9"),
            verdict("runtime/reference-limit", "esp32c3", "fits"),
            verdict("runtime/reference-limit", "reference", "over")])
        self.assertEqual((findings, candidates), ([], []))

    def test_the_reference_judges_profile_limit(self):
        findings, _, candidates, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/reference-limit", "reference", "fits"),
            verdict("runtime/plain", "reference", "over", what="RAM over by 8")])
        self.assertEqual([name for name, _, _, _ in candidates], ["runtime/reference-limit"])
        self.assertIn("runtime/plain", findings[0])

    def test_an_xtensa_stale_limit_is_a_note(self):
        findings, notes, candidates, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/xtensa-limit", "xtensa-esp32", "fits")])
        self.assertEqual((findings, candidates), ([], []))
        self.assertIn("does not judge it", notes[0])

    def test_an_error_is_unjudged_and_judges_no_limit(self):
        findings, _, candidates, unjudged = firmware_limits.judge(ROWS, [
            verdict("runtime/lane-limit", "esp32c3", "error", what="compile timed out"),
            verdict("runtime/lane-limit", "esp32c3", "fits", "size")])
        self.assertEqual((findings, candidates), ([], []))
        self.assertIn("could not judge", unjudged[0])

    def test_a_reference_limit_fitting_on_xtensa_says_nothing(self):
        _, notes, _, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/reference-limit", "xtensa-esp32", "fits")])
        self.assertEqual(notes, [])


class Command(unittest.TestCase):

    def test_a_change_reaching_no_image_says_so_and_exits_zero(self):
        with tempfile.TemporaryDirectory(prefix="landin-limits-") as name:
            repo = Path(name)
            for one in ("scripts/firmware_limits.py", "scripts/lane_refine.py",
                        "scripts/refine_revision.py", "scripts/build_identity.py",
                        firmware_limits.INVENTORY):
                (repo / one).parent.mkdir(parents=True, exist_ok=True)
                (repo / one).write_text((ROOT / one).read_text())
            run = dict(cwd=repo, env=environment(), check=True, stdout=subprocess.DEVNULL)
            subprocess.run(["git", "init", "-q"], **run)
            subprocess.run(["git", "add", "-A"], **run)
            subprocess.run(["git", "commit", "-qm", "base"], **run)
            (repo / "README.md").write_text("x\n")
            said = subprocess.run([sys.executable, "scripts/firmware_limits.py", "--base=HEAD"],
                                  cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, timeout=120)
            self.assertEqual(said.returncode, 0, said.stdout)
            self.assertIn("nothing to judge", said.stdout)

    def test_missing_tools_are_no_finding(self):
        #  Exit 2, not 1: a pre-push step reads 1 as findings printed.
        with tempfile.TemporaryDirectory(prefix="landin-no-tools-") as name:
            said = subprocess.run(
                [sys.executable, str(ROOT / "scripts/firmware_limits.py"),
                 "--case", "runtime/word-count", "--tools", name, "--refine", "/bin/true"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
        self.assertEqual(said.returncode, 2, said.stdout)
        self.assertIn("could not judge", said.stdout)
        self.assertIn(firmware_limits.TOOLS_VARIABLE, said.stdout)

    def test_the_inventory_is_where_the_script_reads_it(self):
        rows = json.loads((ROOT / firmware_limits.INVENTORY).read_text())["fixtures"]
        self.assertTrue(any(firmware_limits.limited(row) for row in rows.values()))


if __name__ == "__main__":
    unittest.main()
