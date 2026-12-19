#!/usr/bin/env python3
"""Time the Computer Language Benchmarks Game's ten programs: Landin's
ports against the game's own programs in other languages, and one refine
against another.

docs/benchmarks.md describes the method this carries out and records what
it measured; compiler/tests/measure/benchmarks.json names each port, the
size it is timed at and, for each other language, the game's program it is
compared with and how that language builds and runs.  Each compiler given
with --compiler builds every port at `--optimize speed` with its own
library; every other language builds the game's programs with its pinned
toolchain; and every image is then run interleaved with the others, pinned
to one core, a compiled image from a fresh copy each time.

    benchmarks.py --compiler candidate=PATH --core N --output DIR
    benchmarks.py --compiler 0.2.10=PATH --compiler candidate=PATH --language C --output DIR
    benchmarks.py --compiler candidate=PATH --no-c --only fasta --size timing --output DIR

`--size performance` (the default) runs the game's performance sizes,
which take minutes each; `--size timing` runs the smaller timing arguments
of compiler/tests/measure/workloads.json, its fibre and thread workloads
included, which have no counterpart in another language.

It writes DIR/results.json and DIR/report.md: each program's median wall
time, its multiple of C's, the geometric mean of those multiples, peak
resident memory, a compiled image's allocated bytes and `.text`, and each
compile's median wall time over --compile-runs compiles after one more that
warms the caches.  Every output must be the reference's byte for byte: at
the performance size C's, or without C the first --compiler's, and at the
timing size, whose inputs are not the game's, the first --compiler's.  A
port that fails or differs ends the run; another language's program that
does is reported as such.  A run over 900 seconds is stopped and
reported as over; a run over a minute is not repeated.

The other languages' sources are not in this tree.  The game serves them in
one archive that changes when its programs do, so the archive is not pinned
and each member is: a member missing from it or whose SHA-256 differs is
refused, and --archive takes a copy kept from an earlier download.  A file
a program includes from elsewhere is fetched by URL and SHA-256, and a
Rust program's crates by the Cargo.lock beside the table, whose checksums
cargo verifies.  The cache is $LANDIN_INPUTS/benchmarks, or
~/.cache/landin/inputs/benchmarks.

Run it inside the pinned environment: refine's assembler and linker, C's
gcc and Ada's GNAT are the environment's.  Rust, Go, Node.js, Python and
the libraries the C and Ada programs link are nixpkgs' packages at
flake.lock's revision, which this builds with `nix build --inputs-from`;
--cc names another C compiler.  The nix wrappers drop -march=native unless
NIX_ENFORCE_NO_NATIVE=0, which this sets for the compilers.

Standard library only, apart from nix and the toolchains it names.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent
MEASURE = ROOT / "compiler/tests/measure"
TABLE = MEASURE / "benchmarks.json"
FIXTURES = ROOT / "compiler/tests/fixtures"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "compiler/tests"))
import fixture_meta  # noqa: E402
from measure import elf_sections, median  # noqa: E402

RUN_LIMIT = 900
REPEAT_BELOW = 60
# GNU time's %M, the program's own peak: a peak read from the waiting
# process would count the Python interpreter the child was forked from.
TIME = next((path for path in ("/usr/bin/time", "/run/current-system/sw/bin/time")
             if os.access(path, os.X_OK)), None)
# The languages whose programs are compiled to an image; the others are
# run from their source by an interpreter.
COMPILED = {"c", "ada", "rust", "go"}


class Failure(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Failure(message)


# --- what is measured --------------------------------------------------------

def table(path: Path = TABLE) -> dict:
    return json.loads(path.read_text())


def programs(size: str, only: list[str], path: Path = TABLE) -> list[dict]:
    """The programs to build and run, each with its arguments and the
    other languages' programs it is compared with."""
    known = {entry["name"]: entry for entry in table(path)["programs"]}
    if size == "performance":
        chosen = [dict(entry) for entry in table(path)["programs"]]
    else:
        chosen = []
        for workload in json.loads((MEASURE / "workloads.json").read_text())["hosted"]:
            entry = {"name": workload["name"], "fixture": workload["fixture"],
                     "args": workload["timing"].get("args", [])}
            if "stdin_repeat" in workload["timing"]:
                entry["stdin_repeat"] = workload["timing"]["stdin_repeat"]
            if workload["name"] in known:
                entry["sources"] = known[workload["name"]].get("sources", {})
            chosen.append(entry)
    if only:
        missing = sorted(set(only) - {entry["name"] for entry in chosen})
        require(not missing, f"no program named {', '.join(missing)} at size {size}")
        chosen = [entry for entry in chosen if entry["name"] in only]
    return chosen


