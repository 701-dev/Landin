#!/usr/bin/env python3
"""firmware_limits.py: which fixtures a change calls to be judged, and the
judgement of recorded limits from each place's image verdicts.  The images
themselves are the lanes' own build, which their corpus runs hold; these
cases need no embedded tools."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import threading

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


class ImageBuilds(unittest.TestCase):

    def test_large_xtensa_profiles_run_alone_without_reordering_verdicts(self):
        large = "runtime/r450-review-backend-large-routine"
        work = [(large, "xtensa-esp32"), (large, "reference"),
                (large, "xtensa-esp32s3"), ("runtime/plain", "xtensa-esp32")]
        caller = threading.current_thread()
        built = []

        def build(image):
            built.append((image, threading.current_thread() is caller))
            return image

        self.assertEqual(firmware_limits.build_images(build, work, 12), work)
        self.assertEqual(built[-2:], [(work[0], True), (work[2], True)])
        self.assertCountEqual(built[:2], [(work[1], False), (work[3], False)])

    def test_signal_reports_the_scope_without_assuming_oom(self):
        figures = {"memory_max": 24 << 30, "oom_kills": 1}
        with mock.patch("run_logged.scope_figures", return_value=figures):
            text = firmware_limits.failure(RuntimeError("assemble exited -9"))
            self.assertIn("SIGKILL", text)
            self.assertIn("memory cap %d" % (24 << 30), text)
            self.assertIn("OOM", text)
            figures.clear()
            self.assertNotIn("OOM", firmware_limits.failure(RuntimeError("assemble exited -9")))
            self.assertEqual(firmware_limits.failure(RuntimeError("bad input")), "bad input")

    def test_confirmation_keeps_the_corpus_library(self):
        judge = object.__new__(firmware_limits.Judge)
        judge.tools, judge.refine, judge.library = "tools", "refine", "library"
        judge.corpus = mock.Mock()
        judge.corpus.execute.side_effect = RuntimeError("image limits no profile met")
        with tempfile.TemporaryDirectory() as output:
            judge.output = Path(output)
            self.assertFalse(judge.confirm("runtime/plain", "reference"))
            self.assertEqual(judge.corpus.execute.call_args.kwargs["library"], "library")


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

    def test_library_change_follows_transitive_import_closure_and_narrows(self):
        #  A library change selects every executing fixture whose import
        #  closure reaches the changed module (limit or no limit), and does
        #  not select unrelated limited rows.
        with tempfile.TemporaryDirectory(prefix="landin-closure-") as name:
            root = Path(name)
            (root / "core/text").mkdir(parents=True)
            (root / "core/text/text.ldn").write_text("public a: i32 = 1\n")
            (root / "strings/unicode").mkdir(parents=True)
            (root / "strings/unicode/unicode.ldn").write_text("import core/text\n")
            (root / "numeric/distribution").mkdir(parents=True)
            (root / "numeric/distribution/dist.ldn").write_text("public d: i32 = 1\n")
            (root / "compiler/tests/fixtures/runtime/plain").mkdir(parents=True)
            (root / "compiler/tests/fixtures/runtime/plain/main.ldn").write_text(
                "import strings/unicode\n")
            (root / "compiler/tests/fixtures/runtime/reference-limit").mkdir(parents=True)
            (root / "compiler/tests/fixtures/runtime/reference-limit/main.ldn").write_text(
                "import numeric/distribution\n")
            (root / "compiler/tests/fixtures/runtime/refused").mkdir(parents=True)
            (root / "compiler/tests/fixtures/runtime/refused/main.ldn").write_text(
                "import core/text\n")
            #  Changing core/text reaches runtime/plain through strings/unicode
            #  (even though plain has no limit), skips refused, and skips
            #  unrelated limited rows.
            chosen = firmware_limits.fixtures_of(
                ROWS, ROWS, ["core/text/text.ldn"], root=root)
            self.assertEqual(list(chosen), ["runtime/plain"])
            self.assertIn("core/text", chosen["runtime/plain"])
            #  Changing numeric/distribution reaches only reference-limit, not
            #  lane-limit or xtensa-limit.
            chosen = firmware_limits.fixtures_of(
                ROWS, ROWS, ["numeric/distribution/dist.ldn"], root=root)
            self.assertEqual(list(chosen), ["runtime/reference-limit"])
            #  A library README moves no firmware image.
            self.assertEqual(firmware_limits.fixtures_of(
                ROWS, ROWS, ["core/text/README.md"], root=root), {})
            #  A deleted library module still selects fixtures that import it.
            (root / "core/text/text.ldn").unlink()
            (root / "core/text").rmdir()
            chosen = firmware_limits.fixtures_of(
                ROWS, ROWS, ["core/text/text.ldn"], root=root)
            self.assertEqual(list(chosen), ["runtime/plain"])

    def test_default_tools_root_falls_back_to_cache_location(self):
        with tempfile.TemporaryDirectory(prefix="landin-tools-root-") as name:
            root = Path(name)
            default = root / "default"
            fallback = root / "fallback"
            self.assertEqual(firmware_limits.default_tools_root(default, fallback), default)
            fallback.mkdir()
            (fallback / "installation.json").write_text("{}\n")
            self.assertEqual(firmware_limits.default_tools_root(default, fallback), fallback)
            default.mkdir()
            (default / "installation.json").write_text("{}\n")
            self.assertEqual(firmware_limits.default_tools_root(default, fallback), default)

    def test_unregistered_new_fixture_is_detected(self):
        with tempfile.TemporaryDirectory(prefix="landin-unreg-") as name:
            root = Path(name)
            (root / "compiler/tests/fixtures/runtime/new-one").mkdir(parents=True)
            (root / "compiler/tests/fixtures/runtime/new-one/fixture.meta").write_text("class: runtime\n")
            missing = firmware_limits.unregistered_fixtures(
                ROWS, ["compiler/tests/fixtures/runtime/new-one/main.ldn"], root=root)
            self.assertEqual(missing, ["runtime/new-one"])


class Judgement(unittest.TestCase):

    def test_optimized_flash_limit_even_on_a_larger_map(self):
        name = "runtime/reference-limit"
        rows = {name: dict(ROWS[name], optimized_flash_limit=32768)}
        results = [verdict(name, "reference", "over"),
                   verdict(name, "reference", "over", "size"),
                   verdict(name, "mps2-an500", "fits", "speed", "FLASH 32769/4194304"),
                   verdict(name, "esp32c3", "fits", "size", "FLASH 32768/32768")]
        findings, _, _, _ = firmware_limits.judge(rows, results)
        self.assertEqual(len(findings), 2)
        self.assertTrue(all("32768 bytes" in f for f in findings))

    def test_a_lane_may_hold_the_optimized_ceiling_at_speed_alone(self):
        name = "runtime/lane-limit"
        row = dict(ROWS[name], optimized_flash_limit=32768)
        row["lanes"] = {lane: dict(own, optimized_flash="speed") if lane == "esp32c3" else own
                        for lane, own in row["lanes"].items()}
        results = [verdict(name, "esp32c3", "over"),
                   verdict(name, "esp32c3", "over", "size"),
                   verdict(name, "esp32c3", "fits", "speed", "FLASH 32000/32768")]
        findings, _, _, _ = firmware_limits.judge({name: row}, results)
        self.assertEqual(findings, [])
        #  The control: without it the size image is a finding.
        findings, _, _, _ = firmware_limits.judge(
            {name: dict(ROWS[name], optimized_flash_limit=32768)}, results)
        self.assertEqual(len(findings), 1)
        self.assertIn("size/off on esp32c3", findings[0])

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

    def test_stale_reference_limit_warns_about_dependent_lanes(self):
        #  When reference fits but an RV32 lane relied on the reference
        #  profile_limit and still overflows, warn to move the limit there
        #  before dropping profile_limit.
        findings, _, candidates, _ = firmware_limits.judge(ROWS, [
            verdict("runtime/reference-limit", "reference", "fits", what="FLASH 30000/32768"),
            verdict("runtime/reference-limit", "sifive-e", "over", what="FLASH over by 500")])
        self.assertEqual(findings, [])
        self.assertEqual(len(candidates), 1)
        self.assertIn("sifive-e", candidates[0][3])
        self.assertIn("move the limit there before removing", candidates[0][3])


class ProgramsLanes(unittest.TestCase):
    """Batch 24's first push failed cortex-m-programs: the freestanding
    lane's `library-shared-dense` at none/off was 6464 bytes past the
    reference's flash, which no corpus row limits, and this judged only
    the corpus.  Its replay is the change's evidence; these hold the rule."""

    def test_a_library_or_compiler_change_reaches_the_programs_lanes(self):
        for path in ("numeric/dense/dense.ldn", "compiler/ada/src/backend/x.adb",
                     "compiler/tests/fixtures/runtime/library-shared-dense/main.ldn",
                     "devices/consumers/images/main.ldn", "environments/cortex-m/freestanding.py"):
            self.assertEqual(firmware_limits.programs_due(["README.md", path]), path)
        #  The control: a document or another fixture moves none of them.
        self.assertIsNone(firmware_limits.programs_due(
            ["README.md", "compiler/tests/fixtures/runtime/word-count/main.ldn"]))
        self.assertEqual(firmware_limits.boards_due(["environments/boards/build.py"]),
                         "environments/boards/build.py")
        self.assertIsNone(firmware_limits.boards_due(["docs/process.md"]))

    def test_every_image_that_did_not_build_is_a_finding(self):
        findings = firmware_limits.judge_programs([
            ("freestanding", "library-shared-dense", "none", "off", "over",
             "region `FLASH' overflowed by 6464 bytes"),
            ("freestanding", "library-shared-dense", "size", "off", "fits", ""),
            ("driver", "app", "none", "off", "error", "compile failed")])
        self.assertEqual(len(findings), 2)
        self.assertIn("library-shared-dense none/off on cortex-m-programs' freestanding lane:"
                      " does not fit the reference's map", findings[0])
        self.assertIn("6464", findings[0])
        self.assertIn("does not build", findings[1])

    def test_an_overflow_is_read_from_the_build_logs(self):
        with tempfile.TemporaryDirectory(prefix="landin-overflow-") as name:
            (Path(name) / "compile.log").write_text(
                "ld: core.elf section `.text' will not fit in region `FLASH'\n"
                "ld: region `FLASH' overflowed by 6464 bytes\n")
            self.assertIn("overflowed by 6464", firmware_limits.overflow_said(name))
            (Path(name) / "compile.log").write_text("error[L0001]: something else\n")
            self.assertEqual(firmware_limits.overflow_said(name), "")

    def test_the_lanes_named_are_lanes_the_programs_part_runs(self):
        sys.path.insert(0, str(ROOT / "environments/cortex-m"))
        source = (ROOT / "environments/cortex-m/run.py").read_text()
        programs = source[source.index("PARTS = {'programs':"):].split(")", 1)[0]
        for lane in firmware_limits.PROGRAM_LANES:
            self.assertIn("'%s'" % lane, programs)


