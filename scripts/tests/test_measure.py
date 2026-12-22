"""scripts/measure.py: its image readers and the rule a candidate is held to.

docs/measurement.md is the contract: a size differing from the base's
baseline fails unless the candidate's own baselines record exactly the
measured figure; a new key is declared the same way; a moved linker is
named and fails nothing that still matches.
"""

import contextlib
import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import measure  # noqa: E402


def elf32(sections):
    """A little-endian ELF32 image holding SECTIONS: (name, kind, flags, data)."""
    names = b"\0" + b"".join(n.encode() + b"\0" for n, *_ in sections) + b".shstrtab\0"
    body = b"".join(data for *_, data in sections)
    shoff = 52 + len(body) + len(names)
    header = b"\x7fELF" + bytes([1, 1, 1]) + bytes(9)
    header += struct.pack("<HHIIIIIHHHHHH", 2, 40, 1, 0, 0, shoff, 0, 52, 0, 0,
                          40, len(sections) + 2, len(sections) + 1)
    table = [struct.pack("<IIIIIIIIII", *([0] * 10))]
    offset, name_at = 52, 1
    for name, kind, flags, data in sections:
        table.append(struct.pack("<IIIIIIIIII", name_at, kind, flags, 0, offset,
                                 len(data) or 16, 0, 0, 1, 0))
        offset += len(data)
        name_at += len(name) + 1
    table.append(struct.pack("<IIIIIIIIII", name_at, 3, 0, 0, offset,
                             len(names), 0, 0, 1, 0))
    return header + body + names + b"".join(table)


class Images(unittest.TestCase):
    def test_only_allocated_sections_count(self):
        image = elf32([(".text", 1, 0x6, b"\x01" * 8), (".comment", 1, 0, b"x" * 5),
                       (".bss", 8, 0x3, b"")])
        self.assertEqual(measure.elf_sections(image), {".text": 8, ".bss": 16})

    def test_the_digest_reads_contents_not_the_file(self):
        one = elf32([(".text", 1, 0x6, b"\x01" * 8), (".comment", 1, 0, b"a")])
        two = elf32([(".text", 1, 0x6, b"\x01" * 8), (".comment", 1, 0, b"b")])
        three = elf32([(".text", 1, 0x6, b"\x02" * 8), (".comment", 1, 0, b"a")])
        digests = []
        for image in (one, two, three):
            digest = hashlib.sha256()
            measure.elf_sections(image, digest)
            digests.append(digest.hexdigest())
        self.assertEqual(digests[0], digests[1])
        self.assertNotEqual(digests[0], digests[2])

    def test_a_mach_o_image_names_segment_and_section(self):
        section = (b"__text".ljust(16, b"\0") + b"__TEXT".ljust(16, b"\0")
                   + struct.pack("<QQIIIIIIII", 0x1000, 24, 0, 0, 0, 0, 0, 0, 0, 0))
        command = struct.pack("<II", 0x19, 72 + 80) + bytes(56) + struct.pack(
            "<II", 1, 0) + section
        image = struct.pack("<IIIIIIII", 0xFEEDFACF, 0, 0, 2, 1, len(command), 0, 0)
        self.assertEqual(measure.macho_sections(image + command), {"__TEXT,__text": 24})

    def test_a_pe_image_counts_memory_sizes_less_dwarf(self):
        def image(stamp, text):
            sections = [(b".text", 6, text), (b".bss", 32, b""),
                        (b"/4", 3, b"dbg")]
            at = 0x40 + 24 + 40 * len(sections)
            headers, body = b"", b""
            for name, virtual, data in sections:
                headers += name.ljust(8, b"\0") + struct.pack(
                    "<IIIIIIHHI", virtual, 0, len(data), at + len(body),
                    0, 0, 0, 0, 0)
                body += data
            dos = b"MZ" + bytes(0x3A) + struct.pack("<I", 0x40)
            coff = b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, len(sections),
                                            stamp, 0, 0, 0, 0)
            return dos + coff + headers + body
        self.assertEqual(measure.pe_sections(image(1, b"\x90" * 6)),
                         {".text": 6, ".bss": 32})
        digests = []
        for one in (image(1, b"\x90" * 6), image(2, b"\x90" * 6),
                    image(1, b"\xcc" * 6)):
            digest = hashlib.sha256()
            measure.pe_sections(one, digest)
            digests.append(digest.hexdigest())
        self.assertEqual(digests[0], digests[1])
        self.assertNotEqual(digests[0], digests[2])


