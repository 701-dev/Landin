#!/usr/bin/env python3
"""The links check tells a wrong link from a host briefly down (D4397).

A fake lychee writes each pass's JSON report: a 503 burst that clears
passes, a 404 is broken and fails, a 5xx that never clears names its host
as not reached without failing, and a link that turns from 5xx to 404 is
broken.  The workflow runs lychee through the check.
"""
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("links_check", ROOT / "scripts/links_check.py")
links = importlib.util.module_from_spec(spec)
spec.loader.exec_module(links)


def entry(url, code=None, text=""):
    return {"url": url, "status": {"code": code, "text": text or "Rejected status code: %s" % code}}


class FakeLychee:
    """Each call writes the next of PASSES, {url: (code, text)} failing, as
    lychee's report, the URLs under README.md, and keeps its command."""
    def __init__(self, passes):
        self.passes, self.commands = list(passes), []

    def __call__(self, command, check):
        self.commands.append(command)
        output = Path(command[command.index("--output") + 1])
        failing = self.passes.pop(0)
        errors = [entry(url, code, text) for url, (code, text) in failing.items() if code]
        timeouts = [entry(url, None, text) for url, (code, text) in failing.items() if not code]
        output.write_text(json.dumps({"error_map": {"README.md": errors} if errors else {},
                                      "timeout_map": {"README.md": timeouts} if timeouts else {}}))


class Check(unittest.TestCase):
    def check(self, passes):
        lychee = FakeLychee(passes)
        with tempfile.TemporaryDirectory() as scratch:
            result = links.check(["lychee", "--config", "lychee.toml", "--files-from", "in.txt"],
                                 waits=(60, 240), runner=lychee, sleep=lambda seconds: None,
                                 scratch=scratch)
        return result, lychee.commands

    def test_a_burst_of_503_that_clears_passes(self):
        burst = {"https://github.com/espressif/esp-idf/blob/x": (503, ""),
                 "https://github.com/raspberrypi/pico-sdk/blob/y": (503, "")}
        (broken, unreachable), commands = self.check([burst, {}])
        self.assertEqual((broken, unreachable), ([], []))
        #  The later pass asks for the two links alone.
        self.assertNotIn("--files-from", commands[1])
        self.assertTrue(commands[1][-1].endswith("pass-1.md"))

    def test_a_wrong_link_is_broken_at_once(self):
        (broken, unreachable), commands = self.check([{"https://example.org/gone": (404, "")}])
        self.assertEqual([url for _, url, _ in broken], ["https://example.org/gone"])
        self.assertEqual((unreachable, len(commands)), ([], 1))

    def test_a_host_down_through_every_wait_is_named_and_not_failed(self):
        down = {"https://down.example.org/x/y": (None, "Timeout")}
        (broken, unreachable), commands = self.check([down, down, down])
        self.assertEqual(broken, [])
        self.assertEqual([url for _, url, _ in unreachable], ["https://down.example.org/x/y"])
        self.assertEqual(len(commands), 3)
        out = io.StringIO()
        links.report(broken, unreachable, (60, 240), out)
        self.assertIn("::warning title=Host not reached::down.example.org: 1 links", out.getvalue())
        self.assertNotIn("::error", out.getvalue())

    def test_a_link_that_turns_to_404_is_broken(self):
        url = "https://example.org/moved"
        (broken, unreachable), _ = self.check([{url: (502, "")}, {url: (404, "")}])
        self.assertEqual([found for _, found, _ in broken], [url])
        self.assertEqual(unreachable, [])

    def test_the_workflow_runs_lychee_through_the_check(self):
        workflow = (ROOT / ".github/workflows/links.yml").read_text()
        self.assertIn("python3 scripts/links_check.py --\n          lychee --config lychee.toml",
                      workflow)


if __name__ == "__main__":
    unittest.main()
