#!/usr/bin/env python3
"""The local checks for a change: the gate's lanes it reaches, each lane's
local selectors.

    ./scripts/dev-test.sh --base=REV [--run]
    ./scripts/dev-test.sh --base=REV --uncovered [--runs DIR ...]
    python3 scripts/local_selection.py --base=REV [--run]
    python3 scripts/local_selection.py --check

"Test what changed" reads the gate's lanes, `.github/gate-lanes.json`:
a lane is reached when a path its `inputs` name changed, the rule
`item.py batch route` names a failed lane's member by (the gate itself
runs every lane).  Each lane there also says what stands for it on a
developer's host, its `local` entry:

  - a list of rules, each `when` (globs) paired with what a path they
    match calls for: `test`, `dev-test.sh` selectors, all joined into one
    invocation; `script_tests`, modules for one `script_tests.py`
    invocation; `commands`, other commands.  A `*` in a `when` glob
    matches one path component and is `{1}`, `{2}`... in what it calls
    for, with `_` read as a space where the rule says `"spaces": true`;
    `**` matches any rest.  For each path the lane's first matching rule
    is taken, passing over a rule whose `--fixture` names a fixture the
    change deletes, so that the fixture suite checks its removal;
  - or `{"none": WHY}` for a lane with no local work, such as one that
    runs on a Mac, under Windows or on the rig.

The table's rules go by where a path is; the tests also read what a
change moves wherever it is.  So the lane whose rule runs the test
program for a changed Ada source also gets each suite whose tests read
it: one whose sources `with` its unit, or `with` a unit that does and
that at most NARROW suites `with` (a hub such as the driver carries it to
none); and one whose sources hold a string of at least LITERAL_AT_LEAST
characters the change takes out of the whole source, a renamed case or
a report's changed line, when at most NARROW suites hold it.  Each such
suite is named in a note with why.  So too the lane whose rule runs
script tests for a changed script, `scripts/NAME.py` or `check.py`, gets
each `scripts/tests` module that imports it or names its file.  Three
first pushes of batches failed
on a suite only that reading names: the stack report suite for the
backend's dispatch, the harness suite for a renamed case, the dap suite
for the library's roots.

`--uncovered` is the integrator's check on the merged tree before the
first push: each lane the change reaches, and whether passed runs of a
tree with the same inputs for that lane cover it.  Runs are known by the
tree they started on: dev-test.sh, script_tests.py and a whole check.py
record each run under the clone's git directory (RUNS), and run_logged.py
writes the tree into its result.json, read under the items' runs,
`box-runs/` and each `--runs DIR`.  A lane with selectors is covered when
runs ran each selector, module and command the change calls for there,
or the complete suite; one without is covered by a run COVERING
recognizes, such as the corpus for the Cortex-M lanes, or one
`run_logged.py --lane NAME` declared for it.  A run filtered narrower,
`firmware_limits.py` among them, covers a lane partly.  It exits 1 when
any lane is not wholly covered: those are the lanes the gate runs first.

The change is every path that differs between the merge base of REV and
HEAD and the working tree, untracked files included, renames as both
their paths.  The command prints each lane the change reaches, with the
path that reaches it, and the commands that stand for them, or says that
it reaches none with local work; with `--run` it then runs them, the
`dev-test.sh` invocation first, and exits with the first failure's
status.  `--check` holds the table to the rule above, as `check.py`
does.  None of this replaces the gate: the complete suite and the other
hosts' lanes are the candidate's gate's.
"""
import argparse
import fnmatch
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / ".github/gate-lanes.json"
TESTS = ROOT / "compiler/ada/tests/src/landin_tests.adb"
SCRIPT_TESTS = ROOT / "scripts/tests"
FIXTURES = ROOT / "compiler/tests/fixtures"
RULE_KEYS = {"when", "test", "script_tests", "commands", "spaces"}
#  The compiler's Ada sources and the test program's, which the reading
#  rule below reads.
ADA_SOURCES = ("compiler/ada/src/", "compiler/ada/tests/src/")
TEST_SOURCES = "compiler/ada/tests/src/"
#  A unit between a test and the changed unit counts when the test
#  program's suites that `with` it directly are at most this many: a
#  narrow unit, such as the debug adapter's sessions, carries the change
#  to its suite; a hub, such as the driver every suite reads, would name
#  them all.
NARROW = 3
#  A string the change removes from a source counts when it is at least
#  this long, gone from the whole source and held by at most NARROW
#  suites: a renamed case's name, a changed report line; shorter or common
#  ones are text any test holds.
LITERAL_AT_LEAST = 12


def expand(globs, sets):
    """GLOBS with each `@set` replaced by the table's set of that name, and
    a list's `!GLOB` left out of its own globs, as gate_history.expand does."""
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
    """Whether PATH is one of GLOB's, by the gate's own rule
    (gate_history.matches)."""
    glob, *excepted = glob.split("!")

    def one(pattern):
        return fnmatch.fnmatchcase(path, pattern) or (
            pattern.endswith("/**") and path.startswith(pattern[:-2]))

    return one(glob) and not any(one(pattern) for pattern in excepted)


def reaches(paths, globs):
    """The first path of PATHS a glob of GLOBS matches, by the gate's own
    rule (gate_history.reaches)."""
    for path in paths:
        for glob in globs:
            if matches(path, glob):
                return path
    return None


