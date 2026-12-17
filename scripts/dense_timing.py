#!/usr/bin/env python3
"""Time numeric/dense's f64 matrix product at n=1000 against OpenBLAS's.

compiler/tests/dense/README.md describes the method this carries out.
refine builds compiler/tests/dense/timing.ldn at `--optimize speed`; the C
compiler builds compiler/tests/dense/timing.c against the OpenBLAS of the
pinned nixpkgs, which `nix build --inputs-from .` fetches unless --openblas
names one.  Both multiply the same two 1000 by 1000 matrices laid out by
columns and print the product's checksum, which must agree, and the
nanoseconds the product alone took on the monotonic clock.  The two run
interleaved, --runs times each, pinned to one core with OpenBLAS held to
one thread, and the report gives each one's median, its rate and the
multiple of OpenBLAS's time.

    dense_timing.py --refine PATH --core 15 --output DIR [--level LEVEL]
                    [--option NAME=VALUE ...]

--level builds timing.ldn at an x86-64 level, such as x86-64-v3, whose
vector registers hold wider arrays (D4560), so the product's kernel keeps
32-byte arrays of sums; OpenBLAS chooses its own kernel at run time either
way.  --option overrides a build option for timing.ldn, as refine's does:
`library_kernels=false` times the product's scalar kernel.  Both are
recorded in results.json.

It writes DIR/results.json and prints the report.  Run it inside the
pinned environment, whose assembler and linker refine uses, alone on its
host, since it measures time.  Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import lane_refine  # noqa: E402
DENSE = ROOT / "compiler/tests/dense"
SIZE = 1000
LINE = re.compile(r"^checksum (-?\d+) nanoseconds (\d+)$")
CORE_LOAD_THRESHOLD = 0.10
CORE_SAMPLE_SECONDS = 0.25


class Failure(Exception):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Failure(message)


def parse_cpu_list(text: str) -> list[int]:
    """Parse a Linux sysfs CPU list such as '0,16' or '0-3,8' into sorted ints."""
    cpus = []
    for part in text.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            cpus.extend(range(int(start), int(end) + 1))
        else:
            cpus.append(int(part))
    return sorted(set(cpus))


def core_siblings(core: int,
                  sysfs: Path = Path("/sys/devices/system/cpu")) -> list[int]:
    """CORE and any SMT siblings sharing its physical core on Linux."""
    path = sysfs / f"cpu{core}/topology/thread_siblings_list"
    try:
        siblings = parse_cpu_list(path.read_text())
    except (OSError, ValueError):
        return [core]
    return sorted(set([core, *siblings]))


def read_proc_stat(path: Path = Path("/proc/stat")) -> dict[int, tuple[int, int]]:
    """Per-CPU (busy_ticks, total_ticks) from /proc/stat, or {} if unavailable."""
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return {}
    found: dict[int, tuple[int, int]] = {}
    for line in lines:
        if not line.startswith("cpu") or line.startswith("cpu "):
            continue
        parts = line.split()
        label = parts[0][3:]
        if not label.isdigit():
            continue
        ticks = [int(v) for v in parts[1:]]
        idle = ticks[3] + (ticks[4] if len(ticks) > 4 else 0)
        total = sum(ticks)
        found[int(label)] = (total - idle, total)
    return found


def sample_core_loads(duration: float = CORE_SAMPLE_SECONDS,
                      stat_path: Path = Path("/proc/stat")) -> dict[int, float]:
    """Fraction of non-idle ticks per CPU over DURATION seconds."""
    before = read_proc_stat(stat_path)
    if not before:
        return {}
    if duration > 0:
        time.sleep(duration)
    after = read_proc_stat(stat_path)
    loads: dict[int, float] = {}
    for cpu, (b1, t1) in before.items():
        if cpu in after:
            b2, t2 = after[cpu]
            dt = t2 - t1
            loads[cpu] = (b2 - b1) / dt if dt > 0 else 0.0
    return loads


def check_core_idle(core: int, threshold: float = CORE_LOAD_THRESHOLD,
                    duration: float = CORE_SAMPLE_SECONDS,
                    allow_busy: bool = False,
                    stat_path: Path = Path("/proc/stat"),
                    sysfs: Path = Path("/sys/devices/system/cpu")) -> None:
    """Refuse (or warn with allow_busy) when CORE or an SMT sibling is busy."""
    loads = sample_core_loads(duration, stat_path)
    if not loads:
        print("note: /proc/stat is unavailable on this host; core load was not checked",
              file=sys.stderr)
        return
    group = core_siblings(core, sysfs)
    busy = [(cpu, loads[cpu]) for cpu in group
            if cpu in loads and loads[cpu] >= threshold]
    if not busy:
        return
    detail = ", ".join(
        f"{'core' if cpu == core else 'sibling'} {cpu} at {load * 100:.1f}% load"
        for cpu, load in busy)
    message = (f"pinned core {core} is not idle: {detail}"
               " (pass --allow-busy to time anyway, or omit --core to pick an idle core)")
    if allow_busy:
        print(f"warning: {message}", file=sys.stderr)
        return
    raise Failure(message)


def allowed_cores() -> set[int] | None:
    """Cores this process's affinity mask allows, or None if unavailable."""
    if not hasattr(os, "sched_getaffinity"):
        return None
    try:
        return set(os.sched_getaffinity(0))
    except OSError:
        return None


