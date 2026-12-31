#!/usr/bin/env python3
"""Judge the firmware corpus's recorded image limits from built images.

    python3 scripts/firmware_limits.py --base=REV [--all | --case NAME ...]
        [--refine PATH] [--tools DIR] [--output DIR] [--jobs N] [--keep] [--no-run]
        [--fresh]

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

The `cortex-m-programs` job links programs a change moves on the
constrained reference's map too, where nothing records a limit: its
`freestanding` lane each library module's smallest consumer (a
`runtime/library-shared-*` fixture) and the `core/mem` fixtures, its
`devices`, `driver` and `counterpart` lanes their consumers, and its board
step, as the `board-bundles` lane does, every board port for that
board's map.  A change to the compiler, the library, the firmware harness
or those programs' sources builds each of them at every profile the lane
uses (PROGRAM_LANES, `programs.json`), and the board ports when what
they are built from changed; an image that does not build there is a
finding.  The job's other lanes link fixed probes, C or assembly no
member moves.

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
Cortex-M counterpart, their corpus row), every executing fixture whose
import closure reaches a changed library `.ldn` source (limit or no
limit), and when it changes the compiler or the firmware harness, every
fixture whose row records a limit anywhere, which is where a limit can go
stale or be outgrown on another place.  `--all` takes every executing row,
for a change that may push an unlimited program past a map; `--case`
names fixtures instead (and with `--base`, narrows the run to those
fixtures).

It exits 0 with nothing to judge or no finding, 1 with findings printed,
2 when it could not judge (no refine, no tools, or with no finding an
image whose build failed for another reason than capacity, such as a
compile past its time limit on a loaded host).  Each image whose build
failed, with its logs, is kept under `--output`, a new directory under
the system's temporary one by default, beside `verdicts.json`, every
image's verdict; `--keep` keeps every image, over ten gigabytes for a
compiler change, and `--case NAME --keep` one fixture's.  `--refine`
defaults to $LANDIN_REFINE, else the debug build `./scripts/dev-build.sh`
makes; `--tools` to $LANDIN_CORTEX_TOOLS, else
environments/cortex-m/setup.py's default.

A host without the locked tools takes a run made elsewhere on the same
tree: with `--base`, before it builds anything, it looks for a finished
`run_logged.py` run of this script whose result names this working tree,
under the items' runs and `box-runs/`, and whose change covers this one
(`--all`, or a merge base that is this one's or an ancestor of it), and
answers with that run's findings and exit status.  Send the working tree with

    python3 scripts/build_host.py full -- python3 scripts/firmware_limits.py --base=origin/main

The build host returns the log and result automatically. Use `--fresh`
on firmware_limits.py to judge here instead.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = "compiler/tests/cortex-m/corpus.json"
FIXTURES = "compiler/tests/fixtures/"
COUNTERPARTS = "compiler/tests/cortex-m/cases/"
sys.path.insert(0, str(ROOT / "scripts"))
import library_roots  # noqa: E402
LIBRARY_ROOTS = library_roots.ROOTS
LIBRARY_PREFIXES = tuple(name + "/" for name in LIBRARY_ROOTS)
IMPORT_LINE = re.compile(
    r"^\s*import\s+((?:%s)/[A-Za-z0-9_/]+)\b" % "|".join(LIBRARY_ROOTS),
    re.MULTILINE)
#  A change under these moves every image, so every limit is judged.
EVERY_IMAGE = ("compiler/ada/src/", "environments/cortex-m/", "environments/xtensa/",
               "compiler/tests/cortex-m/counterparts.json")
FALLBACK_TOOLS = Path.home() / ".cache/landin/cortex-m"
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


def library_module_of(path):
    """The library module PATH belongs to when PATH is a library `.ldn` source,
    or None."""
    if path.startswith(LIBRARY_PREFIXES) and path.endswith(".ldn"):
        parent = Path(path).parent.as_posix()
        if "/" in parent:
            return parent
    return None


def direct_library_imports(directory, recursive=True):
    """The library modules `.ldn` files under DIRECTORY import directly."""
    directory = Path(directory)
    if not directory.is_dir():
        return set()
    sources = directory.rglob("*.ldn") if recursive else directory.glob("*.ldn")
    found = set()
    for source in sources:
        if source.is_file():
            found.update(IMPORT_LINE.findall(source.read_text(encoding="utf-8", errors="replace")))
    return found


def library_graph(root=ROOT):
    """{module: {imported library modules}} for every library module under ROOT."""
    root = Path(root)
    graph = {}
    for top in LIBRARY_ROOTS:
        base = root / top
        if not base.is_dir():
            continue
        for source in base.rglob("*.ldn"):
            if not source.is_file():
                continue
            module = source.parent.relative_to(root).as_posix()
            graph.setdefault(module, set()).update(
                IMPORT_LINE.findall(source.read_text(encoding="utf-8", errors="replace")))
    return graph


def fixture_library_closure(name, row, graph, root=ROOT):
    """All library modules reachable from fixture NAME's sources (and its
    Cortex-M counterpart, if any) through library imports."""
    root = Path(root)
    queue = list(direct_library_imports(root / FIXTURES / name, recursive=True))
    counterpart = row.get("counterpart")
    if counterpart:
        queue.extend(direct_library_imports(root / COUNTERPARTS / counterpart, recursive=True))
    elif "/" in name:
        short = name.split("/", 1)[1]
        if (root / COUNTERPARTS / short).is_dir():
            queue.extend(direct_library_imports(root / COUNTERPARTS / short, recursive=True))
    seen = set()
    while queue:
        module = queue.pop()
        if module in seen:
            continue
        seen.add(module)
        for dep in graph.get(module, ()):
            if dep not in seen:
                queue.append(dep)
    return seen


def executing(row):
    """Whether ROW executes on the reference or on any lane."""
    return (row.get("mode") == "execute"
            or any(own.get("mode") == "execute" for own in row.get("lanes", {}).values()))


def unregistered_fixtures(rows, paths, root=ROOT):
    """Fixture directories under runtime/ or abi/ touched by PATHS that have a
    fixture.meta on disk but no row in ROWS yet."""
    root = Path(root)
    found = set()
    for path in paths:
        for prefix in (FIXTURES + "runtime/", FIXTURES + "abi/"):
            if path.startswith(prefix):
                name = prefix[len(FIXTURES):] + path[len(prefix):].split("/")[0]
                if name not in rows and (root / FIXTURES / name / "fixture.meta").is_file():
                    found.add(name)
    return sorted(found)


def fixtures_of(rows, old_rows, paths, every=False, root=ROOT):
    """The fixtures the change in PATHS calls to be judged, and why."""
    if every:
        return {name: "--all" for name, row in rows.items() if executing(row)}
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
    changed_modules = {}
    for path in paths:
        module = library_module_of(path)
        if module is not None:
            changed_modules.setdefault(module, path)
    if changed_modules:
        graph = library_graph(root)
        for name, row in rows.items():
            if not executing(row):
                continue
            reached = sorted(fixture_library_closure(name, row, graph, root)
                             & changed_modules.keys())
            if reached:
                out.setdefault(name, "its import closure reaches %s (%s changed)"
                               % (reached[0], changed_modules[reached[0]]))
    return out


def build_images(build, work, jobs):
    """Keep the large Xtensa assemblies alone in the run's memory scope.

    Several profiles of this fixture together exhausted a 24 GiB scope.
    Drain the pool first, including on retries, preserving verdict order.
    """
    serial = [i for i, (name, place, *_) in enumerate(work)
              if name == "runtime/r450-review-backend-large-routine"
              and place.startswith("xtensa-")]
    heavy = set(serial)
    ordinary = [i for i in range(len(work)) if i not in heavy]
    results = [None] * len(work)
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for i, result in zip(ordinary, pool.map(build, (work[i] for i in ordinary))):
            results[i] = result
    for i in serial:
        results[i] = build(work[i])
    return results


def failure(error):
    """Explain a lane's negative subprocess exit without assuming OOM."""
    text = str(error).splitlines()[0][:300]
    killed = re.search(r"(?:exited|exit) -(\d+)", text)
    if killed:
        number = int(killed[1])
        try:
            label = signal.Signals(number).name
        except ValueError:
            label = str(number)
        text += " (killed by signal %s)" % label
        import host_slots
        figures = host_slots.scope_figures(host_slots.own_cgroup())
        if isinstance(figures.get("memory_max"), int):
            text += ", memory cap %d bytes" % figures["memory_max"]
            if figures.get("oom_kills"):
                text += " (OOM kills recorded in this scope)"
    return text


