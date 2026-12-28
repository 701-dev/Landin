"""Compare one isolated inlining pass with both verifiers enabled."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path

import lowering_cases


def extra():
    for name in ("inline-copies-trap-in-place", "r490-generic-inline-struct"):
        source, = (Path("compiler/tests/fixtures/runtime") / name).glob("*.ldn")
        yield name, source.read_text()
    yield "forward", """inner: (x: u32, y: u32) -> (z: u32) = z = x + y end inner
outer: (a: u32, b: u32) -> (c: u32) = c = inner(b, a) end outer
around: (a: u32) -> (c: u32) = c = outer(a, a) end around
more: (a: u32) -> (c: u32) = c = inner(a, 1) end more
drain: (x: u32) -> none = _ = x end drain
pass: (x: u32) -> none = drain(x) end pass
public main: () -> (code: i32) = pass(5)
    code = i32(outer(1, 2) + around(3) + more(4))
end main
"""
    yield "nested", """leaf: (x: u32) -> (y: u32) = y = x * 3 end leaf
middle: (x: u32) -> (y: u32) = y = leaf(x % 8) + 1 end middle
spin: (n: u32) -> (r: u32) = r = 0
    if n > 0 then r = spin(n - 1) end if
end spin
public main: () -> (code: i32) = code = i32(middle(4) + spin(3)) end main
"""
    yield "failure", """odd: atom
half: (v: u32) -> (r: u32) ! odd =
    fail odd when v % 2 == 1
    r = v / 2
end half
never: (v: u32) -> (r: u32) ! odd = r = v end never
twice: (v: u32) -> (r: u32) ! odd = r = try half(v) + try never(v) end twice
public main: () -> (code: i32) = code = i32(twice(4) else 0) end main
"""
    yield "assembly", """machine_word: (a: i32) -> (word: i32) =
    word = assembler.block("movq {x}, {r}", in x: i32 at general = a, out r: i32 at general)
end machine_word
public main: () -> (code: i32) = code = machine_word(42) end main
"""
    # A constant and an add cost two together. Register loads and stores
    # are free, so adding x once more takes the weight from 64 to 65.
    chain = "x" + " +% 1" * 31
    yield "weight", f"""fits: (x: u32) -> (y: u32) = y = {chain} end fits
large: (x: u32) -> (y: u32) = y = {chain} +% x end large
public main: () -> (code: i32) = code = i32(fits(1) + large(2)) end main
"""
    yield "budget", ("""step: (x: u64) -> (y: u64) =
    y = ((x *% 3 +% 7) ^ (x >> 5)) *% 5 +% (x & 9)
end step
public main: () -> (code: i32) =
    mut s: u64 = 1
""" + "    s = step(s)\n" * 100 + """    mut i: u64 = 0
    while i < 3 do s = step(s) inc i end while
    code = i32(s & 1)
