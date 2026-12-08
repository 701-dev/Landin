#!/usr/bin/env python3
"""Judge the firmware corpus's recorded image limits from built images.

    python3 scripts/firmware_limits.py --base=REV [--all | --case NAME ...]
        [--refine PATH] [--tools DIR] [--output DIR] [--jobs N] [--keep] [--no-run]

The firmware lanes of the gate (`cortex-m-corpus`, `cortex-m-rv32`, the
Xtensa lanes) fail a program that no longer fits where its row in
compiler/tests/cortex-m/corpus.json says nothing about it, and the
Cortex-M corpus also fails a recorded limit that every profile now
fits, a stale one.  A change that makes code smaller or larger moves
both on profiles and lanes other than the one its author ran, and a
local corpus run narrowed to one profile or lane judges none of them
("FILTERED ... judges no stale limit").  This builds each fixture's image
at every profile on every place a limit can be recorded for, without
running the programs, and judges each recorded limit against them:

  - the Cortex-M reference (armv6-m on the constrained reference's map,
    with each M-profile level the fixture's `levels:` names), against the
    row's `profile_limit`;
  - each corpus lane, `mps2-an505`, `mps2-an500`, `esp32c3`, `sifive-e`,
    against the row's `lanes` entry of `"mode": "limit"`;
  - Xtensa's esp32 and esp32s3 at the gate's `sim` memory profile,
    against the row's `targets.xtensa` limit.

It says, as findings, each image that does not fit where its row records
no limit (the lane would fail it), and each recorded limit every image
fits on that place, which the Cortex-M corpus fails as stale.  A limit a
program meets only at run time, its stack overrunning, leaves every image
fitting: such a candidate is run on that place alone, by the corpus's
own harness, before it is called stale, unless `--no-run` (then it is a
finding to run).  Xtensa's corpus does not judge a stale limit, so one is
a note there.  Nothing here replaces a corpus lane: it executes no
program but those candidates, and the gate's lanes are still the
judgement.

Which fixtures: those the change since REV touches (their sources, their
Cortex-M counterpart, their corpus row), and when it changes what every
image is built from, the compiler, the library, the firmware harness or
the inventory, every fixture whose row records a limit anywhere, which
is where a limit can go stale or be outgrown on another place.  `--all`
takes every executing row, for a change that may push an unlimited
program past a map; `--case` names fixtures instead.

It exits 0 with nothing to judge or no finding, 1 with findings printed,
2 when it could not judge (no refine, no tools, or with no finding an
image whose build failed for another reason than capacity, such as a
compile past its time limit on a loaded host).  Each image whose build
failed, with its logs, is kept under `--output`, a new directory under
the system's temporary one by default, beside `verdicts.json`, every
image's verdict; `--keep` keeps every image, over ten gigabytes for a
compiler change, and `--case NAME --keep` one fixture's.  `--refine` defaults to $LANDIN_REFINE, else the debug build
`./scripts/dev-build.sh` makes; `--tools` to $LANDIN_CORTEX_TOOLS, else
environments/cortex-m/setup.py's default.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = "compiler/tests/cortex-m/corpus.json"
FIXTURES = "compiler/tests/fixtures/"
COUNTERPARTS = "compiler/tests/cortex-m/cases/"
#  A change under these moves every image, so every limit is judged.
EVERY_IMAGE = ("compiler/ada/src/", "core/", "hosted/", "platform/", "numeric/",
               "strings/", "environments/cortex-m/", "environments/xtensa/",
               "compiler/tests/cortex-m/")
XTENSA_CHIPS = ("esp32", "esp32s3")
#  The Xtensa corpus's memory profile in the gate.
XTENSA_MEMORY = "sim"
REFERENCE = "armv6-m"
TOOLS_VARIABLE = "LANDIN_CORTEX_TOOLS"
#  A compile's time is the corpus's to judge, on its own runner; here only
#  the image's size is, so a compile slowed by the images built beside it
#  may take this long.
COMPILE_LIMIT = 300
#  An image that timed out is built again, this many at a time.
RETRY_JOBS = 4


def git(*arguments, cwd=ROOT):
    return subprocess.run(["git", *arguments], cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE).stdout


def changed_since(base, cwd=ROOT):
    """(merge base, the paths the change since BASE touches), the working
    tree and untracked files included."""
    since = git("merge-base", base, "HEAD", cwd=cwd).strip()
    paths = git("diff", "--name-only", "--no-renames", since, cwd=cwd).splitlines()
    paths += git("ls-files", "--others", "--exclude-standard", cwd=cwd).splitlines()
    return since, sorted(set(paths))


def limited(row):
    """Whether ROW records an image limit on any place."""
    return (row.get("profile_limit") == "selected-image"
            or any(own.get("mode") == "limit" for own in row.get("lanes", {}).values())
            or row.get("targets", {}).get("xtensa", {}).get("profile_limit")
            == "selected-image")


def fixtures_of(rows, old_rows, paths, every=False):
    """The fixtures the change in PATHS calls to be judged, and why."""
    if every:
        return {name: "--all" for name, row in rows.items() if row["mode"] == "execute"
                or any(own.get("mode") == "execute" for own in row.get("lanes", {}).values())}
    out = {}
    for path in paths:
        for prefix in (FIXTURES + "runtime/", FIXTURES + "abi/"):
            if path.startswith(prefix):
                name = prefix[len(FIXTURES):] + path[len(prefix):].split("/")[0]
                if name in rows:
                    out.setdefault(name, "its sources changed")
        if path.startswith(COUNTERPARTS):
            name = "runtime/" + path[len(COUNTERPARTS):].split("/")[0]
            if name in rows:
                out.setdefault(name, "its Cortex-M counterpart changed")
    for name, row in rows.items():
        if old_rows.get(name) != row and name in rows:
            out.setdefault(name, "its corpus row changed")
    reason = next((path for path in paths if path.startswith(EVERY_IMAGE)), None)
    if reason:
        for name, row in rows.items():
            if limited(row):
                out.setdefault(name, "it records a limit, and %s changed" % reason)
    return out


class Judge:
    """Builds images with the lanes' own code and judges them."""

    def __init__(self, refine, tools, output, library=None, keep=False):
        sys.path.insert(0, str(ROOT / "environments/cortex-m"))
        import backend  # noqa: E402 - the Cortex-M and RV32 lanes' own build
        import backend_corpus  # noqa: E402
        import run as cortex_run  # noqa: E402
        self.backend, self.corpus, self.cortex_run = backend, backend_corpus, cortex_run
        backend.use_library(library)
        self.refine, self.tools, self.output, self.keep = refine, tools, output, keep
        self.rows = backend_corpus.inventory()
        self.maps = {}
        deriving = cortex_run.Run(output / "profiles-run", tools)
        for level in sorted({REFERENCE, *backend_corpus.LANES.values(),
                             *(name for name in backend.LEVELS if not backend.lane_of(name))}):
            self.maps[level] = backend.derived(deriving, refine, backend.LEVELS[level]["profile"],
                                               output / "profiles")
        self.xtensa = None
        if (ROOT / "environments/xtensa/corpus.py").exists():
            sys.path.insert(0, str(ROOT))
            from environments.xtensa import corpus as xtensa_corpus  # noqa: E402
            from environments.xtensa import backend as xtensa_backend  # noqa: E402
            xtensa_backend.use_library(library)
            self.xtensa = (xtensa_corpus, xtensa_backend)
            bin_directory = tools / "xtensa-esp-elf/bin"
            if bin_directory.is_dir():
                os.environ["PATH"] = "%s:%s" % (bin_directory, os.environ.get("PATH", ""))

    def places(self, name):
        """(place, level or chip, profiles) where NAME's image is judged."""
        corpus, backend = self.corpus, self.backend
        row = self.rows[name]
        meta = backend.metadata(ROOT / FIXTURES / name / "fixture.meta")
        profiles = corpus.PROFILES + (corpus.SPECIALIZATION_PROFILES
                                      if meta.get("profiles") == "specialization" else [])
        out = []
        if row["mode"] == "execute":
            for level in [REFERENCE] + corpus.levels_of(meta):
                out.append(("reference", level, profiles))
        for lane, level in sorted(corpus.LANES.items()):
            own = row.get("lanes", {}).get(lane, {})
            if corpus.executes_on(row, lane) or (
                    row["mode"] == "execute" and own.get("mode") not in ("refuse", "restriction")):
                out.append((lane, level, profiles))
        if self.xtensa is not None:
            xtensa_corpus, xtensa_backend = self.xtensa
            if xtensa_backend.disposition(row)["mode"] == "execute":
                for chip in XTENSA_CHIPS:
                    out.append(("xtensa-" + chip, chip, profiles))
        return out

    def one(self, item):
        """The verdict of one image: (name, place, level, optimize,
        specialize, "fits" | "over" | "error", what).  A judged image's
        directory is removed unless kept, a failed build's kept: a compiler
        change's images take over ten gigabytes."""
        name, place, level, optimize, specialize = item
        out = self.output / ("%s--%s--%s--%s-%s" % (name.replace("/", "--"), place, level,
                                                    optimize, specialize))
        shutil.rmtree(out, ignore_errors=True)
        try:
            if place.startswith("xtensa-"):
                said = item + self.xtensa_image(out, name, level, optimize, specialize)
            else:
                said = item + self.cortex_image(out, name, level, optimize, specialize)
        except Exception as error:  # noqa: BLE001 - reported as an error verdict
            return item + ("error", "%s (in %s)" % (str(error).splitlines()[0][:300], out))
        if not self.keep:
            shutil.rmtree(out, ignore_errors=True)
        return said

    def cortex_image(self, out, name, level, optimize, specialize):
        """Compile, assemble and link as the lanes' build does, without
        the disassemblies and the run, and say whether the map holds it."""
        backend, corpus = self.backend, self.corpus
        out.mkdir(parents=True)
        run = self.cortex_run.Run(out, self.tools)
        source = ROOT / FIXTURES / name
        meta = backend.metadata(source / "fixture.meta")
        inputs = meta.module_arguments(source)
        replacements = json.loads((backend.COUNTERPARTS / "counterparts.json").read_text())
        if source.name in replacements["replacements"]:
            inputs = ["--root=" + str(ROOT), str(backend.COUNTERPARTS / "cases" / source.name)]
        profile = self.maps[level]
        selected = [] if level == REFERENCE else ["--level=" + backend.refine_level(level)]
        assembly = out / "program.s"
        try:
            run.command("compile", [*backend.compile_command(self.refine),
                                    *backend.lane_inputs(level, inputs),
                                    "--target=" + backend.target(level), *selected, "--emit=asm",
                                    "--optimize=" + optimize, "--specialize=" + specialize,
                                    "-o", assembly, "--build-report=" + str(out / "build.json")],
                        timeout=max(COMPILE_LIMIT, backend.COMPILE_LIMIT))
        except self.cortex_run.CommandFailed as error:
            raise backend.said_why(error) from None
        report = json.loads((out / "build.json").read_text())["build"]
        deepest = max((r["stack_bytes"] for r in report["routines"]), default=0)
        if deepest > profile["stack_reserved"]:
            return "over", "a routine's stack of %d bytes past the %d-byte reservation" % (
                deepest, profile["stack_reserved"])
        try:
            backend.preflight(assembly)
        except backend.ImageLimit as error:
            return "over", str(error)
        objects = [backend.harness_start(run, profile, level)]
        obj = out / "input-1.o"
        run.command("assemble-1", [backend.tool(run, level, "gcc"), *backend.level_flags(level),
                                   "-c", assembly, "-o", obj])
        objects.append(obj)
        if meta["class"] == "abi":
            objects += backend.c_objects(run, meta, source, level)
        elf = out / "program.elf"
        try:
            backend.link(run, objects, profile["script"], level, elf)
        except self.cortex_run.CommandFailed as error:
            overflows = corpus.overflowed(run, error, profile)
            if overflows is None:
                raise
            return "over", ", ".join("%s over by %s" % (part, "?" if value is None else value)
                                     for part, value in sorted(overflows.items()))
        sizes = backend.image_sizes(run, elf, profile, level=level)["regions"]
        return "fits", ", ".join("%s %d/%d" % (part, value["used"], value["limit"])
                                 for part, value in sorted(sizes.items()))

    def xtensa_image(self, out, name, chip, optimize, specialize):
        xtensa_corpus, xtensa_backend = self.xtensa
        row = xtensa_backend.disposition(self.rows[name])
        _, inputs = xtensa_corpus.inputs_of(name, row)
        run = xtensa_backend.Run(out)
        try:
            xtensa_backend.build(run, self.refine, inputs, chip, optimize, specialize,
                                 XTENSA_MEMORY)
        except Exception as error:  # noqa: BLE001 - a capacity limit or not
            #  The lane's own reading of a capacity failure, as if the row
            #  recorded a limit: None when it is not one.
            said = xtensa_corpus.selected_image_limit(
                run, dict(row, profile_limit="selected-image", reason="judged"), error, chip,
                XTENSA_MEMORY)
            if said is None:
                raise
            return "over", said.get("boundary", "the selected map")
        return "fits", "linked at %s memory" % XTENSA_MEMORY

    def confirm(self, name, place):
        """Whether NAME still meets its limit on PLACE at run time, by the
        corpus's own run of it there, every level of the place at every
        profile: True, False, or None (could not tell)."""
        if place.startswith("xtensa-"):
            return None
        out = self.output / ("confirm--%s--%s" % (name.replace("/", "--"), place))
        out.mkdir(parents=True)
        lane = None if place == "reference" else place
        try:
            self.corpus.execute(out, self.tools, self.refine, selected=[name], lane=lane)
        except Exception as error:  # noqa: BLE001
            #  A stale verdict is the corpus's own refusal; any other
            #  failure leaves the question open.
            text = str(error)
            if "image limits no profile met" in text:
                return False
            return None
        summary = json.loads((out / "result.json").read_text())
        results = [r for r in summary["results"] if r["fixture"] == name]
        return any(r.get("verdict") not in (None, "executed") for r in results)


