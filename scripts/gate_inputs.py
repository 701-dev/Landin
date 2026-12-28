#!/usr/bin/env python3
"""Whether the gate may reuse a pass instead of running the target lanes.

A lane's verdict depends on its checkout.  Four top-level documents are in
every checkout and are read by no lane that builds or runs the compiler:
`README.md`, `ROADMAP.md`, `handoff.md` and `AGENTS.md`; nor are the
derived guides DOCUMENTS names under `docs/`, the trees CONTENT_FREE_TREES
names, `roadmap/` and the site's renderer `docs/site/`, or the boards'
cycles baselines; nor are the words of `spec.md`'s decision register and
the decisions' text `citations.txt` copies of it, except those of the
decisions HELD names, which count whole (D5980).  `check.py` and the
`scripts/tests` modules read them, and those jobs always run.  So two
trees that differ only in the CONTENT of those files, or in anything under
those trees or patterns, or in the register's prose, give the compiler,
target and determinism lanes the same inputs.

That alone does not make an edit explanatory: a sentence in these files can
change a target, language, scope or acceptance claim, and such a change
keeps its target evidence.  Nothing here reads a sentence to decide.  A
pass is reused only when all of these hold:

  - the base is a commit on which a push to a branch of this repository,
    main or any other, ran this workflow under a week ago, with every
    named job -- every matrix leg by its own name -- run and succeeded,
    read from a complete job listing.  GitHub records that run; nothing a
    pull request writes is consulted.  A branch's run is as good a base
    as main's: only someone with write access can push to the branch, and
    the key below covers the workflow that run executed and every tool
    pin, so a run of a weakened workflow can only be reused by a tree that
    still carries the weakened workflow, as with identical-tree reuse;
  - the tree differs from the base only in the content of those files and
    in those trees and patterns, so another path, a mode or any other byte
    runs everything;
  - the base is an ancestor of every tip, and every commit since the base,
    on each side of what is checked out -- the pushed commit, or both
    parents of a pull request's merge commit, so main-side commits merged
    after the base count too -- says `Gate: explanatory` on a line of its
    own, and the run is a push to a branch of this repository or a pull
    request from a branch of this repository whose author has write
    access.  The declaration is the trusted judgement no syntax can
    make, bound to the exact commits it covers: a new commit without it,
    or one with a semantic claim the author did not declare, runs
    everything.

An identical candidate tree may also reuse a recent full successful push
run from a branch of this repository. This comparison includes ALL files,
modes, workflow definitions and tool pins, without explanatory exclusions.
A run that itself reused a pass skipped its lanes, so neither rule ever
takes it as a full pass.  A run that kept jobs across a fix push (D4318) is
one when each kept job passed in the run it was kept from (`with_kept`).
Manual dispatch always runs the lanes.  Anything uncertain runs every lane.

A release's flake-hash commit moves flake.nix's `releaseVersion` and
`releaseHashes` to the archives the release published, values no lane but
the flake jobs reads (D4339).  Declared `Gate: release hashes`, its tree
differing from a complete pass's only there and where an explanatory edit
may, it reuses that pass, and the flake jobs run on it alone:
`release-hashes=true`, which the aggregate holds them to.  Main's push of
it takes the boards the same way.  Every reuse names the run whose lanes
it takes in a `reused pass` notice, which scripts/release.py's `gated`
follows to hold a release to a pass that ran every lane.

A branch's measurement comparisons report a figure no baseline records
and pass; the aggregate counts them in one `unrecorded figures`
annotation, `moves` (D2854).  Such a pass is reused by the commit that
records those figures alone: declared like an explanatory edit, its tree
differing from the run's only in the explanatory files and the size and
instruction baselines, which hold every reported key at exactly the run's
figure, read from its artifacts, and change no other entry except to the
run's figure.  An identical tree on a branch takes the pass with its
moves, which its own aggregate reports again; main's push refuses, in
`reuse` or `physical`, a tree whose pass or boards reported figures no
baseline there records.

GitHub is asked in requests it answers: a run's jobs thirty to a page,
since a hundred-job page of a run holding 193 jobs was answered 502, and a
server error is asked again a bounded number of times.  When a request
still fails, `reuse` says that it could not ask and which request failed,
as a warning annotation on the run, and every lane runs: a check that
cannot ask has no pass to point at.

    key [REV]                       print the key of REV, HEAD by default
    same A B                        succeed only when A and B have one key
    reuse WORKFLOW JOB ...          print reuse=true or reuse=false, and why;
                                    each JOB is an exact job name
    keep WORKFLOW                   print kept and kept-from: the jobs an
                                    earlier push of this branch passed whose
                                    lanes' inputs nothing since changed
                                    (D4318), and the runs they come from
    physical WORKFLOW               print boards-reuse, timing-reuse,
                                    manifests-reuse and the runs they come
                                    from
    scope                           print whether this event runs the
                                    software lanes and the physical boards
    bundles DIR REFINE              write DIR's provenance.json and
                                    files.sha256; print the manifest's sha256
    identity DIR                    print DIR's board identity, the parts
                                    the legs' verdict depends on
    legs WORKFLOW DIR               print legs-reuse, legs-run and legs-from:
                                    whether a passed run's legs stand in for
                                    this run's, by DIR's board identity
    (`would_reuse`, from scripts/item.py: what the gate will decide for
    this clone's HEAD, asked before it is pushed)
    verdict [--evidence DIR] [--always JOB ...]
                                    judge the `needs` context in $NEEDS
    moves DIR ...                   annotate the figures DIR's moves.json
                                    files and $INHERITED name, no baseline
                                    recording them

The board jobs run on a board-scope event -- a push to main, the weekly
schedule or a manual dispatch, in this repository and not a fork of it --
whatever the software lanes do, and on every other event they must be
skipped.  On a board-scope event a skipped, cancelled or failed board job
fails the gate: missing physical evidence is not a pass.  One pass stands
in for it (D1647): main's push takes the boards of a passed run of a
board-scope event on the identical tree, or on a base the explanatory
rule above accepts, or that differs besides only in the size and
instruction baselines, which no board reads, under a week old, every board
job run and passed, or its legs taken by identity from a run in which
they ran and passed (`with_legs`).
The daily schedule takes its boards and timing from a passed schedule run
of the same commit under a week old, so an unmoved main is not run again
until the week ends (D2775).  A dispatch's timing jobs are left out when a
dispatch of the same key on its branch was timed and passed (D1649).

A dispatch, or main's push that found no such run, builds its bundles and
then takes its board legs from a passed run whose board identity is this
run's (D2774): `board-bundles` writes the identity as an annotation, and
`legs` reads the annotations of the passed runs under a week old whose
legs ran and passed.  The identity is the bytes the legs' verdict depends
on and nothing that only names the tree: every image, link script and
report the bundles hold, their metadata less the compiler's and the
source's digests and the build's own clock; the timing images likewise
when the event times the boards; the harness the legs run and the
hardware records the strict build compared against, by their blobs; and
the text of the board jobs.  The aggregate reads the taken run's leg
evidence, and on a timed event compares its cycles, as it would its own.
`board-bundles` names the run it took in a second annotation, `board
legs`, which main's push follows to that run's legs.
The schedule always runs its legs.

A dispatch of scope `boards` takes the three hosts' determinism manifests
and `agree` from a passed run of a board-scope event under a week old that
ran them, when the two commits' `emission_key`s are equal (D6020): every
path the lane table's determinism lanes name, by mode and blob, less the
Markdown under the compiler's sources and the library's roots, with
gate.yml by its determinism job and the lines before its jobs.  `physical`
decides it, `inputs` names the run in a `hosts' manifests` annotation, the
aggregate reads that run again, and main's push and scripts/item.py follow
the annotation to it.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DECLARATION = re.compile(r"^Gate: explanatory$", re.M)
#  A release's flake-hash commit (D4339): it moves flake.nix's
#  releaseVersion and releaseHashes, which only the flake jobs read, so it
#  reuses a complete pass and runs those jobs alone.
RELEASE_DECLARATION = re.compile(r"^Gate: release hashes$", re.M)
FLAKE = "flake.nix"
FLAKE_JOB = "flake"
#  The two values a flake-hash commit moves, each blanked in the key it
#  is compared by.  A flake.nix with either written other than once is
#  keyed by its whole blob, so any doubt runs every lane.
RELEASE_PINS = (
    re.compile(r'(?m)^(\s*releaseVersion = )"[^"\n]*";'),
    re.compile(r"(?m)^(\s*releaseHashes = )\{[^{}]*\};"),
)
#  The annotation the inputs job writes when it reuses a pass, naming the
#  run that ran the lanes, which scripts/release.py's `gated` follows.
REUSED_TITLE = "reused pass"
TRUSTED = ("OWNER", "MEMBER", "COLLABORATOR")
MAX_AGE = timedelta(days=7)
#  Jobs to a page of a run's listing.  GitHub answered 502 for hundred-job
#  pages once a run held 193 jobs over four attempts, and one such answer
#  ended a reuse check; thirty-job pages answered.
PAGE = 30
#  Times one request is made while GitHub answers a server error, and the
#  seconds before the second; each later wait is one PAUSE longer.
TRIES = 4
PAUSE = 2.0

#  Exact repository paths.  scripts/tests/test_gate_inputs.py names every
#  file that mentions one of these by name, so a new reader is a decision.
TOP_DOCUMENTS = ("AGENTS.md", "README.md", "ROADMAP.md", "handoff.md")
#  The derived guides under docs/ that no lane reads (D1648).  Left out:
#  docs/commands.md and docs/library.md, which test_cli_native reads in the
#  compiler-checks and release lanes, and docs/format.md and docs/from-c.md,
#  which the Ada test program reads.  The same test names every file that
#  mentions one of these.
DOCUMENTS = tuple("docs/%s.md" % name for name in (
    "benchmarks", "capabilities", "diagnostics", "documents", "environments",
    "ir", "measurement", "process", "server", "targets"))
CONTENT_FREE = TOP_DOCUMENTS + DOCUMENTS
#  Trees left out of the key whole, paths included: the roadmap's register,
#  question and input files, a file each, which an item adds and deletes as
#  often as it edits ROADMAP.md (D1373), and the site's renderer, which only
#  pages.yml and scripts/site.sh run (D1648).  The same test names every
#  file that mentions one of them.
CONTENT_FREE_TREES = ("roadmap/", "docs/site/")
#  Files left out of the key whole, by pattern: the boards' cycles
#  baselines, which only environments/boards/timing.py reads, in the
#  aggregate of an event that times the boards, from the base commit
#  (D1650).  A commit that records them alone reuses the software pass.
CONTENT_FREE_PATTERNS = (
    re.compile(r"compiler/tests/measure/baselines/[^/]+\.cycles\.json"),)
#  The decision register's prose (D5980): in spec.md, past REGISTER, each
#  run of prose lines and the blank lines between them counts as one run,
#  not by its words; every heading, table row, indented line and fenced
#  block counts by its bytes, and everything before REGISTER does.  In
#  citations.txt, which check.py copies from both documents, a decision's
#  text, its sixth field, counts likewise, and every other field and row
#  by its bytes.  HELD are the decisions a lane reads by number -- D255's
#  table in the targets suite, D275 and D280 through `refine explain` in
#  the test program and scripts/outside_user.py -- which count whole in
#  both.  scripts/tests/test_gate_inputs.py names every reader that finds
#  a decision by number, so a new one is a decision.  A file not in the
#  expected shape counts whole.
SPEC = "spec.md"
CITATIONS = "citations.txt"
REGISTER = "## THE DECISIONS THIS DOCUMENT TOOK"
HELD = frozenset({255, 275, 280})
DECISION_HEADING = re.compile(r"### D(\d+) ")
PROSE_MARK = "\0prose\0"

#  The jobs whose evidence is physical: never reused, run by the event's
#  scope alone.  scripts/tests/test_gate_inputs.py holds gate.yml to these:
#  every job the aggregate needs is in the reuse list or here, and the
#  board matrix is exactly BOARD_PORTS.
PHYSICAL = ("board-bundles", "board")
#  The jobs that time the emitted code (docs/measurement.md): they run on the
#  schedule and on a dispatch, whatever its scope, and on no other event,
#  unless the dispatch's key was timed on its branch already (D1649).
TIMING = ("measure-time",)
#  Jobs that run on a full gate only, never selected on a lean one, even
#  when a workflow or pin change selects every other software job: a lean
#  run skips them, so it can never be the full pass a reuse stands on
#  (D6817: the cryptography's wolfSSL comparison and million-step chain;
#  D7197: its native timing runs).
FULL_ONLY = ("crypto-schedule", "crypto-timing")
#  measure-time's shards per target, gate.yml's matrix, and its legs by
#  name, which a timed run must have passed: every shard of every target.
TIMING_SHARDS = {"linux-x86-64": 6, "linux-arm64": 4, "darwin-arm64": 4}
TIMING_LEGS = tuple("measure-time-%s (%d/%d)" % (target, shard, count)
                    for target, count in TIMING_SHARDS.items()
                    for shard in range(1, count + 1))
#  Cross-host determinism (D4178): a push emits the Linux x86-64
#  manifest alone, in these shards, and the event that runs the boards
#  emits every host's and compares them in `agree`.  A boards pass is
#  taken only from a run in which the three hosts agreed, and a promotion
#  is refused without one (scripts/item.py).
DETERMINISM = "determinism"
PUSH_MANIFESTS = tuple("determinism / manifest (x86_64-linux %d)" % shard
                       for shard in range(1, 5))
AGREEMENT = PUSH_MANIFESTS + tuple(
    "determinism / manifest (aarch64-linux %d)" % shard for shard in range(1, 4)) + tuple(
    "determinism / manifest (aarch64-darwin %d)" % shard for shard in range(1, 5)) + (
    "determinism / agree",)
#  The legs only an event that runs the boards has, which a push's pass
#  therefore never holds and its reuse never asks for.
HOSTS_COMPARED = tuple(name for name in AGREEMENT if name not in PUSH_MANIFESTS)
#  A boards dispatch takes the three hosts' manifests of a passed run
#  whose emission inputs are this tree's, byte for byte (D6020): the
#  paths the lane table's determinism lanes name, less the Markdown under
#  the compiler's sources and the library's roots, which neither the
#  build nor a compilation reads, and with gate.yml by its determinism
#  job and what comes before the jobs.  The inputs job names the run it
#  took in an annotation, which the aggregate, main's push and
#  scripts/item.py follow to the run whose hosts agreed.
MANIFEST_LANES = ("determinism / manifest (x86_64-linux)",
                  "determinism / manifest (aarch64-linux)",
                  "determinism / manifest (aarch64-darwin)",
                  "determinism / agree")
MANIFESTS_TITLE = "hosts' manifests"
GATE_WORKFLOW = ".github/workflows/gate.yml"
BOARD_PORTS = ("rp2040", "pico2", "stm32h753", "esp32c3", "esp32c5", "esp32",
               "esp32s3")
#  Only this repository's rig runs boards; a fork's runs never reach it.
#  The repository is known by GitHub's numeric identity, the workflow's
#  GITHUB_REPOSITORY_ID: a fork has its own, and a transfer or a rename
#  keeps it, so the owner's name is written nowhere here.
BOARD_REPOSITORY_ID = "1349851794"
#  The board identity's parts (D2774).  The harness is what the legs'
#  sparse checkout runs, less the library roots it also carries, which
#  reach a board only through the images; the records are the files the
#  strict build compares each image with.  Metadata that names the tree or
#  the build's clock is left out of the bundle files it sits in, by key.
HARNESS_ROOTS = ("environments/boards/", "compiler/tests/board/")
RECORDS = re.compile(r"environments/boards/[^/]+/(?:ram-)?record\.json")
BOARD_WORKFLOW_JOBS = ("board-bundles", "board")
NAMES_THE_TREE = {"bundle.json": ("compiler_identity", "source_identity"),
                  "timing.json": ("compiler", "source_identity", "build_seconds")}
IDENTITY_PARTS = ("images", "harness", "records", "workflow")
IDENTITY_TITLE = "board identity"
#  The annotation `board-bundles` writes naming the run whose legs it took.
LEGS_TITLE = "board legs"
#  The annotation the aggregate writes when a comparison reported a
#  figure no baseline records (D2854), and the baselines a recording
#  commit may change.
MOVES_TITLE = "unrecorded figures"
#  The aggregate verdict's problems, one annotation on the `gate` job,
#  which `gate_watch.failure_kind` and `item.py`'s accepted timing read so
#  that a failure is called timing alone only when the verdict says so.
VERDICT_TITLE = "gate verdict"
MOVES = "moves.json"
MEASURED_BASELINES = re.compile(
    r"compiler/tests/measure/baselines/([^/]+)\.(size|instructions)\.json")
CYCLES_BASELINES = "compiler/tests/measure/baselines/%s.cycles.json"


def entries(rev, cwd=None):
    """REV's tree as (mode, type, object, path) rows, every level."""
    listing = subprocess.run(["git", "ls-tree", "-r", "-z", "--full-tree", rev],
                             cwd=cwd, check=True, stdout=subprocess.PIPE).stdout
    rows = []
    for record in listing.split(b"\0"):
        if not record:
            continue
        head, path = record.split(b"\t", 1)
        mode, kind, name = head.split(b" ")
        rows.append((mode, kind, name, path))
    return rows


def release_free(text):
    """TEXT, flake.nix, with releaseVersion's and releaseHashes' values
    blanked, or None unless each is written exactly once."""
    for pattern in RELEASE_PINS:
        text, made = pattern.subn(lambda found: found.group(1) + "-", text)
        if made != 1:
            return None
    return text