class Judge:
    """Builds images with the lanes' own code and judges them."""

    def __init__(self, refine, tools, output, library=None, keep=False):
        sys.path.insert(0, str(ROOT / "environments/cortex-m"))
        import backend  # noqa: E402 - the Cortex-M and RV32 lanes' own build
        import backend_corpus  # noqa: E402
        import run as cortex_run  # noqa: E402
        self.backend, self.corpus, self.cortex_run = backend, backend_corpus, cortex_run
        self.library = library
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
            return item + ("error", "%s (in %s)" % (failure(error), out))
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
        meta, inputs = xtensa_corpus.inputs_of(name, row)
        run = xtensa_backend.Run(out)
        inputs, objects = xtensa_corpus.execution_inputs(run, name, meta, inputs, chip)
        try:
            xtensa_backend.build(run, self.refine, inputs, chip, optimize, specialize,
                                 XTENSA_MEMORY, objects=objects)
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
            self.corpus.execute(out, self.tools, self.refine, selected=[name], lane=lane,
                                library=self.library)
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


#  The lanes of the `cortex-m-programs` job that link a program a change
#  to the library, the compiler or their own sources moves, on the
#  constrained reference's 32 KiB map, where no limit is recorded: each
#  one fails a program its map no longer holds.  The rest of that job
#  links fixed probes, C or hand-written assembly a member does not move
#  (cpu, peripheral, abi, memory, packed, packed-native, firmware,
#  descriptions, and evidence, which relinks the driver's images).
PROGRAM_LANES = ("freestanding", "devices", "driver", "counterpart")
#  What moves those lanes' programs beside EVERY_IMAGE: their own sources
#  and the fixtures the freestanding lane builds.
PROGRAM_SOURCES = ("devices/", "compiler/tests/fixtures/runtime/library-shared-",
                   "compiler/tests/fixtures/runtime/core-mem-")