def flash_used(result):
    """The FLASH bytes a fitting verdict's sizes name, 0 when it names none."""
    found = re.search(r"FLASH (\d+)/", result[4])
    return int(found.group(1)) if found else 0


def judge(rows, verdicts):
    """(findings, notes, stale candidates, images not judged) from
    VERDICTS against ROWS' recorded limits."""
    findings, notes, candidates, unjudged = [], [], [], []
    by_place = {}
    for name, place, level, optimize, specialize, state, what in verdicts:
        by_place.setdefault((name, place), []).append((level, optimize, specialize, state, what))
    for (name, place), results in sorted(by_place.items()):
        row = rows[name]
        if place == "reference":
            recorded = row.get("profile_limit") == "selected-image"
            where = "its reference row's profile_limit"
            #  The reference's stale judgement is the default run's, which
            #  every level of the fixture is part of.
        elif place.startswith("xtensa-"):
            own = row.get("targets", {}).get("xtensa", {})
            recorded = own.get("profile_limit", row.get("profile_limit")) == "selected-image"
            where = "its targets.xtensa profile_limit"
        else:
            #  A lane holds an image past its map to the lane's own limit
            #  or the row's reference one, but judges only its own stale.
            recorded = row.get("lanes", {}).get(place, {}).get("mode") == "limit"
            if not recorded and row.get("profile_limit") == "selected-image":
                recorded = "reference"
            where = 'its "lanes" limit on %s' % place
        errors = [r for r in results if r[3] == "error"]
        for level, optimize, specialize, _, what in errors:
            unjudged.append("%s %s/%s on %s (%s): could not judge: %s"
                            % (name, optimize, specialize, place, level, what))
        over = [r for r in results if r[3] == "over"]
        if over and not recorded:
            for level, optimize, specialize, _, what in over:
                findings.append("%s %s/%s on %s (%s): does not fit (%s), and %s records no"
                                " limit there: make it fit or record one (%s)"
                                % (name, optimize, specialize, place, level, what,
                                   INVENTORY, "environments/cortex-m/README.md"
                                   "#the-corpus-inventory"))
        if recorded is True and not over and not errors:
            largest = max(results, key=flash_used)
            said = ("%s on %s: every image fits (%s %s/%s: %s), so %s is stale"
                    % (name, place, largest[0], largest[1], largest[2], largest[4], where))
            if place.startswith("xtensa-"):
                #  Only a limit of Xtensa's own; the reference's holds there
                #  as it does on a lane, and its corpus judges none stale.
                if row.get("targets", {}).get("xtensa", {}).get("profile_limit"):
                    notes.append(said + "; Xtensa's corpus does not judge it")
            else:
                candidates.append((name, place, sorted({r[0] for r in results}), said))
    return findings, notes, candidates, unjudged