def structural(line):
    """Whether LINE of the register counts by its bytes: a heading, a
    table row, an indented line or a fence."""
    return line.startswith(("#", "|", " ", "\t", "```", "~~~"))


def register_free(text):
    """TEXT, spec.md, with each run of the register's prose a mark, or
    None unless REGISTER heads exactly one line (D5980)."""
    lines = text.split("\n")
    starts = [index for index, line in enumerate(lines) if line == REGISTER]
    if len(starts) != 1:
        return None
    out, fenced, held, run = lines[:starts[0] + 1], False, False, []
    for line in lines[starts[0] + 1:]:
        if line.startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and line.startswith(("## ", "### ")):
            found = DECISION_HEADING.match(line)
            held = bool(found) and int(found.group(1)) in HELD
        if not (fenced or held or structural(line)):
            #  Prose, or a blank line: a run of them that holds any prose
            #  is one mark, and one of blank lines alone stays as it is.
            run.append(line)
            continue
        out.extend([PROSE_MARK] if any(each.strip() for each in run) else run)
        run = []
        out.append(line)
    if fenced:
        return None
    out.extend([PROSE_MARK] if any(each.strip() for each in run) else run)
    return "\n".join(out)


def citations_free(text):
    """TEXT, citations.txt, with every decision's text blanked but HELD's,
    or None unless every row past the two head lines has six fields."""
    lines = text.split("\n")
    if len(lines) < 2 or not lines[0].startswith("landin-citations "):
        return None
    out = lines[:2]
    for line in lines[2:]:
        if not line:
            out.append(line)
            continue
        fields = line.split("\t")
        if len(fields) != 6 or fields[0] not in ("C", "D") \
                or not fields[1].isdigit():
            return None
        if fields[0] == "D" and int(fields[1]) not in HELD:
            fields[5] = PROSE_MARK
        out.append("\t".join(fields))
    return "\n".join(out)


PROSE_FREE = {SPEC: register_free, CITATIONS: citations_free}


def blob_text(name, cwd=None):
    return subprocess.run(["git", "cat-file", "blob", name.decode()],
                          cwd=cwd, check=True,
                          stdout=subprocess.PIPE).stdout.decode(
                              "utf-8", "surrogateescape")


def same_prose(path, older, newer, cwd=None):
    """Whether PATH, one PROSE_FREE names, differs between the trees or
    commits OLDER and NEWER only where its prose does (D5980)."""
    texts = []
    for rev in (older, newer):
        found = subprocess.run(["git", "rev-parse", "--verify", "-q",
                                "%s:%s" % (rev, path)], cwd=cwd, text=True,
                               stdout=subprocess.PIPE)
        if found.returncode != 0:
            return False
        texts.append(PROSE_FREE[path](blob_text(found.stdout.strip().encode(), cwd)))
    return texts[0] is not None and texts[0] == texts[1]


def key(rev="HEAD", cwd=None, content_free=CONTENT_FREE, measured=False,
        release=False):
    """REV's key.  MEASURED leaves out the size and instruction baselines
    too, the files a recording commit changes (D2854); RELEASE leaves out
    the values a flake-hash commit moves in flake.nix (D4339).  With
    CONTENT_FREE, the decision register's prose counts as PROSE_FREE
    gives it (D5980)."""
    digest = hashlib.sha256()
    for mode, kind, name, path in entries(rev, cwd):
        decoded = path.decode("utf-8", "surrogateescape")
        if content_free and (decoded.startswith(CONTENT_FREE_TREES) or any(
                pattern.fullmatch(decoded)
                for pattern in CONTENT_FREE_PATTERNS)):
            continue
        if measured and MEASURED_BASELINES.fullmatch(decoded):
            continue
        if decoded in content_free:
            name = b"-"
        elif content_free and decoded in PROSE_FREE and kind == b"blob":
            free = PROSE_FREE[decoded](blob_text(name, cwd))
            if free is not None:
                name = b"prose:" + hashlib.sha256(
                    free.encode("utf-8", "surrogateescape")).hexdigest().encode()
        elif release and decoded == FLAKE and kind == b"blob":
            blank = release_free(blob_text(name, cwd))
            if blank is not None:
                name = b"release:" + hashlib.sha256(
                    blank.encode("utf-8", "surrogateescape")).hexdigest().encode()
        digest.update(b"%s %s %s\t%s\0" % (mode, kind, name, path))
    return digest.hexdigest()


def tips_of(event_name, event, checked_out):
    """The commits whose history this run's tree is, and why there are none.

    CHECKED_OUT is (sha, parents) of the commit the job checked out.  A
    branch push checks out the pushed commit.  A pull request checks out
    GitHub's merge commit, whose first parent is main as it was when the
    merge was made -- possibly past the event's base.sha -- and whose
    second is the head; both histories are in the tree, so both are tips.
    A push to a branch of this repository, main or another, is trusted by
    having happened: only someone with write access can push one.  A tag
    is not a branch, and is never reused.  A pull request is trusted when
    its author has write access and its branch is in this repository,
    where only someone with write access can add a commit; a fork's branch
    takes commits from whoever its owner lets in.
    """
    sha, parents = checked_out
    if event_name == "push":
        if not event.get("ref", "").startswith("refs/heads/"):
            return None, "only a branch push or a pull request can be reused"
        if sha != event.get("after"):
            return None, "the checkout is not the pushed commit"
        return [sha], None
    if event_name == "pull_request":
        request = event["pull_request"]
        if request.get("author_association") not in TRUSTED:
            return None, ("a pull request by a %s is never reused"
                          % request.get("author_association"))
        if request["head"]["repo"]["full_name"] != request["base"]["repo"]["full_name"]:
            return None, "a pull request from another repository is never reused"
        if len(parents) != 2 or parents[1] != request["head"]["sha"]:
            return None, "the checkout is not the pull request's merge commit"
        return list(parents), None
    return None, "a %s run is never reused" % event_name


def recent_push(run, now):
    """Whether RUN is a push run of this repository's branch from the last week."""
    if run.get("event") != "push" or not run.get("head_branch"):
        return False
    started = datetime.fromisoformat(run["run_started_at"].replace("Z", "+00:00"))
    return timedelta(0) <= now - started <= MAX_AGE


def run_jobs(api, run_id, pages=60):
    """RUN_ID's jobs, the latest attempt of each by name, as one listing.

    GitHub's `filter=latest` answered three of one run's 47 jobs, with a
    `total_count` of three, on its first attempt, so a full run read that
    way looks incomplete and its pass is not reused.  `filter=all` lists
    every attempt's jobs, PAGE to a page; each page is read until the
    listing's own total is reached, and the latest attempt of each job is
    kept.  A listing that ends short of its total is returned short, so
    `complete` refuses it.
    """
    jobs, total = [], None
    for page in range(1, pages + 1):
        listing = api("actions/runs/%d/jobs?filter=all&per_page=%d&page=%d"
                      % (run_id, PAGE, page))
        total = listing.get("total_count")
        batch = listing.get("jobs", [])
        jobs.extend(batch)
        if not batch or total is None or len(jobs) >= total:
            break
    if total is None or len(jobs) != total:
        return {"total_count": total, "jobs": jobs}
    #  Each name's jobs of its latest attempt.  A name twice in one
    #  attempt stays twice, which `full_run` reads as no record.
    latest = {}
    for job in jobs:
        attempt = job.get("run_attempt", 1)
        held = latest.setdefault(job["name"], (attempt, []))
        if attempt > held[0]:
            latest[job["name"]] = (attempt, [job])
        elif attempt == held[0]:
            held[1].append(job)
    kept = [job for _, named in latest.values() for job in named]
    return {"total_count": len(kept), "jobs": kept}


def complete(listing):
    """LISTING's jobs, or None when it is shorter than its own total."""
    jobs = listing.get("jobs", [])
    return jobs if listing.get("total_count") == len(jobs) else None


def passed_every(jobs, required):
    """Whether each of REQUIRED is in JOBS once, and passed."""
    for name in required:
        found = [job for job in jobs if job["name"] == name]
        if len(found) != 1 or found[0].get("conclusion") != "success":
            return False
    return True


def full_run(run, listing, required, now, api=None):
    """Whether RUN, with its job LISTING, ran every REQUIRED job and passed.

    RUN is a push to any branch of this repository, main or another.
    REQUIRED names jobs exactly, a matrix leg by its own name, so a leg
    that never ran is missing rather than covered by its sibling.  A
    listing shorter than its total is not read as complete.  A run that
    itself reused a pass skipped its lanes, so it is not one: a reuse
    always points at a run that did the work.  A run that kept jobs across
    a fix push (D4318) is one when, read through API, each job it kept
    passed in the run it was kept from (`with_kept`): its aggregate held
    it to that run's result, and a batch takes it as its evidence.
    """
    if not recent_push(run, now) or run.get("conclusion") != "success":
        return False
    jobs = complete(listing)
    if jobs is None:
        return False
    if passed_every(jobs, required):
        return True
    if api is None:
        return False
    whole = with_kept(api, run, listing)
    return whole is not None and passed_every(whole["jobs"], required)


def kept_note(api, listing):
    """{job: run id} the `kept jobs` annotation of LISTING's `inputs` job
    names, {} when it kept none, or None when the note cannot be read."""
    for job in listing.get("jobs", []):
        if job.get("name") != "inputs" or "id" not in job:
            continue
        for note in api("check-runs/%d/annotations?per_page=50" % job["id"]):
            if note.get("title") != KEPT_TITLE:
                continue
            try:
                found = json.loads(note.get("message", ""))["jobs"]
            except (ValueError, KeyError, TypeError):
                return None
            return found if isinstance(found, dict) else None
    return {}


def started(run):
    return datetime.fromisoformat(run["run_started_at"].replace("Z", "+00:00"))


def with_kept(api, run, listing, table_units=None):
    """LISTING with each job RUN kept (D4318) read from the run it was kept
    from, or None when RUN kept none or one of them does not hold.

    The `inputs` job's `kept jobs` annotation names each kept job and its
    run.  That run must be a push to RUN's branch, an ancestor of RUN's
    commit, started before RUN and under MAX_AGE before it; in RUN every
    leg of the job is skipped, and in that run's complete listing it ran
    and every leg passed.  Those legs then stand in RUN's listing for the
    skipped ones.  That nothing the job's lanes read changed between the
    two commits is the judgement RUN's own keep step made and its
    aggregate passed; this reads only what GitHub recorded.
    """
    kept = kept_note(api, listing)
    if not kept:
        return None
    if table_units is None:
        table_units = units(json.loads(LANES.read_text(encoding="utf-8")))
    jobs = list(complete(listing) or [])
    for name, source_id in sorted(kept.items()):
        unit = table_units.get(name)
        if unit is None or unit["always"] or name in NEVER_KEPT:
            return None
        #  A kept matrix job is listed once, skipped, under its unexpanded
        #  name (`compiler-${{ matrix.shard }}`), so its legs' own names are
        #  absent; a leg of it listed must have been skipped.
        own = [job for job in jobs if job["name"] in unit["names"]]
        if any(job.get("conclusion") != "skipped" for job in own):
            return None
        try:
            source = api("actions/runs/%d" % int(source_id))
        except (TypeError, ValueError):
            return None
        if source.get("event") != "push" or source.get("id") == run.get("id") \
                or source.get("head_branch") != run.get("head_branch") \
                or not timedelta(0) <= started(run) - started(source) <= MAX_AGE:
            return None
        compared = api("compare/%s...%s" % (source["head_sha"], run["head_sha"]))
        if compared.get("status") not in ("ahead", "identical"):
            return None
        legs = ran_legs(unit, {"jobs": complete(run_jobs(api, source["id"])) or []})
        if not legs or any(leg.get("conclusion") != "success" for leg in legs):
            return None
        jobs = [job for job in jobs if job["name"] not in unit["names"]] + legs
    return {"total_count": len(jobs), "jobs": jobs}


class Unrecorded(Exception):
    """Main's push of a tree whose last pass reported figures no baseline
    records (D2854): the gate fails at once rather than run every lane
    to fail the same way."""


def main_push(event_name, event):
    return event_name == "push" and event.get("ref") == "refs/heads/main"


def no_moves(run, listing):
    return {}


def decide_candidate(event_name, event, api, key_of, checked_out,
                     workflow, required, now, moves_of=no_moves):
    """Reuse a full GitHub push run only when every tracked input is identical.

    KEY_OF must include every file and mode, including the four documents.
    Runs are obtained from this repository's workflow API, never from a
    branch-provided artifact or a local test transcript. A PR's checked-out
    merge tree must match; its head alone is insufficient.

    (reuse, reason, moves): MOVES_OF(run, listing) is what the run reported
    and no baseline records.  A branch's identical tree takes the run with
    its moves, which this run then reports in turn; main's raises
    Unrecorded, since main refuses such a tree.
    """
    tips, why = tips_of(event_name, event, checked_out)
    if tips is None:
        return False, why, {}
    here = key_of("HEAD")
    runs = api("actions/workflows/%s/runs?event=push&status=success&per_page=30"
               % workflow)
    for run in runs.get("workflow_runs", []):
        # Compare inputs before fetching every job of an unrelated run.
        if key_of(run["head_sha"]) != here:
            continue
        listing = run_jobs(api, run["id"])
        if full_run(run, listing, required, now, api):
            moves = moves_of(run, listing)
            if moves and main_push(event_name, event):
                raise Unrecorded(
                    "%s, this tree's pass, reported figures no baseline records"
                    " (%s): main refuses the tree until a commit records them,"
                    " `scripts/measure.py record --from-run %s` or"
                    " `environments/boards/timing.py record`"
                    % (run["html_url"], describe_moves(moves), run["id"]))
            return True, "identical candidate tree: reusing %s, which ran every lane on %s%s" % (
                run["html_url"], run["head_sha"][:12],
                "; it reported figures no baseline records (%s), still unrecorded"
                % describe_moves(moves) if moves else ""), moves
    return False, "no recent full push run has the identical candidate tree", {}


def undeclared(compared, declarations=(DECLARATION,), recognised=None):
    """The commits in a comparison that do not declare, or why it is unusable.

    The base must be an ancestor of the tip: a base off the tip's history
    would carry changes the tip does not, which no listing here shows.
    A commit declares when one of DECLARATIONS is a line of its message,
    or, with RECOGNISED, when RECOGNISED(sha) finds it explanatory by what
    it changes.
    """
    if compared.get("status") not in ("ahead", "identical"):
        return ["the base is not an ancestor (%s)" % compared.get("status")]
    commits = compared.get("commits", [])
    if compared.get("total_commits") != len(commits):
        return ["the comparison has more commits than it lists"]
    return [commit["sha"][:12] for commit in commits
            if not any(declared.search(commit["commit"]["message"])
                       for declared in declarations)
            and not (recognised and recognised(commit["sha"]))]


#  GitHub lists at most this many of a commit's files; a commit with as
#  many may have more, so it is not read as changing only some.
COMMIT_FILES = 300


def records_only(api):
    """RECOGNISED for `undeclared`: whether a commit changes nothing but
    the size and instruction baselines, read from GitHub's record of it.

    Such a commit is the figures recording `measure.py record --from-run`
    makes, and needs no declaration where its baselines are held to a
    run's figures entry by entry (`figures_record`) or are read by nothing
    the reused evidence covers (the boards and the hosts' manifests): its
    bytes are checked, which says more than a declaration."""
    def recognised(sha):
        files = api("commits/%s" % sha).get("files")
        return bool(files) and len(files) < COMMIT_FILES and all(
            MEASURED_BASELINES.fullmatch(found.get("filename", ""))
            and found.get("status") in ("modified", "added") for found in files)
    return recognised


def decide(event_name, event, api, key_of, checked_out, workflow, required, now,
           moves_of=no_moves, recording=None):
    """(reuse, reason).  API(path) answers GitHub's REST API; KEY_OF(rev).

    The record is GitHub's own: a run of WORKFLOW from a push to a branch
    of this repository, main or another.  Nothing a pull request can write
    -- a cache, an artifact, a file -- is consulted, and the key holds the
    workflow a branch's run executed to the one this checkout carries.

    A run that reported figures no baseline records (MOVES_OF), or whose
    tree differs in the size and instruction baselines too, is reused only
    by a commit that records its figures: RECORDING(run, base, moves)
    answers (same, recorded, why), whether the trees differ in nothing else
    and whether this tree's baselines hold the run's figures, read from its
    artifacts (D2854), RECORDED None when those artifacts do not hold every
    figure MOVES reports.  Main's push of a tree whose newest such run's
    figures it does not record raises Unrecorded.  A run whose report of
    its moves could not be read is no pass to reuse.
    """
    tips, why = tips_of(event_name, event, checked_out)
    if tips is None:
        return False, why
    here = key_of("HEAD")
    runs = api("actions/workflows/%s/runs?event=push&status=success&per_page=30"
               % workflow)
    reasons = []
    for run in runs.get("workflow_runs", []):
        listing = run_jobs(api, run["id"])
        if not full_run(run, listing, required, now, api):
            continue
        base = run["head_sha"]
        moves = moves_of(run, listing)
        records = ""
        if "unreadable" in moves:
            #  What it moved is not known, so no tree can be shown to
            #  record it: every lane runs (V6-17).
            reasons.append("%s: its record of the figures no baseline records"
                           " could not be read" % base[:12])
            continue
        if key_of(base) != here or moves:
            same, recorded, why = recording(run, base, moves) if recording else (
                False, False, "")
            if not same:
                reasons.append("%s: more than the explanatory files differ"
                               % base[:12])
                continue
            #  The baselines are held to the run's figures below, so a
            #  commit recording them alone needs no declaration.
            missing = [problem for tip in tips
                       for problem in undeclared(api("compare/%s...%s" % (base, tip)),
                                                 recognised=records_only(api))]
            if missing:
                reasons.append("%s: %s" % (base[:12], ", ".join(missing)))
                continue
            if recorded is None:
                #  The figures are not the run's to record: no commit can.
                reasons.append("%s: %s" % (base[:12], why))
                continue
            if not recorded:
                if moves and main_push(event_name, event):
                    raise Unrecorded(
                        "%s reported figures no baseline records (%s), and this"
                        " tree does not record them: %s; main refuses it until"
                        " a commit does, `scripts/measure.py record --from-run %s`"
                        % (run["html_url"], describe_moves(moves), why, run["id"]))
                reasons.append("%s: %s" % (base[:12], why))
                continue
            records = ", whose figures this tree's baselines record"
        else:
            missing = [problem for tip in tips
                       for problem in undeclared(api("compare/%s...%s" % (base, tip)))]
            if missing:
                reasons.append("%s: %s" % (base[:12], ", ".join(missing)))
                continue
        return True, "reusing %s, which ran every lane on %s of %s%s" % (
            run["html_url"], base[:12], run["head_branch"], records)
    return False, "; ".join(reasons) or "no recent push run ran every lane"