#  The board ports' build, the `board-bundles` lane's and a step of the
#  programs job, linked for each board's own map.
BOARD_SOURCES = ("environments/boards/", "compiler/tests/board/")
LINK_OVERFLOW = re.compile(r"region `?(\w+)'? overflowed by (\d+) bytes"
                           r"|(\w+) over by (\d+)")


def programs_due(paths):
    """The first of PATHS that moves the programs lanes' images, or None."""
    return next((path for path in paths
                 if path.startswith(EVERY_IMAGE + PROGRAM_SOURCES)
                 or library_module_of(path) is not None), None)


def boards_due(paths):
    return next((path for path in paths
                 if path.startswith(EVERY_IMAGE + BOARD_SOURCES + ("devices/",))
                 or library_module_of(path) is not None), None)


def overflow_said(out):
    """The overflow lines a failed build's logs say, or ""."""
    said = []
    for log in sorted(Path(out).glob("*.log")):
        for line in log.read_text(errors="replace").splitlines():
            if LINK_OVERFLOW.search(line) and line.strip() not in said:
                said.append(line.strip())
    return "; ".join(said[:3])


class ProgramLanes:
    """Builds the programs lanes' images with each lane's own build, and
    neither runs nor compares them."""

    def __init__(self, refine, tools, output, keep=False):
        sys.path.insert(0, str(ROOT / "environments/cortex-m"))
        import counterpart  # noqa: E402 - each lane's own build
        import devices  # noqa: E402
        import driver  # noqa: E402
        import freestanding  # noqa: E402
        import packed_native  # noqa: E402
        import run as cortex_run  # noqa: E402
        self.lanes = {"freestanding": freestanding, "devices": devices, "driver": driver,
                      "counterpart": counterpart}
        self.profiles = packed_native.PROFILES
        self.cortex_run = cortex_run
        self.refine, self.tools, self.output, self.keep = refine, tools, output, keep

    def work(self):
        """(lane, program, optimize, specialize) for every image the lanes link."""
        freestanding, devices = self.lanes["freestanding"], self.lanes["devices"]
        names = {"freestanding": sorted(freestanding.programs()),
                 "devices": ["images", "peripheral"],
                 "driver": ["app", "protocol", "layout"],
                 "counterpart": ["counterpart"]}
        del devices
        return [(lane, name, optimize, specialize) for lane in PROGRAM_LANES
                for optimize, specialize in self.profiles for name in names[lane]]

    def one(self, item):
        lane, name, optimize, specialize = item
        out = self.output / "programs" / ("%s--%s--%s-%s" % (lane, name, optimize, specialize))
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        module = self.lanes[lane]
        run = self.cortex_run.Run(out, self.tools)
        try:
            if lane == "freestanding":
                module.build(run, self.refine, module.programs()[name], optimize, specialize)
            elif lane == "devices":
                program = (module.DEVICES / "consumers" / name / "main.ldn").read_text()
                module.build(run, self.refine, program, optimize, specialize)
            elif lane == "driver":
                module.build(run, self.refine, name, optimize, specialize)
            else:
                module.build(run, self.refine, optimize, specialize)
        except Exception as error:  # noqa: BLE001 - the lane fails it, whatever it is
            overflow = overflow_said(out)
            return item + ("over" if overflow else "error",
                           "%s (in %s)" % (overflow or failure(error), out))
        if not self.keep:
            shutil.rmtree(out, ignore_errors=True)
        return item + ("fits", "")

    def boards(self):
        """The board ports' build, as the programs job runs it: a finding
        per failed board, or none."""
        out = self.output / "boards"
        env = dict(os.environ)
        env["PATH"] = ":".join([str(self.tools / "gcc-arm-eabi/bin"),
                                str(self.tools / "gcc-riscv64-elf/bin"),
                                str(self.tools / "xtensa-esp-elf/bin"), env.get("PATH", "")])
        said = subprocess.run([sys.executable, str(ROOT / "environments/boards/build.py"),
                               "--refine", str(self.refine), "--mode=both",
                               "--records=report", "--output", str(out)],
                              cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT)
        (self.output / "boards.log").write_text(said.stdout)
        if said.returncode == 0:
            return []
        lines = [line.strip() for line in said.stdout.splitlines()
                 if LINK_OVERFLOW.search(line) or "FAILED" in line or "failed" in line]
        return ["the board ports' build (cortex-m-programs and board-bundles) failed (exit %d):"
                " %s; log %s" % (said.returncode, "; ".join(lines[:4]) or "see the log",
                                 self.output / "boards.log")]


