#!/usr/bin/env python3
"""Time numeric/dense's factorizations and eigensolvers at n=1000 against LAPACK.

compiler/tests/lapack/README.md describes the method this carries out.
refine builds compiler/tests/lapack/timing.ldn and eigen_timing.ldn at
`--optimize speed`; the C compiler builds timing.c and eigen_timing.c
beside them against the OpenBLAS of the pinned nixpkgs, which provides
LAPACK's routines over its own BLAS and which `nix build --inputs-from .`
fetches unless --openblas names one.  Each pair works on the same 1000 by
1000 f64 matrices, laid out by columns, and prints a line for each
factorization or driver,

    NAME nanoseconds T residual R

with the nanoseconds the routine alone took on the monotonic clock and a
ratio that says its answer is right, the scaled residual of a solve through
a factorization or the one eigen_timing.ldn's header defines, which must be
under 20 on both sides, so that a fast wrong answer is no result.  The two programs run
interleaved, --runs times each, pinned to one core with OpenBLAS held to one
thread, and the report gives each routine's median on each side and
the multiple of LAPACK's time.

    lapack_timing.py --refine PATH --core 15 --output DIR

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

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dense_timing  # noqa: E402
import lane_refine  # noqa: E402
LAPACK = ROOT / "compiler/tests/lapack"
SIZE = 1000
THRESHOLD = 20.0
LINE = re.compile(r"^([a-z-]+) nanoseconds (\d+) residual (\d+(?:\.\d+)?)$")
Failure = dense_timing.Failure
require = dense_timing.require


PROGRAMS = ("timing", "eigen_timing")


def build(refine: str, cc: str, library: Path, headers: Path, out: Path) -> dict:
    """Each side's images, one for each of PROGRAMS, and the commands."""
    out.mkdir(parents=True, exist_ok=True)
    images: dict = {"landin": [], "lapack": [], "commands": {}}
    for program in PROGRAMS:
        landin = out / f"{program}-landin"
        lapack = out / f"{program}-lapack"
        commands = {
            f"{program}-landin": [refine, "compile", "--optimize=speed", "--root", str(ROOT),
                                  str(LAPACK / f"{program}.ldn"), "-o", str(landin)],
            f"{program}-lapack": [cc, "-O2", f"-I{headers / 'include'}",
                                  str(LAPACK / f"{program}.c"), f"-L{library / 'lib'}",
                                  "-lopenblas", f"-Wl,-rpath,{library / 'lib'}", "-lm",
                                  "-o", str(lapack)],
        }
        for name, command in commands.items():
            done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
            require(done.returncode == 0, f"{name}: {' '.join(command)}\n"
                                          f"{done.stdout}{done.stderr}")
        images["landin"].append(landin)
        images["lapack"].append(lapack)
        images["commands"].update(commands)
    return images


def parse(output: str) -> dict[str, tuple[int, float]]:
    """Each factorization's nanoseconds and residual, by name."""
    lines = output.strip().splitlines()
    require(bool(lines), "no output")
    found = {}
    for line in lines:
        match = LINE.match(line.strip())
        require(match is not None, "unexpected output: " + line)
        require(match.group(1) not in found, "a factorization twice: " + line)
        found[match.group(1)] = (int(match.group(2)), float(match.group(3)))
    return found


def run_once(images: list[Path], core: int | None) -> dict[str, tuple[int, float]]:
    """Every routine one side's images time, by name."""
    found: dict[str, tuple[int, float]] = {}
    for image in images:
        command = [*(["taskset", "-c", str(core)] if core is not None else []), str(image)]
        environment = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "LC_ALL": "C"}
        done = subprocess.run(command, capture_output=True, text=True, env=environment)
        require(done.returncode == 0, f"{image} exited {done.returncode}: {done.stderr}")
        for name, row in parse(done.stdout).items():
            require(name not in found, "a routine in two programs: " + name)
            found[name] = row
    return found


def summary(nanoseconds: list[int], residuals: list[float]) -> dict:
    return {"runs": nanoseconds, "median_seconds": statistics.median(nanoseconds) / 1e9,
            "largest_residual": max(residuals)}


def report(results: dict) -> str:
    rows = [f"f64, n={SIZE}, one core, median of {results['runs']} runs",
            f"  {'routine':<17} {'numeric/dense':>11} {'LAPACK':>9} {'multiple':>9}"]
    for name, row in results["factorizations"].items():
        rows.append(f"  {name:<17} {row['landin']['median_seconds']:>9.3f} s"
                    f" {row['lapack']['median_seconds']:>7.3f} s {row['multiple']:>8.1f}x")
    return "\n".join(rows)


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
    parser.add_argument("--output", required=True, help="the directory for images and results")
    options = parser.parse_args(argv)
    try:
        out = Path(options.output)
        library, headers = dense_timing.openblas(options.openblas)
        images = build(str(options.refine), options.cc, library, headers, out)
        if options.core is None:
            core = dense_timing.choose_idle_core(allow_busy=options.allow_busy)
        else:
            core = options.core
            dense_timing.check_core_idle(core, allow_busy=options.allow_busy)
        seen: dict[str, dict[str, list]] = {"landin": {}, "lapack": {}}
        for run_index in range(options.runs):
            if run_index > 0 and core is not None:
                dense_timing.check_core_idle(core, allow_busy=options.allow_busy)
            for side in ("landin", "lapack"):
                for name, (nanoseconds, residual) in run_once(images[side],
                                                               core).items():
                    require(residual < THRESHOLD,
                            f"{side} {name}: residual {residual} is not under {THRESHOLD}")
                    times, residuals = seen[side].setdefault(name, ([], []))
                    times.append(nanoseconds)
                    residuals.append(residual)
        require(seen["landin"].keys() == seen["lapack"].keys(),
                f"the programs time different factorizations: {sorted(seen['landin'])}"
                f" and {sorted(seen['lapack'])}")
        factorizations = {}
        for name in seen["lapack"]:
            row = {side: summary(*seen[side][name]) for side in ("landin", "lapack")}
            row["multiple"] = (row["landin"]["median_seconds"]
                               / row["lapack"]["median_seconds"])
            factorizations[name] = row
        results = {"runs": options.runs, "factorizations": factorizations,
                   "host": {"machine": platform.machine(),
                            "processor": dense_timing.cpu_name(),
                            "core": core, "openblas": str(library)},
                   "commands": images["commands"]}
        (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
        print(report(results))
    except Failure as problem:
        print(f"lapack_timing.py: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