class Compare(unittest.TestCase):
    def run_compare(self, measured, base, candidate, given="BASE"):
        with tempfile.TemporaryDirectory() as where:
            path = Path(where) / "size.json"
            path.write_text(json.dumps(measured))
            output = io.StringIO()
            with mock.patch.object(measure, "read_baseline",
                                   lambda target, rev, kind="size": base if rev else candidate), \
                    contextlib.redirect_stdout(output), \
                    contextlib.redirect_stderr(io.StringIO()):
                status = measure.compare(mock.Mock(
                    measurements=str(path), base=given, verbose=True, report=False))
        return status, output.getvalue()

    def figures(self, text, environment="env"):
        return {"schema": 1, "environments": {"t": environment},
                "targets": {"t": {"l/size-auto/w": {"sections": {".text": text}}}}}

    def baseline(self, text, environment="env"):
        return {"environment": environment,
                "entries": {"l/size-auto/w": {"sections": {".text": text}}}}

    def test_a_default_base_is_named_first_with_how_it_was_chosen(self):
        #  A comparison against a base nobody chose said which only on
        #  its last line.
        with mock.patch.object(measure, "default_base", lambda: "f00d"):
            status, output = self.run_compare(
                self.figures(10), self.baseline(10), self.baseline(10), given=None)
        self.assertEqual(status, 0)
        self.assertTrue(output.startswith("base: f00d, the merge base of HEAD and"
                                          " this checkout's origin/main"), output)
        self.assertIn("--base REV", output.splitlines()[0])
        _, named = self.run_compare(self.figures(10), self.baseline(10), self.baseline(10))
        self.assertFalse(named.startswith("base:"))

    def test_an_unchanged_image_passes(self):
        status, _ = self.run_compare(self.figures(10), self.baseline(10), self.baseline(10))
        self.assertEqual(status, 0)

    def test_growth_and_shrinking_both_fail_undeclared(self):
        for text in (11, 9):
            status, output = self.run_compare(
                self.figures(text), self.baseline(10), self.baseline(10))
            self.assertEqual(status, 1)
            self.assertIn("UNDECLARED", output)

    def test_the_candidates_baseline_declares_a_change(self):
        status, output = self.run_compare(
            self.figures(12), self.baseline(10), self.baseline(12))
        self.assertEqual(status, 0)
        self.assertIn("10 -> 12 (+2)", output)

    def test_a_declaration_must_match_the_measurement(self):
        status, _ = self.run_compare(self.figures(12), self.baseline(10), self.baseline(11))
        self.assertEqual(status, 1)

    def test_a_branch_s_comparison_reports_a_move_and_passes(self):
        #  D2854: a branch's lane names what no baseline records, in
        #  moves.json beside the figures and in the step summary, and
        #  passes; main's comparison, without --report, fails as before.
        with tempfile.TemporaryDirectory() as where:
            path = Path(where) / "size.json"
            path.write_text(json.dumps(self.figures(11)))
            summary = Path(where) / "summary.md"
            output = io.StringIO()
            with mock.patch.object(measure, "read_baseline",
                                   lambda target, rev, kind="size": self.baseline(10)), \
                    mock.patch.dict(measure.os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}), \
                    contextlib.redirect_stdout(output), \
                    contextlib.redirect_stderr(io.StringIO()):
                status = measure.compare(mock.Mock(
                    measurements=str(path), base="BASE", verbose=False, report=True))
            moves = json.loads((Path(where) / "moves.json").read_text())
            shown = summary.read_text() if summary.exists() else ""
        self.assertEqual(status, 0)
        self.assertIn("UNDECLARED", output.getvalue())
        self.assertIn("REPORTED, not failed", output.getvalue())
        self.assertEqual(moves["undeclared"], ["t l/size-auto/w"])
        self.assertEqual(moves["class"], self.figures(11).get("class", "size"))
        self.assertIn("t l/size-auto/w", shown)

    def test_a_key_with_no_baseline_is_unrecorded(self):
        status, output = self.run_compare(self.figures(10), {}, {})
        self.assertEqual(status, 1)
        self.assertIn("UNRECORDED", output)

    def test_a_moved_linker_is_named_and_judged_by_the_figure(self):
        status, output = self.run_compare(
            self.figures(10, "new"), self.baseline(10, "old"), self.baseline(10, "old"))
        self.assertEqual(status, 0)
        self.assertIn("linker moved", output)
        status, _ = self.run_compare(
            self.figures(11, "new"), self.baseline(10, "old"), self.baseline(10, "old"))
        self.assertEqual(status, 1)


class MeasurementsFile(unittest.TestCase):
    def test_a_directory_names_the_one_file_it_holds(self):
        with tempfile.TemporaryDirectory() as where:
            directory = Path(where)
            with self.assertRaisesRegex(measure.Failure, "neither"):
                measure.measurements_file(where)
            (directory / "size.json").write_text("{}")
            self.assertEqual(measure.measurements_file(where), directory / "size.json")
            (directory / "instructions.json").write_text("{}")
            with self.assertRaisesRegex(measure.Failure, "both"):
                measure.measurements_file(where)
            with self.assertRaisesRegex(measure.Failure, "no measurements"):
                measure.measurements_file(str(directory / "absent.json"))


