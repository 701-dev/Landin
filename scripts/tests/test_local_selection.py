#!/usr/bin/env python3
"""`dev-test.sh --base`: the local checks a diff calls for are the lane
table's, for the lanes the gate's own rule says the diff reaches."""
import copy
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import gate_history  # noqa: E402
import local_selection  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts/tests"))
from temporary_git import environment  # noqa: E402

TABLE = json.loads((ROOT / ".github/gate-lanes.json").read_text(encoding="utf-8"))
HANG = 300


def rule_with(lane, glob):
    """The lane's local rule whose `when` names GLOB, read from the table."""
    for rule in TABLE["lanes"][lane]["local"]:
        if glob in rule["when"]:
            return rule
    raise AssertionError("lane %s has no local rule for %s" % (lane, glob))


def git(cwd, *arguments):
    subprocess.run(["git", *arguments], cwd=cwd, env=environment(), check=True,
                   stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=HANG)


class ADiff(unittest.TestCase):
    """One change of each kind of lane, through dev-test.sh in a repository
    holding the table, the script and the files they read."""

    #  One path for each kind of lane: a fixture the test program runs by
    #  name, a compiler area that stands as suites, a script with its own
    #  test module, a document that check.py reads, the grammar the editor
    #  lane runs a command for, and a Mac's environment, no local work.
    PATHS = {
        "compiler/tests/fixtures/runtime/add-exits-with-its-sum/main.ldn": "fixture",
        "compiler/ada/src/backend/landin-backend-x86_64.adb": "suites",
        "scripts/gate_watch.py": "script test",
        "tour.md": "document",
        "highlight/tree-sitter/grammar.js": "command",
        "environments/macos-arm64/README.md": "none",
    }

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="landin-selection-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        for name in (".github/gate-lanes.json", "scripts/local_selection.py",
                     "scripts/dev-test.sh", "compiler/ada/tests/src/landin_tests.adb"):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, self.repo / name)
        for module in (ROOT / "scripts/tests").glob("test_*.py"):
            (self.repo / "scripts/tests").mkdir(parents=True, exist_ok=True)
            (self.repo / "scripts/tests" / module.name).write_text("")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")

    def run_base(self, *paths):
        for path in paths:
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("changed\n")
        said = subprocess.run(["sh", str(self.repo / "scripts/dev-test.sh"), "--base=HEAD"],
                              cwd=self.repo, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=HANG)
        self.assertEqual(said.returncode, 0, said.stdout)
        return said.stdout

    def commands(self, said):
        lines = said.split("Local checks for it", 1)[1].splitlines()[1:]
        return [line.strip() for line in lines if line.startswith("  ")]

    def test_each_kind_of_lane_prints_the_tables_selectors(self):
        said = self.run_base(*self.PATHS)
        commands = self.commands(said)
        test = next(line for line in commands if line.startswith("./scripts/dev-test.sh"))
        fixture = rule_with("compiler", "compiler/tests/fixtures/runtime/*/**")["test"][0]
        self.assertIn(fixture.replace("{1}", "add-exits-with-its-sum"), test)
        for selector in rule_with("compiler", "compiler/ada/src/backend/**")["test"]:
            self.assertIn(selector if " " not in selector else "'%s'" % selector, test)
        for selector in rule_with("compiler", "tour.md")["test"]:
            self.assertIn(selector, test)
        self.assertIn("python3 scripts/script_tests.py test_gate_watch", commands)
        self.assertIn(" ".join(rule_with("documents", "**")["commands"][0]), commands)
        self.assertIn(" ".join(rule_with("editor-grammar", "highlight/**")["commands"][0]),
                      commands)
        self.assertIn("darwin-host", said.split("with no local work", 1)[1])
        self.assertNotIn("./scripts/dev-build.sh", commands)

    def test_the_lanes_named_are_those_the_gates_rule_reaches(self):
        said = self.run_base(*self.PATHS)
        changed = sorted(self.PATHS)
        reached = {lane for lane, row in TABLE["lanes"].items()
                   if gate_history.reaches(changed, gate_history.expand(
                       row["inputs"], TABLE["sets"]))}
        listed = said.split("Local checks for it", 1)[0]
        checked, alone = listed.split("  with no local work, the gate's alone:\n")
        named = {line[2:].split(", by ")[0] for line in checked.splitlines()
                 if line.startswith("  ") and ", by " in line}
        for line in alone.splitlines():
            if line.startswith("    "):
                lanes, _, why = line[4:].partition(": ")
                for lane in lanes.split(", "):
                    self.assertEqual(TABLE["lanes"][lane]["local"], {"none": why})
                    named.add(lane)
        expected = {lane for lane in reached if not (
            TABLE["lanes"][lane].get("always") and lane not in named)}
        self.assertEqual(named, expected)
        self.assertIn("documents", named)

    def test_a_deleted_fixture_is_not_selected_by_name(self):
        #  A batch's --base named a fixture a member deleted, and
        #  the invocation it printed stopped at once on the unknown name.
        gone = self.repo / "compiler/tests/fixtures/negative/gone-fixture"
        gone.mkdir(parents=True)
        (gone / "main.ldn").write_text("gone\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "fixture")
        shutil.rmtree(gone)
        said = self.run_base("compiler/tests/fixtures/runtime/add-exits-with-its-sum/main.ldn")
        test = next(line for line in self.commands(said)
                    if line.startswith("./scripts/dev-test.sh"))
        self.assertNotIn("--fixture=negative/gone-fixture", test)
        self.assertIn("--fixture=runtime/add-exits-with-its-sum", test)
        self.assertIn("--suite=fixtures", test)
        self.assertIn("negative/gone-fixture is deleted by the change", said)

    def test_a_change_no_local_selector_names_says_so(self):
        #  With the real table every change calls for check.py, which the
        #  documents lane names for any path; without it, a FreeBSD
        #  environment reaches only lanes with no local work.
        table = json.loads((self.repo / ".github/gate-lanes.json").read_text())
        table["lanes"]["documents"]["local"] = {"none": "test"}
        (self.repo / ".github/gate-lanes.json").write_text(json.dumps(table))
        git(self.repo, "commit", "-qam", "table")
        said = self.run_base("environments/freebsd/README.md")
        self.assertIn("It reaches no local selector", said)
        self.assertIn("freebsd-host", said)
        self.assertNotIn("dev-test.sh --", said.replace("dev-test.sh --target", ""))

    def test_run_runs_the_printed_commands(self):
        table = json.loads((self.repo / ".github/gate-lanes.json").read_text())
        for row in table["lanes"].values():
            row["local"] = {"none": "test"}
        marker = self.repo / "ran"
        table["lanes"]["documents"]["local"] = [
            {"when": ["**"], "commands": [["touch", str(marker)]]}]
        (self.repo / ".github/gate-lanes.json").write_text(json.dumps(table))
        git(self.repo, "commit", "-qam", "table")
        (self.repo / "README.md").write_text("changed\n")
        said = subprocess.run(["sh", "scripts/dev-test.sh", "--base=HEAD", "--run"],
                              cwd=self.repo, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=HANG)
        self.assertEqual(said.returncode, 0, said.stdout)
        self.assertIn("running: touch", said.stdout)
        self.assertTrue(marker.exists())


def suite_source(name, suite, withs=(), cases=("one case",), holds=()):
    """A test suite's source: package NAME, `with`ing WITHS, registering
    CASES in SUITE and holding the strings HOLDS."""
    lines = ["with %s;" % unit for unit in withs]
    lines.append("package body %s is" % name)
    lines += ['   X : constant String := "%s";' % text for text in holds]
    lines += ['   Landin.Testing.Register (Into, "%s", "%s", Run\'Access);' % (suite, case)
              for case in cases]
    lines.append("end %s;" % name)
    return "\n".join(lines) + "\n"


TESTS = "compiler/ada/tests/src/"
SOURCE = "compiler/ada/src/"


class WhatTestsRead(unittest.TestCase):
    """The suites a change's tests read: each of the three suites `--base`
    missed before a batch's push failed on it, and the controls that keep
    the rule from naming every suite."""

    def reads(self, sources, changed, removed=None):
        return local_selection.reads(changed, sources, removed or {})

    def test_a_suite_that_withs_the_changed_unit(self):
        #  Batch 22: a member changed Report_Bytes in the backend's dispatch;
        #  the stack report suite `with`s it and held the old figure.
        sources = {
            SOURCE + "backend/landin-backend-dispatch.adb": "package body Landin.Backend.Dispatch is end;\n",
            TESTS + "landin-tests-stack_report_suite.adb": suite_source(
                "Landin.Tests.Stack_Report_Suite", "stack report",
                withs=["Landin.Backend.Dispatch"]),
            TESTS + "landin-tests-parser_suite.adb": suite_source(
                "Landin.Tests.Parser_Suite", "parser"),
        }
        found = self.reads(sources, [SOURCE + "backend/landin-backend-dispatch.adb"])
        self.assertEqual(set(found[SOURCE + "backend/landin-backend-dispatch.adb"]),
                         {"stack report"})

    def test_a_suite_reached_through_a_narrow_unit(self):
        #  A change gated alone: the library's roots changed; the dap suite `with`s the
        #  adapter's sessions, which `with` the roots.
        roots = SOURCE + "modules/landin-library_roots.ads"
        sources = {
            roots: "package Landin.Library_Roots is end;\n",
            SOURCE + "dap/landin-adapter-sessions.adb":
                "with Landin.Library_Roots;\npackage body Landin.Adapter.Sessions is end;\n",
            TESTS + "landin-tests-dap_suite.adb": suite_source(
                "Landin.Tests.Dap_Suite", "dap", withs=["Landin.Adapter.Sessions"]),
        }
        found = self.reads(sources, [roots])
        self.assertIn("dap", found[roots])
        self.assertIn("landin.adapter.sessions", found[roots]["dap"])

    def test_a_hub_between_is_not_crossed(self):
        #  The control: a unit more than NARROW suites `with`, such as the
        #  driver, carries the change to none of them.
        roots = SOURCE + "modules/landin-library_roots.ads"
        sources = {
            roots: "package Landin.Library_Roots is end;\n",
            SOURCE + "driver/landin-driver.adb":
                "with Landin.Library_Roots;\npackage body Landin.Driver is end;\n"}
        for number in range(local_selection.NARROW + 1):
            sources[TESTS + "landin-tests-s%d_suite.adb" % number] = suite_source(
                "Landin.Tests.S%d_Suite" % number, "suite %d" % number,
                withs=["Landin.Driver"])
        self.assertEqual(self.reads(sources, [roots]), {})
        del sources[TESTS + "landin-tests-s0_suite.adb"]
        self.assertEqual(len(self.reads(sources, [roots])[roots]), local_selection.NARROW)

    def test_a_suite_holding_a_renamed_case(self):
        #  Batch 23: a member renamed a fixture execution case; the harness
        #  suite's host-scope check still named the old one.
        old = "the library's assembly kernels can be switched off"
        changed = TESTS + "landin-tests-fixture_execution_suite.adb"
        sources = {
            changed: suite_source("Landin.Tests.Fixture_Execution_Suite",
                                  "fixture execution",
                                  cases=["the library's kernels can be switched off"]),
            TESTS + "landin-tests-harness_suite.adb": suite_source(
                "Landin.Tests.Harness_Suite", "harness", holds=[old]),
        }
        diff = ("--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n"
                '-   Landin.Testing.Register (Into, "fixture execution", "%s", Run\'Access);\n'
                '+   Landin.Testing.Register (Into, "fixture execution", "%s", Run\'Access);\n'
                % (changed, changed, old, "the library's kernels can be switched off"))
        removed = local_selection.removed_literals(diff)
        self.assertEqual(removed, {changed: [old]})
        found = self.reads(sources, [changed], removed)
        self.assertEqual(set(found[changed]), {"harness"})
        self.assertIn("holds", found[changed]["harness"])

    def test_a_string_still_held_or_common_is_not_counted(self):
        #  The controls: a string the changed source still holds was not
        #  renamed, and one more than NARROW suites hold is common text.
        text = "public main: () -> (code: i32) ="
        changed = TESTS + "landin-tests-newcomer_suite.adb"
        sources = {changed: suite_source("Landin.Tests.Newcomer_Suite", "driver",
                                         holds=[text])}
        sources[TESTS + "landin-tests-a_suite.adb"] = suite_source(
            "Landin.Tests.A_Suite", "a", holds=[text])
        self.assertEqual(self.reads(sources, [changed], {changed: [text]}), {})
        sources[changed] = suite_source("Landin.Tests.Newcomer_Suite", "driver")
        self.assertEqual(set(self.reads(sources, [changed], {changed: [text]})[changed]),
                         {"a"})
        for number in range(local_selection.NARROW):
            sources[TESTS + "landin-tests-b%d_suite.adb" % number] = suite_source(
                "Landin.Tests.B%d_Suite" % number, "b%d" % number, holds=[text])
        self.assertEqual(self.reads(sources, [changed], {changed: [text]}), {})

    def test_a_short_or_commented_string_is_not_removed(self):
        diff = ('--- a/x.adb\n+++ b/x.adb\n@@ -1,2 +1 @@\n-   Y := "short";\n'
                '-   --  "a comment says this string"\n')
        self.assertEqual(local_selection.removed_literals(diff), {})

    def test_a_script_selects_the_test_modules_that_read_it(self):
        #  A changed script's own module alone missed another that reads
        #  it; the control: a module that names a longer script does not.
        with tempfile.TemporaryDirectory(prefix="landin-script-readers-") as name:
            root = Path(name)
            (root / "scripts/tests").mkdir(parents=True)
            (root / "scripts/tests/test_measure_count.py").write_text("import measure_count\n")
            (root / "scripts/tests/test_gate_inputs.py").write_text(
                'READERS = ["scripts/measure_count.py"]\n')
            (root / "scripts/tests/test_other.py").write_text("import measure_count_more\n")
            found = local_selection.script_readers(["scripts/measure_count.py", "README.md"],
                                                   root)
        self.assertEqual(set(found), {"scripts/measure_count.py"})
        self.assertEqual(set(found["scripts/measure_count.py"]), {"test_gate_inputs"})
        chosen = local_selection.select(
            TABLE, ["scripts/measure_count.py"], local_selection.suites(), None, found)
        self.assertIn("test_gate_inputs", chosen.script_tests)
        self.assertIn("test_measure_count", chosen.script_tests)

    def test_select_adds_the_suites_to_the_lane_that_runs_the_test_program(self):
        changed = SOURCE + "backend/landin-backend-dispatch.adb"
        read = {changed: {"stack report": "landin.tests.stack_report_suite withs"
                          " landin.backend.dispatch"}}
        chosen = local_selection.select(TABLE, [changed], local_selection.suites(), read)
        self.assertIn("--suite=stack report", chosen.test)
        lane = dict((lane, called) for lane, _, called in chosen.lanes)
        self.assertIn("--suite=stack report", lane["compiler"])
        self.assertTrue(any("stack report" in note and "withs" in note
                            for note in chosen.notes))
        plain = local_selection.select(TABLE, [changed], local_selection.suites())
        self.assertNotIn("--suite=stack report", plain.test)

    def test_dev_test_base_names_the_reading_suite(self):
        #  End to end: a repository whose test source `with`s a changed
        #  unit, through dev-test.sh --base.
        with tempfile.TemporaryDirectory(prefix="landin-reads-") as name:
            repo = Path(name)
            for one in (".github/gate-lanes.json", "scripts/local_selection.py",
                        "scripts/dev-test.sh", "compiler/ada/tests/src/landin_tests.adb"):
                (repo / one).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / one, repo / one)
            unit = repo / SOURCE / "backend/landin-backend-dispatch.adb"
            unit.parent.mkdir(parents=True)
            unit.write_text("package body Landin.Backend.Dispatch is end;\n")
            (repo / TESTS / "landin-tests-stack_report_suite.adb").write_text(suite_source(
                "Landin.Tests.Stack_Report_Suite", "stack report",
                withs=["Landin.Backend.Dispatch"]))
            git(repo, "init", "-q")
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "base")
            unit.write_text("package body Landin.Backend.Dispatch is X; end;\n")
            said = subprocess.run(["sh", "scripts/dev-test.sh", "--base=HEAD"], cwd=repo,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, timeout=HANG)
            self.assertEqual(said.returncode, 0, said.stdout)
            self.assertIn("'--suite=stack report'", said.stdout)
            self.assertIn("since landin.tests.stack_report_suite withs", said.stdout)