def decide_release(event_name, event, api, release_key_of, checked_out,
                   workflow, required, now, moves_of=no_moves):
    """(reuse, reason): whether a release's flake-hash commit reuses a
    complete pass, its flake jobs running alone (D4339).

    The base is a run `decide` would take, every required job run and
    passed, that reported no figure a baseline does not record.  The tree
    differs from the base only where an explanatory edit may and in the
    two values RELEASE_PINS blank, which no lane but the flake jobs reads,
    and every commit since the base says `Gate: release hashes` or
    `Gate: explanatory`.  The flake jobs then run on this tree, so the
    hashes are held to the published archives here and not by the reuse.
    """
    tips, why = tips_of(event_name, event, checked_out)
    if tips is None:
        return False, why
    here = release_key_of("HEAD")
    runs = api("actions/workflows/%s/runs?event=push&status=success&per_page=30"
               % workflow)
    reasons = []
    for run in runs.get("workflow_runs", []):
        base = run["head_sha"]
        if release_key_of(base) != here:
            continue
        listing = run_jobs(api, run["id"])
        if not full_run(run, listing, required, now, api):
            continue
        if moves_of(run, listing):
            reasons.append("%s: it reported figures no baseline records" % base[:12])
            continue
        missing = [problem for tip in tips
                   for problem in undeclared(api("compare/%s...%s" % (base, tip)),
                                             (DECLARATION, RELEASE_DECLARATION))]
        if missing:
            reasons.append("%s: %s" % (base[:12], ", ".join(missing)))
            continue
        return True, ("release hashes: reusing %s, which ran every lane on %s"
                      " of %s; the flake jobs run" % (
                          run["html_url"], base[:12], run["head_branch"]))
    return False, "; ".join(reasons) or "no recent push run ran every lane on" \
        " a tree that differs from this one only in flake.nix's release pins"


def reuse_jobs(workflow):
    """The job names the gate WORKFLOW's text passes to `reuse`, in order."""
    import shlex
    commands = re.findall(r"gate_inputs\.py reuse gate\.yml(.*?)>>", workflow, re.S)
    if len(commands) != 1:
        raise ValueError("expected one literal gate reuse command, found %d"
                         % len(commands))
    names = shlex.split(commands[0].replace("\\\n", " "))
    if not names or len(set(names)) != len(names):
        raise ValueError("the reuse command names no jobs, or one twice")
    return names


def reused_run(why):
    """The id of the run a reuse reason names, or None."""
    found = re.search(r"reusing \S*/actions/runs/(\d+)", why)
    return int(found.group(1)) if found else None


def describe_moves(moves):
    """MOVES, {class: {target: count}}, in a line."""
    return ", ".join("%d %s on %s" % (count, kind, target)
                     for kind, targets in sorted(moves.items())
                     for target, count in sorted(targets.items())) or "none"


def moves_in(directories):
    """{class: {target: count}} of the moves.json files under DIRECTORIES,
    each key counted once however many copies of a file there are."""
    keys = {}
    for directory in directories:
        if not directory or not os.path.isdir(directory):
            continue
        for path in sorted(Path(directory).rglob(MOVES)):
            found = json.loads(path.read_text(encoding="utf-8"))
            for name in found.get("undeclared", []) + found.get("unrecorded", []):
                keys.setdefault(found["class"], set()).add(name)
    counts = {}
    for kind, names in keys.items():
        for name in names:
            #  A size or instruction key is `TARGET KEY`; a cycles key
            #  `BOARD/KEY`.
            target = name.split(" ", 1)[0] if " " in name else name.split("/", 1)[0]
            counts.setdefault(kind, {}).setdefault(target, 0)
            counts[kind][target] += 1
    return counts


def merged_moves(*all_moves):
    merged = {}
    for moves in all_moves:
        for kind, targets in moves.items():
            for target, count in targets.items():
                merged.setdefault(kind, {})[target] = max(
                    count, merged.get(kind, {}).get(target, 0))
    return merged


def reported_moves(api, listing):
    """What a run's aggregate recorded as figures no baseline records, from
    its `gate` job's annotation; {} when it recorded none."""
    for job in listing.get("jobs", []):
        if job.get("name") != "gate" or "id" not in job:
            continue
        for note in api("check-runs/%d/annotations?per_page=50" % job["id"]):
            if note.get("title") == MOVES_TITLE:
                try:
                    return json.loads(note.get("message", ""))
                except ValueError:
                    #  A record that cannot be read is not shown to be
                    #  empty: the run is taken as having moved.
                    return {"unreadable": {"annotation": 1}}
    return {}


def baseline_entries(read, rev, path):
    """The baseline file at PATH in REV, by READ(rev, path) -> text or None."""
    text = read(rev, path)
    return json.loads(text) if text else {}


def figures_record(read, base, figures, moved_keys, changed):
    """(recorded, why): whether HEAD's size and instruction baselines record
    the figures FIGURES, [(class, measured)], a run on BASE took.

    Every key the run reported moved is recorded with exactly its figure;
    every entry HEAD changed from BASE's holds exactly the run's figure, or
    is gone because no workload measures it any more; each baseline file
    of CHANGED, the paths BASE and HEAD differ in, is one the run measured.
    READ(rev, path) gives a file's text, or None.
    """
    measured_files = set()
    for kind, measured in figures:
        named = "sections" if kind == "size" else "instructions"
        for target, entries in measured.get("targets", {}).items():
            path = "compiler/tests/measure/baselines/%s.%s.json" % (target, kind)
            measured_files.add(path)
            old = baseline_entries(read, base, path)
            new = baseline_entries(read, "HEAD", path)
            before, after = old.get("entries", {}), new.get("entries", {})
            environment = measured.get("environments", {}).get(target)
            if new.get("environment") not in (old.get("environment"), environment):
                return False, "%s records an environment the run did not measure" % path
            for name in moved_keys.get(kind, ()):
                if name.split(" ", 1)[0] == target:
                    figure = entries.get(name.split(" ", 1)[1])
                    if figure is None or after.get(name.split(" ", 1)[1], {}).get(
                            named) != figure[named]:
                        return False, "%s does not record the run's figure" % name
            for name, entry in after.items():
                if before.get(name) != entry and (
                        name not in entries or entry != {named: entries[name][named]}):
                    return False, ("%s %s holds a figure the run did not measure"
                                   % (target, name))
            for name in set(before) - set(after):
                if name in entries:
                    return False, "%s %s, which the run measured, is gone" % (target, name)
    for path in changed:
        if MEASURED_BASELINES.fullmatch(path) and path not in measured_files:
            return False, "%s changed, which the run did not measure" % path
    return True, "this tree's baselines record the run's figures"


def board_jobs():
    """The jobs a boards pass consists of, every leg by its own name."""
    return ("board-bundles",) + tuple("board-%s" % port for port in BOARD_PORTS)


def passed_jobs(listing, names):
    """Whether LISTING is complete and each of NAMES ran once and passed."""
    jobs = complete(listing)
    if jobs is None:
        return False
    for name in names:
        found = [job for job in jobs if job["name"] == name]
        if len(found) != 1 or found[0].get("conclusion") != "success":
            return False
    return True


def recent_run(run, now):
    started = datetime.fromisoformat(run["run_started_at"].replace("Z", "+00:00"))
    return timedelta(0) <= now - started <= MAX_AGE


def board_runs(api, workflow):
    """This repository's successful runs of WORKFLOW on a board-scope
    event, newest first: dispatches, main's pushes and the schedule; and
    its failed dispatches, which `timing_alone` may still let stand."""
    runs = []
    for query in ("event=workflow_dispatch&status=success",
                  "event=push&branch=main&status=success",
                  "event=schedule&status=success",
                  "event=workflow_dispatch&status=failure"):
        runs += api("actions/workflows/%s/runs?%s&per_page=30"
                    % (workflow, query)).get("workflow_runs", [])
    return sorted(runs, key=lambda run: run["run_started_at"], reverse=True)


#  The aggregate's step that fails when a job before it did.  A failure in
#  any other of its steps, the boards' cycles comparison among them, is no
#  timing failure.
VERDICT_STEP = "Every job succeeded"


def timing_alone(listing):
    """Whether a failed run's LISTING failed in its timing alone: every job
    that did not pass or skip is a `measure-time` leg, one at least, or the
    aggregate, whose only failed step is its verdict on the jobs.  Main's
    push times nothing, so such a run's board legs and hosts' agreement are
    what main's own boards would show; whether its timing is
    acceptable is promotion's question."""
    jobs = complete(listing)
    if jobs is None:
        return False
    failed = [job for job in jobs
              if job.get("conclusion") not in ("success", "skipped")]
    if not any(job["name"] in TIMING_LEGS for job in failed):
        return False
    for job in failed:
        if job["name"] in TIMING_LEGS and job.get("conclusion") == "failure":
            continue
        if job["name"] != "gate":
            return False
        steps = [step.get("name", "") for step in job.get("steps") or []
                 if step.get("conclusion") not in ("success", "skipped")]
        if not steps or any(not name.startswith(VERDICT_STEP) for name in steps):
            return False
    return True


def cycles_recorded(read, figures, moved):
    """(recorded, why): whether HEAD's cycles baselines record each moved
    key of MOVED, `BOARD/KEY`, with the figure FIGURES, a run's
    measure-cycles figures, holds for it, as `timing.py record` writes it."""
    for name in sorted(moved):
        board, rest = name.split("/", 1)
        figure = figures.get("figures", {}).get(name)
        entry = baseline_entries(read, "HEAD", CYCLES_BASELINES % board).get(
            "entries", {}).get(rest)
        if figure is None or entry is None:
            return False, "%s is not recorded" % name
        if "limit" in figure or "limit" in entry:
            if entry.get("limit") != figure.get("limit"):
                return False, "%s records another limit" % name
        elif (entry.get("cycles"), entry.get("placement"), entry.get("clock")) != (
                figure.get("figure"), figure.get("placement"), figure.get("clock")):
            return False, "%s does not record the run's figure" % name
    return True, "this tree's cycles baselines record them"


def run_cycles(run_id):
    """(figures, moved keys) of run RUN_ID's measure-cycles artifact."""
    import tempfile
    where = Path(tempfile.mkdtemp(prefix="gate-cycles-"))
    subprocess.run(["gh", "run", "download", str(run_id), "--name", "measure-cycles",
                    "--dir", str(where)], check=True, capture_output=True)
    figures = json.loads((where / "figures.json").read_text(encoding="utf-8"))
    moves = where / MOVES
    found = json.loads(moves.read_text(encoding="utf-8")) if moves.exists() else {}
    return figures, set(found.get("undeclared", []) + found.get("unrecorded", []))


def boards_recording(run):
    """(recorded, why) for `decide_boards`: whether HEAD records the cycles
    RUN reported."""
    figures, moved = run_cycles(run["id"])
    return cycles_recorded(git_read, figures, moved)


def decide_boards(event_name, event, api, key_of, candidate_key_of,
                  checked_out, workflow, now, moves_of=no_moves, recording=None,
                  release_key_of=None, measured_key_of=None, emission_key_of=None):
    """(reuse, reason, url): whether main's push may take its boards from
    a passed board run (D1647).

    The run is one of this repository's, on a board-scope event, under a
    week old, successful, or a dispatch failed in its timing alone
    (`timing_alone`), with board-bundles and every leg run and passed
    in a complete listing, or its legs taken by identity (D2774) from a
    run in which they did (`with_legs`); a run that itself reused boards
    skipped them and is never one.  Its commit is the identical tree (every file, mode and
    path), or the software-reuse rule's explanatory base: the same key, an
    ancestor of the tip, every commit since it saying `Gate: explanatory`,
    or a release's flake-hash base (D4339): the same key less flake.nix's
    release pins (RELEASE_KEY_OF), every commit since it saying
    `Gate: release hashes` or `Gate: explanatory`; no board reads those
    pins; or a base whose tree differs from this one also in the size and
    instruction baselines (MEASURED_KEY_OF), which no board leg, bundle or
    determinism manifest reads, every commit since it declared or
    changing those baselines alone (`records_only`).  The software lanes'
    reuse holds those baselines to the figures of the pass it takes
    (D2854), so the batch's figures recording leaves main's push its
    boards and the hosts' agreement rather than running both again.  In
    the run the three hosts' determinism manifests ran and agreed (D4178),
    or the run took them from a run in which they did (D6020), its
    `hosts' manifests` annotation naming it, whose commit's emission key
    (EMISSION_KEY_OF) is the run's own; without EMISSION_KEY_OF no such
    run is followed.
    """
    if event_name != "push" or event.get("ref") != "refs/heads/main":
        return False, "only main's push takes a boards pass", ""
    tips, why = tips_of(event_name, event, checked_out)
    if tips is None:
        return False, why, ""
    whole, here = candidate_key_of("HEAD"), key_of("HEAD")
    reasons = []
    for run in board_runs(api, workflow):
        board_scope = run.get("event") in ("workflow_dispatch", "schedule") or (
            run.get("event") == "push" and run.get("head_branch") == "main")
        if not board_scope or not recent_run(run, now) \
                or run.get("conclusion") not in ("success", "failure") \
                or run.get("conclusion") == "failure" \
                and run.get("event") != "workflow_dispatch":
            continue
        base = run["head_sha"]
        if candidate_key_of(base) != whole:
            recognised = None
            if key_of(base) == here:
                declarations = (DECLARATION,)
            elif release_key_of is not None \
                    and release_key_of(base) == release_key_of("HEAD"):
                declarations = (DECLARATION, RELEASE_DECLARATION)
            elif measured_key_of is not None \
                    and measured_key_of(base) == measured_key_of("HEAD"):
                declarations, recognised = (DECLARATION,), records_only(api)
            else:
                reasons.append("%s: the tree differs" % base[:12])
                continue
            missing = [problem for tip in tips
                       for problem in undeclared(api("compare/%s...%s" % (base, tip)),
                                                 declarations, recognised)]
            if missing:
                reasons.append("%s: %s" % (base[:12], ", ".join(missing)))
                continue
        listing = run_jobs(api, run["id"])
        if run["conclusion"] == "failure" and not timing_alone(listing):
            reasons.append("%s: run %s failed in more than its timing"
                           % (base[:12], run["id"]))
            continue
        legs_from = manifests_from = None
        if not passed_jobs(listing, board_jobs()):
            #  A run that took its legs by identity (D2774) skipped them;
            #  the run it took them from ran them.
            followed, legs_from = with_legs(api, run, listing, workflow)
            if followed is None or not passed_jobs(followed, board_jobs()):
                reasons.append("%s: run %s did not run and pass every board job,"
                               " nor took them: %s" % (base[:12], run["id"],
                                                       legs_from))
                continue
        #  The run that stands in for main's boards stands in for the
        #  three hosts' agreement too (D4178), so one that did not compare
        #  them, nor took them from a run of its emission inputs (D6020),
        #  is no such run.
        agreed, why_not = manifests_source(api, run, listing, now)
        if agreed is not None and agreed is not run and (
                emission_key_of is None
                or emission_key_of(agreed["head_sha"]) != emission_key_of(base)):
            agreed, why_not = None, (
                "run %s took its manifests from run %s, whose emission inputs"
                " are not its own" % (run["id"], agreed["id"]))
        if agreed is None:
            reasons.append("%s: %s" % (base[:12], why_not))
            continue
        if agreed is not run:
            manifests_from = agreed
        #  A branch's dispatch reports cycles no baseline records and
        #  passes; main takes its boards only with those cycles recorded
        #  (D2854), and its push refuses the tree otherwise.
        cycles = {kind: targets for kind, targets in moves_of(run, listing).items()
                  if kind in ("cycles", "unreadable")}
        if cycles:
            recorded, why = recording(run) if recording else (
                False, "nothing reads its figures")
            if not recorded:
                raise Unrecorded(
                    "%s, whose boards this tree's would be, reported cycles no"
                    " baseline records (%s): %s; main refuses the tree until a"
                    " commit records them, `environments/boards/timing.py record`"
                    " of its measure-cycles artifact"
                    % (run["html_url"], describe_moves(cycles), why))
        return True, "reusing the boards of %s, which ran them on %s%s%s" % (
            run["html_url"], base[:12],
            ", its legs taken from %s" % legs_from["html_url"]
            if legs_from else "",
            ", its hosts' manifests taken from %s" % manifests_from["html_url"]
            if manifests_from else ""), run["html_url"]
    return False, "; ".join(reasons) or "no recent run passed the boards", ""


