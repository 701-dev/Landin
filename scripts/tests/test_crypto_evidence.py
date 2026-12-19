"""scripts/crypto/evidence.py: a check that cannot run fails, never skips."""
import io
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.crypto import evidence  # noqa: E402


def fake_z3(directory, version="4.16.0", answer=None):
    """An executable named z3 that prints VERSION and answers each query
    with ANSWER, or with what a correct solver would say when ANSWER is
    None: `sat` for the preconditions, then whatever the caller expects."""
    path = Path(directory, "z3")
    path.write_text("#!/bin/sh\n"
                    f'if [ "$1" = --version ]; then echo "Z3 version {version} - 64 bit"; exit 0; fi\n'
                    f"echo {answer or 'sat'}\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def quietly(function, *args):
    with redirect_stdout(io.StringIO()):
        return function(*args)


class Solver(unittest.TestCase):
    def test_a_missing_solver_fails_the_proof(self):
        args = SimpleNamespace(z3="landin-no-such-z3", refine=Path(sys.executable))
        with self.assertRaisesRegex(evidence.Unavailable, "no Z3 solver"):
            evidence.solver(args)
        [(name, passed, text, _)] = quietly(evidence.run, ["field-proof"], args)
        self.assertEqual((name, passed), ("field-proof", False))
        self.assertIn("no Z3 solver", text)

    def test_another_version_is_a_stale_input(self):
        with tempfile.TemporaryDirectory() as work:
            args = SimpleNamespace(z3=fake_z3(work, version="4.15.1"))
            with self.assertRaisesRegex(evidence.Unavailable, "not the pinned 4.16.0"):
                evidence.solver(args)

    def test_unknown_fails_the_obligation(self):
        with tempfile.TemporaryDirectory() as work:
            args = SimpleNamespace(z3=fake_z3(work))
            # The preconditions answer sat, every claim unknown.
            path = Path(args.z3)
            path.write_text(path.read_text().replace(
                "echo sat\n", 'case "$(cat)" in *"(assert (not"*) echo unknown;; *) echo sat;; esac\n'))
            with self.assertRaisesRegex(ValueError, "gave unknown, expected unsat"):
                quietly(evidence.limb_proof, args)

    def test_every_field_group_runs_with_its_failing_bound(self):
        groups = evidence.field.models()
        self.assertEqual(len(groups), 10)
        claims = {(name, o.name): o.expected for name, model in groups for o in model.obligations}
        self.assertEqual(claims[("limbs", "mutated product bound")], "sat")


class CompiledControls(unittest.TestCase):
    def result(self, skipped=(), failures=(), ran=3):
        return SimpleNamespace(skipped=list(skipped), failures=list(failures), errors=[],
                               unexpectedSuccesses=[], testsRun=ran)

    def test_a_skipped_control_fails(self):
        test = SimpleNamespace(id=lambda: "scripts.tests.test_crypto.X.test_compiled")
        with self.assertRaisesRegex(ValueError, "skipped .*test_compiled: set LANDIN_REFINE"):
            evidence.judge_tests(self.result(skipped=[(test, "set LANDIN_REFINE")]))

    def test_no_control_at_all_fails(self):
        with self.assertRaisesRegex(ValueError, "no compiled control ran"):
            evidence.judge_tests(self.result(ran=0))

    def test_all_run(self):
        self.assertEqual(evidence.judge_tests(self.result()), "3 tests, none skipped")


class Driver(unittest.TestCase):
    def test_a_missing_compiler_fails_every_check(self):
        with tempfile.TemporaryDirectory() as work:
            out = io.StringIO()
            with redirect_stdout(out):
                status = evidence.main(["--refine", str(Path(work, "refine")),
                                        "--summary", str(Path(work, "summary.md")),
                                        "hash-flow", "wycheproof"])
            self.assertEqual(status, 1)
            self.assertIn("FAIL hash-flow: Unavailable: no compiler at", out.getvalue())
            summary = Path(work, "summary.md").read_text()
            self.assertIn("| `wycheproof` | **fail** |", summary)

    def test_groups_name_each_check_once(self):
        self.assertEqual(evidence.expand(["batch", "hash-flow", "schedule"]),
                         [*evidence.BATCH, *evidence.SCHEDULE])
        self.assertEqual(set(evidence.BATCH) | set(evidence.SCHEDULE), set(evidence.CHECKS))

    def test_the_default_compiler_is_the_shell_build(self):
        saved = {k: os.environ.pop(k, None) for k in ("LANDIN_REFINE", "LANDIN_BUILD_TAG")}
        self.addCleanup(lambda: [os.environ.__setitem__(k, v) for k, v in saved.items() if v])
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            evidence.main(["hash-flow"])
        os.environ["LANDIN_BUILD_TAG"] = "landin-test-tag"
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(evidence.main(["hash-flow"]), 1)
        self.assertIn("compiler/ada/build/landin-test-tag/debug/bin/refine", out.getvalue())

    def test_vector_files_are_the_pinned_ones(self):
        import hashlib
        pins = {**evidence.aead.FILES, **evidence.curve.DIGESTS}
        held = {path.name for path in evidence.VECTORS.glob("*.json")}
        self.assertEqual(held, set(pins))
        for name, digest in pins.items():
            self.assertEqual(hashlib.sha256((evidence.VECTORS / name).read_bytes()).hexdigest(),
                             digest, name)


if __name__ == "__main__":
    unittest.main()
