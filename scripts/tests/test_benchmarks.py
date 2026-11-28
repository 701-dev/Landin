"""benchmarks.py's tables, its pinned C sources and its report."""

import hashlib
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import benchmarks  # noqa: E402


class Tables(unittest.TestCase):
    def test_performance_programs_are_the_ten_with_c(self):
        chosen = benchmarks.programs("performance", [])
        self.assertEqual(sorted(entry["name"] for entry in chosen),
                         sorted(["fannkuch-redux", "mandelbrot", "fasta",
                                 "reverse-complement", "binary-trees", "n-body",
                                 "spectral-norm", "k-nucleotide", "pidigits",
                                 "regex-redux"]))
        self.assertTrue(all("C" in entry["sources"] for entry in chosen))
        for entry in chosen:
            self.assertTrue((benchmarks.FIXTURES / entry["fixture"]).is_dir(), entry)

    def test_every_source_names_a_language_and_its_pins(self):
        table = benchmarks.table()
        for entry in table["programs"]:
            for label, pin in entry["sources"].items():
                self.assertIn(label, table["languages"], entry["name"])
                self.assertRegex(pin["sha256"], "^[0-9a-f]{64}$")
                self.assertTrue(pin["member"].endswith(
                    "." + pin["member"].rsplit(".", 1)[-1]), pin)
                for library in pin.get("libraries", []):
                    self.assertIn(library, table["libraries"])
                    self.assertIn(library, table["languages"][label].get("libraries", []))
                for name in pin.get("files", []):
                    self.assertIn(name, table["files"])
                if "cargo" in pin:
                    lock = (benchmarks.TABLE.parent / "benchmarks-cargo"
                            / (pin["member"].split("/")[-1] + ".lock"))
                    text = lock.read_text()
                    for crate, version in pin["cargo"].items():
                        self.assertIn(f'name = "{crate}"\nversion = "{version}"', text)
                    self.assertIn("checksum = ", text)

    def test_timing_programs_follow_the_workloads(self):
        chosen = {entry["name"]: entry for entry in benchmarks.programs("timing", [])}
        self.assertIn("fibre", chosen)
        self.assertNotIn("sources", chosen["fibre"])
        self.assertIn("C", chosen["fasta"]["sources"])
        self.assertIn("stdin_repeat", chosen["reverse-complement"])

    def test_an_unknown_name_is_refused(self):
        with self.assertRaisesRegex(benchmarks.Failure, "no program named nbody"):
            benchmarks.programs("performance", ["nbody"])
        with self.assertRaisesRegex(benchmarks.Failure, "no language named Zig"):
            benchmarks.languages(["Zig"])


class Sources(unittest.TestCase):
    def archive(self, where: Path, members: dict) -> Path:
        path = where / "sources.zip"
        with zipfile.ZipFile(path, "w") as bundle:
            for name, data in members.items():
                bundle.writestr(name, data)
        return path

    def test_a_member_is_taken_only_with_its_pinned_digest(self):
        data = b"int main(void) { return 0; }\n"
        entry = {"name": "fasta", "sources": {"C": {
            "member": "fasta/fasta.gcc-2.gcc", "sha256": hashlib.sha256(data).hexdigest()}}}
        with tempfile.TemporaryDirectory() as scratch, \
                mock.patch.dict("os.environ", {"LANDIN_INPUTS": scratch}):
            archive = self.archive(Path(scratch), {"fasta/fasta.gcc-2.gcc": data})
            found = benchmarks.sources([entry], ["C"], archive)
            self.assertEqual(found[("fasta", "C")].read_bytes(), data)
            pin = entry["sources"]["C"]
            changed = dict(entry, sources={"C": dict(pin, sha256="0" * 64)})
            with self.assertRaisesRegex(benchmarks.Failure, "not the pinned"):
                benchmarks.sources([changed], ["C"], archive)
            missing = dict(entry, sources={"C": dict(pin, member="fasta/fasta.gcc-9.gcc",
                                                        sha256="1" * 64)})
            with self.assertRaisesRegex(benchmarks.Failure, "changed its programs"):
                benchmarks.sources([missing], ["C"], archive)
            self.assertEqual(benchmarks.sources([entry], ["Go"], archive), {})


class Report(unittest.TestCase):
    def test_multiples_and_the_geometric_mean(self):
        results = {
            "size": "performance", "runs": 3, "core": 5,
            "host": {"cpu": "a processor", "system": "Linux"},
            "versions": {"new": "refine dev", "C": "gcc"},
            "implementations": ["new", "C"],
            "programs": [{"name": "a", "args": ["12"]},
                         {"name": "b", "stdin_from": {"program": "a", "args": ["2500"]},
                          "sources": {"C": {"number": 5}}}],
            "languages": {"C": {"kind": "c"}},
            "load_before": [1.0, 1.0, 1.0], "load_after": [2.0, 2.0, 2.0],
            "time": {"new": {"a": 2.0, "b": 8.0}, "C": {"a": 1.0, "b": 2.0}},
            "max_rss_kb": {"new": {"a": 2048, "b": None}, "C": {"a": 1024, "b": 1024}},
            "allocated": {"new": {"a": 1000, "b": 2000}, "C": {"a": 10, "b": 20}},
            "text": {"new": {"a": 500, "b": 600}, "C": {"a": 5, "b": 6}},
            "compile": {"new": {"a": 0.3, "b": 0.4}, "C": {"a": 0.1, "b": 0.1}},
        }
        text = benchmarks.report(results)
        self.assertIn("| | a 12 | b, a 2,500's output | geometric mean |", text)
        self.assertIn("| new | 2 (2.00) | 8 (4.00) | 2.83 |", text)
        self.assertIn("| C | — | #5 |", text)
        results["timed_out"] = {"new": {"b": 900}}
        del results["time"]["new"]["b"]
        self.assertIn("| new | 2 (2.00) | over 900 | 2.00 |", benchmarks.report(results))
        self.assertIn("| new | 2.0 | — |", text)
        self.assertIn("| new | 1,000 | 2,000 |", text)


if __name__ == "__main__":
    unittest.main()