def decide_unmoved(event_name, sha, api, workflow, now):
    """(reuse, reason, url): whether the schedule may leave its boards and
    timing out because main has not moved since a passed schedule run
    (D2775).

    The run is this repository's schedule run of SHA itself under a week
    old, successful, whose board jobs and timing legs ran and passed; one
    that itself left them out never counts, so an unmoved main still runs
    once a week.  It also emitted the three hosts' manifests and they
    agreed (D4178), which the schedule's own run would otherwise do.
    """
    if event_name != "schedule":
        return False, "only the schedule leaves out an unmoved main", ""
    runs = api("actions/workflows/%s/runs?event=schedule&status=success&per_page=30"
               % workflow).get("workflow_runs", [])
    for run in runs:
        if run.get("event") != "schedule" or run.get("head_sha") != sha \
                or not recent_run(run, now) or run.get("conclusion") != "success":
            continue
        if passed_jobs(run_jobs(api, run["id"]),
                       board_jobs() + TIMING_LEGS + AGREEMENT):
            return True, "main has not moved since %s ran its boards on %s" % (
                run["html_url"], sha[:12]), run["html_url"]
    return False, "no passed schedule run under a week old ran %s" % sha[:12], ""


def normalised(path, data):
    """DATA, the bytes of a bundle file at PATH, less what names the tree."""
    name = path.rsplit("/", 1)[-1]
    if name in NAMES_THE_TREE:
        value = json.loads(data)
        for field in NAMES_THE_TREE[name]:
            value.pop(field, None)
        return json.dumps(value, sort_keys=True).encode("utf-8")
    if name == "commands.json":
        #  Each command's wall time, the build's own clock.
        value = [{field: entry[field] for field in entry if field != "seconds"}
                 for entry in json.loads(data)]
        return json.dumps(value, sort_keys=True).encode("utf-8")
    return data


def digest_rows(rows):
    digest = hashlib.sha256()
    for row in rows:
        digest.update(row.encode("utf-8", "surrogateescape") + b"\0")
    return digest.hexdigest()


def workflow_jobs_text(text, names=BOARD_WORKFLOW_JOBS):
    """The lines of each job in NAMES of the workflow TEXT, comments left out.

    A job runs from its `  NAME:` line to the next job's; a line that is
    only a comment says nothing a runner does.
    """
    found, current = {}, None
    in_jobs = False
    for line in text.splitlines():
        if line == "jobs:":
            in_jobs = True
            continue
        if not in_jobs:
            continue
        heading = re.fullmatch(r"  ([A-Za-z0-9_-]+):", line)
        if heading:
            current = heading[1] if heading[1] in names else None
            if current is not None:
                found[current] = []
        if current is not None and not line.lstrip().startswith("#"):
            found[current].append(line)
    missing = [name for name in names if name not in found]
    if missing:
        raise ValueError("the workflow has no job %s" % ", ".join(missing))
    return [line for name in names for line in found[name]]


def board_identity(directory, workflow_text, tree_rows):
    """DIRECTORY's board identity (D2774), a dict of its parts' digests.

    DIRECTORY is board-bundles' output, timing/ under it on a timed event;
    WORKFLOW_TEXT is gate.yml's; TREE_ROWS are `entries` of the commit.
    `images` covers every bundle file but provenance.json and files.sha256,
    which name the run, `timing` the timing bundle's, or None when the
    event built none; the metadata in them by `normalised`.
    """
    directory = Path(directory)
    images, timing = [], []
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory).as_posix()
        if not path.is_file() or relative in ("provenance.json", "files.sha256"):
            continue
        data = normalised(relative, path.read_bytes())
        row = "%s %s" % (hashlib.sha256(data).hexdigest(), relative)
        (timing if relative.startswith("timing/") else images).append(row)
    if not images:
        raise ValueError("no bundles under %s" % directory)
    harness, records = [], []
    for mode, kind, name, path in tree_rows:
        decoded = path.decode("utf-8", "surrogateescape")
        if not decoded.startswith(HARNESS_ROOTS):
            continue
        row = "%s %s %s %s" % (mode.decode(), kind.decode(), name.decode(), decoded)
        (records if RECORDS.fullmatch(decoded) else harness).append(row)
    return {"format": 1, "images": digest_rows(images),
            "timing": digest_rows(timing) if timing else None,
            "harness": digest_rows(harness), "records": digest_rows(records),
            "workflow": digest_rows(workflow_jobs_text(workflow_text))}


def identity_differences(ours, theirs):
    """The parts of the identity THEIRS does not share with OURS.

    When this run built timing images, the other run must have timed the
    same ones; when it built none, the other run's timing is not read.
    """
    if not isinstance(theirs, dict) or theirs.get("format") != ours["format"]:
        return ["the identity's format"]
    differ = [part for part in IDENTITY_PARTS if theirs.get(part) != ours[part]]
    if ours["timing"] is not None and theirs.get("timing") != ours["timing"]:
        differ.append("timing" if theirs.get("timing") else "timing (it did not time)")
    return differ


def job_notes(api, run_id, job, pages=60):
    """JOB's annotations, JOB a job of run RUN_ID's latest attempt.

    A re-run of failed jobs carries a passed job into the new attempt
    under a new id with its old start and no annotations: batch 24's
    dispatch 48247901904 listed board-bundles in attempt 2 with none,
    and its identity only on attempt 1's.  So when JOB has none and is
    such a copy, the annotations of the attempt that ran it are read."""
    notes = api("check-runs/%d/annotations?per_page=50" % job["id"])
    if notes or job.get("run_attempt", 1) <= 1 or run_id is None:
        return notes
    for page in range(1, pages + 1):
        batch = api("actions/runs/%d/jobs?filter=all&per_page=%d&page=%d"
                    % (int(run_id), PAGE, page)).get("jobs", [])
        for other in batch:
            if other.get("name") == job["name"] and "id" in other \
                    and other.get("run_attempt", 1) < job["run_attempt"] \
                    and other.get("started_at") == job.get("started_at") \
                    and other.get("conclusion") == job.get("conclusion"):
                return api("check-runs/%d/annotations?per_page=50" % other["id"])
        if not batch:
            break
    return notes


def noted(notes, title):
    """The JSON value of the annotation TITLE among NOTES, or None."""
    for note in notes:
        if note.get("title") == title:
            try:
                return json.loads(note.get("message", ""))
            except ValueError:
                return None
    return None


def recorded_identity(api, job, run_id=None):
    """The board identity JOB, a board-bundles job of run RUN_ID, wrote as
    an annotation."""
    return noted(job_notes(api, run_id, job), IDENTITY_TITLE)


def board_scope_run(run):
    """Whether RUN is of an event that runs the boards: a dispatch, the
    schedule, or main's push."""
    return run.get("event") in ("workflow_dispatch", "schedule") or (
        run.get("event") == "push" and run.get("head_branch") == "main")


def with_legs(api, run, listing, workflow):
    """(LISTING with the board legs RUN took by identity (D2774) read from
    the run it took them from, that run), or (None, why).

    In RUN `board-bundles` passed and every board leg was skipped.  The
    run its `board legs` annotation names, or, for a run from before that
    annotation, any run the same conditions admit, is the one
    `decide_legs` would have taken when `board-bundles` ran: a run of a
    board-scope event that succeeded, started before that job and under
    MAX_AGE before it, whose complete listing ran and passed board-bundles
    and every leg, so it took none itself, and whose recorded identity has
    every part of RUN's, its timing too when RUN timed.  Those legs then
    stand in RUN's listing for the skipped ones, as `with_kept` follows a
    kept job; RUN's aggregate held their evidence to that run already.
    """
    jobs = complete(listing)
    if jobs is None:
        return None, "its listing is incomplete"
    bundles = [job for job in jobs if job["name"] == "board-bundles"]
    legs = [job for job in jobs
            if job["name"].startswith("board-") and job["name"] != "board-bundles"]
    if len(bundles) != 1 or bundles[0].get("conclusion") != "success" or not legs \
            or any(leg.get("conclusion") != "skipped" for leg in legs):
        return None, "it did not take its legs"
    notes = job_notes(api, run["id"], bundles[0])
    ours = noted(notes, IDENTITY_TITLE)
    if not isinstance(ours, dict) or "timing" not in ours:
        return None, "it recorded no board identity"
    decided = started({"run_started_at": bundles[0].get("started_at")
                       or run["run_started_at"]})
    named = noted(notes, LEGS_TITLE)
    if named is not None:
        try:
            sources = [api("actions/runs/%d" % int(named["run"]))]
        except (TypeError, ValueError, KeyError):
            return None, "its board legs annotation is unreadable"
    else:
        sources = board_runs(api, workflow)
    for source in sources:
        if str(source.get("id")) == str(run["id"]) or not board_scope_run(source) \
                or source.get("conclusion") != "success" \
                or not timedelta(0) < decided - started(source) <= MAX_AGE:
            continue
        found = run_jobs(api, source["id"])
        if not passed_jobs(found, board_jobs()):
            continue
        theirs = recorded_identity(
            api, [job for job in found["jobs"] if job["name"] == "board-bundles"][0],
            source["id"])
        if theirs is None or identity_differences(ours, theirs):
            continue
        taken = [job for job in found["jobs"] if job["name"] in board_jobs()[1:]]
        kept = [job for job in jobs if job not in legs]
        return {"total_count": len(kept) + len(taken), "jobs": kept + taken}, source
    return None, "no run it could have taken its legs from has its identity"


def decide_legs(event_name, ref, own_run, identity, api, workflow, now):
    """(reuse, reason, run_id, url): whether this run's board legs may be
    taken from a passed run of the same board identity (D2774).

    The run is one of this repository's on a board-scope event, under a
    week old, successful, with board-bundles and every leg run and passed
    in a complete listing, whose board-bundles recorded an identity whose
    every part is this run's.  A run that itself took its legs skipped them
    and is never one.  The schedule always runs its legs.
    """
    if event_name == "schedule" or not (event_name == "workflow_dispatch" or (
            event_name == "push" and ref == "refs/heads/main")):
        return False, "a %s run always runs its legs" % event_name, "", ""
    reasons = []
    for run in board_runs(api, workflow):
        board_scope = run.get("event") in ("workflow_dispatch", "schedule") or (
            run.get("event") == "push" and run.get("head_branch") == "main")
        if str(run["id"]) == str(own_run) or not board_scope \
                or not recent_run(run, now) or run.get("conclusion") != "success":
            continue
        listing = run_jobs(api, run["id"])
        if run["conclusion"] == "failure" and not timing_alone(listing):
            reasons.append("%s: run %s failed in more than its timing"
                           % (run["head_sha"][:12], run["id"]))
            continue
        if not passed_jobs(listing, board_jobs()):
            reasons.append("run %s did not run and pass every board job" % run["id"])
            continue
        bundles = [job for job in listing["jobs"] if job["name"] == "board-bundles"]
        theirs = recorded_identity(api, bundles[0], run["id"])
        if theirs is None:
            reasons.append("run %s recorded no board identity" % run["id"])
            continue
        differ = identity_differences(identity, theirs)
        if differ:
            reasons.append("run %s: %s differ" % (run["id"], ", ".join(differ)))
            continue
        return True, ("taking the legs of %s, on %s, whose images, harness,"
                      " records and board jobs are this run's%s" % (
                          run["html_url"], run["head_sha"][:12],
                          " and its timing images too" if identity["timing"] else "")
                      ), str(run["id"]), run["html_url"]
    return False, "; ".join(reasons) or "no recent run passed the boards", "", ""


def timing_base(api, sha):
    """The commit `measure.py base` times SHA against, as main stands now:
    SHA's parent when SHA is main's tip, else its merge base with main."""
    compared = api("compare/main...%s" % sha)
    if compared["base_commit"]["sha"] == sha:
        return api("commits/%s" % sha)["parents"][0]["sha"]
    return compared["merge_base_commit"]["sha"]


def decide_timing(event_name, branch, sha, api, key_of, workflow, now):
    """(reuse, reason, url): whether a dispatch may leave out timing because
    a dispatch of the same key was timed on its branch (D1649).

    The run is a successful dispatch of this repository on BRANCH under a
    week old, whose measure-time legs ran and passed in a complete listing;
    its success says the boards' cycles comparison passed too.  The key
    is the gate's, which leaves out only what no lane reads, so the timed
    compiler, bundles and measuring scripts are the same; no declaration
    is needed, because nothing the timing reads differs.  The timing also
    reads its base, the compiler it is paired with and the baselines it is
    held to, so the two runs' bases, found as `measure.py base` finds them,
    must have the same key too.
    """
    if event_name != "workflow_dispatch":
        return False, "only a dispatch takes an earlier timing", ""
    here = key_of("HEAD")
    runs = api("actions/workflows/%s/runs?event=workflow_dispatch&branch=%s"
               "&status=success&per_page=30" % (workflow, branch))
    for run in runs.get("workflow_runs", []):
        if run.get("head_branch") != branch or not recent_run(run, now) \
                or run.get("conclusion") != "success":
            continue
        if key_of(run["head_sha"]) != here:
            continue
        if key_of(timing_base(api, run["head_sha"])) != \
                key_of(timing_base(api, sha)):
            continue
        if passed_jobs(run_jobs(api, run["id"]), TIMING_LEGS):
            return True, "timed by %s on %s" % (
                run["html_url"], run["head_sha"][:12]), run["html_url"]
    return False, "no dispatch on %s timed this key" % branch, ""


class Unanswered(Exception):
    """A request GitHub did not answer; the text names the request."""



# ------------------------------------------- jobs kept across a fix push

#  A job that passed on an ancestor of a branch push is kept, not run
#  again, when no input its lanes declare in .github/gate-lanes.json
#  changed since (D4318).  Never kept: the jobs that always run, the
#  physical and timing jobs, the flake job, which runs alone on a commit
#  that records the flake's hash, and the aggregate.
NEVER_KEPT = ("documents", "scripts", "flake", "gate") + PHYSICAL + TIMING
#  The jobs whose comparisons report a figure no baseline records (D2854):
#  kept only from a run that reported none, so a move is never carried
#  past the run that measured it.
MEASURING = ("measure-size", "darwin-host-release", "freebsd", "cortex-m")
#  A head commit with this line runs every job: a phase gate's complete gate.
COMPLETE = re.compile(r"^Gate: complete$", re.M)
#  Runs of the branch read, newest first, for each job's last run.
KEEP_RUNS = 12
KEPT_TITLE = "kept jobs"
LANES = Path(__file__).resolve().parents[1] / ".github/gate-lanes.json"