def languages(chosen_languages: list[str], path: Path = TABLE) -> dict[str, dict]:
    """The other languages to measure, by label, in the table's order."""
    known = table(path)["languages"]
    if not chosen_languages:
        return dict(known)
    missing = sorted(set(chosen_languages) - set(known))
    require(not missing, f"no language named {', '.join(missing)};"
                         f" the table has {', '.join(known)}")
    return {label: known[label] for label in known if label in chosen_languages}


def cache_dir() -> Path:
    base = os.environ.get("LANDIN_INPUTS")
    root = Path(base) if base else Path.home() / ".cache/landin/inputs"
    return root / "benchmarks"


def digest_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources(chosen: list[dict], labels: list[str], archive: Path | None,
            path: Path = TABLE) -> dict[tuple[str, str], Path]:
    """Each chosen program's source in each chosen language, verified, from
    the cache, the given archive or a fresh download of the game's."""
    cache = cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    wanted = {(entry["name"], label): entry["sources"][label]
              for entry in chosen for label in labels
              if label in entry.get("sources", {})}
    found: dict[tuple[str, str], Path] = {}
    for key, pin in wanted.items():
        kept = cache / Path(pin["member"]).name
        if kept.exists() and digest_of(kept) == pin["sha256"]:
            found[key] = kept
    if len(found) == len(wanted):
        return found
    if archive is None:
        archive = cache / "benchmarksgame-sourcecode.zip"
        url = table(path)["source"]["url"]
        print(f"fetching {url}", file=sys.stderr)
        with urllib.request.urlopen(url, timeout=120) as response:
            archive.write_bytes(response.read())
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        for key, pin in wanted.items():
            if key in found:
                continue
            require(pin["member"] in names,
                    f"{archive} has no {pin['member']}: the game has changed its"
                    f" programs; give a kept copy with --archive, or pin the new"
                    f" program in {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
            data = bundle.read(pin["member"])
            digest = hashlib.sha256(data).hexdigest()
            require(digest == pin["sha256"],
                    f"{pin['member']} has SHA-256 {digest}, not the pinned {pin['sha256']}:"
                    f" the program changed; give a kept copy with --archive")
            kept = cache / Path(pin["member"]).name
            kept.write_bytes(data)
            found[key] = kept
    return found


def fetched_file(name: str, path: Path = TABLE) -> Path:
    """A file a program includes from outside the game's archive, by its
    pinned URL and SHA-256."""
    pin = table(path)["files"][name]
    kept = cache_dir() / "files" / pin["sha256"] / name
    if kept.exists() and digest_of(kept) == pin["sha256"]:
        return kept
    kept.parent.mkdir(parents=True, exist_ok=True)
    print(f"fetching {pin['url']}", file=sys.stderr)
    with urllib.request.urlopen(pin["url"], timeout=120) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    require(digest == pin["sha256"],
            f"{pin['url']} has SHA-256 {digest}, not the pinned {pin['sha256']}")
    kept.write_bytes(data)
    return kept


# --- the toolchains ----------------------------------------------------------

def nix_paths(attributes: list[str]) -> list[Path]:
    """The store paths of nixpkgs ATTRIBUTES at flake.lock's revision."""
    if not attributes:
        return []
    command = ["nix", "build", "--inputs-from", str(ROOT), "--no-link",
               "--print-out-paths",
               *[name if "#" in name else f"nixpkgs#{name}" for name in attributes]]
    print("building " + " ".join(attributes) + " from flake.lock's nixpkgs", file=sys.stderr)
    done = subprocess.run(command, capture_output=True, text=True)
    require(done.returncode == 0, f"{' '.join(command)}\n{done.stderr}")
    return [Path(line) for line in done.stdout.split()]


class Toolchains:
    """Where each language's tools and each library's headers and archives
    are, and the environment a language builds and runs in."""

    def __init__(self, langs: dict[str, dict], cc: str, path: Path = TABLE):
        self.langs = langs
        self.cc = cc
        self.libraries = table(path).get("libraries", {})
        attributes = sorted({name for spec in langs.values() for name in spec.get("nix", [])})
        libs = sorted({lib for spec in langs.values() for lib in spec.get("libraries", [])})
        self.bins: list[Path] = []
        self.include: list[Path] = []
        self.lib: list[Path] = []
        # GNU time reads each run's peak; a host without one in its usual
        # places, a container's slim system, takes nixpkgs'.
        global TIME
        if TIME is None:
            attributes.append("time")
        for store in nix_paths(attributes + [f"{self.libraries[lib]['nix']}^*" for lib in libs]):
            if TIME is None and "-time-" in store.name and (store / "bin/time").exists():
                TIME = str(store / "bin/time")
            if (store / "bin").is_dir():
                self.bins.append(store / "bin")
            if (store / "include").is_dir():
                self.include.append(store / "include")
            if (store / "lib").is_dir():
                self.lib.append(store / "lib")

    def env(self, label: str, scratch: Path) -> dict:
        spec = self.langs[label]
        env = {**os.environ, "NIX_ENFORCE_NO_NATIVE": "0", "LC_ALL": "C"}
        env["PATH"] = os.pathsep.join([str(path) for path in self.bins] + [env.get("PATH", "")])
        if spec["kind"] == "go":
            env.update({"GOCACHE": str(scratch / "go-cache"), "GOPATH": str(scratch / "go-path"),
                        "GO111MODULE": "off", "GOTOOLCHAIN": "local", "GOFLAGS": ""})
        if spec["kind"] == "rust":
            env["CARGO_HOME"] = str(cache_dir() / "cargo")
        env.update(spec.get("env", {}))
        return env

    def link_flags(self, libs: list[str]) -> list[str]:
        if not libs:
            return []
        return ([f"-I{path}" for path in self.include]
                + [flag for path in self.lib for flag in (f"-L{path}", f"-Wl,-rpath,{path}")]
                + [flag for lib in libs for flag in self.libraries[lib]["link"]])

    def version(self, label: str) -> str:
        kind = self.langs[label]["kind"]
        command = {"c": [self.cc, "--version"], "ada": ["gnatmake", "--version"],
                   "rust": ["rustc", "--version"], "go": ["go", "version"],
                   "node": ["node", "--version"], "python": ["python3", "--version"]}[kind]
        env = self.env(label, Path(tempfile.gettempdir()))
        return identity(command, env)


# --- building ----------------------------------------------------------------

def timed(command: list[str], **kwargs) -> tuple[float, subprocess.CompletedProcess]:
    start = time.perf_counter()
    done = subprocess.run(command, capture_output=True, text=True, **kwargs)
    return time.perf_counter() - start, done


def compile_landin(refine: str, library: str | None, entry: dict, image: Path) -> list[str]:
    fixture = FIXTURES / entry["fixture"]
    meta = fixture_meta.read(fixture)
    return [refine, "compile", "--optimize=speed",
            *([f"--library={library}"] if library else []),
            *meta.source_arguments(fixture), "-o", str(image)]


def prepare(label: str, spec: dict, pin: dict, source: Path, work: Path,
            tools: Toolchains, path: Path = TABLE) -> tuple[object, Path | None]:
    """Make WORK ready to build PIN's program and return a function from an
    image path to the command that builds it, or, for a language run from
    its source, None and the script to run."""
    work.mkdir(parents=True, exist_ok=True)
    kind = spec["kind"]
    flags = spec.get("flags", [])
    libs = pin.get("libraries", [])
    for name in pin.get("files", []):
        shutil.copy2(fetched_file(name, path), work / name)
    if kind == "c":
        unit = work / "main.c"
        shutil.copy2(source, unit)
        return (lambda image: [tools.cc, *flags, *pin.get("flags", []), "-I", str(work),
                               str(unit), "-o", str(image), *tools.link_flags(libs),
                               *pin.get("link", []), *spec.get("link", [])]), None
    if kind == "ada":
        chop = work / "program.ada"
        shutil.copy2(source, chop)
        done = subprocess.run(["gnatchop", "-w", "-q", chop.name], cwd=work,
                              capture_output=True, text=True, env=tools.env(label, work))
        require(done.returncode == 0, f"gnatchop {source.name}:\n{done.stdout}{done.stderr}")
        largs = [flag for flag in tools.link_flags(libs) if not flag.startswith("-I")]
        main = pin.get("main") or ada_main(work)
        (work / "objects").mkdir(exist_ok=True)
        return (lambda image: ["gnatmake", "-q", *flags, *pin.get("flags", []),
                               "-D", str(work / "objects"), str(work / f"{main}.adb"),
                               "-o", str(image), *(["-largs", *largs] if largs else [])]), None
    if kind == "rust":
        if "cargo" in pin:
            crate = work / "crate"
            (crate / "src").mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, crate / "src/main.rs")
            dependencies = "".join(f'{name} = "={version}"\n'
                                   for name, version in sorted(pin["cargo"].items()))
            (crate / "Cargo.toml").write_text(
                '[package]\nname = "program"\nversion = "0.0.0"\nedition = "2021"\n\n'
                f"[dependencies]\n{dependencies}\n"
                "[profile.release]\nopt-level = 3\ncodegen-units = 1\n")
            lock = path.parent / "benchmarks-cargo" / f"{pin['member'].split('/')[-1]}.lock"
            require(lock.exists(), f"{lock} is missing: a Rust program with crates is"
                                   f" built from its pinned Cargo.lock")
            shutil.copy2(lock, crate / "Cargo.lock")
            # The profile sets the optimization level and codegen units, and
            # the edition is the package's; RUSTFLAGS takes the rest.
            pairs = list(zip(flags[0::2], flags[1::2]))
            rustflags = " ".join(f"{switch} {value}" for switch, value in pairs
                                 if switch == "-C" and not value.startswith(
                                     ("opt-level=", "codegen-units=")))

            def cargo(image: Path, crate=crate, rustflags=rustflags) -> list[str]:
                return ["sh", "-c",
                        f'RUSTFLAGS="{rustflags}" cargo build -q --release --locked'
                        f' --manifest-path "{crate}/Cargo.toml" --target-dir "{crate}/target"'
                        f' && cp "{crate}/target/release/program" "{image}"']
            return cargo, None
        unit = work / "main.rs"
        shutil.copy2(source, unit)
        link = [flag for path in tools.lib for flag in ("-L", str(path))] if libs else []
        return (lambda image: ["rustc", *flags, *pin.get("flags", []), *link,
                               *([f"-Clink-arg=-Wl,-rpath,{path}" for path in tools.lib]
                                 if libs else []),
                               str(unit), "-o", str(image)]), None
    if kind == "go":
        unit = work / "main.go"
        shutil.copy2(source, unit)
        return (lambda image: ["go", "build", *flags, "-o", str(image), str(unit)]), None
    script = work / ("main.js" if kind == "node" else "main.py")
    shutil.copy2(source, script)
    return None, script