class Instructions(Compare):
    """An instruction count is held exactly, like a section."""

    def figures(self, count, environment=None):
        return {"schema": 1, "class": "instructions",
                "targets": {"t": {"l/size-auto/w": {"instructions": count}}}}

    def baseline(self, count, environment=None):
        return {"environment": None,
                "entries": {"l/size-auto/w": {"instructions": count}}}

    def test_a_moved_linker_is_named_and_judged_by_the_figure(self):
        pass  # an emulator's count has no linker environment

    def test_the_candidates_baseline_declares_a_change(self):
        status, output = self.run_compare(
            self.figures(12), self.baseline(10), self.baseline(12))
        self.assertEqual(status, 0)
        self.assertIn("10 -> 12 (+2)", output)


class Record(unittest.TestCase):
    def test_record_writes_the_named_keys_alone(self):
        measured = {"schema": 1, "environments": {"t": "env"}, "targets": {"t": {
            "a/none-off/w": {"sections": {".text": 1}},
            "b/none-off/w": {"sections": {".text": 2}}}}}
        with tempfile.TemporaryDirectory() as where:
            where = Path(where)
            (where / "size.json").write_text(json.dumps(measured))
            with mock.patch.object(measure, "BASELINES", where / "b"), \
                    mock.patch.object(measure, "ROOT", where), \
                    contextlib.redirect_stdout(io.StringIO()):
                measure.record(mock.Mock(measurements=str(where / "size.json"), target=[],
                                         from_run=None, key=["t b/none-off/w"]))
                written = json.loads((where / "b" / "t.size.json").read_text())
        self.assertEqual(list(written["entries"]), ["b/none-off/w"])
        self.assertEqual(written["environment"], "env")


class Time(unittest.TestCase):
    def judged(self, figures):
        result = {"schema": 1, "class": "wall", "runner": {"label": "nowhere"},
                  "targets": {"darwin-arm64": figures}}
        with mock.patch.object(measure, "MEASURE", Path(self.directory)):
            return measure.judge_time(result)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = temporary.name
        (Path(self.directory) / "noise").mkdir()
        (Path(self.directory) / "noise" / "wall.json").write_text(
            json.dumps({"tolerance": {"nowhere": 0.4}}))

    def test_the_base_s_own_image_is_never_judged(self):
        #  A pair whose two images are the same bytes is recorded, not timed.
        self.assertEqual(self.judged({"a": {"identical": True},
                                      "b": {"same_as": "a"}}), 0)

    def test_a_timed_pair_past_the_tolerance_fails(self):
        self.assertEqual(self.judged({"a": {"identical": True},
                                      "b": {"ratio": 2.04, "candidate": 0.4,
                                            "base": 0.2}}), 1)


class Shards(unittest.TestCase):
    """measure.py time --shard: N shards are every configuration once, a
    level's workload whole in one, the heaviest dealt first so they end
    together, and every shard deals alike."""
    def work(self):
        sets = measure.workloads()["hosted"]
        return [(level, profile, workload) for level in ("v1", "v2", "v3")
                for profile in measure.PROFILES for workload in sets]

    def deal(self, work, shard):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            chosen = measure.shard_of(work, shard)
        return chosen, said.getvalue()

    def test_the_shards_are_every_configuration_once_and_end_together(self):
        work = self.work()
        for count in (1, 4, 6):
            with self.subTest(count=count):
                shards = [self.deal(work, (index, count))[0]
                          for index in range(1, count + 1)]
                together = [item for shard in shards for item in shard]
                self.assertEqual(sorted(map(repr, together)), sorted(map(repr, work)))
                units = [{(item[0], item[2]["name"]) for item in shard} for shard in shards]
                for one in range(count):
                    for other in range(one + 1, count):
                        self.assertFalse(units[one] & units[other])
                loads = [sum(item[2]["timing"]["pair_seconds"] for item in shard)
                         for shard in shards]
                self.assertLess(max(loads) - min(loads),
                                max(item[2]["timing"]["pair_seconds"] for item in work)
                                * len(measure.PROFILES))
        #  The same work in another order deals alike.
        self.assertEqual(sorted(map(repr, self.deal(list(reversed(work)), (2, 6))[0])),
                         sorted(map(repr, self.deal(work, (2, 6))[0])))
        self.assertIn("shard 2 of 6:", self.deal(work, (2, 6))[1])
        self.assertEqual(self.deal(work, (1, 1)), (work, ""))

    def test_every_hosted_workload_gives_its_pair_seconds(self):
        for workload in measure.workloads()["hosted"]:
            self.assertGreater(workload["timing"].get("pair_seconds", 0), 0, workload["name"])

    def test_a_shard_is_k_of_n(self):
        self.assertEqual(measure.shard_argument("2/6"), (2, 6))
        for bad in ("0/6", "7/6", "2", "a/b"):
            with self.subTest(bad=bad), self.assertRaises(measure.argparse.ArgumentTypeError):
                measure.shard_argument(bad)