def gate_history():
    """scripts/gate_history.py, whose `expand` and `matches` read the lane
    table's globs."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "gate_history", Path(__file__).resolve().parent / "gate_history.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def units(table):
    """{job: {names, globs, needs, always}}: the lane table by the
    workflow's job, the unit a job-level `if` keeps.  A job holding several
    lanes, a matrix whose legs are lanes of their own, is reached through
    any of them, and needs the jobs its lanes need."""
    history = gate_history()
    lanes, out = table["lanes"], {}
    for lane, row in lanes.items():
        unit = out.setdefault(row["job"], {"names": [], "globs": [], "needs": set(),
                                           "always": False})
        unit["names"].extend(row["jobs"])
        unit["globs"].extend(history.expand(row.get("inputs", []), table.get("sets", {})))
        unit["needs"].update(lanes[need]["job"] for need in row.get("needs", [])
                             if lanes[need]["job"] != row["job"])
        unit["always"] = unit["always"] or bool(row.get("always"))
    return out


def ran_legs(unit, listing):
    """UNIT's legs in a run's LISTING that ran: neither skipped nor missing."""
    return [job for job in listing.get("jobs", [])
            if job.get("name") in unit["names"] and job.get("conclusion") != "skipped"]


def closed(found, table_units):
    """FOUND, the jobs that must run, with every job needing one of them,
    whose verdict the rerun can change, and then every job one of those
    needs, whose artifacts it takes in this run."""
    run = set(found)
    while True:
        more = {job for job, unit in table_units.items()
                if job not in run and unit["needs"] & run}
        if not more:
            break
        run |= more
    stack = list(run)
    while stack:
        for need in table_units.get(stack.pop(), {}).get("needs", ()):
            if need not in run:
                run.add(need)
                stack.append(need)
    return run


def plan_keep(table_units, candidates, changed_since, moves_of=no_moves):
    """({job: run}, {job: why}): the jobs kept and why each other one runs.

    CANDIDATES are (run, listing), the branch's earlier push runs whose
    commits are ancestors of this one, newest first.  A job is taken from
    the newest of them in which it ran, never from one that kept or reused
    it: kept when every leg it ran there passed, no path CHANGED_SINCE(sha)
    names reaches its lanes' inputs, and, for a measuring job, the run
    reported no figure no baseline records.  Whatever must run takes with
    it every job needing it and every job it needs (`closed`).
    """
    history = gate_history()
    source, why = {}, {}
    for job, unit in sorted(table_units.items()):
        if unit["always"] or job in NEVER_KEPT:
            why[job] = "never kept"
            continue
        for run, listing in candidates:
            legs = ran_legs(unit, listing)
            if not legs:
                continue
            failed = [leg["name"] for leg in legs if leg.get("conclusion") != "success"]
            if failed:
                why[job] = "%s did not pass in run %s" % (", ".join(sorted(failed)), run["id"])
            elif job in MEASURING and moves_of(run, listing):
                why[job] = "run %s reported figures no baseline records" % run["id"]
            else:
                path = history.reaches(changed_since(run["head_sha"]), unit["globs"])
                if path:
                    why[job] = "%s changed since run %s" % (path, run["id"])
                else:
                    source[job] = run
            break
        else:
            why[job] = "no earlier run of the branch ran it"
    run_set = closed(set(why), table_units)
    for job in sorted(run_set - set(why)):
        why[job] = "runs with a job it needs or that needs it"
    return {job: run for job, run in source.items() if job not in run_set}, why


def keeping_event(event_name, event, head_message):
    """Why this event keeps nothing, or None when it may keep jobs."""
    if event_name != "push":
        return "a %s run keeps nothing" % event_name
    ref = event.get("ref", "")
    if not ref.startswith("refs/heads/"):
        return "only a branch push keeps jobs"
    if ref == "refs/heads/main":
        return "main's push keeps nothing"
    if COMPLETE.search(head_message or ""):
        return "the head declares `Gate: complete`: every job runs"
    return None


def branch_candidates(api, workflow, branch, own_run, is_ancestor, now):
    """(run, listing) of BRANCH's earlier push runs whose commits are
    ancestors of this one, under a week old, newest first."""
    runs = api("actions/workflows/%s/runs?event=push&branch=%s&per_page=%d"
               % (workflow, urllib.parse.quote(branch, safe=""), KEEP_RUNS))
    out = []
    for run in runs.get("workflow_runs", []):
        if str(run.get("id")) == str(own_run) or run.get("status") != "completed" \
                or run.get("head_branch") != branch or not recent_push(run, now) \
                or not is_ancestor(run["head_sha"]):
            continue
        out.append((run, run_jobs(api, run["id"])))
    return out


def leg_minutes(legs):
    total = 0.0
    for leg in legs:
        try:
            started = datetime.fromisoformat(leg["started_at"].replace("Z", "+00:00"))
            ended = datetime.fromisoformat(leg["completed_at"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        total += max(0.0, (ended - started).total_seconds() / 60)
    return total


def keep_summary(kept, why, table_units, candidates):
    """The step summary: each kept job, the run it is taken from and its
    minutes there, then why each other job runs."""
    listings = {run["id"]: listing for run, listing in candidates}
    lines = ["## Jobs kept across a fix push", ""]
    if not kept:
        lines.append("None: every job runs.")
    total = 0.0
    for job, run in sorted(kept.items()):
        minutes = leg_minutes(ran_legs(table_units[job], listings.get(run["id"], {})))
        total += minutes
        lines.append("- %s: kept from %s (%s), %.0f job-minutes there"
                     % (job, run.get("html_url", run["id"]), run["head_sha"][:12], minutes))
    if kept:
        lines.append("")
        lines.append("%d jobs kept, %.0f job-minutes." % (len(kept), total))
    lines.extend(["", "Run here:", ""])
    lines.extend("- %s: %s" % (job, reason) for job, reason in sorted(why.items()))
    return "\n".join(lines) + "\n", total


def confirm_kept(kept, table_units, api):
    """Problems with KEPT, {job: run id}: each job must have passed, every
    leg it ran, in the run it is taken from, read again from GitHub."""
    problems, listings = [], {}
    for job, run_id in sorted(kept.items()):
        unit = table_units.get(job)
        if unit is None or job in NEVER_KEPT or unit["always"]:
            problems.append("%s is kept, but it is a job that is never kept" % job)
            continue
        try:
            if run_id not in listings:
                listings[run_id] = run_jobs(api, int(run_id))
        except (Unanswered, ValueError) as error:
            problems.append("%s is kept from run %s, which could not be read: %s"
                            % (job, run_id, error))
            continue
        legs = ran_legs(unit, listings[run_id])
        if complete(listings[run_id]) is None or not legs or any(
                leg.get("conclusion") != "success" for leg in legs):
            problems.append("%s is kept from run %s, in which it did not pass"
                            % (job, run_id))
    return problems


def emission_globs(table=None):
    """The paths whose change reaches the determinism manifests: the globs
    of the lane table's MANIFEST_LANES, expanded (D6020)."""
    table = table or json.loads(LANES.read_text(encoding="utf-8"))
    history = gate_history()
    globs = []
    for lane in MANIFEST_LANES:
        globs.extend(history.expand(table["lanes"][lane].get("inputs", []),
                                    table.get("sets", {})))
    return list(dict.fromkeys(globs))


def unread_markdown(table=None):
    """The Markdown files under the compiler's sources and the library's
    roots, the lane table's `library` set, which no build and no
    compilation reads (D6020)."""
    table = table or json.loads(LANES.read_text(encoding="utf-8"))
    roots = ["compiler/ada"] + [glob[:-3] for glob in table["sets"]["library"]
                                if glob.endswith("/**")]
    return re.compile(r"(?:%s)/(?:[^/]+/)*[^/]+\.md"
                      % "|".join(re.escape(root) for root in roots))


def workflow_emission_text(text):
    """What of gate.yml TEXT reaches the manifests: its lines before
    `jobs:` and its determinism job's, comments left out."""
    head = []
    for line in text.splitlines():
        if line == "jobs:":
            break
        if not line.lstrip().startswith("#"):
            head.append(line)
    return head + workflow_jobs_text(text, (DETERMINISM,))


def emission_key(rev="HEAD", cwd=None, globs=None, unread=None, read=None):
    """REV's emission key (D6020): every tracked path a glob of GLOBS
    (`emission_globs`) reaches, by mode, type and blob, less UNREAD
    (`unread_markdown`), and gate.yml by `workflow_emission_text`.  Two
    commits with one key give every host's debug compiler the same
    sources, toolchain, library, fixtures and emitting script, so the same
    manifests.  READ(rev, path) reads a blob, `git_read` by default."""
    globs = emission_globs() if globs is None else globs
    unread = unread_markdown() if unread is None else unread
    read = read or (lambda rev, path: git_read(rev, path) if cwd is None else
                    subprocess.run(["git", "show", "%s:%s" % (rev, path)], cwd=cwd,
                                   check=True, capture_output=True, text=True).stdout)
    history = gate_history()
    rows = []
    for mode, kind, name, path in entries(rev, cwd):
        decoded = path.decode("utf-8", "surrogateescape")
        if decoded == GATE_WORKFLOW:
            text = read(rev, decoded)
            if text is None:
                raise ValueError("%s has no %s" % (rev, GATE_WORKFLOW))
            name = b"jobs:" + digest_rows(workflow_emission_text(text)).encode()
        elif unread.fullmatch(decoded) or history.reaches([decoded], globs) is None:
            continue
        rows.append("%s %s %s %s" % (mode.decode(), kind.decode(),
                                     name.decode(), decoded))
    return digest_rows(rows)


def inputs_notes(api, run, listing):
    """The annotations of RUN's `inputs` job, from its LISTING."""
    jobs = [job for job in (listing.get("jobs") or []) if job.get("name") == "inputs"]
    if len(jobs) != 1 or "id" not in jobs[0]:
        return []
    return job_notes(api, run["id"], jobs[0])


def manifests_source(api, run, listing, now=None):
    """(RUN, None) when its LISTING ran and passed the three hosts'
    manifests and `agree`; else (the run RUN's `hosts' manifests`
    annotation names, None) when that run did, under MAX_AGE before NOW
    (D6020); else (None, why)."""
    if passed_jobs(listing, AGREEMENT):
        return run, None
    named = noted(inputs_notes(api, run, listing), MANIFESTS_TITLE)
    if named is None:
        return None, "run %s did not run and pass the three hosts' manifests" % run["id"]
    try:
        source = api("actions/runs/%d" % int(named["run"]))
    except (TypeError, ValueError, KeyError):
        return None, "run %s's %s annotation is unreadable" % (run["id"], MANIFESTS_TITLE)
    if now is not None and not recent_run(source, now):
        return None, ("run %s took its manifests from run %s, more than a week"
                      " old" % (run["id"], named.get("run")))
    if str(source.get("id")) == str(run["id"]) \
            or not passed_jobs(run_jobs(api, source["id"]), AGREEMENT):
        return None, ("run %s took its manifests from run %s, which did not run"
                      " and pass them" % (run["id"], named.get("run")))
    return source, None


def decide_manifests(event_name, scope_found, own_run, api, emission_key_of,
                     workflow, now):
    """(reuse, reason, url): whether a boards dispatch may take the three
    hosts' determinism manifests and their agreement from a passed run
    (D6020).

    The run is one of this repository's on a board-scope event, under a
    week old, successful or a dispatch failed in its timing alone, whose
    complete listing ran and passed every manifest leg and `agree`, so it
    took none itself; and its commit's emission key (`emission_key`) is
    this tree's.  The schedule and main's push always emit their own, as
    does a dispatch that runs the software lanes.
    """
    if event_name != "workflow_dispatch" or not scope_found.get("manifests_reusable"):
        return False, "a %s run of this scope emits its own manifests" % event_name, ""
    here = emission_key_of("HEAD")
    reasons = []
    for run in board_runs(api, workflow):
        if str(run["id"]) == str(own_run) or not board_scope_run(run) \
                or not recent_run(run, now) \
                or run.get("conclusion") not in ("success", "failure") \
                or run.get("conclusion") == "failure" \
                and run.get("event") != "workflow_dispatch":
            continue
        base = run["head_sha"]
        if emission_key_of(base) != here:
            reasons.append("%s: its emission inputs differ" % base[:12])
            continue
        listing = run_jobs(api, run["id"])
        if run["conclusion"] == "failure" and not timing_alone(listing):
            reasons.append("%s: run %s failed in more than its timing"
                           % (base[:12], run["id"]))
            continue
        if not passed_jobs(listing, AGREEMENT):
            reasons.append("%s: run %s did not run and pass the three hosts'"
                           " manifests" % (base[:12], run["id"]))
            continue
        return True, ("taking the three hosts' manifests of %s, on %s, whose"
                      " emission inputs are this tree's" % (run["html_url"], base[:12])
                      ), run["html_url"]
    return False, "; ".join(reasons) or "no recent run passed the three hosts' manifests", ""


def run_id_of(url):
    """The run id at the end of a run's URL, or None."""
    found = re.search(r"/(\d+)$", url or "")
    return int(found.group(1)) if found else None


def asked(path, fetch, tries=TRIES, pause=PAUSE, sleep=time.sleep):
    """FETCH(PATH)'s answer, asked again while GitHub answers a server error.

    A 5xx status is GitHub's own failure and often passes: it is asked up
    to TRIES times.  Any other failure to get an answer is not repeated.
    Either way the request that failed is named, for the run's log.
    """
    for attempt in range(1, tries + 1):
        try:
            return fetch(path)
        except urllib.error.HTTPError as error:
            said = "HTTP %d %s" % (error.code, error.reason)
            if not 500 <= error.code <= 599:
                raise Unanswered("GET %s: %s" % (path, said)) from error
            if attempt == tries:
                raise Unanswered("GET %s: %s, asked %d times"
                                 % (path, said, tries)) from error
            print("gate_inputs: GET %s: %s; asking again (%d of %d)"
                  % (path, said, attempt + 1, tries), file=sys.stderr)
            sleep(pause * attempt)
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            raise Unanswered("GET %s: %s: %s" % (
                path, type(error).__name__, error)) from error


def fetch_github(path):
    url = "%s/repos/%s/%s" % (os.environ["GITHUB_API_URL"],
                              os.environ["GITHUB_REPOSITORY"], path)
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
        "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


ANSWERS = {}


def github(path):
    """GitHub's answer for PATH, asked once per process: the reuse check's
    two deciders read the same listings."""
    if path not in ANSWERS:
        ANSWERS[path] = asked(path, fetch_github)
    return ANSWERS[path]


def checkout():
    """The checked-out commit and its parents, which a shallow clone still names."""
    text = subprocess.run(["git", "cat-file", "commit", "HEAD"], check=True,
                          stdout=subprocess.PIPE, text=True).stdout
    header = text.split("\n\n", 1)[0].splitlines()
    sha = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                         stdout=subprocess.PIPE, text=True).stdout.strip()
    return sha, [line.split()[1] for line in header if line.startswith("parent ")]


FETCHED = {"HEAD"}


def prefetch(revs):
    """Fetch every one of REVS not yet here in one `git fetch`.

    The reuse check keys up to thirty runs' commits; fetched one by one,
    twice, they took two of the `inputs` job's two and a half minutes,
    which every other job waits for.  A failure is left to the one-by-one
    fetch, which reports it.
    """
    wanted = sorted(set(revs) - FETCHED)
    if wanted and subprocess.run(["git", "fetch", "-q", "--no-tags", "--depth=1",
                                  "origin", *wanted]).returncode == 0:
        FETCHED.update(wanted)


def fetched_key(rev, content_free=CONTENT_FREE, measured=False, release=False):
    if rev not in FETCHED:
        #  A commit already here, as in a local clone asking before a
        #  push (`would_reuse`), is not fetched again.
        if subprocess.run(["git", "cat-file", "-e", rev + "^{commit}"],
                          capture_output=True).returncode:
            subprocess.run(["git", "fetch", "-q", "--no-tags", "--depth=1",
                            "origin", rev], check=True)
        FETCHED.add(rev)
    return key(rev, content_free=content_free, measured=measured, release=release)


def git_read(rev, path):
    """PATH's text in REV, or None where REV has no such file."""
    shown = subprocess.run(["git", "show", "%s:%s" % (rev, path)],
                           capture_output=True, text=True)
    return shown.stdout if shown.returncode == 0 else None


def run_figures(run_id, patterns=("measure-size-*", "measure-instructions-*")):
    """([(class, measured)], {class: {key}}): the figures run RUN_ID's
    artifacts hold and the keys its comparisons reported, as `measure.py
    record --from-run` reads them."""
    import tempfile
    where = Path(tempfile.mkdtemp(prefix="gate-figures-"))
    for pattern in patterns:
        #  A measuring job the run kept (D4318) left no artifact in it, so a
        #  pattern may match nothing; `figures_record` then refuses a
        #  changed baseline the run did not measure.  Any other failure
        #  raises, and every lane runs.
        got = subprocess.run(["gh", "run", "download", str(run_id), "--pattern",
                              pattern, "--dir", str(where)], capture_output=True,
                             text=True)
        if got.returncode and "no artifact matches" not in got.stderr:
            raise subprocess.CalledProcessError(got.returncode, got.args,
                                                got.stdout, got.stderr)
    figures, moved = [], {}
    for path in sorted(where.rglob("*.json")):
        found = json.loads(path.read_text(encoding="utf-8"))
        if path.name == MOVES:
            moved.setdefault(found["class"], set()).update(
                found.get("undeclared", []) + found.get("unrecorded", []))
        elif path.name in ("size.json", "instructions.json"):
            figures.append((found.get("class", "size"), found))
    return figures, moved


def unheld_moves(moves, figures, moved):
    """Each size or instruction figure MOVES, {class: {target: count}} from
    the run's annotation, reports that FIGURES and MOVED, read from the
    run's artifacts, do not hold, as a line; [] when they hold all."""
    measured = {(kind, target) for kind, found in figures
                for target in found.get("targets", {})}
    held = {}
    for kind, names in moved.items():
        for name in names:
            target = name.split(" ", 1)[0]
            held[kind, target] = held.get((kind, target), 0) + 1
    return ["%d %s on %s" % (count, kind, target)
            for kind, targets in sorted(moves.items()) if kind in ("size", "instructions")
            for target, count in sorted(targets.items())
            if (kind, target) not in measured or held.get((kind, target), 0) < count]


def recording(run, base, moves=None):
    """(same, recorded, why) for `decide`: whether HEAD differs from BASE
    only where an explanatory edit or a recording may, and whether its
    baselines record the figures RUN's artifacts hold; RECORDED None when
    those artifacts do not hold every figure MOVES, the run's annotation,
    reports, as when a job the run kept measured them in another run."""
    if fetched_key(base, measured=True) != fetched_key("HEAD", measured=True):
        return False, False, "more than the explanatory files and the baselines differ"
    changed = subprocess.run(["git", "diff", "--name-only", "-z", base, "HEAD"],
                             check=True, capture_output=True, text=True).stdout
    figures, moved = run_figures(run["id"])
    unheld = unheld_moves(moves or {}, figures, moved)
    if unheld:
        return True, None, ("its artifacts do not hold figures its annotation reports"
                            " no baseline records (%s)" % ", ".join(unheld))
    recorded, why = figures_record(git_read, base, figures, moved,
                                   [path for path in changed.split("\0") if path])
    return True, recorded, why


def fetched_release_key(rev):
    return fetched_key(rev, release=True)


def fetched_measured_key(rev):
    return fetched_key(rev, measured=True)


def fetched_candidate_key(rev):
    return fetched_key(rev, content_free=())