def ada_main(work: Path) -> str:
    """The one body gnatchop wrote that has no specification, which is the
    main subprogram of a game's Ada program."""
    bodies = sorted(path.stem for path in work.glob("*.adb")
                    if not path.with_suffix(".ads").exists() and "-" not in path.stem)
    require(len(bodies) == 1, f"{work} has no single main body among {bodies};"
                              f" name it as the program's \"main\" in the table")
    return bodies[0]


def interpreter(spec: dict, pin: dict) -> list[str]:
    program = {"node": "node", "python": "python3"}[spec["kind"]]
    return [program, *spec.get("flags", []), *pin.get("flags", [])]


def build(label: str, command_for, scratch: Path, final: Path, runs: int, env) -> list[float]:
    """Build once into FINAL, then time RUNS more compiles, each into a
    fresh directory, after one that warms the caches."""
    final.parent.mkdir(parents=True, exist_ok=True)
    seconds, done = timed(command_for(final), env=env, cwd=ROOT / "compiler/ada")
    require(done.returncode == 0 and final.exists(),
            f"{label}: {' '.join(command_for(final))}\n{done.stdout}{done.stderr}")
    times = []
    for _ in range(runs):
        place = Path(tempfile.mkdtemp(dir=scratch)) / final.name
        seconds, done = timed(command_for(place), env=env, cwd=place.parent)
        require(done.returncode == 0, f"{label} failed on a repeat:\n{done.stderr}")
        times.append(seconds)
        shutil.rmtree(place.parent)
    return times