def pattern(glob):
    """GLOB as a regular expression: `**` any rest, `*` one captured
    component, `?` one character."""
    out, index = "", 0
    while index < len(glob):
        if glob.startswith("**", index):
            out += ".*"
            index += 2
        elif glob[index] == "*":
            out += "([^/]+)"
            index += 1
        elif glob[index] == "?":
            out += "[^/]"
            index += 1
        else:
            out += re.escape(glob[index])
            index += 1
    return re.compile(out + r"\Z")


def captured(path, globs):
    """The captures of the first glob of GLOBS that PATH matches, or None."""
    for glob in globs:
        found = pattern(glob.split("!")[0]).match(path)
        if found and matches(path, glob):
            return found.groups()
    return None


def fill(text, groups, spaces):
    for number, value in enumerate(groups, 1):
        text = text.replace("{%d}" % number,
                            value.replace("_", " ") if spaces else value)
    return text


def suites():
    """The test program's suite names, read from its source as
    `dev-test.sh --help` reads them."""
    text = TESTS.read_text(encoding="utf-8")
    block = text[text.index("Expected_Suites : constant"):]
    block = block[:block.index("];")]
    return {name.strip() for name in re.findall(r'"([^"]*)"', block)}


WITH = re.compile(r"^\s*(?:limited\s+|private\s+)*with\s+([\w.,\s]+);",
                  re.MULTILINE | re.IGNORECASE)
REGISTER = re.compile(r'Landin\.Testing\.Register\s*\(\s*\w+\s*,\s*"([^"]+)"')
LITERAL = re.compile(r'"((?:[^"\n]|"")*)"')
COMMENT = re.compile(r"--[^\n]*")


def unit_of(path):
    """The Ada unit PATH holds, in lower case: landin-backend-dispatch.adb
    is landin.backend.dispatch."""
    return Path(path).stem.replace("-", ".").lower()


class Readers:
    """What the test program's suites read of the compiler's units.

    Tests read a unit by `with`; a renamed case, a changed report line or
    a moved figure is read by the text a test holds.  Each suite a test
    source registers cases in reads what that source names; a test source
    that registers none, a helper, reads for the suites that `with` it."""

    def __init__(self, sources, known_suites=None):
        #  SOURCES: path -> text of every Ada source the rule reads.
        self.sources = sources
        self.withs, self.users, self.registers = {}, {}, {}
        for path, text in sources.items():
            unit = unit_of(path)
            withs = self.withs.setdefault(unit, set())
            for found in WITH.finditer(COMMENT.sub("", text)):
                withs.update(name.strip().lower() for name in found.group(1).split(","))
            if path.startswith(TEST_SOURCES):
                named = set(REGISTER.findall(text))
                if known_suites is not None:
                    named &= set(known_suites)
                if named:
                    self.registers.setdefault(unit, set()).update(named)
        for unit, withs in self.withs.items():
            for other in withs:
                self.users.setdefault(other, set()).add(unit)

    def suites_of(self, unit):
        """The suites a test unit's cases are in, or a helper's users'."""
        if unit in self.registers:
            return set(self.registers[unit])
        return {suite for user in self.users.get(unit, ())
                for suite in self.registers.get(user, ())}

    def direct(self, unit):
        """{suite: the test unit} for the suites whose sources `with` UNIT."""
        out = {}
        for user in sorted(self.users.get(unit, ())):
            if any(path.startswith(TEST_SOURCES) and unit_of(path) == user
                   for path in self.sources):
                for suite in sorted(self.suites_of(user)):
                    out.setdefault(suite, user)
        return out

    def read_by(self, path):
        """{suite: why} for the suites that read the unit PATH holds: by
        `with`, or by `with` of a narrow unit that `with`s it."""
        unit = unit_of(path)
        out = {suite: "%s withs %s" % (user, unit)
               for suite, user in self.direct(unit).items()}
        for between in sorted(self.users.get(unit, ())):
            reached = self.direct(between)
            if len(reached) > NARROW:
                continue
            for suite, user in reached.items():
                out.setdefault(suite, "%s withs %s, which withs %s"
                               % (user, between, unit))
        return out

    def holding(self, literal):
        """{suite: the test source} for the suites whose sources hold
        LITERAL."""
        out = {}
        for path, text in sorted(self.sources.items()):
            if path.startswith(TEST_SOURCES) and '"%s"' % literal in text:
                for suite in sorted(self.suites_of(unit_of(path))):
                    out.setdefault(suite, Path(path).name)
        return out


def script_readers(changed, root=ROOT):
    """{path: {module: why}}: for each changed script of CHANGED,
    `scripts/NAME.py` or `check.py`, the script test modules that import
    it or name its file, beside the one the table's rule names."""
    tests = {path.stem: path.read_text(encoding="utf-8", errors="replace")
             for path in sorted((Path(root) / "scripts/tests").glob("test_*.py"))}
    out = {}
    for path in changed:
        if not (re.fullmatch(r"scripts/[\w-]+\.py", path) or path == "check.py"):
            continue
        stem = Path(path).stem
        reading = re.compile(r"\bimport %s\b|\bfrom %s import\b|\b%s\.py\b"
                             % (re.escape(stem), re.escape(stem), re.escape(stem)))
        found = {module: "%s imports or names %s" % (module, path)
                 for module, text in tests.items()
                 if module != "test_" + stem and reading.search(text)}
        if found:
            out[path] = found
    return out


def ada_sources(root):
    return {str(path.relative_to(root)): path.read_text(encoding="utf-8",
                                                        errors="replace")
            for top in ADA_SOURCES for path in sorted((root / top).glob("**/*.ad[sb]"))}