class Coverage(unittest.TestCase):
    """`--uncovered`: the lanes a change reaches and which passed runs of a
    tree with the same inputs cover them."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="landin-coverage-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        (self.repo / "compiler/ada/src/backend").mkdir(parents=True)
        (self.repo / "docs").mkdir()
        self.unit = self.repo / "compiler/ada/src/backend/landin-backend-x86_64.adb"
        self.unit.write_text("one\n")
        (self.repo / "docs/a.md").write_text("one\n")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        self.tree = local_selection.working_tree(self.repo)
        self.selectors = rule_with("compiler", "compiler/ada/src/backend/**")["test"]

    def chosen(self):
        return local_selection.select(
            TABLE, ["compiler/ada/src/backend/landin-backend-x86_64.adb"],
            local_selection.suites())

    def state(self, lane, *records):
        records = [dict(record, where="run %d" % number)
                   for number, record in enumerate(records)]
        found = dict((one, state) for one, state, _, _ in local_selection.coverage(
            TABLE, self.chosen(), records, self.tree, self.repo))
        return found[lane]

    def ran(self, *words, status=0, tree=None, **more):
        return dict({"tree": tree or self.tree, "exit_status": status,
                     "command": list(words)}, **more)

    def test_a_run_of_every_selector_covers_the_lane(self):
        self.assertEqual(self.state("compiler"), "uncovered")
        self.assertEqual(self.state("compiler", self.ran("./scripts/dev-test.sh",
                                                         *self.selectors)), "covered")
        #  Two runs that together ran every selector cover it too.
        half = len(self.selectors) // 2
        self.assertEqual(self.state("compiler",
                                    self.ran("./scripts/dev-test.sh", *self.selectors[:half]),
                                    self.ran("./scripts/dev-test.sh", *self.selectors[half:])),
                         "covered")

    def test_the_complete_suite_covers_and_a_narrower_run_covers_partly(self):
        self.assertEqual(self.state("compiler", self.ran("./scripts/dev-test.sh")), "covered")
        self.assertEqual(self.state("compiler", self.ran("./scripts/dev-test.sh",
                                                         self.selectors[0])), "partly")
        #  A run for another target is not the native suite.
        self.assertEqual(self.state("compiler", self.ran(
            "./scripts/dev-test.sh", "--target=linux-rv64")), "uncovered")

    def test_only_x86_64_runs_imply_compiler_coverage(self):
        command = "./scripts/dev-test.sh"
        self.assertEqual(self.state("compiler", self.ran(command)), "covered")
        for machine in ("x86_64", "AMD64", "x86-64"):
            self.assertEqual(self.state("compiler", self.ran(command, machine=machine)),
                             "covered", machine)
        for machine in ("aarch64", "arm64", "unknown", ""):
            self.assertEqual(self.state("compiler", self.ran(command, machine=machine)),
                             "uncovered", machine)
        self.assertEqual(self.state("scaling", self.ran("./scripts/scaling.sh",
                                                       machine="aarch64")), "uncovered")

    def test_declarations_count_across_architectures(self):
        for lane, machine in (("compiler", "aarch64"), ("arm64-compiler", "x86_64")):
            self.assertEqual(self.state(lane, self.ran(
                "remote", machine=machine, lanes=[lane])), "covered")

    def test_a_build_wrapper_cannot_infer_coverage_from_the_forwarded_command(self):
        wrapper = ["python3", "scripts/build_host.py", "full", "--wait", "0",
                   "--result", "remote.json", "--", "./scripts/dev-test.sh"]
        self.assertEqual(self.state("compiler", self.ran(*wrapper, machine="x86_64")),
                         "uncovered")

    def test_a_failed_run_covers_nothing(self):
        self.assertEqual(self.state("compiler", self.ran(
            "./scripts/dev-test.sh", *self.selectors, status=1)), "uncovered")

    def test_a_tree_with_other_inputs_covers_nothing(self):
        (self.repo / "docs/a.md").write_text("two\n")
        other = local_selection.working_tree(self.repo)
        #  A document the compiler lane does not read leaves its run
        #  standing; a change to the backend does not.
        self.assertEqual(self.state("compiler", self.ran(
            "./scripts/dev-test.sh", *self.selectors, tree=other)), "covered")
        self.unit.write_text("two\n")
        moved = local_selection.working_tree(self.repo)
        self.assertEqual(self.state("compiler", self.ran(
            "./scripts/dev-test.sh", *self.selectors, tree=moved)), "uncovered")

    def test_a_lane_with_no_local_work_by_its_own_run_or_a_declaration(self):
        corpus = ["python3", "environments/cortex-m/backend_corpus.py", "--output", "o"]
        self.assertEqual(self.state("cortex-m-corpus", self.ran(*corpus)), "covered")
        self.assertEqual(self.state("cortex-m-corpus", self.ran(
            *corpus, "--case", "runtime/x")), "partly")
        self.assertEqual(self.state("cortex-m-rv32", self.ran(*corpus)), "uncovered")
        self.assertEqual(self.state("cortex-m-rv32", self.ran(
            "python3", "environments/cortex-m/run.py", "--part=rv32")), "covered")
        for lane in ("cortex-m-corpus", "cortex-m-programs"):
            self.assertEqual(self.state(lane, self.ran(
                "python3", "scripts/firmware_limits.py", "--base=origin/main")), "partly")
        self.assertEqual(self.state("darwin-host", self.ran("ssh", "mac", "x")), "uncovered")
        self.assertEqual(self.state("darwin-host", self.ran(
            "ssh", "mac", "x", lanes=["darwin-host"])), "covered")

    def test_a_run_that_does_not_count_is_named_with_why(self):
        #  Batch 24's integrator ran lanes on the container that
        #  --uncovered still listed, with nothing saying why or how a run
        #  counts.
        (self.repo / "compiler/ada/src/backend/landin-backend-x86_64.adb").write_text("x\n")
        moved = local_selection.working_tree(self.repo)
        records = [dict(self.ran("./scripts/dev-test.sh", *self.selectors, tree=moved),
                        where="old"),
                   dict(self.ran("./scripts/dev-test.sh", *self.selectors, status=1),
                        where="failed")]
        covered = local_selection.coverage(TABLE, self.chosen(), records, self.tree,
                                           self.repo)
        compiler = next(one for one in covered if one[0] == "compiler")
        self.assertEqual(compiler[1], "uncovered")
        self.assertTrue(any("old tested tree" in one for one in compiler[3]))
        self.assertTrue(any("failed exited 1" in one for one in compiler[3]))
        said = local_selection.coverage_report(covered, "HEAD", "0" * 40, [], self.tree)
        self.assertIn("not counted: old tested tree", said)
        self.assertIn("--lane LANE", said)
        self.assertIn("build_host.py", said)
        self.assertIn("box-runs/", said)
        self.assertNotIn("commit first", said)

    def test_every_lane_covering_names_is_the_tables(self):
        self.assertLessEqual(set(local_selection.COVERING), set(TABLE["lanes"]))
        for lane in local_selection.COVERING:
            self.assertIsInstance(TABLE["lanes"][lane]["local"], dict, lane)

    def test_dev_test_records_its_run_and_the_check_reads_it(self):
        #  End to end, with a test program that only exits: dev-test.sh
        #  records the run, --uncovered counts it, and a help records none.
        for name in (".github/gate-lanes.json", "scripts/local_selection.py",
                     "scripts/dev-test.sh", "compiler/ada/tests/src/landin_tests.adb"):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, self.repo / name)
        (self.repo / "scripts/test.sh").write_text("#!/bin/sh\nexit 0\n")
        (self.repo / "scripts/test.sh").chmod(0o755)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "scripts")
        self.unit.write_text("changed\n")

        def dev_test(*arguments):
            return subprocess.run(["sh", "scripts/dev-test.sh", *arguments], cwd=self.repo,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, timeout=HANG)

        said = dev_test("--base=HEAD", "--uncovered")
        self.assertEqual(said.returncode, 1, said.stdout)
        self.assertIn("compiler: no local or remote run covers it", said.stdout)
        self.assertIn("darwin-host: no local or remote run covers it", said.stdout)
        self.assertEqual(dev_test("--help").returncode, 0)
        runs = self.repo / ".git" / local_selection.RUNS
        self.assertFalse(runs.exists())
        self.assertEqual(dev_test(*self.selectors).returncode, 0)
        self.assertEqual(len(list(runs.glob("*.json"))), 1)
        said = dev_test("--base=HEAD", "--uncovered")
        record, = local_selection.run_records(self.repo)
        self.assertEqual(record["machine"], platform.machine())
        self.assertEqual(record["system"], platform.system())
        if platform.machine().lower() in ("x86_64", "amd64", "x86-64"):
            self.assertIn("compiler: covered by", said.stdout)
        else:
            self.assertIn("compiler: no local or remote run covers it", said.stdout)
        #  The control: a test program run stands for no Mac lane.
        self.assertIn("darwin-host: no local or remote run covers it", said.stdout)
        #  The run of the unchanged unit no longer stands once it changes.
        self.unit.write_text("changed again\n")
        said = dev_test("--base=HEAD", "--uncovered")
        self.assertIn("compiler: no local or remote run covers it", said.stdout)

    def test_an_old_record_is_dropped(self):
        old = local_selection.record_run(self.tree, 0, ["x"], self.repo, now=1.0)
        os.utime(old, (1.0, 1.0))
        local_selection.record_run(self.tree, 0, ["y"], self.repo)
        self.assertFalse(old.exists())
        self.assertEqual([record["command"] for record in
                          local_selection.run_records(self.repo)], [["y"]])


class TheControl(unittest.TestCase):
    """Every lane names its local selectors or why it has none."""

    def test_the_table_passes(self):
        self.assertEqual(local_selection.check_table(TABLE, local_selection.suites()), [])

    def problems(self, change):
        table = copy.deepcopy(TABLE)
        change(table["lanes"])
        return local_selection.check_table(table, local_selection.suites())

    def test_a_lane_with_no_entry_is_named(self):
        said = self.problems(lambda lanes: lanes["compiler"].pop("local"))
        self.assertEqual(len(said), 1)
        self.assertIn("lane compiler has no `local` entry", said[0])

    def test_a_none_needs_a_reason(self):
        said = self.problems(lambda lanes: lanes["board"].update(local={"none": " "}))
        self.assertIn("board", said[0])

    def test_a_rule_names_a_selector(self):
        said = self.problems(lambda lanes: lanes["bindings"]["local"].append(
            {"when": ["bindings/**"]}))
        self.assertIn("names no selector", said[0])

    def test_a_suite_the_test_program_lacks_is_named(self):
        said = self.problems(lambda lanes: lanes["bindings"]["local"].append(
            {"when": ["bindings/**"], "test": ["--suite=no such suite"]}))
        self.assertIn("no suite 'no such suite'", said[0])

    def test_a_path_outside_the_lanes_inputs_is_named(self):
        said = self.problems(lambda lanes: lanes["bindings"]["local"].append(
            {"when": ["darwin/**"], "test": ["--suite=bindings"]}))
        self.assertIn("darwin/** is not among the lane's inputs", said[0])

    def test_check_py_runs_the_control(self):
        source = (ROOT / "check.py").read_text(encoding="utf-8")
        self.assertIn("local_selection", source)


class LocalSelectionFixes(unittest.TestCase):
    def test_negative_main_fixed_selects_fixes_case(self):
        table = json.loads(local_selection.TABLE.read_text(encoding="utf-8"))
        known = local_selection.suites()
        chosen = local_selection.select(
            table, ["compiler/tests/fixtures/negative/library-failure-removed/main.fixed"], known)
        self.assertIn("--case=fixes/every pinned fix compiles clean", chosen.test)
        self.assertIn("--fixture=negative/library-failure-removed", chosen.test)

    def test_spec_md_reaches_bindings_lane(self):
        table = json.loads(local_selection.TABLE.read_text(encoding="utf-8"))
        known = local_selection.suites()
        chosen = local_selection.select(table, ["spec.md"], known)
        lane_names = [lane for lane, _, _ in chosen.lanes]
        self.assertIn("bindings", lane_names)

    def test_library_change_selects_importing_runtime_fixtures(self):
        fixtures = local_selection.library_runtime_fixtures(["numeric/complex/complex.ldn"])
        self.assertTrue(any(f.startswith("--fixture=runtime/") for f in fixtures), fixtures)

    def test_working_tree_succeeds_when_box_runs_is_ignored(self):
        import temporary_git
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            env = temporary_git.environment()
            subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
            (repo / "a.txt").write_text("hi\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, env=env, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, env=env, check=True)
            (repo / ".git/info/exclude").write_text("box-runs/\n", encoding="utf-8")
            (repo / "box-runs").mkdir()
            (repo / "box-runs/r.json").write_text("{}\n", encoding="utf-8")
            tree = local_selection.working_tree(repo)
            self.assertIsNotNone(tree)

    def test_transitive_library_import_selects_runtime_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "core/base").mkdir(parents=True)
            (root / "core/base/base.ldn").write_text("-- base\n", encoding="utf-8")
            (root / "numeric/high").mkdir(parents=True)
            (root / "numeric/high/high.ldn").write_text("import core/base\n", encoding="utf-8")
            (root / "compiler/tests/fixtures/runtime/uses-high").mkdir(parents=True)
            (root / "compiler/tests/fixtures/runtime/uses-high/main.ldn").write_text(
                "import numeric/high\n", encoding="utf-8")
            fixtures = local_selection.library_runtime_fixtures(
                ["core/base/base.ldn"], root=root)
            self.assertEqual(fixtures, ["--fixture=runtime/uses-high"])

    def test_report_names_merge_base_date(self):
        table = json.loads(local_selection.TABLE.read_text(encoding="utf-8"))
        known = local_selection.suites()
        chosen = local_selection.select(table, ["README.md"], known)
        since = subprocess.run(["git", "rev-parse", "HEAD"], cwd=local_selection.ROOT,
                               check=True, capture_output=True, text=True).stdout.strip()
        text = local_selection.report(chosen, "origin/main", since, ["README.md"])
        self.assertRegex(text, r"merge base [0-9a-f]{12}, \d{4}-\d{2}-\d{2}")

    def test_uncovered_credits_fetched_container_run_in_box_runs(self):
        import temporary_git
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            env = temporary_git.environment()
            subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
            (repo / "a.txt").write_text("hi\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, env=env, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, env=env, check=True)
            tree = local_selection.working_tree(repo)
            run_dir = repo / "box-runs" / "r1"
            run_dir.mkdir(parents=True)
            (run_dir / "result.json").write_text(json.dumps({
                "tree": tree, "exit_status": 0, "command": ["python3", "check.py"]
            }), encoding="utf-8")
            records = local_selection.run_records(repo)
            self.assertTrue(any(r["tree"] == tree and r["exit_status"] == 0 for r in records),
                            records)


if __name__ == "__main__":
    unittest.main()