def image_size(path: Path) -> dict:
    sections = elf_sections(path.read_bytes())
    return {"allocated": sum(sections.values()), "text": sections.get(".text", 0)}


# --- running -----------------------------------------------------------------

def run_once(command: list[str], image: Path | None, stdin: Path | None, core: int | None,
             scratch: Path, env: dict | None = None) -> dict:
    """One run of COMMAND, a fresh copy of IMAGE in its first place when it
    is compiled: wall seconds, peak resident kilobytes, status and the
    output's digest."""
    fresh = None
    if image is not None:
        fresh = Path(tempfile.mkdtemp(dir=scratch)) / image.name
        shutil.copy2(image, fresh)
        command = [str(fresh), *command[1:]]
    measured = scratch / "rss"
    command = ([*([TIME, "-f", "%M", "-o", str(measured)] if TIME else []),
                *(["taskset", "-c", str(core)] if core is not None else []),
                *command])
    digest = hashlib.sha256()

    def drain(stream) -> None:
        while chunk := stream.read(1 << 20):
            digest.update(chunk)

    # The program and whatever it starts are one process group, ended
    # together at the limit: a program whose workers wait on each other
    # may write nothing, so the limit cannot wait for its output.
    with (open(stdin, "rb") if stdin else open(os.devnull, "rb")) as given:
        start = time.perf_counter()
        process = subprocess.Popen(command, stdin=given, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, start_new_session=True,
                                   env=env or {**os.environ, "LC_ALL": "C"})
        reader = threading.Thread(target=drain, args=(process.stdout,))
        reader.start()
        # Popen.wait with a timeout polls every 50 ms, which a run of a
        # tenth of a second would show; a timer ends the group instead.
        expired = threading.Event()

        def end() -> None:
            expired.set()
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        limit = threading.Timer(RUN_LIMIT, end)
        limit.start()
        status = process.wait()
        limit.cancel()
        timed_out = expired.is_set()
        seconds = time.perf_counter() - start
        reader.join()
    if fresh is not None:
        shutil.rmtree(fresh.parent)
    rss = None
    if TIME and measured.exists():
        try:
            rss = int(measured.read_text().split()[-1])
        except (ValueError, IndexError):
            rss = None
        measured.unlink()
    return {"seconds": seconds, "max_rss_kb": rss,
            "status": status,
            "digest": digest.hexdigest(),
            "timed_out": timed_out or seconds > RUN_LIMIT}


