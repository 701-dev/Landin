#!/usr/bin/env python3
"""Measure the code refine emits, and hold a candidate to its baselines.

docs/measurement.md is the contract this carries out.  A configuration is
a target, one of the levels `refine targets --json` gives it, and one of
the nine optimization and specialization profiles; a workload is a fixture
with an oracle, named in compiler/tests/measure/workloads.json.

    measure.py size --refine R --target T ... --output DIR
        build every workload in every configuration of each target, check
        its oracle where the host runs it, and write DIR/size.json: each
        allocated section's bytes, read from the linked image
    measure.py compare DIR/size.json [--base REV]
        the measurements against the base commit's baselines, and the keys
        the candidate's own baseline files changed; exit 1 on a difference
        the candidate did not declare.  Without --base the base is HEAD's
        merge base with this checkout's origin/main, HEAD^ when HEAD is
        origin/main, and the first line says which: in a checkout whose
        origin/main is not the main the candidate came from, name --base
    measure.py record DIR/size.json [--key KEY ...]
        write the measurements into the candidate's baseline files
    measure.py runners --refine R
        every target/level pair the compiler gives and how it is measured,
        checked against compiler/tests/measure/runners.json
    measure.py time --refine R --base-refine B [--base-checkout DIR] --target T
            --output DIR
        paired wall time of every configuration the runner table times on
        this host: the candidate's and the base's images interleaved

Standard library only.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
MEASURE = ROOT / "compiler/tests/measure"
BASELINES = MEASURE / "baselines"
sys.path.insert(0, str(ROOT / "compiler/tests"))
import fixture_meta  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))
import lane_refine  # noqa: E402  -- the --refine every lane takes

OPTIMIZE = ("none", "size", "speed")
SPECIALIZE = ("off", "auto", "all")
PROFILES = tuple((o, s) for o in OPTIMIZE for s in SPECIALIZE)
HOSTED = ("linux-x86-64", "linux-arm64", "darwin-arm64", "freebsd-x86-64",
          "freebsd-arm64", "linux-rv64")


class Failure(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Failure(message)


# --- reading images ---------------------------------------------------------

SHF_ALLOC = 0x2


def elf_sections(data: bytes, digest=None) -> dict[str, int]:
    """Each allocated section's size in an ELF image, by name; with
    DIGEST, a hashlib object, each one's name, size and content fed to it,
    so two images that differ only in what the linker records of their own
    file name have the same digest."""
    require(data[:4] == b"\x7fELF", "not an ELF image")
    wide = data[4] == 2
    order = "<" if data[5] == 1 else ">"
    if wide:
        shoff, = struct.unpack_from(order + "Q", data, 0x28)
        shentsize, shnum, shstrndx = struct.unpack_from(order + "HHH", data, 0x3A)
    else:
        shoff, = struct.unpack_from(order + "I", data, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from(order + "HHH", data, 0x2E)
    headers = []
    for index in range(shnum):
        at = shoff + index * shentsize
        if wide:
            name, kind, flags, _, offset, size = struct.unpack_from(
                order + "IIQQQQ", data, at)
        else:
            name, kind, flags, _, offset, size = struct.unpack_from(
                order + "IIIIII", data, at)
        headers.append((name, kind, flags, offset, size))
    strings = headers[shstrndx]
    table = data[strings[3]:strings[3] + strings[4]]
    sections: dict[str, int] = {}
    for name, kind, flags, offset, size in headers:
        if not flags & SHF_ALLOC or size == 0:
            continue
        label = table[name:table.index(b"\0", name)].decode()
        sections[label] = sections.get(label, 0) + size
        if digest is not None:
            digest.update(f"{label} {size}\n".encode())
            if kind != 8:  # SHT_NOBITS has no content
                digest.update(data[offset:offset + size])
    return sections


def macho_sections(data: bytes, digest=None) -> dict[str, int]:
    """Each section's size in a 64-bit Mach-O image, as SEGMENT,section;
    with DIGEST, each one's name, size and content fed to it, so the
    signature and UUID in __LINKEDIT and the load commands do not move it."""
    magic, = struct.unpack_from("<I", data, 0)
    require(magic == 0xFEEDFACF, "not a 64-bit little-endian Mach-O image")
    ncmds, = struct.unpack_from("<I", data, 16)
    at = 32
    sections: dict[str, int] = {}
    for _ in range(ncmds):
        command, size = struct.unpack_from("<II", data, at)
        if command == 0x19:  # LC_SEGMENT_64
            nsects, = struct.unpack_from("<I", data, at + 64)
            for index in range(nsects):
                base = at + 72 + index * 80
                section = data[base:base + 16].rstrip(b"\0").decode()
                segment = data[base + 16:base + 32].rstrip(b"\0").decode()
                bytes_, = struct.unpack_from("<Q", data, base + 40)
                offset, = struct.unpack_from("<I", data, base + 48)
                flags, = struct.unpack_from("<I", data, base + 64)
                if bytes_:
                    label = segment + "," + section
                    sections[label] = bytes_
                    if digest is not None:
                        digest.update(f"{label} {bytes_}\n".encode())
                        if flags & 0xFF not in (0x1, 0xC, 0x12):  # zero fill
                            digest.update(data[offset:offset + bytes_])
        at += size
    return sections


def pe_sections(data: bytes, digest=None) -> dict[str, int]:
    """Each section's size in memory in a PE image, by name, less the
    DWARF sections a MinGW link keeps under long names; with DIGEST, each
    one's name, size and content fed to it, so the COFF header's time
    stamp does not move it."""
    require(data[:2] == b"MZ", "not a PE image")
    header, = struct.unpack_from("<I", data, 0x3C)
    require(data[header:header + 4] == b"PE\0\0", "not a PE image")
    count, = struct.unpack_from("<H", data, header + 6)
    optional, = struct.unpack_from("<H", data, header + 20)
    at = header + 24 + optional
    sections: dict[str, int] = {}
    for index in range(count):
        base = at + index * 40
        name = data[base:base + 8].rstrip(b"\0").decode()
        virtual, _, raw_size, raw_at = struct.unpack_from("<IIII", data, base + 8)
        if name.startswith(("/", ".debug")):
            continue
        sections[name] = sections.get(name, 0) + virtual
        if digest is not None:
            digest.update(f"{name} {virtual}\n".encode())
            digest.update(data[raw_at:raw_at + min(raw_size, virtual)])
    return sections


def image_sections(path: Path) -> tuple[dict[str, int], str]:
    """The allocated sections' sizes, and a digest of their contents."""
    data = path.read_bytes()
    if data[:4] == b"\x7fELF":
        digest = hashlib.sha256()
        return elf_sections(data, digest), digest.hexdigest()
    if data[:2] == b"MZ":
        digest = hashlib.sha256()
        return pe_sections(data, digest), digest.hexdigest()
    digest = hashlib.sha256()
    return macho_sections(data, digest), digest.hexdigest()


# --- configurations and workloads -------------------------------------------

def targets(refine: Path) -> dict[str, dict[str, list[str]]]:
    """{target: {level: [feature, ...]}} as the compiler gives them, in its
    order, for the targets that emit."""
    listed = json.loads(subprocess.run(
        [str(refine), "targets", "--json"], check=True, capture_output=True,
        text=True).stdout)
    require(listed.get("schema") == 1, "unknown `refine targets --json` schema")
    found = {}
    for one in listed["targets"]:
        # Module sizes use the two-engine corpus in compiler/tests/wasm.py.
        if one["name"] in ("wasm32", "wasm32-wasi", "wasm32-browser"):
            continue
        if not (one["emission"] and one["levels"]):
            continue
        require("features" in one, "this refine's `targets --json` gives no"
                " level features; build it from this checkout")
        found[one["name"]] = {level.strip(): one["features"][level.strip()]
                              for level in one["levels"].split(",")}
    return found


