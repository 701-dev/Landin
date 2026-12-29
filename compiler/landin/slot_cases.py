"""Whole-vector and scalar replacement comparisons against verified Ada IR."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path

import lowering_cases


def extra():
    for name in ("scalar-replacement-parts", "multiple-named-returns",
                 "r470-array-inout-parameter"):
        yield name, (Path("compiler/tests/fixtures/runtime") / name / "main.ldn").read_text()
    yield "lanes", """public f: (i: usize) -> (answer: f32) =
    a: [4]f32 = [1.0, 2.0, 3.0, 4.0]
    b: [4]f32 = a
    c: [4]f32 = b
    mut d: [4]f32 = c + 2.0
    d[0] = c[3]
    d[2] = b[1]
    answer = d[0] + d[2] + d[i]
end f
"""
    yield "fill", """public f: (a: [4]u32) -> (r: u32) =
    mut b: [4]u32 = [of a[2]]
    mut c: [4]u32 = zeroed
    c = b +% a
    b = zeroed
    r = c[3] +% b[1]
end f
"""
    yield "wide-lanes", """public f: (a: [8]f32) -> (r: f32) =
    mut b: [8]f32 = [of a[7]]
    c: [8]f32 = b * 2.0
    b[6] = c[5]
    r = b[6]
end f
"""
    yield "indirect", """public f: (inout a: [4]f32, b: [4]f32) -> none =
    c: [4]f32 = a
    d: [4]f32 = c + b
    a = d
end f
"""
    yield "result", """public f: (x: f64, n: usize) -> (sum: f64, count: usize) =
    sum = 0.0 count = 0
    while count < n do
        return when count == 5
        sum += x count = count +% 1
    end while
end f
"""
    box = "box: type = struct step: usize work: usize end box\n"
    step = "c.work = c.work +% c.step"
    for name, params, update in (
            ("cache", "", step), ("trap", "", "c.work += c.step"),
            ("unknown", ", p: ptr mut usize", step + " p.val = i"),
            ("alias", ", inout other: box", step + " other.work = i"),
            ("call", ", visit: (inout b: box) -> none", step + " visit(c)"),
            ("two-stores", "", step + " c.step = i"),
            ("first-store", "", "c.work = i c.work = c.work +% i"),
            ("two-blocks", "", "if i > 1 then _ = c.step end if _ = c.work"),
            ("trapped-read", "", "i = i + 1 " + step)):
        yield name, box + f"""public scan: (inout c: box, n: usize{params}) -> none =
    mut i: usize = 0
    while i < n do
        return when i == 5
        {update}
        i = i +% 1
    end while
end scan
"""
    for name, update in (("packed-read", ""), ("packed-write", " c.word = r")):
        yield name, f"""wire: type = layout(c, packed) struct
    kind: u8
    word: u32
    half: u16
end wire
public scan: (inout c: wire, n: usize) -> (r: u32) =
    r = 0
    mut i: usize = 0
    while i < n do
        r = r +% c.word +% u32(c.half){update}
        i = i +% 1
    end while
end scan
"""
    yield "inline-pieces", box + """get: (b: box) -> (x: usize) =
    mut local: box = b
    local.work = local.step
    x = local.work
end get
public main: () -> (code: i32) =
    b: box = (step: 1, work: 2)
    code = i32(get(b) + b.work)
end main
"""
    yield "escape", box + """public f: (a: box) -> (r: usize) =
    mut b: box = a
    p: ptr box = addr b
    b.work = a.step
    r = p.val.work
end f
"""
    yield "partial", box + """outer: type = struct pair: box tag: u8 end outer
public f: (a: outer) -> (r: usize) =
    mut b: box = a.pair
    b.step = 2
    r = b.step
end f
"""
    yield "partial-write", box + """outer: type = struct pair: box tag: u8 end outer
public f: (a: box) -> (r: usize) =
    mut b: outer = zeroed
    b.pair = a
    b.pair.step = 2
    r = b.pair.work
end f
"""
    yield "callable", """fn: type = (x: usize) -> (y: usize)
holder: type = struct apply: fn count: usize end holder
public f: (a: holder) -> (r: usize) =
    r = 0
    mut i: usize = 0
    while i < a.count do
        r = a.apply(r)
        inc i
    end while
end f
"""
    yield "parameter", box + """public f: (a: box, n: usize) -> (r: usize) =
    r = a.work
    mut i: usize = 0
    while i < n do
        r = r +% a.step
        i = i +% 1
    end while
