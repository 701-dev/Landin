#!/usr/bin/env python3
"""Every published commit is the maintainer's, with no assistant beside it.

    python3 scripts/commit_identity.py            # the whole history of HEAD
    python3 scripts/commit_identity.py REV..REV   # a range

The history was rewritten three times, the third in November 2026, to
remove an address that was not the maintainer's default and
`Co-Authored-By` lines an assistant wrote.  A hook catches both only on
the host that has it, and GitHub's rules on commit metadata need a plan
this organisation does not have, so the gate's `documents` job runs this
over the whole history it checks out, and every tag it finds.

`scripts/commit_identities.txt` names the addresses: `maintainer ADDRESS`
is the only committer and tagger, and the only author besides the
`outside ADDRESS` lines, the contributors whose commits the maintainer
applied, who may also be named in a `Co-Authored-By`.  Any other author,
committer, tagger or co-author is refused with its commit.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDENTITIES = Path(__file__).with_name("commit_identities.txt")
CO_AUTHOR = re.compile(r"^\s*co-authored-by:(.*)$", re.I | re.M)
ADDRESS = re.compile(r"<([^>]*)>")


def identities(path=IDENTITIES):
    """The maintainer's addresses and the outside contributors'."""
    found = {"maintainer": set(), "outside": set()}
    for number, line in enumerate(path.read_text().splitlines(), 1):
        line = line.split("#", 1)[0].split()
        if not line:
            continue
        if len(line) != 2 or line[0] not in found:
            raise SystemExit("%s:%d: expected `maintainer ADDRESS` or "
                             "`outside ADDRESS`" % (path, number))
        found[line[0]].add(line[1].lower())
    return found["maintainer"], found["outside"]


def git(repository, *arguments):
    return subprocess.run(("git",) + arguments, cwd=repository, check=True,
                          capture_output=True, text=True).stdout


def findings(repository, revisions, maintainer, outside):
    """One line for each commit or tag that is not the maintainer's."""
    result = []
    log = git(repository, "log", "--format=%H%x00%ae%x00%ce%x00%B%x01",
              *revisions)
    for record in log.split("\x01"):
        record = record.strip("\n")
        if not record:
            continue
        commit, author, committer, message = record.split("\x00", 3)
        short = commit[:12]
        if committer.lower() not in maintainer:
            result.append("%s: committer <%s>" % (short, committer))
        if author.lower() not in maintainer | outside:
            result.append("%s: author <%s>" % (short, author))
        for line in CO_AUTHOR.findall(message):
            address = ADDRESS.search(line)
            if not address or address.group(1).lower() not in outside:
                result.append("%s: Co-Authored-By:%s" % (short, line.rstrip()))
    tags = git(repository, "for-each-ref", "refs/tags",
               "--format=%(objecttype)%00%(refname:short)%00%(taggeremail)")
    for line in tags.splitlines():
        kind, name, tagger = line.split("\x00")
        if kind == "tag" and tagger.strip("<>").lower() not in maintainer:
            result.append("tag %s: tagger %s" % (name, tagger))
    return result


def main(arguments):
    if len(arguments) > 1 or arguments and arguments[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    maintainer, outside = identities()
    found = findings(ROOT, arguments or ["HEAD"], maintainer, outside)
    for line in found:
        print(line)
    if found:
        print("commit_identity: %d not the maintainer's; rewrite them before "
              "they are published, or name an outside contributor in %s"
              % (len(found), IDENTITIES.relative_to(ROOT)), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
