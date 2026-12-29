"""Compare hosted plans with Ada and check the optional explanation."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import product

import allocation
import arm_reference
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


def vector_pressure(count):
    names = [f"s{i}" for i in range(count)]
    return ("public pressure: (n: usize) -> (r: f64) =\n"
            + "".join(f"    mut {s}: [2]f64 = zeroed\n" for s in names)
            + "    for k in 0..<n do\n"
            + "".join(f"        {s} = {s} + {s}\n" for s in names)
            + "    end for\n    r = " + " + ".join(f"{s}[0]" for s in names)
            + "\nend pressure\n")


def arm_cases():
    sources = {name: src for name, src, system, _, _ in cases() if system == "linux"}
    sources["saved-assembly"] = """public machine: (a: i32) -> (r: i32) =
    r = assembler.block("add {r}, {x}, #1 // x18", in x: i32 at general = a, out r: i32 at general, out _ at x19, out _ at v8)
end machine
"""
    sources["indexed"] = """public indexed: (a: [][2]f64) -> (r: f64) =
    x := a[0]
    cols := a[1]
    u: [2]f64 = [of cols[1]]
    f := compiler.fused_multiply_add(x, u, x)
    r = f[0]
end indexed
"""
    sources["vector-call"] = """extern(c) other: (x: f64) -> (r: f64)
public across: (a: []f64, n: usize) -> (r: f64) =
    mut s: [2]f64 = zeroed
    for p in 0..<n do
        s = s + other(a[p])
    end for
    r = s[0] + s[1]