class BaseCheckout(unittest.TestCase):
    def test_a_base_refine_builds_from_its_own_checkout(self):
        #  Across a breaking window the base's library cannot build the
        #  candidate's fixtures, so the base side takes its own tree's.
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "base"
            (base / "compiler/tests/fixtures").mkdir(parents=True)
            (base / "core").mkdir()
            refine = base / "compiler/ada/build/linux-arm64/debug/bin/refine"
            refine.parent.mkdir(parents=True)
            refine.write_text("")
            self.assertEqual(measure.checkout_of(refine), base.resolve())
            self.assertIsNone(measure.checkout_of(Path(directory) / "elsewhere/refine"))

    def test_a_workload_the_base_lacks_is_refused_naming_it(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(measure.Failure, "has no fixture"):
                measure.build("refine", "linux-x86-64", "x86-64-v1", ("speed", "auto"),
                              {"fixture": "runtime/none-such", "name": "w"},
                              Path(directory), None, root=Path(directory))

    def test_a_workload_the_base_lacks_is_named_new_and_not_timed(self):
        #  The commit that adds a workload has no base image to pair it
        #  with: the run names it new and passes, building nothing for it.
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "base"
            (base / "compiler/tests/fixtures").mkdir(parents=True)
            args = mock.Mock(refine="refine", base_refine="base-refine",
                             base_checkout=base, target="linux-x86-64",
                             output=directory, skip=[], shard=(1, 1), samples=1, jobs=1,
                             deadline=None)
            given = {"linux-x86-64": {"x86-64-v1": []}}
            rows = {("linux-x86-64", "x86-64-v1"): {"classes": ["wall"]}}
            with mock.patch.object(measure, "targets", lambda refine: given), \
                    mock.patch.object(measure, "runner_rows", lambda given: rows), \
                    mock.patch.object(measure, "host_lacks", lambda features: []), \
                    mock.patch.object(measure, "runner_class",
                                      lambda: {"label": "nowhere"}), \
                    mock.patch.object(measure, "build", mock.Mock(
                        side_effect=AssertionError("built"))), \
                    mock.patch.object(measure, "workloads", lambda: {"hosted": [
                        {"name": "w", "fixture": "runtime/new-one"}]}):
                self.assertEqual(measure.measure_time(args), 0)
            written = json.loads((Path(directory) / "time.json").read_text())
            figures = written["targets"]["linux-x86-64"]
            self.assertTrue(figures)
            self.assertTrue(all(f == {"new": True} for f in figures.values()))

    def timed_pair(self, directory, digests):
        """measure_time over one workload of one configuration, both sides
        built as distinct images, each run printing digests[side]."""
        base = Path(directory) / "base"
        (base / "compiler/tests/fixtures/runtime/w").mkdir(parents=True)
        args = mock.Mock(refine="refine", base_refine="base-refine",
                         base_checkout=base, target="linux-x86-64",
                         output=directory, skip=[], shard=(1, 1), samples=2, jobs=1,
                         deadline=None)
        given = {"linux-x86-64": {"x86-64-v1": []}}
        rows = {("linux-x86-64", "x86-64-v1"): {"classes": ["wall"]}}

        def build(refine, target, level, profile, workload, out, toolchain,
                  **given_options):
            return Path(out) / ("base" if refine == "base-refine" else "candidate"), {}, None

        def run(image, workload, stdin, scratch):
            side = image.parent.name
            return 0.1, next(digests[side])
        with mock.patch.object(measure, "targets", lambda refine: given), \
                mock.patch.object(measure, "runner_rows", lambda given: rows), \
                mock.patch.object(measure, "host_lacks", lambda features: []), \
                mock.patch.object(measure, "runner_class",
                                  lambda: {"label": "nowhere"}), \
                mock.patch.object(measure, "PROFILES", [("speed", "auto")]), \
                mock.patch.object(measure, "build", build), \
                mock.patch.object(measure, "image_sections",
                                  lambda image: ({}, image.parent.name)), \
                mock.patch.object(measure, "timing_input", lambda w, out: None), \
                mock.patch.object(measure, "timed_run", run), \
                mock.patch.object(measure, "workloads", lambda: {"hosted": [
                    {"name": "w", "fixture": "runtime/w"}]}):
            status = measure.measure_time(args)
        return status, json.loads((Path(directory) / "time.json").read_text())

    def test_a_result_the_change_rounds_otherwise_is_timed_and_named(self):
        #  D4155 rounded library-numbers' complex-exp-f32 line otherwise:
        #  each side agreeing with itself, the pair is timed, the two
        #  results named, where one result for both once failed the run.
        import itertools
        with tempfile.TemporaryDirectory() as directory:
            status, written = self.timed_pair(directory, {
                "candidate": itertools.repeat("new"),
                "base": itertools.repeat("old")})
            self.assertEqual(status, 0)
            self.assertEqual(written["changed_outputs"],
                             {"w": {"base": "old", "candidate": "new"}})
            self.assertEqual(written["outputs"], {"w": "new"})
            figure = written["targets"]["linux-x86-64"]
            self.assertTrue(all("ratio" in f for f in figure.values()))

    def test_a_side_that_disagrees_with_itself_fails(self):
        import itertools
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(measure.Failure,
                                        "differs from the other candidate"):
                self.timed_pair(directory, {
                    "candidate": itertools.cycle(["new", "other"]),
                    "base": itertools.repeat("old")})

    def test_a_copied_base_refine_is_told_its_tree(self):
        #  A refine copied out of its build directory lies in no checkout:
        #  the run refuses, naming the option that gives the base's tree.
        with tempfile.TemporaryDirectory() as directory:
            copied = Path(directory) / "refine"
            copied.write_text("")
            args = mock.Mock(refine="refine", base_refine=copied,
                             base_checkout=None, target="linux-x86-64",
                             output=directory, skip=[], shard=(1, 1))
            with mock.patch.object(measure, "targets",
                                   lambda refine: {"linux-x86-64": {}}), \
                    mock.patch.object(measure, "runner_rows", lambda given: {}), \
                    mock.patch.object(measure, "workloads",
                                      lambda: {"hosted": []}):
                with self.assertRaisesRegex(measure.Failure,
                                            "--base-checkout DIR"):
                    measure.measure_time(args)

    def test_a_refusal_for_want_of_a_library_names_the_option(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "compiler/tests/fixtures/runtime/w"
            fixture.mkdir(parents=True)
            (root / "compiler/ada").mkdir(parents=True)
            refusal = mock.Mock(returncode=1, stdout="", stderr=(
                "error[L0006]: no library was found: refine looked in"
                " /x/lib/landin\n"))
            with mock.patch.object(measure.fixture_meta, "read",
                                   lambda path: mock.Mock(
                                       library_arguments=lambda f: [],
                                       source_arguments=lambda f: [])), \
                    mock.patch.object(measure.subprocess, "run",
                                      lambda *a, **k: refusal):
                with self.assertRaisesRegex(measure.Failure,
                                            "with --base-checkout DIR"):
                    measure.build("refine", "linux-x86-64", "x86-64-v1",
                                  ("speed", "auto"),
                                  {"fixture": "runtime/w", "name": "w"},
                                  root, None, root=root,
                                  library_option="--base-checkout DIR")


class PairNoise(unittest.TestCase):
    """A timed pair past the tolerance (D4380-D4382): retried on a fresh
    interleave where the gate allows it and recorded through
    scripts/noise.py, its base held to its own earlier timing, and a pair
    whose two images execute the same instructions reported as placement."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.record = Path(self.scratch.name) / "retries.jsonl"
        self.log = io.StringIO()

    def tearDown(self):
        self.scratch.cleanup()

    def environ(self, retries):
        return {"LANDIN_NOISE_RETRIES": str(retries),
                "LANDIN_NOISE_RECORD": str(self.record)}

    def rows(self):
        if not self.record.exists():
            return []
        return [json.loads(line) for line in self.record.read_text().splitlines()]

    @staticmethod
    def figure(candidate, base, first=None):
        result = measure.pair_figure({"candidate": candidate, "base": base})
        if first is not None:
            result["first"] = {k: first[k] for k in measure.FIGURE_FIELDS}
        return result

    def judged(self, target, label, name, figure):
        result = {"runner": {"label": label}, "targets": {target: {name: figure}}}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = measure.judge_time(result)
        return status, out.getvalue()

    def over(self):
        """A pair at 1.22 whose base is steady: the candidate's samples a
        fifth slower than the base's, five runs then fifteen."""
        first = self.figure([1.22] * 5, [1.0] * 5)
        return self.figure([1.22] * 15, [1.0] * 15, first)

    def passing(self):
        return self.figure([1.01] * 15, [1.0] * 15)

    def test_a_pair_over_once_passes_on_its_retry_and_is_recorded(self):
        attempts = iter([self.passing()])
        result = measure.retry_pair(
            "linux-x86-64", "x86-64-v1/speed-off/w", self.over(), 0.10, 0.9999,
            lambda: next(attempts), environ=self.environ(2), log=self.log)
        self.assertEqual(result["ratio"], 1.01)
        self.assertEqual(result["first"]["ratio"], 1.22)
        self.assertEqual(len(result["retries"]), 1)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["lane"], "measure-time")
        self.assertEqual(rows[0]["part"], "linux-x86-64/x86-64-v1/speed-off/w")
        self.assertTrue(rows[0]["passed"])
        self.assertIn("ratio 1.22", rows[0]["first"])
        self.assertIn("ratio 1.01", rows[0]["retries"][0])
        status, _ = self.judged("linux-x86-64", "ubuntu-24.04",
                                "x86-64-v1/speed-off/w", result)
        self.assertEqual(status, 0)

    def test_a_pair_over_on_every_retry_fails_the_job(self):
        attempts = iter([self.over(), self.over()])
        result = measure.retry_pair(
            "linux-x86-64", "x86-64-v1/speed-off/w", self.over(), 0.10, 0.9999,
            lambda: next(attempts), environ=self.environ(2), log=self.log)
        self.assertEqual(len(result["retries"]), 2)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["passed"])
        self.assertEqual(len(rows[0]["retries"]), 2)
        self.assertNotIn("base_moved", result)
        result["uncounted"] = "no counter in this test"
        status, printed = self.judged("linux-x86-64", "ubuntu-24.04",
                                      "x86-64-v1/speed-off/w", result)
        self.assertEqual(status, 1)
        self.assertIn("SLOWER linux-x86-64 x86-64-v1/speed-off/w", printed)
        self.assertIn("after 2 retries", printed)

    def test_no_retry_where_the_gate_allows_none(self):
        #  main's push, the schedule and a developer's host: the first
        #  judgement, the timing and its re-timing at three times the
        #  samples, stands as before the retries, and nothing is recorded.
        attempt = mock.Mock(side_effect=AssertionError("retried"))
        result = measure.retry_pair(
            "linux-x86-64", "x86-64-v1/speed-off/w", self.over(), 0.10, 0.9999,
            attempt, environ=self.environ(0), log=self.log)
        self.assertEqual(result["ratio"], 1.22)
        self.assertNotIn("retries", result)
        self.assertEqual(self.rows(), [])

    def test_no_retry_past_the_jobs_deadline(self):
        attempt = mock.Mock(side_effect=AssertionError("retried"))
        result = measure.retry_pair(
            "linux-x86-64", "x86-64-v1/speed-off/w", self.over(), 0.10, 0.9999,
            attempt, deadline=1000.0, estimate=120.0, clock=lambda: 900.0,
            environ=self.environ(2), log=self.log)
        self.assertEqual(result["ratio"], 1.22)
        self.assertIn("past the job's limit", self.log.getvalue())

    def batch_5(self):
        """Batch 5's measure-time-linux-x86-64 (boards run 46204223768):
        k-nucleotide speed-off at x86-64-v2, 1.220 against a 10% tolerance,
        the base's own image taking 1.07 to 1.20 s where it had taken
        0.63 s an hour before; the run's median 0.9999."""
        base = [1.07, 1.10, 1.13, 1.16, 1.20]
        first = self.figure([1.22 * 1.13] * 5, base)
        return self.figure([1.22 * 1.13] * 15, base * 3, first)

    def test_batch_5_base_moved_is_retried_and_passes_on_a_fresh_interleave(self):
        #  Batch 5's job re-run: 0.63 s on both sides, median 0.9994.
        settled = self.figure([0.6296] * 15, [0.63] * 15)
        result = measure.retry_pair(
            "linux-x86-64", "x86-64-v2/speed-off/k-nucleotide", self.batch_5(),
            0.10, 0.9999, lambda: settled, environ=self.environ(2), log=self.log)
        self.assertLessEqual(result["ratio"], 1.10)
        row, = self.rows()
        self.assertTrue(row["passed"])
        self.assertIn("base moved: the base's own runs spread", row["first"])
        #  The retry's base against the pair's first timing: the runner.
        self.assertIn("base moved: the base's image took 0.6300 s against 1.1300 s",
                      row["retries"][0])

    def test_batch_5_without_retries_is_reported_as_the_runners_noise(self):
        result = measure.retry_pair(
            "linux-x86-64", "x86-64-v2/speed-off/k-nucleotide", self.batch_5(),
            0.10, 0.9999, mock.Mock(), environ=self.environ(0), log=self.log)
        self.assertIn("spread", result["base_moved"])
        result["uncounted"] = "no counter in this test"
        status, printed = self.judged("linux-x86-64", "ubuntu-24.04",
                                      "x86-64-v2/speed-off/k-nucleotide", result)
        self.assertEqual(status, 1)
        self.assertIn("NOISE linux-x86-64 x86-64-v2/speed-off/k-nucleotide", printed)
        self.assertIn("run median 0.9999", printed)
        self.assertNotIn("SLOWER", printed)

    def pidigits(self):
        """Boards run 46319104250's measure-time-linux-arm64:
        armv8-a/speed-auto/pidigits at 0.0120 against the base's 0.0085 s,
        past the runner's 6%."""
        first = self.figure([0.0120] * 5, [0.0085] * 5)
        return self.figure([0.0120] * 15, [0.0085] * 15, first)

    def counted(self, figure, counts, target="linux-arm64"):
        def counter(target, level, image, arguments, stdin, work):
            return {"instructions": counts[image.name]}
        pair = [(Path("candidate"), "c"), (Path("base"), "b")]
        workload = {"fixture": "runtime/benchmark-game-pidigits",
                    "timing": {"args": ["500"]}}
        figure.update(measure.count_pair(target, "armv8-a", pair, workload, None,
                                         Path(self.scratch.name) / "count",
                                         counter=counter))
        return figure

    def test_the_same_instructions_both_sides_is_placement_not_a_failure(self):
        figure = self.counted(self.pidigits(),
                              {"candidate": 110_288_912, "base": 110_288_912})
        self.assertEqual(figure["placement"], {"instructions": 110_288_912})
        status, printed = self.judged("linux-arm64", "ubuntu-24.04-arm",
                                      "armv8-a/speed-auto/pidigits", figure)
        self.assertEqual(status, 0)
        self.assertIn("PLACEMENT linux-arm64 armv8-a/speed-auto/pidigits", printed)
        self.assertIn("110,288,912 instructions", printed)

    def test_more_instructions_is_slower_and_says_both_counts(self):
        figure = self.counted(self.pidigits(),
                              {"candidate": 130_000_000, "base": 110_288_912})
        status, printed = self.judged("linux-arm64", "ubuntu-24.04-arm",
                                      "armv8-a/speed-auto/pidigits", figure)
        self.assertEqual(status, 1)
        self.assertIn("SLOWER", printed)
        self.assertIn("130,000,000", printed)

    def test_a_runner_that_cannot_count_says_why(self):
        figure = measure.count_pair("darwin-arm64", "armv8-a", [], {}, None,
                                    Path(self.scratch.name))
        self.assertIn("no user emulation of macOS", figure["uncounted"])
        with mock.patch.object(measure.shutil, "which", lambda name: None):
            figure = measure.count_pair("linux-arm64", "armv8-a", [], {}, None,
                                        Path(self.scratch.name))
        self.assertIn("no qemu-aarch64 on PATH", figure["uncounted"])

    def test_the_whole_run_retries_a_noisy_pair_after_every_pair_is_timed(self):
        #  measure_time end to end: the first sample twice the base's is a
        #  gross verdict at once; the retry, on a fresh interleave once the
        #  pairs are timed, draws even and passes, recorded.
        calls = []

        def run(image, workload, stdin, scratch):
            calls.append(image.parent.name)
            slow = len(calls) <= 4 and image.parent.name == "candidate"
            return (0.2 if slow else 0.1), "same"
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.dict(measure.os.environ, self.environ(2)):
            base = Path(directory) / "base"
            (base / "compiler/tests/fixtures/runtime/w").mkdir(parents=True)
            args = mock.Mock(refine="refine", base_refine="base-refine",
                             base_checkout=base, target="linux-x86-64",
                             output=directory, skip=[], shard=(1, 1), samples=2, jobs=1,
                             deadline=None)

            def build(refine, target, level, profile, workload, out, toolchain,
                      **given_options):
                side = "base" if refine == "base-refine" else "candidate"
                return Path(out) / side, {}, None
            with mock.patch.object(measure, "targets",
                                   lambda refine: {"linux-x86-64": {"x86-64-v1": []}}), \
                    mock.patch.object(measure, "runner_rows", lambda given: {
                        ("linux-x86-64", "x86-64-v1"): {"classes": ["wall"]}}), \
                    mock.patch.object(measure, "host_lacks", lambda features: []), \
                    mock.patch.object(measure, "runner_class",
                                      lambda: {"label": "ubuntu-24.04"}), \
                    mock.patch.object(measure, "PROFILES", [("speed", "auto")]), \
                    mock.patch.object(measure, "build", build), \
                    mock.patch.object(measure, "image_sections",
                                      lambda image: ({}, image.parent.name)), \
                    mock.patch.object(measure, "timing_input", lambda w, out: None), \
                    mock.patch.object(measure, "timed_run", run), \
                    mock.patch.object(measure, "workloads", lambda: {"hosted": [
                        {"name": "w", "fixture": "runtime/w", "timing": {}}]}), \
                    contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(self.log):
                status = measure.measure_time(args)
            written = json.loads((Path(directory) / "time.json").read_text())
        self.assertEqual(status, 0)
        figure = written["targets"]["linux-x86-64"]["x86-64-v1/speed-auto/w"]
        self.assertEqual(figure["ratio"], 1.0)
        self.assertEqual(figure["first"]["ratio"], 2.0)
        self.assertEqual(len(figure["retries"]), 1)
        row, = self.rows()
        self.assertEqual(row["part"], "linux-x86-64/x86-64-v1/speed-auto/w")
        self.assertTrue(row["passed"])


