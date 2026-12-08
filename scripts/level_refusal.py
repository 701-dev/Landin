#!/usr/bin/env python3
"""Hold a default x86-64 Linux build to its level on a processor without it.

x86-64's default level is x86-64-v3 (D5154), so a default build must not
start on a processor without AVX2 and die on an illegal instruction.  This
builds one small program three ways and runs each under QEMU's user
emulation of two processors: `max`, which has every x86-64-v3 feature, and
`Nehalem`, which has x86-64-v2's and no AVX:

    static, the default level     max: runs   Nehalem: the entry's line, 127
    libc-linked, the default      max: runs   Nehalem: glibc's loader, 127
    static, --level=x86-64-v1     max: runs   Nehalem: runs

The static entry's line names the feature the processor lacks and the
baseline's `--level` (D5156); glibc's loader refuses the libc-linked one by
its ISA note, in its own words.

    level_refusal.py --refine PATH --qemu qemu-x86_64 --output DIR

Run it inside the pinned environment, whose assembler and linker refine
uses.  Standard library only.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

PROGRAM = """public main: () -> (code: i32) =
    code = 42
end main
"""
RAN = 42
REFUSED = 127
LACKING = "Nehalem"
HAVING = "max"
ENTRY_LINE = ("landin: this executable needs x86-64-v3, and the processor lacks avx;"
              " a build with --level=x86-64-v1 runs on it\n")
LOADER_LINE = "CPU ISA level is lower than required"

#  name: the arguments refine builds it with, and what each processor does.
BUILDS = {
    "static-default": (["--link=static"], {HAVING: (RAN, ""), LACKING: (REFUSED, ENTRY_LINE)}),
    "libc-default": (["--link=libc"], {HAVING: (RAN, ""), LACKING: (REFUSED, LOADER_LINE)}),
    "static-baseline": (["--link=static", "--level=x86-64-v1"],
                        {HAVING: (RAN, ""), LACKING: (RAN, "")}),
}


class Failure(Exception):
    pass


def agrees(expected: str, said: str) -> bool:
    """The entry's line exactly; the loader's anywhere in what it said;
    nothing where the program runs."""
    if expected == ENTRY_LINE or expected == "":
        return said == expected
    return expected in said


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refine", required=True, type=Path)
    parser.add_argument("--qemu", default="qemu-x86_64")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    source = args.output / "main.ldn"
    source.write_text(PROGRAM)
    failures = []
    for name, (options, expected) in BUILDS.items():
        image = args.output / name
        built = subprocess.run([str(args.refine), "compile", "--target=linux-x86-64",
                                *options, "-o", str(image), str(source)],
                               capture_output=True, text=True, timeout=300)
        if built.returncode != 0:
            failures.append(f"{name}: refine failed: {built.stderr.strip()}")
            continue
        for cpu, (status, said) in expected.items():
            ran = subprocess.run([args.qemu, "-cpu", cpu, str(image)],
                                 capture_output=True, text=True, timeout=120)
            verdict = ran.returncode == status and agrees(said, ran.stderr)
            print(f"{name} on {cpu}: status {ran.returncode}"
                  + (f", said {ran.stderr.strip()!r}" if ran.stderr else "")
                  + ("" if verdict else f"; expected status {status} and {said.strip()!r}"))
            if not verdict:
                failures.append(f"{name} on {cpu}")
    if failures:
        print("level_refusal: failed: " + "; ".join(failures), file=sys.stderr)
        return 1
    print("level_refusal: a default build is refused on a processor without x86-64-v3,"
          " and the baseline's build runs there")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