end f
"""


def requests(host, frame):
    groups = [(name, host(text), False) for name, text in extra()]
    matrix = {name for name, *_ in groups}
    groups.extend((name, host(text), negative)
                  for name, text, negative in lowering_cases.cases())
    groups.extend(lowering_cases.projects(host))
    if len({name for name, *_ in groups}) != len(groups):
        raise ValueError("duplicate slot case")
    for name, source, negative in groups:
        for profile in (range(6) if name in matrix else (2,)):
            for width in (64, 32):
                tag = 65482 - 2 * profile - int(width == 32)
                yield (name, width, profile, negative or width == 32 and name in lowering_cases.HOST_ONLY,
                       tag.to_bytes(2, "big") + frame(source))


def coverage(key, expected, name, width, profile, negative):
    status, *lines = expected.splitlines()
    if (int(status) != 0) != negative:
        raise ValueError(f"{key}: unexpected Ada status {status}")
    if negative:
        if len(lines) != int(status):
            raise ValueError(f"{key}: missing refusal")
        return Counter(refused=1)
    rows = [list(map(int, line.split())) for line in lines]
    before = {(r[1], r[2]): r[3:] for r in rows if r[0] == 15}
    after = {(r[1], r[2]): r[3:] for r in rows if r[0] == 16}
    code = [r for r in rows if r[0] == 4]
    ops = Counter(r[2] for r in code)
    added = len(after) - len(before)
    splits = {k: piece for k, (_, piece) in after.items() if piece}
    spread = sum(after[k][0] - before[k][0] for k in before)
    if not code or len(after) != sum(r[0] == 2 for r in rows):
        raise ValueError(f"{key}: missing code or homes")
    if (profile in (0, 4) and before != after) or (width == 32 and any(
            mark for mark, _ in after.values())):
        raise ValueError(f"{key}: unexpected slot change")
    vector = width == 64 and profile not in (0, 4)
    promote = width == 64 and profile in (2, 5)
    speed = profile in (2, 3, 5)
    additions = {"cache": 3, "trap": 2, "result": 2, "two-blocks": 4,
                 "alias": 0, "unknown": 0, "call": 0, "first-store": 0,
                 "two-stores": 0, "trapped-read": 0, "escape": 0, "partial-write": 0}
    if name in additions and added != (additions[name] if promote else 0):
        raise ValueError(f"{key}: incorrect promotion")
    if name in ("packed-read", "packed-write") and (
            added or ops[14] != 2 or ops[15] != int(name == "packed-write")):
        raise ValueError(f"{key}: cached a byte-packed field")
    if name == "cache" and promote:
        if (ops[14], ops[15], ops[77], ops[78]) != (2, 2, 5, 2):
            raise ValueError(f"{key}: missing first-visit guard or conditional flush")
    if name == "result" and promote:
        for i, row in enumerate(code):
            if row[2] == 78 and [x[2] for x in code[i-4:i]] != [3, 19, 3, 19]:
                raise ValueError(f"{key}: missing result restoration")
    if name == "parameter" and added != int(speed):
        raise ValueError(f"{key}: copy only the loop read")
    if name == "scalar-replacement-parts" and profile != 5:
        if (added, len(splits)) != ((12, 3) if speed else (0, 0)):
            raise ValueError(f"{key}: lost declared home or scalar parts")
    if name == "inline-pieces" and profile == 5 and width == 64:
        if (splits != {(1, 3): 4, (2, 2): 7, (2, 6): 9}
                or not any(r[:5] == [13, 2, 9, 1, 0] for r in rows)
                or not any(r[0] == 12 and r[1:5] == [2, 1, 0, 1]
                           and r[6:10] == [1, 2, 0, 0] for r in rows)):
            raise ValueError(f"{key}: missing inlined piece or parameter alias")
    if name == "lanes" and vector:
        extract = [r[5] for r in code if r[2] == 71]
        insert = [r[5] for r in code if r[2] == 72]
        if (spread, extract, insert, ops[20]) != (2, [3, 1, 0, 2], [1, 2, 3, 0, 2], 1):
            raise ValueError(f"{key}: copy chain, literal, lane or checked index")
    if name == "wide-lanes" and vector and (spread, ops[71], ops[72]) != (1, 3, 1):
        raise ValueError(f"{key}: missing mark across lane broadcast")
    if name == "fill" and vector and (ops[69], ops[24], ops[25]) != (3, 0, 0):
        raise ValueError(f"{key}: whole fill and clears")
    if name == "indirect" and vector and (ops[14], ops[15]) != (1, 1):
        raise ValueError(f"{key}: missing indirect vector transfers")
    if name == "vector-slot-literal-seen-through-its-address" and vector and ops[72] != 8:
        raise ValueError(f"{key}: coalesced observable lane stores")
    return Counter(verified=1, original=len(before), added=added, split=len(splits),
                   spread=spread, extracts=ops[71], inserts=ops[72],
                   aliases=sum(r[0] == 12 for r in rows))


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, width, profile, negative, data = request
        key = f"slots-{name}-{width}-{profile}"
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
    print("slots", len({c[0] for c in cases}), "groups", len(cases), "requests",
          totals, digest.hexdigest(), flush=True)

def controls(reader, host, frame):
    """Mutate verified inputs and outputs in both independent translations."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("expected translated comparison reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    original = opt.scalar_replacement
    vector = opt.vector_slots
    tested = []

    def valid(w, t):
        return ns["verifier"].check(w, t, [0] * t.used[2], [0] * t.used[2])

    def inspect(w, t, dest, objective, keep, work):
        for key in work._fields:
            try:
                original(w, t, dest, objective, keep, work._replace(**{key: []}))
            except ns["Failure"] as reason:
                if reason.args != (ns["syntax"].no_room,):
                    raise
            else:
                raise ValueError(f"{key}: accepted short scalar workspace")
        original(w, t, dest, objective, keep, work)
        r = dest.items[1]
        if not valid(w, dest) or dest.slots[r.slot_base + 5].piece != 9:
            raise ValueError("missing inlined home")
        for pool, index, change in (
                (dest.slots, r.slot_base + 5, dict(piece=r.slots)),
                (dest.slots, r.slot_base + 8, dict(kind=20)),
                (dest.slots, r.slot_base + 8, dict(inlined=0)),
                (dest.slots, r.slot_base + 9, dict(piece_owner=0)),
                (dest.bindings, r.alias_base, dict(base=1))):
            saved = pool[index]
            pool[index] = saved._replace(**change)
            if valid(w, dest):
                raise ValueError(f"accepted corrupt piece {change}")
            pool[index] = saved
        # A fourth piece after a gap must not acquire the inline site
        # of a two-field home. First check the two spare slots alone.
        end = r.slot_base + r.slots
        dest.items[1] = r._replace(slots=r.slots + 2)
        dest.used[1] += 2
        spare = dest.slots[end - 1]._replace(inlined=0, piece_owner=0)
        dest.slots[end] = dest.slots[end + 1] = spare
        if not valid(w, dest):
            raise ValueError("invalid spare slots")
        dest.slots[end + 1] = dest.slots[end - 1]
        if valid(w, dest):
            raise ValueError("accepted a discontiguous piece")
        dest.items[1] = r
        dest.used[1] -= 2
        tested.append(True)

    def exercise(name, profile):
        data = (65482 - 2 * profile).to_bytes(2, "big") + frame(host(dict(extra())[name]))
        stream = io.BytesIO(data)
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
        if ns["batch"]():
            raise ValueError(f"{name}: slot controls failed")

    opt.scalar_replacement = inspect
    exercise("inline-pieces", 5)
    opt.scalar_replacement = original

    # A later constant fold can expose an index that was not a field
    # at lowering. Out-of-range loads must retain their bounds check.
    def lanes(w, t, dest, objective, only, work):
        pos = next(i for i in range(t.used[3]) if t.values[i].op == 20)
        index = t.operands[t.values[pos].start] - 1
        old = t.values[index]
        for lane in (0, 3, 4, 100):
            t.values[index] = old._replace(op=0, payload=lane)
            if not valid(w, t):
                raise ValueError("bad folded index witness")
            vector(w, t, dest, objective, only, work)
            ops = [dest.values[i] for i in range(dest.used[3])]
            if (not valid(w, dest) or [v.payload for v in ops if v.op == 71]
                    != ([lane] if lane < 4 else [])
                    or sum(v.op == 20 for v in ops) != int(lane >= 4)):
                raise ValueError(f"wrong late extraction for {lane}")
        t.values[index] = old
        vector(w, t, dest, objective, only, work)
        tested.append(True)

    opt.vector_slots = lanes
    exercise("lanes", 4)
    if len(tested) != 2:
        raise ValueError("missing slot controls")