end across
"""
    for system, level, profile in product(allocation.ARM_SYSTEMS, allocation.ARM_LEVELS,
                                          allocation.PROFILES):
        if allocation.supported(system, level):
            yield "copy", sources["copy"], system, level, profile
    for system, profile in product(allocation.ARM_SYSTEMS[1:], allocation.PROFILES):
        yield "ops-c-abi", sources["ops-c-abi"], system, "armv8-a", profile
    for name, src in sources.items():
        if name != "copy":
            for profile in allocation.PROFILES:
                yield name, src, "linux", "armv8-a", profile
    for count in (28, 30):
        yield f"vectors-{count}", vector_pressure(count), "linux", "armv8-a", "speed"
    yield from frame_edges("armv8-a")


def frame_edges(level):
    for size in (2**31 - 16, 2**31 - 15, 2**31):
        src = f"public edge: () -> none =\n    mut bytes: [{size}]u8\nend edge\n"
        yield f"edge-{size}", src, "linux", level, "none"


def arm_controls(key, name, profile, rows, notes, count):
    if name == "ninth" and not any(
            "slot=9 location=home#9(" in line and line.endswith("rule=save-threshold")
            for line in notes):
        raise ValueError(f"{key}: a ninth argument alone cannot justify a save")
    if name == "saved-assembly" and not any(r[0] == 45 and r[9] and r[19] for r in rows):
        raise ValueError(f"{key}: missing declared x19 or d8 save")
    if name == "indexed" and profile == "none":
        if not any("location=frame(" in line and line.endswith("rule=unoptimized-home")
                   for line in notes):
            raise ValueError(f"{key}: missing unnumbered reference vector cell")
    if profile != "speed":
        return
    if name in ("float-call", "across-call"):
        reg = "v8" if name == "float-call" else "x19"
        if not any(f"value=3 location={reg} live=3..6 rule=saved-across-call" in line for line in notes):
            raise ValueError(f"{key}: missing preserved register across call")
    if name == "copy" and not any(r[:3] == [47, 3, 16] for r in rows):
        raise ValueError(f"{key}: missing NEON vector value")
    if name == "vector-call" and not any("location=home#" in line and
                                         line.endswith("rule=vector-call") for line in notes):
        raise ValueError(f"{key}: a whole vector cannot survive the call")
    if name == "indexed":
        if (count["indexed-product"] != 2 or not any(r[0] == 47 and r[6] == 2 for r in rows)
                or not any("value=14 location=v19 live=14..17 " in line for line in notes)):
            raise ValueError(f"{key}: missing indexed product or extended source")
    if name.startswith("vectors-"):
        slots = {r[3] for r in rows if r[:3] == [46, 3, 16]}
        spills = sum(r[:3] == [47, 1, 16] for r in rows)
        if ((name == "vectors-28" and (len(slots) != 28 or spills))
                or (name == "vectors-30" and (len(slots) != 29 or not spills
                                             or not count["no-free-interval"]))):
            raise ValueError(f"{key}: unexpected vector pressure")


def assembly_refusals(reference, programs, output, host, frame, run):
    for name, template, extra in (
            ("reserved", "add {y}, {x}, w18", ""),
            ("undeclared", "add {y}, {x}, w19", ""),
            ("alias", r"mov {y}, {x}\nfmov d8, d0", ""),
            ("fixed", "mov {y}, {x}", ", out _ at x18"),
            ("duplicate", "mov {y}, {x}", ", out _ at x25, out _ at x25"),
            ("width", "mov {y}, {x}", ", out _ at w19"),
            ("branch", r"b.eq {x}\nmov {y}, {x}", ""),
            ("separator", "mov {y}, {x} %% nop", "")):
        src = ("public f: (a: u64) -> (r: u64) =\n"
               f'    r = assembler.block("{template}", in x: u64 at general = a, '
               f"out y: u64 at general{extra})\nend f\n")
        key = f"arm64-assembly-{name}"
        data = allocation.request("linux", "armv8-a", "speed", False, frame(host(src)))
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        if not expected.startswith(b" 1\n 330 "):
            raise ValueError(f"{key}: expected one L0330 diagnostic")
        for label, command in programs.items():
            if run(command, output / f"{key}.{label}", data) != expected:
                raise ValueError(f"{key}: {label} diagnostic differs from Ada")


def compare(reference, programs, output, host, frame, run):
    observed = arm_reference.build(output / "arm-observation", reference)
    assembly_refusals(observed, programs, output, host, frame, run)
    compare_plans(observed, programs, output, host, frame, run, True)
    compare_plans(reference, programs, output, host, frame, run, False)


def compare_plans(reference, programs, output, host, frame, run, arm):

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
        refused = name.startswith("edge-") and int(name[5:]) > 2**31 - 16
        tag = 51 if refused else 45
        if rows[:2] != [[0], [27]] or not any(r[0] == tag for r in rows):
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
            if name in ("inline-copies-trap-in-place", "arguments", "across-try", "assembly"):
                crowded = allocation.request(system, level, profile, True, body, crowded=True)
                if run(command, output / f"{key}.crowded.{label}", crowded) != data:
                    raise ValueError(f"{key}: name buckets changed {label} report")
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
        if refused:
            count["refused"] += 1
        elif name.startswith("edge-") and not any(r[0] == 45 and r[8] == 2**31 - 16 for r in rows):
            raise ValueError(f"{key}: missing largest aligned frame")
        keys = [line.split()[0] for line in notes]
        if keys != sorted(keys):
            raise ValueError(f"{key}: report not in symbol order")
        if name == "across-try":
            symbols = [pipeline.symbol(r) for r in pipeline.records(decisions) if r[0] == 31]
            order = ["/arg#2", "/main#3", "/take#1", "/use#4"]
            if symbols == order or list(dict.fromkeys(keys)) != order:
                raise ValueError(f"{key}: expected four symbols reordered from declaration order")
        if arm:
            arm_controls(key, name, profile, rows, notes, count)
            return count, expected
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

    # Keep these controls separate from the two recorded plan digests.
    if arm:
        args = ", ".join(f"a{i}: u64" for i in range(9))
        src = f"public f: ({args}) -> (r: u64) = r = a8 + a8 end f\n"
        check(("ninth", src, "linux", "armv8-a", "speed"))
        print("arm64 assembly refusals 8, save threshold 1", flush=True)
    else:
        for edge in frame_edges("x86-64-v3"):
            check(edge)
        print("x86 frame edges 3", flush=True)

    requests = list(arm_cases() if arm else cases())
    total = Counter()
    digest = hashlib.sha256()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for count, expected in pool.map(check, requests):
            total.update(count)
            digest.update(expected)
    print("arm64 allocation" if arm else "x86 allocation", len(requests), dict(total), digest.hexdigest(), flush=True)
    if arm:
        for required in ("saves", "spill_homes", "reused", "fields", "register-pressure",
                         "free-v", "pinned-alias", "no-free-interval", "take-vector",
                         "indexed-product", "vector-call", "refused", "deferred-store"):
            if not total[required]:
                raise ValueError(f"missing arm64 coverage: {required}")
        return
    for required in ("saves", "spill_homes", "reused", "fields", "register-pressure", "abi-address",
                     "free-sse", "sse-call-crossing", "pinned-alias", "no-free-interval",
                     "live-across-call", "rewrite-chain", "read-in-place", "immediate"):
        if not total[required]:
            raise ValueError(f"missing allocation coverage: {required}")