def removed_literals(diff):
    """{path: [strings]} the unified DIFF's lines remove and its added lines
    do not hold again, each at least LITERAL_AT_LEAST long."""
    removed, added, path = {}, {}, None
    for line in diff.splitlines():
        if line.startswith("+++ ") or line.startswith("--- "):
            if line.startswith("+++ "):
                name = line[4:]
                path = name[2:] if name.startswith("b/") else None
            elif line[4:] != "/dev/null":
                path = line[6:] if line.startswith("--- a/") else path
            continue
        if path is None or line.startswith("@@"):
            continue
        if line.startswith("-"):
            target = removed
        elif line.startswith("+"):
            target = added
        else:
            continue
        if line[1:].lstrip().startswith("--"):
            continue
        for found in LITERAL.findall(line[1:]):
            if len(found) >= LITERAL_AT_LEAST:
                target.setdefault(path, set()).add(found)
    return {path: sorted(strings - added.get(path, set()))
            for path, strings in removed.items()
            if strings - added.get(path, set())}


def reads(changed, sources, removed, known_suites=None):
    """{path: {suite: why}}: for each changed Ada source of CHANGED, the
    suites that read it, by `with` or by holding a string REMOVED
    ({path: strings}) takes out of it."""
    readers = Readers(sources, known_suites)
    out = {}
    for path in changed:
        if not (path.startswith(ADA_SOURCES) and path.endswith((".ads", ".adb"))):
            continue
        found = readers.read_by(path)
        for literal in removed.get(path, ()):
            #  A string the changed source still holds elsewhere was not
            #  renamed or removed; one many suites hold is common text.
            if '"%s"' % literal in sources.get(path, ""):
                continue
            holders = readers.holding(literal)
            if len(holders) > NARROW:
                continue
            for suite, source in holders.items():
                found.setdefault(suite, "%s holds \"%s\", which the change"
                                 " removes from %s" % (source, literal, Path(path).name))
        own = readers.suites_of(unit_of(path)) if path.startswith(TEST_SOURCES) else set()
        found = {suite: why for suite, why in found.items() if suite not in own}
        if found:
            out[path] = found
    return out


class Selection:
    def __init__(self):
        self.lanes = []        # (lane, path, [what it calls for])
        self.unchecked = []    # (lane, path): reached, no rule matches
        self.none = []         # (lane, path, why)
        self.test = []
        self.script_tests = []
        self.commands = []
        self.notes = []
        self.parts = {}        # lane: {kind: [what it calls for]}

    def add(self, kind, value, lane=None):
        target = getattr(self, kind)
        if value not in target:
            target.append(value)
        if lane is not None:
            own = self.parts.setdefault(lane, {}).setdefault(kind, [])
            if value not in own:
                own.append(value)


def missing_fixtures(selectors):
    """The fixtures `--fixture=CLASS/NAME` SELECTORS name that the working
    tree no longer holds."""
    return [selector.partition("=")[2] for selector in selectors
            if selector.startswith("--fixture=")
            and not (FIXTURES / selector.partition("=")[2]).is_dir()]


def select(table, changed, known_suites=None, read=None, scripts_read=None):
    """What CHANGED calls for, lane by lane; READ ({path: {suite: why}},
    from `reads`) adds the suites that read a changed source to the lane
    whose rule runs the test program for it, and SCRIPTS_READ ({path:
    {module: why}}, from `script_readers`) the script test modules that
    read a changed script to the lane whose rule runs script tests for it."""
    read = read or {}
    scripts_read = scripts_read or {}
    sets = table.get("sets", {})
    chosen = Selection()
    for lane, row in table["lanes"].items():
        path = reaches(changed, expand(row.get("inputs", []), sets))
        if path is None:
            continue
        local = row.get("local")
        if isinstance(local, dict):
            chosen.none.append((lane, path, local.get("none", "")))
            continue
        called, unmatched, first = [], [], None
        for each in changed:
            if not reaches([each], expand(row.get("inputs", []), sets)):
                continue
            for rule in local or []:
                groups = captured(each, expand(rule["when"], sets))
                if groups is None:
                    continue
                spaces = rule.get("spaces", False)
                gone = missing_fixtures([fill(selector, groups, spaces)
                                         for selector in rule.get("test", [])])
                if gone:
                    #  A fixture the change deletes has no case to run; its
                    #  path falls to the lane's next rule, the fixture
                    #  suite, which checks the inventory without it.
                    chosen.add("notes", "%s: %s is deleted by the change, so"
                               " no --fixture names it" % (lane, ", ".join(gone)))
                    continue
                for selector in rule.get("test", []):
                    selector = fill(selector, groups, spaces)
                    suite = selector.partition("--suite=")[2]
                    if known_suites is not None and suite and suite not in known_suites:
                        chosen.add("notes", "%s: no suite %r for %s; the gate's"
                                   " %s lane runs what it would have" % (
                                       lane, suite, each, lane))
                        continue
                    chosen.add("test", selector, lane)
                    called.append(selector)
                for suite, why in sorted(read.get(each, {}).items()) if rule.get("test") else ():
                    if known_suites is not None and suite not in known_suites:
                        continue
                    selector = "--suite=" + suite
                    if selector not in called:
                        chosen.add("test", selector, lane)
                        called.append(selector)
                        chosen.add("notes", "%s: %s, since %s" % (lane, selector, why))
                for module in rule.get("script_tests", []):
                    module = fill(module, groups, spaces)
                    if not (SCRIPT_TESTS / (module + ".py")).is_file():
                        chosen.add("notes", "%s: no script test module %s for %s"
                                   % (lane, module, each))
                        continue
                    chosen.add("script_tests", module, lane)
                    called.append(module)
                for module, why in sorted(scripts_read.get(each, {}).items()) \
                        if rule.get("script_tests") else ():
                    if module not in called:
                        chosen.add("script_tests", module, lane)
                        called.append(module)
                        chosen.add("notes", "%s: %s, since %s" % (lane, module, why))
                for command in rule.get("commands", []):
                    command = [fill(part, groups, spaces) for part in command]
                    chosen.add("commands", command, lane)
                    called.append(shlex.join(command))
                first = first or (each if called else None)
                break
            else:
                unmatched.append(each)
        if called:
            chosen.lanes.append((lane, first, list(dict.fromkeys(called))))
        elif not row.get("always"):
            #  A lane every gate runs, whatever changed, is named only
            #  when a path calls for its local check.
            chosen.unchecked.append((lane, unmatched[0] if unmatched else path))
    return chosen


