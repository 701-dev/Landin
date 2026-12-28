"""One isolated specialization pass, including its inputs and its decisions."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path

import lowering_cases


def extra():
    for name in ("r450-specialization-recursive-errors", "specialization-speed-growth",
                 "r450-specialization-threshold"):
        source, = (Path("compiler/tests/fixtures/runtime") / name).glob("*.ldn")
        yield name, source.read_text()
    yield "caps", ("""box: type = struct
    a: [160]u8
    part: variant
        empty |
        held: (tag: u8, value: usize)
    end part
end box
reader: type = concept (t: type)
    read: (p: ptr t) -> (v: i32)
end reader
take: (p: ptr box) -> (v: i32) = 42 end take
box is reader (read: take)
use: (t: type is reader, p: ptr t) -> (v: i32) =
    v = 0
""" + "    loop do\n" * 5 + "        v = t.read(p)\n" * 33 + "    break end loop\n" * 5 + """end use
public main: () -> (code: i32) =
    b: box = zeroed
    code = use(addr b)
end main
""")
    yield "across-try", """bad: atom
reader: type = concept (t: type)
    read: (x: t, n: i32) -> (v: i32)
end reader
take: (x: i32, n: i32) -> (v: i32) = x + n end take
i32 is reader (read: take)
arg: (x: i32) -> (n: i32) ! bad = fail bad when x < 0 n = x end arg
use: (t: type is reader, x: t) -> (v: i32) ! bad =
    v = t.read(x, try arg(1))
end use
public main: () -> (code: i32) =
    x: i32 = 41
    code = use(x) else 0
end main
"""
    yield "two-tables", """reader: type = concept (t: type)
    read: (x: t) -> (v: i32)
end reader
pair: type = struct
    tag: u8
    word: usize
    tail: [3]u16
end pair
take: (x: pair) -> (v: i32) = i32(x.word) end take
plain: (x: i32) -> (v: i32) = x end plain
pair is reader (read: take)
i32 is reader (read: plain)
use: (t: type is reader, u: type is reader, a: t, b: u) -> (v: i32) =
    v = t.read(a) + u.read(b)
end use
public main: () -> (code: i32) =
    a: pair = zeroed
    b: i32 = 42
    code = use(a, b)