def judge_programs(verdicts):
    """Findings from the programs lanes' VERDICTS: any image that did not
    build, since those lanes record no limit."""
    return ["%s %s/%s on cortex-m-programs' %s lane: %s, which the lane fails (%s)"
            % (name, optimize, specialize, lane,
               "does not fit the reference's map" if state == "over" else "does not build",
               what)
            for lane, name, optimize, specialize, state, what in verdicts if state != "fits"]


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
        limit = row.get("optimized_flash_limit")
        #  A lane entry may hold the ceiling at speed alone (D7945).
        held = ("speed",) if row.get("lanes", {}).get(place, {}).get(
            "optimized_flash") == "speed" else ("size", "speed")
        if limit and not place.startswith("xtensa-"):
            for result in results:
                level, opt, spec, state, what = result
                if opt in held and (state == "over" or flash_used(result) > limit):
                    findings.append("%s %s/%s on %s (%s): optimized image must fit in"
                                    " %d bytes of flash (%s)"
                                    % (name, opt, spec, place, level, limit, what))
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
            if place == "reference":
                #  If another lane or Xtensa relied on the reference's
                #  profile_limit and still overflows, dropping the reference
                #  limit without moving it there would uncover that lane.
                dependent = []
                for (other_name, other_place), other_results in sorted(by_place.items()):
                    if other_name != name or other_place == "reference":
                        continue
                    if not any(r[3] == "over" for r in other_results):
                        continue
                    if other_place.startswith("xtensa-"):
                        has_own = bool(row.get("targets", {}).get("xtensa", {}).get("profile_limit"))
                    else:
                        has_own = row.get("lanes", {}).get(other_place, {}).get("mode") == "limit"
                    if not has_own:
                        dependent.append(other_place)
                if dependent:
                    said += ("; %s still need a limit (move the limit there before removing"
                             " the reference profile_limit)" % ", ".join(dependent))
            if place.startswith("xtensa-"):
                #  Only a limit of Xtensa's own; the reference's holds there
                #  as it does on a lane, and its corpus judges none stale.
                if row.get("targets", {}).get("xtensa", {}).get("profile_limit"):
                    notes.append(said + "; Xtensa's corpus does not judge it")
            else:
                candidates.append((name, place, sorted({r[0] for r in results}), said))
    return findings, notes, candidates, unjudged