def fetched_emission_key(api=None, workflow=None):
    """`emission_key` of a revision, fetched when it is not here, each
    revision keyed once; with API and WORKFLOW, the commits of the board
    runs a decision reads are fetched together first."""
    keys, globs, unread = {}, emission_globs(), unread_markdown()
    if api is not None:
        now = datetime.now(timezone.utc)
        prefetch(run["head_sha"] for run in board_runs(api, workflow)
                 if recent_run(run, now))

    def key_of(rev):
        if rev not in keys:
            if rev not in FETCHED and not known(rev):
                subprocess.run(["git", "fetch", "-q", "--no-tags", "--depth=1",
                                "origin", rev], check=True)
            FETCHED.add(rev)
            keys[rev] = emission_key(rev, globs=globs, unread=unread)
        return keys[rev]
    return key_of


# --------------------------------------------- asked before a push

def github_cli(path):
    """GitHub's answer for PATH through `gh api`, in this clone's repository."""
    if path not in ANSWERS:
        got = subprocess.run(["gh", "api", "repos/{owner}/{repo}/" + path],
                             capture_output=True, text=True)
        if got.returncode:
            raise Unanswered("GET %s: %s" % (path, (got.stderr.strip().splitlines()
                                                    or ["no answer"])[-1]))
        ANSWERS[path] = json.loads(got.stdout)
    return ANSWERS[path]


def ancestor(older, newer="HEAD"):
    return subprocess.run(["git", "merge-base", "--is-ancestor", older, newer],
                          capture_output=True).returncode == 0


def known(rev):
    return subprocess.run(["git", "cat-file", "-e", rev + "^{commit}"],
                          capture_output=True).returncode == 0


def local_api(api):
    """API, with what GitHub cannot answer of a commit not yet pushed read
    from this clone instead: a comparison ending at it and a commit's
    files.  A run listing keeps only the runs whose commits are this
    clone's HEAD's ancestors, the only ones a reuse can take, so their
    jobs are not read for nothing."""
    def answer(path):
        found = re.fullmatch(r"compare/([0-9a-f]{40})\.\.\.([0-9a-f]{40})", path)
        if found:
            older, newer = found.groups()
            if older == newer:
                return {"status": "identical", "total_commits": 0, "commits": []}
            if not (known(older) and ancestor(older, newer)):
                return {"status": "diverged", "total_commits": 0, "commits": []}
            log = subprocess.run(["git", "log", "--format=%H%x00%B%x01", "--reverse",
                                  "%s..%s" % (older, newer)], check=True,
                                 capture_output=True, text=True).stdout
            commits = [{"sha": sha, "commit": {"message": body}}
                       for sha, body in (record.strip("\n").split("\0", 1)
                                         for record in log.split("\x01")
                                         if record.strip())]
            return {"status": "ahead", "total_commits": len(commits),
                    "commits": commits}
        found = re.fullmatch(r"commits/([0-9a-f]{40})", path)
        if found and known(found[1]):
            rows = subprocess.run(["git", "diff-tree", "--no-commit-id", "-r",
                                   "--no-renames", "--name-status", found[1]],
                                  check=True, capture_output=True,
                                  text=True).stdout.splitlines()
            status = {"M": "modified", "A": "added", "D": "removed"}
            return {"files": [{"filename": row.split("\t", 1)[1],
                               "status": status.get(row[:1], row[:1])}
                              for row in rows if "\t" in row]}
        got = api(path)
        if path.startswith("actions/workflows/") and "/runs?" in path:
            got = dict(got, workflow_runs=[
                run for run in got.get("workflow_runs", [])
                if known(run["head_sha"]) and ancestor(run["head_sha"])])
        return got
    return answer


def would_reuse(branch, workflow="gate.yml", api=github_cli, now=None):
    """What the gate will decide for this clone's HEAD, asked before it is
    pushed: [(event, reuse, why)] for BRANCH's push of it, main's push of
    it, and main's boards.  The deciders are the gate's own, read through
    `local_api`; GitHub's runs are what they are now."""
    now = now or datetime.now(timezone.utc)
    head = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    checked_out = (head, checkout()[1])
    all_required = reuse_jobs(Path(".github/workflows", workflow).read_text(encoding="utf-8"))
    message = subprocess.run(["git", "log", "-1", "--format=%B"], check=True,
                             capture_output=True, text=True).stdout
    before = subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/main^{commit}"],
                            capture_output=True, text=True).stdout.strip()
    asked = local_api(api)
    moves_of = lambda run, listing: reported_moves(asked, listing)  # noqa: E731
    out = []
    for ref in dict.fromkeys((branch, "main")):
        event = {"ref": "refs/heads/" + ref, "after": head, "before": before}
        required = all_required
        if scope("push", event["ref"], "", event, message)["tier"] == "lean":
            table_units = units(json.loads(LANES.read_text(encoding="utf-8")))
            # Without main's previous tip, HEAD~1 could omit target changes
            # from earlier commits in the batch.
            selected = (lean_selection("push", event["ref"], event, table_units)
                        if before else every_software_job(table_units))
            required = lean_required_jobs(all_required, selected, table_units)
        try:
            reuse, why, _ = decide_candidate("push", event, asked, fetched_candidate_key,
                                             checked_out, workflow, required, now,
                                             moves_of)
            if not reuse:
                reuse, why = decide("push", event, asked, fetched_key, checked_out,
                                    workflow, required, now, moves_of, recording)
        except Unrecorded as error:
            reuse, why = False, str(error)
        out.append(("%s's push" % ref, reuse, why))
    try:
        reuse, why, _ = decide_boards(
            "push", {"ref": "refs/heads/main", "after": head}, asked, fetched_key,
            fetched_candidate_key, checked_out, workflow, now, moves_of,
            boards_recording, fetched_release_key, fetched_measured_key)
    except Unrecorded as error:
        reuse, why = False, str(error)
    out.append(("main's boards", reuse, why))
    return out


#  The three-tier gate: branch/batch pushes and ordinary main pushes
#  run Tier 2 (lean): always documents and scripts, TIER2_CORE, plus any
#  Tier 3 target job whose target-specific inputs in TIER2_TRIGGERS changed
#  since the base (closed over workflow needs).  Nightly schedule, manual
#  `scope=full` dispatch, and `Gate: complete` pushes run Tier 3 (full).
TIER2_CORE = frozenset({
    "linux-debug-build",
    "compiler",
    "arm64-debug-build",
    "arm64-compiler",
    "bindings",
    "editor-grammar",
    "linux-release-build",
    "linux-release-clean",
    "linux-release-compare",
    "wasm",
    "crypto",
    "measure-size",
})
#  Paths that affect every lane (CI workflow, actions, toolchain pins, flake):
#  a change to any of these selects every software job in lean mode so no
#  workflow or pin change reaches main on Linux evidence alone.
TIER3_FULL_PATHS = (
    ".github/workflows/gate.yml",
    ".github/workflows/determinism.yml",
    ".github/actions/**",
    "environments/pins.sh",
    "flake.nix",
    "flake.lock",
)
TIER2_TRIGGERS = {
    "compiler-checks": (
        "compiler/ada/src/server/**",
        "compiler/tests/server/**",
        "compiler/tests/test_default_target.py",
    ),
    "arm64-compiler-checks": (
        "compiler/ada/src/server/**",
        "compiler/tests/server/**",
        "compiler/tests/linux-arm64/**",
    ),
    "release": (
        "install.sh",
        "scripts/package.sh",
        "scripts/outside_user.py",
        "scripts/install_check.py",
        "scripts/static_check.py",
        "scripts/container_image.py",
        "environments/images/**",
        "compiler/tests/debugging/**",
        "compiler/tests/dap/**",
        "compiler/ada/src/dap/**",
    ),
    "outside-user-stock": (
        "install.sh",
        "scripts/package.sh",
        "scripts/outside_user.py",
        "scripts/install_check.py",
        "scripts/static_check.py",
        "scripts/container_image.py",
        "environments/images/**",
    ),
    "arm64-release": (
        "compiler/tests/linux-arm64/**",
    ),
    "arm64-release-checks": (
        "compiler/tests/linux-arm64/**",
        "install.sh",
        "scripts/package.sh",
        "scripts/container_image.py",
        "environments/images/**",
    ),
    "build-modes": (
        "scripts/emit_manifest.py",
    ),
    "flake": (
        "flake.nix",
        "flake.lock",
        "scripts/nix_route.py",
        "scripts/nix_tools.py",
        "environments/pins.sh",
    ),
    "cortex-m": (
        "environments/cortex-m/**",
        "compiler/tests/cortex-m/**",
        "compiler/tests/cortex-m.contract",
        "compiler/tests/counterpart/**",
        "devices/**",
        "compiler/ada/src/backend/*cortex_m*",
        "compiler/ada/src/backend/*arm32*",
        "compiler/ada/src/backend/*firmware*",
        "compiler/ada/src/backend/*soft_float*",
        "compiler/ada/src/backend/*images*",
        "compiler/ada/src/backend/*placement*",
        "compiler/ada/src/backend/*entry_point*",
        "compiler/ada/src/backend/*trap_reports*",
        "compiler/ada/src/backend/*riscv*",
        "platform/cortex_m/**",
        "platform/riscv/**",
    ),
    "xtensa": (
        "environments/xtensa/**",
        "compiler/tests/xtensa/**",
        "compiler/ada/src/backend/*xtensa*",
        "compiler/ada/src/backend/*soft_float*",
        "compiler/ada/src/backend/*images*",
        "compiler/ada/src/backend/*placement*",
        "compiler/ada/src/backend/*entry_point*",
        "compiler/ada/src/backend/*trap_reports*",
        "platform/xtensa/**",
    ),
    "scaling": (
        "scripts/scaling*",
    ),
    "darwin-host": (
        "examples/gpu/metal/**",
        "environments/macos-arm64/**",
        "compiler/tests/darwin/**",
        "scripts/macos*",
        "scripts/macho_identity.py",
        "compiler/ada/src/backend/*arm64*",
        "compiler/ada/src/platform/**",
        "platform/kqueue/**",
        "platform/libc/**",
        "platform/posix/**",
    ),
    "darwin-host-release": (
        "environments/macos-arm64/**",
        "compiler/tests/darwin/**",
        "scripts/macos*",
        "scripts/macho_identity.py",
        "compiler/ada/src/backend/*arm64*",
        "compiler/ada/src/platform/**",
        "platform/kqueue/**",
        "platform/libc/**",
        "platform/posix/**",
    ),
    "darwin-parity": (
        "environments/macos-arm64/**",
        "compiler/tests/darwin/**",
        "scripts/macos*",
        "scripts/macho_identity.py",
        "compiler/ada/src/backend/*arm64*",
        "compiler/ada/src/platform/**",
        "platform/kqueue/**",
        "platform/libc/**",
        "platform/posix/**",
    ),
    "darwin-release-compare": (
        "environments/macos-arm64/**",
        "compiler/tests/darwin/**",
        "scripts/macos*",
        "scripts/macho_identity.py",
        "compiler/ada/src/backend/*arm64*",
        "compiler/ada/src/platform/**",
        "platform/kqueue/**",
        "platform/libc/**",
        "platform/posix/**",
    ),
    "freebsd": (
        "environments/freebsd/**",
        ".github/actions/freebsd-toolchain/**",
        "compiler/tests/freebsd/**",
        "compiler/ada/src/platform/**",
        "platform/kqueue/**",
        "platform/libc/**",
        "platform/posix/**",
    ),
    "freebsd-host": (
        "environments/freebsd/**",
        ".github/actions/freebsd-toolchain/**",
        "compiler/tests/freebsd/**",
        "compiler/ada/src/platform/**",
        "platform/kqueue/**",
        "platform/libc/**",
        "platform/posix/**",
    ),
    "windows-runtime": (
        "compiler/tests/windows/**",
        "compiler/ada/src/backend/*coff*",
        "compiler/ada/src/backend/*codeview*",
        "compiler/ada/src/platform/**",
        "platform/windows/**",
    ),
    "windows-microsoft": (
        "compiler/tests/windows/**",
        "compiler/ada/src/backend/*coff*",
        "compiler/ada/src/backend/*codeview*",
        "compiler/ada/src/platform/**",
        "platform/windows/**",
    ),
    "windows-debugger": (
        "compiler/tests/windows/**",
        "compiler/ada/src/backend/*coff*",
        "compiler/ada/src/backend/*codeview*",
        "compiler/ada/src/platform/**",
        "platform/windows/**",
    ),
    "windows-arm64-runtime": (
        "compiler/tests/windows/**",
        "compiler/ada/src/backend/*coff*",
        "compiler/ada/src/backend/*codeview*",
        "compiler/ada/src/backend/*arm64*",
        "compiler/ada/src/platform/**",
        "platform/windows/**",
    ),
    "windows-arm64-microsoft": (
        "compiler/tests/windows/**",
        "compiler/ada/src/backend/*coff*",
        "compiler/ada/src/backend/*codeview*",
        "compiler/ada/src/backend/*arm64*",
        "compiler/ada/src/platform/**",
        "platform/windows/**",
    ),
    "windows-arm64-debugger": (
        "compiler/tests/windows/**",
        "compiler/ada/src/backend/*coff*",
        "compiler/ada/src/backend/*codeview*",
        "compiler/ada/src/backend/*arm64*",
        "compiler/ada/src/platform/**",
        "platform/windows/**",
    ),
    "rv64-qemu": (
        "compiler/tests/rv64/**",
        "compiler/ada/src/backend/*riscv*",
        "platform/riscv/**",
    ),
    "determinism": (
        ".github/workflows/determinism.yml",
        "scripts/emit_manifest.py",
    ),
}


def every_software_job(table_units):
    """Every software job a lean gate can select: all but the always-run,
    the physical, the timing and the full-only ones (FULL_ONLY), which a
    lean gate skips whatever changed."""
    return sorted(job for job, unit in table_units.items()
                  if not unit["always"] and job not in PHYSICAL
                  and job not in TIMING and job not in FULL_ONLY)


def lean_selection(event_name, ref, event, table_units, cwd=None):
    """`selected` for a lean gate: select_lean over the changes since the
    base, or every software job (every_software_job) when the base is
    unknown, which is no less than any change could select."""
    changed = lean_base_changed(event_name, ref, event, cwd)
    if changed is None:
        return every_software_job(table_units)
    return select_lean(changed, table_units)


def select_lean(changed, table_units):
    """The workflow job identities selected for a Tier 2 (lean) gate:
    every software job when CHANGED touches TIER3_FULL_PATHS (CI workflows,
    actions, toolchain pins or flake), otherwise TIER2_CORE plus any Tier 3
    job whose target-specific inputs in TIER2_TRIGGERS match a path in
    CHANGED, closed over workflow `needs`."""
    history = gate_history()
    if history.reaches(changed, TIER3_FULL_PATHS) is not None:
        return every_software_job(table_units)
    selected = set(TIER2_CORE)
    for job, globs in TIER2_TRIGGERS.items():
        if history.reaches(changed, globs) is not None:
            selected.add(job)
    stack = list(selected)
    while stack:
        for need in table_units.get(stack.pop(), {}).get("needs", ()):
            if need not in selected and need not in ("inputs", "documents", "scripts"):
                selected.add(need)
                stack.append(need)
    return sorted(selected)


def selected_from(outputs):
    """The list of job identities from `inputs`' `selected` output."""
    try:
        found = json.loads(outputs.get("selected") or "[]")
    except ValueError:
        return []
    return [item for item in found if isinstance(item, str)] if isinstance(found, list) else []


def lean_required_jobs(all_required, selected, table_units):
    """Subset of ALL_REQUIRED job names that a lean gate with SELECTED runs."""
    keep_names = {"documents", "scripts", "gate"}
    for job in selected:
        unit = table_units.get(job)
        if unit:
            keep_names.update(unit["names"])
        else:
            keep_names.add(job)
    return [name for name in all_required if name in keep_names]


def scope(event_name, ref, repository_id, event, head_message=""):
    """Whether this event runs the software lanes, at which tier, and the
    physical boards.

    Three-tier gate:
      - Tier 2 (`lean`): branch/batch pushes, pull requests, and ordinary
        pushes to main (reusing the batch's passed lean gate).  Runs
        TIER2_CORE plus any target lane whose target-specific inputs changed.
      - Tier 3 (`full`): the daily schedule, manual dispatch with
        `scope=full` (the default), and pushes declaring `Gate: complete`.
        Runs every software lane, and on schedule, dispatch or `Gate: complete`
        main push also runs physical boards (in BOARD_REPOSITORY_ID).
      - `boards`: manual dispatch with `scope=boards` (boards, timing,
        documents, scripts, and cross-host determinism only).
    """
    complete_declared = bool(COMPLETE.search(head_message or ""))
    requested = (event.get("inputs") or {}).get("scope") or "full"
    boards_only = event_name == "workflow_dispatch" and requested == "boards"
    full_tier = (
        event_name == "schedule"
        or (event_name == "workflow_dispatch" and requested == "full")
        or (event_name == "push" and complete_declared)
    )
    boards = repository_id == BOARD_REPOSITORY_ID and (
        event_name in ("schedule", "workflow_dispatch")
        or (event_name == "push" and ref == "refs/heads/main" and complete_declared)
    )
    timing = event_name in ("schedule", "workflow_dispatch")
    tier = "boards" if boards_only else ("full" if full_tier else "lean")
    #  Which of those a pass may stand in for: main's boards, by a passed
    #  boards run of the same tree (D1647); a dispatch's timing, by a timed
    #  run of the same key on its branch (D1649); the schedule's boards and
    #  timing, by a passed schedule run of the same commit (D2775); and the
    #  legs of a dispatch or main's push, by a passed run of the same board
    #  identity (D2774); and the three hosts' manifests of a boards-only
    #  dispatch, by a passed run of the same emission inputs (D6020).
    return {"software": not boards_only, "boards": boards, "timing": timing,
            "scope": tier, "tier": tier,
            "boards_reusable": boards and event_name in ("push", "schedule"),
            "timing_reusable": timing and event_name in ("workflow_dispatch", "schedule"),
            "legs_reusable": boards and event_name != "schedule",
            "manifests_reusable": boards and boards_only
            and event_name == "workflow_dispatch"}


