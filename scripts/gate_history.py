#!/usr/bin/env python3
"""Why gate jobs failed, the lane table, and the re-run of an outside failure.

The gate's history says why a job failed only to someone who reads its
log: the gate-time study of 2026-11-26 rebuilt the causes from 1,024 job
logs.  This script records them by rule and keeps the lane table that
groups the gate's jobs (docs/process.md, "Failure causes and the lane
table").  It computed a selected gate in shadow from 2026-11-26 to
2026-12-03; replayed then, no variant of it saved what the daily
complete gate it needs would cost, and the maintainer retired it, so
every batch runs the complete gate.

The cause of a failed job, the study's mechanical rule:

  - `outside`, by a signature, when its log matches one of the lane
    table's outside signatures (a mirror's 403, a probe's DMI timeout...),
    which the aggregate `gate` job records on the run as it ends;
  - `outside`, by `rerun`, when a later attempt of the same run, or a run
    of the identical tree, passed the same job;
  - `defect` when the branch's next push changed the tree;
  - `pending` while the branch has no next push, or its branch is not
    known, and `unresolved` when it pushed the same tree again.

Beside them, `noise`, by `retry`: a lane whose jobs retried a part for
known noise inside the job (scripts/noise.py), as the aggregate recorded
it, one row per lane and attempt with the parts.  `table` sets each such
lane's retries per run against the noise rate its `noise` entry measured
before the retries existed, and names a lane above it a regression.

A run's branch is GraphQL's while the branch exists; a batch's branch is
deleted when it lands, so `fetch` takes REST's `head_branch` for a run
GraphQL names none of, cached runs included.

The rule agreed with the study's readers on 90% of the jobs it called
defects and found 97% of theirs.

The lane table, `.github/gate-lanes.json`, groups the gate's jobs into
lanes.  Each lane declares the paths whose change reaches it and the lanes
it needs; `item.py batch route` names a failed lane's member by them, the
local selection (`scripts/local_selection.py`) its local checks, and it
holds the outside signatures.  `table --write` records in it the cached
history the causes file was written from.

    fetch [--since DATE]       cache the gate's runs and jobs by GraphQL
    causes                     print each failed job's cause
    table [--write]            the causes by kind, from the cached
                               history, and each lane's noise retries
                               per run against its noise rate; with
                               --write the causes file
    finish                     (gate job) each failed job's outside
                               signature, recorded on the run
    rerun RUN                  (gate-rerun.yml) re-run a branch run's
                               failed jobs once when every one of them
                               failed by an outside signature

Locally it asks GitHub's GraphQL API through `gh`, whose quota is apart
from REST's that the watches share; the jobs' logs, which only REST
serves, are read in the workflows with their own token.  The cache is
`~/.cache/landin/gate-history`, or $LANDIN_GATE_HISTORY.
"""
from datetime import datetime, timedelta, timezone
import fnmatch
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

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / ".github/gate-lanes.json"
CAUSES = ROOT / ".github/gate-causes.jsonl"
#  gate.yml's node, from `gh api repos/OWNER/REPO/actions/workflows/gate.yml`.
WORKFLOW_NODE = "W_kwDOUHUaks4Vq8xu"
FAILED = ("FAILURE", "TIMED_OUT", "STARTUP_FAILURE")
#  The annotation titles the `gate` job writes: the failed jobs' outside
#  signatures, and the parts its jobs retried for known noise
#  (scripts/noise.py's NOTE).
CAUSE_NOTE = "gate-causes"
RETRY_NOTE = "noise-retries"
#  Logs read in one run: a run with more failed jobs is past one cause.
MAX_LOGS = 12


def cache_dir():
    return Path(os.environ.get("LANDIN_GATE_HISTORY")
                or Path.home() / ".cache/landin/gate-history")