def default_refine():
    built = subprocess.run(["./scripts/dev-build.sh"], cwd=ROOT, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    #  It names each program it built; refine is bin/refine beside them.
    found = [Path(prefix) / "bin/refine" for prefix in re.findall(
        r"^built: (\S+?)/(?:bin|libexec)/", built.stdout, re.MULTILINE)]
    found = [path for path in found if path.is_file()]
    if built.returncode or not found:
        raise SystemExit("firmware_limits.py: ./scripts/dev-build.sh failed (exit %d), so"
                         " there is no refine to build images with; pass --refine:\n%s"
                         % (built.returncode, "\n".join(built.stdout.splitlines()[-15:])))
    return Path(found[-1])


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--base", metavar="REV", help="judge the change since REV")
    which.add_argument("--case", action="append", metavar="NAME",
                       help="judge this fixture, such as runtime/word-count; repeat for more")
    parser.add_argument("--all", action="store_true",
                        help="with --base, every executing row, not only the change's")
    sys.path.insert(0, str(ROOT / "scripts"))
    import lane_refine  # noqa: E402 - the --refine every lane takes
    lane_refine.argument(parser, required=False, environment=True,
                         help="the refine to build with: $LANDIN_REFINE, else the"
                              " debug build ./scripts/dev-build.sh makes")
    lane_refine.library_argument(parser)
    parser.add_argument("--tools", type=Path, help="the locked embedded tools' root")
    parser.add_argument("--output", type=Path, help="a new directory for the images")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2),
                        help="images built at once (default: half the host's processors;"
                             " a compile past its 60 s limit on a loaded host is not judged)")
    parser.add_argument("--keep", action="store_true",
                        help="keep every image's directory, not only those whose build"
                             " failed")
    parser.add_argument("--no-run", action="store_true",
                        help="call a limit every image fits stale without running it")
    args = parser.parse_args(argv)
    rows = json.loads((ROOT / INVENTORY).read_text())["fixtures"]
    if args.base:
        since, paths = changed_since(args.base)
        try:
            old = json.loads(git("show", "%s:%s" % (since, INVENTORY)))["fixtures"]
        except (subprocess.CalledProcessError, ValueError):
            old = {}
        chosen = fixtures_of(rows, old, paths, every=args.all)
        scope = "the change since %s (merge base %s)" % (args.base, since[:12])
    else:
        unknown = sorted(set(args.case) - set(rows))
        if unknown:
            parser.error("no corpus row for %s" % ", ".join(unknown))
        chosen = {name: "named" for name in args.case}
        scope = "the fixtures named"
    if not chosen:
        print("firmware limits: %s reaches no fixture's image and no recorded limit;"
              " nothing to judge" % scope)
        return 0
    sys.path.insert(0, str(ROOT / "environments/cortex-m"))
    import setup  # noqa: E402 - the lanes' tools
    try:
        tools = setup.installed_tools(args.tools or os.environ.get(TOOLS_VARIABLE)
                                      or setup.DEFAULT)
        refine = (args.refine or default_refine()).resolve()
    except SystemExit as refused:
        #  No tools or no refine: nothing was judged, which is no finding.
        print("firmware limits: could not judge: %s\n(%s names the tools' root, as"
              " --tools does)" % (refused, TOOLS_VARIABLE), file=sys.stderr)
        return 2
    output = args.output or Path(tempfile.mkdtemp(prefix="landin-firmware-limits-"))
    output.mkdir(parents=True, exist_ok=True)
    judge_ = Judge(refine, tools, output.resolve(), args.library, args.keep)
    work = [(name, place, level, optimize, specialize)
            for name in sorted(chosen) for place, level, profiles in judge_.places(name)
            for optimize, specialize in profiles]
    print("firmware limits: %s: %d fixtures, %d images, at every profile on the Cortex-M"
          " reference and levels, %s and Xtensa %s (%s memory); images and logs in %s"
          % (scope, len(chosen), len(work), ", ".join(sorted(judge_.corpus.LANES)),
             " and ".join(XTENSA_CHIPS), XTENSA_MEMORY, output), flush=True)
    for name in sorted(chosen):
        print("  %s: %s" % (name, chosen[name]))
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        verdicts = list(pool.map(judge_.one, work))
    #  A build that timed out among many is built again among few.
    again = [index for index, one in enumerate(verdicts)
             if one[5] == "error" and "timed out" in one[6]]
    if again:
        print("firmware limits: %d image(s) timed out; building them again, %d at a time"
              % (len(again), RETRY_JOBS), flush=True)
        with ThreadPoolExecutor(max_workers=RETRY_JOBS) as pool:
            for index, one in zip(again, pool.map(judge_.one, [work[i] for i in again])):
                verdicts[index] = one
    (output / "verdicts.json").write_text(json.dumps(
        [dict(zip(("fixture", "place", "level", "optimize", "specialize", "verdict", "what"),
                  one)) for one in verdicts], indent=2) + "\n")
    findings, notes, candidates, unjudged = judge(judge_.rows, verdicts)
    for name, place, _, said in candidates:
        if args.no_run:
            findings.append(said + " unless it overruns its stack at run time; run it there:"
                            " environments/cortex-m/backend_corpus.py --case %s%s"
                            % (name, "" if place == "reference" else " --lane " + place))
            continue
        held = [judge_.confirm(name, place)]
        if all(one is True for one in held):
            notes.append("%s on %s: every image fits; the limit holds at run time (its"
                         " stack), as the corpus's run there shows" % (name, place))
        elif any(one is None for one in held):
            findings.append(said + "; its run there could not tell whether its stack"
                            " still holds the limit: run backend_corpus.py --case %s%s"
                            % (name, "" if place == "reference" else " --lane " + place))
        else:
            findings.append(said + ": remove that limit and its reason from its row in "
                            + INVENTORY)
    for note in notes:
        print("note: " + note)
    if unjudged:
        print("firmware limits: %d image(s) not judged, a build failing for another reason"
              " than capacity, a timeout on a loaded host among them (--jobs fewer):"
              % len(unjudged))
        for one in unjudged:
            print("  " + one)
    if findings:
        print("firmware limits: %d finding(s); the gate's firmware lanes fail each:"
              % len(findings))
        for finding in findings:
            print("  " + finding)
        return 1
    if unjudged:
        return 2
    print("firmware limits: every recorded limit holds and every image fits where no"
          " limit is recorded, on %d images" % len(work))
    return 0


if __name__ == "__main__":
    sys.exit(main())
