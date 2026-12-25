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


def iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from iter_tests(item)
        else:
            yield item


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
        self.assertEqual(len(groups), 20)
        claims = {(name, o.name): o.expected for name, model in groups for o in model.obligations}
        self.assertEqual(claims[("limbs", "mutated product bound")], "sat")
        self.assertEqual(claims[("carry26", "add: limb 2 below its radix")], "sat")


class Arithmetic(unittest.TestCase):
    def test_batch_checks_proofs_and_compiled_oracle(self):
        for name in ("arithmetic-proof", "arithmetic-oracle"):
            self.assertIn(name, evidence.BATCH)
        groups = evidence.arithmetic_proof.models()
        self.assertEqual(len(dict(groups)), 22)
        self.assertEqual({o.name for _, m in groups for o in m.obligations
                          if o.expected == "sat"},
                         {"14-bit digits", "lost first carry within loose bound",
                          "dropped third pass", "changed order byte"})

    def test_source_pins_reject_changed_constants_and_loop_bounds(self):
        arithmetic = evidence.arithmetic
        paths = ("chacha/chacha.ldn", "curve25519/scalar.ldn")
        with tempfile.TemporaryDirectory() as work:
            core = Path(work)
            for path in paths:
                (core / path).parent.mkdir()
                (core / path).write_text((arithmetic.CORE / path).read_text())
            arithmetic.sources(core)
            for path, old, new in ((paths[0], "*% 5", "*% 4"),
                                   (paths[0], "..<3 do", "..<2 do"),
                                   (paths[0], "poly_bits: u32 = 26", "poly_bits: u32 = 25"),
                                   (paths[0], "s.factors[8]", "s.factors[7]"),
                                   (paths[1], "237,", "236,"),
                                   (paths[1], "..<512", "..<511")):
                with self.subTest(path=path, old=old):
                    original = (core / path).read_text()
                    (core / path).write_text(original.replace(old, new))
                    with self.assertRaisesRegex(ValueError, "source changed"):
                        arithmetic.sources(core)
                    (core / path).write_text(original)


class Coverage(unittest.TestCase):
    def test_the_matrix_is_the_expected_one(self):
        evidence.coverage(evidence.TARGETS, evidence.PROFILES)
        self.assertEqual(len(evidence.EXPECTED_TARGETS), 11)
        self.assertEqual(len(evidence.EXPECTED_PROFILES), 4)
        self.assertEqual(len(evidence.curve_flow.SIGNATURES),
                         evidence.CURVE_ROUTINES + evidence.CURVE_NARROW
                         + evidence.CURVE_RV32)

    def test_a_dropped_target_or_profile_fails(self):
        with self.assertRaisesRegex(ValueError, r"missing \['xtensa'\]"):
            evidence.coverage(evidence.EXPECTED_TARGETS[:-1])
        with self.assertRaisesRegex(ValueError, r"missing \['speed/auto'\]"):
            evidence.coverage(evidence.EXPECTED_TARGETS, evidence.EXPECTED_PROFILES[:3])

    def test_a_duplicated_target_or_profile_fails(self):
        with self.assertRaisesRegex(ValueError, "duplicate targets"):
            evidence.coverage(evidence.EXPECTED_TARGETS + ("rv32",))
        with self.assertRaisesRegex(ValueError, "duplicate profiles"):
            evidence.coverage(evidence.EXPECTED_TARGETS,
                              evidence.EXPECTED_PROFILES + ("none/off",))

    def test_every_combination_is_counted(self):
        keys = [(t, p) for t in evidence.EXPECTED_TARGETS for p in evidence.EXPECTED_PROFILES]
        counts = dict.fromkeys(keys, 22)
        self.assertEqual(evidence.complete(counts, keys, 22, "AEAD"), 968)
        del counts[keys[-1]]
        with self.assertRaisesRegex(ValueError, "AEAD: audited"):
            evidence.complete(counts, keys, 22, "AEAD")
        counts[keys[-1]] = 21
        with self.assertRaisesRegex(ValueError, "expected 22 per combination"):
            evidence.complete(counts, keys, 22, "AEAD")

    def test_aead_counts_follow_the_target(self):
        counts = {("linux-rv64", "size/off"): 28, ("linux-arm64", "size/off"): 32, ("rv32", "size/off"): 28,
                  ("wasm32", "speed/auto"): 28}
        evidence.complete_aead(counts, counts, 28, "AEAD")
        for key in counts:
            wrong = {**counts, key: 28 if counts[key] == 32 else 32}
            with self.assertRaisesRegex(ValueError, "per combination"):
                evidence.complete_aead(wrong, counts, 28, "AEAD")

    def test_each_check_refuses_a_shrunken_matrix(self):
        args = SimpleNamespace(refine=Path("/nonexistent/refine"), jobs=1, work=None)
        saved = evidence.TARGETS, evidence.PROFILES
        self.addCleanup(lambda: setattr(evidence, "TARGETS", saved[0])
                        or setattr(evidence, "PROFILES", saved[1]))
        evidence.TARGETS, evidence.PROFILES = saved[0][:1], saved[1][:1]
        for check in (evidence.hash_flow_check, evidence.aead_flow_check,
                      evidence.curve_flow_check):
            with self.assertRaisesRegex(ValueError, "differ from the expected"):
                check(args)


class CompiledControls(unittest.TestCase):
    def result(self, skipped=(), failures=(), ran=3, passed=evidence.REQUIRED_CONTROLS,
               expected=()):
        return SimpleNamespace(skipped=list(skipped), failures=list(failures), errors=[],
                               expectedFailures=list(expected), unexpectedSuccesses=[],
                               testsRun=ran, passed=list(passed))

    def test_a_control_lost_from_discovery_fails(self):
        with self.assertRaisesRegex(ValueError, "did not pass .*test_compiled_hash_leaks"):
            evidence.judge_tests(self.result(passed=evidence.REQUIRED_CONTROLS[:2]))

    def test_an_expected_failure_fails(self):
        test = SimpleNamespace(id=lambda: "scripts.tests.test_crypto.X.test_compiled")
        with self.assertRaisesRegex(ValueError, "expected failure .*test_compiled"):
            evidence.judge_tests(self.result(expected=[(test, "trace")]))

    def test_the_required_controls_exist(self):
        import unittest as ut
        names = {t.id() for t in iter_tests(ut.defaultTestLoader.loadTestsFromNames(
            evidence.COMPILED))}
        self.assertTrue(set(evidence.REQUIRED_CONTROLS) <= names)

    def test_a_skipped_control_fails(self):
        test = SimpleNamespace(id=lambda: "scripts.tests.test_crypto.X.test_compiled")
        with self.assertRaisesRegex(ValueError, "skipped .*test_compiled: set LANDIN_REFINE"):
            evidence.judge_tests(self.result(skipped=[(test, "set LANDIN_REFINE")]))

    def test_no_control_at_all_fails(self):
        with self.assertRaisesRegex(ValueError, "no compiled control ran"):
            evidence.judge_tests(self.result(ran=0))

    def test_all_run(self):
        self.assertIn("3 tests, none skipped", evidence.judge_tests(self.result()))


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
        pins = {**evidence.aead.FILES, **evidence.curve.DIGESTS, **evidence.vectors.FILES,
                **evidence.hkdf.FILES}
        held = {path.name for path in evidence.VECTORS.glob("*.json")}
        self.assertEqual(held, set(pins))
        for name, digest in pins.items():
            self.assertEqual(hashlib.sha256((evidence.VECTORS / name).read_bytes()).hexdigest(),
                             digest, name)


if __name__ == "__main__":
    unittest.main()
