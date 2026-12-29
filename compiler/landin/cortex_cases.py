"""Compare Cortex-M transport, frame plans, instructions and object files."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib

import aggregate_cases
import allocation_cases
import cortex_reference
import lowering_cases
import pipeline
import placement_cases
import rv_cases
import target_abi_cases

NAKED = 'public extern(naked) tick: () -> none = assembler.block("bx lr") end tick\n'
IRQ = """public extern(interrupt) tick: () -> none = end tick
"""
FLOAT = """public mix: (a: f32, b: f64, c: f32, d: u32, e: u64) -> (v: f64) =
    v = f64(a + c) + b + f64(d) + f64(e)
end mix
public relay: (f: (a: f32, b: f64, c: f32, d: u32, e: u64) -> (v: f64),
               a: f32, b: f64, c: f32, d: u32, e: u64) -> (v: f64) =
    v = f(a, b, c, d, e) + mix(a, b, c, d, e)
end relay
"""
WIDEN = """public widen: (a: u32, b: i32, c: u8) -> (v: i64) =
    v = i64(a) +% i64(b) +% i64(c)
end widen
"""
AGGREGATE = """pair: type = struct a: u32 b: u64 end pair
public echo: (p: pair, n: u64) -> (r: pair) =
    r = (a: p.a, b: p.b +% n)
end echo
public relay: (f: (p: pair, n: u64) -> (r: pair), p: pair) -> (r: pair) =
    r = f(echo(p, 1), 2)
end relay
"""
INDEXED = """public change: (inout a: [8]u32, i: usize, n: u32) -> (r: u32) =
    a[i] = a[i] +% n
    r = a[i]
end change
"""
DECLARED = """public keep: () -> none =
    assembler.block("nop", out _ at d9, out _ at d12)
end keep
"""


def large(size):
    # An uninitialized array without any uses occupies no frame space.
    return f"public edge: () -> none =\n    mut bytes: [{size}]u8 = zeroed\nend edge\n"


def edge_call(size):
    return f"""public five: (a: u32, b: u32, c: u32, d: u32, e: u32) -> none = end five
public push: () -> none =
    mut bytes: [{size}]u8 = zeroed
    five(1, 2, 3, 4, 5)
