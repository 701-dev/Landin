#!/usr/bin/env python3
"""Noise retried inside its job, and reported.

Four checks met noise that cost a whole gate cycle each time it failed a
job: `measure-time`'s tolerance, the emulated FreeBSD and RV64 lanes at
their time limits, a flaky script test and the Windows arm64 debugger
session, with the Microsoft links a fifth, in the gate-cost tabulation of
2026-11-28 (D4395).  Each retries inside its job the one part that
met the noise, the timed pair, the program past its limit, the test, the
session or the link, at most MAX_RETRIES times and never past the job's
limit, and records here every part it retried.  A retry is never silent:

  - the check's own log names it as it happens;
  - `report`, a step of each job that can retry, writes the job's summary
    with each retried part, its first result and its retried ones, and one
    annotation per part;
  - `aggregate`, a step of the `gate` job, counts the run's retries by
    lane in one annotation, `noise-retries`, which scripts/gate_history.py
    records as causes beside the re-runs, and fails the gate naming a
    regression when a lane retried more parts than its noise rate allows;
    the rate, measured before the retries existed, is the lane's `noise`
    entry in .github/gate-lanes.json.

A retry runs on branch and batch pushes and a dispatch off `main` only
(D4395): gate.yml sets LANDIN_NOISE_RETRIES to MAX_RETRIES there and to 0
on `main`'s push and the schedule, where the first failure fails the job.
Unset, as on a developer's host, it is 0: a local run reports a failure at
once.

    noise.py report [FILE]            each job's summary and annotations
    noise.py aggregate DIRECTORY      the gate job's count and its verdict

Environment:

  LANDIN_NOISE_RETRIES  the retries a part may take, at most MAX_RETRIES.
  LANDIN_NOISE_RECORD   the JSON-lines file each retried part is appended
                        to; by default noise-retries/retries.jsonl under
                        RUNNER_TEMP, which each job uploads as the artifact
                        `noise-retries-JOB-INDEX`.

A record is one line of JSON:

  {"lane": LANE, "part": PART, "first": TEXT, "retries": [TEXT, ...],
   "passed": BOOL, "seconds": [FIRST, RETRY, ...]}

LANE is the lane table's key, PART names the one part in the lane's own
terms (the pair, the fixture, the test, the session, the link), FIRST is
the first attempt's result and each RETRIES entry a retried one's, and
PASSED whether the last attempt passed.  A writer in another language,
the Ada test program's RV64 lane, writes the same line.
"""
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / ".github/gate-lanes.json"
MAX_RETRIES = 2
RETRIES = "LANDIN_NOISE_RETRIES"
RECORD = "LANDIN_NOISE_RECORD"
#  The annotation title `aggregate` writes and gate_history.py reads back.
NOTE = "noise-retries"
#  A lane with no measured rate may retry this many parts in one run.
DEFAULT_ALLOWED = 1


def retries_allowed(environ=None):
    """The retries a part may take in this job: 0 unless the gate allows
    them, never more than MAX_RETRIES."""
    environ = os.environ if environ is None else environ
    try:
        wanted = int(environ.get(RETRIES, "0") or "0")
    except ValueError:
        return 0
    return max(0, min(wanted, MAX_RETRIES))


def record_path(environ=None):
    environ = os.environ if environ is None else environ
    if environ.get(RECORD):
        return Path(environ[RECORD])
    if environ.get("RUNNER_TEMP"):
        return Path(environ["RUNNER_TEMP"]) / "noise-retries" / "retries.jsonl"
    return None


def record(lane, part, first, retries, passed, seconds=None, environ=None, log=None):
    """Append one retried part's record, and name it in the log at once."""
    row = {"lane": lane, "part": part, "first": first, "retries": list(retries),
           "passed": bool(passed)}
    if seconds is not None:
        row["seconds"] = [round(value, 3) for value in seconds]
    print("noise: %s" % describe(row), file=log or sys.stderr, flush=True)
    path = record_path(environ)
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    return row


def retry(lane, part, attempt, noisy, describe_result=str, deadline=None,
          environ=None, clock=time.monotonic, log=None):
    """Run ATTEMPT() and, while NOISY(result) says the result is the
    noise this check retries, run it again, at most retries_allowed()
    times and none that would start past DEADLINE, a CLOCK value.  A part
    that was retried is recorded, whether its last attempt passed or not.
    Returns the last result."""
    started = clock()
    result = attempt()
    seconds = [clock() - started]
    if not noisy(result):
        return result
    first, retried = describe_result(result), []
    allowed = retries_allowed(environ)
    while len(retried) < allowed:
        if deadline is not None and clock() + seconds[-1] > deadline:
            print("noise: %s %s: no retry, it would end past the job's limit"
                  % (lane, part), file=log or sys.stderr, flush=True)
            break
        started = clock()
        result = attempt()
        seconds.append(clock() - started)
        retried.append(describe_result(result))
        if not noisy(result):
            break
    if retried:
        record(lane, part, first, retried, not noisy(result), seconds,
               environ=environ, log=log)
    return result


