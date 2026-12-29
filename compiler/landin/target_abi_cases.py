"""RISC-V and Cortex-M entry and call plans, before instruction selection."""
from collections import Counter

import abi_cases

TARGETS = ("linux-rv64", "rv32", "cortex-base", "cortex-vfp")


def cases(target):
    for name, source, error in abi_cases.cases():
        if target == "linux-rv64" or name in (
                "r440-native-banks", "r440-native-aggregates", "r440-native-scalars",
                "r440-native-nested-shape", "r440-native-callbacks",
                "r440-native-callback-array-fields", "r490-distinct-c-roundtrip",
                "homogeneous"):
            if target != "linux-rv64" and name == "r440-native-scalars":
                # Preserve the isize and usize calls with values that fit.
                source = source.replace("-6000000000", "-60000").replace("11000000000", "110000")
            yield name, source, error
    if target != "linux-rv64":
        yield "fixed-only", "extern(c) log: (n: i32, ...) -> none\n", 346
    yield "flatten", """leaf: type = layout(c) struct
    value: f32
end leaf
pair: type = layout(c) struct
    values: [2]leaf
end pair
mixed: type = layout(c) struct
    p: ptr i32
    value: f64
end mixed
many: type = layout(c) struct
    values: [65536]f32
end many
extern(c) echo: (p: pair, m: mixed, a: many) -> (r: pair)
public extern(c) apply: (p: pair, m: mixed, a: many) -> (r: pair) =
    r = echo(p, m, a)
end apply
""", 0
    yield "split", """pair: type = layout(c) struct
    members: [2]usize
end pair
extern(c) probe: (a: usize, b: usize, c: usize, p: pair, d: usize,
                  e: usize, q: pair, tail: usize) -> (code: i32)
public extern(c) test: (x: pair) -> (code: i32) =
    code = probe(1, 2, 3, x, 4, 5, x, 6)
end test
""", 0
    if target == "linux-rv64":
        yield "rollback", """mixed: type = layout(c) struct
    byte: u8
    value: f64
end mixed
extern(c) probe: (a: u64, b: u64, c: u64, d: u64, e: u64, f: u64,
                  g: u64, h: u64, m: mixed, last: f64) -> (r: mixed)
public extern(c) test: (m: mixed) -> (r: mixed) =
    r = probe(1, 2, 3, 4, 5, 6, 7, 8, m, 9.0)
end test
""", 0
    if target == "rv32":
        yield "pointer-slot", """big: type = layout(c) struct
    head: u32
    tail: u64
end big
extern(c) probe: (a: u32, b: u32, c: u32, d: u32, e: u32, f: u32,
                  g: u32, h: u32, i: u32, p: big, last: u32) -> (r: u32)
public extern(c) test: (p: big) -> (r: u32) =
    r = probe(1, 2, 3, 4, 5, 6, 7, 8, 9, p, 10)
end test
""", 0
    if target.startswith("cortex"):
        yield "holes", """quad: type = layout(c) struct
    values: [4]f64
end quad
extern(c) probe: (a: f32, b: f64, c: f32, x: quad, y: quad, z: f32) -> (r: f32)
public extern(c) test: (x: quad) -> (r: f32) =
    r = probe(1.0, 2.0, 3.0, x, x, 4.0)
end test
""", 0


def coverage(target, name, data, error):
    rows = [list(map(int, row.split())) for row in data.splitlines()]
    if error:
        if len(rows) != 2 or rows[0] != [1] or rows[1][0] != error:
            raise ValueError(f"{target}/{name}: expected L{error:04d}")
        return Counter(refusals=1)
    if rows[0] != [0]:
        raise ValueError(f"{target}/{name}: rejected by Ada")
    arm = target.startswith("cortex")
    # Each part begins with index, extent, alignment, composite and
    # indirect flags after its tag. Arm then has extension, HFA base
    # and count, core and VFP runs, stack offset and size. RISC-V
    # has a count and (kind, offset, bytes, FP, register, stack offset)
    # per carrier.
    counts = Counter()
    i = 1
    while i < len(rows):
        tag, _, call, count, gp, fp, stack = rows[i]
        parts = rows[i + 1:i + count + 2]
        i += count + 2
        if (tag != 1 or stack % (8 if arm else 16)
                or [p[:2] for p in parts] != [[2, n] for n in range(count + 1)]):
            raise ValueError(f"{target}/{name}: malformed plan")
        counts["calls" if call else "entries"] += 1
        counts["stack"] += bool(stack)
        counts["hidden"] += parts[0][5]
        for p in parts[1:]:
            if arm:
                counts["splits"] += bool(p[10] and p[14])
                counts["vfp"] += bool(p[12])
                counts["extensions"] += bool(p[6])
            else:
                counts["splits"] += bool(p[6] == 2 and p[11] and not p[17])
                counts["copies"] += p[5]
        if not call:
            continue
        if name == "flatten" and target == "linux-rv64" and not (
                parts[1][7:] == [18, 0, 4, 1, 1, 0, 18, 4, 4, 1, 2, 0]
                and parts[2][7:] == [16, 0, 8, 0, 1, 0, 19, 8, 8, 1, 3, 0]
                and parts[3][5] == 1):
            raise ValueError("LP64D nested leaves or pointer classification changed")
        if name == "r440-native-varargs" and count == 22 and not (
                fp == 1 and parts[1][10:12] == [1, 1]
                and parts[4][7:12] == [19, 0, 8, 0, 3]
                and all(p[11] == 0 for p in parts[10:])):
            raise ValueError("LP64D variadic tail left the integer convention")
        if name == "rollback" and not (
                parts[0][7:] == [6, 0, 1, 0, 1, 0, 19, 8, 8, 1, 1, 0]
                and parts[9][7:] == [3, 0, 8, 0, 0, 0, 3, 8, 8, 0, 0, 8]
                and parts[10][10:12] == [1, 1] and (gp, fp) == (8, 1)):
            raise ValueError("LP64D mixed fallback consumed a float register")
        if name == "pointer-slot" and not (
                parts[10][2:6] == [16, 8, 1, 1] and parts[10][7:] == [16, 0, 4, 0, 0, 4]
                and parts[11][12] == 8):
            raise ValueError("ilp32 pointer slot took its referent's alignment")
        if name == "holes" and target == "cortex-vfp" and not (
                [p[11:13] for p in parts[1:]] ==
                [[0, 1], [2, 2], [1, 1], [4, 8], [16, 0], [16, 0]]
                and parts[6][13:] == [32, 4]):
            raise ValueError("VFP gap, closure or stack suffix changed")
    if not counts["entries"] or not counts["calls"] or name == "split" and not counts["splits"]:
        raise ValueError(f"{target}/{name}: missing entry, call or required split")
    return counts


def compare(reference, programs, output, host, frame, run):
    for target in TARGETS:
        requests = [(target, *case) for case in cases(target)]
        total, digest = abi_cases.compare_plans(reference, programs, output, host, frame, run,
                                                 requests, TARGETS, 64305, coverage)
        if (not total["stack"] or not total["hidden"]
                or bool(total["vfp"]) != (target == "cortex-vfp")):
            raise ValueError(f"{target}: missing stack, result or bank coverage")
        print("C ABI", target, len(requests), dict(total), digest, flush=True)
