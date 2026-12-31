"""Cross-check the live Ada registry and exercise private compiler contracts."""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import resource
import subprocess

import files_cases
import malformed
import pipeline
import process_cases
import proof_behavior
import report_publication_cases
import scalar_cases
from compare import HERE, TESTS, frame, host


# Keep the independent Ada cases that cover the contracts probed below.
# A fixture selection also exercises the conditional registration.
CASES = (
    "harness/cases are listed as selectors",
    "platform/an overlay holds buffers",
    "platform/fake writes are recorded",
    "platform/native settings join the caller's environment",
    "platform/native timeout stops descendants",
    "driver/a cancelled build reports no output fault",
    "driver/compilation publishes one generation",
    "targets/a layout follows the target and not the host",
    "checking/declared structs follow target layout",
    "verifier/block runs agree with their values",
    "ir opt/effect preservation",
    "ir opt/inlined copies keep their checks",
    "ir opt/proved checks",
)


def inventory():
    # The wrapper prints build paths before the registry. Suite names
    # contain letters, digits and spaces (including uppercase ABI).
    listing = subprocess.run(["./scripts/dev-test.sh", "--cases"], check=True,
                             stdout=subprocess.PIPE, text=True).stdout.splitlines()
    mapped = Counter(row.split("\t")[0] for row in
                     (TESTS / "internal-oracles.tsv").read_text().splitlines())
    # This one is registered only when a --fixture selection is nonempty.
    selected = "fixture execution/selected fixtures execute"
    if mapped[selected] != 1 or any(n != 1 for n in mapped.values()):
        raise ValueError("missing fixture dispatch or repeated internal case")
    del mapped[selected]
    actual = Counter(line for line in listing if re.match(r"^[A-Za-z0-9 ]+/", line))
    if actual != mapped:
        raise ValueError(f"unmapped {actual - mapped}, absent {mapped - actual}")
    if set(CASES) - mapped.keys():
        raise ValueError(f"unknown Ada controls: {set(CASES) - mapped.keys()}")
    print(len({name.partition('/')[0] for name in mapped}), "suites,",
          len(mapped), "listed cases and one fixture dispatch", flush=True)


class Disagreement(ValueError):
    pass


def expect(label, observed, expected):
    if observed != expected:
        raise Disagreement(f"{label}: got {observed!r}, expected {expected!r}")


def challenge(label, expected, actual, wrong, check=expect):
    """Use exactly the same oracle for a clean observation and a known disagreement."""
    check(label, actual, expected)
    try:
        check(label, wrong, expected)
    except Disagreement:
        print(label, "rejected disagreement", flush=True)
        return
    raise ValueError(f"{label}: disagreement went undetected")


def readers(refine, out):
    ada = out / "ada"
    subprocess.run(["gprbuild", "-p", "-P", HERE / "reference.gpr"], check=True,
                   env=os.environ | {"REFERENCE_OUTPUT": str(ada)})
    native = out / "landin"
    subprocess.run([refine, "compile", "--root=.", "--library=.", "--link=libc",
                    "--optimize=none", HERE / "compare", "-o", native], check=True, timeout=900)
    compare(ada / "reference", native, out)


def compare(reference, native, out):
    # Private readers keep whole pass workspaces in caller-owned arrays.
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < 512 << 20:
        resource.setrlimit(resource.RLIMIT_STACK, (512 << 20, hard))

    def agree(name, landin, ada):
        if ada != landin:
            offset = next((i for i, (a, b) in enumerate(zip(ada, landin)) if a != b),
                          min(len(ada), len(landin)))
            raise Disagreement(f"{name}: byte {offset} differs, see {out}: "
                               f"{ada[offset:offset + 80]!r} vs {landin[offset:offset + 80]!r}")

    def pair(name, request, project=lambda data: data):
        (out / (name + ".in")).write_bytes(request)
        results = {}
        for side, program in (("ada", reference), ("landin", native)):
            run = subprocess.run([program], input=request, capture_output=True, timeout=60)
            (out / (name + "." + side)).write_bytes(run.stdout)
            if run.returncode or run.stderr or not run.stdout:
                raise ValueError((name, side, run.returncode, run.stderr))
            results[side] = project(run.stdout) if side == "landin" else run.stdout
        agree(name, results["landin"], results["ada"])
        return results

    for bits, tag in ((64, 64081), (32, 64080)):
        verdicts = pair(f"blocks-{bits}", tag.to_bytes(2, "big") + frame(host(malformed.CASES["branch"])))
        for side, data in verdicts.items():
            status, verdict = pipeline.records(data)
            expect(side, status, [0])
            original, missing, redirected, restored = verdict
            expect(side, (missing, redirected), (0, 0))
            challenge(f"{side} block ownership {bits}", (1, 1), (original, restored),
                      (missing, redirected))

        # Hold the compiler host fixed and switch target facts. Both the
        # record padding and the array stride depend on target pointer size.
        for kind in ("word", "record"):
            layouts = []
            for word in ((8, 4) if bits == 64 else (4, 8)):
                source = f"compiler.assert(sizeof usize == {word})\n"
                if kind == "record":
                    source = f"""box: type = struct tag: u8 p: ptr u8 end box
compiler.assert(offsetof box.p == {word} and alignof box == {word} and sizeof [3]box == {6 * word})
"""
                request = (65524 - int(bits == 32)).to_bytes(2, "big") + frame(host(source))
                layouts.append(pair(f"{kind}-{bits}-{word}", request))
            challenge(f"cross-reader {kind} {bits}", layouts[0]["ada"], layouts[0]["landin"],
                      layouts[1]["landin"], agree)
            for side, data in layouts[0].items():
                good = data.splitlines()
                bad = layouts[1][side].splitlines()
                # The offset expression itself must carry the usize type.
                expected = [[0], [0]]
                if kind == "record":
                    expected.append([1, 12, 58, 16])
                label = f"{side} {kind} layout {bits}"
                expect(label, pipeline.records(data), expected)
                if len(bad) != 2 or bad[0] != b" 1" or int(bad[1].split()[0]) != 324:
                    raise ValueError((label, bad[:2]))
                challenge(label, 0, int(good[0]), int(bad[0]))

        passes(pair, bits)