end main
"""


def compare(reference, programs, output, host, frame, run):
    # Every lowering input at speed/auto. Sweep the entire matrix
    # for the evidence and policy witnesses, including none/all.
    groups = [(name, host(text), False) for name, text in extra()]
    matrix = {name for name, *_ in groups} | {
        "r480-generic-provider-entry", "r640-packed-evidence", "inst-erased",
        "generic-composed-evidence", "generic-entry-recovery-refails",
        "generic-evidence-indirect", "generic-erased-aggregate-try"}
    groups.extend((name, host(text), negative)
                  for name, text, negative in lowering_cases.cases())
    groups.extend(lowering_cases.projects(host))
    names = {name for name, *_ in groups}
    if not matrix <= names or len(names) != len(groups):
        raise ValueError("missing or duplicate specialization case")

    def check(request):
        name, source, negative, width, profile = request
        key = f"specialize-{name}-{width}-{profile}"
        tag = 65506 - 2 * profile - int(width == 32)
        data = tag.to_bytes(2, "big") + frame(source)
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        status, *rows = expected.splitlines()
        refused = int(status) != 0
        if refused != (negative or width == 32 and name in lowering_cases.HOST_ONLY):
            raise ValueError(f"{key}: unexpected Ada status {status}")
        counts = Counter()
        if refused:
            if len(rows) != int(status):
                raise ValueError(f"{key}: missing refusal")
            counts["refused"] += 1
        else:
            counts["verified"] += 1
            effects = []
            for line in rows:
                row = list(map(int, line.split()))
                if row[0] == 6:
                    effects.append(row[1])
                elif row[0] == 7:
                    counts["blocks"] += row[2]
                elif row[0] == 8:
                    counts["extents"] += 1
                elif row[0] == 10:
                    if row[1] != row[3]:
                        raise ValueError(f"{key}: wrong checker instance")
                    counts[f"reason {row[5]}"] += 1
                    counts["direct"] += row[11]
                    counts["reduced"] += 1 - row[12]
                    counts["fallback"] += row[13]
                    if name == "caps" and (row[6:8] != [32, 4] or row[9] != 1296
                                           or row[11] != (33 if profile % 3 else 0)):
                        raise ValueError(f"{key}: policy caps changed")
            if effects != list(range(81)):
                raise ValueError(f"{key}: incomplete effect table")
            if name in ("across-try", "two-tables", "r450-specialization-recursive-errors"):
                calls = 2 if name == "two-tables" else 1
                if counts["direct"] != (calls if profile % 3 else 0):
                    raise ValueError(f"{key}: missed direct call")
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            actual = run(command, path, data)
            if actual != expected:
                n = next((i for i, (a, b) in enumerate(
                    zip(actual.splitlines(), expected.splitlines()), 1) if a != b),
                    1 + min(actual.count(b"\n"), expected.count(b"\n")))
                raise ValueError(f"{path} differs from Ada at line {n}")
        return width, counts, expected

    requests = [(name, source, negative, width, profile)
                for name, source, negative in groups
                for profile in (range(9) if name in matrix else (7,))
                for width in (64, 32)]
    digest = hashlib.sha256()
    totals = {32: Counter(), 64: Counter()}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for width, counts, expected in pool.map(check, requests):
            digest.update(expected)
            totals[width].update(counts)
    print("specialization", len(groups), "groups", len(matrix), "matrix groups",
          totals, digest.hexdigest(), flush=True)
    for counts in totals.values():
        if not all(counts[k] for k in ("blocks", "extents", "direct", "reduced",
                                       "fallback", "reason 0", "reason 1", "reason 4",
                                       "reason 5", "reason 6", "reason 7")):
            raise ValueError("missing specialization coverage")


def controls(reader, host, frame):
    """Check scratch exhaustion and the verifier at the actual pass boundary."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("expected translated comparison reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    original = opt.specialize
    check = ns["verifier"].check
    maximum = 2**31 - 1
    if (opt.benefit(maximum, maximum, maximum) != 1296
            or opt.profitable(39, 10, False) or not opt.profitable(40, 10, False)
            or opt.profitable(9, 10, True) or not opt.profitable(10, 10, True)):
        raise ValueError("policy caps or inclusive threshold")
    tested = set()

    def exhausted(function, *args):
        try:
            function(*args)
        except ns["Failure"] as reason:
            if reason.args != (ns["syntax"].no_room,):
                raise
        else:
            raise ValueError(f"{function.__name__}: missed extent limit")

    def inspect(w, t, speed, mode, work, decisions):
        def snapshot():
            return (tuple(t.used), *(tuple(pool[i] for i in range(t.used[k]))
                    for k, pool in enumerate((t.items, t.slots, t.blocks, t.values, t.operands))))

        marks, queue = [0] * t.used[2], [0] * t.used[2]
        items = [i for i in range(t.used[0]) if t.items[i].template]
        i, = items
        r = t.items[i]
        if name == "r450-specialization-recursive-errors":
            # Forward the incoming parameter around the recursive edge.
            # The proof can survive the cycle. The forwarding load
            # still reads the table, so its parameter has to stay.
            site, = (j for j in range(r.value_base, r.value_base + r.values)
                     if t.values[j].op == 62)
            t.values[site] = t.values[site]._replace(op=3, payload=1)
            if not check(w, t, marks, queue):
                raise ValueError("forwarding evidence rejected")
            result = original(w, t, speed, mode, work, decisions)
            if decisions[i].direct != 1 or t.items[i].removed != 0:
                raise ValueError("incorrect recursive evidence proof")
            return result
        shape = w.evidence[t.slots[r.slot_base].evidence].represented
        word = w.target.bits // 8
        if name == "caps":
            variant = w.rows[ns["checking"].child(w, w.rows[shape].element, 2)].identity
            if (opt.aggregate_field_offset(w, shape, 2) != 160
                    or opt.variant_payload_field_offset(w, variant, 2, 2) != word * 2
                    or opt.variant_case_extent(w, variant, 2).size != word * 2):
                raise ValueError("variant placement")
            return original(w, t, speed, mode, work, decisions)
        size = opt.extent(w, shape).size
        exhausted(opt.bounded_extent, w, shape, size - 1)
        exhausted(opt.repeated, opt.byte_extent(8, 8), 1 << 61, (1 << 64) - 1)
        if (opt.repeated(opt.byte_extent(8, 8), 0, 0) != opt.byte_extent(0, 1)
                or opt.bounded_extent(w, shape, size).alignment != word
                or opt.aggregate_field_offset(w, shape, 3) != 2 * word):
            raise ValueError("target placement")
        before = snapshot()
        for key in (*work._fields, "decisions"):
            try:
                original(w, t, speed, mode,
                         work if key == "decisions" else work._replace(**{key: []}),
                         ns["view"](decisions, 0, t.used[0] - 1) if key == "decisions" else decisions)
            except ns["Failure"] as reason:
                if reason.args != (ns["syntax"].no_room,):
                    raise
            else:
                raise ValueError(f"{key}: accepted short scratch")
            if snapshot() != before:
                raise ValueError(f"{key}: failed preflight damaged IR")
        # An exposure or a mismatched literal invalidates the proof,
        # even with all-eligible selected. Keep both working tables.
        literal = next(j for j in range(t.used[3]) if t.values[j].op == 62)
        other = next(t.values[j].payload for j in range(t.used[3])
                     if t.values[j].op == 62 and t.values[j].payload != t.values[literal].payload)
        for pool, index, changed, reason in (
                (t.items, i, r._replace(exposed=1), 3),
                (t.values, literal, t.values[literal]._replace(payload=other), 2)):
            saved = pool[index]
            pool[index] = changed
            if (not check(w, t, marks, queue) or original(w, t, speed, mode, work, decisions)
                    or decisions[i].reason != reason or not decisions[i].fallback):
                raise ValueError("lost fallback for unproved evidence")
            pool[index] = saved
            if snapshot() != before:
                raise ValueError("declined instance was rewritten")
        # Compare the same unit in dirty scratch with reporting off
        # and on. No assembly descriptors occur in this witness.
        original(w, t, speed, mode, work, [])
        silent = snapshot()
        for pool, saved in zip((t.used, t.items, t.slots, t.blocks, t.values, t.operands), before):
            for j, value in enumerate(saved):
                pool[j] = value
        result = original(w, t, speed, mode, work, decisions)
        if silent != snapshot():
            raise ValueError("reporting changed the rewrite")
        r = t.items[i]
        if r.removed != 2 or not check(w, t, marks, queue):
            raise ValueError("failed retry after short scratch")
        first = t.slots[r.slot_base]
        for pool, index, changed in (
                (t.items, i, r._replace(removed=0)),
                (t.slots, r.slot_base, first._replace(evidence=1)),
                (t.slots, r.slot_base, first._replace(omitted=0))):
            saved = pool[index]
            pool[index] = changed
            if check(w, t, marks, queue):
                raise ValueError("accepted corrupt evidence frame")
            pool[index] = saved
        tested.add(w.target.bits)
        return result

    opt.specialize = inspect
    sources = dict(extra())
    for name in ("two-tables", "caps", "r450-specialization-recursive-errors"):
        for tag in (65502, 65501):
            data = tag.to_bytes(2, "big") + frame(host(sources[name]))
            stream = io.BytesIO(data)
            ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
            if ns["batch"]():
                raise ValueError(f"{name}: specialization control failed")
    if tested != {32, 64}:
        raise ValueError("missing width")
    opt.specialize = original
    transported_result(ns, host, frame)
    print(reader.name, "both widths: nine short buffers, two proof refusals, "
          "three corrupt frames, policy caps and a transported result", flush=True)