def describe(row):
    outcome = "passed on retry %d" % len(row["retries"]) if row["passed"] else \
        "failed on every retry"
    return "%s, %s: first %s; retried %s; %s" % (
        row["lane"], row["part"], row["first"], "; ".join(row["retries"]), outcome)


def read_records(paths):
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def write_summary(text, environ=None):
    environ = os.environ if environ is None else environ
    path = environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(text)
    else:
        sys.stdout.write(text)


def summary(rows):
    lines = ["\n## Noise retried in this job\n\n",
             "| lane | part | first | retried | result |\n", "|---|---|---|---|---|\n"]
    for row in rows:
        lines.append("| %s | %s | %s | %s | %s |\n" % (
            row["lane"], row["part"].replace("|", "\\|"), row["first"].replace("|", "\\|"),
            "; ".join(row["retries"]).replace("|", "\\|"),
            "passed on retry %d" % len(row["retries"]) if row["passed"]
            else "failed on every retry"))
    return "".join(lines)


def command_report(path, environ=None, out=None):
    """The job's half: its summary and one annotation per retried part."""
    out = out or sys.stdout
    path = Path(path) if path else record_path(environ)
    if path is None or not path.exists():
        return 0
    rows = read_records([path])
    if not rows:
        return 0
    for row in rows:
        print("::warning title=Noise retried::%s" % describe(row), file=out, flush=True)
    write_summary(summary(rows), environ)
    return 0


def allowance(table, lane):
    noise = table.get("lanes", {}).get(lane, {}).get("noise") or {}
    return int(noise.get("allowed", DEFAULT_ALLOWED))


def verdict(rows, table):
    """(counts, regressions): each lane's retried parts that passed, and the
    lanes past what their noise rate allows, with their allowance.  A part
    that failed on every retry failed its job, which fails the gate
    already; it is counted, not judged again."""
    counts = {}
    for row in rows:
        entry = counts.setdefault(row["lane"], {"passed": 0, "failed": 0, "parts": []})
        entry["passed" if row["passed"] else "failed"] += 1
        entry["parts"].append(row["part"])
    regressions = {lane: allowance(table, lane) for lane, entry in counts.items()
                   if entry["passed"] > allowance(table, lane)}
    return counts, regressions


ARTIFACT_ATTEMPT = re.compile(r"^(noise-retries-.+)-(\d+)$")


def latest_attempt_paths(directory):
    """The .jsonl files under DIRECTORY, keeping only the highest run_attempt
    artifact per leg so a clean rerun supersedes an earlier attempt's retry."""
    paths = sorted(directory.rglob("*.jsonl")) if directory.is_dir() else []
    by_leg = {}
    other = []
    for path in paths:
        matched = ARTIFACT_ATTEMPT.match(path.parent.name)
        if matched:
            leg, attempt = matched.group(1), int(matched.group(2))
            prev = by_leg.get(leg)
            if prev is None or attempt > prev[0]:
                by_leg[leg] = (attempt, [path])
            elif attempt == prev[0]:
                prev[1].append(path)
        else:
            other.append(path)
    out = list(other)
    for _, kept in sorted(by_leg.values(), key=lambda item: item[1][0]):
        out.extend(kept)
    return sorted(out)


def command_aggregate(directory, table_path=TABLE, environ=None, out=None):
    """The gate job's half: one annotation counting the run's retries by
    lane, and a failure naming each lane past its noise rate."""
    out = out or sys.stdout
    directory = Path(directory)
    paths = latest_attempt_paths(directory)
    rows = read_records(paths)
    with open(table_path, encoding="utf-8") as stream:
        table = json.load(stream)
    counts, regressions = verdict(rows, table)
    if not counts:
        write_summary("\n## Noise retried\n\nNo job retried a part.\n", environ)
        return 0
    print("::notice title=%s::%s" % (NOTE, json.dumps(
        {lane: {"passed": entry["passed"], "failed": entry["failed"], "parts": entry["parts"]}
         for lane, entry in sorted(counts.items())}, sort_keys=True)), file=out, flush=True)
    text = ["\n## Noise retried\n\n", "| lane | passed on a retry | failed every retry | allowed | parts |\n",
            "|---|---|---|---|---|\n"]
    for lane, entry in sorted(counts.items()):
        text.append("| %s | %d | %d | %d | %s |\n" % (
            lane, entry["passed"], entry["failed"], allowance(table, lane),
            ", ".join(entry["parts"]).replace("|", "\\|")))
    for lane, allowed in sorted(regressions.items()):
        message = ("%s retried %d parts that then passed, past the %d its noise rate allows"
                   " (.github/gate-lanes.json): a regression until shown otherwise"
                   % (lane, counts[lane]["passed"], allowed))
        print("::error title=Noise past its rate::%s" % message, file=out, flush=True)
        text.append("\n**Regression:** %s.\n" % message)
    write_summary("".join(text), environ)
    return 1 if regressions else 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    if argv[0] == "report" and len(argv) <= 2:
        return command_report(argv[1] if len(argv) == 2 else None)
    if argv[0] == "aggregate" and len(argv) == 2:
        return command_aggregate(argv[1])
    print("usage: noise.py report [FILE] | aggregate DIRECTORY", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
