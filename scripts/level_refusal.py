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

QEMU's user emulation executes an AVX instruction whatever processor it
emulates, so it cannot show that the check itself runs nothing the level
adds.  So the program's assembly is read too, at each objective, for each
system whose entry checks the level: a static Linux executable, from
`_landin_start` to its `check_level`; a Windows image, the same; a
FreeBSD program, from `main` to its `_landin_host_check_level`.  Every
instruction the entry runs up to the check, and every one of a routine it
calls on the way or the check reaches, must be x86-64-v1's (D5157).

    level_refusal.py --refine PATH --qemu qemu-x86_64 --output DIR

Run it inside the pinned environment, whose assembler and linker refine
uses.  Standard library only.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lane_refine  # noqa: E402  -- the --refine every lane takes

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


#  Where each system's entry starts, and the check it reaches.
ENTRIES = {
    "linux-x86-64": ("_landin_start", "check_level", ["--link=static"]),
    "windows-x86-64": ("_landin_start", "check_level", []),
    "freebsd-x86-64": ("main", "_landin_host_check_level", []),
}
OBJECTIVES = ("none", "size", "speed")
#  The instructions x86-64-v1 lacks that refine or a library block could
#  write: every VEX form, BMI1, BMI2, LZCNT, MOVBE, POPCNT, CMPXCHG16B,
#  LAHF and SAHF in 64-bit mode, and SSE3 to SSE4.2's.
ABOVE_BASELINE = frozenset("""
    andn bextr blsi blsmsk blsr bzhi pdep pext mulx rorx sarx shlx shrx
    lzcnt tzcnt popcnt movbe crc32 cmpxchg16b lahf sahf
    lddqu haddps haddpd hsubps hsubpd addsubps addsubpd movddup movshdup
    movsldup pshufb palignr phaddw phaddd phaddsw phsubw phsubd phsubsw
    pmaddubsw pmulhrsw psignb psignw psignd pabsb pabsw pabsd ptest pblendw
    pblendvb blendps blendpd blendvps blendvpd pminsb pminsd pminuw pminud
    pmaxsb pmaxsd pmaxuw pmaxud pextrb pextrd pextrq pinsrb pinsrd pinsrq
    roundss roundsd roundps roundpd dpps dppd pcmpeqq pcmpgtq packusdw
    pmuldq pmulld insertps extractps mpsadbw phminposuw movntdqa pcmpestri
    pcmpestrm pcmpistri pcmpistrm""".split())


class Failure(Exception):
    pass


def routines(assembly: str) -> dict[str, list[str]]:
    """Each global or local routine label's instructions, in order: a label
    not starting `.L` opens a routine, and a `.L` label continues it."""
    found: dict[str, list[str]] = {}
    current = None
    for line in assembly.splitlines():
        text = line.split("#", 1)[0].strip()
        if not text:
            continue
        if text.endswith(":") and " " not in text:
            name = text[:-1]
            if not name.startswith(".L"):
                current = name
                found.setdefault(current, [])
            continue
        if current is not None and not text.startswith("."):
            found[current].append(text)
    return found


def called(instruction: str) -> str | None:
    parts = instruction.split()
    if len(parts) == 2 and parts[0] in ("call", "callq", "jmp") and not parts[1].startswith((".L", "*")):
        return parts[1]
    return None


def above_baseline(instruction: str) -> bool:
    mnemonic = instruction.split()[0]
    return (mnemonic.startswith("v") and mnemonic not in ("verr", "verw")) or mnemonic in ABOVE_BASELINE


def before_check(assembly: str, entry: str, check: str) -> tuple[list[str], bool]:
    """Every instruction above the baseline that runs before the check
    returns, as `routine: instruction`, and whether the check was found:
    the entry's own up to its call of the check, or of the routine that
    leads there, and everything a routine called on the way reaches."""
    table = routines(assembly)
    leads: dict[str, bool] = {}

    def leads_to_check(name: str, seen: frozenset) -> bool:
        if name == check:
            return True
        if name in seen or name not in table or name == "main" and entry != "main":
            return False
        if name not in leads:
            leads[name] = any(leads_to_check(target, seen | {name})
                              for target in map(called, table[name]) if target)
        return leads[name]

    found: list[str] = []
    whole: set[str] = set()

    def reach(name: str) -> None:
        if name in whole or name not in table or name == "main":
            return
        whole.add(name)
        found.extend(f"{name}: {i}" for i in table[name] if above_baseline(i))
        for target in map(called, table[name]):
            if target:
                reach(target)

    def prefix(name: str) -> bool:
        for instruction in table.get(name, []):
            if above_baseline(instruction):
                found.append(f"{name}: {instruction}")
            target = called(instruction)
            if target == check:
                reach(check)
                return True
            if target and leads_to_check(target, frozenset({name})):
                return prefix(target)
            if target:
                reach(target)
        return False

    reached = prefix(entry)
    return found, reached


def agrees(expected: str, said: str) -> bool:
    """The entry's line exactly; the loader's anywhere in what it said;
    nothing where the program runs."""
    if expected == ENTRY_LINE or expected == "":
        return said == expected
    return expected in said


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lane_refine.argument(parser, help="the refine to build the program with")
    parser.add_argument("--qemu", default="qemu-x86_64")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    source = args.output / "main.ldn"
    source.write_text(PROGRAM)
    failures = []
    for name, (options, expected) in BUILDS.items():
        image = args.output / name
        built = subprocess.run([*lane_refine.command(args.refine, "compile"),
                                "--target=linux-x86-64",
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
    for target, (entry, check, options) in ENTRIES.items():
        for objective in OBJECTIVES:
            listing = args.output / f"{target}-{objective}.s"
            built = subprocess.run([*lane_refine.command(args.refine, "compile"),
                                    "--target=" + target,
                                    "--optimize=" + objective, *options, "--emit=asm",
                                    "-o", str(listing), str(source)],
                                   capture_output=True, text=True, timeout=300)
            if built.returncode != 0:
                failures.append(f"{target} {objective}: refine failed: {built.stderr.strip()}")
                continue
            found, reached = before_check(listing.read_text(), entry, check)
            if not reached:
                failures.append(f"{target} {objective}: {entry} reaches no {check}")
            print(f"{target} at {objective}: {entry} to {check}, "
                  + (f"{len(found)} instructions above x86-64-v1" if found else "x86-64-v1's alone"))
            for one in found[:10]:
                print("  " + one)
            if found:
                failures.append(f"{target} {objective}: {len(found)} instructions above x86-64-v1")
    if failures:
        print("level_refusal: failed: " + "; ".join(failures), file=sys.stderr)
        return 1
    print("level_refusal: a default build is refused on a processor without x86-64-v3,"
          " runs nothing above x86-64-v1 before its check, and the baseline's build runs there")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
