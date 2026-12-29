"""Compare verified post-layout IR and every shared placement fact."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib

import aggregate_cases
import inlining_cases
import lowering_cases
import motion_cases
import pipeline
import specialization_cases
import vector_cases


def cases():
    yield "across-call", """extern(c) other: (x: u32) -> (r: u32)
public f: (x: u32, y: u32) -> (r: u32) =
    r = (x +% y) +% other(y)
end f
"""
    # Rotation places the inner use of n before its outer test. The
    # only load of x sits five loops deep and must weigh exactly 8**4.
    yield "deep", ("""public deep: (n: u32, x: u32) -> (r: u32) =
    r = 0
""" + "".join(f"    mut {i}: u32 = 0 while {i} < n do\n" for i in "abcde")
                    + "    r = r +% n +% x\n"
                    + "".join(f"    {i} = {i} +% 1 end while\n" for i in "edcba")
                    + "end deep\n")
    # Inlining introduces a binding which in-place parameter passing
    # moves onto the incoming address. It can use a register at speed.
    yield "forward", dict(aggregate_cases.probes())["forward"]
    motion = dict(motion_cases.probes())
    inline = dict(inlining_cases.extra())
    for name in ("nested", "layout-across-call", "home"):
        yield name, motion[name]
    for name in ("assembly", "inline-copies-trap-in-place", "arguments", "shared-half"):
        yield name, inline[name]
    for name, source, _ in lowering_cases.cases():
        if name in ("ops-switch", "ops-export", "ops-c-abi", "loop-slice", "loop-field",
                    "inst-erased", "sh-index", "variant-local-tag", "variant-module-alias"):
            yield name, source
    yield "across-try", dict(specialization_cases.extra())["across-try"]
    yield "copy", dict(vector_cases.probes())["copy"]


def coverage(key, data):
    rows = pipeline.records(data)
    if rows[:2] != [[0], [27]]:
        raise ValueError(f"{key}: no verified snapshot")
    counts = Counter(aliases=sum(r[0] == 12 and bool(r[2]) for r in rows))
    items = {}
    for row in rows:
        if row[0] == 1:
            code = []
            items[len(items) + 1] = code
        elif row[0] == 4:
            code.append(row)
        elif row[0] == 39:
            break
    cursor = iter(r for r in rows if r[0] >= 39)
    for item, code in items.items():
        if not code:
            continue
        if next(cursor) != [39, item]:
            raise ValueError(f"{key}: missing routine {item}")
        counts["routines"] += 1
        policies = []
        for policy in range(8):
            tag, mode, c, assembly, traffic, slots, values, blocks, before = next(cursor)
            if (tag, mode, values, before) != (40, policy, len(code), 0):
                raise ValueError(f"{key}: bad placement header")
            cells = [next(cursor) for _ in range(slots)]
            uses = [next(cursor) for _ in code]
            order = [next(cursor) for _ in code]
            heads = [next(cursor) for _ in range(blocks)]
            policies.append(cells)
            if policy != 7:
                continue
            counts.update(slots=slots, values=values, blocks=blocks, assembly=assembly, c_entries=c)
            for slot, cell in enumerate(cells, 1):
                plain, debug, carriers, _, vectors = (p[slot - 1] for p in policies[:5])
                counts["debug_spans"] += debug[9:] != plain[9:] and debug[9:] == [0, values]
                if carriers[1] > plain[1]:
                    if not any(r[0] == 12 and r[1] == item and r[6:8] == [2, slot]
                               and not r[-4] for r in rows):
                        raise ValueError(f"{key}: freed a slot without a carried alias")
                    counts["carriers"] += 1
                counts["vectors"] += vectors[1] > plain[1]
                counts["weighted"] += cell[4] > cell[3]
                counts["clamped"] += cell[2] == 2 and cell[4] == 4096 and "-deep-" in key
                if cell[8] and cell[7] != uses[order[cell[5] - 1][1] - 1][1]:
                    counts["reordered_slots"] += 1
            counts["heads"] += sum(h[1] for h in heads)
            counts["within"] += sum(h[2] for h in heads)
            for pos, (_, identity, calls) in enumerate(order, 1):
                op = code[identity - 1][2]
                _, block, start, last, store, home, crosses = uses[identity - 1]
                if start != pos or last < pos or block != code[identity - 1][1]:
                    raise ValueError(f"{key}: wrong layout map")
                counts["moved"] += pos != identity
                counts["crossings"] += crosses
                counts["addressed"] += home
                counts["next_store"] += 0 < store < 2147483647
                counts["receivers"] += op == 64
                counts["switches"] += op == 13 and calls > before
                counts["c_direct"] += op == 66 and home
                counts["c_indirect"] += op == 67 and home
                before = calls
    if next(cursor, None) is not None or not counts["routines"]:
        raise ValueError(f"{key}: incomplete comparison")
    return counts


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, source, target, index, profile = request
        key = f"placement-{target}-{name}-{profile}"
        base = 65371 if target == "x86_64" else 65367
        data = (base - index).to_bytes(2, "big") + frame(host(source))
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        counts = coverage(key, expected)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
        return counts, expected

    profiles = ("none", "size", "speed", "speed-debug")
    requests = [(name, source, target, i, profile) for name, source in cases()
                for target in ("x86_64", "arm64")
                for i, profile in enumerate(profiles)]
    total = Counter()
    digest = hashlib.sha256()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, expected in pool.map(check, requests):
            total.update(counts)
            digest.update(expected)
    print("hosted placement", len(requests), dict(total), digest.hexdigest(), flush=True)
    for required in ("aliases", "assembly", "c_entries", "debug_spans", "carriers", "vectors",
                     "weighted", "clamped", "reordered_slots",
                     "heads", "within", "receivers", "moved", "crossings", "next_store", "switches", "c_direct", "c_indirect"):
        if not total[required]:
            raise ValueError(f"missing placement coverage: {required}")