def passes(pair, bits):
    for name, (source, expected) in proof_behavior.CASES.items():
        # Same source spans. Lose the increment or avoid the overflow.
        if name == "execute-demand-effect":
            mutant, changed = source.replace("inc counter", "_ = counter"), 0
        else:
            mutant, changed = source.replace("4294967295", "4294967294"), 7
        for profile in ("none", "size", "speed"):
            answers = []
            for version, text in (("clean", source), ("changed", mutant)):
                key = f"{name}-{bits}-{profile}-{version}"
                units = pair(key, pipeline.request(profile, bits, True, frame(host(text))),
                             lambda data: pipeline.projection(data, decisions=True))
                answers.append({side: execute(data, bits, text) for side, data in units.items()})
            for side, answer in answers[0].items():
                label = f"{side} {name} {bits} {profile}"
                expect(label + " mutant", answers[1][side], changed)
                challenge(label, expected, answer, answers[1][side])


def execute(data, bits, source):
    rows = pipeline.records(data)
    if rows[0] != [0] or rows.count([26]) != 1 or rows.count([27]) != 1:
        raise ValueError("missing verified units")
    after = rows[rows.index([27]) + 1:]
    unit = "\n".join(" ".join(map(str, row)) for row in after if row[0] < 10)
    return scalar_cases.execute(unit, bits, source.encode())


def hosts(refine, out):
    files = out / "files"
    files.mkdir()
    programs = files_cases.build(refine, files)
    for real in (False, True):
        results = {side: files_cases.run(exe, real, files, f"{real}.{side}")
                   for side, exe in programs.items()}
        for side, data in results.items():
            expect(side, data, results["ada"])
            if not real:
                # The peer wrote through an alias. Replacement was refused
                # and cancellation requested before the last snapshot.
                written, stale, closed, first, clear, refused, cancelled, last = data.splitlines()[-8:]
                expect(side, (written, closed, first, clear, last),
                       (b"000", b"000", b"001peer", b"000", b"001peer"))
                if b"original read object changed" not in stale:
                    raise ValueError((side, stale))
                challenge(side + " refused write", b"200the fake host refuses writes",
                          refused, written)
                challenge(side + " fake cancellation", b"010", cancelled, clear)

    children = out / "children"
    children.mkdir()
    programs = process_cases.build(refine, children)
    process_cases.compare(programs, children)
    for side, exe in programs.items():
        def captured(mode):
            return (children / f"{mode}..{exe.name}.out").read_bytes()
        challenge(side + " child environment", b"child|yes||-|-|a=b|-",
                  captured("exact").splitlines()[0][5:], captured("empty").splitlines()[0][5:])
        challenge(side + " child cancellation", b"refine: command cancelled; tool stopped: child\n",
                  captured("cancel")[5:-1], captured("before")[5:-1])

    publication = out / "publication"
    publication.mkdir()
    oracle, probes = report_publication_cases.build(refine, publication)
    success, rollback = report_publication_cases.compare(oracle, probes, publication)
    for exe in [oracle, *probes]:
        challenge(exe.name + " rollback", set(), rollback[exe], success[exe])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    inventory()
    subprocess.run(["./scripts/dev-test.sh", "--suite=fixtures",
                    "--fixture=positive/array-type-is-declared",
                    "--case=formatting/every source keeps what it says",
                    *("--case=" + selector for selector in CASES)], check=True)
    out = args.output.resolve()
    out.mkdir()
    refine = args.refine.resolve()
    readers(refine, out)
    hosts(refine, out)


if __name__ == "__main__":
    main()
