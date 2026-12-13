#!/usr/bin/env python3
"""The decisions of the release workflow that are not a build.

    python3 scripts/release.py ref TAG
    python3 scripts/release.py gated [CHECKOUT]
    python3 scripts/release.py publish TAG DIRECTORY

`ref` answers whether this run may publish TAG at all: it must run on that
tag, `GITHUB_REF` being `refs/tags/TAG`, since the publishing job's
environment, `release`, deploys only from a `v*` tag (D1337).  A push of
the tag runs on it; a dispatch runs on it only when it is made with
`--ref TAG`, and one made on a branch is refused here, before the builds,
rather than by the environment after them.

`gated` answers whether the commit checked out in CHECKOUT, by default the
current directory, may be released: it must be
an ancestor of `origin/main`, and the gate must have passed on main's own
push of exactly that commit.  That run either ran every job its `inputs`
job names for reuse, or reused a pass (D4339): a declaration is an
explanatory commit, so main's push of it takes the pass of the tree it
was made on, and its `inputs` job names that run in a `reused pass`
notice.  The named run must then be a push whose every such job ran and
passed, in a complete listing; a reused pass with no such run, or one
that did not run every lane, is refused.  A tag is a name anyone with write access can
put on any commit, and the build's own checks tie the binary to the tag,
not the tag to a tree that was tested: without this a tag on an unmerged
or ungated commit published a compiler without complaint.  It reads
GITHUB_API_URL, GITHUB_REPOSITORY and GH_TOKEN, and needs a checkout with
history (`fetch-depth: 0`).

`publish` uploads every file of DIRECTORY as the assets of TAG's release,
through `gh`, so that a reader of the releases page never sees part of
one.  The release is made as a draft, the files are uploaded, the list of
what it then holds is compared with DIRECTORY, and only then is it
published.  A run that stops part-way leaves a draft, which the next run
empties and fills again.  A release that is already published is final,
as it always was: a file of a name it already publishes is refused, since
the build is not reproducible and the flake records the published hashes.
The release's notes say how a user checks an archive's attestation, which
the workflow makes before this runs, and the environment holds this job
until the maintainer approves it.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_inputs  # noqa: E402

WORKFLOW = "gate.yml"
MAIN = "main"
#  The workflow that builds, attests and publishes, as an attestation's
#  signer names it.
RELEASE_WORKFLOW = ".github/workflows/release.yml"


def ref_refused(tag, ref):
    """Why a run on `ref` may not publish `tag`, or None."""
    if not tag.startswith("v"):
        return ("%s is not a v* tag, which is all the release environment "
                "deploys from" % tag)
    if ref != "refs/tags/" + tag:
        return ("this run is on %s; a release of %s runs on its tag, so "
                "dispatch it with --ref %s: the release environment deploys "
                "only from a v* tag" % (ref or "no ref", tag, tag))
    return None


def repository():
    """OWNER/NAME on GitHub: the workflow's GITHUB_REPOSITORY, or outside a
    workflow the GitHub URL of this checkout's `origin`, so that the name
    is written nowhere in this file and a transfer changes nothing here."""
    if os.environ.get("GITHUB_REPOSITORY"):
        return os.environ["GITHUB_REPOSITORY"]
    url = subprocess.run(["git", "remote", "get-url", "origin"],
                         cwd=Path(__file__).resolve().parent, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.strip()
    for prefix in ("https://github.com/", "git@github.com:", "ssh://git@github.com/"):
        if url.startswith(prefix):
            name = url[len(prefix):]
            return name[:-len(".git")] if name.endswith(".git") else name
    raise SystemExit("release.py: GITHUB_REPOSITORY is unset and origin (%r) is "
                     "not a GitHub URL; set GITHUB_REPOSITORY=OWNER/NAME" % url)


def notes(tag):
    """What the release says about checking its files."""
    return ("The refine compiler, built from %s by the release workflow. "
            "Each archive is attested; check one with\n\n"
            "    gh attestation verify FILE --repo %s \\\n"
            "      --signer-workflow %s/%s \\\n"
            "      --source-ref refs/tags/%s --deny-self-hosted-runners\n\n"
            "which says this workflow built it from that tag. The .sha256 "
            "beside each asset is its digest." % (
                tag, repository(), repository(), RELEASE_WORKFLOW, tag))


def github(path):
    url = "%s/repos/%s/%s" % (os.environ["GITHUB_API_URL"],
                              os.environ["GITHUB_REPOSITORY"], path)
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
        "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def git(*arguments, cwd=None):
    return subprocess.run(["git", *arguments], cwd=cwd, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def required_jobs(cwd=None):
    """The jobs the checkout's gate.yml names for reuse, every lane by its
    own name: what a pass must have run and passed to be complete."""
    path = Path(cwd or ".") / ".github/workflows" / WORKFLOW
    return gate_inputs.reuse_jobs(path.read_text(encoding="utf-8"))


def lanes_of(api, run, required):
    """Why RUN did not run and pass every REQUIRED job itself, or None.
    A job RUN kept across a fix push (D4318) counts by its result in the
    run it was kept from, as the gate's reuse reads it."""
    listing = gate_inputs.run_jobs(api, run["id"])
    jobs = gate_inputs.complete(listing)
    if jobs is None:
        return "the job listing of run %s is incomplete" % run["id"]
    if not gate_inputs.passed_every(jobs, required):
        whole = gate_inputs.with_kept(api, run, listing)
        if whole is not None:
            jobs = whole["jobs"]
    for name in required:
        found = [job for job in jobs if job.get("name") == name]
        if len(found) != 1 or found[0].get("conclusion") != "success":
            return "run %s did not run and pass %s" % (
                run["id"], name if len(found) == 1 else "%s once" % name)
    return None


