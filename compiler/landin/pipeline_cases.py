"""Compare complete verified units, decision records and observable behavior."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io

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
    stages = [(r[1], r[2]) for r in rows if r[0] == 32]
    if stages != [(i + 1, p) for i in range(items) for p in range(12)]:
        raise ValueError(f"{name}: missing pass boundary")
    report = list(pipeline.notes(data, profile))
    symbols = [line.split()[0] for line in report]
    if not symbols or symbols != sorted(symbols) or len(set(symbols)) != items:
        raise ValueError(f"{name}: unstable or ambiguous routine names")
    speed = bits == 64 and profile.startswith("speed")
    selected = [r for r in rows if r[0] == 15 and r[4]]
    copied = [r for r in rows if r[0] == 10 and not r[3]]
    refused = [r for r in rows if r[0] == 10 and r[3] == 9]
    packed = [r for r in rows if r[0] == 35 and r[3] in (8, 9) and r[5]]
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
    counts = Counter(items=items, copied=len(copied), specialized=len(selected),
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

    requests = [(n, s, bits, profile) for n, s in probes() for bits in (64, 32)
                for profile in pipeline.PROFILES]
    counts = Counter()
    digest = hashlib.sha256()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for totals, response in pool.map(check, requests):
            digest.update(response)
            counts.update(totals)
    print("pipeline", len(requests), "pairs", counts, digest.hexdigest(), flush=True)
