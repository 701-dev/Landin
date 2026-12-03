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
    def run_compare(self, measured, base, candidate):
        with tempfile.TemporaryDirectory() as where:
            path = Path(where) / "size.json"
            path.write_text(json.dumps(measured))
            output = io.StringIO()
            with mock.patch.object(measure, "read_baseline",
                                   lambda target, rev, kind="size": base if rev else candidate), \
                    contextlib.redirect_stdout(output), \
                    contextlib.redirect_stderr(io.StringIO()):
                status = measure.compare(mock.Mock(
                    measurements=str(path), base="BASE", verbose=True, report=False))
        return status, output.getvalue()

    def figures(self, text, environment="env"):
        return {"schema": 1, "environments": {"t": environment},
                "targets": {"t": {"l/size-auto/w": {"sections": {".text": text}}}}}

    def baseline(self, text, environment="env"):
        return {"environment": environment,
                "entries": {"l/size-auto/w": {"sections": {".text": text}}}}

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
                             output=directory, skip=[], samples=1, jobs=1)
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
                         output=directory, skip=[], samples=2, jobs=1)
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
                             output=directory, skip=[])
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


class Levels(unittest.TestCase):
    def test_kernel_flag_spellings(self):
        cpuinfo = "flags\t: fpu cx16 lahf_lm pni avx2\n"
        with mock.patch.object(measure.sys, "platform", "linux"), \
                mock.patch.object(measure.Path, "read_text", lambda self: cpuinfo):
            self.assertEqual(measure.host_lacks(["cmpxchg16b", "lahf", "sse3", "avx2"]), [])
            self.assertEqual(measure.host_lacks(["avx512f"]), ["avx512f"])


if __name__ == "__main__":
    unittest.main()
