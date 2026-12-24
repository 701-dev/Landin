"""library_costs.py's part descriptions, its comparisons and its ranked list."""

import bz2
import contextlib
import hashlib
import http.client
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import benchmarks  # noqa: E402
import library_costs  # noqa: E402

WORKLOADS = library_costs.MEASURE / "workloads.json"


class Dense(unittest.TestCase):
    def test_pairs_keep_serial_first_and_compare_medians(self):
        rows = library_costs.dense_results(["100 50\n" * 5, "60 10\n" * 5, "90 60\n" * 5])
        self.assertEqual(rows["multiply"]["speedup"], 90 / 50)
        self.assertEqual(rows["factor_qr"]["samples_ns"][1], [60, 10])
        self.assertEqual(rows["solve_triangular"]["order"], 512)

    def test_reject_incomplete_or_failed_timing(self):
        for text in ("1 2\n" * 4, "0 1\n" * 5, "1 -2\n" * 5, "1\n" * 5):
            with self.assertRaises(library_costs.Failure):
                library_costs.dense_results([text])


class Parts(unittest.TestCase):
    def test_each_part_names_its_fixture_reference_and_operations(self):
        found = library_costs.parts([])
        self.assertEqual(sorted(part["part"] for part in found),
                         ["corpora", "crypto", "data", "images", "linalg", "methods", "numbers",
                          "numerics", "regex", "sql", "text", "wire"])
        for part in found:
            fixture = library_costs.FIXTURES / part["fixture"]
            self.assertTrue((fixture / "fixture.meta").is_file(), part["part"])
            reference = part["reference"]
            self.assertTrue((library_costs.PARTS / reference["source"]).is_file())
            for extra in reference.get("sources", []):
                self.assertTrue((library_costs.PARTS / extra).is_file())
            self.assertIn(reference.get("language", "c"), ("c", "c++", "rust"))
            if reference.get("language") == "rust":
                self.assertTrue((library_costs.PARTS / reference["lock"]).is_file())
            for further in part.get("references", {}).values():
                self.assertTrue((library_costs.PARTS / further["source"]).is_file())
                self.assertIn(further.get("language", "c"), ("c", "c++"))
            names = [op["name"] for op in part["operations"]]
            names += [second["name"] for op in part["operations"]
                      for second in library_costs.second_references(op)]
            variants = reference.get("variants", {})
            for op in part["operations"]:
                for second in library_costs.second_references(op):
                    self.assertTrue(second["name"].startswith(op["name"] + "@"))
                    if "variant" in second:
                        self.assertIn(second["variant"], variants)
                    if "program" in second:
                        self.assertIn(second["program"], part["references"], second["name"])
                if "against" in op:
                    self.assertIn(op["against"], [o["name"] for o in part["operations"]])
            self.assertEqual(len(names), len(set(names)), part["part"])
            for op in part["operations"]:
                self.assertRegex(op["name"], r"^[a-z0-9]+(-[a-z0-9]+)*(@[a-z0-9]+(-[a-z0-9]+)*)?$")
                for rule in [op.get("compare", "none")] + [
                        second.get("compare", "none")
                        for second in library_costs.second_references(op)]:
                    self.assertRegex(rule, r"^(exact|none|relative [0-9.e+-]+|bound [0-9]+)$",
                                     op["name"])
                self.assertTrue(op.get("stated"), op["name"])
                self.assertTrue(op.get("reference"), op["name"])
                for second in library_costs.second_references(op):
                    self.assertTrue(second["name"].startswith(op["name"] + "@"), second)
                    self.assertTrue(second.get("reference"), second["name"])
                if "corpus" in op:
                    self.assertIn(op["corpus"], part["corpora"], op["name"])
                for pattern in op.get("files", []):
                    self.assertIn("{stem}", pattern, op["name"])
                    self.assertTrue(part.get("pictures"), op["name"])

    def test_each_corpus_is_pinned_before_and_after_decompression(self):
        for part in library_costs.parts([]):
            for name, pin in part.get("corpora", {}).items():
                fetched = part["files"][pin["file"]]
                self.assertTrue(fetched["url"].startswith("https://"), name)
                for digest in (fetched["sha256"], pin["sha256"]):
                    self.assertRegex(digest, r"^[0-9a-f]{64}$", name)
                self.assertGreater(pin["bytes"], 0, name)

    def test_operation_files_follow_the_operation(self):
        corpora = {"text": (Path("/c/text"), Path("/run/text.deflate"))}
        self.assertEqual(library_costs.operation_files({"name": "a"}, corpora), [])
        self.assertEqual(library_costs.operation_files({"corpus": "text"}, corpora),
                         ["/c/text"])
        self.assertEqual(library_costs.operation_files(
            {"corpus": "text", "stream": True}, corpora),
            ["/c/text", "/run/text.deflate"])
        self.assertEqual(library_costs.second_references({}), [])
        self.assertEqual(library_costs.second_references({"second_reference": {"name": "a@b"}}),
                         [{"name": "a@b"}])

    def test_a_list_of_second_references_expands_in_order(self):
        listed = [{"name": "a@x"}, {"name": "a@y"}, {"name": "a@z"}]
        self.assertEqual(library_costs.second_references({"second_reference": listed}), listed)
        corpora = library_costs.parts(["corpora"])[0]
        inflate = next(op for op in corpora["operations"] if op["name"] == "inflate-xml")
        self.assertEqual([second["name"] for second in library_costs.second_references(inflate)],
                         ["inflate-xml@zlibng", "inflate-xml@libdeflate", "inflate-xml@miniz"])

    def test_each_picture_is_pinned_before_and_after_decoding(self):
        images = library_costs.parts(["images"])[0]
        self.assertEqual(len(images["pictures"]), 4)
        for stem, pin in images["pictures"].items():
            fetched = images["files"][pin["file"]]
            self.assertTrue(fetched["url"].startswith("https://"), stem)
            for digest in (fetched["sha256"], pin["rgb_sha256"]):
                self.assertRegex(digest, r"^[0-9a-f]{64}$", stem)
        #  Every operation of the part works on every picture.
        self.assertTrue(all(op.get("files") for op in images["operations"]))

    def test_self_contained_parts_are_hosted_workloads_timed_at_all_1(self):
        hosted = {one["name"]: one for one in json.loads(WORKLOADS.read_text())["hosted"]}
        for part in library_costs.parts([]):
            if part["fixture"].startswith("../measure/"):
                # Kept out of the gate's fixture tree: SQLite needs a native
                # shared library on the measuring host, and the numerics
                # part is timed only against C, so no baseline holds it.
                self.assertNotIn(f"library-{part['part']}", hosted)
                continue
            if "corpora" in part or "pictures" in part:
                # Files fetched by hash, or inputs made from them, which the
                # workload sets do not hold.
                self.assertTrue(part["fixture"].startswith("../measure/library/runtime/"))
                continue
            if part["part"] == "regex":
                # Outside the gate's fixture tree: no hosted workload, and no
                # size baseline moves with it.
                self.assertTrue(part["fixture"].startswith("../measure/library/runtime/"))
                continue
            workload = hosted[f"library-{part['part']}"]
            self.assertEqual(workload["fixture"], part["fixture"])
            self.assertEqual(workload["timing"]["args"], ["all", "1"])

    def test_every_operation_is_in_its_program(self):
        for part in library_costs.parts([]):
            source = "\n".join(
                path.read_text() for path in
                (library_costs.FIXTURES / part["fixture"]).glob("*.ldn"))
            reference = (library_costs.PARTS / part["reference"]["source"]).read_text()
            for op in part["operations"]:
                if op.get("application"):
                    for driver in ("wolf.c", "openssl.c"):
                        self.assertIn(op["name"], (library_costs.PARTS / driver).read_text())
                    if op["name"] in ("x509-parse", "tls-small", "tls-aes", "tls-chacha"):
                        continue
                    self.assertIn(f'"{op["name"]}"', source)
                    continue
                self.assertIn(f'"{op["name"]}"', source, op["name"])
                self.assertIn(op["name"], reference, op["name"])