def invocations(chosen):
    """The commands, in the order they run: one dev-test.sh invocation,
    one script_tests.py invocation, then the rest.  A dev-test.sh run
    builds, so a build command beside it is dropped."""
    out = []
    if chosen.test:
        out.append(["./scripts/dev-test.sh", *chosen.test])
    if chosen.script_tests:
        out.append(["python3", "scripts/script_tests.py", *chosen.script_tests])
    for command in chosen.commands:
        if chosen.test and command == ["./scripts/dev-build.sh"]:
            continue
        out.append(command)
    return out


def changed_paths(base, cwd=ROOT):
    def git(*arguments):
        return subprocess.run(["git", *arguments], cwd=cwd, check=True, text=True,
                              stdout=subprocess.PIPE).stdout
    since = git("merge-base", base, "HEAD").strip()
    paths = git("diff", "--name-only", "--no-renames", since).splitlines()
    paths += git("ls-files", "--others", "--exclude-standard").splitlines()
    return since, sorted(set(paths))


def what_tests_read(since, paths, known, cwd=ROOT):
    """`reads` for the change since SINCE in CWD."""
    ada = [path for path in paths if path.startswith(ADA_SOURCES)]
    if not ada:
        return {}
    diff = subprocess.run(["git", "diff", "--no-renames", "-U0", since, "--", *ada],
                          cwd=cwd, check=True, text=True, stdout=subprocess.PIPE,
                          errors="replace").stdout
    return reads(paths, ada_sources(Path(cwd)), removed_literals(diff), known)


def commit_date(rev, cwd=ROOT):
    """Short commit date and relative age of REV, or '' when unavailable."""
    return git_text(cwd, "show", "-s", "--format=%cs, %cr", rev) or ""


def report(chosen, base, since, paths, cwd=ROOT):
    when = commit_date(since, cwd)
    base_info = "%s, %s" % (since[:12], when) if when else since[:12]
    lines = ["The change since %s (merge base %s, %d paths) reaches these lanes of"
             " .github/gate-lanes.json:" % (base, base_info, len(paths))]
    if not (chosen.lanes or chosen.unchecked or chosen.none):
        lines.append("  none")
    for lane, path, called in chosen.lanes:
        lines.append("  %s, by %s: %s" % (lane, path, ", ".join(called)))
    for lane, path in chosen.unchecked:
        lines.append("  %s, by %s: no local selector names that path; the gate runs"
                     " the lane" % (lane, path))
    if chosen.none:
        lines.append("  with no local work, the gate's alone:")
        reasons = {}
        for lane, path, why in chosen.none:
            reasons.setdefault(why, []).append(lane)
        for why, lanes in reasons.items():
            lines.append("    %s: %s" % (", ".join(lanes), why))
    for note in chosen.notes:
        lines.append("note: " + note)
    commands = invocations(chosen)
    if commands:
        lines.append("Local checks for it (FILTERED; the gate runs the rest):")
        lines.extend("  " + shlex.join(command) for command in commands)
    else:
        lines.append("It reaches no local selector: nothing to run here; the"
                     " gate's lanes above check it.")
    return "\n".join(lines)


def check_table(table, known_suites):
    """Problems with the table's `local` entries: every lane has one, a
    lane with local work names selectors, each rule is well formed and
    names suites the test program has."""
    problems = []
    sets = table.get("sets", {})
    for lane, row in table["lanes"].items():
        local = row.get("local")
        if local is None:
            problems.append("lane %s has no `local` entry: name its local selectors,"
                            " or {\"none\": WHY}" % lane)
        elif isinstance(local, dict):
            if set(local) != {"none"} or not str(local["none"]).strip():
                problems.append("lane %s: a `local` object is {\"none\": WHY}, the"
                                " reason it has no local work" % lane)
        elif not isinstance(local, list) or not local:
            problems.append("lane %s: `local` is a list of rules or {\"none\": WHY}"
                            % lane)
        else:
            for number, rule in enumerate(local, 1):
                where = "lane %s, local rule %d" % (lane, number)
                if not isinstance(rule, dict) or set(rule) - RULE_KEYS:
                    problems.append("%s: keys are %s" % (where, ", ".join(sorted(RULE_KEYS))))
                    continue
                if not rule.get("when"):
                    problems.append("%s: names no `when` paths" % where)
                    continue
                if not any(rule.get(kind) for kind in ("test", "script_tests", "commands")):
                    problems.append("%s: names no selector: `test`, `script_tests` or"
                                    " `commands`" % where)
                try:
                    globs = expand(rule["when"], sets)
                except KeyError as error:
                    problems.append("%s: no set %s" % (where, error))
                    continue
                for selector in rule.get("test", []):
                    if not selector.startswith(("--suite=", "--case=", "--fixture=")):
                        problems.append("%s: %r is not a --suite, --case or --fixture"
                                        " selector" % (where, selector))
                    suite = selector.partition("--suite=")[2]
                    if suite and "{" not in suite and suite not in known_suites:
                        problems.append("%s: the test program has no suite %r"
                                        % (where, suite))
                    case = selector.partition("--case=")[2].partition("/")[0]
                    if case and case not in known_suites:
                        problems.append("%s: the test program has no suite %r for"
                                        " %r" % (where, case, selector))
                for module in rule.get("script_tests", []):
                    if "{" not in module and not (SCRIPT_TESTS / (module + ".py")).is_file():
                        problems.append("%s: no scripts/tests/%s.py" % (where, module))
                inputs = expand(row.get("inputs", []), sets)
                for glob in globs:
                    probe = glob.split("!")[0].replace("**", "x").replace("*", "x").replace("?", "x")
                    if not reaches([probe], inputs):
                        problems.append("%s: %s is not among the lane's inputs, so"
                                        " no change it matches reaches the lane"
                                        % (where, glob))
    return problems


