"""Compare verified IR, native transport and final RISC-V frame plans."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib

import aggregate_cases
import allocation_cases
import lowering_cases
import pipeline
import placement_cases
import rv_reference
import target_abi_cases


def boundary():
    # A pair cannot straddle a7 and the stack. The trailing word must
    # stay on the stack too. An indirect callee consumes no argument.
    types = ["u32"] * 7 + ["u64", "usize", "u64", "u32"]
    params = ", ".join(f"p{i}: {t}" for i, t in enumerate(types))
    args = ", ".join(f"p{i}" for i in range(len(types)))
    return f"""bad: atom
public task: ({params}) -> (value: u64) ! bad =
    fail bad when p0 == 0
    value = p7 +% p9
end task
public relay: (f: ({params}) -> (v: u64) ! bad, {params}) -> (value: u64) ! bad =
    a := try f({args})
    value = a +% try task({args})
end relay
"""


def outgoing():
    params = ", ".join(f"p{i}: u32" for i in range(20))
    args = ", ".join(f"p{i}" for i in range(20))
    return f"""public consume_all: ({params}) -> (value: u32) = value = p19 end consume_all
public caller: ({params}) -> (value: u32) = value = consume_all({args}) end caller
"""


FLOAT_OPS = {"ops-sqrt": 698, "lift-fma-vector": 700}


def cases():
    sources = dict(placement_cases.cases())
    aggregates = dict(aggregate_cases.probes())
    extra = {name: src for name, src, _ in lowering_cases.cases()
             if name in FLOAT_OPS or name in ("packed-fields", "packed-array-snapshot")}
    for i in range(len(rv_reference.LEVELS)):
        for profile in range(3):
            yield i, profile, "boundary", boundary()
            yield i, profile, "alias", aggregates["indirect-overlap"]
            yield i, profile, "pressure", allocation_cases.pressure("u64", "+%")
            yield i, profile, "large", large(8193)
            yield i, profile, "helper", """public quotient: (a: u64, b: u64) -> (r: u64) =
    r = a / b
end quotient
"""
            yield i, profile, "assembly", """public clobber: (seed: u32) -> (r: u32) =
    r = assembler.block("mv x27, {s}\\naddi {r}, x27, 1",
        in s: u32 at general = seed, out r: u32 at general, out _ at x27)
