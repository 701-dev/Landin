#!/usr/bin/env python3
"""Time numeric/sparse's solvers on the SuiteSparse matrices of its fixtures.

compiler/tests/sparse/README.md describes the method this carries out.
refine builds compiler/tests/sparse/timing.ldn at `--optimize speed`,
which runs every case of the sparse-collection fixtures and more, each a
matrix, a solver and a preconditioner, and prints for each its iterations,
its true residual and the nanoseconds making the preconditioner and solving
took on the monotonic clock.  The program runs --runs times, pinned to one
core when --core names one; every run must give each case the same
iterations and residual, and the report gives each case's median times.

    sparse_timing.py --refine PATH --core 15 --output DIR

It writes DIR/results.json and prints the report, a Markdown table.  Run
it inside the pinned environment, whose assembler and linker refine uses,
alone on its host, since it measures time.  Standard library only.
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
import lane_refine  # noqa: E402
SPARSE = ROOT / "compiler/tests/sparse"
LINE = re.compile(r"^(\S+) (rows|columns) (cg|bicgstab|gmres) (none|jacobi|sgs|ic0|ilu0) "
                  r"(converged|limit|broke|unmade) iterations (\d+) residual (\S+) "
                  r"setup (\d+) solve (\d+)$")


class Failure(Exception):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Failure(message)


def parse(output: str) -> dict[tuple[str, str, str], dict]:
    """Each case's figures, by matrix, solver and preconditioner."""
    cases = {}
    for line in output.splitlines():
        found = LINE.match(line.strip())
        require(found is not None, "unexpected output: " + line)
        name, layout, solver, preconditioner, ending, iterations, residual, setup, solve = \
            found.groups()
        cases[(name, solver, preconditioner)] = {
            "layout": layout, "ending": ending, "iterations": int(iterations),
            "residual": float(residual), "setup": int(setup), "solve": int(solve)}
    require(bool(cases), "the program printed no case")
    return cases


def combine(runs: list[dict]) -> dict:
    """The cases of several runs, which must agree but in their times."""
    first = runs[0]
    for other in runs[1:]:
        require(set(other) == set(first), "the runs printed different cases")
        for key, case in first.items():
            for field in ("ending", "iterations", "residual"):
                require(other[key][field] == case[field],
                        f"{' '.join(key)}: the runs' {field} differ")
    combined = {}
    for key, case in first.items():
        combined[key] = {**case,
                         "setup": statistics.median(run[key]["setup"] for run in runs),
                         "solve": statistics.median(run[key]["solve"] for run in runs)}
    return combined


def report(cases: dict, runs: int) -> str:
    lines = [f"Median of {runs} runs; times in milliseconds.", "",
             "| matrix | layout | solver | preconditioner | outcome | iterations"
             " | residual | setup | solve |",
             "|---|---|---|---|---|---:|---:|---:|---:|"]
    for (name, solver, preconditioner), case in cases.items():
        lines.append(f"| {name} | {case['layout']} | {solver} | {preconditioner}"
                     f" | {case['ending']} | {case['iterations']}"
                     f" | {case['residual']:.1e} | {case['setup'] / 1e6:.3f}"
                     f" | {case['solve'] / 1e6:.2f} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lane_refine.argument(parser, help="the refine to build timing.ldn with")
    parser.add_argument("--core", type=int, help="the core each run is pinned to")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--output", required=True, help="the directory for the image and results")
    options = parser.parse_args(argv)
    try:
        out = Path(options.output)
        out.mkdir(parents=True, exist_ok=True)
        image = out / "timing-sparse"
        command = [str(options.refine), "compile", "--optimize=speed", "--root", str(ROOT),
                   str(SPARSE / "timing.ldn"), "-o", str(image)]
        done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
        require(done.returncode == 0, f"{' '.join(command)}\n{done.stdout}{done.stderr}")
        pinned = ["taskset", "-c", str(options.core)] if options.core is not None else []
        runs = []
        for _ in range(options.runs):
            ran = subprocess.run([*pinned, str(image)], capture_output=True, text=True,
                                 env={**os.environ, "LC_ALL": "C"})
            require(ran.returncode == 0, f"{image} exited {ran.returncode}: {ran.stderr}")
            runs.append(parse(ran.stdout))
        cases = combine(runs)
        results = {"cases": [{"matrix": key[0], "solver": key[1], "preconditioner": key[2],
                              **case} for key, case in cases.items()],
                   "runs": options.runs, "command": command,
                   "host": {"machine": platform.machine(), "processor": cpu_name(),
                            "core": options.core}}
        (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
        print(report(cases, options.runs))
    except Failure as problem:
        print(f"sparse_timing.py: {problem}", file=sys.stderr)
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