def transported_result(ns, host, frame):
    """Run specialization after transport has retired the result address."""
    source = """q15: type = distinct i16
reader: type = concept (t: type)
    read: (x: t) -> (v: i32)
end reader
plain: (x: i32) -> (v: i32) = x end plain
i32 is reader (read: plain)
build: (t: type is reader) -> (w: q15) =
    x: t = zeroed
    w = q15(i16(t.read(x)))
end build
public main: () -> (code: i32) =
    code = i32(i16(build(t: i32)))
end main
"""
    seen = set()

    def after_transport(w, t):
        # show_transport calls show_unit only after verification. Use
        # its first verified unit of each width for the next pass.
        if w.target.bits in seen:
            return
        i, = (i for i in range(t.used[0]) if t.items[i].template)
        r = t.items[i]
        if (r.result_home, r.parameters, r.hidden) != (3, 1, 1):
            raise ValueError("missing transported result or evidence")
        ns["show_specialization"](w, t, [0] * t.used[2], [0] * t.used[2], 8)
        r = t.items[i]
        if ((r.result_home, r.parameters, r.hidden, r.removed) != (3, 0, 0, 1)
                or t.slots[r.slot_base].omitted or not t.slots[r.slot_base + 1].omitted):
            raise ValueError("wrong table removed after result transport")
        seen.add(w.target.bits)

    ns["show_unit"] = after_transport
    for tag in (65512, 65511):
        stream = io.BytesIO(tag.to_bytes(2, "big") + frame(host(source)))
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
        if ns["batch"]():
            raise ValueError("specialization after result transport failed")
    if seen != {32, 64}:
        raise ValueError("missing transported result control")