class Comparing(unittest.TestCase):
    def test_rules(self):
        agree = library_costs.agree
        self.assertTrue(agree("exact", "42", "42"))
        self.assertFalse(agree("exact", "42", "43"))
        self.assertTrue(agree("exact", "3145728.0", "3145728"))
        self.assertFalse(agree("exact", "abc", "abd"))
        self.assertFalse(agree("exact", "9007199254740992", "9007199254740993"))
        self.assertIsNone(agree("none", "1", "2"))
        self.assertIsNone(agree("exact", "1", "-"))
        self.assertTrue(agree("relative 1e-9", "1.0000000001", "1.0"))
        self.assertFalse(agree("relative 1e-12", "1.0000000001", "1.0"))
        self.assertTrue(agree("relative 1e-12", "0", "0"))
        self.assertTrue(agree("bound 6502", "44", "0"))
        self.assertTrue(agree("bound 6502", "6502", "6502"))
        self.assertFalse(agree("bound 6502", "6503", "0"))
        self.assertFalse(agree("bound 6502", "0", "7000"))
        with self.assertRaises(library_costs.Failure):
            agree("roughly", "1", "1")

    def test_result_of_finds_the_operation_line(self):
        output = "a-b 1\na-bc 2\n"
        self.assertEqual(library_costs.result_of(output, "a-bc"), "2")
        with self.assertRaises(library_costs.Failure):
            library_costs.result_of(output, "a")


