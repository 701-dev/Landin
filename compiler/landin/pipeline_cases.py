"""Compare complete verified units, decision records and observable behavior."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import os
import subprocess
import sys

import aggregate_cases
import aggregate_execution
import inlining_cases
import motion_cases
import pipeline
import proof_behavior
import specialization_cases
import transport_cases
import vector_cases
import vector_execution


def probes():
    yield from proof_behavior.probes()
    for name in ("after-overlap", "generic", "result", "slice", "before-overlap", "zero"):
        yield name, dict(aggregate_cases.probes())[name]
    for name in ("weight", "budget"):
        yield name, dict(inlining_cases.extra())[name]
    for name in ("minimum", "cost-7", "float-loop", "float-call"):
        yield name, dict(motion_cases.probes())[name]
    for name in ("array-wide-lanes", "copy", "search-u8", "steps-trap", "steps-f64", "steps-budget"):
        yield name, dict(vector_cases.probes())[name]
    for name in ("across-try", "specialization-speed-growth"):
        yield name, dict(specialization_cases.extra())[name]
    yield "mixed-transport", dict(transport_cases.cases())["mixed-transport"]


def coverage(name, bits, profile, data):
    rows = pipeline.records(data)
    if rows[0] != [0] or rows.count([26]) != 1 or rows.count([27]) != 1:
        raise ValueError(f"{name}: no verified pair")
    cut = rows.index([27])
    before = [r for r in rows[2:cut] if r[0] < 10 or r[0] in (11, 12, 13, 14, 20)]
    after = rows[cut + 1:]
    items = sum(r[0] == 1 for r in after)
    for unit in (before, after):
        tags = Counter(r[0] for r in unit)
        if not items or tags[1] != items or not tags[4] or tags[4] != tags[20]:
            raise ValueError(f"{name}: missing instructions, effects or symbols")
    unused = sum(r[0] == 36 for r in after)
    if unused and profile == "speed-debug":
        raise ValueError(f"{name}: dropped debug home")
    stages = [(r[1], r[2]) for r in rows if r[0] == 32]
    if stages != [(i + 1, p) for i in range(items) for p in range(12)]:
        raise ValueError(f"{name}: missing pass boundary")
    report = list(pipeline.notes(data, profile, bits))
    symbols = [line.split()[0] for line in report]
    if not symbols or symbols != sorted(symbols) or len(set(symbols)) != items:
        raise ValueError(f"{name}: unstable or ambiguous routine names")
    speed = bits == 64 and profile.startswith("speed")
    selected = [r for r in rows if r[0] == 15 and r[4]]
    copied = [r for r in rows if r[0] == 10 and not r[3]]
    refused = [r for r in rows if r[0] == 10 and r[3] == 9]
    packed = [r for r in rows if r[0] == 35 and r[3] in (8, 9) and r[5]]
    if bits == 64 and profile == "speed":
        required = {"minimum": (6, 0), "cost-7": (6, 4), "float-loop": (7, 0),
                    "float-call": (7, 2), "after-overlap": (10, 0), "array-wide-lanes": (4, 0)}
        if name in required and not any(r[0] == 35 and tuple(r[3:5]) == required[name] for r in rows):
            raise ValueError(f"{name}: missing site decision")
        if name == "cost-7" and not any("reason=arm-cost" in line and "cost=7 limit=6" in line
                                        for line in report):
            raise ValueError("missing arm limit")
    if len(copied) != sum(r[0] == 11 for r in after) and name == "budget":
        raise ValueError("missing copy origins")
    if name == "budget" and speed and (not refused or not copied):
        raise ValueError("did not exhaust inlining budget")
    if name == "steps-budget" and speed and not any(
            r[0] == 35 and r[3:5] == [9, 2] and r[6] > r[7] == 512 for r in rows):
        raise ValueError("missing step copy limit")
    if name == "across-try" and bool(selected) != (profile not in ("none", "speed-off")):
        raise ValueError("wrong specialization decision")
    if name in ("copy", "search-u8", "steps-f64", "steps-trap") and bool(packed) != speed:
        raise ValueError(f"{name}: unexpected vector decision")
    counts = Counter(items=items, unused=unused, copied=len(copied), specialized=len(selected),
                     refused=len(refused), vectorized=len(packed), notes=len(report))
    counts.update(proof_behavior.coverage(name, bits, profile, [r for r in after if r[0] < 30]))
    if name in ("after-overlap", "before-overlap", "zero"):
        result = aggregate_execution.execute(before)
        if result != aggregate_execution.execute(after):
            raise ValueError(f"{name}: changed result or writes")
        counts["executions"] += 1
    if packed:
        counts["executions"] += vector_execution.compare(
            name, profile, before, after, 16 if name == "search-u8" else 32)
    return counts


def compare(reference, programs, output, host, frame, run):
    source = output / "arm-cost.ldn"
    source.write_text(dict(motion_cases.probes())["cost-7"])
    command = [sys.executable, "-B", pipeline.__file__, output / "x86_64", source]

    def cli(seed, *args):
        return subprocess.run(command + list(args), capture_output=True, check=True,
                              env=dict(os.environ, PYTHONHASHSEED=seed), timeout=120)

    quiet = cli("1")
    first = cli("2", "--notes")
    again = cli("3", "--notes")
    if (quiet.stderr or not quiet.stdout or quiet.stdout != first.stdout or
            first.stdout != again.stdout or first.stderr != again.stderr or
            b"reason=arm-cost" not in first.stderr or b"cost=7 limit=6" not in first.stderr):
        raise ValueError("unstable CLI output or missing arm budget")

    def check(case):
        name, source, bits, profile = case
        key = f"pipeline-{name}-{bits}-{profile}"
        body = frame(host(source))
        enabled = pipeline.request(profile, bits, True, body)
        quiet = pipeline.request(profile, bits, False, body)
        (output / f"{key}.in").write_bytes(enabled)
        expected = run([reference], output / f"{key}.ada", enabled)
        first = None
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            observed = run(command, path, enabled)
            if pipeline.projection(observed, decisions=True) != expected:
                raise ValueError(f"{path}: IR or decisions differ from Ada")
            if first is None:
                first = observed
            elif first != observed:
                raise ValueError(f"{path}: nondeterministic pass report")
            plain = run(command, output / f"{key}.{label}-quiet", quiet)
            if plain != pipeline.projection(observed):
                raise ValueError(f"{path}: reporting changed output")
        try:
            return coverage(name, bits, profile, first), first
        except Exception as error:
            raise ValueError(f"{key}: {error}") from error

    # Isolate local substitution from simplification and layout. Only the
    # former can remove these whole copies after inlining and rehoming.
    for name, removed in (("after-overlap", 1), ("generic", 2), ("result", 1), ("slice", 1)):
        request = (65410).to_bytes(2, "big") + frame(host(dict(aggregate_cases.probes())[name]))
        key = f"substitution-{name}"
        expected = run([reference], output / f"{key}.ada", request)
        rows = pipeline.records(expected)
        cut = rows.index([27])
        copies = [sum(r[0] == 4 and r[2] == 22 for r in part) for part in (rows[:cut], rows[cut:])]
        if copies[0] - copies[1] != removed:
            raise ValueError(f"{key}: wrong copy count")
        for label, command in programs.items():
            if run(command, output / f"{key}.{label}", request) != expected:
                raise ValueError(f"{key}: {label} differs from Ada")
    print("local substitution: 4 inline comparisons", flush=True)
    requests = [(n, s, bits, profile) for n, s in probes() for bits in (64, 32)
                for profile in pipeline.PROFILES]
    counts = Counter()
    digest = hashlib.sha256()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for totals, response in pool.map(check, requests):
            digest.update(response)
            counts.update(totals)
    if not counts["unused"]:
        raise ValueError("never dropped an unused home")
    print("pipeline", len(requests), "pairs", counts, digest.hexdigest(), flush=True)


def controls(reader, host, frame):
    """Reject short reports, substitution scratch and forged slot provenance."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("not a translated reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    optimize = opt.optimize
    substitute = opt.read_local_copies
    cases = dict(probes())

    def drive(name, isolated=False, expected=0):
        body = frame(host(cases[name]))
        data = (65410).to_bytes(2, "big") + body if isolated else pipeline.request("speed", 64, True, body)
        stream = io.BytesIO(data)
        buf = bytearray()
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: buf.append(n) or n)
        status = ns["main"]()
        if status != expected:
            raise ValueError(f"{name}: control returned {status}, expected {expected}")
        return bytes(buf)

    for field in ("sizes", "sites"):
        def short_report(w, old, dest, options, work, report):
            if field == "sizes":
                report = report._replace(sizes=ns["view"](report.sizes, 0, 1))
            else:
                report = report._replace(sites=report.sites._replace(used=[]))
            optimize(w, old, dest, options, work, report)

        opt.optimize = short_report
        drive("minimum", expected=4)
    def clobber(w, old, dest, options, work, report):
        """Overwrite the status between its load and the selected failure test."""
        optimize(w, old, dest, options, work, report)
        for i in range(dest.used[0]):
            r = dest.items[i]
            for k in range(3, r.values - 1):
                at = r.value_base + k
                test = dest.values[at]
                select = dest.values[at + 1]
                if test.op != 59 or select.op != 75:
                    continue
                load = dest.values[at - 3]
                literal = dest.values[at - 2]
                saved = dest.values[at - 4]
                if (load.op, literal.op, saved.op) != (3, 0, 4):
                    raise ValueError("unexpected failure arm")
                # Redirect the selected literal to the other arm's value.
                # Reuse its instruction for an otherwise valid store of
                # the loaded U32, preserving the contiguous operand runs.
                dest.operands[select.start + 1] = dest.operands[select.start + 2]
                for pos in range(dest.used[4], literal.start, -1):
                    dest.operands[pos] = dest.operands[pos - 1]
                dest.operands[literal.start] = k - 2
                dest.used[4] += 1
                dest.values[at - 2] = saved._replace(payload=load.payload, start=literal.start)
                for pos in range(at - 1, dest.used[3]):
                    v = dest.values[pos]
                    dest.values[pos] = v._replace(start=v.start + 1)
                return
        raise ValueError("missing selected failure test")

    opt.optimize = clobber
    drive("across-try", expected=2)
    opt.optimize = optimize

    def shortages(*fields):
        for field in fields:
            def short_copy(w, t, s, work):
                substitute(w, t, s, work._replace(**{field: []}))

            opt.read_local_copies = short_copy
            drive("after-overlap", True, 4)
        opt.read_local_copies = substitute

    shortages("slots", "values", "state", "additions")

    def corrupt(w, t, s, work):
        substitute(w, t, s, work)
        for i in range(t.used[1]):
            cell = t.slots[i]
            if cell.local_kind:
                t.slots[i] = cell._replace(local_kind=16)
                return
        raise ValueError("no substituted slot")

    opt.read_local_copies = corrupt
    drive("after-overlap", True, 2)
    opt.read_local_copies = substitute
    normal = {name: drive(name, True) for name in ("after-overlap", "generic", "result", "slice")}
    # Force the bounded fallback on the same small, independently checked IR.
    bound = "local_copy_walk_bound = usize(1000000)"
    start = "def lc_epochs(b):"
    if source.count(bound) != 1 or source.count(start) != 1:
        raise ValueError("cannot instrument epoch walk")
    source = source.replace(bound, "local_copy_walk_bound = usize(0)")
    source = source.replace(start, start + "\n        epochs.append(True)")
    ns = {"epochs": []}
    exec(compile(source, str(reader), "exec"), ns)
    for name, response in normal.items():
        ns["epochs"].clear()
        if drive(name, True) != response or not ns["epochs"]:
            raise ValueError(f"{name}: epoch walk did not reproduce the substituted unit")
    opt = ns["optimization"]
    substitute = opt.read_local_copies
    shortages("blocks", "fills")
    print("pipeline controls", reader.name,
          "8 shortages, bad local kind, status clobber, 4 epoch walks", flush=True)