def when(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None


# ------------------------------------------------------------ the lane table

def load_table(path=TABLE):
    with open(path, encoding="utf-8") as stream:
        return json.load(stream)


def write_table(table, path=TABLE):
    with open(path, "w", encoding="utf-8") as stream:
        json.dump(table, stream, indent=1, sort_keys=False)
        stream.write("\n")


def lane_index(table):
    """Job name -> lane."""
    return {job: lane for lane, row in table["lanes"].items() for job in row["jobs"]}


def lane_of(name, index):
    """NAME's lane: the table's, or for a job the table no longer has, its
    name without a shard number."""
    if name in index:
        return index[name]
    found = re.match(r"^(determinism / manifest \([\w-]+) \d+\)$", name)
    if found:
        return found.group(1) + ")"
    found = re.match(r"^(.*)-\d$", name)
    return found.group(1) if found else name


def expand(globs, sets):
    """GLOBS with each `@set` replaced by the table's set of that name.

    A `!GLOB` in a list leaves out of that list's own globs the paths it
    matches: `["compiler/tests/**", "!compiler/tests/xtensa/**"]` is the
    tests but Xtensa's.  It narrows no set the list names, so a lane that
    names `@corpus` and `@firmware-env` is reached by the Xtensa tests
    through the second.  Each such glob comes out as `GLOB!EXCEPT...`,
    which `matches` reads."""
    out, own, excepted = [], [], []
    for glob in globs:
        if glob.startswith("@"):
            out.extend(expand(sets[glob[1:]], sets))
        elif glob.startswith("!"):
            excepted.append(glob[1:])
        else:
            own.append(glob)
    return ["!".join([glob] + excepted) for glob in own] + out


def matches(path, glob):
    """Whether PATH is one of GLOB's: `*` and `?` as fnmatch has them, a
    trailing `/**` any path below, and each `!EXCEPT` expand appended a
    path left out."""
    glob, *excepted = glob.split("!")

    def one(pattern):
        return fnmatch.fnmatchcase(path, pattern) or (
            pattern.endswith("/**") and path.startswith(pattern[:-2]))

    return one(glob) and not any(one(pattern) for pattern in excepted)


def reaches(paths, globs):
    """The first path of PATHS a glob of GLOBS matches, or None."""
    for path in paths:
        for glob in globs:
            if matches(path, glob):
                return path
    return None


def signatures(table):
    return [(row["name"], re.compile(row["pattern"]))
            for row in table.get("signatures", [])]


STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?")
#  Lines before a job's first error that a signature is looked for in.
WINDOW = 60


def failure_lines(log, window=WINDOW):
    """The lines that say why LOG's job failed: the WINDOW lines up to its
    first `##[error]` and the few errors beside it, or its last WINDOW.  A
    retry earlier in the job that met a mirror's 403 and then succeeded is
    no cause of a later failure."""
    lines = [STAMP.sub("", line) for line in log.splitlines()]
    for number, line in enumerate(lines):
        if line.startswith("##[error]"):
            return lines[max(0, number - window):number + 6]
    return lines[-window:]


def signature_of(log, patterns):
    """The first outside signature a line of LOG's failure matches, or
    None.  Lines lose their runner timestamp first."""
    for line in failure_lines(log):
        for name, pattern in patterns:
            if pattern.search(line):
                return name
    return None


# ------------------------------------------------------------------ GitHub

def gh_graphql(query):
    """Locally: `gh`, its GraphQL quota."""
    for attempt in range(4):
        done = subprocess.run(["gh", "api", "graphql", "-f", "query=" + query],
                              capture_output=True, text=True, timeout=120)
        if done.returncode == 0:
            answer = json.loads(done.stdout)
            if "errors" not in answer:
                return answer["data"]
        time.sleep(5 * (attempt + 1))
    raise RuntimeError("GraphQL did not answer: %s" % (done.stderr or done.stdout)[:300])


def gh_rest(path):
    """Locally: `gh`'s REST, for the one field GraphQL loses."""
    done = subprocess.run(["gh", "api", "repos/{owner}/{repo}/" + path],
                          capture_output=True, text=True, timeout=60, cwd=ROOT)
    if done.returncode:
        raise RuntimeError("REST did not answer %s: %s" % (path, done.stderr[:300]))
    return json.loads(done.stdout)


def token_request(url, data=None, accept="application/vnd.github+json"):
    """In a workflow: the job's own token, never the shared one."""
    request = urllib.request.Request(url, data=data, headers={
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
        "Accept": accept})
    if data is not None:
        request.method = "POST"
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def token_graphql(query):
    url = os.environ.get("GITHUB_GRAPHQL_URL", "https://api.github.com/graphql")
    answer = json.loads(token_request(url, json.dumps({"query": query}).encode()))
    if "errors" in answer:
        raise RuntimeError("GraphQL: %s" % answer["errors"][:1])
    return answer["data"]


def token_rest(path, data=None, raw=False):
    url = "%s/repos/%s/%s" % (os.environ.get("GITHUB_API_URL", "https://api.github.com"),
                              os.environ["GITHUB_REPOSITORY"], path)
    body = token_request(url, data)
    return body if raw else json.loads(body or b"{}")


RUN_FIELDS = """databaseId event createdAt
checkSuite { id status conclusion branch { name } commit { oid tree { oid } }
  checkRuns(first: 100, filterBy: {checkType: ALL}) {
    pageInfo { hasNextPage endCursor }
    nodes { id databaseId name conclusion startedAt completedAt } } }"""


def runs_page(graphql, cursor=None, first=20, fields=RUN_FIELDS):
    after = ', after: "%s"' % cursor if cursor else ""
    data = graphql('{ node(id: "%s") { ... on Workflow { runs(first: %d%s) {'
                   ' pageInfo { hasNextPage endCursor } nodes { %s } } } } }'
                   % (WORKFLOW_NODE, first, after, fields))
    return data["node"]["runs"]


def more_checks(graphql, suite, cursor):
    nodes = []
    while cursor:
        data = graphql('{ node(id: "%s") { ... on CheckSuite { checkRuns(first: 100,'
                       ' after: "%s", filterBy: {checkType: ALL}) { pageInfo'
                       ' { hasNextPage endCursor } nodes { id databaseId name'
                       ' conclusion startedAt completedAt } } } } }' % (suite, cursor))
        checks = data["node"]["checkRuns"]
        nodes += checks["nodes"]
        cursor = checks["pageInfo"]["endCursor"] if checks["pageInfo"]["hasNextPage"] else None
    return nodes


def notes(graphql, ids):
    """Check run id -> {annotation title: message} for the `gate` jobs."""
    found = {}
    for start in range(0, len(ids), 40):
        part = ids[start:start + 40]
        #  The aggregate writes few; 50 leaves room for warnings beside them.
        data = graphql('{ nodes(ids: [%s]) { ... on CheckRun { id annotations(first: 50)'
                       ' { nodes { title message } } } } }'
                       % ", ".join('"%s"' % node for node in part))
        for node in data["nodes"]:
            if node:
                found[node["id"]] = {row["title"]: row["message"]
                                     for row in node["annotations"]["nodes"]
                                     if row["title"] in (CAUSE_NOTE, RETRY_NOTE)}
    return found


def normal(node, checks):
    suite = node["checkSuite"]
    return {"run": node["databaseId"], "event": node["event"], "created": node["createdAt"],
            "branch": (suite.get("branch") or {}).get("name"),
            "sha": suite["commit"]["oid"], "tree": suite["commit"]["tree"]["oid"],
            "status": suite["status"], "conclusion": suite["conclusion"],
            "jobs": [[c["databaseId"], c["name"], c["conclusion"], c["startedAt"],
                      c["completedAt"]] for c in checks],
            "gate_ids": [[c["id"], c["startedAt"]] for c in
                         sorted(checks, key=lambda c: c["databaseId"]) if c["name"] == "gate"]}


def head_branches(rest, ids):
    """Run id -> REST's `head_branch`, which outlives the branch: GraphQL's
    `checkSuite.branch` is null once it is deleted, and no other GraphQL
    field names it."""
    return {number: rest("actions/runs/%d" % number).get("head_branch") for number in ids}


def fill_branches(rest, directory):
    """Name the branch of every cached run that has none, from REST."""
    runs = directory / "runs"
    missing = [path for path in sorted(runs.glob("*.json"))
               if json.loads(path.read_text()).get("branch") is None]
    found = head_branches(rest, [int(path.stem) for path in missing])
    for path in missing:
        run = json.loads(path.read_text())
        if found.get(run["run"]):
            run["branch"], run["branch_from"] = found[run["run"]], "rest"
            path.write_text(json.dumps(run))
    return sum(1 for value in found.values() if value)


def fetch(graphql, directory, since, rest=None):
    """Cache every gate run created since SINCE, newest first, until a page
    holds only runs already cached complete; then, with REST, name the
    branch of each cached run GraphQL gave none."""
    fetched = fetch_runs(graphql, directory, since)
    if rest is not None:
        fill_branches(rest, directory)
    return fetched


def fetch_runs(graphql, directory, since):
    runs = directory / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    cursor, fetched = None, 0
    while True:
        page = runs_page(graphql, cursor)
        new, old = [], 0
        for node in page["nodes"]:
            if node["createdAt"] < since:
                old += 1
                continue
            path = runs / ("%d.json" % node["databaseId"])
            if path.exists() and json.loads(path.read_text())["status"] == "COMPLETED":
                old += 1
                continue
            suite = node["checkSuite"]
            checks = suite["checkRuns"]["nodes"]
            if suite["checkRuns"]["pageInfo"]["hasNextPage"]:
                checks += more_checks(graphql, suite["id"],
                                      suite["checkRuns"]["pageInfo"]["endCursor"])
            new.append(normal(node, checks))
        gate_ids = [node for run in new if run["status"] == "COMPLETED"
                    for node, _ in run["gate_ids"]]
        found = notes(graphql, gate_ids) if gate_ids else {}
        for run in new:
            #  Each attempt's aggregate, in order, with what it recorded.
            run["gates"] = [[started, found.get(node, {})]
                            for node, started in run.pop("gate_ids")]
            (runs / ("%d.json" % run["run"])).write_text(json.dumps(run))
        fetched += len(new)
        if not page["pageInfo"]["hasNextPage"] or old == len(page["nodes"]):
            return fetched
        cursor = page["pageInfo"]["endCursor"]


def cached_runs(directory):
    runs = []
    for path in sorted((directory / "runs").glob("*.json")):
        runs.append(json.loads(path.read_text()))
    runs.sort(key=lambda run: (run["created"], run["run"]))
    return runs


# --------------------------------------------------------------- the causes

def attempts(run):
    """Job name -> its check runs in attempt order."""
    by = {}
    for job in sorted(run["jobs"], key=lambda job: job[0]):
        by.setdefault(job[1], []).append(job)
    return by


def recorded_signature(run, job):
    """JOB's signature as the aggregate that ran after it recorded it."""
    for started, notes in run.get("gates", []):
        if started and job[4] and started >= job[4]:
            for part in (notes.get(CAUSE_NOTE) or "").split(";"):
                name, _, signature = part.strip().rpartition("=")
                if name == job[1] and signature != "-":
                    return signature
            return None
    return None


def causes(runs, seeded=None):
    """One row per failed attempt of a job: the run, the job, its cause and
    what decided it.  SEEDED maps a job's id to a signature found apart."""
    seeded = seeded or {}
    by_branch, passed_on = {}, {}
    for run in runs:
        by_branch.setdefault(run["branch"], []).append(run)
        for name, tries in attempts(run).items():
            if tries[-1][2] == "SUCCESS":
                passed_on.setdefault((run["tree"], name), []).append(run["run"])
    rows = []
    for run in runs:
        #  A run whose branch is not known has no next push: pooled with the
        #  other unknown ones, it would be judged by an unrelated branch.
        later = [other for other in by_branch[run["branch"]]
                 if other["created"] > run["created"] and other["sha"] != run["sha"]
                 and other["event"] == "push"] if run["branch"] is not None else []
        for name, tries in attempts(run).items():
            if name == "gate":
                continue
            for number, job in enumerate(tries, 1):
                if job[2] not in FAILED:
                    continue
                signature = seeded.get(job[0]) or recorded_signature(run, job)
                if signature:
                    cause, by = "outside", signature
                elif any(other[2] == "SUCCESS" for other in tries[number:]):
                    cause, by = "outside", "rerun"
                elif [other for other in passed_on.get((run["tree"], name), [])
                      if other != run["run"]]:
                    cause, by = "outside", "same-tree"
                elif run["branch"] is None:
                    cause, by = "pending", "no-branch"
                elif not later:
                    cause, by = "pending", "no-next-push"
                elif later[0]["tree"] != run["tree"]:
                    cause, by = "defect", "next-push"
                else:
                    cause, by = "unresolved", "same-tree-pushed"
                rows.append({"run": run["run"], "attempt": number, "job": name,
                             "date": run["created"][:10], "branch": run["branch"],
                             "cause": cause, "by": by})
        rows += retried(run)
    return rows


def retried(run):
    """One row per lane of each attempt whose aggregate recorded parts its
    jobs retried for known noise (scripts/noise.py): cause `noise`, by
    `retry`, beside the re-runs, with the parts and how many passed."""
    rows = []
    for number, (_, notes) in enumerate(run.get("gates", []), 1):
        try:
            lanes = json.loads(notes.get(RETRY_NOTE) or "{}")
        except ValueError:
            continue
        for lane, entry in sorted(lanes.items()):
            rows.append({"run": run["run"], "attempt": number, "job": lane,
                         "date": run["created"][:10], "branch": run["branch"],
                         "cause": "noise", "by": "retry", "parts": entry.get("parts", []),
                         "passed": entry.get("passed", 0), "failed": entry.get("failed", 0)})
    return rows


def retry_rates(runs, rows, table):
    """Each lane that retried: its retried parts that passed per run of the
    lane, against the noise rate its table entry measured before the
    retries existed; a lane whose count passes retry_bound's is named a
    regression."""
    ran, index = {}, lane_index(table)
    for run in runs:
        for name in {job[1] for job in run["jobs"]}:
            ran.setdefault(lane_of(name, index), set()).add(run["run"])
    found = {}
    for row in rows:
        if row["cause"] == "noise":
            found[row["job"]] = found.get(row["job"], 0) + row["passed"]
    rates = {}
    for lane, passed in sorted(found.items()):
        runs_of = len(ran.get(lane, ())) or 1
        noise = table["lanes"].get(lane, {}).get("noise") or {}
        rate = noise.get("rate")
        bound = retry_bound(rate, runs_of) if rate is not None else None
        rates[lane] = {"retried": passed, "runs": runs_of, "per_run": round(passed / runs_of, 4),
                       "noise_rate": rate, "bound": bound,
                       "regression": bound is not None and passed > bound}
    return rates


def retry_bound(rate, runs):
    """The retried parts RUNS runs of a lane may need at its noise RATE
    before the count is a regression: the expected count with three
    standard deviations of a Poisson count and one besides, so that a
    lane measured at no noise may meet it once."""
    expected = rate * runs
    return int(expected + 3 * expected ** 0.5) + 1


def update_table(table, runs, rows, today):
    """Record in TABLE the cached history the causes were read from."""
    table["history"] = {"from": runs[0]["created"][:10] if runs else None,
                        "to": runs[-1]["created"][:10] if runs else None,
                        "runs": len(runs), "failed_jobs": len(rows),
                        "updated": today.date().isoformat()}
    return table


# ------------------------------------------------------------- the re-run

def failed_jobs(jobs):
    """The failed jobs of one attempt's listing, the aggregate's left out."""
    #  A job past its time limit may say `cancelled`; counted, it holds a
    #  re-run back rather than letting it through.
    return [job for job in jobs if job.get("conclusion") in ("failure", "timed_out", "cancelled")
            and job["name"] != "gate"]


def classify_logs(jobs, read_log, patterns, limit=MAX_LOGS):
    """Job name -> signature or None, for each failed job of JOBS."""
    found = {}
    for job in failed_jobs(jobs)[:limit]:
        try:
            found[job["name"]] = signature_of(read_log(job["id"]), patterns)
        except (urllib.error.URLError, OSError, ValueError, subprocess.SubprocessError):
            found[job["name"]] = None
    for job in failed_jobs(jobs)[limit:]:
        found[job["name"]] = None
    return found


def rerun_decision(run, found, head, rerunnable):
    """(rerun, why) for a finished branch run whose failed jobs FOUND names
    with their signatures; HEAD is its branch's commit now.  RERUNNABLE
    names the signatures a second attempt can pass: a stale image's does
    not."""
    if run.get("head_branch") == "main":
        return False, "main's gate is investigated, never re-run blindly"
    if run.get("event") != "push":
        return False, "only a branch push is re-run"
    if run.get("run_attempt", 1) != 1:
        return False, "already re-run once"
    if head != run.get("head_sha"):
        return False, "the branch has moved on to %s" % (head or "nothing")[:12]
    if not found:
        return False, "no failed job to re-run"
    plain = sorted(name for name, signature in found.items()
                   if not signature or signature not in rerunnable)
    if plain:
        return False, "matched no outside signature a re-run can pass: " + ", ".join(plain)
    return True, "every failed job failed outside the change: " + ", ".join(
        "%s (%s)" % item for item in sorted(found.items()))


def attempt_jobs(run_id, attempt):
    jobs, page = [], 1
    while True:
        listing = token_rest("actions/runs/%s/attempts/%s/jobs?per_page=30&page=%d"
                             % (run_id, attempt, page))
        jobs += listing.get("jobs", [])
        if not listing.get("jobs") or len(jobs) >= listing.get("total_count", 0):
            return jobs
        page += 1


def job_log(job_id):
    """A job's log.  GitHub answers with a redirect to storage that refuses
    the token, which `gh` drops there and urllib would send on."""
    path = "repos/%s/actions/jobs/%s/logs" % (os.environ["GITHUB_REPOSITORY"], job_id)
    #  A log holds colour escapes, which a newer `gh` refuses to print
    #  without the flag an older one does not know.
    done = subprocess.run(["gh", "api", "--allow-escape-sequences", path],
                          capture_output=True, timeout=20)
    if done.returncode and b"unknown flag" in done.stderr:
        done = subprocess.run(["gh", "api", path], capture_output=True, timeout=20)
    if done.returncode:
        raise OSError("no log for job %s: %s" % (job_id, done.stderr.decode()[:200]))
    return done.stdout.decode("utf-8", "replace")


# -------------------------------------------------------------------- main

def write_summary(text):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(text)
    else:
        sys.stdout.write(text)


def today_utc():
    return datetime.now(timezone.utc)


def command_finish():
    """The gate job's half: record each failed job's outside signature on
    the run."""
    table = load_table()
    try:
        jobs = attempt_jobs(os.environ["GITHUB_RUN_ID"], os.environ.get("GITHUB_RUN_ATTEMPT", "1"))
        found = classify_logs(jobs, job_log, signatures(table))
    except Exception as error:  # noqa: BLE001
        print("gate_history: could not read the failed jobs: %s" % error, file=sys.stderr)
        return 0
    if found:
        print("::notice title=%s::%s" % (CAUSE_NOTE, ";".join(
            "%s=%s" % (name, signature or "-") for name, signature in sorted(found.items()))),
            flush=True)
        write_summary("\n## Failed jobs' outside signatures\n\n" + "".join(
            "- `%s`: %s\n" % (name, signature or "none; a cause is the change's until shown otherwise")
            for name, signature in sorted(found.items())))
    if int(os.environ.get("GITHUB_RUN_ATTEMPT", "1")) > 1:
        write_summary("\nAttempt %s, started by %s.\n" % (
            os.environ["GITHUB_RUN_ATTEMPT"], os.environ.get("GITHUB_TRIGGERING_ACTOR", "?")))
    return 0


def command_rerun(run_id):
    table = load_table()
    run = token_rest("actions/runs/%s" % run_id)
    try:
        head = token_rest("branches/%s" % urllib.parse.quote(run["head_branch"], safe=""))[
            "commit"]["sha"]
    except urllib.error.HTTPError:
        head = None
    jobs = attempt_jobs(run_id, run.get("run_attempt", 1))
    found = classify_logs(jobs, job_log, signatures(table))
    rerun, why = rerun_decision(run, found, head, {
        row["name"] for row in table.get("signatures", []) if row.get("rerun")})
    write_summary("## Gate run [%s](%s), attempt %s\n\n%s: %s.\n" % (
        run_id, run.get("html_url", ""), run.get("run_attempt", 1),
        "Re-run its failed jobs once" if rerun else "Not re-run", why))
    print("gate_history: %s" % why, file=sys.stderr)
    if rerun:
        token_rest("actions/runs/%s/rerun-failed-jobs" % run_id, data=b"{}")
    return 0


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if argv[:1] == ["fetch"] and (len(argv) == 1 or len(argv) == 3 and argv[1] == "--since"):
        since = argv[2] if len(argv) == 3 else \
            (today_utc() - timedelta(weeks=10)).date().isoformat()
        print("%d runs fetched into %s (set $LANDIN_GATE_HISTORY for another"
              " cache)" % (fetch(gh_graphql, cache_dir(), since, gh_rest),
                          cache_dir()))
        return 0
    if argv == ["causes"]:
        for row in causes(cached_runs(cache_dir()), seeded_signatures()):
            print("%(date)s %(run)s/%(attempt)s %(job)s: %(cause)s (%(by)s)" % row)
        return 0
    if argv in (["table"], ["table", "--write"]):
        table = load_table()
        runs = cached_runs(cache_dir())
        rows = causes(runs, seeded_signatures())
        update_table(table, runs, rows, today_utc())
        if "--write" in argv:
            write_table(table)
            with open(CAUSES, "w", encoding="utf-8") as stream:
                for row in rows:
                    stream.write(json.dumps(row, sort_keys=True) + "\n")
        else:
            kinds = {}
            for row in rows:
                kinds[row["cause"]] = kinds.get(row["cause"], 0) + 1
            json.dump({"history": table["history"], "causes": kinds,
                       "retries": retry_rates(runs, rows, table)}, sys.stdout, indent=1)
            print()
        return 0
    if argv == ["finish"]:
        return command_finish()
    if argv[:1] == ["rerun"] and len(argv) == 2:
        return command_rerun(argv[1])
    print(__doc__.split("\n\n    fetch")[0][:0] + "usage: gate_history.py fetch [--since DATE]"
          " | causes | table [--write] | finish | rerun RUN",
          file=sys.stderr)
    return 2


def seeded_signatures():
    """Signatures found for runs before the gate recorded them: job id ->
    name, in the cache's seeded.json."""
    path = cache_dir() / "seeded.json"
    if not path.exists():
        return {}
    return {int(key): value for key, value in json.loads(path.read_text()).items()}


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