#  The word the kernel uses where it differs from the level feature's
#  spelling: /proc/cpuinfo's `flags` on x86-64 and `Features` on arm64, as
#  the test program's Host_Has_Level reads them.
KERNEL_FLAG = {"cmpxchg16b": "cx16", "lahf": "lahf_lm", "sse3": "pni",
               "lzcnt": "abm", "lse": "atomics", "rdm": "asimdrdm"}
DARWIN_FEATURE = {"lse": "FEAT_LSE", "crc32": "FEAT_CRC32", "rdm": "FEAT_RDM"}


def host_lacks(features: list[str]) -> list[str]:
    """The FEATURES this host's processor does not report."""
    if sys.platform == "darwin":
        lacking = []
        for feature in features:
            answer = subprocess.run(
                ["sysctl", "-n", "hw.optional.arm." + DARWIN_FEATURE[feature]],
                capture_output=True, text=True).stdout.strip()
            if answer != "1":
                lacking.append(feature)
        return lacking
    flags = set()
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        name, _, value = line.partition(":")
        if name.strip() in ("flags", "Features"):
            flags.update(value.split())
    return [f for f in features if KERNEL_FLAG.get(f, f) not in flags]


def linker_identity(driver: str) -> str:
    """The first line the linker DRIVER uses says of its version."""
    for flags in (["-Wl,--version"], ["-Wl,-v"]):
        done = subprocess.run([driver, *flags], capture_output=True, text=True)
        for line in (done.stdout + done.stderr).splitlines():
            if "ld" in line.lower() and any(c.isdigit() for c in line):
                return line.strip()
    return "unknown linker " + driver


def workloads() -> dict:
    data = json.loads((MEASURE / "workloads.json").read_text())
    require(data.get("schema") == 1, "unknown workloads.json schema")
    return data


def key(level: str, profile: tuple[str, str], workload: str) -> str:
    return f"{level}/{profile[0]}-{profile[1]}/{workload}"


#  The driver refine links each target with when no --toolchain names
#  one, whose linker the size baseline records.
DEFAULT_DRIVER = {"linux-x86-64": "gcc", "linux-arm64": "aarch64-linux-gnu-gcc",
                  "linux-rv64": "riscv64-linux-gnu-gcc", "darwin-arm64": "cc",
                  "cortex-m0": "arm-eabi-gcc", "rv32": "riscv64-elf-gcc",
                  "xtensa": "xtensa-esp32-elf-gcc",
                  "windows-x86-64": "x86_64-w64-mingw32-clang",
                  "windows-arm64": "aarch64-w64-mingw32-clang"}
FIRMWARE = ("cortex-m0", "rv32", "xtensa")
ENTRY = MEASURE / "entry.ldn"


def entry(target: str, level: str) -> list[str]:
    """The firmware entry file a workload is linked with at LEVEL, and the
    root it needs: the target's reference profile, but Xtensa's chips'
    own descriptions, the boards' whose cycles the timing runs count."""
    if target == "xtensa":
        chip = level.removeprefix("xtensa-")
        return ["--root=" + str(ROOT / "devices"),
                str(MEASURE / f"entry-{chip}.ldn")]
    return [str(ENTRY)]


def sources(arguments: list[str]) -> list[str]:
    """ARGUMENTS with a module directory named by its own `.ldn` files, as
    a rooted request must when the entry file is added to it (L0002)."""
    named = []
    for one in arguments:
        path = Path(one)
        if not one.startswith("-") and path.is_dir():
            named += sorted(str(p) for p in path.glob("*.ldn"))
        else:
            named.append(one)
    return named


def available_memory_mib() -> int | None:
    """The memory this process may use in MiB: physical memory, bounded by
    any cgroup v2 memory.max on its lineage on Linux."""
    try:
        if sys.platform.startswith("linux"):
            physical = None
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    physical = int(line.split()[1]) // 1024
                    break
            if physical is None:
                return None
            try:
                cgroup = ""
                for line in Path("/proc/self/cgroup").read_text().splitlines():
                    if line.startswith("0::"):
                        cgroup = line[3:].strip()
                        break
            except OSError:
                cgroup = ""
            while True:
                limit_path = Path("/sys/fs/cgroup" + cgroup.rstrip("/") + "/memory.max")
                try:
                    raw = limit_path.read_text().strip()
                except OSError:
                    raw = ""
                if raw.isdigit():
                    limit = int(raw) // 1048576
                    if limit < physical:
                        physical = limit
                if cgroup in ("", "/"):
                    break
                cgroup = cgroup.rsplit("/", 1)[0]
            return physical
        if sys.platform == "darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], check=True,
                                 capture_output=True, text=True).stdout.strip()
            return int(out) // 1048576
        if sys.platform.startswith("freebsd"):
            out = subprocess.run(["sysctl", "-n", "hw.physmem"], check=True,
                                 capture_output=True, text=True).stdout.strip()
            return int(out) // 1048576
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return None