def reused_from(api, run):
    """The run id RUN's inputs job names as the pass it reused, or None."""
    jobs = gate_inputs.complete(gate_inputs.run_jobs(api, run["id"])) or []
    for job in jobs:
        if job.get("name") != "inputs" or "id" not in job:
            continue
        for note in api("check-runs/%d/annotations?per_page=50" % job["id"]):
            if note.get("title") == gate_inputs.REUSED_TITLE:
                try:
                    return int(json.loads(note.get("message", ""))["run"])
                except (ValueError, KeyError, TypeError):
                    return None
    return None


def complete_pass(api, run, required):
    """Why RUN, main's passed push of the commit, is not complete evidence."""
    itself = lanes_of(api, run, required)
    if itself is None:
        return None, "its gate ran every lane, run %s" % run["id"]
    source = reused_from(api, run)
    if source is None:
        return ("run %s, main's passed gate of the commit, neither ran every lane"
                " (%s) nor names a pass it reused" % (run["id"], itself)), None
    found = api("actions/runs/%d" % source)
    if not isinstance(found, dict) or found.get("event") != "push" \
            or found.get("conclusion") != "success":
        return ("run %s reused run %s, which is not a passed push"
                % (run["id"], source)), None
    partial = lanes_of(api, found, required)
    if partial:
        return ("run %s reused run %s, which is no complete pass: %s"
                % (run["id"], source, partial)), None
    return None, ("its gate reused run %s, which ran every lane on %s"
                  % (source, str(found.get("head_sha"))[:12]))


