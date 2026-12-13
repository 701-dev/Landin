#!/usr/bin/env python3
"""scripts/release.py against a throwaway repository and a stand-in `gh`,
and release.yml's publishing job held to what D1337 settled.

The stand-in keeps one release in a JSON file and does what the real
command does with it, as far as release.py asks: view, create, upload,
delete-asset and edit.  It can be told to fail an upload part-way, which is
the case the draft exists for.  What the real `gh` and GitHub do is not
shown here; the order of the requests, and what a reader of the releases
page could see between them, is.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from temporary_git import environment   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import release  # noqa: E402

GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
state_path = Path(os.environ["FAKE_GH_STATE"])
state = json.loads(state_path.read_text())
state["calls"].append(sys.argv[1:])
assert sys.argv[1] == "release", sys.argv
verb, tag = sys.argv[2], sys.argv[3]
found = state["release"]


def done(status=0, said="", error=""):
    #  What a reader of the releases page could see after this request.
    public = [] if found is None or found["draft"] else sorted(found["assets"])
    state["seen"].append(public)
    state_path.write_text(json.dumps(state))
    sys.stdout.write(said)
    sys.stderr.write(error)
    sys.exit(status)


if verb == "view":
    if found is None or found["tag"] != tag:
        done(1, error="release not found\n")
    done(0, json.dumps(dict(isDraft=found["draft"],
                            assets=[dict(name=n) for n in found["assets"]])))
if verb == "create":
    assert found is None and "--verify-tag" in sys.argv
    found = state["release"] = dict(tag=tag, draft="--draft" in sys.argv, assets=[])
    done()
if verb == "upload":
    for index, path in enumerate(sys.argv[4:]):
        if state["fail_upload_after"] is not None and index >= state["fail_upload_after"]:
            state["fail_upload_after"] = None
            done(1, error="HTTP 502\n")
        name = os.path.basename(path)
        assert name not in found["assets"], "an asset of this name exists"
        found["assets"].append(name)
    done()
if verb == "delete-asset":
    found["assets"].remove(sys.argv[4])
    done()
if verb == "edit":
    assert "--draft=false" in sys.argv
    found["draft"] = False
    done()
raise SystemExit("the stand-in gh does not know " + verb)
'''


class Publish(unittest.TestCase):
    NAMES = ["landin-0.0.0-aarch64-linux.tar.gz", "landin-0.0.0-aarch64-linux.tar.gz.sha256",
             "landin-0.0.0-x86_64-linux.tar.gz", "landin-0.0.0-x86_64-linux.tar.gz.sha256"]

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        tools = self.root / "bin"
        tools.mkdir()
        (tools / "gh").write_text(GH.replace("#!/usr/bin/env python3", "#!" + sys.executable))
        (tools / "gh").chmod(0o755)
        self.assets = self.root / "release-assets"
        self.assets.mkdir()
        for name in self.NAMES:
            (self.assets / name).write_text(name)
        self.state = self.root / "state.json"
        self.write(dict(release=None, calls=[], seen=[], fail_upload_after=None))
        saved = {key: os.environ.get(key) for key in ("PATH", "FAKE_GH_STATE")}
        os.environ["PATH"] = "%s%s%s" % (tools, os.pathsep, os.environ["PATH"])
        os.environ["FAKE_GH_STATE"] = str(self.state)
        self.addCleanup(lambda: [os.environ.pop(key) if value is None
                                 else os.environ.__setitem__(key, value)
                                 for key, value in saved.items()])

    def write(self, state):
        self.state.write_text(json.dumps(state))

    def read(self):
        return json.loads(self.state.read_text())

    def run_publish(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(said):
            status = release.main(["release.py", "publish", "v0.0.0", str(self.assets)])
        return status, said.getvalue()

    def test_a_release_is_public_only_once_it_holds_every_file(self):
        status, said = self.run_publish()
        self.assertEqual(status, 0, said)
        state = self.read()
        self.assertEqual(state["release"], dict(tag="v0.0.0", draft=False, assets=self.NAMES))
        # At no request was a part of the release public.
        self.assertEqual({tuple(seen) for seen in state["seen"]}, {(), tuple(self.NAMES)})
        self.assertEqual([call[1] for call in state["calls"]],
                         ["view", "create", "upload", "view", "edit"])

    def test_an_upload_that_stops_leaves_a_draft_the_next_run_completes(self):
        state = self.read()
        state["fail_upload_after"] = 2
        self.write(state)
        status, said = self.run_publish()
        self.assertEqual(status, 1)
        self.assertIn("gh release upload v0.0.0 failed", said)
        state = self.read()
        self.assertEqual((state["release"]["draft"], state["release"]["assets"]),
                         (True, self.NAMES[:2]))
        self.assertEqual({tuple(seen) for seen in state["seen"]}, {()})
        # The same command again: the draft's files are not this build's.
        status, said = self.run_publish()
        self.assertEqual(status, 0, said)
        state = self.read()
        self.assertEqual(state["release"], dict(tag="v0.0.0", draft=False, assets=self.NAMES))
        self.assertEqual({tuple(seen) for seen in state["seen"]}, {(), tuple(self.NAMES)})

    def test_the_release_says_how_to_check_an_archive_s_attestation(self):
        status, said = self.run_publish()
        self.assertEqual(status, 0, said)
        create = self.read()["calls"][1]
        text = create[create.index("--notes") + 1]
        self.assertIn("gh attestation verify FILE --repo %s" % release.repository(), text)
        self.assertIn("--signer-workflow %s/.github/workflows/release.yml"
                      % release.repository(), text)
        self.assertIn("--source-ref refs/tags/v0.0.0", text)

    def test_a_published_release_never_has_a_file_replaced(self):
        state = self.read()
        state["release"] = dict(tag="v0.0.0", draft=False, assets=[self.NAMES[0]])
        self.write(state)
        status, said = self.run_publish()
        self.assertEqual(status, 1)
        self.assertIn("already publishes %s; refusing to replace it" % self.NAMES[0], said)
        self.assertEqual(self.read()["release"]["assets"], [self.NAMES[0]])
        self.assertEqual([call[1] for call in self.read()["calls"]], ["view"])

    def test_a_published_release_without_these_files_receives_them(self):
        state = self.read()
        state["release"] = dict(tag="v0.0.0", draft=False, assets=["notes.txt"])
        self.write(state)
        status, said = self.run_publish()
        self.assertEqual(status, 0, said)
        self.assertEqual(self.read()["release"]["assets"], ["notes.txt"] + self.NAMES)

    def test_nothing_to_publish_is_refused(self):
        for path in self.assets.iterdir():
            path.unlink()
        status, said = self.run_publish()
        self.assertEqual(status, 1)
        self.assertIn("holds no file to publish", said)
        self.assertEqual(self.read()["calls"], [])


class Ref(unittest.TestCase):
    """A run publishes only the tag it runs on, as the environment requires."""

    def refused(self, tag, ref):
        said = io.StringIO()
        saved = os.environ.get("GITHUB_REF")
        os.environ["GITHUB_REF"] = ref
        try:
            with contextlib.redirect_stderr(said):
                status = release.main(["release.py", "ref", tag])
        finally:
            if saved is None:
                os.environ.pop("GITHUB_REF")
            else:
                os.environ["GITHUB_REF"] = saved
        return status, said.getvalue()

    def test_a_run_on_its_tag_may_publish_it(self):
        self.assertEqual(self.refused("v0.3.0", "refs/tags/v0.3.0"), (0, ""))

    def test_a_dispatch_on_a_branch_is_refused_before_the_builds(self):
        status, said = self.refused("v0.3.0", "refs/heads/main")
        self.assertEqual(status, 1)
        self.assertIn("dispatch it with --ref v0.3.0", said)
        status, said = self.refused("v0.3.0", "refs/tags/v0.2.9")
        self.assertEqual(status, 1)

    def test_a_tag_the_environment_does_not_deploy_from_is_refused(self):
        status, said = self.refused("0.3.0", "refs/tags/0.3.0")
        self.assertEqual(status, 1)
        self.assertIn("is not a v* tag", said)


class Workflow(unittest.TestCase):
    """release.yml's jobs, read as text: only the publishing job writes,
    waits in the `release` environment and may sign, and it attests every
    archive before it publishes any."""

    def setUp(self):
        text = (ROOT / ".github/workflows/release.yml").read_text()
        self.head, jobs = re.split(r"^jobs:\n", text, flags=re.M)
        self.jobs = dict(re.findall(r"^  ([\w-]+):\n((?:(?:    .*)?\n)*)", jobs, flags=re.M))
        self.assertEqual(sorted(self.jobs), ["build", "contributor-image", "freebsd",
                                             "gated", "images", "publish",
                                             "user-image"])

    def test_only_the_publishing_job_writes_or_signs(self):
        grants = ("contents: write", "id-token: write", "attestations: write")
        for grant in grants:
            self.assertNotIn(grant, self.head)
        publish = self.jobs["publish"]
        self.assertRegex(publish, r"\n    environment: release\n")
        for grant in grants + ("packages: write",):
            self.assertIn("\n      %s\n" % grant, publish)
        for name in ("gated", "build", "freebsd", "user-image", "contributor-image",
                     "images"):
            for grant in grants + ("packages: write",):
                self.assertNotIn(grant, self.jobs[name], name)
            self.assertNotIn("environment:", self.jobs[name], name)

    def test_every_archive_is_attested_before_the_release_is_published(self):
        publish = self.jobs["publish"]
        attest = re.search(r"uses: actions/attest-build-provenance@([0-9a-f]{40}) # v\S+\n"
                           r"        with:\n          subject-path: release-assets/\*\.tar\.gz\n",
                           publish)
        self.assertIsNotNone(attest, publish)
        self.assertLess(attest.start(), publish.index("scripts/release.py publish"))

    def test_a_rehearsal_publishes_nothing(self):
        #  The publishing job, and with it every push, is skipped on a
        #  rehearsal; the release's assets are the archives alone, never
        #  the images kept beside them; the image lists are pushed into a
        #  layout on the runner before the approval.
        publish = self.jobs["publish"]
        self.assertIn("\n    if: ${{ !inputs.rehearse }}\n", publish)
        self.assertIn("pattern: archive-*\n", publish)
        self.assertIn("--layout", self.jobs["images"])
        self.assertNotIn("--layout", publish)

    def test_the_images_are_pushed_after_the_release_is_public(self):
        publish = self.jobs["publish"]
        self.assertLess(publish.index("scripts/release.py publish"),
                        publish.index("scripts/container_image.py publish"))
        self.assertEqual(publish.count("push-to-registry: true"), 2)

    def test_the_freebsd_archive_is_built_after_the_tag_and_published_with_the_rest(self):
        #  Built in a FreeBSD guest by the gate's own lane, named for the
        #  publishing job's archive-* pattern, and waited for by it.
        freebsd = self.jobs["freebsd"]
        self.assertIn("    needs: gated\n", freebsd)
        self.assertIn("compiler/tests/freebsd/host.py", freebsd)
        self.assertIn("--mode=release --package=", freebsd)
        self.assertIn("name: archive-x86_64-freebsd\n", freebsd)
        self.assertRegex(self.jobs["publish"], r"^    needs: \[[^]]*\bfreebsd\b")

    def test_the_tag_is_checked_before_anything_is_built(self):
        gated = self.jobs["gated"]
        self.assertIn('python3 scripts/release.py ref "$TAG"', gated)
        self.assertLess(gated.index("release.py ref"),
                        gated.index("release.py gated released"))
        #  A rehearsal asks the same question and only reports it: it may
        #  run on any ref (D4339).
        report = gated.index("run: python3 scripts/release.py gated\n")
        self.assertIn("if: ${{ inputs.rehearse }}\n        continue-on-error: true\n",
                      gated[:report])


class Gated(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.origin = self.root / "origin"
        self.git(self.root, "init", "-q", "-b", "main", str(self.origin))
        self.commit(self.origin, "one")
        self.clone = self.root / "clone"
        self.git(self.root, "clone", "-q", str(self.origin), str(self.clone))
        self.asked = []
        #  Each run's jobs, by run id, and the inputs job's annotations.
        self.jobs = {7: self.listing("success")}
        self.notes = []
        self.reused = {}

    REQUIRED = ("documents", "compiler", "gate")

    def listing(self, lanes, gate="success"):
        return [dict(id=100, name="inputs", conclusion="success"),
                dict(id=101, name="documents", conclusion="success"),
                dict(id=102, name="compiler", conclusion=lanes),
                dict(id=103, name="gate", conclusion=gate)]

    def git(self, cwd, *arguments):
        settings = environment(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        return subprocess.run(["git", *arguments], cwd=cwd, check=True, text=True, env=settings,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()

    def commit(self, where, text):
        (where / "file").write_text(text)
        self.git(where, "add", "file")
        self.git(where, "commit", "-q", "-m", text)
        return self.git(where, "rev-parse", "HEAD")

    def runs(self, **changes):
        head = self.git(self.clone, "rev-parse", "HEAD")
        run = dict(id=7, head_sha=head, event="push", head_branch="main",
                   status="completed", conclusion="success")
        run.update(changes)

        def api(path):
            self.asked.append(path)
            if path.startswith("actions/workflows/"):
                return dict(workflow_runs=[run])
            found = re.fullmatch(r"actions/runs/(\d+)/jobs\?filter=all&.*", path)
            if found:
                jobs = self.jobs.get(int(found.group(1)), [])
                return dict(total_count=len(jobs), jobs=jobs)
            found = re.fullmatch(r"actions/runs/(\d+)", path)
            if found:
                return self.reused[int(found.group(1))]
            if path.startswith("check-runs/100/annotations"):
                return self.notes
            if path.startswith("compare/"):
                return dict(status=getattr(self, "status", "ahead"))
            raise AssertionError(path)
        return api

    def reason(self, api, required=REQUIRED):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            refused = release.gated(api, cwd=self.clone, required=required)
        self.said = said.getvalue()
        return refused

    def reuse(self, source=9, lanes="success", **run):
        """Main's run reused SOURCE, whose lanes ended LANES."""
        self.jobs[7] = self.listing("skipped")
        self.notes = [dict(title="reused pass", message=json.dumps(
            {"run": source, "release-hashes": False}))]
        self.jobs[source] = self.listing(lanes)
        self.reused[source] = dict(dict(id=source, event="push", conclusion="success",
                                        head_sha="b" * 40), **run)

    def test_a_commit_on_main_whose_own_gate_passed_may_be_released(self):
        self.assertIsNone(self.reason(self.runs()))
        head = self.git(self.clone, "rev-parse", "HEAD")
        self.assertEqual(self.asked[0],
            "actions/workflows/gate.yml/runs?head_sha=%s&branch=main"
            "&status=success&per_page=20" % head)
        self.assertIn("its gate ran every lane, run 7", self.said)
        # An older commit of main is released the same way.
        self.commit(self.origin, "two")
        self.git(self.clone, "fetch", "-q", "origin")
        self.assertIsNone(self.reason(self.runs()))

    def test_a_commit_that_is_not_on_main_is_refused_before_github_is_asked(self):
        self.git(self.clone, "checkout", "-q", "-b", "topic")
        self.commit(self.clone, "unmerged")
        self.assertIn("is not on main", self.reason(self.runs()))
        self.assertEqual(self.asked, [])

    def test_a_commit_whose_gate_did_not_pass_on_main_is_refused(self):
        for changes in (dict(conclusion="failure"), dict(head_branch="topic"),
                        dict(event="pull_request"), dict(head_sha="0" * 40),
                        dict(status="in_progress", conclusion=None)):
            with self.subTest(changes=changes):
                self.assertIn("whose own gate passed", self.reason(self.runs(**changes)))
        self.assertIn("whose own gate passed", self.reason(lambda path: dict(workflow_runs=[])))
        self.assertIn("could not be read", self.reason(lambda path: dict(message="Not Found")))

    def test_a_full_dispatch_or_schedule_on_main_may_be_released(self):
        for event in ("workflow_dispatch", "schedule"):
            with self.subTest(event=event):
                self.assertIsNone(self.reason(self.runs(event=event)))

    def test_release_workflow_logs_in_docker_before_image_attestation(self):
        text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        docker_pos = text.find("docker login ghcr.io")
        attest_pos = text.find("push-to-registry: true")
        self.assertGreater(docker_pos, 0)
        self.assertGreater(attest_pos, docker_pos)

    def test_a_declaration_on_a_reused_complete_pass_may_be_released(self):
        #  D4339: main's push of an explanatory declaration reused the
        #  pass of the tree it was made on, which ran every lane.
        self.reuse()
        self.assertIsNone(self.reason(self.runs()))
        self.assertIn("its gate reused run 9, which ran every lane on bbbbbbbbbbbb",
                      self.said)

    def test_a_reused_pass_that_was_not_complete_is_refused(self):
        for lanes, run in (("skipped", {}), ("failure", {}),
                           ("success", dict(event="workflow_dispatch")),
                           ("success", dict(conclusion="failure"))):
            with self.subTest(lanes=lanes, run=run):
                self.reuse(lanes=lanes, **run)
                self.assertIn("whose gate is complete", self.reason(self.runs()))

    def test_a_reused_pass_with_a_kept_job_may_be_released(self):
        """A pass that kept a job across a fix push (D4318) is complete
        when the run it kept the job from ran it and passed it there."""
        from unittest import mock
        self.reuse(head_branch="batch", run_started_at="2026-12-08T10:00:00Z")
        self.jobs[9][2]["conclusion"] = "skipped"
        self.notes.append(dict(title="kept jobs", message=json.dumps(
            {"jobs": {"compiler": 8}, "minutes": 3})))
        self.jobs[8] = self.listing("success", gate="failure")
        self.reused[8] = dict(id=8, event="push", head_branch="batch",
                              head_sha="a" * 40, conclusion="failure",
                              run_started_at="2026-12-08T08:00:00Z")
        lanes = Path(self.temporary.name) / "gate-lanes.json"
        lanes.write_text(json.dumps({"lanes": {"compiler": {
            "jobs": ["compiler"], "job": "compiler", "inputs": []}}}))
        with mock.patch.object(release.gate_inputs, "LANES", lanes):
            self.assertIsNone(self.reason(self.runs()))
            self.assertIn("its gate reused run 9", self.said)
            #  The controls: failed where it was kept from, or that run
            #  no ancestor.
            self.jobs[8][2]["conclusion"] = "failure"
            self.assertIn("whose gate is complete", self.reason(self.runs()))
            self.jobs[8][2]["conclusion"] = "success"
            self.status = "diverged"
            self.assertIn("whose gate is complete", self.reason(self.runs()))

    def test_a_reuse_that_names_no_pass_is_refused(self):
        self.reuse()
        self.notes = []
        self.assertIn("nor names a pass it reused", self.reason(self.runs()))
        self.notes = [dict(title="reused pass", message="not json")]
        self.assertIn("nor names a pass it reused", self.reason(self.runs()))

    def test_the_jobs_are_read_from_the_checkout_s_gate(self):
        self.assertIn("cannot be read from the checkout",
                      self.reason(self.runs(), required=None))
        self.assertIn("compiler-1", release.required_jobs(ROOT))

    def test_a_checkout_without_main_is_refused(self):
        self.git(self.clone, "update-ref", "-d", "refs/remotes/origin/main")
        self.assertIn("has no origin/main", self.reason(self.runs()))


if __name__ == "__main__":
    unittest.main()