end push
"""


def cases():
    common = {
        "boundary": rv_cases.boundary(), "outgoing": rv_cases.outgoing(),
        "native-float": FLOAT, "record": AGGREGATE, "widen": WIDEN,
        "pair": allocation_cases.pressure("u64", "+%"),
        "float": allocation_cases.pressure("f64", "+"),
        "indexed": INDEXED, "naked": NAKED, "interrupt": IRQ, "prepared": rv_cases.PREPARE + IRQ,
        "alias": dict(aggregate_cases.probes())["indirect-overlap"],
        "assembly": 'public f: () -> none = assembler.block("nop") end f\n',
    }
    common.update((n, s) for n, s, _ in target_abi_cases.cases("cortex-base")
                  if n in ("split", "holes", "flatten"))
    common.update((n, s) for n, s, _ in lowering_cases.cases()
                  if n in ("packed-fields", "packed-array-snapshot", "packed-construction"))
    extra = dict(placement_cases.cases())
    for cpu, (_, core) in enumerate(cortex_reference.PROFILES):
        for objective in range(3):
            for name, source in common.items():
                yield cpu, objective, name, source
            if objective:
                for size in (4072, 4073, 2**32 - 64, 2**32 - 63):
                    yield cpu, objective, f"frame-{size}", large(size)
            if core == "M7-vfp":
                yield cpu, objective, "declared", DECLARED
            if core in ("M0", "M7-vfp"):
                for name in ("inst-erased", "arguments", "forward", "across-call", "across-try",
                             "nested", "deep", "loop-slice", "loop-field", "home", "ops-switch"):
                    yield cpu, objective, name, extra[name]
                yield cpu, objective, "loop", rv_cases.GAP
        for size in (4072, 4073, 8193, 2**32 - 64, 2**32 - 63):
            yield cpu, 0, f"frame-{size}", large(size)
        # Another 36 bytes of homes and eight bytes for the fifth word.
        yield cpu, 0, "suffix-fit", edge_call(2**32 - 64 - 36 - 8)
        yield cpu, 0, "suffix-over", edge_call(2**32 - 64 - 36 - 7)


def split(trace):
    trace, separator, _ = trace.partition(b"\n\n")
    if separator:
        trace += b"\n"
    expected = bytearray()
    effects = bytearray()
    for line in trace.splitlines(keepends=True):
        if line.startswith((b" 90 ", b" 91 ")):
            for n in line.split():
                effects.extend(int(n).to_bytes(2, "big"))
        else:
            expected.extend(line)
    return bytes(expected), bytes(effects)


def coverage(key, name, hard, rows):
    if rows[:2] != [[0], [27]] or not any(r[0] == 80 for r in rows):
        raise ValueError(f"{key}: no verified routine")
    counts = Counter(requests=1)
    final = {}
    moves = []
    for row in rows:
        tag = row[0]
        if tag == 80:
            counts["refused"] += not row[2]
            counts["over_budget"] += row[2] and not row[3]
        elif tag == 82:
            _, site, callee, failure, gp, stack, staged, vfp = row
            if gp > 4 or stack % 8 or staged % 8 or vfp != hard:
                raise ValueError(f"{key}: wrong bank or alignment")
            counts["calls" if site else "entries"] += 1
            counts["indirect"] += callee == 4
            counts["errors"] += bool(failure)
            moves.append([])
        elif tag == 83:
            _, index, _, core, words, fp, slots, offset, size, _ = row
            if index != len(moves[-1]) or core + words > 4 or fp + slots > 16 or offset % 4:
                raise ValueError(f"{key}: invalid location")
            moves[-1].append(row)
            counts["splits"] += bool(words and size)
            counts["stack_parts"] += bool(size)
            counts["vfp_parts"] += bool(slots)
        elif tag == 88:
            if row[2] != 12:
                raise ValueError(f"{key}: wrong status register")
            counts["failures"] += row[3]
        elif tag == 84:
            if row[4] != (528 if hard else 384) or row[14] % 8 or row[16] % 8 or row[18] % 4:
                raise ValueError(f"{key}: wrong frame alignment or margin")
            final[row[1]] = row
            counts["attempts"] += 1
        elif tag in (86, 87):
            counts["placements"] += bool(row[1])
            counts["pairs"] += bool(row[2])
    counts["frames"] = len(final)
    if name == "naked" and (counts["entries"] != 1 or final):
        raise ValueError(f"{key}: a naked entry must have no frame")
    if counts["entries"] != counts["frames"] + (name == "naked"):
        raise ValueError(f"{key}: missing frame")
    for row in final.values():
        counts["spills"] += row[11]
        counts["high_saves"] += bool(row[8])
        counts["vfp_saves"] += bool(row[7])
    if name.startswith("frame-"):
        size = int(name.split("-")[1])
        expected = [80, 1, 0] if size > 2**32 - 64 else [80, 1, 1, int(size <= 4072)]
        if [r for r in rows if r[0] == 80] != [expected]:
            raise ValueError(f"{key}: wrong side of frame limit")
    if name.startswith("suffix-"):
        expected = [80, 2, 1, 0] if name == "suffix-fit" else [80, 2, 0]
        if [r for r in rows if r[:2] == [80, 2]] != [expected]:
            raise ValueError(f"{key}: call suffix crosses the address limit")
        if name == "suffix-fit" and (final[2][9] != 8 or final[2][13:15] != [65535, 65464]):
            raise ValueError(f"{key}: missing outgoing space for the fifth word")
    if name == "native-float":
        actual = [r[3:7] for r in moves[0][:4]]
        expected = ([[4, 0, 0, 2], [4, 0, 0, 1], [4, 0, 2, 2], [4, 0, 1, 1]] if hard else
                    [[0, 2, 16, 0], [0, 1, 16, 0], [2, 2, 16, 0], [4, 0, 16, 0]])
        if actual != expected:
            raise ValueError(f"{key}: f32/f64 backfill or pair alignment")
    if name == "record" and moves[0][0][2:5] != [1, 0, 1]:
        raise ValueError(f"{key}: missing hidden result in r0")
    if name == "split" and moves[-1][4][3:9] != [3, 1, 16, 0, 0, 4]:
        raise ValueError(f"{key}: record must straddle r3 and sp")
    if name.startswith("packed-"):
        depth = 0 if name == "packed-fields" and "-M0-" not in key else 16
        if final[1][9] != depth:
            raise ValueError(f"{key}: wrong packed store depth")
    if name == "declared" and final[1][6:8] != [9, 12]:
        raise ValueError(f"{key}: sparse VFP clobbers must save the whole run")
    if name in ("interrupt", "prepared"):
        kept = 8 if name == "prepared" else 0
        if not any(r[2:4] == [0, kept] and r[18] == 24 + kept for r in final.values()):
            raise ValueError(f"{key}: interrupt record or saved stack limit missing")
    return counts


def compare(reference, programs, output, host, frame, run):
    observer = cortex_reference.build(output / "cortex-observer", reference)

    def check(task):
        cpu, objective, name, source = task
        _, core = cortex_reference.PROFILES[cpu]
        key = f"cortex-{core}-{objective}-{name}"
        tag = 64195 - cpu * 3 - objective
        data = tag.to_bytes(2, "big") + frame(host(source))
        (output / f"{key}.in").write_bytes(data)
        expected, effects = split(run([observer], output / f"{key}.trace", data))
        (output / f"{key}.ada").write_bytes(expected)
        counts = coverage(key, name, core == "M7-vfp", pipeline.records(expected))
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data + effects) != expected:
                raise ValueError(f"{path} differs from Ada")
            if name in ("boundary", "record", "native-float"):
                crowded = (tag - 15).to_bytes(2, "big") + data[2:] + effects
                if run(command, output / f"{key}.crowded.{label}", crowded) != expected:
                    raise ValueError(f"{key}: hash order changed {label}")
        return cpu, counts, expected

    digest = hashlib.sha256()
    totals = [Counter() for _ in cortex_reference.PROFILES]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for cpu, counts, expected in pool.map(check, cases()):
            digest.update(expected)
            totals[cpu].update(counts)
    for (_, core), counts in zip(cortex_reference.PROFILES, totals):
        print(core, dict(counts), flush=True)
        for field in ("entries", "calls", "indirect", "errors", "failures", "splits", "stack_parts",
                      "placements", "spills", "refused", "over_budget"):
            if not counts[field]:
                raise ValueError(f"{core}: missing {field}")
        for field, required in (("pairs", core != "M0"), ("high_saves", core != "M0"),
                                ("vfp_parts", core == "M7-vfp"), ("vfp_saves", core == "M7-vfp")):
            if bool(counts[field]) != required:
                raise ValueError(f"{core}: unexpected {field} coverage")
    print("Cortex-M native", sum(totals, Counter()), digest.hexdigest(), flush=True)
    import thumb_cases
    thumb_cases.compare(observer, programs, output, host, frame, run)