def flag(value):
    return "true" if value else "false"


def outcomes(directory, run_id=None):
    """{port: outcome} from the board legs' evidence artifacts under DIRECTORY.

    Each leg uploads one directory named after its port, holding
    transfer.json from its first step and evidence/outcome.json from the
    board tool, in an artifact named for its port and run attempt.
    download-artifact puts a single matched artifact directly in DIRECTORY
    and several in a directory each, so both depths are read.  A rerun leg
    leaves its earlier attempts' evidence in the run, so each port is judged
    by its latest attempt, the one the job listing reports; two of the same
    attempt are ambiguous.  A port with no transfer.json never started on the
    rig; one with no outcome stopped before the board tool wrote it.  With
    RUN_ID, a leg whose transfer.json names another run is not its evidence:
    the aggregate reads its own run's legs, or those of the run it took.
    """
    found = {}
    if directory is None:
        return found
    root = Path(directory)
    for port in BOARD_PORTS:
        legs = sorted(set(root.glob("%s/transfer.json" % port))
                      | set(root.glob("*/%s/transfer.json" % port)))
        if not legs:
            found[port] = "no evidence: the job never started on the rig"
            continue
        attempts = {}
        for leg in legs:
            try:
                attempt = int(json.loads(leg.read_text(encoding="utf-8"))["run_attempt"])
            except (OSError, ValueError, KeyError, TypeError):
                attempt = 0
            attempts.setdefault(attempt, []).append(leg)
        latest = attempts[max(attempts)]
        if len(latest) > 1:
            found[port] = "ambiguous: %d evidence directories of attempt %d" % (
                len(latest), max(attempts))
            continue
        if run_id is not None:
            try:
                named = str(json.loads(latest[0].read_text(encoding="utf-8"))["run_id"])
            except (OSError, ValueError, KeyError, TypeError):
                named = None
            if named != str(run_id):
                found[port] = "evidence of run %s, not of run %s" % (named, run_id)
                continue
        outcome = latest[0].parent / "evidence" / "outcome.json"
        try:
            label = json.loads(outcome.read_text(encoding="utf-8")).get("outcome")
        except (OSError, ValueError, AttributeError):
            label = None
        found[port] = label if isinstance(label, str) and label else (
            "no outcome: the job stopped before the board tool wrote one")
    return found


def inputs_scope(needs):
    """The scope `inputs` reported; a run without the outputs ran software only."""
    outputs = (needs.get("inputs") or {}).get("outputs") or {}
    software = outputs.get("software", "true") != "false"
    tier = outputs.get("tier") or ("full" if software else "boards")
    return {"software": software,
            "boards": outputs.get("boards") == "true",
            "timing": outputs.get("timing") == "true",
            "tier": tier}


def verdict(needs, always, expected=None, evidence=None, kept_problems=()):
    """Problems with NEEDS, the workflow's `needs` context; none is a pass.

    The jobs in ALWAYS must succeed.  The PHYSICAL jobs must succeed on a
    board-scope event and be skipped on any other.  The rest must all
    succeed, or must all be skipped when `inputs` found a pass to reuse or
    the event asks for boards alone: a lane that ran anyway, or failed, is
    not explained by the reuse.  EXPECTED is `scope` of this run's own
    event, which `inputs` must agree with; without it, `inputs`' outputs
    decide.  EVIDENCE is `outcomes`, each of which must be `passed` on a
    board-scope event.  When `inputs` reused a pass for a release's
    flake-hash commit, its `release-hashes` output, the flake jobs must
    succeed beside the skipped lanes (D4339).  A job `inputs` kept, its
    output `kept-from`, must be skipped, and only on a branch push that
    runs the software lanes; KEPT_PROBLEMS are `confirm_kept`'s, from the
    runs it was kept from.
    """
    problems = list(kept_problems)
    inputs = needs.get("inputs")
    if inputs is None:
        return ["no inputs job"]
    outputs = inputs.get("outputs") or {}
    kept = kept_from(outputs)
    if expected is None:
        expected = inputs_scope(needs)
    elif inputs.get("result") == "success":
        expected = dict(expected)
        for name in ("software", "boards", "timing"):
            said = outputs.get(name)
            if said == flag(expected.get(name, False)):
                continue
            #  A pass stands in for main's boards or a dispatch's timing
            #  only where the event's scope allows it (D1647, D1649).
            if expected.get(name) and said == "false" \
                    and outputs.get(name + "-reuse") == "true" \
                    and expected.get(name + "_reusable"):
                expected[name] = False
                continue
            problems.append("inputs says %s=%s, but this event's scope is %s=%s"
                            % (name, said, name, flag(expected[name])))
    software, boards = expected["software"], expected["boards"]
    tier = outputs.get("tier") or expected.get("tier") or ("full" if software else "boards")
    if expected.get("tier") and outputs.get("tier") and outputs.get("tier") != expected["tier"]:
        problems.append("inputs says tier=%s, but this event's tier is %s"
                        % (outputs.get("tier"), expected["tier"]))
    selected = set(selected_from(outputs)) if tier == "lean" else None
    if tier == "lean" and inputs.get("result") == "success":
        missing_core = sorted(TIER2_CORE - selected)
        if missing_core:
            problems.append("lean gate omitted Tier 2 core job(s): %s"
                            % ", ".join(missing_core))
    if not software and not boards and not expected.get("boards_reusable"):
        problems.append("a boards-only event outside repository %s runs no board "
                        "and no software lane, so there is nothing to pass"
                        % BOARD_REPOSITORY_ID)
    reuse = inputs.get("result") == "success" and outputs.get("reuse") == "true"
    release = outputs.get("release-hashes") == "true"
    if release and not reuse:
        problems.append("inputs says release-hashes=true without a reused pass")
        release = False
    #  board-bundles' word that a passed run of this board identity stands
    #  in for the legs (D2774), on an event that takes one.
    bundles = needs.get("board-bundles") or {}
    taken = (bundles.get("outputs") or {}).get("legs-reuse") == "true"
    if taken and not (boards and expected.get("legs_reusable")
                      and bundles.get("result") == "success"):
        problems.append("board-bundles took its legs from another run on an event"
                        " that runs its own")
        taken = False
    #  The inputs job's word that a passed run of this tree's emission
    #  inputs stands in for the three hosts' manifests (D6020), on the one
    #  event that takes them.
    manifests = inputs.get("result") == "success" \
        and outputs.get("manifests-reuse") == "true"
    if manifests and not (boards and expected.get("manifests_reusable")):
        problems.append("inputs took the three hosts' manifests from another run"
                        " on an event that emits its own")
        manifests = False
    if kept and (boards or not software or reuse):
        problems.append("inputs kept %s on an event that keeps nothing"
                        % ", ".join(sorted(kept)))
    for name, job in sorted(needs.items()):
        if name in always:
            wanted = "success"
        elif name in kept:
            wanted = "skipped"
        elif name == "board" and taken:
            wanted = "skipped"
        elif name in PHYSICAL:
            wanted = "success" if boards else "skipped"
        elif name in TIMING:
            wanted = "success" if expected.get("timing") else "skipped"
        elif name == DETERMINISM:
            #  Every host on an event that runs its boards, x86-64 alone
            #  on one that runs the software lanes (D4178); on a lean gate,
            #  only when determinism is selected.
            in_tier = selected is None or name in selected
            wanted = "success" if not manifests and (
                boards or (software and not reuse and in_tier)) else "skipped"
        elif name == FLAKE_JOB:
            in_tier = selected is None or name in selected
            wanted = "success" if software and ((not reuse and in_tier) or release) else "skipped"
        else:
            in_tier = selected is None or name in selected
            wanted = "success" if software and not reuse and in_tier else "skipped"
        result = job.get("result")
        if result == wanted == "success" and name == DETERMINISM and boards \
                and (job.get("outputs") or {}).get("hosts") != "all":
            problems.append("determinism emitted %s's manifests, not every host's,"
                            " on an event that runs the boards"
                            % ((job.get("outputs") or {}).get("hosts") or "no host"))
            continue
        if result == wanted:
            continue
        problem = "%s is %s, not %s" % (name, result, wanted)
        if name in TIMING and wanted == "success":
            problem += (": timing evidence, not a board failure; when every"
                        " board leg passed and its log reads as noise,"
                        " re-run only the failed jobs")
        elif name in PHYSICAL and boards:
            problem += ": physical evidence missing is not a pass"
        elif name in PHYSICAL:
            problem += ": a board job ran for an event outside board scope"
        problems.append(problem)
    if boards and evidence is not None:
        for port in BOARD_PORTS:
            label = evidence.get(port, "no evidence")
            if label != "passed":
                problems.append("board-%s: %s: physical evidence missing is not a pass"
                                % (port, label))
    return problems


def confirm_manifests(outputs, api):
    """The problems with the run `inputs`' OUTPUTS took the three hosts'
    manifests from (D6020): read again here, it must have run and passed
    every manifest leg and `agree`.  None when it took none."""
    if outputs.get("manifests-reuse") != "true":
        return []
    source = run_id_of(outputs.get("manifests-from"))
    if source is None:
        return ["inputs took the hosts' manifests from no run it names"]
    try:
        if passed_jobs(run_jobs(api, source), AGREEMENT):
            return []
    except Exception as error:  # noqa: BLE001 -- unconfirmed fails
        return ["the hosts' manifests of run %s could not be confirmed: %s: %s"
                % (source, type(error).__name__, error)]
    return ["run %s, whose hosts' manifests inputs took, did not run and pass"
            " them all" % source]


def kept_from(outputs):
    """{job: run id} from `inputs`' `kept-from`; an unreadable one keeps
    nothing it could name, so every job it skipped fails the verdict."""
    try:
        found = json.loads(outputs.get("kept-from") or "{}")
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def report(needs, problems, expected, evidence):
    """The gate's step summary: its scope, which physical legs ran, its verdict."""
    inputs = needs.get("inputs") or {}
    reuse = (inputs.get("outputs") or {}).get("reuse") == "true"
    lines = ["## gate: %s" % ("passed" if not problems else "failed"), ""]
    if not expected["software"]:
        lines.append("- boards only: no software lanes")
    elif reuse and (inputs.get("outputs") or {}).get("release-hashes") == "true":
        lines.append("- software lanes: skipped for a verified reused pass,"
                     " the flake jobs run for a release's hashes")
    elif reuse:
        lines.append("- software lanes: skipped for a verified reused pass")
    elif kept_from(inputs.get("outputs") or {}):
        lines.append("- software lanes: %s ran but those kept from an"
                     " earlier run of the branch, each covered by that run's result:"
                     % ("lean selection" if (inputs.get("outputs") or {}).get("tier") == "lean"
                        else "every lane"))
        for job, run_id in sorted(kept_from(inputs.get("outputs") or {}).items()):
            lines.append("  - %s: kept from run %s" % (job, run_id))
    elif (inputs.get("outputs") or {}).get("tier") == "lean":
        chosen = selected_from(inputs.get("outputs") or {})
        lines.append("- software lanes: lean Tier 2 (%d jobs selected: %s)"
                     % (len(chosen), ", ".join(chosen)))
    else:
        lines.append("- software lanes: every lane ran")
    hosts = ((needs.get(DETERMINISM) or {}).get("outputs") or {}).get("hosts")
    if (inputs.get("outputs") or {}).get("manifests-reuse") == "true":
        lines.append("- determinism: every host's manifests, compared, taken from"
                     " %s, a passed run of this tree's emission inputs"
                     % (inputs.get("outputs") or {}).get("manifests-from",
                                                         "an earlier run"))
    elif hosts == "all":
        lines.append("- determinism: every host's manifests, compared")
    elif hosts:
        lines.append("- determinism: %s's manifests alone; the hosts are"
                     " compared where the boards run" % hosts)
    legs = (needs.get("board-bundles") or {}).get("outputs") or {}
    if (inputs.get("outputs") or {}).get("boards-reuse") == "true":
        lines.append("- physical boards: taken from %s, a passed boards run"
                     " of this tree" % (inputs.get("outputs") or {}).get(
                         "boards-from", "an earlier run"))
    elif not expected["boards"]:
        lines.append("- physical boards: not run for this event")
    else:
        if legs.get("legs-reuse") == "true":
            lines.append("- physical boards: bundles built, legs taken from %s,"
                         " a passed run of the same board identity:"
                         % legs.get("legs-from", "an earlier run"))
        else:
            lines.append("- physical boards, run here:")
        for port in BOARD_PORTS:
            lines.append("  - board-%s: %s" % (port, (evidence or {}).get(port, "not read")))
    timing = sorted(name for name in needs if name in TIMING)
    if (inputs.get("outputs") or {}).get("timing-reuse") == "true":
        lines.append("- timing: taken from %s, a timed dispatch of this key"
                     % (inputs.get("outputs") or {}).get("timing-from",
                                                          "an earlier run"))
    elif expected.get("timing") and timing:
        failed = [name for name in timing
                  if needs[name].get("result") != "success"]
        lines.append("- timing, judged apart from the boards: %s" % (
            "%s not passed" % ", ".join(failed) if failed else "passed"))
    lines.append("")
    lines.extend("- %s: %s" % (name, job.get("result")) for name, job in sorted(needs.items()))
    if problems:
        lines.extend(["", "Problems:", ""])
        lines.extend("- " + problem for problem in problems)
    return "\n".join(lines) + "\n"


def bundle_provenance(directory, refine, environ, cwd=None):
    """Write DIRECTORY's provenance.json and files.sha256; return the manifest's sha256.

    DIRECTORY is environments/boards/build.py's output, with
    environments/boards/timing.py's in DIRECTORY/timing when the event
    times the boards.  Every bundle must match its hardware record and name
    the one source identity and the compiler REFINE, the timing bundle
    too, and the checkout must be the commit this run is for.
    files.sha256 lists every file the artifact carries, in sha256sum's
    format, so the rig checks the transfer with coreutils alone and the
    digest of that list, a job output, binds it to this job.
    """
    directory = Path(directory)

    def git(*arguments):
        return subprocess.run(["git", *arguments], cwd=cwd, check=True,
                              stdout=subprocess.PIPE, text=True).stdout.strip()

    commit = git("rev-parse", "HEAD")
    if environ.get("GITHUB_SHA") and environ["GITHUB_SHA"] != commit:
        raise ValueError("the checkout %s is not this run's commit %s"
                         % (commit, environ["GITHUB_SHA"]))
    compiler = sha256_file(refine)
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    rows, sources = [], set()
    for row in summary:
        if row.get("status") != "matches":
            raise ValueError("%s %s is %s, not matches" % (
                row.get("board"), row.get("mode"), row.get("status")))
        path = directory / row["board"] / row["mode"] / "bundle.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest["compiler_identity"]["sha256"] != compiler:
            raise ValueError("%s names another compiler" % path)
        sources.add(manifest["source_identity"]["sha256"])
        rows.append({"board": row["board"], "mode": row["mode"], "status": row["status"],
                     "bundle_sha256": sha256_file(path)})
    if not rows or len(sources) != 1:
        raise ValueError("expected bundles of one source identity, found %d" % len(sources))
    source = sources.pop()
    timing = None
    built = directory / "timing" / "timing.json"
    if built.exists():
        #  The timing runs' bundle, when the event times the boards: built
        #  by the same compiler from the same source as the bundles.
        manifest = json.loads(built.read_text(encoding="utf-8"))
        if manifest["compiler"]["sha256"] != compiler or manifest["source_identity"] != source:
            raise ValueError("%s names another compiler or source" % built)
        timing = {"sha256": sha256_file(built),
                  "images": sum(len(board["images"]) for board in manifest["boards"].values())}
    provenance = {
        "commit": commit, "tree": git("rev-parse", "HEAD^{tree}"),
        "repository": environ.get("GITHUB_REPOSITORY"),
        "run_id": environ.get("GITHUB_RUN_ID"),
        "run_attempt": environ.get("GITHUB_RUN_ATTEMPT"),
        "event": environ.get("GITHUB_EVENT_NAME"), "ref": environ.get("GITHUB_REF"),
        "compiler": {"name": Path(refine).name, "sha256": compiler},
        "source_identity": source, "bundles": rows,
        **({"timing": timing} if timing else {})}
    (directory / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    listing = []
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory).as_posix()
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("not a plain file: " + relative)
        if path.is_dir() or relative == "files.sha256":
            continue
        if "\n" in relative or "\\" in relative:
            raise ValueError("a name sha256sum would escape: %r" % relative)
        listing.append("%s  %s\n" % (sha256_file(path), relative))
    text = "".join(listing).encode("utf-8")
    (directory / "files.sha256").write_bytes(text)
    return hashlib.sha256(text).hexdigest()


