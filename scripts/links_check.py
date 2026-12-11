#!/usr/bin/env python3
"""The links workflow's check: a wrong link apart from a host briefly down.

lychee's own retries (lychee.toml, three two seconds apart) fall inside a
burst of 5xx answers, and the `links` workflow failed on sixteen
github.com pages of unrelated repositories answering 503 at once, and on
another forge's timeout, each run then read by hand to tell (D4397).  This
runs lychee once over the documents, then asks again, after WAITS, for
each link that met a host's trouble rather than a wrong address: a 5xx
answer or a timeout.  What still fails after the last wait is a host the
run could not reach, named apart from the broken links and reported, not
failed; a link answered 4xx, or whose host does not exist or refuses the
connection, is broken and fails the run.

    links_check.py [--wait SECONDS]... -- LYCHEE [ARGUMENT]...

LYCHEE and its arguments are the first run's command; this adds
`--format json --output FILE`.  A later pass runs the same command over a
scratch document listing the links that met trouble, in place of the
documents.
The job's summary lists the broken links and the hosts not reached; an
annotation names each.  Exit 1 when a link is broken, 2 on a usage error.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.parse

#  Two more passes: a minute, then four more, past the bursts met so far.
WAITS = (60, 240)


def failures(report):
    """[(document, url, code, text, timed_out)] of a lychee JSON report."""
    rows = []
    for key, timed_out in (("error_map", False), ("timeout_map", True)):
        for document, entries in sorted((report.get(key) or {}).items()):
            for entry in entries:
                status = entry.get("status") or {}
                rows.append((document, entry["url"], status.get("code"),
                             status.get("text", ""), timed_out))
    return rows


def transient(code, text, timed_out):
    """Whether a failure is a host's trouble rather than a wrong link."""
    if timed_out or (isinstance(code, int) and 500 <= code <= 599):
        return True
    return "timed out" in text.lower() or "timeout" in text.lower()


def host(url):
    return urllib.parse.urlsplit(url).netloc or url


def run_lychee(command, inputs, output, runner=subprocess.run):
    """Run COMMAND with INPUTS appended, its report in OUTPUT; the report."""
    runner(command + ["--format", "json", "--output", str(output)] + list(inputs),
           check=False)
    try:
        return json.loads(Path(output).read_text())
    except (OSError, ValueError):
        raise SystemExit("links_check: lychee wrote no report at %s" % output)


def check(command, waits=WAITS, runner=subprocess.run, sleep=time.sleep, scratch=None):
    """(broken, unreachable): the failures that are the links' and the
    ones the hosts still had after every wait, each (document, url, why)."""
    scratch = Path(scratch or tempfile.mkdtemp(prefix="links-"))
    first = failures(run_lychee(command, [], scratch / "pass-0.json", runner))
    broken = [(doc, url, text) for doc, url, code, text, out in first
              if not transient(code, text, out)]
    pending = {}
    for doc, url, code, text, out in first:
        if transient(code, text, out):
            pending.setdefault(url, []).append(doc)
    why = {url: text for _, url, _, text, _ in first}
    for number, wait in enumerate(waits, 1):
        if not pending:
            break
        print("links_check: %d links met a host's trouble; asking again in %d s"
              % (len(pending), wait), flush=True)
        sleep(wait)
        #  Given a URL, lychee checks the links on that page; given a
        #  document listing the links, it checks the links themselves.
        listing = scratch / ("pass-%d.md" % number)
        listing.write_text("".join("<%s>\n" % url for url in sorted(pending)))
        again = failures(run_lychee(base_command(command), [str(listing)],
                                    scratch / ("pass-%d.json" % number), runner))
        failing = {}
        for _, url, code, text, out in again:
            why[url] = text
            failing[url] = failing.get(url, True) and transient(code, text, out)
        for url, docs in pending.items():
            if url in failing and not failing[url]:
                broken += [(doc, url, why[url]) for doc in docs]
        pending = {url: docs for url, docs in pending.items() if failing.get(url)}
    unreachable = [(doc, url, why[url]) for url, docs in sorted(pending.items())
                   for doc in docs]
    return broken, unreachable


def base_command(command):
    """COMMAND without its document inputs: a later pass names the links.
    `--files-from FILE` is the only input the workflow gives."""
    out, skip = [], False
    for argument in command:
        if skip:
            skip = False
            continue
        if argument == "--files-from":
            skip = True
            continue
        if argument.startswith("--files-from="):
            continue
        out.append(argument)
    return out


def report(broken, unreachable, waits=WAITS, out=sys.stdout):
    text = []
    for doc, url, why in broken:
        print("::error file=%s,title=Broken link::%s: %s" % (doc, url, why), file=out)
    hosts = {}
    for doc, url, why in unreachable:
        hosts.setdefault(host(url), []).append((doc, url, why))
    for name, rows in sorted(hosts.items()):
        print("::warning title=Host not reached::%s: %d links, still failing after %d s: %s"
              % (name, len(rows), sum(waits), rows[0][2]), file=out)
    text.append("## Links\n\n")
    text.append("%d broken, %d links on %d hosts not reached.\n"
                % (len(broken), len(unreachable), len(hosts)))
    if broken:
        text.append("\n### Broken links\n\n")
        text += ["- `%s`: %s (%s)\n" % (doc, url, why) for doc, url, why in broken]
    if hosts:
        text.append("\n### Hosts not reached, the links' fault unknown\n\n")
        for name, rows in sorted(hosts.items()):
            text.append("- %s: %s\n" % (name, ", ".join(url for _, url, _ in rows)))
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write("".join(text))
    else:
        out.write("".join(text))


def main(argv):
    if "--" not in argv:
        print(__doc__, file=sys.stderr)
        return 2
    split = argv.index("--")
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--wait", type=int, action="append",
                        help="seconds before a later pass; default %s" % (WAITS,))
    args = parser.parse_args(argv[:split])
    command = argv[split + 1:]
    if not command:
        parser.error("name lychee's command after --")
    waits = tuple(args.wait) if args.wait else WAITS
    broken, unreachable = check(command, waits)
    report(broken, unreachable, waits)
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