class Report(unittest.TestCase):
    def test_primary_means_do_not_mix_application_or_secondary_ratios(self):
        run = {"host": {"cpu": "test"}, "parts": {
            "crypto": {"operations": {"a": {"ratio": 2}, "b": {"ratio": 8}}},
            "tls": {"operations": {"c": {"ratio": 3}, "c@openssl": {"ratio": 9}}}}}
        means = library_costs.part_means([run])
        self.assertIn("| crypto | 4.00× |", means)
        self.assertIn("| tls | 3.00× |", means)

    def test_relative_output_is_absolute_before_the_compiler_changes_directory(self):
        with mock.patch.object(library_costs, "host", return_value={}), \
                mock.patch.object(library_costs, "identity"), \
                mock.patch.object(library_costs, "built_from"), \
                mock.patch.object(library_costs, "parts", return_value=[{"part": "sql"}]), \
                mock.patch.object(library_costs, "build_landin", side_effect=StopIteration) as build, \
                tempfile.TemporaryDirectory(dir=".") as directory:
            args = mock.Mock(output=Path(directory).resolve().relative_to(Path.cwd()), no_calls=True)
            with self.assertRaises(StopIteration):
                library_costs.run_command(args)
            self.assertEqual(build.call_args.args[2], Path(directory).resolve() / "images")

    def test_ranks_each_part_by_its_multiple(self):
        def op(ratio, landin=1e-3):
            return {"stated": "s", "reference": "r", "landin": {"per_rep": landin},
                    "reference_run": None if ratio is None else {"per_rep": landin / ratio},
                    "ratio": ratio}
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine", "parts": {"p": {"operations": {
                   "slow": op(9.0), "fast": op(1.5), "alone": op(None)}}}}
        text = library_costs.report([run])
        rows = [line for line in text.splitlines() if line.startswith("| p | `")]
        self.assertEqual([re.search(r"`([a-z]+)`", row).group(1) for row in rows],
                         ["slow", "fast", "alone"])
        self.assertIn("9.00", rows[0])
        self.assertIn("—", rows[2])
        self.assertNotIn("Landin built", text)

    def test_names_the_level_and_options_the_landin_side_was_built_with(self):
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine", "level": "x86-64-v3",
               "options": ["library_kernels=false"], "parts": {}}
        self.assertIn("Landin built at x86-64-v3 --option=library_kernels=false",
                      library_costs.report([run]))

    def test_names_the_commit_refine_was_built_from(self):
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine dev (0123abcd, dirty)", "parts": {},
               "built_from": {"revision": "0123abcd" * 5, "source_digest": "d",
                              "dirty": True}}
        self.assertIn("built from %s with edits" % ("0123abcd" * 5),
                      library_costs.report([run]))
        run["built_from"] = None
        self.assertNotIn("built from", library_costs.report([run]))

    def test_records_what_refine_says_it_was_built_from(self):
        with mock.patch.object(library_costs.refine_revision, "binary_identity",
                               return_value=("f" * 40, "e" * 64, False)):
            self.assertEqual(library_costs.built_from("refine"),
                             {"revision": "f" * 40, "source_digest": "e" * 64,
                              "dirty": False})

    def test_builds_at_the_level_and_options_asked(self):
        seen = {}

        def compile_(command, **_):
            seen["command"] = command
            return subprocess.CompletedProcess(command, 0, "", "")
        part = {"part": "dense", "fixture": "runtime/measure-library-linalg"}
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.object(library_costs.subprocess, "run", compile_):
            library_costs.build_landin("refine", part, Path(out), "x86-64-v3",
                                       ["library_kernels=false"])
        self.assertIn("--level=x86-64-v3", seen["command"])
        self.assertIn("--option=library_kernels=false", seen["command"])


