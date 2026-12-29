"""Compare complete x86 plans with Ada and check the optional explanation."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import product

import allocation
import lowering_cases
import pipeline
import placement_cases
import vector_cases


def pressure(kind, op):
    names = [f"a{i}" for i in range(20)]
    args = ", ".join(f"{n}: {kind}" for n in names)
    expr = f" {op} ".join(names)
    return f"public pressure: ({args}) -> (r: {kind}) = r = {expr} end pressure\n"


def cases():
    sources = dict(placement_cases.cases())
    vectors = dict(vector_cases.probes())
    for name, src, _ in lowering_cases.cases():
        if name in ("packed-fields", "packed-array-snapshot", "ops-sqrt", "lift-fma-vector"):
            sources[name] = src
        if name == "targets-registers":
            sources["saved-assembly"] = src.replace("rcx", "r13")
    for system, level, profile in product(allocation.SYSTEMS, allocation.LEVELS, allocation.PROFILES):
        yield "copy", sources["copy"], system, level, profile
    for system in allocation.SYSTEMS[1:]:
        for profile in allocation.PROFILES:
            yield "ops-c-abi", sources["ops-c-abi"], system, allocation.LEVELS[2], profile
    for name, src in list(sources.items()) + [
            ("gp", pressure("u64", "+%")), ("sse", pressure("f64", "+")),
            ("axpy", vectors["axpy"]), ("steps", vectors["steps-pair"]),
            ("float-call", """extern(c) other: (x: f64) -> (r: f64)
public f: (x: f64, y: f64) -> (r: f64) =
    r = (x + y) + other(y)
end f
""")]:
        if name != "copy":
            for profile in allocation.PROFILES:
                yield name, src, "linux", allocation.LEVELS[2], profile


def compare(reference, programs, output, host, frame, run):
    def check(task):
        name, src, system, level, profile = task
        key = f"allocation-{system}-{level}-{profile}-{name}"
        body = frame(host(src))
        plain, report = [allocation.request(system, level, profile, flag, body)
                         for flag in (False, True)]
        (output / f"{key}.in").write_bytes(plain)
        (output / f"{key}.notes.in").write_bytes(report)
        expected = run([reference], output / f"{key}.ada", plain)
        rows = pipeline.records(expected)
        if rows[:2] != [[0], [27]] or not any(r[0] == 45 for r in rows):
            raise ValueError(f"{key}: no verified plan")
        decisions = None
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, plain) != expected:
                raise ValueError(f"{path} differs from Ada")
            data = run(command, output / f"{key}.notes.{label}", report)
            if allocation.projection(data) != expected:
                raise ValueError(f"{key}: reporting changed {label} placement")
            if decisions is not None and data != decisions:
                raise ValueError(f"{key}: inconsistent decisions from {label}")
            decisions = data
        slots = sum(r[2] for r in rows if r[0] == 45)
        values = sum(r[3] for r in rows if r[0] == 45)
        notes = list(allocation.notes(decisions))
        if len(notes) != slots + values:
            raise ValueError(f"{key}: incomplete report")
        (output / f"{key}.txt").write_text("\n".join(notes) + "\n")
        count = Counter(routines=sum(r[0] == 45 for r in rows), slots=slots, values=values,
                        saves=sum(r[6] for r in rows if r[0] == 45),
                        spill_homes=sum(r[4] for r in rows if r[0] == 45 and profile != "none"))
        count["fields"] = sum(r[0] == 50 for r in rows)
        count["reused"] = sum(r[0] == 47 and r[1] == 1 for r in rows) - sum(
            r[4] for r in rows if r[0] == 45)
        for r in pipeline.records(decisions):
            if r[0] in (48, 49):
                count[allocation.RULES[r[3]]] += 1
        if name == "saved-assembly" and not any(r[0] == 45 and r[11] for r in rows):
            raise ValueError(f"{key}: missing r13 save")
        if profile == "speed":
            if name in ("gp", "sse"):
                limit = 10 if name == "gp" else 13
                args = [r for r in rows if r[0] == 46][:20]
                if (len({r[3] for r in args[:limit] if r[1] in (2, 3)}) != limit
                        or not all(r[1] == 1 for r in args[limit:])
                        or count["no-free-interval"] < 20 - limit):
                    raise ValueError(f"{key}: no competition for the last register")
            if name == "copy":
                width = 16 if level in allocation.LEVELS[:2] else 32
                if not any(r[:3] == [47, 3, width] for r in rows):
                    raise ValueError(f"{key}: no {width}-byte vector register")
            if name == "float-call" and not any(
                    "value=3 location=home#" in line and "live=3..6 rule=live-across-call" in line
                    for line in notes):
                raise ValueError(f"{key}: missing live float across call")
            if name == "across-call" and not any(
                    "value=3 location=%rbx live=3..6" in line for line in notes):
                raise ValueError(f"{key}: missing saved integer across call")
            if name == "loop-field":
                aliases = [r[7] for r in rows if r[0] == 12 and r[6] == 2 and r[-4]]
                if not aliases or not all(any(f" slot={slot} location=home#" in line and
                                              line.endswith("rule=pinned-alias")
                                              for line in notes) for slot in aliases):
                    raise ValueError(f"{key}: missing pinned alias")
        return count, expected

    requests = list(cases())
    total = Counter()
    digest = hashlib.sha256()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for count, expected in pool.map(check, requests):
            total.update(count)
            digest.update(expected)
    print("x86 allocation", len(requests), dict(total), digest.hexdigest(), flush=True)
    for required in ("saves", "spill_homes", "reused", "fields", "register-pressure", "abi-address",
                     "free-sse", "sse-call-crossing", "pinned-alias", "no-free-interval",
                     "live-across-call", "rewrite-chain", "read-in-place", "immediate"):
        if not total[required]:
            raise ValueError(f"missing allocation coverage: {required}")
