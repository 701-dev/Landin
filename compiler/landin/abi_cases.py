"""Compare complete C plans on verified units, before selection."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path


TARGETS = ("linux-x86-64", "freebsd-x86-64", "windows-x86-64",
           "linux-arm64", "freebsd-arm64", "darwin-arm64", "windows-arm64")
FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures"


def cases():
    # The observer calls have different expected run-time answers across
    # systems. We compare the plans for the same source on every system.
    for name in ("r440-native-banks", "r440-native-aggregates", "r440-native-scalars",
                 "r440-native-varargs", "r440-native-nested-shape", "r440-native-callbacks",
                 "r440-native-callback-array-fields", "r440-varargs-pointer-callback",
                 "r490-distinct-c-roundtrip", "aapcs64-varargs-both-banks",
                 "darwin-stack-composite-slots", "darwin-varargs-stack-slots",
                 "windows-arm64-variadic-split", "windows-variadic-floats"):
        yield name, (FIXTURES / "abi" / name / "program.ldn").read_text(), 0
    yield "signatures", (FIXTURES / "positive/r440-c-signatures/program.ldn").read_text(), 0
    yield "homogeneous", """quad: type = layout(c) struct
    members: [4]f64
end quad
extern(c) echo: (a: quad, b: quad, c: quad) -> (r: quad)
public extern(c) test: (x: quad) -> (r: quad) =
    r = echo(x, x, x)
end test
""", 0
    for case, code in (("aggregate-tail", 346), ("label", 346), ("missing-fixed", 327)):
        name = "r440-c-variadic-" + case
        yield name, (FIXTURES / "negative" / name / "program.ldn").read_text(), code


def coverage(target, name, data, error):
    rows = [list(map(int, row.split())) for row in data.splitlines()]
    if error:
        if len(rows) != 2 or rows[0] != [1] or rows[1][0] != error:
            raise ValueError(f"{name}: expected L{error:04d}")
        return Counter(refusals=1)
    plans = [row for row in rows if row[0] == 1]
    parts = [row for row in rows if row[0] == 2]
    if (rows[0] != [0] or not plans or len(parts) != sum(p[3] + 1 for p in plans)
            or not any(p[2] for p in plans)):
        raise ValueError(f"{name}: missing entry or call plans")
    # Tag, index, bytes, alignment, aggregate, memory, indirect, FP width,
    # chunks, stack, offset, split, copy, then (class, register) per chunk.
    split = sum(r[11] for r in parts)
    if name == "windows-arm64-variadic-split" and bool(split) != (target == "windows-arm64"):
        raise ValueError(f"{target}: missing or spurious x7 split")
    if name == "homogeneous" and target.endswith("arm64"):
        if not any(r[1] == 0 and r[7:9] == [8, 4] and r[13:] == [2, 1, 2, 2, 2, 3, 2, 4]
                   for r in parts) or not any(r[9] and r[8] == 4 for r in parts):
            raise ValueError(f"{target}: missing HFA return or spill")
    calls = sum(bool(p[2]) for p in plans)
    return Counter(entries=len(plans) - calls, calls=calls, parts=len(parts),
                   stack=sum(r[9] for r in parts), splits=split, copies=sum(bool(r[12]) for r in parts))


def compare_plans(reference, programs, output, host, frame, run, requests, targets, first, inspect):
    def check(request):
        target, name, source, error = request
        key = f"abi-{target}-{name}"
        tag = first - targets.index(target)
        body = frame(host(source))
        data = tag.to_bytes(2, "big") + body
        collisions = (tag - len(targets)).to_bytes(2, "big") + body
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        counts = inspect(target, name, expected, error)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
            if run(command, path.with_suffix("." + label + "-collisions"), collisions) != expected:
                raise ValueError(f"{path}: hash chain changed ABI plan")
        return counts, expected

    digest = hashlib.sha256()
    total = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, expected in pool.map(check, requests):
            total.update(counts)
            digest.update(expected)
    return total, digest.hexdigest()


def compare(reference, programs, output, host, frame, run):
    # Plan parity alone would miss two promoted types in the same bank.
    # Tag 65520 also checks individual instructions and their origins.
    lowered = 0
    for name, source, error in cases():
        if error or ("var" not in name and name != "signatures"):
            continue
        key = f"abi-lowering-{name}"
        data = (65520).to_bytes(2, "big") + frame(host(source))
        expected = run([reference], output / f"{key}.ada", data)
        status, unit = expected.split(b"\n", 1)
        if int(status) or not unit:
            raise ValueError(f"{key}: no lowered unit")
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected + unit:
                raise ValueError(f"{path}: wrong lowering or refill")
        lowered += 1
    print("verified variadic lowering", lowered)
    requests = [(target, *case) for target in TARGETS for case in cases()]
    total, digest = compare_plans(reference, programs, output, host, frame, run,
                                  requests, TARGETS, 65385, coverage)
    print("hosted C ABI", len(requests), dict(total), digest)