# ------------------------------------------------------------ coverage

#  Where dev-test.sh keeps a record of each run, under the clone's common
#  git directory, so every worktree of the clone sees every other's.
RUNS = "landin-runs"
#  Where `boxctl fetch` copies a container's run, in the checkout.
FETCHED = "box-runs"
#  Records older than this are dropped when a new one is written.
RUNS_KEPT_DAYS = 14
#  dev-test.sh options that run no test: such a run records nothing.
NOT_A_RUN = ("--help", "-h", "--cases", "--census", "--record=", "--record-code=")
#  The selectors and options that narrow a test program run.
SELECTORS = ("--suite=", "--case=", "--fixture=", "--fixture-code=")
NARROWING = ("--host", "--shard=", "--target=", "--runner=", "--toolchain=")


def git_text(cwd, *arguments, env=None):
    found = subprocess.run(["git", *arguments], cwd=cwd, text=True, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return found.stdout.strip() if found.returncode == 0 else None


def working_tree(cwd=ROOT):
    """The git tree of CWD's working tree as it stands, uncommitted and
    untracked files included, ignored ones not; None outside a checkout.
    It is written to the object store from a copy of the index, which
    is left as it was."""
    index = git_text(cwd, "rev-parse", "--path-format=absolute", "--git-path", "index")
    if not index:
        return None
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory(prefix="landin-tree-") as scratch:
        copy = Path(scratch) / "index"
        if Path(index).exists():
            shutil.copy2(index, copy)
        env = dict(os.environ, GIT_INDEX_FILE=str(copy))
        #  What `boxctl fetch` copies under box-runs/ is a run's record,
        #  never part of the tree it tested.  Adding `.` then removing
        #  FETCHED from the copy index works whether FETCHED is ignored,
        #  untracked, tracked or absent.
        if subprocess.run(["git", "add", "-A", "--", "."], cwd=cwd,
                          env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            return None
        subprocess.run(["git", "rm", "-rf", "--cached", "--ignore-unmatch", "--", FETCHED],
                       cwd=cwd, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return git_text(cwd, "write-tree", env=env)


def runs_directory(cwd=ROOT):
    common = git_text(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / RUNS if common else None


def is_a_run(arguments):
    """Whether dev-test.sh ARGUMENTS run tests: not a help, a listing, a
    census or a recording, though `--record-and-run` runs every case."""
    return not any(argument.startswith(NOT_A_RUN) and argument != "--record-and-run"
                   for argument in arguments)


def record_run(tree, status, command, cwd=ROOT, now=None):
    """Keep a record of a run of COMMAND, dev-test.sh's, script_tests.py's
    or check.py's: the tree it tested, its words and its exit status; the
    coverage check reads it."""
    import time
    directory = runs_directory(cwd)
    if not tree or directory is None:
        return None
    directory.mkdir(parents=True, exist_ok=True)
    now = time.time() if now is None else now
    for old in directory.glob("*.json"):
        try:
            if now - old.stat().st_mtime > RUNS_KEPT_DAYS * 86400:
                old.unlink()
        except OSError:
            pass
    record = {"schema": 1, "tree": tree, "cwd": str(cwd), "exit_status": int(status),
              "machine": platform.machine(), "system": platform.system(),
              "command": list(command),
              "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))}
    path = directory / ("%s-%d-%s.json" % (time.strftime("%Y%m%dT%H%M%S", time.gmtime(now)),
                                            os.getpid(), tree[:12]))
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


def recorded(command, run, cwd=ROOT):
    """RUN's exit status, its run of COMMAND recorded with the tree it
    started on; a record that cannot be written changes nothing."""
    try:
        tree = working_tree(cwd)
    except Exception:  # noqa: BLE001 - the run matters, not its record
        tree = None
    status = run()
    try:
        if tree and isinstance(status, int):
            record_run(tree, status, command, cwd)
    except Exception:  # noqa: BLE001
        pass
    return status


def run_records(cwd=ROOT, more=()):
    """Every record of a run that says the tree it tested: dev-test.sh's,
    and the `result.json` of `run_logged.py` runs under the items' runs,
    `box-runs/` and the directories MORE names."""
    files = []
    directory = runs_directory(cwd)
    if directory is not None:
        files += sorted(directory.glob("*.json"))
        files += sorted((directory.parent / "landin-items").glob("*/runs/**/result.json"))
    files += sorted((Path(cwd) / FETCHED).glob("**/result.json"))
    for one in more:
        one = Path(one)
        files += [one] if one.is_file() else sorted(one.glob("**/result.json"))
    records = []
    for path in dict.fromkeys(files):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("tree") and isinstance(
                record.get("command"), list):
            record["where"] = str(path)
            records.append(record)
    return records


def tokens(command):
    """COMMAND's words, a shell script among them split into its own."""
    out = []
    for word in command:
        if " " in word and not word.startswith("--"):
            try:
                out += shlex.split(word)
                continue
            except ValueError:
                pass
        out.append(word)
    return out


def ends(word, *names):
    return any(word == name or word.endswith("/" + name) for name in names)


def test_run(words):
    """(selectors, complete) of a test program run, or None."""
    if not any(ends(word, "dev-test.sh", "test.sh") and "highlight" not in word
               for word in words):
        return None
    selectors = [word for word in words if word.startswith(SELECTORS)]
    narrowed = any(word.startswith(NARROWING) for word in words)
    return selectors, not selectors and not narrowed


def script_run(words):
    """The script test modules a script_tests.py run ran, [] for all, or None."""
    for at, word in enumerate(words):
        if ends(word, "script_tests.py"):
            return [Path(one).stem for one in words[at + 1:] if not one.startswith("-")]
    return None


def plain(command):
    return [word[2:] if word.startswith("./") else word for word in command
            if word not in ("python3", sys.executable)]


def corpus_run(words, part):
    """How a run covers the Cortex-M PART lane (`programs`, `corpus` or
    `rv32`): complete, filtered, or None."""
    if any(ends(word, "environments/cortex-m/run.py") for word in words):
        chosen = [word.partition("=")[2] for word in words if word.startswith("--part=")]
        if "--lane" in words or any(word.startswith("--lane=") for word in words):
            return "filtered"
        return "complete" if not chosen or part in chosen else None
    if part != "programs" and any(ends(word, "backend_corpus.py") for word in words):
        lane = [words[at + 1] for at, word in enumerate(words[:-1]) if word == "--lane"]
        lane += [word.partition("=")[2] for word in words if word.startswith("--lane=")]
        if (part == "corpus") == bool(lane):
            return None
        if part == "rv32" and not set(lane) & {"esp32c3", "sifive-e"}:
            return None
        narrowed = any(word in ("--case", "--profile", "--program") or word.startswith(
            ("--case=", "--profile=", "--program=")) for word in words)
        return "filtered" if narrowed or part == "rv32" else "complete"
    return None


def xtensa_run(words, chip):
    if not any(ends(word, "environments/xtensa/corpus.py") for word in words):
        return None
    chips = [words[at + 1] for at, word in enumerate(words[:-1]) if word == "--chip"]
    chips += [word.partition("=")[2] for word in words if word.startswith("--chip=")]
    if chip not in chips:
        return None
    whole = "--all" in words and not any(word.startswith("--shard") for word in words)
    return "complete" if whole else "filtered"


def firmware_limits_run(words):
    return "filtered" if any(ends(word, "firmware_limits.py") for word in words) else None


#  How a run stands for a lane with no local selectors: each lane's
#  judge says "complete", "filtered" or None for a run's words.  A run
#  that judges image limits from built images (firmware_limits.py) stands
#  for part of each firmware corpus lane: it runs no program.
COVERING = {
    "cortex-m-programs": lambda words: corpus_run(words, "programs")
    or firmware_limits_run(words),
    "cortex-m-corpus": lambda words: corpus_run(words, "corpus") or firmware_limits_run(words),
    "cortex-m-rv32": lambda words: corpus_run(words, "rv32") or firmware_limits_run(words),
    "xtensa-esp32": lambda words: xtensa_run(words, "esp32") or firmware_limits_run(words),
    "xtensa-esp32s3": lambda words: xtensa_run(words, "esp32s3") or firmware_limits_run(words),
    "scaling": lambda words: "complete" if any(ends(word, "scaling.sh") for word in words) else None,
    "build-modes": lambda words: "complete" if any(
        ends(word, "emit_manifest.py") for word in words) and "modes" in words else None,
    "measure-size": lambda words: "complete" if any(
        ends(word, "measure.py") for word in words) and "size" in words else None,
    "rv64-qemu": lambda words: (lambda run: None if run is None else (
        "complete" if not run[0] else "filtered"))(test_run(words)) if any(
        word == "--target=linux-rv64" for word in words) else None,
}


def run_covers(record, lane, parts):
    """How RECORD's run covers LANE, given the PARTS the change calls for
    there ({kind: [...]}): ("complete" | "filtered", the parts it ran)."""
    if lane in (record.get("lanes") or []):
        return "complete", None
    # All lanes inferred from commands run on x86-64, as did runs
    # recorded before we kept the machine. A wrapper only forwards work.
    if str(record.get("machine", "x86_64")).lower() not in ("x86_64", "amd64", "x86-64"):
        return None, None
    words = tokens(record["command"])
    if any(ends(word, "build_host.py") for word in words):
        return None, None
    judge = COVERING.get(lane)
    if judge is not None:
        said = judge(words)
        return (said, None) if said else (None, None)
    if not parts:
        #  A lane with no local work, or none a path called for: only a
        #  run declared for it stands for it.
        return None, None
    ran = set()
    test = test_run(words)
    if test is not None:
        selectors, complete = test
        narrowed = any(word.startswith(NARROWING) for word in words)
        for selector in parts.get("test", []):
            suite = selector.partition("--case=")[2].partition("/")[0]
            if complete or selector in selectors or (
                    suite and "--suite=" + suite in selectors and not narrowed):
                ran.add(("test", selector))
        if not narrowed:
            ran.add(("commands", ("scripts/dev-build.sh",)))
    modules = script_run(words)
    if modules is not None:
        for module in parts.get("script_tests", []):
            if not modules or module in modules:
                ran.add(("script_tests", module))
    said = plain(words)
    for command in parts.get("commands", []):
        wanted = plain(command)
        if any(said[at:at + len(wanted)] == wanted for at in range(len(said))):
            ran.add(("commands", tuple(wanted)))
    return ("filtered" if ran else None), ran


def wanted_of(parts):
    return {("test", one) for one in parts.get("test", [])} | {
        ("script_tests", one) for one in parts.get("script_tests", [])} | {
        ("commands", tuple(plain(one))) for one in parts.get("commands", [])}


def coverage(table, chosen, records, tree, cwd=ROOT):
    """[(lane, state, [record paths], [runs that would stand for it but
    failed or tested other inputs])] for every lane CHOSEN reaches:
    state "covered", "partly" or "uncovered", by the passed RECORDS whose
    tree has the same lane inputs as TREE."""
    sets = table.get("sets", {})
    differs = {}

    def same_inputs(record, lane):
        other = record["tree"]
        if other not in differs:
            found = git_text(cwd, "diff", "--name-only", "--no-renames", other, tree)
            differs[other] = None if found is None else found.splitlines()
        changed = differs[other]
        return changed is not None and reaches(
            changed, expand(table["lanes"][lane].get("inputs", []), sets)) is None

    lanes = ([lane for lane, _, _ in chosen.lanes] + [lane for lane, _ in chosen.unchecked]
             + [lane for lane, _, _ in chosen.none])
    out = []
    for lane in dict.fromkeys(lanes):
        parts = chosen.parts.get(lane, {})
        wanted = wanted_of(parts)
        ran, by, complete, missed = set(), [], False, []
        for record in records:
            said, parts_ran = run_covers(record, lane, parts)
            if not said:
                continue
            #  A run that would stand for the lane, but failed or tested
            #  other inputs, is named, so the report says why it does not.
            if record.get("exit_status") != 0:
                missed.append("%s exited %s" % (record["where"], record.get("exit_status")))
                continue
            if not same_inputs(record, lane):
                missed.append("%s tested tree %s, whose inputs for this lane differ"
                              % (record["where"], record["tree"][:12]))
                continue
            by.append(record["where"])
            if said == "complete" and parts_ran is None:
                complete = True
            ran |= parts_ran or set()
        if complete or (wanted and wanted <= ran):
            state = "covered"
        elif by:
            state = "partly"
        else:
            state = "uncovered"
        out.append((lane, state, by, missed))
    return out


def coverage_report(covered, base, since, paths, tree):
    lines = ["The change since %s (merge base %s, %d paths) reaches these lanes; passed"
             " local or container runs of a tree with the same inputs (working tree %s):"
             % (base, since[:12], len(paths), tree[:12])]
    for lane, state, by, missed in covered:
        if state == "uncovered":
            lines.append("  %s: no local or container run covers it" % lane)
        else:
            lines.append("  %s: %s by %s" % (lane, "covered" if state == "covered"
                                              else "partly covered (FILTERED)",
                                              ", ".join(by[:3]) + (" and %d more" % (
                                                  len(by) - 3) if len(by) > 3 else "")))
        if state != "covered":
            for one in missed[:2]:
                lines.append("    not counted: " + one)
    left = [lane for lane, state, _, _ in covered if state != "covered"]
    if left:
        lines.append("%d of %d lanes are not covered here; the gate is their first run: %s"
                     % (len(left), len(covered), ", ".join(left)))
        lines.append(HOW_RUNS_COUNT)
    else:
        lines.append("every lane the change reaches is covered by a run of these inputs")
    return "\n".join(lines)


#  What --uncovered says after a lane it could not count, since a run
#  nobody declared looked the same as one never made.
HOW_RUNS_COUNT = (
    "How a run counts: it passed, and it started on a tree whose files this lane reads are"
    " this working tree's.  ./scripts/dev-test.sh, scripts/script_tests.py and a whole"
    " check.py record themselves here.  A run under scripts/run_logged.py counts from its"
    " result.json: under this clone's items' runs, or the second host's container's once"
    " `boxctl fetch RUN` copied it under box-runs/ (boxctl runs the committed HEAD, so commit"
    " first); `--runs DIR` names any other directory."
    " An x86-64 run (assumed for older records) stands for a lane by its command"
    " (the corpus, scaling.sh, emit_manifest.py modes, measure.py size, a --target=linux-rv64"
    " test run, the lane's own selectors).  On any machine, declare a lane such as a"
    " Mac's, the Windows guest's or a FreeBSD guest's with"
    " `python3 scripts/run_logged.py --output DIR --lane LANE ... -- COMMAND`.")


LIBRARY_ROOTS = ("core/", "numeric/", "strings/", "hosted/", "platform/")


IMPORT_RE = re.compile(r"(?m)^\s*import\s+([a-z0-9_/-]+)\b")


def library_module_of(rel_path):
    """Module import name for a library .ldn path under LIBRARY_ROOTS."""
    stem = rel_path[:-4]
    parts = stem.split("/")
    return "/".join(parts[:2]) if len(parts) >= 2 else stem


def library_runtime_fixtures(paths, root=ROOT):
    """Runtime fixture selectors (`--fixture=runtime/NAME`) whose main.ldn
    imports a library module touched by PATHS, directly or transitively
    through another library module."""
    root = Path(root)
    modules = set()
    for path in paths:
        if path.startswith(LIBRARY_ROOTS) and path.endswith(".ldn"):
            modules.add(library_module_of(path))
            modules.add(path[:-4])
    if not modules:
        return []
    #  Build reverse import edges across library modules so a change to a
    #  low-level module reaches fixtures importing a higher-level module.
    reverse = {}
    for prefix in LIBRARY_ROOTS:
        base_dir = root / prefix.rstrip("/")
        if not base_dir.is_dir():
            continue
        for ldn in base_dir.rglob("*.ldn"):
            rel = ldn.relative_to(root).as_posix()
            mod = library_module_of(rel)
            try:
                text = ldn.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for imported in IMPORT_RE.findall(text):
                if imported != mod:
                    reverse.setdefault(imported, set()).add(mod)
    stack = list(modules)
    while stack:
        current = stack.pop()
        for dependent in reverse.get(current, ()):
            if dependent not in modules:
                modules.add(dependent)
                stack.append(dependent)
    runtime_dir = root / "compiler/tests/fixtures/runtime"
    if not runtime_dir.is_dir():
        return []
    found = []
    for main_ldn in sorted(runtime_dir.glob("*/main.ldn")):
        try:
            text = main_ldn.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(imp in modules for imp in IMPORT_RE.findall(text)):
            found.append("--fixture=runtime/" + main_ldn.parent.name)
    return found


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    #  dev-test.sh's own record of a run: --tree before it, --record after.
    if argv[:1] == ["--tree"]:
        tree = working_tree(Path.cwd())
        if tree:
            print(tree)
        return 0 if tree else 1
    if argv[:1] and argv[0].startswith("--record-run="):
        tree = argv[0].partition("=")[2]
        status = argv[1].partition("=")[2] if argv[1:2] and argv[1].startswith("--status=") else "1"
        rest = argv[2:]
        rest = rest[1:] if rest[:1] == ["--"] else rest
        if is_a_run(rest):
            record_run(tree, int(status), ["./scripts/dev-test.sh", *rest], Path.cwd())
        return 0
    parser = argparse.ArgumentParser(
        prog="dev-test.sh --base", description=__doc__.split("\n\n")[0],
        epilog=__doc__.split("\n\n", 1)[1], allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--base", metavar="REV",
                       help="the commit the change is measured from, such as origin/main")
    which.add_argument("--check", action="store_true",
                       help="hold the lane table's local entries to their rule")
    parser.add_argument("--run", action="store_true",
                        help="run the commands it prints")
    parser.add_argument("--uncovered", action="store_true",
                        help="say which lanes the change reaches no passed local or"
                             " container run of these inputs has covered; exit 1 when any")
    parser.add_argument("--runs", metavar="DIR", action="append", default=[],
                        help="with --uncovered, a directory of run_logged.py results to"
                             " read beside the clone's own records and box-runs/")
    parser.add_argument("--fixture", metavar="FIXTURE", action="append", default=[],
                        help="extra --fixture selector to combine with --base")
    parser.add_argument("--suite", metavar="SUITE", action="append", default=[],
                        help="extra --suite selector to combine with --base")
    parser.add_argument("--case", metavar="CASE", action="append", default=[],
                        help="extra --case selector to combine with --base")
    args = parser.parse_args(argv)
    if args.run and args.uncovered:
        parser.error("--run and --uncovered are separate steps")
    table = json.loads(TABLE.read_text(encoding="utf-8"))
    known = suites()
    if args.check:
        problems = check_table(table, known)
        for problem in problems:
            print("gate-lanes.json: " + problem, file=sys.stderr)
        return 1 if problems else 0
    try:
        since, paths = changed_paths(args.base)
    except subprocess.CalledProcessError as error:
        print("dev-test.sh --base: git could not read the change since %s (%s)"
              % (args.base, error), file=sys.stderr)
        return 2
    chosen = select(table, paths, known, what_tests_read(since, paths, known),
                    script_readers(paths))
    for selector in (["--suite=" + s for s in args.suite]
                     + ["--case=" + c for c in args.case]
                     + ["--fixture=" + f for f in args.fixture]):
        if selector not in chosen.test:
            chosen.test.append(selector)
    for extra in library_runtime_fixtures(paths):
        if extra not in chosen.test:
            chosen.test.append(extra)
    if args.uncovered:
        tree = working_tree(ROOT)
        if tree is None:
            print("dev-test.sh --base --uncovered: git could not write the working tree's"
                  " tree", file=sys.stderr)
            return 2
        covered = coverage(table, chosen, run_records(ROOT, args.runs), tree)
        print(coverage_report(covered, args.base, since, paths, tree), flush=True)
        return 1 if any(state != "covered" for _, state, _, _ in covered) else 0
    print(report(chosen, args.base, since, paths), flush=True)
    if not args.run:
        return 0
    for command in invocations(chosen):
        print("running: " + shlex.join(command), flush=True)
        status = subprocess.run(command, cwd=ROOT).returncode
        if status:
            print("failed (exit %d): %s" % (status, shlex.join(command)), flush=True)
            return status
    return 0


if __name__ == "__main__":
    sys.exit(main())
