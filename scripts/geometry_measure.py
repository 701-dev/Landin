#!/usr/bin/env python3
"""Measure numeric/geometry's identities on this host, as its fixtures check them.

Each `geometry-*` runtime fixture checks identities over random inputs and
keeps, for each, the worst residual in units of epsilon times the magnitude
it is relative to; it exits 42 when each stays within its bound.  This
program takes the fixture's own source, replaces its count with a larger
one and its `main` with one that prints every identity's worst residual
beside its bound, runs it with this checkout's `refine`,
and prints the table.  The bounds the module's comments state come from
these runs, rounded up.

    python3 scripts/geometry_measure.py geometry-vectors-f32 --count 1000000
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "compiler" / "tests" / "fixtures" / "runtime"

COUNT = re.compile(
    r"^fixed if compiler\.os == freestanding then\n    count: usize = \d+\n"
    r"else\n    count: usize = \d+\nend if\n",
    re.M,
)
MAIN = re.compile(r"^public main: \(\) -> \(code: i32\) =\n.*?^end main\n", re.M | re.S)
NAMES = re.compile(r"^([a-z_0-9]+): usize = (\d+)$", re.M)

RUN = re.compile(r"^    run\(item: (f32|f64), eps: ([0-9a-fx.p-]+)\)$", re.M)

REPORT = """public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    code = 1
    run(item: WIDTH, eps: EPSILON)
    bits: usize = BITS
    failures := exact_failures
    for k in 0..<identities do
        measured := worst[k]
        bound := bounds[k]
        io.format(out, "{} {} {} {} {}\\n",
                  [any(addr bits), any(addr k), any(addr measured), any(addr bound),
                   any(addr failures)]) else begin
            return
        end
    end for
    io.flush(out) else begin
        return
    end
    code = 0
end main
"""


def refine() -> Path:
    tag = os.environ.get("LANDIN_BUILD_TAG")
    if not tag:
        sys.exit("geometry_measure: run inside nix develop or after sourcing scripts/agent_env.sh's file")
    path = ROOT / "compiler" / "ada" / "build" / tag / "debug" / "bin" / "refine"
    if not path.exists():
        sys.exit(f"geometry_measure: {path} is missing; build it with ./scripts/dev-build.sh")
    return path


def program(source: str, count: int) -> tuple[str, dict[int, str]]:
    if not COUNT.search(source) or not MAIN.search(source):
        sys.exit("geometry_measure: the fixture lacks the count block or main this rewrites")
    names = {}
    block = source.split("--  The identities, by number.", 1)
    if len(block) == 2:
        for name, number in NAMES.findall(block[1].split("\n\n", 1)[0]):
            if name != "identities":
                names[int(number)] = name
    run = RUN.search(MAIN.search(source).group(0))
    if not run:
        sys.exit("geometry_measure: the fixture's main runs no one width")
    report = (REPORT.replace("WIDTH", run.group(1)).replace("EPSILON", run.group(2))
              .replace("BITS", run.group(1)[1:]))
    text = COUNT.sub(f"count: usize = {count}\n", source, count=1)
    text = MAIN.sub(lambda _: report, text, count=1)
    text = "import core/io\nimport hosted/blocking\n" + text
    return text, names


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("fixtures", nargs="+", help="geometry-* runtime fixture names")
    parser.add_argument("--count", type=int, default=1000000, help="random cases, 1000000 by default")
    arguments = parser.parse_args()
    compiler = refine()
    status = 0
    for name in arguments.fixtures:
        source = (FIXTURES / name / "main.ldn").read_text(encoding="utf-8")
        text, names = program(source, arguments.count)
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "measure.ldn"
            path.write_text(text, encoding="utf-8")
            built = Path(scratch) / "measure"
            subprocess.run([str(compiler), "compile", "--root", str(ROOT), "--optimize", "speed", "-o",
                            str(built), str(path)], check=True)
            result = subprocess.run([str(built)], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            print(f"{name}: the measurement exited {result.returncode}", file=sys.stderr)
            status = 1
            continue
        print(f"{name}, {arguments.count} cases")
        for line in result.stdout.splitlines():
            bits, number, measured, bound, failures = line.split()
            label = names.get(int(number), number)
            flag = "" if float(measured) <= float(bound) else "  OVER"
            print(f"  f{bits} {label:28} {float(measured):9.3f} of {float(bound):6.2f}{flag}"
                  + ("" if failures == "0" else f"  ({failures} exact failures)"))
    return status


if __name__ == "__main__":
    sys.exit(main())