end clobber
"""
        yield i, 0, "outgoing", outgoing()
        for name in FLOAT_OPS:
            yield i, 2, name, extra[name]
        fixed = 44 if i >= 6 else 80
        for size in (4080 - fixed, 4081 - fixed, 2**31 - 16 - fixed, 2**31 - 15 - fixed):
            yield i, 0, f"frame-{size}", large(size)
        if i not in (0, 6):
            continue
        for profile in range(3):
            for name in ("copy", "forward", "across-try", "loop-slice", "loop-field",
                         "home", "across-call", "nested", "arguments"):
                yield i, profile, name, sources[name]
            for name in ("zero", "result", "array", "slice-barrier", "direct-apart"):
                yield i, profile, name, aggregates[name]
            yield i, profile, "float", allocation_cases.pressure("f64", "+")
            yield i, profile, "c-copy", next(s for n, s, _ in target_abi_cases.cases(
                "rv32" if i else "linux-rv64") if n == "flatten")
            yield i, profile, "gap", GAP
            for name in ("packed-fields", "packed-array-snapshot"):
                yield i, profile, name, extra[name]


def large(size):
    return f"public edge: () -> none =\n    mut bytes: [{size}]u8\nend edge\n"


def split(raw):
    effects = bytearray()
    plan = bytearray()
    for line in raw.splitlines(keepends=True):
        if line.startswith((b" 90 ", b" 91 ")):
            row = list(map(int, line.split()))
            if len(row) != 5:
                raise ValueError(f"malformed selection trace: {line}")
            for n in row:
                effects.extend(n.to_bytes(2, "big"))
        else:
            plan.extend(line)
    return bytes(plan), bytes(effects)


def coverage(key, cpu, profile, name, rows):
    pairs = cpu >= 6
    if pairs and name in FLOAT_OPS:
        if len(rows) != 2 or rows[0] != [1] or rows[1][0] != FLOAT_OPS[name]:
            raise ValueError(f"{key}: wrong RV32 floating-point diagnostic")
        return
    if rows[:2] != [[0], [27]] or not any(r[0] == 80 for r in rows):
        raise ValueError(f"{key}: no verified routine")
    if name == "outgoing" and not any(r[0] == 84 and r[7] == 96 and r[12] for r in rows):
        raise ValueError(f"{key}: missing outgoing stack check")
    if name.startswith("frame-"):
        size = int(name.split("-")[1])
        used = size + (44 if pairs else 80)
        expect = [80, 1, 0] if used > 2**31 - 16 else [80, 1, 1, int(used <= 4080)]
        if [r for r in rows if r[0] == 80] != [expect]:
            raise ValueError(f"{key}: wrong frame limit")
    if name == "boundary":
        bank = 7 if pairs else 8
        entry = [r for r in rows if r[0] == 83][:11]
        locations = [(i + 1, 0) for i in range(bank)] + [(0, i * 8) for i in range(11 - bank)]
        if [(r[2], r[3]) for r in entry] != locations or bool(entry[7][4]) != pairs:
            raise ValueError(f"{key}: wrong argument bank boundary")
        if not any(r[0] == 88 and len(r) == 4 and r[2] == 31 and r[3] for r in rows):
            raise ValueError(f"{key}: missing failure return")
    if name == "assembly" and not any(r[:2] == [85, 27] for r in rows):
        raise ValueError(f"{key}: missing declared save")
    if name == "helper" and profile:
        if not any(r[0] == 84 and r[6] <= 64 and r[11] == pairs for r in rows):
            raise ValueError(f"{key}: wrong small leaf check")


def compare(reference, programs, output, host, frame, run):
    observer = rv_reference.build(output / "rv-observer", reference)

    def check(task):
        cpu, profile, name, source = task
        key = f"rv-{rv_reference.LEVELS[cpu]}-{profile}-{name}"
        tag = 64297 - cpu * 3 - profile
        data = tag.to_bytes(2, "big") + frame(host(source))
        (output / f"{key}.in").write_bytes(data)
        expected, effects = split(run([observer], output / f"{key}.trace", data))
        (output / f"{key}.ada").write_bytes(expected)
        rows = pipeline.records(expected)
        coverage(key, cpu, profile, name, rows)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data + effects) != expected:
                raise ValueError(f"{path} differs from Ada")
            if name in ("alias", "boundary", "across-try"):
                crowded = (tag - 27).to_bytes(2, "big") + data[2:] + effects
                if run(command, output / f"{key}.crowded.{label}", crowded) != expected:
                    raise ValueError(f"{key}: hash order changed {label}")
        return cpu, profile, rows, expected

    digest = hashlib.sha256()
    counts = [Counter() for _ in rv_reference.LEVELS]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for cpu, profile, rows, expected in pool.map(check, cases()):
            digest.update(expected)
            n = counts[cpu]
            n["requests"] += 1
            if rows[0] == [1]:
                n["diagnostics"] += 1
                continue
            for r in rows:
                if r[0] == 80:
                    n["refused"] += not r[2]
                    n["over_stack"] += r[2] and not r[3]
                elif r[0] == 82:
                    n["entries" if not r[1] else "calls"] += 1
                    n["indirect"] += r[2]
                    n["failure"] += bool(r[3])
                elif r[0] == 88:
                    n["returns"] += 1
                elif r[0] == 83:
                    n["stack"] += not r[2]
                    n["pair"] += r[4]
                elif r[0] == 84:
                    n["routines"] += 1
                    n["saves"] += r[4]
                    n["outgoing"] += bool(r[7])
                elif r[0] == 86:
                    n["slots"] += 1
                    n["gaps"] += bool(r[7])
                elif r[0] == 87:
                    n["values"] += 1
                    n["float"] += r[1] >= 32
                    n["registers"] += bool(r[1])
                    n["spills"] += bool(profile and r[9])
    for level, n in zip(rv_reference.LEVELS, counts):
        print(level, dict(n), flush=True)
        for field in ("entries", "calls", "indirect", "failure", "saves", "registers",
                      "stack", "outgoing", "spills", "refused", "over_stack"):
            if not n[field]:
                raise ValueError(f"{level}: missing {field}")
    if not counts[0]["gaps"] or not counts[0]["float"] or not counts[6]["pair"]:
        raise ValueError("missing a gap, float register or register pair")
    print("RISC-V native", sum(counts, Counter()), digest.hexdigest(), flush=True)


# Integer loop from the bootstrap's RISC-V gap regression.
GAP = """pack: (n: usize, c: i64, row: []mut u8) -> none =
    size: i64 = i64(n)
    first: usize = 0
    for column in first..<lenof row do
        start: usize = column * 8
        mut bits: usize = n - start
        if bits > 8 then
            bits = 8
        end if
        mut packed: u8 = 0
        for offset in first..<bits do
            packed <<= 1
            r: i64 = 2048 * i64(start + offset) / size - 1536
            mut x: i64 = 0
            mut y: i64 = 0
            mut xx: i64 = 0
            mut yy: i64 = 0
            mut i: u32 = 0
            while i < 50 and xx + yy <= 4096 do
                y = 2 * x * y / 1024 + c
                x = xx - yy + r
                xx = x * x / 1024
                yy = y * y / 1024
                inc i
            end while
            if xx + yy <= 4096 then
                packed |= 1
            end if
        end for
        row[column] = packed << u8(8 - bits)
    end for
end pack
public main: () -> (code: i32) =
    mut room: [4]u8 = zeroed
    pack(32, 256, room)
    code = i32(room[0] & 1)
end main
"""