def default_jobs(cpus: int | None = None, memory_mib: int | None = None,
                 per_job_mib: int = 2048) -> int:
    """Default parallel worker count: at most one per processor and one per
    per_job_mib of available memory, at least 1."""
    count = cpus if cpus is not None else (os.cpu_count() or 1)
    mem = available_memory_mib() if memory_mib is None else memory_mib
    if mem is not None:
        count = min(count, max(1, mem // per_job_mib))
    return max(1, count)


def build(refine, target, level, profile, workload, out, toolchain, library=None,
          root=ROOT, library_option="--library DIR", jobs: int | None = None):
    if "source" in workload:
        source = root / "compiler/tests/measure" / workload["source"]
        require(source.is_file(), f"{workload['name']}: no size workload source {source}")
        fixture = source.parent
        meta = fixture_meta.Metadata.of(
            {"program": source.name, "status": str(workload["status"])}, workload["name"])
        arguments = [f"--root={root}", str(source)]
    else:
        fixture = root / "compiler/tests/fixtures" / workload["fixture"]
        require(fixture.is_dir(), f"{root} has no fixture {workload['fixture']} to build"
                f" {workload['name']} from")
        meta = fixture_meta.read(fixture)
        arguments = meta.source_arguments(fixture)
    image = out / (f"{target}-{level}-{profile[0]}-{profile[1]}-{workload['name']}"
                   + (".exe" if target.startswith("windows-") else ""))
    firmware = (["--firmware-entry=start"] if target in FIRMWARE else [])
    command = [str(refine), "compile", f"--target={target}", f"--level={level}",
               f"--optimize={profile[0]}", f"--specialize={profile[1]}",
               *firmware, *(["--toolchain=" + toolchain] if toolchain else []),
               *([f"--library={library}"] if library else []),
               *[f"--option={option}" for option in workload.get("options", [])],
               *meta.library_arguments(fixture),
               *(sources(arguments) + entry(target, level) if firmware else arguments),
               "-o", str(image),
               f"--build-report={image}.json"]
    done = subprocess.run(command, capture_output=True, text=True, timeout=900,
                          cwd=root / "compiler/ada")
    missing = done.returncode and lane_refine.missing_library(
        done.stdout + done.stderr, library_option)
    require(not missing, f"{refine}: {missing}")
    if done.returncode == -signal.SIGKILL:
        suggested = max(1, (jobs if jobs is not None else default_jobs()) // 2)
        raise Failure(
            f"{target} {key(level, profile, workload['name'])} was killed by"
            f" SIGKILL (likely out of memory; retry with fewer --jobs,"
            f" e.g. --jobs {suggested}):\n"
            f"{' '.join(command)}\n{done.stdout}{done.stderr}")
    require(done.returncode == 0, f"{target} {key(level, profile, workload['name'])}"
            f" did not build:\n{' '.join(command)}\n{done.stdout}{done.stderr}")
    return image, meta, fixture


def oracle(image: Path, meta, fixture: Path, runner: list[str]):
    """Run IMAGE at its fixture's own arguments and hold it to the oracle."""
    stdin = (fixture / meta["stdin"]) if "stdin" in meta else None
    with (open(stdin, "rb") if stdin else open(os.devnull, "rb")) as given:
        done = subprocess.run([*runner, str(image),
                               *meta.program_arguments(fixture)],
                              stdin=given, capture_output=True, timeout=300,
                              cwd=ROOT / "compiler/ada",
                              env={**os.environ, "LC_ALL": "C"})
    require(done.returncode == meta.status,
            f"{image.name} returned {done.returncode}, expected {meta.status}")
    expected = meta.run_expected(fixture)
    if expected is not None:
        require(done.stdout == expected,
                f"{image.name}'s output differs from its fixture's oracle")


def measure_size(args) -> int:
    given = targets(args.refine)
    sets = workloads()
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    images = out / "images"
    images.mkdir(exist_ok=True)
    toolchains = dict(one.split("=", 1) for one in args.toolchain)
    runners = dict(one.split("=", 1) for one in args.runner)
    result = {"schema": 1, "environments": {}, "targets": {}}
    work = []
    for target in args.target:
        require(target in given, f"refine gives no emitting target {target}")
        kind = "firmware" if target in FIRMWARE else "hosted"
        driver = toolchains.get(target, DEFAULT_DRIVER.get(target))
        require(driver is not None, f"{target}: --toolchain names its driver")
        result["environments"][target] = (
            f"{args.environment}; {linker_identity(driver)}")
        size_workloads = sets[kind] + sets.get(f"{kind}_size", [])
        for level, features in given[target].items():
            runs = target in runners or (
                target == args.host and not host_lacks(features))
            for profile in PROFILES:
                for workload in size_workloads:
                    if workload["name"] not in args.skip:
                        work.append((target, level, profile, workload, runs))

    keep_images = bool(getattr(args, "keep_images", False))

    def one(item):
        target, level, profile, workload, runs = item
        image, meta, fixture = build(
            args.refine, target, level, profile, workload, images,
            toolchains.get(target), jobs=args.jobs)
        if runs and target not in FIRMWARE:
            oracle(image, meta, fixture, runners.get(target, "").split())
        sections, digest = image_sections(image)
        figure = {"sections": sections, "image_digest": digest}
        report_path = Path(f"{image}.json")
        report = json.loads(report_path.read_text())
        if "firmware" in report:
            figure["flash_used"] = report["firmware"]["flash_used"]
        if not keep_images:
            image.unlink(missing_ok=True)
            report_path.unlink(missing_ok=True)
        return target, key(level, profile, workload["name"]), figure

    failures = []
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for future in concurrent.futures.as_completed(
                [pool.submit(one, item) for item in work]):
            try:
                target, name, figure = future.result()
            except (Failure, subprocess.TimeoutExpired) as error:
                failures.append(str(error))
                continue
            result["targets"].setdefault(target, {})[name] = figure
    if not keep_images:
        try:
            images.rmdir()
        except OSError:
            pass
    for target in result["targets"]:
        result["targets"][target] = dict(sorted(result["targets"][target].items()))
    (out / "size.json").write_text(json.dumps(result, indent=1) + "\n")
    distinct = len({f["image_digest"] for t in result["targets"].values()
                    for f in t.values()})
    print(f"measured {sum(map(len, result['targets'].values()))} of {len(work)}"
          f" configurations, {distinct} distinct images; {out / 'size.json'}")
    for failure in failures:
        print("FAILED " + failure, file=sys.stderr)
    return 1 if failures else 0


# --- the runner table -------------------------------------------------------

def runner_rows(given) -> dict[tuple[str, str], dict]:
    """{(target, level): row} from runners.json, every level the compiler
    GIVES with a row and no row naming a level it does not give."""
    table = json.loads((MEASURE / "runners.json").read_text())
    require(table.get("schema") == 1, "unknown runners.json schema")
    rows, problems = {}, []
    for target, levels in given.items():
        entry = table["targets"].get(target)
        if entry is None:
            problems.append(f"{target} has no row")
            continue
        for named in entry.get("levels", {}):
            if named not in levels:
                problems.append(f"{target} names {named}, which refine does not give")
        for level in levels:
            row = {k: v for k, v in entry.items() if k != "levels"}
            row.update(entry.get("levels", {}).get(level, {}))
            if not row.get("classes"):
                problems.append(f"{target} {level} has no class")
            rows[(target, level)] = row
    for target in table["targets"]:
        if target not in given:
            problems.append(f"the table names {target}, which refine does not emit")
    require(not problems, "compiler/tests/measure/runners.json disagrees with"
            " refine targets --json: " + "; ".join(problems))
    return rows


def runners(args) -> int:
    rows = runner_rows(targets(args.refine))
    for (target, level), row in rows.items():
        print(f"{target:15} {level:22} {', '.join(row['classes']):22}"
              f" {row.get('runner') or '-'}")
    return 0


# --- wall time --------------------------------------------------------------

def runner_class() -> dict:
    """What a wall figure was measured on: the job's runner label, the
    processor's model and the runner image, as GitHub names them."""
    if sys.platform == "darwin":
        model = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                               capture_output=True, text=True).stdout.strip()
    else:
        lines = Path("/proc/cpuinfo").read_text().splitlines()
        model = next((line.split(":", 1)[1].strip() for line in lines
                      if line.startswith("model name")), None)
        if model is None:
            #  An arm64 kernel names no model; its implementer and part do.
            fields = {line.split(":", 1)[0].strip(): line.split(":", 1)[1].strip()
                      for line in lines if ":" in line}
            model = ("implementer %s part %s" % (fields.get("CPU implementer", "?"),
                                                 fields.get("CPU part", "?")))
    return {"label": os.environ.get("LANDIN_RUNNER_LABEL", "local"),
            "processor": model,
            "image": " ".join(filter(None, (os.environ.get("ImageOS"),
                                            os.environ.get("ImageVersion"))))
            or "local"}


def timing_input(workload: dict, where: Path) -> Path | None:
    """The standard input a timing run reads, made once."""
    repeat = workload["timing"].get("stdin_repeat")
    if not repeat:
        return None
    fixture = ROOT / "compiler/tests/fixtures" / workload["fixture"]
    meta = fixture_meta.read(fixture)
    made = where / f"{workload['name']}.stdin"
    if not made.exists():
        made.write_bytes((fixture / meta["stdin"]).read_bytes() * repeat)
    return made


def timed_run(image: Path, workload: dict, stdin: Path | None, scratch: Path):
    """One timing run of a fresh copy of IMAGE: (seconds, output digest)."""
    fixture = ROOT / "compiler/tests/fixtures" / workload["fixture"]
    fresh = Path(tempfile.mkdtemp(dir=scratch)) / image.name
    shutil.copy2(image, fresh)
    meta = fixture_meta.read(fixture)
    arguments = workload["timing"].get("args")
    if arguments is None:
        arguments = meta.program_arguments(fixture)
    with (open(stdin, "rb") if stdin else open(os.devnull, "rb")) as given:
        start = time.perf_counter()
        done = subprocess.run([str(fresh), *arguments], stdin=given,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              cwd=ROOT / "compiler/ada", timeout=600,
                              env={**os.environ, "LC_ALL": "C"})
        seconds = time.perf_counter() - start
    shutil.rmtree(fresh.parent)
    require(done.returncode == meta.status,
            f"{image.name} returned {done.returncode} in its timing run,"
            f" expected {meta.status}: {done.stderr[-500:]!r}")
    return seconds, hashlib.sha256(done.stdout).hexdigest()


def checkout_of(refine) -> Path | None:
    """The checkout a built REFINE lies in, holding its fixtures and its
    library, or None for a refine installed elsewhere."""
    for place in Path(refine).resolve().parents:
        if (place / "compiler/tests/fixtures").is_dir() and (place / "core").is_dir():
            return place
    return None


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return (ordered[middle] if len(ordered) % 2
            else (ordered[middle - 1] + ordered[middle]) / 2)


def measure_time(args) -> int:
    """Paired wall time: each configuration's image from the candidate's
    compiler and from the base's, built here and run interleaved, fresh
    copies each run, on one processor."""
    given = targets(args.refine)
    rows = runner_rows(given)
    target = args.target
    require(target in given and target in HOSTED, f"{target}: not a hosted target")
    sets = workloads()
    out = Path(args.output).resolve()
    for side in ("candidate", "base"):
        (out / side).mkdir(parents=True, exist_ok=True)
    scratch = out / "runs"
    scratch.mkdir(exist_ok=True)
    work = []
    for level, features in given[target].items():
        if "wall" not in rows[(target, level)]["classes"]:
            continue
        lacking = host_lacks(features)
        require(not lacking, f"{target} {level}'s runner row says wall, and this"
                f" processor lacks {', '.join(lacking)}")
        for profile in PROFILES:
            for workload in sets["hosted"]:
                if workload["name"] not in args.skip:
                    work.append((level, profile, workload))
    work = shard_of(work, args.shard)

    #  Each side builds the workload from its own checkout's fixture, with
    #  its own library: across a breaking window the base's library lacks
    #  what the candidate's fixtures name, and the candidate's has dropped
    #  what the base's name, so a program pairs with its own tree.
    base_root = args.base_checkout or checkout_of(args.base_refine)
    require(base_root is not None, f"{args.base_refine} lies in no checkout, so"
            " neither its fixtures nor its library are known: name the base"
            " commit's tree with --base-checkout DIR")
    base_library = args.base_checkout
    #  A workload this candidate adds has no fixture in the base's tree, so
    #  no pair to time: it is named as new, and timed from the next commit.
    added = sorted({w["name"] for _, _, w in work
                    if not (base_root / "compiler/tests/fixtures"
                            / w["fixture"]).is_dir()})
    #  Each side's runs must print one result, every configuration of the
    #  workload alike, which shows that each did its whole work.  The two
    #  sides may differ: a library change that rounds one figure otherwise
    #  changes what the workload prints without changing its work, and the
    #  pair is timed all the same, its two results named in time.json.
    figures, outputs = {}, {"candidate": {}, "base": {}}
    for level, profile, workload in work:
        if workload["name"] in added:
            figures[key(level, profile, workload["name"])] = {"new": True}
    for name in added:
        print(f"  {name}: new, the base's tree has no fixture for it, so it"
              " has no pair to time", flush=True)
    work = [item for item in work if item[2]["name"] not in added]

    def built(item):
        level, profile, workload = item
        pair = []
        for side, refine, root in (("candidate", args.refine, ROOT),
                                   ("base", args.base_refine, base_root)):
            image, _, _ = build(refine, target, level, profile, workload,
                                out / side, None, root=root,
                                library=base_library if side == "base" else None,
                                library_option="--base-checkout DIR")
            pair.append((image, image_sections(image)[1]))
        return item, pair

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        images = list(pool.map(built, work))
    #  One timing per distinct pair of images; the others cite it.
    distinct: dict[tuple[str, str, str], list] = {}
    for (level, profile, workload), pair in images:
        identity = (workload["name"], pair[0][1], pair[1][1])
        distinct.setdefault(identity, []).append(((level, profile, workload), pair))
    print(f"{len(work)} configurations, {len(distinct)} distinct image pairs,"
          f" {args.samples} interleaved runs of each side", flush=True)
    tolerance = wall_tolerance()

    def timed(pair, workload, stdin, count):
        samples = {"candidate": [], "base": []}
        #  Each image runs once untimed first.  macOS vets a newly linked
        #  program on its first launch, and that run took 1.85 s of a
        #  workload whose others took 0.2 to 0.36: judged on one sample, it
        #  failed an image four times faster than its base as 1.88 slower.
        for at in (0, 1):
            timed_run(pair[at][0], workload, stdin, scratch)
        for index in range(count):
            #  A candidate already past twice the tolerance after one
            #  interleaved sample of each is judged on it: a gross slowdown
            #  is a verdict at once, not a job that runs out its time.
            if (index == 1 and tolerance is not None
                    and samples["candidate"][0]
                    > samples["base"][0] * (1 + 2 * tolerance)):
                break
            order = (("candidate", 0), ("base", 1)) if index % 2 == 0 else (
                ("base", 1), ("candidate", 0))
            for side, at in order:
                seconds, digest = timed_run(pair[at][0], workload, stdin, scratch)
                samples[side].append(seconds)
                first = outputs[side].setdefault(workload["name"], digest)
                require(digest == first, f"{pair[at][0].name}'s timing output"
                        f" differs from the other {side} configurations'")
        return pair_figure(samples)

    timed_pairs = []
    for identity, members in distinct.items():
        (level, profile, workload), pair = members[0]
        first_key = key(level, profile, workload["name"])
        #  A candidate image byte for byte the base's cannot be slower or
        #  faster: timing it measures only the runner, which once judged an
        #  image against itself 2.04 times slower on one sample.
        if pair[0][1] == pair[1][1]:
            figures[first_key] = {"identical": True}
            print(f"  {first_key}: the base's image, not timed"
                  + (f", {len(members) - 1} more the same" if len(members) > 1 else ""),
                  flush=True)
            for (other_level, other_profile, _), _ in members[1:]:
                figures[key(other_level, other_profile, workload["name"])] = {
                    "same_as": first_key}
            continue
        stdin = timing_input(workload, out)
        started = time.monotonic()
        figure = timed(pair, workload, stdin, args.samples)
        #  What a retry at three times the samples may take, which the
        #  job's deadline must leave room for.
        seconds = 3 * (time.monotonic() - started)
        #  A pair past the tolerance is timed again, three times as often,
        #  and judged on that: a slowdown survives it, one noisy draw of a
        #  hosted runner does not (the second A/A run's 1.085).  This is
        #  the pair's first attempt, as it was before the retries (D4380).
        if (tolerance is not None and 1 + tolerance < figure["ratio"]
                and figure["samples"] == args.samples):
            first = figure
            started = time.monotonic()
            figure = timed(pair, workload, stdin, 3 * args.samples)
            seconds = time.monotonic() - started
            figure["first"] = {k: first[k] for k in FIGURE_FIELDS}
        candidate, base = figure["candidate"], figure["base"]
        figures[first_key] = figure
        timed_pairs.append((first_key, level, pair, workload, stdin, seconds))
        print(f"  {first_key}: {candidate:.4f} s against {base:.4f} s,"
              f" ratio {figure['ratio']}, spread {figure['spread']:.2%}"
              + (f", {len(members) - 1} more the same" if len(members) > 1 else ""),
              flush=True)
        for (other_level, other_profile, _), _ in members[1:]:
            figures[key(other_level, other_profile, workload["name"])] = {
                "same_as": first_key}

    #  Each pair still past the tolerance once every pair has been timed
    #  (D4380-D4382): retried on fresh interleaves where the gate
    #  allows it, its base held to its own earlier timing, and counted
    #  where the runner can count, so that the runner's noise and code
    #  placement are told apart from a slower candidate.
    ratios = [f["ratio"] for f in figures.values() if "ratio" in f]
    deadline, counted = args.deadline, 0
    #  The run's MAX_COUNTED is shared among its shards.
    most_counted = -(-MAX_COUNTED // args.shard[1])
    for first_key, level, pair, workload, stdin, seconds in timed_pairs:
        figure = figures[first_key]
        if tolerance is None or figure["ratio"] <= 1 + tolerance:
            continue
        figure = retry_pair(
            target, first_key, figure, tolerance, median(ratios),
            lambda: timed(pair, workload, stdin, 3 * args.samples),
            deadline=deadline, estimate=seconds)
        if figure["ratio"] > 1 + tolerance and counted >= most_counted:
            figure["uncounted"] = (f"{most_counted} pairs were counted already;"
                                   " so many pairs over the tolerance are not placement")
        elif figure["ratio"] > 1 + tolerance:
            counted += 1
            figure.update(count_pair(target, level, pair, workload, stdin,
                                     out / "counts" / first_key.replace("/", "-"),
                                     deadline))
        figures[first_key] = figure
    changed = {name: {"base": outputs["base"][name], "candidate": digest}
               for name, digest in sorted(outputs["candidate"].items())
               if outputs["base"].get(name, digest) != digest}
    for name in changed:
        print(f"  {name}: prints another result than the base's, timed all the"
              " same; each side's runs agreed among themselves", flush=True)
    result = {"schema": 1, "class": "wall", "runner": runner_class(),
              "shard": list(args.shard),
              "outputs": outputs["candidate"], "changed_outputs": changed,
              "targets": {target: dict(sorted(figures.items()))}}
    (out / "time.json").write_text(json.dumps(result, indent=1) + "\n")
    print(f"wrote {out / 'time.json'}")
    return judge_time(result)


FIGURE_FIELDS = ("candidate", "base", "ratio", "samples", "spread", "base_spread")

#  A workload's seconds to time one pair where workloads.json gives no
#  `pair_seconds`: the median of those it gives.
DEFAULT_PAIR_SECONDS = 12.0


def shard_argument(text: str) -> tuple[int, int]:
    """K/N, the Kth of N shards, 1 <= K <= N."""
    try:
        index, count = (int(part) for part in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text}: a shard is K/N, such as 2/6") from None
    if not 1 <= index <= count:
        raise argparse.ArgumentTypeError(f"{text}: K must be 1 to N")
    return index, count


def shard_of(work: list, shard: tuple[int, int]) -> list:
    """The configurations of WORK that shard K of N times.

    A boards run's timing was its longest job, 85 to 155 minutes, once
    the library's workloads joined it: on x86-64 an hour and three quarters
    of it timing 342 pairs, 38 minutes building their 918 images.  So each
    target's `measure-time` runs as N jobs, each this one's Kth.  The unit
    dealt is a level's workload with every profile of it, so that a
    profile's image the same as another's in the unit is still timed once;
    no image of one level was the same as another level's in the runs
    measured.  Units go heaviest first to the least loaded shard, weighed
    by each workload's `pair_seconds` in workloads.json times its
    configurations, so the shards end together; the dealing depends on
    WORK alone, so every shard computes the same one.  Together the N
    shards are every configuration once (D5255)."""
    index, count = shard
    if count == 1:
        return work
    units: dict[tuple[str, str], list] = {}
    for item in work:
        units.setdefault((item[0], item[2]["name"]), []).append(item)

    def weight(unit):
        return sum(item[2]["timing"].get("pair_seconds", DEFAULT_PAIR_SECONDS)
                   for item in units[unit])

    loads, owner = [0.0] * count, {}
    for unit in sorted(units, key=lambda unit: (-weight(unit), unit)):
        least = min(range(count), key=lambda at: (loads[at], at))
        loads[least] += weight(unit)
        owner[unit] = least + 1
    chosen = [item for item in work if owner[(item[0], item[2]["name"])] == index]
    print(f"shard {index} of {count}: {len(chosen)} of {len(work)} configurations,"
          f" about {loads[index - 1] / 60:.0f} of {sum(loads) / 60:.0f} minutes"
          " of timing on linux-x86-64", flush=True)
    return chosen


def pair_figure(samples: dict) -> dict:
    """One timing of a pair: each side's median, their ratio, the sample
    count, and each side's spread about its median."""
    candidate, base = median(samples["candidate"]), median(samples["base"])
    return {"candidate": round(candidate, 6), "base": round(base, 6),
            "ratio": round(candidate / base, 4), "samples": len(samples["base"]),
            "spread": round((max(samples["candidate"]) - min(samples["candidate"]))
                            / candidate, 4),
            "base_spread": round((max(samples["base"]) - min(samples["base"])) / base, 4)}


def base_moved(figure: dict, tolerance: float, earlier: dict | None = None) -> str | None:
    """Why the base's own image moved in FIGURE, a timing of a pair, or
    None: its median against its EARLIER timing in this run (the pair's
    first timing, by default the one FIGURE keeps), or its own runs
    spread, by more than the tolerance.  The base is the commit before,
    its image the same bytes whenever it runs, so a base that moved is
    the runner moving (D4381): batch 5's k-nucleotide base took 1.07 to
    1.20 s where it had taken 0.63 s an hour before."""
    earlier = earlier if earlier is not None else figure.get("first")
    reasons = []
    if earlier and abs(figure["base"] / earlier["base"] - 1) > tolerance:
        reasons.append(f"the base's image took {figure['base']:.4f} s against"
                       f" {earlier['base']:.4f} s in its earlier timing")
    if figure.get("base_spread", 0) > tolerance:
        reasons.append(f"the base's own runs spread {figure['base_spread']:.2%}")
    return "; ".join(reasons) or None


def describe_pair(figure: dict, tolerance: float, earlier: dict | None = None) -> str:
    """A timing of a pair as the noise record and the log name it."""
    moved = base_moved(figure, tolerance, earlier)
    return (f"ratio {figure['ratio']} ({figure['candidate']:.4f} s against"
            f" {figure['base']:.4f} s, {figure['samples']} runs)"
            + (f", base moved: {moved}" if moved else ""))


def deadline_from(environ=None) -> float | None:
    """The job's deadline, seconds since the epoch, from
    LANDIN_MEASURE_DEADLINE, which the measure-time job sets from its
    start; None where it is unset, as on a developer's host."""
    environ = os.environ if environ is None else environ
    try:
        return float(environ["LANDIN_MEASURE_DEADLINE"])
    except (KeyError, ValueError):
        return None


def retry_pair(target: str, name: str, figure: dict, tolerance: float,
               run_median: float, attempt, deadline: float | None = None,
               estimate: float = 0.0, environ=None, clock=time.time,
               log=None) -> dict:
    """A pair past the tolerance, FIGURE its first attempt (the timing and
    the re-timing at three times the samples that came before the retries, D4380),
    timed again by ATTEMPT on a fresh interleave at most
    noise.retries_allowed() times, none that would end past DEADLINE, and
    recorded through scripts/noise.py.  Returns the pair's figure to
    judge: the last attempt's, keeping the first and each retry's.  The
    retry itself is D4395's, scripts/noise.py's."""
    import noise
    tried = []

    def attempts():
        if not tried:
            tried.append(figure)
            return figure
        result = attempt()
        tried.append(result)
        return result

    #  noise.retry times its first attempt itself and estimates a retry
    #  from it; the first attempt here was timed before, so its duration
    #  comes off the deadline instead.
    last = noise.retry(
        "measure-time", f"{target}/{name}", attempts,
        lambda result: result["ratio"] > 1 + tolerance,
        lambda result: describe_pair(result, tolerance,
                                     None if result is figure else figure.get("first", figure)),
        deadline=None if deadline is None else deadline - estimate,
        environ=environ, clock=clock, log=log)
    if last is figure:
        result = dict(figure)
    else:
        result = dict(last)
        result["first"] = {k: figure[k] for k in FIGURE_FIELDS if k in figure}
        if "first" in figure:
            result["first"]["first"] = figure["first"]
        result["retries"] = [{k: one[k] for k in FIGURE_FIELDS if k in one}
                             for one in tried[1:]]
    result["run_median"] = round(run_median, 4)
    if result["ratio"] > 1 + tolerance:
        moved = [base_moved(one, tolerance, None if one is figure else
                            figure.get("first", figure)) for one in tried]
        if any(moved):
            result["base_moved"] = "; ".join(filter(None, moved))
    return result


#  The pairs one run counts at most: placement moves a pair or two, and a
#  run with more past the tolerance is a slower candidate or a runner
#  gone wrong, whose counts would cost the job's limit.
MAX_COUNTED = 4


#  What counts a hosted image's instructions on this runner, or why
#  nothing does: QEMU's user emulation with the repository's plugin
#  (scripts/measure_count.py), which has no form for a Mach-O program.
NO_COUNTER = {
    "darwin-arm64": "QEMU has no user emulation of macOS, and the hosted"
                    " runner gives no program its processor's counters",
}


def instruction_counter(target: str) -> str | None:
    """None where TARGET's images can be counted here, or why not."""
    import measure_count
    if target in NO_COUNTER:
        return NO_COUNTER[target]
    if target not in measure_count.USER_MODE:
        return f"no instruction counter for {target} images"
    qemu = measure_count.USER_MODE[target][1]
    if shutil.which(qemu) is None:
        return (f"no {qemu} on PATH; the measure-time job installs the pinned"
                " one only where the nix-packages cache holds it")
    return None


def count_pair(target: str, level: str, pair, workload: dict, stdin,
               work: Path, deadline: float | None = None, counter=None,
               clock=time.time) -> dict:
    """Both images of a pair counted at the timing run's own arguments and
    input: {"placement": {...}} when they execute the same instructions,
    so that only code placement moved the time (D4382: arm64's pidigits
    at 1.40, 110,288,912 instructions both sides); {"instructions": {...}}
    when they differ; {"uncounted": WHY} where nothing counts here."""
    import measure_count
    why = instruction_counter(target) if counter is None else None
    if why:
        return {"uncounted": why}
    if deadline is not None and clock() >= deadline:
        return {"uncounted": "no time left before the job's limit"}
    counter = counter or measure_count.count
    fixture = ROOT / "compiler/tests/fixtures" / workload["fixture"]
    arguments = workload["timing"].get("args")
    if arguments is None:
        arguments = fixture_meta.read(fixture).program_arguments(fixture)
    counts = {}
    try:
        for side, at in (("candidate", 0), ("base", 1)):
            place = work / side
            place.mkdir(parents=True, exist_ok=True)
            counts[side] = counter(target, level, pair[at][0], arguments, stdin,
                                   work=place)["instructions"]
    except (measure_count.Failure, Failure, subprocess.SubprocessError, OSError) as error:
        return {"uncounted": f"the count failed: {error}"}
    if counts["candidate"] == counts["base"]:
        return {"placement": {"instructions": counts["base"]}}
    return {"instructions": counts}


def wall_tolerance() -> float | None:
    """This runner's wall tolerance from the noise study, or None."""
    noise = MEASURE / "noise" / "wall.json"
    if not noise.exists():
        return None
    return json.loads(noise.read_text())["tolerance"].get(runner_class()["label"])


def judge_time(result: dict) -> int:
    """Hold each ratio to the class's tolerance from its noise study, or
    report alone while the class has none."""
    noise = MEASURE / "noise" / "wall.json"
    tolerance = None
    if noise.exists():
        tolerance = json.loads(noise.read_text())["tolerance"].get(
            result["runner"]["label"])
    slower, placed = [], []
    for target, figures in result["targets"].items():
        for name, figure in figures.items():
            if "ratio" in figure and tolerance is not None and (
                    figure["ratio"] > 1 + tolerance):
                line = (f"{target} {name}: {figure['candidate']:.4f} s against"
                        f" the base's {figure['base']:.4f} s,"
                        f" ratio {figure['ratio']}"
                        + (f" (run median {figure['run_median']})"
                           if "run_median" in figure else "")
                        + (f", after {len(figure['retries'])} retries"
                           if figure.get("retries") else ""))
                if "placement" in figure:
                    #  The same instructions on both sides: only where the
                    #  code lies moved the time, which no change to the
                    #  emitted code is judged by (D4382).
                    placed.append(line + f"; both images execute"
                                  f" {figure['placement']['instructions']:,}"
                                  " instructions, so code placement moved it")
                    continue
                if "instructions" in figure:
                    line += (f"; the candidate executes"
                             f" {figure['instructions']['candidate']:,} instructions"
                             f" and the base {figure['instructions']['base']:,}")
                elif "uncounted" in figure:
                    line += f"; not counted: {figure['uncounted']}"
                if figure.get("base_moved"):
                    #  The runner's noise, named apart from a slower
                    #  candidate; still a failure, since nothing shows the
                    #  candidate was not slower too.
                    slower.append("NOISE " + line + "; the runner moved: "
                                  + figure["base_moved"])
                else:
                    slower.append("SLOWER " + line)
    ratios = [f["ratio"] for t in result["targets"].values()
              for f in t.values() if "ratio" in f]
    identical = sum(1 for t in result["targets"].values()
                    for f in t.values() if f.get("identical"))
    added = sum(1 for t in result["targets"].values()
                for f in t.values() if f.get("new"))
    print(f"wall: {len(ratios)} timed pairs"
          + (f", ratio median {median(ratios):.4f}, range {min(ratios):.4f}"
             f" to {max(ratios):.4f}" if ratios else "")
          + f", {identical} the base's own images"
          + (f", {added} new with no base to pair" if added else "")
          + "; tolerance "
          + (f"{tolerance:.2%}" if tolerance is not None else
             "not yet set by a noise study, so nothing fails"))
    for line in placed:
        print("PLACEMENT " + line)
    for line in slower:
        print(line)
    return 1 if slower else 0



# --- instruction counts -----------------------------------------------------

def counted_rv64(args, given, sets) -> dict:
    import measure_count
    out = Path(args.output).resolve() / "rv64"
    out.mkdir(parents=True, exist_ok=True)
    work = [(level, profile, workload) for level in given["linux-rv64"]
            for profile in PROFILES for workload in sets["hosted"]]

    def one(item):
        level, profile, workload = item
        image, meta, fixture = build(args.refine, "linux-rv64", level, profile,
                                     workload, out, None, jobs=args.jobs)
        stdin = (fixture / meta["stdin"]) if "stdin" in meta else None
        place = out / "runs" / image.name
        place.mkdir(parents=True, exist_ok=True)
        result = measure_count.count("linux-rv64", level, image,
                                     meta.program_arguments(fixture), stdin, work=place)
        require(result["status"] == meta.status, f"{image.name} returned"
                f" {result['status']} under the counter, expected {meta.status}")
        return key(level, profile, workload["name"]), result["instructions"]

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        return dict(sorted(pool.map(one, work)))


def counted_cortex(args, sets) -> dict:
    sys.path.insert(0, str(ROOT / "environments/cortex-m"))
    from backend import LEVELS  # noqa: E402
    import backend_corpus  # noqa: E402
    levels = [level for level, row in LEVELS.items() if row.get("arch") != "rv32"]
    workloads = sets["firmware"]
    programs = [ROOT / "compiler/tests/fixtures" / one["fixture"] / "main.ldn"
                for one in workloads]
    names = dict(zip(backend_corpus.program_names(programs),
                     (one["name"] for one in workloads)))
    results = backend_corpus.observe(Path(args.output).resolve() / "cortex", args.tools,
                                     args.refine, programs, list(PROFILES), levels)
    found = {}
    for result in results:
        require(result.get("instructions") is not None,
                f"no count for {result['name']} at {result['level']}")
        name = names.get(result["name"], result["name"])
        found[key(result["level"], (result["optimize"], result["specialize"]), name)] = (
            result["instructions"])
    return dict(sorted(found.items()))


def measure_instructions(args) -> int:
    """Every configuration the runner table counts on TARGET, at its
    fixture's own arguments: the count is exact, so no large input is
    needed, and it is compared with the base's baselines exactly."""
    sets = {name: ([one for one in value if one["name"] not in args.skip]
                   if isinstance(value, list) else value)
            for name, value in workloads().items()}
    given = targets(args.refine)
    if args.target == "linux-rv64":
        figures = counted_rv64(args, given, sets)
    else:
        require(args.target == "cortex-m0", "only linux-rv64 and cortex-m0 are"
                " counted under emulation (docs/measurement.md, Runners)")
        require(args.tools is not None, "--tools names the Cortex-M lanes' tool root")
        import measure_count
        measure_count.nixos_route()  # the lanes' Debian tools, as they run them
        figures = counted_cortex(args, sets)
    result = {"schema": 1, "class": "instructions",
              "targets": {args.target: {name: {"instructions": value}
                                        for name, value in figures.items()}}}
    path = Path(args.output) / "instructions.json"
    path.write_text(json.dumps(result, indent=1) + "\n")
    print(f"counted {len(figures)} configurations; {path}")
    return 0



# --- baselines --------------------------------------------------------------

def baseline_path(target: str, kind: str = "size") -> Path:
    return BASELINES / f"{target}.{kind}.json"


def read_baseline(target: str, rev: str | None, kind: str = "size") -> dict:
    path = baseline_path(target, kind)
    if rev is None:
        return json.loads(path.read_text()) if path.exists() else {}
    shown = subprocess.run(
        ["git", "show", f"{rev}:{path.relative_to(ROOT).as_posix()}"],
        cwd=ROOT, capture_output=True, text=True)
    return json.loads(shown.stdout) if shown.returncode == 0 else {}


def default_base() -> str:
    base = merge_base()
    present = subprocess.run(["git", "cat-file", "-e", base + "^{commit}"],
                             cwd=ROOT, capture_output=True)
    require(present.returncode == 0, f"the base commit {base} is not in this"
            " checkout, whose history is too shallow to compare with it;"
            " check out with fetch-depth: 0, or name --base")
    return base


def merge_base() -> str:
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()
    main = subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/main"],
                          cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if not main or main == head:
        return "HEAD^"
    return subprocess.run(["git", "merge-base", "HEAD", "origin/main"], cwd=ROOT,
                          check=True, capture_output=True, text=True).stdout.strip()


def field(kind: str) -> str:
    """The figure a baseline entry of KIND holds."""
    return "sections" if kind == "size" else "instructions"


def total(value) -> int:
    return sum(value.values()) if isinstance(value, dict) else value


def measurements_file(given: str) -> Path:
    """GIVEN, a size.json or instructions.json, or the --output directory
    of `size` or `instructions` holding exactly one of them."""
    path = Path(given)
    if path.is_dir():
        found = [path / name for name in ("size.json", "instructions.json")
                 if (path / name).is_file()]
        require(len(found) == 1, f"{path} holds {'both' if found else 'neither'} of"
                " size.json and instructions.json; name the file")
        return found[0]
    require(path.is_file(), f"no measurements at {path}: name the size.json or"
            " instructions.json that `size` or `instructions` wrote, or its directory")
    return path


def compare(args) -> int:
    measured = json.loads(measurements_file(args.measurements).read_text())
    kind = measured.get("class", "size")
    named = field(kind)
    base = args.base or default_base()
    if not args.base:
        print(f"base: {base}, "
              + ("HEAD^, since HEAD is origin/main" if base == "HEAD^" else
                 "the merge base of HEAD and this checkout's origin/main")
              + "; --base REV names another")
    undeclared, declared, missing, moved = {}, {}, [], []
    for target, figures in measured["targets"].items():
        environment = measured.get("environments", {}).get(target)
        before = read_baseline(target, base, kind)
        after = read_baseline(target, None, kind)
        old = before.get("entries", {})
        new = after.get("entries", {})
        if before and before.get("environment") != environment:
            moved.append(f"{target}: baseline linked by {before.get('environment')},"
                         f" measured with {environment}")
        for name, figure in figures.items():
            group = f"{target} {name.rsplit('/', 1)[0]}"
            if name not in old:
                if new.get(name, {}).get(named) == figure[named]:
                    declared.setdefault(group, []).append((name, None, figure))
                else:
                    missing.append(f"{target} {name}")
                continue
            if old[name][named] == figure[named]:
                continue
            bucket = (declared if new.get(name, {}).get(named)
                      == figure[named] else undeclared)
            bucket.setdefault(group, []).append((name, old[name], figure))
    for title, groups in (("declared by the candidate's baselines", declared),
                          ("UNDECLARED", undeclared)):
        if groups:
            print(f"{title}: {sum(map(len, groups.values()))} keys")
            for group, rows in sorted(groups.items()):
                a = sum(total(o[named]) for _, o, _ in rows if o)
                b = sum(total(f[named]) for _, o, f in rows if o)
                print(f"  {group}: {len(rows)} workloads, total {a} -> {b} ({b - a:+d})")
                if args.verbose:
                    for name, o, f in rows:
                        print("    " + name.rsplit("/", 1)[1] + ": "
                              + ("new" if not o else describe(o[named], f[named])
                                 if kind == "size" else
                                 f"{o[named]} -> {f[named]} ({f[named] - o[named]:+d})"))
    if moved:
        print("the linker moved since the base's baselines (a differing figure"
              " needs recording, as a compiler change does):")
        for line in moved:
            print("  " + line)
    if missing:
        print(f"UNRECORDED: {len(missing)} keys have no baseline, such as {missing[0]}")
    count = sum(map(len, measured["targets"].values()))
    bad = sum(map(len, undeclared.values()))
    print(f"compared {count} configurations' {kind} with {base}:"
          f" {bad} undeclared, {len(missing)} unrecorded")
    if args.report:
        moves = {"class": kind,
                 "undeclared": sorted(f"{group.split(' ', 1)[0]} {name}"
                                      for group, rows in undeclared.items()
                                      for name, _, _ in rows),
                 "unrecorded": sorted(missing)}
        report_moves(measurements_file(args.measurements).parent / MOVES, moves,
                     "scripts/measure.py record --from-run RUN")
    if bad or missing:
        print("a deliberate change is declared by recording it: scripts/measure.py"
              " record DIR/FILE.json, or record --from-run RUN for a gate run's"
              " figures, and the commit message says why", file=sys.stderr)
        return 0 if args.report else 1
    return 0


#  What a reporting comparison found no baseline records, beside the
#  figures, so the run's artifact carries it to the aggregate (D2854).
MOVES = "moves.json"


def report_moves(path: Path, moves: dict, how: str) -> None:
    """Write MOVES to PATH and, on a runner, into the step's summary: a
    branch's comparison reports a figure no baseline records and passes,
    and the commit that records it reuses the run (docs/measurement.md)."""
    path.write_text(json.dumps(moves, indent=1) + "\n")
    count = len(moves["undeclared"]) + len(moves["unrecorded"])
    if not count:
        return
    print(f"REPORTED, not failed: {count} {moves['class']} figures no baseline"
          f" records; a commit recording them ({how}) reuses this run's pass,"
          " and main refuses the tree until one does")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(f"## {count} {moves['class']} figures no baseline records\n\n"
                         f"Reported, not failed, on a branch. `{how}` records them;"
                         " that commit, recording nothing else, reuses this run's"
                         " pass, and main refuses the tree until one does.\n\n")
            for name in moves["undeclared"][:40] + moves["unrecorded"][:40]:
                stream.write(f"- `{name}`\n")
            stream.write("\n")


def describe(old: dict, new: dict) -> str:
    parts = []
    for name in sorted(set(old) | set(new)):
        a, b = old.get(name, 0), new.get(name, 0)
        if a != b:
            parts.append(f"{name} {a} -> {b} ({b - a:+d})")
    total_a, total_b = sum(old.values()), sum(new.values())
    return f"total {total_a} -> {total_b} ({total_b - total_a:+d}); " + ", ".join(parts)


def from_run(run: str) -> list[Path]:
    """The size.json files a gate run's measure artifacts hold."""
    where = Path(tempfile.mkdtemp(prefix="measure-run-"))
    subprocess.run(["gh", "run", "download", run, "--pattern", "measure-*",
                    "--dir", str(where)], check=True, cwd=ROOT)
    found = sorted(list(where.rglob("size.json")) + list(where.rglob("instructions.json")))
    require(found, f"run {run} has no measure-* artifact with figures")
    return found


def record(args) -> int:
    sources = ([Path(args.measurements)] if args.measurements else []) + (
        from_run(args.from_run) if args.from_run else [])
    require(sources, "name a size.json or --from-run RUN")
    BASELINES.mkdir(parents=True, exist_ok=True)
    wanted = set(args.key)
    written = 0
    for source in sources:
        measured = json.loads(source.read_text())
        kind = measured.get("class", "size")
        if kind not in ("size", "instructions"):
            continue  # a wall figure is a trend, compared in pairs, not recorded
        named = field(kind)
        for target, figures in measured["targets"].items():
            if args.target and target not in args.target:
                continue
            current = read_baseline(target, None, kind) or {
                "schema": 1, "target": target, "entries": {}}
            if not wanted or any(f"{target} {name}" in wanted for name in figures):
                current["environment"] = measured.get("environments", {}).get(target)
            if not wanted:
                #  A whole record is the target's whole baseline: a key no
                #  workload measures any more goes with it.
                current["entries"] = {}
            for name, figure in figures.items():
                if wanted and f"{target} {name}" not in wanted:
                    continue
                current["entries"][name] = {named: figure[named]}
                written += 1
            current["entries"] = dict(sorted(current["entries"].items()))
            baseline_path(target, kind).write_text(json.dumps(current, indent=1) + "\n")
    print(f"recorded {written} keys under {BASELINES.relative_to(ROOT)}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("\n\n", 1)[1])
    commands = parser.add_subparsers(dest="command", required=True)
    size = commands.add_parser("size", help="measure section sizes")
    import lane_refine  # the --refine every lane takes
    lane_refine.argument(size)
    size.add_argument("--target", action="append", required=True)
    size.add_argument("--output", required=True,
                      help="directory for size.json; measured images are removed"
                           " once measured unless --keep-images is given")
    size.add_argument("--keep-images", action="store_true",
                      help="keep the built images under DIR/images after measuring"
                           " them (about 3 GB for all targets)")
    size.add_argument("--environment", required=True,
                      help="the linking environment's name, kept with the figures "
                      "beside the linker's version: the gate passes nix on "
                      "Linux and macos-26 on Darwin")
    size.add_argument("--toolchain", action="append", default=[],
                      metavar="TARGET=DRIVER")
    size.add_argument("--runner", action="append", default=[],
                      metavar="TARGET=COMMAND",
                      help="run TARGET's images through COMMAND to check"
                      " their oracle; the host's own target needs ''")
    size.add_argument("--host", default=None,
                      help="the target this host runs natively, whose images"
                      " are run against their oracle at every level the"
                      " processor has")
    size.add_argument("--skip", action="append", default=[])
    size.add_argument("--jobs", type=int, default=default_jobs(),
                      help="parallel workers (default: min(processors, memory / 2 GiB))")
    size.set_defaults(run=measure_size)
    against = commands.add_parser("compare", help="hold measurements to baselines")
    against.add_argument("measurements",
                         help="a size.json or instructions.json, or the directory"
                              " `size` or `instructions` wrote it to")
    against.add_argument("--base", metavar="REV",
                         help="the commit whose baselines the measurements are"
                              " held to (default: HEAD's merge base with"
                              " origin/main, or HEAD^ when HEAD is origin/main)")
    against.add_argument("--verbose", action="store_true",
                         help="each key's sections, not only its group's total")
    against.add_argument("--report", action="store_true",
                         help="a branch's comparison: write what no baseline"
                         " records to moves.json beside the figures and into"
                         " the step summary, and pass; the gate gives it on"
                         " every event but main's (docs/measurement.md)")
    against.set_defaults(run=compare)
    keep = commands.add_parser("record", help="write measurements as baselines")
    keep.add_argument("measurements", nargs="?")
    keep.add_argument("--from-run", metavar="RUN",
                      help="take the figures from a gate run's artifacts")
    keep.add_argument("--target", action="append", default=[],
                      help="record only this target's figures; repeat for more")
    keep.add_argument("--key", action="append", default=[],
                      metavar="'TARGET KEY'")
    keep.set_defaults(run=record)
    count = commands.add_parser("instructions", help="count every configuration"
                                " under its lane's emulator")
    lane_refine.argument(count)
    count.add_argument("--target", required=True, help="linux-rv64 or cortex-m0")
    count.add_argument("--output", required=True)
    count.add_argument("--tools", type=Path,
                       help="cortex-m0: the lanes' tool root (environments/cortex-m/setup.py)")
    count.add_argument("--skip", action="append", default=[],
                       help="a workload not to count; repeat for more")
    count.add_argument("--jobs", type=int, default=default_jobs(),
                       help="parallel workers (default: min(processors, memory / 2 GiB))")
    count.set_defaults(run=measure_instructions)
    import measure_count
    measure_count.add_commands(commands)
    base = commands.add_parser("base", help="print the commit a candidate is"
                               " compared with")
    base.set_defaults(run=lambda args: print(default_base()) or 0)
    table = commands.add_parser("runners", help="the runner table, checked")
    lane_refine.argument(table)
    table.set_defaults(run=runners)
    wall = commands.add_parser("time", help="paired wall time on this runner")
    lane_refine.argument(wall)
    wall.add_argument("--base-refine", type=Path, required=True,
                      help="the base commit's compiler")
    wall.add_argument("--base-checkout", type=Path, metavar="DIR",
                      help="the base commit's tree, whose fixtures the base"
                      " builds and whose library it is given; by default the"
                      " checkout --base-refine lies in")
    wall.add_argument("--target", required=True, help="this host's target")
    wall.add_argument("--output", required=True)
    wall.add_argument("--samples", type=int, default=5)
    wall.add_argument("--skip", action="append", default=[])
    wall.add_argument("--shard", type=shard_argument, default=(1, 1), metavar="K/N",
                      help="time only the Kth of N shards of the configurations,"
                      " as each of a target's measure-time jobs does; together the"
                      " N shards are every configuration (default 1/1, all)")
    wall.add_argument("--jobs", type=int, default=default_jobs(),
                      help="parallel workers (default: min(processors, memory / 2 GiB))")
    wall.add_argument("--deadline", type=float, default=deadline_from(),
                      metavar="EPOCH",
                      help="no retry of a pair past the tolerance that would"
                      " end after EPOCH, seconds since the epoch; by default"
                      " LANDIN_MEASURE_DEADLINE, which the measure-time job"
                      " sets from its own start and limit")
    wall.set_defaults(run=measure_time)
    import measure_count
    args = measure_count.parse(parser, argv)
    if args.command in ("size", "instructions", "time"):
        #  A measurement builds and runs every workload: one of the host's
        #  heavy-job slots (host_slots.py).
        import host_slots
        host_slots.hold()
    try:
        return args.run(args)
    except Failure as error:
        print(f"measure.py: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