class AnEarlierRun(unittest.TestCase):
    """A host without the locked tools takes a run on the same tree, the
    container's once fetched under box-runs/."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="landin-earlier-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.git = dict(cwd=self.repo, env=environment(), check=True,
                        stdout=subprocess.DEVNULL)
        (self.repo / "a").write_text("a\n")
        subprocess.run(["git", "init", "-q"], **self.git)
        subprocess.run(["git", "add", "-A"], **self.git)
        subprocess.run(["git", "commit", "-qm", "base"], **self.git)
        self.base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                                   stdout=subprocess.PIPE, check=True).stdout.strip()
        (self.repo / "a").write_text("b\n")
        subprocess.run(["git", "commit", "-qam", "change"], **self.git)
        sys.path.insert(0, str(ROOT / "scripts"))
        import local_selection
        self.tree = local_selection.working_tree(self.repo)

    def fetched(self, tree=None, status=1, base=None, command=("--base=X",)):
        run = self.repo / "box-runs" / "run-1"
        run.mkdir(parents=True, exist_ok=True)
        (run / "result.json").write_text(json.dumps({
            "tree": tree or self.tree, "exit_status": status,
            "command": ["python3", "scripts/firmware_limits.py", *command]}))
        (run / "command.log").write_text(
            "firmware limits: the change since X (merge base %s): 1 fixtures\n"
            "firmware limits: 1 finding(s); the gate's firmware lanes fail each:\n"
            "  runtime/library-shared-dense none/off: does not fit\n" % (base or self.base)[:12])

    def earlier(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = firmware_limits.earlier_run(self.base, False, cwd=self.repo)
        return status, out.getvalue()

    def test_a_fetched_run_on_the_same_tree_answers(self):
        self.fetched()
        status, said = self.earlier()
        self.assertEqual(status, 1)
        self.assertIn("taken from the run in", said)
        self.assertIn("library-shared-dense", said)

    def test_another_tree_a_later_base_or_an_unjudged_run_does_not(self):
        self.fetched(tree="4b825dc642cb6eb9a060e54bf8d69288fbee4904")
        self.assertEqual(self.earlier()[0], None)
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                              stdout=subprocess.PIPE, check=True).stdout.strip()
        self.fetched(base=head)
        self.assertEqual(self.earlier()[0], None)
        self.fetched(status=2)
        self.assertEqual(self.earlier()[0], None)
        #  A run of --all covers any change.
        self.fetched(base=head, command=("--base=X", "--all"))
        self.assertEqual(self.earlier()[0], 1)


class Command(unittest.TestCase):

    def test_a_change_reaching_no_image_says_so_and_exits_zero(self):
        with tempfile.TemporaryDirectory(prefix="landin-limits-") as name:
            repo = Path(name)
            for one in ("scripts/firmware_limits.py", "scripts/lane_refine.py",
                        "scripts/refine_revision.py", "scripts/build_identity.py",
                        "scripts/library_roots.py",
                        "compiler/ada/src/modules/landin-library_roots.ads",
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

    def test_base_and_case_can_be_combined(self):
        #  --case with --base is accepted (not refused as mutually exclusive);
        #  with missing tools it reaches the tools check (exit 2) rather than
        #  an argparse error ("not allowed with argument").
        with tempfile.TemporaryDirectory(prefix="landin-base-case-") as name:
            said = subprocess.run(
                [sys.executable, str(ROOT / "scripts/firmware_limits.py"),
                 "--base=HEAD", "--case", "runtime/word-count",
                 "--tools", name, "--refine", "/bin/true"],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=120)
        self.assertEqual(said.returncode, 2, said.stdout)
        self.assertIn("could not judge", said.stdout)
        self.assertNotIn("not allowed with argument", said.stdout)

    def test_the_inventory_is_where_the_script_reads_it(self):
        rows = json.loads((ROOT / firmware_limits.INVENTORY).read_text())["fixtures"]
        self.assertTrue(any(firmware_limits.limited(row) for row in rows.values()))


if __name__ == "__main__":
    unittest.main()