def identity_here(directory):
    """The board identity of DIRECTORY, built from this checkout's commit."""
    text = Path(".github/workflows/gate.yml").read_text(encoding="utf-8")
    return board_identity(directory, text, entries("HEAD"))


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def head_commit_message(cwd=None):
    """HEAD's commit message, or "" when git cannot read it."""
    done = subprocess.run(["git", "log", "-1", "--format=%B", "HEAD"], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return done.stdout if done.returncode == 0 else ""


def lean_base_changed(event_name, ref, event, cwd=None):
    """The paths changed for Tier 2 target-lane selection, or None if the
    base cannot be determined (caller falls back to all software jobs)."""
    try:
        if event_name == "pull_request":
            return changed_paths("HEAD^1", cwd=cwd)
        if event_name == "push":
            if ref == "refs/heads/main":
                before = event.get("before", "")
                if before and not set(before) == {"0"}:
                    if subprocess.run(["git", "cat-file", "-e", before + "^{commit}"],
                                      cwd=cwd, stderr=subprocess.DEVNULL).returncode != 0:
                        subprocess.run(["git", "fetch", "-q", "--no-tags", "--depth=1",
                                        "origin", before], cwd=cwd, stderr=subprocess.DEVNULL)
                    if subprocess.run(["git", "cat-file", "-e", before + "^{commit}"],
                                      cwd=cwd, stderr=subprocess.DEVNULL).returncode == 0:
                        return changed_paths(before, cwd=cwd)
                return changed_paths("HEAD~1", cwd=cwd)
            # Branch push: diff against merge-base with origin/main.
            if subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/main^{commit}"],
                              cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
                subprocess.run(["git", "fetch", "-q", "--no-tags", "--filter=blob:none",
                                "origin", "main"], cwd=cwd, stderr=subprocess.DEVNULL)
            if subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=cwd,
                              stdout=subprocess.PIPE, text=True).stdout.strip() == "true":
                subprocess.run(["git", "fetch", "-q", "--no-tags", "--filter=blob:none",
                                "--unshallow", "origin"], cwd=cwd, stderr=subprocess.DEVNULL)
            base = subprocess.run(["git", "merge-base", "origin/main", "HEAD"], cwd=cwd,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            if base.returncode == 0 and base.stdout.strip():
                return changed_paths(base.stdout.strip(), cwd=cwd)
    except Exception:  # noqa: BLE001 -- any doubt falls back to full selection
        return None
    return None


def event_scope(environ):
    """`scope` of the event in ENVIRON, the workflow's own variables."""
    with open(environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
        event = json.load(stream)
    return scope(environ["GITHUB_EVENT_NAME"], environ.get("GITHUB_REF", ""),
                 environ.get("GITHUB_REPOSITORY_ID", ""), event,
                 head_message=head_commit_message())


def git_lines(*arguments):
    return subprocess.run(["git", *arguments], check=True, stdout=subprocess.PIPE,
                          text=True).stdout.splitlines()


def changed_paths(rev, cwd=None):
    """The paths HEAD changed since REV, each as the tree names it.  `-z`,
    because `--name-only` otherwise quotes a path with a byte core.quotePath
    escapes, and a quoted path matches no lane's inputs (V6-14)."""
    listed = subprocess.run(["git", "diff", "--name-only", "-z", "--no-renames", rev,
                             "HEAD"], check=True, stdout=subprocess.PIPE, cwd=cwd).stdout
    return [path for path in listed.decode("utf-8", "surrogateescape").split("\0")
            if path]


def command_keep(workflow):
    """`inputs`' keep step: print kept= and kept-from=, write the summary
    and a `kept jobs` annotation; any doubt keeps nothing."""
    kept, why_none, summary = {}, None, ""
    try:
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
            event = json.load(stream)
        why_none = keeping_event(os.environ["GITHUB_EVENT_NAME"], event,
                                 "\n".join(git_lines("log", "-1", "--format=%B", "HEAD")))
        if why_none is None and os.environ.get("REUSE") == "true":
            why_none = "the run reuses a pass"
        if why_none is None and os.environ.get("SOFTWARE") != "true":
            why_none = "the event runs no software lane"
        if why_none is None:
            if git_lines("rev-parse", "--is-shallow-repository") == ["true"]:
                subprocess.run(["git", "fetch", "-q", "--no-tags", "--filter=blob:none",
                                "--unshallow", "origin"], check=True)
            table_units = units(json.loads(LANES.read_text(encoding="utf-8")))
            candidates = branch_candidates(
                github, workflow, event["ref"][len("refs/heads/"):],
                os.environ.get("GITHUB_RUN_ID", ""),
                lambda rev: subprocess.run(["git", "merge-base", "--is-ancestor", rev,
                                            "HEAD"]).returncode == 0,
                datetime.now(timezone.utc))
            kept, why = plan_keep(
                table_units, candidates,
                changed_paths,
                lambda run, listing: reported_moves(github, listing))
            summary, minutes = keep_summary(kept, why, table_units, candidates)
            print("::notice title=%s::%s" % (KEPT_TITLE, json.dumps(
                {"jobs": {job: run["id"] for job, run in sorted(kept.items())},
                 "minutes": round(minutes)}, sort_keys=True, separators=(",", ":"))),
                file=sys.stderr)
    except Unanswered as error:
        kept, why_none = {}, "could not ask GitHub, so every job runs (%s)" % error
    except Exception as error:  # noqa: BLE001 -- any doubt runs every job
        kept, why_none = {}, "%s: %s; every job runs" % (type(error).__name__, error)
    if why_none:
        summary = "## Jobs kept across a fix push\n\nNone: %s.\n" % why_none
    print("gate_inputs: keep: %s" % (why_none or "%d jobs kept" % len(kept)),
          file=sys.stderr)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(summary)
    print("kept=" + json.dumps(sorted(kept), separators=(",", ":")))
    print("kept-from=" + json.dumps({job: run["id"] for job, run in sorted(kept.items())},
                                    sort_keys=True, separators=(",", ":")))
    return 0


def main(argv):
    if len(argv) in (1, 2) and argv[0] == "key":
        print(key(*argv[1:]))
        return 0
    if len(argv) == 3 and argv[0] == "same":
        #  A tree that cannot be read raises, so two failures never compare
        #  equal the way two empty strings would in a shell.
        return 0 if key(argv[1]) == key(argv[2]) else 1
    if len(argv) >= 3 and argv[0] == "reuse":
        moves, release = {}, False
        required = list(argv[2:])
        if os.environ.get("TIER") == "lean":
            chosen = selected_from({"selected": os.environ.get("SELECTED", "[]")})
            if chosen:
                table_units = units(json.loads(LANES.read_text(encoding="utf-8")))
                required = lean_required_jobs(required, chosen, table_units)
        try:
            with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
                event = json.load(stream)
            checked_out = checkout()
            now = datetime.now(timezone.utc)
            prefetch(run["head_sha"] for run in github(
                "actions/workflows/%s/runs?event=push&status=success&per_page=30"
                % argv[1]).get("workflow_runs", []))
            moves_of = lambda run, listing: reported_moves(github, listing)  # noqa: E731
            reuse, why, moves = decide_candidate(
                os.environ["GITHUB_EVENT_NAME"], event, github,
                fetched_candidate_key, checked_out, argv[1], required, now,
                moves_of)
            if not reuse:
                reuse, explanatory_why = decide(
                    os.environ["GITHUB_EVENT_NAME"], event, github,
                    fetched_key, checked_out, argv[1], required, now,
                    moves_of, recording)
                why += "; " + explanatory_why
            if not reuse:
                reuse, release_why = decide_release(
                    os.environ["GITHUB_EVENT_NAME"], event, github,
                    fetched_release_key, checked_out, argv[1], required, now,
                    moves_of)
                release = reuse
                why += "; " + release_why
        except Unrecorded as error:
            print("::error title=Unrecorded figures::%s" % error, file=sys.stderr)
            print("gate_inputs: %s" % error, file=sys.stderr)
            return 1
        except Unanswered as error:
            #  Not a finding about this tree: the check never got to ask.
            reuse = False
            why = ("could not ask GitHub whether a pass may be reused, so "
                   "every lane runs (%s)" % error)
            print("::warning title=The reuse check could not ask GitHub::"
                  + why, file=sys.stderr)
        except Exception as error:  # noqa: BLE001 -- any doubt runs everything
            reuse, why = False, "%s: %s" % (type(error).__name__, error)
        print("gate_inputs: " + why, file=sys.stderr)
        source = reused_run(why) if reuse else None
        if source is not None:
            #  The run whose lanes this one takes, which release.py's
            #  `gated` follows to hold a release to a complete pass.
            print("::notice title=%s::%s" % (REUSED_TITLE, json.dumps(
                {"run": source, "release-hashes": release}, sort_keys=True,
                separators=(",", ":"))), file=sys.stderr)
        print("reuse=" + ("true" if reuse else "false"))
        print("release-hashes=" + flag(reuse and release))
        #  An identical tree's pass taken with what it reported, which the
        #  aggregate reports again on this run.
        print("moves=" + (json.dumps(moves, sort_keys=True, separators=(",", ":"))
                          if reuse and moves else ""))
        return 0
    if len(argv) == 2 and argv[0] == "keep":
        return command_keep(argv[1])
    if len(argv) == 2 and argv[0] == "physical":
        #  Each answer is false unless shown: any doubt runs the boards
        #  and the timing.
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
            event = json.load(stream)
        name = os.environ["GITHUB_EVENT_NAME"]
        now = datetime.now(timezone.utc)
        found = event_scope(os.environ)
        unmoved = []

        def schedule_unmoved():
            #  One answer for both: the schedule leaves out its boards and
            #  its timing together, or runs both (D2775).
            if not unmoved:
                unmoved.append(decide_unmoved(name, checkout()[0], github, argv[1], now))
            return unmoved[0]

        for what, wanted, decide_one in (
                ("boards", found["boards_reusable"], schedule_unmoved
                 if name == "schedule" else lambda: decide_boards(
                    name, event, github, fetched_key, fetched_candidate_key,
                    checkout(), argv[1], now,
                    lambda run, listing: reported_moves(github, listing),
                    boards_recording, fetched_release_key,
                    fetched_measured_key, fetched_emission_key())),
                ("timing", found["timing_reusable"], schedule_unmoved
                 if name == "schedule" else lambda: decide_timing(
                    name, os.environ.get("GITHUB_REF_NAME", ""), checkout()[0],
                    github, fetched_key, argv[1], now)),
                ("manifests", found["manifests_reusable"], lambda: decide_manifests(
                    name, found, os.environ.get("GITHUB_RUN_ID", ""), github,
                    fetched_emission_key(github, argv[1]), argv[1], now))):
            reuse, why, url = False, "this event never takes one", ""
            if wanted:
                try:
                    reuse, why, url = decide_one()
                except Unrecorded as error:
                    print("::error title=Unrecorded figures::%s" % error, file=sys.stderr)
                    print("gate_inputs: %s: %s" % (what, error), file=sys.stderr)
                    return 1
                except Unanswered as error:
                    why = "could not ask GitHub, so it runs (%s)" % error
                except Exception as error:  # noqa: BLE001 -- doubt runs it
                    why = "%s: %s" % (type(error).__name__, error)
            print("gate_inputs: %s: %s" % (what, why), file=sys.stderr)
            if what == "manifests" and reuse:
                #  The run whose hosts agreed, which the aggregate, main's
                #  push and item.py's promotion follow (D6020).
                print("::notice title=%s::%s" % (MANIFESTS_TITLE, json.dumps(
                    {"run": run_id_of(url)}, separators=(",", ":"))),
                    file=sys.stderr)
            print("%s-reuse=%s" % (what, flag(reuse)))
            print("%s-from=%s" % (what, url))
        return 0
    if argv[:1] == ["moves"]:
        #  The aggregate's record of what this run's comparisons reported
        #  and no baseline records, or what the identical tree's pass it
        #  took did ($INHERITED): one annotation, which a later run's reuse
        #  and item.py's promotion read (D2854).
        found = merged_moves(moves_in(argv[1:]),
                             json.loads(os.environ.get("INHERITED") or "{}"))
        if not found:
            print("gate_inputs: every figure measured is one a baseline records")
            return 0
        print("::warning title=%s::%s" % (MOVES_TITLE, json.dumps(
            found, sort_keys=True, separators=(",", ":"))))
        line = ("figures no baseline records: %s.  Reported, not failed, on a"
                " branch; a commit recording them (`scripts/measure.py record"
                " --from-run %s`, `environments/boards/timing.py record` of the"
                " measure-cycles artifact) reuses this run's pass, and main"
                " refuses the tree until one does"
                % (describe_moves(found), os.environ.get("GITHUB_RUN_ID", "RUN")))
        print("gate_inputs: " + line)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                stream.write("## Unrecorded figures\n\n%s.\n\n" % line)
        return 0
    if argv == ["scope"]:
        found = event_scope(os.environ)
        selected = []
        if found["tier"] == "lean":
            with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
                event = json.load(stream)
            table_units = units(json.loads(LANES.read_text(encoding="utf-8")))
            selected = lean_selection(
                os.environ["GITHUB_EVENT_NAME"], os.environ.get("GITHUB_REF", ""), event,
                table_units)
        print("gate_inputs: software lanes %s, physical boards %s (%s)" % (
            "run" if found["software"] else "do not run",
            "run" if found["boards"] else "do not run",
            found["tier"]), file=sys.stderr)
        print("software=" + flag(found["software"]))
        print("boards=" + flag(found["boards"]))
        print("timing=" + flag(found["timing"]))
        print("scope=" + found["scope"])
        print("tier=" + found["tier"])
        print("selected=" + json.dumps(selected, separators=(",", ":")))
        return 0
    if len(argv) == 3 and argv[0] == "bundles":
        print("manifest=" + bundle_provenance(argv[1], argv[2], os.environ))
        return 0
    if len(argv) == 2 and argv[0] == "identity":
        print(json.dumps(identity_here(argv[1]), indent=2))
        return 0
    if len(argv) == 3 and argv[0] == "legs":
        #  The identity is written whatever the decision, so a later run can
        #  take these legs; any doubt runs them.
        identity = identity_here(argv[2])
        print("::notice title=%s::%s" % (IDENTITY_TITLE, json.dumps(
            identity, sort_keys=True, separators=(",", ":"))), file=sys.stderr)
        reuse, why, run_id, url = False, "", "", ""
        try:
            reuse, why, run_id, url = decide_legs(
                os.environ["GITHUB_EVENT_NAME"], os.environ.get("GITHUB_REF", ""),
                os.environ.get("GITHUB_RUN_ID", ""), identity, github, argv[1],
                datetime.now(timezone.utc))
        except Unanswered as error:
            why = "could not ask GitHub, so the legs run (%s)" % error
        except Exception as error:  # noqa: BLE001 -- doubt runs them
            why = "%s: %s" % (type(error).__name__, error)
        if reuse:
            print("::notice title=%s::%s" % (LEGS_TITLE, json.dumps(
                {"run": int(run_id)}, separators=(",", ":"))), file=sys.stderr)
        print("gate_inputs: legs: " + why, file=sys.stderr)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                stream.write("## board legs: %s\n\n%s\n" % (
                    "taken" if reuse else "run here", why))
        print("legs-reuse=" + flag(reuse))
        print("legs-run=" + run_id)
        print("legs-from=" + url)
        return 0
    if argv[:1] == ["verdict"]:
        rest, directory, run_id = argv[1:], None, None
        if rest[:1] == ["--evidence"] and len(rest) >= 2:
            directory, rest = rest[1], rest[2:]
        if rest[:1] == ["--evidence-run"] and len(rest) >= 2:
            run_id, rest = rest[1], rest[2:]
        if rest[:1] in ([], ["--always"]):
            always = ("inputs",) + tuple(rest[1:])
            needs = json.loads(os.environ["NEEDS"])
            expected = event_scope(os.environ) if "GITHUB_EVENT_PATH" in os.environ else None
            evidence = outcomes(directory, run_id) if directory is not None else None
            kept = kept_from((needs.get("inputs") or {}).get("outputs") or {})
            kept_problems = []
            if kept:
                try:
                    kept_problems = confirm_kept(kept, units(json.loads(
                        LANES.read_text(encoding="utf-8"))), github)
                except Exception as error:  # noqa: BLE001 -- unconfirmed fails
                    kept_problems = ["the kept jobs could not be confirmed: %s: %s"
                                     % (type(error).__name__, error)]
                if os.environ.get("GITHUB_REF") == "refs/heads/main":
                    kept_problems.append("main's push kept %s" % ", ".join(sorted(kept)))
            kept_problems += confirm_manifests(
                (needs.get("inputs") or {}).get("outputs") or {}, github)
            problems = verdict(needs, always, expected, evidence, kept_problems)
            for name, job in sorted(needs.items()):
                print("%s: %s" % (name, job.get("result")))
            for port, label in sorted((evidence or {}).items()):
                print("board-%s: %s" % (port, label))
            for problem in problems:
                print("gate_inputs: " + problem, file=sys.stderr)
            print("::notice title=%s::%s" % (VERDICT_TITLE, json.dumps(
                problems, separators=(",", ":")).replace("%", "%25")))
            if os.environ.get("GITHUB_STEP_SUMMARY"):
                shown = expected or inputs_scope(needs)
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                    stream.write(report(needs, problems, shown, evidence))
            return 1 if problems else 0
    print("usage: gate_inputs.py key [REV] | same A B"
          " | reuse WORKFLOW JOB ... | keep WORKFLOW | physical WORKFLOW | scope"
          " | bundles DIR REFINE | identity DIR | legs WORKFLOW DIR"
          " | verdict [--evidence DIR] [--evidence-run RUN] [--always JOB ...]",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