def choose_idle_core(threshold: float = CORE_LOAD_THRESHOLD,
                     duration: float = CORE_SAMPLE_SECONDS,
                     allow_busy: bool = False,
                     stat_path: Path = Path("/proc/stat"),
                     sysfs: Path = Path("/sys/devices/system/cpu"),
                     allowed: set[int] | None = None) -> int | None:
    """Pick the quietest allowed core whose own and sibling load are below THRESHOLD."""
    loads = sample_core_loads(duration, stat_path)
    if not loads:
        print("note: /proc/stat is unavailable on this host; no core was pinned",
              file=sys.stderr)
        return None
    if allowed is None:
        allowed = allowed_cores()
    candidates = [cpu for cpu in sorted(loads) if allowed is None or cpu in allowed]
    if not candidates:
        candidates = sorted(loads)
    best_cpu = None
    best_peak = None
    for cpu in candidates:
        group = core_siblings(cpu, sysfs)
        peak = max(loads.get(c, 0.0) for c in group)
        if best_peak is None or peak < best_peak:
            best_cpu, best_peak = cpu, peak
    assert best_cpu is not None and best_peak is not None
    if best_peak < threshold:
        return best_cpu
    message = (f"no idle core found: quietest core {best_cpu} (with siblings)"
               f" is at {best_peak * 100:.1f}% load (pass --allow-busy to time anyway)")
    if allow_busy:
        print(f"warning: {message}", file=sys.stderr)
        return best_cpu
    raise Failure(message)


def openblas(given: str | None) -> tuple[Path, Path]:
    """The library and the headers' store paths: --openblas's, or the
    pinned nixpkgs's."""
    if given:
        path = Path(given)
        return path, path
    done = subprocess.run(
        ["nix", "build", "--inputs-from", str(ROOT), "--no-link",
         "--print-out-paths", "nixpkgs#openblas", "nixpkgs#openblas.dev"],
        capture_output=True, text=True, cwd=ROOT)
    require(done.returncode == 0, "nix build of OpenBLAS failed:\n" + done.stderr)
    paths = done.stdout.split()
    require(len(paths) == 2, "nix build printed " + done.stdout)
    library = next(p for p in paths if not p.endswith("-dev"))
    headers = next(p for p in paths if p.endswith("-dev"))
    return Path(library), Path(headers)