end main
""")


def requests(host, frame):
    groups = [(name, host(text), False) for name, text in extra()]
    matrix = {name for name, *_ in groups}
    groups.extend((name, host(text), negative)
                  for name, text, negative in lowering_cases.cases())
    groups.extend(lowering_cases.projects(host))
    if len({name for name, *_ in groups}) != len(groups):
        raise ValueError("duplicate inlining case")
    for name, source, negative in groups:
        for profile in (range(3) if name in matrix else (2,)):
            for width in (64, 32):
                tag = 65488 - 2 * profile - int(width == 32)
                yield (name, width, profile, negative or width == 32 and name in
                       lowering_cases.HOST_ONLY, tag.to_bytes(2, "big") + frame(source))


def coverage(key, expected, name, width, profile, negative):
    status, *lines = expected.splitlines()
    if (int(status) != 0) != negative:
        raise ValueError(f"{key}: unexpected Ada status {status}")
    if negative:
        if len(lines) != int(status):
            raise ValueError(f"{key}: missing refusal")
        return Counter(refused=1)
    counts = Counter(verified=1)
    decisions, sites, calls, checks = [], [], [], []
    for line in lines:
        row = list(map(int, line.split()))
        if row[0] == 10:
            decisions.append(row)
            counts[f"reason {row[3]}"] += 1
        elif row[0] == 11:
            sites.append(row)
            counts["nested"] += row[4] != 0
        elif row[0] == 12 and row[2]:
            counts["bindings"] += 1
        elif row[0] == 13 and row[3]:
            counts["slots"] += 1
        elif row[0] == 14 and row[3]:
            counts["blocks"] += 1
        elif row[0] == 4 and row[2] == 66:
            calls.append(row[5])
        elif row[0] == 4 and row[2] == 42 and row[3] == 6:
            checks.append(row[-3:])
    counts["calls"] = len(calls)
    copies = width == 64 and profile == 2
    # Cloning an already expanded body imports its nested sites too.
    counts["sites"] = len(sites)
    if len(sites) < counts["reason 0"] or (not copies and (decisions or sites)):
        raise ValueError(f"{key}: unexpected copy sites")
    if name == "inline-copies-trap-in-place":
        if len(checks) != (3 if copies else 1) or any(c != checks[0] for c in checks):
            raise ValueError(f"{key}: lost checked byte addition or its source")
    if name == "forward":
        targets = [5, 1, 1, 4] if width == 64 and profile else [6, 2, 3, 4]
        if (calls if copies else calls[-4:] != targets):
            raise ValueError(f"{key}: incorrect forwarding")
    if copies:
        if name == "weight" and [d[3:5] for d in decisions] != [[0, 64], [4, 65]]:
            raise ValueError(f"{key}: callee weight boundary")
        if name == "budget" and (counts["reason 9"] != 57 or len(sites) != 44
                                 or decisions[-1][3:6] != [0, 14, 1]):
            raise ValueError(f"{key}: caller growth or loop priority")
        if name == "nested" and (not counts["nested"] or not any(
                d[3] == 5 and d[6] for d in decisions)):
            raise ValueError(f"{key}: missing nested site or recursive refusal")
        if name == "failure" and [d[3] for d in decisions] != [0, 7, 7]:
            raise ValueError(f"{key}: failure edge or retained call")
    return counts


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, width, profile, negative, data = request
        key = f"inline-{name}-{width}-{profile}"
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        counts = coverage(key, expected, name, width, profile, negative)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            actual = run(command, path, data)
            if actual != expected:
                n = next((i for i, (a, b) in enumerate(
                    zip(actual.splitlines(), expected.splitlines()), 1) if a != b),
                    1 + min(actual.count(b"\n"), expected.count(b"\n")))
                raise ValueError(f"{path} differs from Ada at line {n}")
        return width, counts, expected

    digest = hashlib.sha256()
    totals = {32: Counter(), 64: Counter()}
    cases = list(requests(host, frame))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for width, counts, expected in pool.map(check, cases):
            digest.update(expected)
            totals[width].update(counts)
    print("inlining", len({c[0] for c in cases}), "groups", len(cases), "requests",
          totals, digest.hexdigest(), flush=True)
    if not all(totals[64][k] for k in ("calls", "slots", "blocks", "bindings", "nested",
                                       "reason 0", "reason 1", "reason 2", "reason 3",
                                       "reason 4", "reason 5", "reason 7", "reason 9")):
        raise ValueError("missing inlining coverage")


def controls(reader, host, frame):
    """Exercise workspace limits and corrupt the actual output of the pass."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("expected translated comparison reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    original = opt.inline_calls
    tested = []

    def inspect(w, t, dest, objective, firmware, work):
        for key in work._fields:
            try:
                original(w, t, dest, objective, firmware, work._replace(**{key: []}))
            except ns["Failure"] as reason:
                if reason.args != (ns["syntax"].no_room,):
                    raise
            else:
                raise ValueError(f"{key}: accepted short inlining workspace")
        result = original(w, t, dest, objective, firmware, work)
        r = t.items[1]
        marks, queue = [0] * t.used[2], [0] * t.used[2]
        check = ns["verifier"].check
        if not check(w, t, marks, queue) or r.sites != 2 or not r.bindings:
            raise ValueError("missing copies or argument binding")
        slot = next(j for j in range(r.slot_base, r.slot_base + r.slots)
                    if t.slots[j].inlined)
        for pool, index, change in (
                (t.sites, r.site_base, dict(parent=1)),
                (t.sites, r.site_base, dict(callee=0)),
                (t.slots, slot, dict(original=0)),
                (t.bindings, r.alias_base, dict(parameter=0)),
                (t.blocks, r.block_base, dict(inlined=r.sites + 1))):
            saved = pool[index]
            pool[index] = saved._replace(**change)
            if check(w, t, marks, queue):
                raise ValueError(f"accepted corrupt inline origin {change}")
            pool[index] = saved
        tested.append(True)
        return result

    opt.inline_calls = inspect
    data = (65484).to_bytes(2, "big") + frame(host(dict(extra())["inline-copies-trap-in-place"]))
    stream = io.BytesIO(data)
    ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
    if ns["batch"]() or not tested:
        raise ValueError("inlining controls failed")
