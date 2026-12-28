"""Check ordered refusals, instance records and verified units on two targets."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import re
import resource
import subprocess

from compare import FIXTURES, frame, host
from lowering_audit import sources
import parity_cases as cases


def controls():
    for name in ("for-source-noreturn-call", "parameterized-conformance-unknown-head",
                 "generic-named-result-deduction",
                 "nested-patterns", "nested-patterns-aliases"):
        directory = FIXTURES / "negative" / name
        main, = directory.glob("*.ldn")
        files = {path.relative_to(directory).as_posix(): path.read_text()
                 for path in directory.rglob("*.ldn") if path != main}
        yield name, host(main.read_text(), files), 65520
    for field in ("p", "q"):
        yield "rematch-" + field, cases.rematch(field), 65520

    for suite, group in (
        ("resolution", cases.RESOLUTION), ("ties", cases.TIES),
        ("deferred", cases.DEFERRED), ("aggregate", cases.AGGREGATES),
        ("condition", cases.CONDITIONS), ("expression", cases.EXPRESSIONS),
        ("pattern", cases.PATTERNS), ("sink", cases.SINKS),
        ("conversion", cases.CONVERSIONS), ("distinct", cases.DISTINCT),
    ):
        for name, source in group.items():
            label = suite + "-" + name.replace(" ", "-")
            if suite == "resolution" and "family" in name:
                yield label, source, 65524
                continue
            if suite == "pattern" and name.startswith("named-result"):
                yield label, source, 65524
            if suite in ("pattern", "sink", "ties"):
                yield label, source, 65522
            yield label, source, 65520


def flow():
    # Keep the original single-file selection. Imports would need
    # snapshots of the other files, which these requests do not supply.
    for kind in ("negative", "runtime"):
        for meta in sorted((FIXTURES / kind).glob("*/fixture.meta")):
            name = meta.parent.name
            if kind == "negative":
                if not re.search(r"^codes: .*L0(30[23]|31[456]|33[79])\b", meta.read_text(), re.M):
                    continue
            elif not re.search("origin|escape|inout|sink|borrow|held|assign|cleanup|defer|undo|reference|stack-switch", name):
                continue
            files = list(meta.parent.glob("*.ldn"))
            if len(files) == 1:
                source = files[0].read_text()
                if not re.search("^import ", source, re.M):
                    yield kind + "-" + name, source, 65522


def substitutions(survey):
    # The input is the original results.tsv. Once a difference has
    # been repaired, a new survey would silently change the sample.
    sample = {name for name, width, status in (
        line.split("\t") for line in survey.read_text().splitlines()
    ) if width == "64" and status == "equal"}
    for name, source in sources():
        if name not in sample:
            continue
        sample.remove(name)
        for old, new, width in (
            ("u32", "u16", 64), ("i32", "i64", 32), ("u8", "u32", 64),
            ("u64", "u128", 32), ("i32", "i128", 64), ("usize", "u16", 32),
            ("i32", "i8", 32), ("u16", "u64", 64),
        ):
            changed = "\n".join(
                line if line.startswith("public main") else re.sub(rf"\b{old}\b", new, line)
                for line in source.split("\n"))
            if changed != source:
                yield f"{name}-{old}-{new}", changed, 65520, width
    if sample:
        raise ValueError(f"missing sources {sorted(sample)}")


def requests(survey):
    for group, selection in (("controls", controls()), ("flow", flow())):
        for name, source, view in selection:
            for width in (64, 32):
                yield group, name, source, view, width
    if survey:
        for row in substitutions(survey):
            yield "substitutions", *row


def response(data, view, ada=False):
    first, body = data.split(b"\n", 1)
    if int(first):
        if len(body.splitlines()) != int(first):
            raise ValueError("incomplete refusal")
        return "refusal", data
    if view == 65522:
        # Discovery order is private. Preserve order inside each record.
        data = first + b"\n" + b"".join(sorted(body.splitlines(keepends=True)))
    if view == 65520:
        if not body:
            raise ValueError("missing unit")
        if ada:
            data += body  # One full-size and one exact-fit fill.
    return "accepted", data


def compare(reference, program, output, survey):
    output.mkdir()
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < 32 << 20:
        resource.setrlimit(resource.RLIMIT_STACK, (32 << 20, hard))

    def probe(request):
        group, name, source, view, width = request
        project = host(source) if isinstance(source, str) else source
        data = (view - (width == 32)).to_bytes(2, "big") + frame(project)
        key = f"{group}-{name}-{view}-{width}"

        def run(binary):
            return subprocess.run([binary], input=data, capture_output=True, timeout=90)

        ada = run(reference)
        if ada.returncode or not ada.stdout:
            (output / f"{key}.err").write_bytes(ada.stderr)
            return "no reference", b""
        status, expected = response(ada.stdout, view, True)
        if group == "controls" and name.startswith("sink-"):
            expected_codes = [302] if name[5:] in cases.REFUSED else []
            if name.startswith("sink-slice-"):
                expected_codes = [337, 302] if name == "sink-slice-same" else [337]
            codes = [int(line.split()[0]) for line in expected.splitlines()[1:]] if status == "refusal" else []
            if codes != expected_codes:
                raise ValueError(f"{key}: expected {expected_codes}, got {codes}")
        result = run(program)
        if not result.returncode and response(result.stdout, view)[1] == expected:
            return status, expected
        for suffix, blob in (("in", data), ("ada", expected), ("landin", result.stdout), ("err", result.stderr)):
            (output / f"{key}.{suffix}").write_bytes(blob)
        return ("exhausted" if result.returncode == 4 else
                f"exit {result.returncode}" if result.returncode else "different"), expected

    counts = {}
    digest = hashlib.sha256()
    rows = list(requests(survey))
    failed = False
    with ThreadPoolExecutor(6) as pool, (output / "results.tsv").open("w") as log:
        for (group, name, _, view, width), (status, data) in zip(rows, pool.map(probe, rows)):
            counts.setdefault((group, width), Counter())[status] += 1
            print(group, name, view, width, status, sep="\t", file=log)
            digest.update(data)
            if status not in ("accepted", "refusal") and (status != "no reference" or group == "controls"):
                failed = True
    for key, totals in counts.items():
        print(*key, dict(sorted(totals.items())))
    print(digest.hexdigest())
    if failed:
        raise SystemExit("semantic differences, see results.tsv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("native", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--survey", type=Path, help="also mutate 64-bit agreements from this results.tsv")
    args = parser.parse_args()
    compare(args.reference.resolve(), args.native.resolve(), args.output, args.survey)