def build(refine: str, cc: str, library: Path, headers: Path, out: Path,
          level: str | None = None, build_options: list[str] = ()) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    landin = out / "timing-landin"
    blas = out / "timing-openblas"
    commands = {
        "landin": [refine, "compile", "--optimize=speed",
                   *([f"--level={level}"] if level else []),
                   *[f"--option={option}" for option in build_options],
                   "--library", str(ROOT), "--root", str(ROOT),
                   str(DENSE / "timing.ldn"), "-o", str(landin)],
        "openblas": [cc, "-O2", f"-I{headers / 'include'}", str(DENSE / "timing.c"),
                     f"-L{library / 'lib'}", "-lopenblas",
                     f"-Wl,-rpath,{library / 'lib'}", "-o", str(blas)],
    }
    for name, command in commands.items():
        done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
        require(done.returncode == 0, f"{name}: {' '.join(command)}\n"
                                      f"{done.stdout}{done.stderr}")
    return {"landin": landin, "openblas": blas, "commands": commands}


def parse(output: str) -> tuple[int, int]:
    found = LINE.match(output.strip())
    require(found is not None, "unexpected output: " + output)
    return int(found.group(1)), int(found.group(2))


def run_once(image: Path, core: int | None) -> tuple[int, int]:
    command = [*(["taskset", "-c", str(core)] if core is not None else []), str(image)]
    environment = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "LC_ALL": "C"}
    done = subprocess.run(command, capture_output=True, text=True, env=environment)
    require(done.returncode == 0, f"{image} exited {done.returncode}: {done.stderr}")
    return parse(done.stdout)


def summary(nanoseconds: list[int]) -> dict:
    median = statistics.median(nanoseconds)
    return {"runs": nanoseconds, "median_seconds": median / 1e9,
            "gflops": 2 * SIZE ** 3 / median}


def report(results: dict) -> str:
    landin = results["landin"]
    blas = results["openblas"]
    return "\n".join([
        f"f64 product, n={SIZE}, one core, median of {len(landin['runs'])} runs",
        f"  numeric/dense  {landin['median_seconds']:.3f} s  {landin['gflops']:.2f} GFLOP/s",
        f"  OpenBLAS    {blas['median_seconds']:.3f} s  {blas['gflops']:.2f} GFLOP/s",
        f"  numeric/dense takes {results['multiple']:.1f} times OpenBLAS's time",
    ])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lane_refine.argument(parser, help="the refine to build timing.ldn with")
    parser.add_argument("--cc", default="cc", help="the C compiler for timing.c")
    parser.add_argument("--openblas", help="an OpenBLAS store path holding lib/ and include/")
    parser.add_argument("--core", type=int,
                        help="the core each run is pinned to (default: pick an idle core)")
    parser.add_argument("--allow-busy", action="store_true",
                        help="warn instead of refusing when the pinned core or its sibling is busy")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--level", help="the CPU feature level refine builds at")
    parser.add_argument("--option", action="append", default=[], metavar="NAME=VALUE",
                        help="a build option for timing.ldn, as refine's --option")
    parser.add_argument("--output", required=True, help="the directory for images and results")
    options = parser.parse_args(argv)
    try:
        out = Path(options.output)
        library, headers = openblas(options.openblas)
        images = build(str(options.refine), options.cc, library, headers, out,
                       options.level, options.option)
        if options.core is None:
            core = choose_idle_core(allow_busy=options.allow_busy)
        else:
            core = options.core
            check_core_idle(core, allow_busy=options.allow_busy)
        times: dict[str, list[int]] = {"landin": [], "openblas": []}
        checksums = set()
        for run_index in range(options.runs):
            if run_index > 0 and core is not None:
                check_core_idle(core, allow_busy=options.allow_busy)
            for name in ("landin", "openblas"):
                checksum, nanoseconds = run_once(images[name], core)
                checksums.add(checksum)
                times[name].append(nanoseconds)
        require(len(checksums) == 1, f"the products differ: checksums {sorted(checksums)}")
        results = {name: summary(values) for name, values in times.items()}
        results["multiple"] = (results["landin"]["median_seconds"]
                               / results["openblas"]["median_seconds"])
        results["host"] = {"machine": platform.machine(), "processor": cpu_name(),
                           "core": core, "openblas": str(library),
                           "level": options.level or "default",
                           "options": options.option}
        results["commands"] = images["commands"]
        (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
        print(report(results))
    except Failure as problem:
        print(f"dense_timing.py: {problem}", file=sys.stderr)
        return 1
    return 0


def cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor()


if __name__ == "__main__":
    sys.exit(main())