class Levels(unittest.TestCase):
    def test_kernel_flag_spellings(self):
        cpuinfo = "flags\t: fpu cx16 lahf_lm pni avx2\n"
        with mock.patch.object(measure.sys, "platform", "linux"), \
                mock.patch.object(measure.Path, "read_text", lambda self: cpuinfo):
            self.assertEqual(measure.host_lacks(["cmpxchg16b", "lahf", "sse3", "avx2"]), [])
            self.assertEqual(measure.host_lacks(["avx512f"]), ["avx512f"])


class JobsAndCleanup(unittest.TestCase):
    def test_default_jobs_bounded_by_memory_as_well_as_processors(self):
        self.assertEqual(measure.default_jobs(cpus=128, memory_mib=18 * 1024), 9)
        self.assertEqual(measure.default_jobs(cpus=4, memory_mib=16 * 1024), 4)
        self.assertEqual(measure.default_jobs(cpus=16, memory_mib=1024), 1)
        with mock.patch.object(measure, "available_memory_mib", return_value=None):
            self.assertEqual(measure.default_jobs(cpus=8, memory_mib=None), 8)
        with mock.patch.object(measure, "available_memory_mib", return_value=15000):
            self.assertEqual(measure.default_jobs(cpus=8, memory_mib=None), 7)

    def test_sigkill_reports_out_of_memory_and_suggests_fewer_jobs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "compiler/tests/fixtures/runtime/w"
            fixture.mkdir(parents=True)
            (fixture / "fixture.meta").write_text(
                "class: runtime\nprofiles: standard\nsummary: synthetic\n"
                "program: main.ldn\nstatus: 0\nconstructs: 0010\n"
                "targets: linux-x86-64\n")
            (fixture / "main.ldn").write_text("public main: () -> (code: i32) = code = 0\n")
            (root / "compiler/ada").mkdir(parents=True)
            killed = mock.Mock(returncode=-9, stdout="", stderr="")
            with mock.patch.object(measure.subprocess, "run", return_value=killed):
                with self.assertRaisesRegex(
                        measure.Failure,
                        r"killed by SIGKILL.*out of memory.*--jobs 4"):
                    measure.build("refine", "linux-x86-64", "x86-64-v1",
                                  ("none", "off"), {"name": "w", "fixture": "runtime/w"},
                                  root, None, root=root, jobs=8)

    def test_script_tables_build_one_hosted_size_source_with_two_option_sets(self):
        sets = measure.workloads()
        pair = sets["hosted_size"]
        self.assertEqual([w["name"] for w in pair], ["script-table-default", "script-table-lean"])
        self.assertFalse({w["name"] for w in pair} & {w["name"] for w in sets["hosted"]})
        for workload, expected in zip(pair, ([], ["--option=lean=true"])):
            with self.subTest(workload=workload["name"]), mock.patch.object(
                    measure.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
                _, meta, fixture = measure.build("refine", "linux-x86-64", "x86-64-v1",
                                                 ("size", "auto"), workload, Path("."), None)
                command = run.call_args.args[0]
                self.assertEqual([arg for arg in command if arg.startswith("--option=")], expected)
                self.assertIn(str(measure.MEASURE / "library/script_size.ldn"), command)
                self.assertEqual(meta.status, 0)
                self.assertEqual(meta.program_arguments(fixture), [])

    def test_measure_size_removes_measured_images_unless_keep_images(self):
        for keep in (False, True):
            with self.subTest(keep_images=keep), tempfile.TemporaryDirectory(dir=".") as directory:
                out = Path(directory).resolve()

                def fake_build(refine, target, level, profile, workload, images_dir,
                               toolchain, jobs=None):
                    self.assertTrue(images_dir.is_absolute())
                    image = images_dir / f"{target}-{level}-{workload['name']}"
                    image.write_bytes(elf32([(".text", 1, 0x6, b"\x01" * 8)]))
                    Path(f"{image}.json").write_text("{}\n")
                    return image, None, None

                args = mock.Mock(
                    refine="refine", target=["linux-x86-64"], output=str(out.relative_to(Path.cwd())),
                    environment="nix", toolchain=[], runner=[], host=None,
                    skip=[], jobs=1, keep_images=keep)
                with mock.patch.object(measure, "targets",
                                       lambda r: {"linux-x86-64": {"x86-64-v1": []}}), \
                        mock.patch.object(measure, "workloads",
                                          lambda: {"hosted": [{"name": "w", "fixture": "runtime/w"}],
                                                   "hosted_size": [{"name": "small"}]}), \
                        mock.patch.object(measure, "linker_identity", lambda d: "ld"), \
                        mock.patch.object(measure, "PROFILES", [("none", "off")]), \
                        mock.patch.object(measure, "build", fake_build), \
                        contextlib.redirect_stdout(io.StringIO()):
                    status = measure.measure_size(args)
                self.assertEqual(status, 0)
                figures = json.loads((out / "size.json").read_text())["targets"]["linux-x86-64"]
                self.assertEqual(set(figures), {"x86-64-v1/none-off/w", "x86-64-v1/none-off/small"})
                if keep:
                    self.assertTrue((out / "images").is_dir())
                    self.assertTrue(any((out / "images").iterdir()))
                else:
                    self.assertFalse((out / "images").exists())


if __name__ == "__main__":
    unittest.main()
