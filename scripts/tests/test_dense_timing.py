"""dense_timing.py's parsing, its summary and its report."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dense_timing  # noqa: E402


class Parsing(unittest.TestCase):
    def test_the_line_both_programs_print(self):
        self.assertEqual(dense_timing.parse("checksum -2020 nanoseconds 412254580\n"),
                         (-2020, 412254580))

    def test_anything_else_is_refused(self):
        with self.assertRaisesRegex(dense_timing.Failure, "unexpected output"):
            dense_timing.parse("checksum -2020\n")

    def test_the_programs_are_in_the_tree(self):
        for name in ("timing.ldn", "timing.c", "README.md"):
            self.assertTrue((dense_timing.DENSE / name).is_file(), name)


class Building(unittest.TestCase):
    def test_builds_at_the_level_and_options_asked(self):
        commands = []

        def compile_(command, **_):
            commands.append(command)
            return subprocess.CompletedProcess(command, 0, "", "")
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.object(dense_timing.subprocess, "run", compile_):
            built = dense_timing.build("refine", "cc", Path("/l"), Path("/h"), Path(out),
                                       "x86-64-v3", ["library_kernels=false"])
        landin = built["commands"]["landin"]
        self.assertEqual(landin[landin.index("--library") + 1], str(dense_timing.ROOT))
        self.assertIn("--level=x86-64-v3", landin)
        self.assertIn("--option=library_kernels=false", landin)
        self.assertEqual(len(commands), 2)


class Report(unittest.TestCase):
    def test_the_median_rate_and_multiple(self):
        landin = dense_timing.summary([400_000_000, 500_000_000, 450_000_000])
        blas = dense_timing.summary([50_000_000, 50_000_000, 60_000_000])
        self.assertEqual(landin["median_seconds"], 0.45)
        self.assertAlmostEqual(blas["gflops"], 40.0)
        results = {"landin": landin, "openblas": blas, "multiple": 9.0}
        text = dense_timing.report(results)
        self.assertIn("median of 3 runs", text)
        self.assertIn("9.0 times OpenBLAS's time", text)


class CoreLoad(unittest.TestCase):
    def make_sysfs(self, root: Path, pairs: list[tuple[int, int]]) -> Path:
        for a, b in pairs:
            for cpu in (a, b):
                topo = root / f"cpu{cpu}/topology"
                topo.mkdir(parents=True, exist_ok=True)
                (topo / "thread_siblings_list").write_text(f"{a},{b}\n")
        return root

    def test_refuses_busy_core_and_busy_sibling_naming_load(self):
        with tempfile.TemporaryDirectory() as directory:
            sysfs = self.make_sysfs(Path(directory), [(0, 2), (1, 3)])
            with mock.patch.object(dense_timing, "sample_core_loads",
                                   return_value={0: 0.95, 1: 0.01, 2: 0.02, 3: 0.80}):
                with self.assertRaisesRegex(dense_timing.Failure, r"core 0 at 95\.0% load"):
                    dense_timing.check_core_idle(0, duration=0, sysfs=sysfs)
                with self.assertRaisesRegex(dense_timing.Failure, r"sibling 3 at 80\.0% load"):
                    dense_timing.check_core_idle(1, duration=0, sysfs=sysfs)

    def test_picks_idle_core_considering_siblings(self):
        with tempfile.TemporaryDirectory() as directory:
            sysfs = self.make_sysfs(Path(directory), [(0, 2), (1, 3)])
            #  Core 0 itself is idle, but its sibling 2 is busy; core 1 and sibling 3 are idle.
            with mock.patch.object(dense_timing, "sample_core_loads",
                                   return_value={0: 0.0, 1: 0.02, 2: 0.90, 3: 0.01}), \
                    mock.patch.object(dense_timing, "allowed_cores", return_value=None):
                self.assertEqual(dense_timing.choose_idle_core(duration=0, sysfs=sysfs), 1)

    def test_choose_idle_core_respects_process_affinity(self):
        with tempfile.TemporaryDirectory() as directory:
            sysfs = self.make_sysfs(Path(directory), [(0, 2), (1, 3)])
            #  Core 0 is quieter than core 1, but affinity allows only {1, 3}.
            with mock.patch.object(dense_timing, "sample_core_loads",
                                   return_value={0: 0.0, 1: 0.05, 2: 0.0, 3: 0.02}), \
                    mock.patch.object(dense_timing, "allowed_cores", return_value={1, 3}):
                self.assertEqual(dense_timing.choose_idle_core(duration=0, sysfs=sysfs), 1)

    def test_missing_proc_stat_notes_that_core_load_was_not_checked(self):
        import contextlib
        import io
        err = io.StringIO()
        with mock.patch.object(dense_timing, "sample_core_loads", return_value={}), \
                contextlib.redirect_stderr(err):
            dense_timing.check_core_idle(0, duration=0)
            chosen = dense_timing.choose_idle_core(duration=0)
        self.assertIsNone(chosen)
        self.assertIn("core load was not checked", err.getvalue())
        self.assertIn("no core was pinned", err.getvalue())

    def test_samples_before_and_between_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            checks = []
            with mock.patch.object(dense_timing, "openblas", return_value=(Path("/l"), Path("/h"))), \
                    mock.patch.object(dense_timing, "build", return_value={
                        "landin": Path("/a"), "openblas": Path("/b"), "commands": {}}), \
                    mock.patch.object(dense_timing, "check_core_idle",
                                      side_effect=lambda c, **kw: checks.append(c)), \
                    mock.patch.object(dense_timing, "run_once", return_value=(1, 100)), \
                    mock.patch("sys.stdout"):
                status = dense_timing.main([
                    "--refine", "/r", "--core", "5", "--runs", "3", "--output", directory])
            self.assertEqual(status, 0)
            self.assertEqual(checks, [5, 5, 5])

    def test_omitted_core_picks_idle_core_and_checks_between_runs(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            checks = []
            pinned = []
            with mock.patch.object(dense_timing, "openblas", return_value=(Path("/l"), Path("/h"))), \
                    mock.patch.object(dense_timing, "build", return_value={
                        "landin": Path("/a"), "openblas": Path("/b"), "commands": {}}), \
                    mock.patch.object(dense_timing, "choose_idle_core", return_value=11), \
                    mock.patch.object(dense_timing, "check_core_idle",
                                      side_effect=lambda c, **kw: checks.append(c)), \
                    mock.patch.object(dense_timing, "run_once",
                                      side_effect=lambda img, core: (pinned.append(core), (1, 100))[1]), \
                    mock.patch("sys.stdout"):
                status = dense_timing.main([
                    "--refine", "/r", "--runs", "3", "--output", directory])
            self.assertEqual(status, 0)
            self.assertEqual(checks, [11, 11])
            self.assertEqual(pinned, [11] * 6)
            results = json.loads((Path(directory) / "results.json").read_text())
            self.assertEqual(results["host"]["core"], 11)


if __name__ == "__main__":
    unittest.main()