def earlier_run(since, every, cwd=ROOT, more=()):
    """The exit status of a finished run of this script on the same tree,
    after printing what it said, or None.  A run counts when its
    `run_logged.py` result names this working tree, it judged something
    (exit 0 or 1), and its change covered this one: `--all`, or a merge
    base that is this one's or an ancestor of it.  build_host.py saves
    the log beside the result under the item's runs or `box-runs/`."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import local_selection  # noqa: E402 - the runs and their trees
    tree = local_selection.working_tree(cwd)
    if tree is None:
        return None
    for record in reversed(local_selection.run_records(cwd, more)):
        command = record.get("command") or []
        if (record["tree"] != tree or record.get("exit_status") not in (0, 1)
                or not any(str(word).endswith("firmware_limits.py") for word in command)):
            continue
        log = Path(record["where"]).parent / "command.log"
        try:
            text = log.read_text(errors="replace")
        except OSError:
            continue
        found = re.search(r"\(merge base ([0-9a-f]{12})\)", text)
        covers = "--all" in command or (found and subprocess.run(
            ["git", "merge-base", "--is-ancestor", found.group(1), since], cwd=cwd,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0)
        if every and "--all" not in command or not covers:
            continue
        print("firmware limits: taken from the run in %s on this same tree (%s), which"
              " judged %s; `--fresh` judges again here" % (
                  Path(record["where"]).parent, tree[:12],
                  "every executing row" if "--all" in command
                  else "the change since merge base %s" % found.group(1)))
        for line in text.splitlines():
            if line.startswith(("firmware limits:", "  ", "note:")):
                print(line)
        return record["exit_status"]
    return None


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


def default_tools_root(default, fallback=FALLBACK_TOOLS):
    """DEFAULT when it holds an installation, else FALLBACK when it does,
    else DEFAULT."""
    if (Path(default) / "installation.json").is_file():
        return Path(default)
    if (Path(fallback) / "installation.json").is_file():
        return Path(fallback)
    return Path(default)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    parser.add_argument("--base", metavar="REV", help="judge the change since REV")
    parser.add_argument("--case", action="append", metavar="NAME",
                        help="judge this fixture, such as runtime/word-count; repeat for more"
                             " (with --base, narrows the run to these fixtures)")
    parser.add_argument("--all", action="store_true",
                        help="with --base, every executing row, not only the change's")
    sys.path.insert(0, str(ROOT / "scripts"))
    import lane_refine  # noqa: E402 - the --refine every lane takes
    lane_refine.argument(parser, required=False, environment=True,
                         help="the refine to build with: $LANDIN_REFINE, else the"
                              " debug build ./scripts/dev-build.sh makes")
    lane_refine.library_argument(
        parser, help="library for corpus images and stack confirmation runs. For a --base"
                     " run that builds board ports or programs, use refine in its build"
                     " directory because those builds need its own library.")
    parser.add_argument("--tools", type=Path, help="the locked embedded tools' root")
    parser.add_argument("--output", type=Path, help="a new directory for the images")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2),
                        help="images built at once (default: half the host's processors;"
                             " large Xtensa stress images always build alone)")
    parser.add_argument("--keep", action="store_true",
                        help="keep every image's directory, not only those whose build"
                             " failed")
    parser.add_argument("--fresh", action="store_true",
                        help="judge here even when a run on the same tree, such as the"
                             " build host's under box-runs/, already did")
    parser.add_argument("--no-run", action="store_true",
                        help="call a limit every image fits stale without running it")
    args = parser.parse_args(argv)
    if not args.base and not args.case:
        parser.error("one of --base or --case is required")
    if args.all and args.case:
        parser.error("--all cannot be combined with --case")
    rows = json.loads((ROOT / INVENTORY).read_text())["fixtures"]
    since, paths = None, []
    if args.base:
        since, paths = changed_since(args.base)
        try:
            old = json.loads(git("show", "%s:%s" % (since, INVENTORY)))["fixtures"]
        except (subprocess.CalledProcessError, ValueError):
            old = {}
        base_chosen = fixtures_of(rows, old, paths, every=args.all)
    else:
        base_chosen = {}
    if args.case:
        unknown = sorted(set(args.case) - set(rows))
        if unknown:
            unreg = [name for name in unknown if (ROOT / FIXTURES / name).is_dir()]
            hint = (" (register new fixtures with python3 scripts/add_fixture.py)"
                    if unreg else "")
            parser.error("no corpus row for %s%s" % (", ".join(unknown), hint))
        chosen = {name: base_chosen.get(name, "named") for name in args.case}
        scope = ("the fixtures named (against %s, merge base %s)" % (args.base, since[:12])
                 if args.base else "the fixtures named")
    else:
        missing_rows = unregistered_fixtures(rows, paths)
        if missing_rows:
            print("firmware limits: %d new fixture(s) have no corpus row in %s yet:"
                  " %s; register them with python3 scripts/add_fixture.py"
                  % (len(missing_rows), INVENTORY, ", ".join(missing_rows)),
                  file=sys.stderr)
            return 1
        chosen = base_chosen
        scope = "the change since %s (merge base %s)" % (args.base, since[:12])
    moved = programs_due(paths) if (args.base and not args.case) else None
    boarded = boards_due(paths) if (args.base and not args.case) else None
    if not (chosen or moved or boarded):
        print("firmware limits: %s reaches no fixture's image, no recorded limit and no"
              " program of the firmware lanes; nothing to judge" % scope)
        return 0
    if args.base and not args.case and not args.fresh:
        taken = earlier_run(since, args.all)
        if taken is not None:
            return taken
    sys.path.insert(0, str(ROOT / "environments/cortex-m"))
    import setup  # noqa: E402 - the lanes' tools
    default_tools = default_tools_root(setup.DEFAULT)
    try:
        tools = setup.installed_tools(args.tools or os.environ.get(TOOLS_VARIABLE)
                                      or default_tools)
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
    program_findings = []
    if moved:
        lanes = ProgramLanes(refine, tools, output.resolve(), args.keep)
        programs = lanes.work()
        print("firmware limits: %s changed, so the %d images of cortex-m-programs' %s lanes,"
              " at every profile, are built too" % (moved, len(programs),
                                                    ", ".join(PROGRAM_LANES)), flush=True)
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            program_verdicts = list(pool.map(lanes.one, programs))
        (output / "programs.json").write_text(json.dumps(
            [dict(zip(("lane", "program", "optimize", "specialize", "verdict", "what"), one))
             for one in program_verdicts], indent=2) + "\n")
        program_findings = judge_programs(program_verdicts)
    if boarded:
        print("firmware limits: %s changed, so the board ports are built for their maps"
              % boarded, flush=True)
        program_findings += ProgramLanes(refine, tools, output.resolve(), args.keep).boards()
    verdicts = build_images(judge_.one, work, args.jobs)
    #  A build that timed out among many is built again among few.
    again = [index for index, one in enumerate(verdicts)
             if one[5] == "error" and "timed out" in one[6]]
    if again:
        retry_jobs = max(1, min(args.jobs, RETRY_JOBS))
        print("firmware limits: %d image(s) timed out; building them again, %d at a time"
              % (len(again), retry_jobs), flush=True)
        retry = build_images(judge_.one, [work[i] for i in again], retry_jobs)
        for index, one in zip(again, retry):
            verdicts[index] = one
    (output / "verdicts.json").write_text(json.dumps(
        [dict(zip(("fixture", "place", "level", "optimize", "specialize", "verdict", "what"),
                  one)) for one in verdicts], indent=2) + "\n")
    findings, notes, candidates, unjudged = judge(judge_.rows, verdicts)
    findings = program_findings + findings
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
        print("firmware limits: %d image(s) not judged (see build errors below):"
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
          " limit is recorded, on %d images%s" % (
              len(work), "" if not moved else ", and every program of the firmware lanes"
              " builds"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
