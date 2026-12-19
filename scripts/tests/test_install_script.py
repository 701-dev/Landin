"""install.sh installs the archive a release publishes, and refuses the rest.

The gate runs scripts/install_check.py against its packaged compiler on
each host a release serves.  Here the same cases run against a stand-in
archive, whose bin/refine prints the first program's output and a
version, so the
script's own logic is held on every scripts job; and the names the script
downloads are held to the ones the release workflow publishes.
"""
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import install_check  # noqa: E402

STAND_IN = """#!/bin/sh
[ "$1" = version ] && echo 'refine 0.0.0' && exit 0
[ "$1 $2" = "run main.ldn" ] || exit 2
[ -d "$(dirname "$0")/../lib/landin/core" ] || exit 3
cat <<'EOF'
%s
EOF
"""


def stand_in_archive(path):
    printed = (install_check.FIRST_PROGRAM / "output.txt").read_text()
    with tarfile.open(path, "w:gz") as archive:
        for name, data, mode in (
                ("bin/refine",
                 (STAND_IN % printed.rstrip("\n")).encode(), 0o755),
                ("lib/landin/core/io.ldn", b"", 0o644),
                ("libexec/landin/.keep", b"", 0o644)):
            member = tarfile.TarInfo(name)
            member.size = len(data)
            member.mode = mode
            archive.addfile(member, io.BytesIO(data))


class Installs(unittest.TestCase):
    def test_every_case_against_a_stand_in_archive(self):
        with TemporaryDirectory() as scratch:
            archive = Path(scratch) / "landin.tar.gz"
            stand_in_archive(archive)
            #  As the host's own archive where a release serves the host,
            #  so the script also runs the refine it unpacked; elsewhere
            #  as Linux x86-64's, which it installs without running.
            #  The dynamic archive's case runs for a Linux one alone.
            try:
                named = install_check.host_platform()
                platform, cases = None, 12 + named.endswith("-linux")
            except SystemExit:
                platform, cases = "x86_64-linux", 11
            passed, failures = install_check.run_checks(
                archive, Path(scratch) / "work", "0.0.0",
                platform=platform)
            self.assertEqual(failures, [])
            self.assertEqual(passed, cases)


class Names(unittest.TestCase):
    def test_the_script_names_what_the_release_workflow_publishes(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text()
        build = workflow.split("\n  build:\n", 1)[1].split("\n  user-image:", 1)[0]
        platforms = re.findall(r"^ +platform: (\S+)$", build, re.M)
        self.assertEqual(len(platforms), 3)
        #  The FreeBSD archive, from its own job's guest.
        freebsd = workflow.split("\n  freebsd:\n", 1)[1].split("\n  publish:", 1)[0]
        self.assertIn("name: archive-x86_64-freebsd", freebsd)
        platforms.append("x86_64-freebsd")
        self.assertIn('asset="landin-$version-${{ matrix.platform }}.tar.gz"',
                      workflow)
        self.assertIn('asset="landin-$version-${{ matrix.platform }}'
                      '-dynamic.tar.gz"', workflow)
        self.assertIn('> "$file.sha256"', workflow)
        listed = subprocess.run(
            ["sh", str(install_check.SCRIPT), "--list", "--version", "1.2.3"],
            capture_output=True, text=True, check=True).stdout.split()
        #  Each Linux platform's dynamic archive beside its static one.
        self.assertEqual(listed, [
            name for one in platforms
            for suffix in ([""] + ["-dynamic"] * one.endswith("-linux"))
            for name in ("landin-1.2.3-%s%s.tar.gz" % (one, suffix),
                         "landin-1.2.3-%s%s.tar.gz.sha256" % (one, suffix))])

    def test_options_it_refuses(self):
        for argv, said in ((["--platform", "aarch64-freebsd"],
                            "no release archive is named for"),
                           (["--platform", "x86_64-freebsd", "--variant",
                             "static", "--list"], "FreeBSD has one"),
                           (["--version", "1.x", "--list"],
                            "is not a release version"),
                           (["--variant", "shared", "--list"],
                            "--variant is static or dynamic"),
                           (["--platform", "aarch64-darwin", "--variant",
                             "dynamic", "--list"], "macOS has one"),
                           (["--frobnicate"], "unknown option")):
            ran = subprocess.run(["sh", str(install_check.SCRIPT)] + argv,
                                 capture_output=True, text=True,
                                 env={"PATH": os.environ["PATH"]})
            self.assertEqual(ran.returncode, 1, argv)
            self.assertIn(said, ran.stderr, argv)

    def test_the_macos_minimum_is_stated_and_checked(self):
        """install.sh's macos_minimum is the minos the release workflow
        holds the macOS archive to, and the one the installing guides
        and the inventory state."""
        minimum = install_check.macos_minimum()
        workflow = (ROOT / ".github/workflows/release.yml").read_text()
        self.assertIn("sed -n 's/^macos_minimum=//p' install.sh", workflow)
        self.assertIn("vtool -show-build", workflow)
        for name in ("README.md", "docs/install.md", "docs/capabilities.md"):
            text = " ".join((ROOT / name).read_text().split())
            self.assertIn("macOS %d or later" % minimum, text, name)

    def test_help_prints_the_options(self):
        ran = subprocess.run(["sh", str(install_check.SCRIPT), "--help"],
                             capture_output=True, text=True, check=True)
        self.assertIn("--version VERSION", ran.stdout)
        self.assertIn("LANDIN_RELEASES", ran.stdout)

    def test_piped_help_names_every_option(self):
        #  Run from a pipe the script cannot read its own text, so it
        #  prints the one-line usage, which names each option.
        with open(install_check.SCRIPT) as script:
            ran = subprocess.run(["sh", "-s", "--", "--help"], stdin=script,
                                 capture_output=True, text=True, check=True)
        for option in ("--version", "--dir", "--platform", "--variant",
                       "--list"):
            self.assertIn(option, ran.stdout)


if __name__ == "__main__":
    unittest.main()