class Variants(unittest.TestCase):
    def test_a_variant_builds_the_same_source_with_its_compiler_and_flags(self):
        seen = []

        def compile_(command, **_):
            seen.append(command)
            return subprocess.CompletedProcess(command, 0, "", "")
        part = {"part": "numerics", "reference": {
            "source": "numerics.c", "flags": ["-ffp-contract=off"],
            "variants": {"clang": {"compiler": "clang"}, "o3": {"flags": ["-O3"]}}}}
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.object(library_costs.subprocess, "run", compile_), \
                mock.patch.object(library_costs, "identity", return_value="cc 1"):
            plain, _ = library_costs.build_reference(part, Path(out), "gcc", "g++")
            clang, _ = library_costs.build_reference(part, Path(out), "gcc", "g++",
                                                     ("clang", {"compiler": "clang"}))
            o3, _ = library_costs.build_reference(part, Path(out), "gcc", "g++",
                                                  ("o3", {"flags": ["-O3"]}))
        self.assertEqual([plain.name, clang.name, o3.name],
                         ["reference-numerics", "reference-numerics@clang",
                          "reference-numerics@o3"])
        self.assertEqual([command[0] for command in seen], ["gcc", "clang", "gcc"])
        #  -O3 comes after the common -O2, so it is the level the compiler takes.
        self.assertLess(seen[2].index("-O2"), seen[2].index("-O3"))
        self.assertIn("-ffp-contract=off", seen[1])

    def test_second_references_are_one_or_a_list(self):
        self.assertEqual(library_costs.second_references({}), [])
        self.assertEqual(library_costs.second_references({"second_reference": {"name": "a@b"}}),
                         [{"name": "a@b"}])
        self.assertEqual(len(library_costs.second_references(
            {"second_reference": [{"name": "a@b"}, {"name": "a@c"}]})), 2)

    def test_the_report_divides_landin_by_landin_for_against(self):
        def op(landin, against=None):
            found = {"stated": "s", "reference": "r", "landin": {"per_rep": landin},
                     "reference_run": {"per_rep": 1.0}, "ratio": landin}
            if against:
                found["against"] = against
            return found
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 9, "runs": 5,
               "refine": "refine", "parts": {"numerics": {"operations": {
                   "view-crop-read": op(3.0, "slice-crop-read"),
                   "slice-crop-read": op(2.0)}}}}
        text = library_costs.report([run])
        self.assertIn("| numerics | `view-crop-read` | `slice-crop-read` | 1.50 |", text)
        del run["parts"]["numerics"]["operations"]["view-crop-read"]["against"]
        self.assertNotIn("Landin against Landin", library_costs.report([run]))


class SystemCosts(unittest.TestCase):
    def test_a_reps_faults_and_system_share_are_differences_of_medians(self):
        usage = {10: [{"user": 0.9, "system": 0.3, "faults": 120},
                      {"user": 1.0, "system": 0.4, "faults": 130},
                      {"user": 5.0, "system": 0.5, "faults": 900}],
                 0: [{"user": 0.1, "system": 0.1, "faults": 20}] * 3}
        found = library_costs.system_share(usage, 10)
        self.assertEqual(found["faults"], 11.0)
        self.assertAlmostEqual(found["system_share"], 0.3 / 1.2, places=4)

    def test_memory_calls_counts_what_one_rep_adds(self):
        tables = {"10": "    calls syscall\n------\n      52 mmap\n      50 munmap\n"
                        "------\n     102 total\n",
                  "0": "    calls syscall\n------\n       2 mmap\n------\n"
                       "       2 total\n"}

        def traced(image, arguments, core, scratch, env=None, prefix=()):
            Path(prefix[prefix.index("-o") + 1]).write_text(tables[arguments[1]])
            return 0.0, ""
        with tempfile.TemporaryDirectory() as scratch, \
                mock.patch.object(library_costs, "run", traced):
            found = library_costs.memory_calls("strace", Path("image"), "op", 10,
                                               None, Path(scratch))
        self.assertEqual(found, {"mmap": 5.0, "munmap": 5.0, "mremap": 0.0, "brk": 0.0})

    def test_the_report_tables_what_the_system_did(self):
        landin = {"per_rep": 1e-3, "faults": 6.0, "system_share": 0.26,
                  "calls": {"mmap": 5.0, "munmap": 5.0, "mremap": 0.0, "brk": 0.0}}
        reference = {"per_rep": 1e-4, "faults": 0.0, "system_share": 0.0,
                     "calls": {"mmap": 0.0, "munmap": 0.0, "mremap": 0.0, "brk": 0.0}}
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine", "parts": {"text": {"operations": {"regex-compile": {
                   "stated": "s", "reference": "r", "landin": landin,
                   "reference_run": reference, "ratio": 10.0}}}}}
        text = library_costs.report([run])
        self.assertIn("| text | `regex-compile` | 5 | 5 | 0 | 6 | 26% | 0 | 0 | 0 | 0 | 0% |",
                      text)
        del landin["faults"], landin["calls"]
        self.assertNotIn("What the system does", library_costs.report([run]))