def identity(command: list[str], env: dict | None = None) -> str:
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=60, env=env)
        return (done.stdout or done.stderr).splitlines()[0].strip()
    except (OSError, IndexError, subprocess.TimeoutExpired):
        return "unknown"


def host() -> dict:
    model = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {"cpu": model, "system": f"{platform.system()} {platform.release()}",
            "cores": os.cpu_count()}


def geometric_mean(values: list[float]) -> float | None:
    return math.exp(sum(math.log(v) for v in values) / len(values)) if values else None


# --- the report --------------------------------------------------------------

def size_heading(entry: dict) -> str:
    """A program's name and the size it ran at, as the report's column
    heading."""
    args = entry.get("args", [])
    if "stdin_from" in entry:
        made = entry["stdin_from"]
        return f"{entry['name']}, {made['program']} {int(made['args'][0]):,}'s output"
    if args and args[0].isdigit():
        return f"{entry['name']} {int(args[0]):,}"
    return entry["name"]


def report(results: dict) -> str:
    labels = results["implementations"]
    entries = results["programs"]
    names = [entry["name"] for entry in entries]
    headings = [size_heading(entry) for entry in entries]
    has_c = "C" in labels
    over = results.get("timed_out", {})
    lines = [f"# Benchmarks, {results['size']} size", "",
             f"Host: {results['host']['cpu']}, {results['host']['system']};"
             f" core {results['core']}; median of {results['runs']} runs"
             f" (one when a run took over {results.get('repeat_below', REPEAT_BELOW)} s);"
             f" load average {results['load_before'][0]:.2f} before and"
             f" {results['load_after'][0]:.2f} after.", ""]
    for label in labels:
        lines.append(f"- {label}: {results['versions'][label]}")
    lines += ["", "## Time", "",
              "Seconds" + (", and in brackets the multiple of C's time; the geometric"
                           " mean is over the programs both ran." if has_c else "."), "",
              "| | " + " | ".join(headings) + (" | geometric mean |" if has_c else " |"),
              "|---|" + "---|" * (len(names) + (1 if has_c else 0))]
    for label in labels:
        cells, ratios = [], []
        for name in names:
            if name in over.get(label, {}):
                cells.append(f"over {RUN_LIMIT}")
                continue
            if name in results.get("failed", {}).get(label, {}):
                cells.append(f"failed: {results['failed'][label][name]}")
                continue
            cell = results["time"].get(label, {}).get(name)
            if cell is None:
                cells.append("—")
                continue
            c = results["time"].get("C", {}).get(name)
            if has_c and c and label != "C":
                ratio = cell / c
                ratios.append(ratio)
                cells.append(f"{cell:.3g} ({ratio:.2f})")
            else:
                cells.append(f"{cell:.3g}")
        mean = geometric_mean(ratios)
        tail = (f" {mean:.2f} |" if mean else " |") if has_c else ""
        lines.append(f"| {label} | " + " | ".join(cells) + " |" + tail)
    for title, field, unit in (("Peak resident memory", "max_rss_kb", "megabytes"),
                               ("The image's allocated sections", "allocated", "bytes"),
                               ("The image's `.text`", "text", "bytes"),
                               ("Compile time", "compile", "seconds")):
        shown = [label for label in labels if any(
            results[field].get(label, {}).get(name) is not None for name in names)]
        if not shown:
            continue
        lines += ["", f"## {title}", "", f"In {unit}.", "",
                  "| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
        for label in shown:
            cells = []
            for name in names:
                value = results[field].get(label, {}).get(name)
                if value is None:
                    cells.append("—")
                elif field == "max_rss_kb":
                    cells.append(f"{value / 1024:.1f}")
                elif field == "compile":
                    cells.append(f"{value:.2f}")
                else:
                    cells.append(f"{value:,}")
            lines.append(f"| {label} | " + " | ".join(cells) + " |")
    programs_table = [(label, [entry.get("sources", {}).get(label) for entry in entries])
                      for label in labels if label in results.get("languages", {})]
    if programs_table:
        lines += ["", "## The game's programs", "",
                  "| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
        for label, pins in programs_table:
            lines.append(f"| {label} | " + " | ".join(
                f"#{pin['number']}" if pin else "—" for pin in pins) + " |")
    return "\n".join(lines) + "\n"


# --- main ----------------------------------------------------------------------

def stdin_files(chosen: list[dict], images: dict, compilers: dict, libraries: dict,
                output: Path, scratch: Path) -> dict[str, Path]:
    """The input each program reads: a fasta output made once per size, by
    C's fasta when it was built and by the first compiler's otherwise, or
    a fixture's input repeated."""
    inputs: dict[str, Path] = {}
    for entry in chosen:
        if "stdin_from" in entry:
            source = entry["stdin_from"]
            made = output / f"{source['program']}-{'-'.join(source['args'])}.out"
            if not made.exists():
                maker = next((images[label][source["program"]] for label in ["C", *images]
                              if source["program"] in images.get(label, {})), None)
                if maker is None:
                    label = next(iter(compilers))
                    producer = next(item for item in table()["programs"]
                                    if item["name"] == source["program"])
                    maker = scratch / f"maker-{source['program']}"
                    command = compile_landin(compilers[label], libraries.get(label),
                                             producer, maker)
                    done = subprocess.run(command, capture_output=True, text=True,
                                          cwd=ROOT / "compiler/ada")
                    require(done.returncode == 0, f"building {source['program']} to make"
                                                  f" {made.name}:\n{done.stderr}")
                with open(made, "wb") as out:
                    done = subprocess.run([str(maker), *source["args"]], stdout=out)
                require(done.returncode == 0, f"making {made.name} failed")
            inputs[entry["name"]] = made
        elif "stdin_repeat" in entry:
            fixture = FIXTURES / entry["fixture"]
            meta = fixture_meta.read(fixture)
            made = output / f"{entry['name']}.stdin"
            made.write_bytes((fixture / meta["stdin"]).read_bytes() * entry["stdin_repeat"])
            inputs[entry["name"]] = made
    return inputs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="See the module's own text for the method.")
    parser.add_argument("--compiler", action="append", default=[], metavar="LABEL=PATH",
                        help="a compiler to measure, under LABEL; repeatable")
    parser.add_argument("--library", action="append", default=[], metavar="LABEL=DIR",
                        help="the library LABEL's compiler uses, when not its own")
    parser.add_argument("--language", action="append", default=[], metavar="NAME",
                        help="another language to measure, as the table names it;"
                             " repeatable (default: every one the table names)")
    parser.add_argument("--no-other", action="store_true",
                        help="measure only the compilers given, no other language")
    parser.add_argument("--no-c", action="store_true", help="measure no C")
    parser.add_argument("--cc", default="cc", help="the C compiler (default cc)")
    parser.add_argument("--archive", "--c-archive", dest="archive", type=Path,
                        help="a kept copy of the game's source archive")
    parser.add_argument("--table", type=Path, default=TABLE,
                        help="the table of programs and languages (default %(default)s)")
    parser.add_argument("--size", choices=("performance", "timing"), default="performance")
    parser.add_argument("--only", action="append", default=[], metavar="NAME")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--compile-runs", type=int, default=5)
    parser.add_argument("--core", type=int, default=None,
                        help="the core every run is pinned to (default: unpinned)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        require(args.compiler, "give at least one --compiler LABEL=PATH")
        compilers = dict(item.split("=", 1) for item in args.compiler)
        libraries = dict(item.split("=", 1) for item in args.library)
        require(len(compilers) == len(args.compiler), "each --compiler needs its own LABEL")
        langs = {} if args.no_other else languages(args.language, args.table)
        if args.no_c:
            langs.pop("C", None)
        clash = sorted(set(compilers) & set(table(args.table)["languages"]))
        require(not clash, f"{', '.join(clash)} is a language's label; give the compiler another")
        chosen = programs(args.size, args.only, args.table)
        found = sources(chosen, list(langs), args.archive, args.table)
        args.output = args.output.resolve()
        args.output.mkdir(parents=True, exist_ok=True)
        scratch = Path(tempfile.mkdtemp(prefix="benchmarks-", dir=args.output))
        tools = Toolchains(langs, args.cc, args.table)
        labels = list(compilers) + list(langs)
        versions = {label: identity([path, "--version"]) for label, path in compilers.items()}
        for label, spec in langs.items():
            versions[label] = " ".join([tools.version(label), *spec.get("flags", [])]).strip()
        images: dict[str, dict[str, Path]] = {label: {} for label in labels}
        commands: dict[str, dict[str, list[str]]] = {label: {} for label in labels}
        envs: dict[str, dict] = {label: tools.env(label, scratch) for label in langs}
        results = {"size": args.size, "runs": args.runs, "core": args.core,
                   "repeat_below": REPEAT_BELOW, "run_limit": RUN_LIMIT,
                   "host": host(), "versions": versions, "implementations": labels,
                   "languages": langs, "programs": chosen,
                   "load_before": list(os.getloadavg()),
                   "time": {}, "timed_out": {}, "failed": {}, "max_rss_kb": {}, "allocated": {},
                   "text": {}, "compile": {}, "compile_runs": {}, "runs_seen": {}}
        for entry in chosen:
            name = entry["name"]
            for label in labels:
                final = args.output / "images" / label.replace(" ", "-") / name
                if label in compilers:
                    command_for = (lambda image, r=compilers[label], lib=libraries.get(label):
                                   compile_landin(r, lib, entry, image))
                    env, runs = os.environ, args.compile_runs
                else:
                    if (name, label) not in found:
                        continue
                    spec, pin = langs[label], entry["sources"][label]
                    work = scratch / "work" / label.replace(" ", "-") / name
                    command_for, script = prepare(label, spec, pin, found[(name, label)],
                                                  work, tools, args.table)
                    env = envs[label]
                    runs = 0 if "cargo" in pin else args.compile_runs
                    if command_for is None:
                        kept = final.with_suffix(script.suffix)
                        kept.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(script, kept)
                        commands[label][name] = [*interpreter(spec, pin), str(kept),
                                                 *entry["args"]]
                        continue
                print(f"building {label} {name}", file=sys.stderr)
                times = build(f"{label} {name}", command_for, scratch, final, runs, env)
                images[label][name] = final
                commands[label][name] = [str(final), *entry["args"]]
                results["compile"].setdefault(label, {})[name] = median(times) if times else None
                results["compile_runs"].setdefault(label, {})[name] = times
                size = image_size(final)
                results["allocated"].setdefault(label, {})[name] = size["allocated"]
                results["text"].setdefault(label, {})[name] = size["text"]
        inputs = stdin_files(chosen, images, compilers, libraries, args.output, scratch)
        seen: dict[str, dict[str, list[dict]]] = {}
        for round_number in range(args.runs):
            for entry in chosen:
                name = entry["name"]
                present = [label for label in labels if name in commands[label]]
                if not present:
                    continue
                shift = round_number % len(present)
                for label in present[shift:] + present[:shift]:
                    before = seen.get(label, {}).get(name, [])
                    if before and (before[0]["timed_out"] or before[0]["seconds"] > REPEAT_BELOW):
                        continue
                    print(f"run {round_number + 1}/{args.runs} {label} {name}", file=sys.stderr)
                    run = run_once(commands[label][name], images[label].get(name),
                                   inputs.get(name), args.core, scratch, envs.get(label))
                    run["load"] = os.getloadavg()[0]
                    if not run["timed_out"] and run["status"] != 0:
                        # A port that fails is the compiler's defect and ends
                        # the run; another language's program is reported.
                        require(label not in compilers,
                                f"{label} {name} returned {run['status']}:"
                                f" {' '.join(commands[label][name])}")
                        results["failed"].setdefault(label, {})[name] = (
                            f"returned {run['status']}")
                        commands[label].pop(name)
                        continue
                    seen.setdefault(label, {}).setdefault(name, []).append(run)
        for entry in chosen:
            name = entry["name"]
            present = [label for label in labels if name in commands[label]]
            finished = [label for label in present if not seen[label][name][0]["timed_out"]]
            if not finished:
                continue
            # The game's programs read the game's input; at the timing
            # size a port's input is its fixture's, repeated, which only
            # the ports are held to.
            first = next((label for label in finished if label in compilers), finished[0])
            reference = ("C" if "C" in finished and args.size == "performance"
                         else first)
            expected = seen[reference][name][0]["digest"]
            for label in present:
                runs = seen[label][name]
                results["runs_seen"].setdefault(label, {})[name] = runs
                peaks = [r["max_rss_kb"] for r in runs if r["max_rss_kb"] is not None]
                if runs[0]["timed_out"]:
                    results["timed_out"].setdefault(label, {})[name] = RUN_LIMIT
                    continue
                if any(run["digest"] != expected for run in runs):
                    require(label not in compilers,
                            f"{label} {name}'s output differs from {reference}'s")
                    results["failed"].setdefault(label, {})[name] = (
                        f"wrote other output than {reference}")
                    continue
                results["time"].setdefault(label, {})[name] = median([r["seconds"] for r in runs])
                results["max_rss_kb"].setdefault(label, {})[name] = max(peaks) if peaks else None
        results["load_after"] = list(os.getloadavg())
        shutil.rmtree(scratch)
        (args.output / "results.json").write_text(json.dumps(results, indent=1, default=str) + "\n")
        text = report(results)
        (args.output / "report.md").write_text(text)
        print(text)
        return 0
    except Failure as failure:
        print(f"benchmarks.py: {failure}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"benchmarks.py: {error.filename or ''} cannot be run: {error.strerror};"
              f" give each --compiler and --cc as a path to an executable",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