def gated(api=github, cwd=None, required=None):
    """Why the checked-out commit may not be released, or None."""
    head = git("rev-parse", "HEAD", cwd=cwd)
    if head.returncode:
        return "git cannot name the checked-out commit: " + head.stderr.strip()
    commit = head.stdout.strip()
    main = git("rev-parse", "--verify", "--quiet",
               "refs/remotes/origin/%s^{commit}" % MAIN, cwd=cwd)
    if main.returncode:
        return ("this checkout has no origin/%s to compare with; it needs "
                "the history, fetch-depth: 0" % MAIN)
    ancestor = git("merge-base", "--is-ancestor", commit, main.stdout.strip(),
                   cwd=cwd)
    if ancestor.returncode == 1:
        return ("%s is not on %s: a release is cut from a commit that was "
                "promoted" % (commit, MAIN))
    if ancestor.returncode:
        return "git cannot compare %s with %s: %s" % (
            commit, MAIN, ancestor.stderr.strip())
    listing = api("actions/workflows/%s/runs?head_sha=%s&branch=%s"
                  "&status=success&per_page=20" % (WORKFLOW, commit, MAIN))
    runs = listing.get("workflow_runs") if isinstance(listing, dict) else None
    if not isinstance(runs, list):
        return "GitHub's list of %s runs for %s could not be read" % (
            WORKFLOW, commit)
    passed = [run for run in runs if isinstance(run, dict)
              and run.get("head_sha") == commit
              and run.get("event") in ("push", "workflow_dispatch", "schedule")
              and run.get("head_branch") == MAIN
              and run.get("status") == "completed"
              and run.get("conclusion") == "success"]
    if not passed:
        return ("no %s run of %s on %s succeeded: a release is cut "
                "from a commit whose own gate passed"
                % (WORKFLOW, MAIN, commit))
    if required is None:
        try:
            required = required_jobs(cwd)
        except (OSError, ValueError) as error:
            return "the gate's jobs cannot be read from the checkout: %s" % error
    refused = None
    for candidate in passed:
        refused, how = complete_pass(api, candidate, required)
        if not refused:
            print("release: %s is on %s and its gate passed, run %s; %s"
                  % (commit, MAIN, candidate.get("id"), how))
            return None
    return refused + ": a release is cut from a commit whose gate is complete"


class Refused(Exception):
    pass


def gh(*arguments, check=True):
    done = subprocess.run(["gh", *arguments], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and done.returncode:
        raise Refused("gh %s failed (%d): %s" % (
            " ".join(arguments[:3]), done.returncode, done.stderr.strip()))
    return done


def release_of(tag):
    """TAG's release as (is a draft, its asset names), or None for none."""
    seen = gh("release", "view", tag, "--json", "isDraft,assets", check=False)
    if seen.returncode:
        return None
    state = json.loads(seen.stdout)
    return bool(state["isDraft"]), [asset["name"] for asset in state["assets"]]


def publish(tag, directory):
    files = sorted(path for path in Path(directory).iterdir() if path.is_file())
    if not files:
        raise Refused("%s holds no file to publish" % directory)
    names = [path.name for path in files]
    found = release_of(tag)
    if found is None:
        gh("release", "create", tag, "--draft", "--verify-tag",
           "--title", "Landin " + tag, "--notes", notes(tag))
        draft = True
    else:
        draft, held = found
        if draft:
            #  What an earlier run left before it stopped.  Its files are
            #  not this build's, and the build is not reproducible.
            for name in held:
                gh("release", "delete-asset", tag, name, "--yes")
        else:
            again = [name for name in names if name in held]
            if again:
                raise Refused("%s already publishes %s; refusing to replace it"
                              % (tag, ", ".join(again)))
    gh("release", "upload", tag, *[str(path) for path in files])
    after = release_of(tag)
    if after is None:
        raise Refused("the release of %s cannot be read back" % tag)
    missing = [name for name in names if name not in after[1]]
    if missing:
        raise Refused("%s does not hold %s after the upload; the release is "
                      "%s" % (tag, ", ".join(missing),
                              "left a draft" if draft else "already public"))
    if draft:
        gh("release", "edit", tag, "--draft=false")
    print("release: %s publishes %d files" % (tag, len(names)))


def main(argv):
    if len(argv) == 3 and argv[1] == "ref":
        reason = ref_refused(argv[2], os.environ.get("GITHUB_REF", ""))
        if reason:
            print("release: " + reason, file=sys.stderr)
            return 1
        return 0
    if argv[1:2] == ["gated"] and len(argv) <= 3:
        reason = gated(cwd=argv[2] if len(argv) == 3 else None)
        if reason:
            print("release: " + reason, file=sys.stderr)
            return 1
        return 0
    if len(argv) == 4 and argv[1] == "publish":
        try:
            publish(argv[2], argv[3])
        except Refused as refusal:
            print("release: %s" % refusal, file=sys.stderr)
            return 1
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