class Corpora(unittest.TestCase):
    """corpus_file and the fetch beneath it, offline: a URL the test
    answers, a cache in a temporary directory."""

    PLAIN = b"the of and to a in that was\n" * 64
    URL = "https://example.invalid/corpus/text.bz2"

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.packed = bz2.compress(self.PLAIN)
        self.part = {
            "part": "testpart",
            "files": {"text.bz2": {"url": self.URL,
                                   "sha256": hashlib.sha256(self.packed).hexdigest()}},
            "corpora": {"text": {"file": "text.bz2", "bytes": len(self.PLAIN),
                                 "sha256": hashlib.sha256(self.PLAIN).hexdigest()}}}
        (self.root / "testpart.json").write_text(json.dumps(self.part))
        self.fetches = []
        patches = [mock.patch.object(library_costs, "PARTS", self.root),
                   mock.patch.dict(os.environ, {"LANDIN_INPUTS": str(self.root / "inputs")}),
                   mock.patch.object(benchmarks.urllib.request, "urlopen", self.answer)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.served = self.packed

    def tearDown(self):
        self.directory.cleanup()

    def answer(self, url, timeout=None):
        self.fetches.append(url)
        return io.BytesIO(self.served)

    def test_fetches_decompresses_and_then_reuses_the_cache(self):
        plain = library_costs.corpus_file(self.part, "text")
        self.assertEqual(plain.read_bytes(), self.PLAIN)
        self.assertEqual(library_costs.corpus_file(self.part, "text"), plain)
        self.assertEqual(self.fetches, [self.URL])

    def test_a_corrupted_cached_download_is_fetched_again(self):
        packed = library_costs.corpus_file(self.part, "text").parent / "text.bz2"
        packed.write_bytes(b"not what was pinned")
        (packed.parent / "text").unlink()
        self.assertEqual(library_costs.corpus_file(self.part, "text").read_bytes(), self.PLAIN)
        self.assertEqual(self.fetches, [self.URL, self.URL])

    def test_a_corrupted_cached_file_is_decompressed_again(self):
        plain = library_costs.corpus_file(self.part, "text")
        plain.write_bytes(b"x" * len(self.PLAIN))
        self.assertEqual(library_costs.corpus_file(self.part, "text").read_bytes(), self.PLAIN)
        self.assertEqual(self.fetches, [self.URL])

    def test_a_download_that_differs_from_its_pin_is_refused(self):
        self.served = bz2.compress(b"something else")
        with self.assertRaises(benchmarks.Failure):
            library_costs.corpus_file(self.part, "text")

    def test_a_file_whose_decompression_differs_from_its_pin_is_refused(self):
        self.part["corpora"]["text"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(library_costs.Failure, "decompresses to SHA-256"):
            library_costs.corpus_file(self.part, "text")
        #  Nothing unchecked is left where the next run would take it.
        self.assertFalse((self.root / "inputs/benchmarks/files"
                          / self.part["files"]["text.bz2"]["sha256"] / "text").exists())



class Pictures(unittest.TestCase):
    """picture_inputs and the fetch beneath it, offline: a URL the test
    answers, a cache in a temporary directory and a reference program the
    test stands in for."""

    IMAGE = b"\x89PNG pretend picture"
    URL = "https://example.invalid/pictures/one.png"

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.pixels = b"\x00\x00\x00\x02\x00\x00\x00\x01\x00\x00\x00\x03" + bytes(range(6))
        self.part = {
            "part": "testpart",
            "files": {"one.png": {"url": self.URL,
                                  "sha256": hashlib.sha256(self.IMAGE).hexdigest()}},
            "pictures": {"one": {"file": "one.png",
                                 "rgb_sha256": hashlib.sha256(self.pixels).hexdigest()}}}
        (self.root / "testpart.json").write_text(json.dumps(self.part))
        (self.root / "run").mkdir()
        self.fetches, self.prepared = [], []
        self.served = self.IMAGE
        patches = [mock.patch.object(library_costs, "PARTS", self.root),
                   mock.patch.dict(os.environ, {"LANDIN_INPUTS": str(self.root / "inputs")}),
                   mock.patch.object(benchmarks.urllib.request, "urlopen", self.answer),
                   mock.patch.object(library_costs.subprocess, "run", self.prepare)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def tearDown(self):
        self.directory.cleanup()

    def answer(self, url, timeout=None):
        self.fetches.append(url)
        return io.BytesIO(self.served)

    def prepare(self, command, capture_output, text, env):
        """The reference program's `prepare IMAGE DIR STEM`."""
        _, word, image, made, stem = command
        self.assertEqual(word, "prepare")
        self.assertEqual(env["JSIMD_FORCENONE"], "1")
        self.prepared.append(Path(image).read_bytes())
        (Path(made) / f"{stem}-rgb.raw").write_bytes(self.pixels)
        (Path(made) / f"{stem}-rgb.qoi").write_bytes(b"qoif")
        return subprocess.CompletedProcess(command, 0, "", "")

    def inputs(self):
        return library_costs.picture_inputs(self.part, Path("/bin/reference"), self.root / "run")

    def test_fetches_makes_and_records_every_input_then_reuses_the_cache(self):
        made, recorded = self.inputs()
        self.assertEqual(self.prepared, [self.IMAGE])
        self.assertEqual(recorded, {"one-rgb.qoi": hashlib.sha256(b"qoif").hexdigest(),
                                    "one-rgb.raw": hashlib.sha256(self.pixels).hexdigest()})
        self.inputs()
        self.assertEqual(self.fetches, [self.URL])
        op = {"name": "qoi-decode-rgb", "files": ["{stem}-rgb.qoi", "{stem}-rgb.raw"]}
        self.assertEqual(library_costs.image_files(op, self.part, made),
                         [str(made / "one-rgb.qoi"), str(made / "one-rgb.raw")])
        self.assertEqual(library_costs.image_files({"name": "x"}, self.part, made), [])

    def test_a_download_unlike_its_pin_is_refused(self):
        self.served = b"something else"
        with self.assertRaisesRegex(library_costs.Failure, "not the pinned"):
            self.inputs()
        self.assertEqual(self.prepared, [])

    def test_a_corrupted_cached_download_is_fetched_again(self):
        self.inputs()
        kept = next((self.root / "inputs").rglob("one.png"))
        kept.write_bytes(b"not what was pinned")
        self.inputs()
        self.assertEqual(self.fetches, [self.URL, self.URL])
        self.assertEqual(kept.read_bytes(), self.IMAGE)
        self.assertEqual(self.prepared, [self.IMAGE, self.IMAGE])

    def test_http_refusals_and_network_errors_are_refused_cleanly(self):
        import urllib.error
        refused = urllib.error.HTTPError(self.URL, 404, "Not Found", {}, io.BytesIO())
        self.addCleanup(refused.close)
        for error in (refused, urllib.error.URLError("name resolution failed"),
                      TimeoutError("timed out"), http.client.IncompleteRead(b"")):
            with self.subTest(error=type(error).__name__), \
                    mock.patch.object(benchmarks.urllib.request, "urlopen", side_effect=error):
                with self.assertRaisesRegex(library_costs.Failure, "could not fetch " + self.URL):
                    self.inputs()
        self.assertEqual(self.prepared, [])

    def test_pixels_unlike_their_pin_are_refused(self):
        self.pixels = self.pixels[:-1] + b"\xff"
        with self.assertRaisesRegex(library_costs.Failure, "decodes to pixels"):
            self.inputs()

    def test_libraries_name_packages_not_outputs(self):
        paths = [Path("/nix/store/abc-libjpeg-turbo-3.1.4.1-bin"),
                 Path("/nix/store/def-libjpeg-turbo-3.1.4.1-man"), Path("/nix/store/0-zlib-1.3.2")]
        with mock.patch.object(library_costs, "nix_paths", return_value=paths):
            self.assertEqual(library_costs.libraries({"reference": {"nix": ["a"]}}),
                             ["libjpeg-turbo-3.1.4.1", "zlib-1.3.2"])

    def test_a_part_without_pictures_makes_nothing(self):
        self.assertEqual(library_costs.picture_inputs({"part": "x"}, Path("/r"), self.root),
                         (None, {}))
        with self.assertRaises(library_costs.Failure):
            library_costs.image_files({"name": "y", "files": ["{stem}"]}, {}, None)


class RegexPart(unittest.TestCase):
    """The regex part: strings/regex against the Rust regex crate, RE2 and
    PCRE2 with its JIT off and on, from three programs that must agree."""

    PART = library_costs.parts(["regex"])[0]
    FIXTURE = library_costs.FIXTURES / PART["fixture"]

    def names_in(self, text, start, end):
        block = text[text.index(start):]
        block = block[:block.index(end)]
        return re.findall(r'"([a-z0-9-]+)"', block)

    def test_three_programs_list_the_operations_in_the_part_order(self):
        order = [op["name"] for op in self.PART["operations"]]
        landin = (self.FIXTURE / "main.ldn").read_text()
        rust = (library_costs.PARTS / "regex.rs").read_text()
        c = (library_costs.PARTS / "regex.cc").read_text()
        self.assertEqual(self.names_in(landin, "names: [19]utf8 = [", "\n]"), order)
        self.assertEqual(self.names_in(rust, "const NAMES", "];"), order)
        self.assertEqual(self.names_in(c, "static const char *operations[", "};"), order)
        for op in self.PART["operations"]:
            seconds = library_costs.second_references(op)
            self.assertEqual([second["name"] for second in seconds],
                             [op["name"] + "@re2", op["name"] + "@pcre2",
                              op["name"] + "@pcre2-jit"])
            self.assertTrue(all(second["program"] == "c" for second in seconds))
            self.assertTrue(all(second["compare"] == "exact" for second in seconds))
            self.assertEqual(op["compare"], "exact")
        self.assertIn('"@re2", "@pcre2", "@pcre2-jit"', c)

    def test_its_oracle_has_a_line_for_every_operation(self):
        lines = (self.FIXTURE / "output.txt").read_text().splitlines()
        self.assertEqual([line.split()[0] for line in lines],
                         [op["name"] for op in self.PART["operations"]])
        self.assertTrue(all(line.split()[1].isdigit() for line in lines))

    def test_the_shared_operations_time_the_text_parts_inputs(self):
        """The seven regex operations it shares with the text part search the
        same input; this part folds every match's place where that part
        folds a count, so their checksums differ by design."""
        text = {op["name"]: op for op in library_costs.parts(["text"])[0]["operations"]}
        shared = [op for op in self.PART["operations"] if op["name"].startswith("regex-")]
        self.assertEqual([op["name"] for op in shared],
                         ["regex-compile", "regex-variants", "regex-ip", "regex-captures",
                          "regex-level", "regex-replace", "regex-script"])
        def search(stated):
            # The input, without what a walk folds of it.
            return stated.split(", summing")[0].split(", folding")[0]
        for op in shared:
            self.assertEqual(search(op["stated"]), search(text[op["name"]]["stated"]),
                             op["name"])
            self.assertEqual(op["module"], "strings/regex")

    def test_landin_and_rust_search_the_same_patterns(self):
        def literals(text, start, end):
            block = text[text.index(start):]
            return re.findall(r'"((?:[^"\\]|\\.)*)"', block[:block.index(end)])
        landin = (self.FIXTURE / "main.ldn").read_text()
        rust = (library_costs.PARTS / "regex.rs").read_text()
        landin_patterns = [p.replace("\\\\", "\\") for p in
                           literals(landin, "rebar_patterns: [", "]\n")]
        rust_block = rust[rust.index("const REBAR_PATTERNS"):]
        rust_block = rust_block[:rust_block.index("];")]
        rust_patterns = [m.group(1) or m.group(2) for m in
                         re.finditer(r'r"([^"]*)"|(?<!r)"([^"]*)"', rust_block)]
        self.assertEqual(len(landin_patterns), 11)
        self.assertEqual(landin_patterns, rust_patterns)

    def test_its_fixture_is_outside_the_gate_tree(self):
        resolved = self.FIXTURE.resolve()
        self.assertTrue(resolved.is_relative_to(library_costs.PARTS / "runtime"))
        self.assertFalse(resolved.is_relative_to(library_costs.FIXTURES.resolve()))
        meta = (self.FIXTURE / "fixture.meta").read_text()
        self.assertIn("run_expect: output.txt", meta)


class FurtherReferences(unittest.TestCase):
    def test_second_references_are_one_or_a_list(self):
        one = {"name": "a@b"}
        self.assertEqual(library_costs.second_references({"second_reference": one}), [one])
        self.assertEqual(library_costs.second_references({"second_reference": [one, one]}),
                         [one, one])
        self.assertEqual(library_costs.second_references({}), [])

    def test_a_cargo_manifest_pins_exact_versions_with_or_without_defaults(self):
        spec = {"cargo": {"regex": "1.13.2"}}
        full = library_costs.cargo_manifest(spec, library_costs.CARGO_SPEED)
        self.assertIn('regex = "=1.13.2"\n', full)
        self.assertIn("[profile.release]\nopt-level = 3\ncodegen-units = 1\n", full)
        lean = library_costs.cargo_manifest(spec, library_costs.CARGO_SIZE, False)
        self.assertIn('regex = { version = "=1.13.2", default-features = false,'
                      ' features = ["std"] }', lean)
        self.assertIn('opt-level = "s"', lean)
        self.assertIn('panic = "abort"', lean)

    def test_a_rust_reference_is_built_locked_from_its_pinned_lock(self):
        seen = {}

        def cargo(command, **kwargs):
            seen["command"], seen["env"] = command, kwargs["env"]
            crate = Path(command[command.index("--manifest-path") + 1]).parent
            seen["lock"] = (crate / "Cargo.lock").read_text()
            seen["manifest"] = (crate / "Cargo.toml").read_text()
            target = Path(command[command.index("--target-dir") + 1]) / "release"
            target.mkdir(parents=True)
            (target / "program").write_text("built")
            return subprocess.CompletedProcess(command, 0, "", "")
        part = library_costs.parts(["regex"])[0]
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.object(library_costs, "nix_paths", return_value=[]), \
                mock.patch.object(library_costs, "identity", return_value="rustc 1"), \
                mock.patch.object(library_costs.subprocess, "run", cargo):
            image, compiler = library_costs.build_reference(part, Path(out), "gcc", "g++")
            self.assertEqual(image.read_text(), "built")
        self.assertIn("--locked", seen["command"])
        self.assertEqual(seen["lock"], (library_costs.PARTS / "regex.lock").read_text())
        self.assertIn('regex = "=1.13.2"', seen["manifest"])
        self.assertEqual(seen["env"]["RUSTFLAGS"], "-C target-cpu=native")
        self.assertTrue(seen["env"]["CARGO_HOME"].endswith("cargo"))
        self.assertEqual(compiler, "rustc 1; regex 1.13.2")
        self.assertIn('name = "regex"\nversion = "1.13.2"', seen["lock"])

    def test_references_must_agree_with_landin_at_the_small_size(self):
        part = {"operations": [
            {"name": "a", "compare": "exact",
             "second_reference": [{"name": "a@c", "compare": "exact"},
                                  {"name": "a@d", "compare": "none"}]},
            {"name": "b", "compare": "exact"}]}
        landin = "a 1\nb 2\n"
        self.assertEqual(library_costs.small_disagreements(
            part, landin, ["a 1\nb 2\n", "a@c 1\n"]), [])
        self.assertEqual(library_costs.small_disagreements(
            part, landin, ["a 1\nb 3\n", "a@c 1\na@c 1\n"]),
            ["a@c: 2 lines at the small size", "b: 3 at the small size, Landin 2"])
        self.assertEqual(library_costs.small_disagreements(part, landin, ["a 1\n"]),
                         ["a@c: 0 lines at the small size", "b: 0 lines at the small size"])

    def test_a_pattern_alternation_stays_in_its_table_cell(self):
        figure = {"stated": "count 'a|b'", "reference": "x|y", "ratio": 2.0,
                  "landin": {"per_rep": 1e-3}, "reference_run": {"per_rep": 5e-4}}
        run = {"host": {"cpu": "cpu", "system": "Linux"}, "core": 3, "runs": 5,
               "refine": "refine", "parts": {"regex": {"operations": {"op": figure}}}}
        row = next(line for line in library_costs.report([run]).splitlines()
                   if line.startswith("| regex | `op`"))
        self.assertIn("count 'a\\|b'", row)
        self.assertEqual(row.replace("\\|", "").count("|"), 8)

    PART = {"part": "p", "fixture": "runtime/x", "small_agree": True,
            "reference": {"source": "p.rs", "language": "rust", "env": {}},
            "references": {"c": {"source": "p.cc", "language": "c++"}},
            "operations": [{"name": "op", "compare": "exact", "reference": "rust",
                            "second_reference": [{"name": "op@c", "program": "c",
                                                  "compare": "exact", "reference": "c"}]}]}

    def run_part(self, small: dict, out: str) -> tuple[list, int]:
        """run_command over PART, every program printing SMALL[its image's
        name] when run without arguments; what it timed and its status."""
        timed = []

        def cost(image, operation, reps, runs, core, scratch, env=None, files=()):
            timed.append((image.name, operation))
            return 2.0, 1.0, f"{operation} 7\n", {}

        def run(image, arguments, *rest, **named):
            return 0.0, small[image.name] if not arguments else ""
        args = mock.Mock(only=[], reps=3, runs=1, seconds=0.3, core=None, no_calls=True,
                         level=None, option=[], cc="gcc", cxx="g++", part=["p"], output=out)
        meta = mock.Mock(run_expected=mock.Mock(return_value=None))
        with mock.patch.object(library_costs, "parts", return_value=[self.PART]), \
                mock.patch.object(library_costs, "host",
                                  return_value={"cpu": "c", "system": "s"}), \
                mock.patch.object(library_costs, "identity", return_value="cc 1"), \
                mock.patch.object(library_costs, "built_from", return_value=None), \
                mock.patch.object(library_costs, "build_landin",
                                  side_effect=lambda r, p, o, *a: o / "landin"), \
                mock.patch.object(library_costs, "build_reference",
                                  side_effect=lambda p, o, *a: (o / ("ref-" + p["part"]),
                                                                "x")), \
                mock.patch.object(library_costs.fixture_meta, "read", return_value=meta), \
                mock.patch.object(library_costs, "run", run), \
                mock.patch.object(library_costs, "image_size", return_value={}), \
                mock.patch.object(library_costs, "cost", cost), \
                contextlib.redirect_stdout(io.StringIO()):
            return timed, library_costs.run_command(args)

    def test_a_second_reference_runs_the_program_it_names(self):
        small = {"landin": "op 5\n", "ref-p": "op 5\n", "ref-p-c": "op@c 5\n"}
        with tempfile.TemporaryDirectory() as out:
            timed, status = self.run_part(small, out)
            results = json.loads((Path(out) / "results.json").read_text())
        self.assertEqual(status, 0)
        self.assertEqual(timed, [("landin", "op"), ("ref-p", "op"), ("ref-p-c", "op@c")])
        self.assertEqual(results["parts"]["p"]["operations"]["op@c"]["agree"], True)
        self.assertEqual(results["parts"]["p"]["further_references"], {"c": "cc 1"})

    def test_a_reference_wrong_only_at_the_small_size_stops_the_run(self):
        small = {"landin": "op 5\n", "ref-p": "op 5\n", "ref-p-c": "op@c 6\n"}
        with tempfile.TemporaryDirectory() as out:
            with self.assertRaisesRegex(library_costs.Failure, "op@c: 6 at the small size"):
                self.run_part(small, out)


if __name__ == "__main__":
    unittest.main()
