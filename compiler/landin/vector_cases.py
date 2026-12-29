"""Verify the decisions and products of both vector passes against Ada."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io


# Tags 65426 down to 65417. The last three use the default x86-64 level.
PROFILES = ("v1", "v2", "v3", "v4", "v3-crypto", "arm", "rv32", "none", "size", "inline")


def probes():
    import slot_cases

    arrays = dict(slot_cases.extra())
    for name in ("indirect", "wide-lanes"):
        yield "array-" + name, arrays[name]
    yield "array-byte", """public f: (a: [16]u8, b: [16]u8) -> (r: u8) =
    c: [16]u8 = a *% b
    r = c[3]
end f
"""
    for name, body in (("not", "s[i] = ~s[i]"), ("xor", "s[i] = s[i] ^ k"),
                       ("fill", "s[i] = k"), ("negate", "s[i] = -s[i]"),
                       ("lane-temp", "a := s[i] +% 9 s[i] = a +% a")):
        kind = "f64" if name == "negate" else "u32"
        yield name, f"""public f: (s: []mut {kind}, k: {kind}) -> none =
    for i in 0..<lenof s do {body} end for
end f
"""
    yield "search-ne", """public f: (s: []u32, k: u32) -> (i: usize) =
    i = 0
    while i < lenof s do return when s[i] <> k inc i end while
end f
"""
    yield "twice", """public f: (s: []mut u32, k: u32) -> none =
    for i in 0..<lenof s do s[i] = k end for
    for j in 0..<lenof s do s[j] = s[j] +% 1 end for
end f
"""
    for kind in ("u8", "u16", "u32", "u64"):
        yield f"multiply-{kind}", f"""public f: (s: []mut {kind}, k: {kind}) -> none =
    for i in 0..<lenof s do s[i] = s[i] *% k end for
end f
"""
    for kind in ("u8", "u64"):
        yield f"search-{kind}", f"""public f: (s: []{kind}, b: {kind}) -> (at: usize) =
    at = 0
    while at < lenof s do return when s[at] == b inc at end while
end f
"""
    yield "axpy", """public f: (y: []mut f64, a: f64, x: []f64) -> none =
    for i in 0..<lenof y do y[i] = y[i] + a * x[i] end for
end f
"""
    yield "copy", """public f: (y: []mut u32, x: []u32) -> none =
    for i in 0..<lenof y do y[i] = x[i] +% 1 end for
end f
"""
    for name, dst, src in (("ahead", "i - 1", "i"), ("behind", "i", "i - 1")):
        yield name, f"""public f: (s: []mut u32) -> none =
    unchecked begin
        for i in usize(1)..<lenof s do s[{dst}] = s[{src}] end for
    end unchecked
end f
"""
    yield "checked", """public f: (s: []mut u32) -> none =
    for i in 0..<lenof s do s[i] = s[i] + 1 end for
end f
"""
    yield "down", """public f: (s: []mut u32) -> none =
    mut i: usize = lenof s
    while i > 0 do dec i s[i] = s[i] +% 1 end while
end f
"""
    yield "stride", """public f: (d: []mut u32, s: []u32, k: usize) -> none =
    mut j: usize = 0
    for i in 0..<lenof d do d[i] = s[j] j = j + k end for
end f
"""
    yield "reverse", """public f: (s: []mut u32) -> none =
    mut i: usize = lenof s
    while i > 0 do s[i - 1] = s[i - 1] +% 1 dec i end while
end f
"""
    yield "lookahead", """public f: (s: []mut u32, n: usize, k: u32) -> none =
    mut i: usize = 0
    while i < n do s[i + 1] = k inc i end while
end f
"""
    yield "shift", """public f: (s: []mut u32, k: u32) -> none =
    for i in 0..<lenof s do s[i] = s[i] << k end for
end f
"""
    yield "branch", """public f: (s: []mut u32, k: u32) -> none =
    for i in 0..<lenof s do
        mut z: u32 = s[i]
        if k > 0 then z = z +% 1 else z = z *% 5 end if
        s[i] = z
    end for
end f
"""
    yield "watched", """extern(c) other: (p: ptr u32) -> none
public f: (s: []mut u32, k: u32) -> none =
    other(addr k)
    for i in 0..<lenof s do s[i] = s[i] +% k end for
end f
"""
    yield "generic", """h: (t: type, s: []mut t, x: []t) -> none =
    for i in 0..<lenof s do s[i] = x[i] end for
end h
public f: (a: []mut u32, b: []u32) -> none = h(a, b) end f
"""
    yield "both", """public f: (s: []mut f64) -> (r: f64) =
    for i in 0..<lenof s do s[i] = s[i] * 2.0 end for
    r = 0.0
    for j in 0..<lenof s do r = r + s[j] / f64(j + 1) end for
end f
"""
    yield "cycle", """public f: (n: usize, x: f64) -> (r: f64) =
    r = x
    for i in 0..<n do r = r / f64(i + 1) end for
end f
"""
    yield "steps-pair", """public f: (n: usize) -> (r: f64) =
    r = 0.0
    for i in 0..<n do r = r + 1.0 / f64(i + 1) + 1.0 / f64(i + 2) end for
end f
"""
    yield "sum", """public f: (x: []f64) -> (r: f64) =
    r = 0.0
    for i in 0..<lenof x do r = r + x[i] end for
end f
"""
    for kind in ("f32", "f64"):
        yield f"steps-{kind}", f"""public f: (n: usize) -> (r: {kind}) =
    r = 0.0
    for i in 0..<n do r = r + 1.0 / {kind}(i + 1) end for
end f
"""
    yield "steps-load", """public f: (x: []f64) -> (r: f64) =
    r = 0.0
    for i in 0..<lenof x do r = r + x[i] * (1.0 / f64(i + 1)) end for
end f
"""
    yield "steps-trap", """public f: (n: usize, k: usize) -> (r: f64) =
    r = 0.0
    for i in 0..<n do r = r + 1.0 / f64(i + k) end for
end f
"""
    yield "steps-budget", """public f: (n: usize) -> (r: f64) =
    r = 0.0
    for i in 0..<n do
        r = r + 1.0 / f64(i + 1)
""" + "        r = r * r + r\n" * 70 + """    end for
end f
"""


def requests(host, frame):
    for name, source in probes():
        body = frame(host(source))
        for index, profile in enumerate(PROFILES):
            yield name, profile, (65426 - index).to_bytes(2, "big") + body


def coverage(name, profile, response):
    import vector_execution

    rows = [list(map(int, row.split())) for row in response.splitlines()]
    if rows[0] != [0] or any(rows.count([tag]) != 1 for tag in (22, 24, 25)):
        raise ValueError(f"{name}-{profile}: missing verified unit")
    a, b, c = (rows.index([tag]) for tag in (22, 24, 25))
    before, loops, steps = rows[a + 1:b], rows[b + 1:c], rows[c + 1:]
    for section in (before, loops, steps):
        tags = Counter(row[0] for row in section)
        if not tags[4] or tags[4] != tags[20]:
            raise ValueError(f"{name}-{profile}: missing instructions or effects")
    if name.startswith("array-"):
        # Fixed arrays are lowered before either pass, at the default level.
        expected = {"array-indirect": profile != "rv32",
                    "array-byte": profile == "arm",
                    "array-wide-lanes": profile not in ("arm", "rv32")}
        if any(r[0] == 4 and r[2] == 70 for r in before) != expected[name]:
            raise ValueError(f"{name}-{profile}: unexpected array lowering")
    enabled = profile not in ("rv32", "size", "none")
    width = 16 if profile in ("arm", "v1", "v2") else 32
    loop = enabled and name in ("copy", "axpy", "ahead", "stride", "multiply-u16", "search-u8",
                                "reverse", "lookahead", "shift", "watched", "generic", "both",
                                "not", "xor", "fill", "negate", "lane-temp", "search-ne", "twice")
    if name in ("multiply-u32", "search-u64", "branch"):
        loop = enabled and profile != "v1"
    if name == "multiply-u8":
        loop = profile == "arm"
    step = enabled and profile != "arm" and (name.startswith("steps-") or name == "both")
    if name == "steps-budget":
        step = step and width == 16
    if (before != loops, loops != steps) != (loop, step):
        raise ValueError(f"{name}-{profile}: unexpected pass decision")
    if loop or step:
        loads = [r for r in steps if r[0] == 4 and r[2:4] == [14, 25]]
        stores = [r for r in steps if r[0] == 4 and r[2] == 15 and len(r) == 13]
        operations = [r for r in steps if r[0] == 4 and r[2] == 70]
        if step and not any(r[7] == 39 for r in operations):
            raise ValueError(f"{name}-{profile}: missing packed division")
        if name.startswith("search-"):
            width = 16
            if not any(r[0] == 4 and r[2] == 73 for r in steps):
                raise ValueError(f"{name}-{profile}: missing mask test")
        sizes = {6: 1, 7: 2, 8: 4, 9: 8, 18: 4, 19: 8}
        shapes = [r[6:8] for r in loads + stores] + [r[5:7] for r in operations]
        if not shapes or any(n * sizes[k] != width for n, k in shapes):
            raise ValueError(f"{name}-{profile}: incorrect vector width")
    trials = vector_execution.compare(name, profile, before, steps, width) if loop or step else 0
    return Counter(loops=int(loop), steps=int(step), executions=trials)


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, profile, data = request
        key = f"vectors-{name}-{profile}"
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        counts = coverage(name, profile, expected)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
        return counts, expected

    cases = list(requests(host, frame))
    if len(set((n, p) for n, p, _ in cases)) != len(cases):
        raise ValueError("duplicate vector comparison")
    digest = hashlib.sha256()
    totals = Counter()
    with ThreadPoolExecutor(max_workers=10) as pool:
        for counts, response in pool.map(check, cases):
            totals.update(counts)
            digest.update(response)
    print("vectors", len(cases), "requests", totals, digest.hexdigest(), flush=True)


def controls(reader, host, frame):
    """Scratch exhaustion must fail explicitly, even after a successful pass."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("not a translated reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    cases = dict(probes())
    exhausted = []
    for operation, record, name in (("loop_vectors", opt.loop_work, "copy"),
                                    ("step_vectors", opt.step_work, "steps-load")):
        original = getattr(opt, operation)
        data = (65424).to_bytes(2, "big") + frame(host(cases[name]))
        for field in record._fields:
            def short(w, t, dest, objective, level, work, seen, queue):
                try:
                    original(w, t, dest, objective, level, work._replace(**{field: []}),
                             seen, queue)
                except ns["Failure"] as reason:
                    if reason.args != (ns["syntax"].no_room,):
                        raise
                    exhausted.append((operation, field))
                    raise
                raise ValueError(f"{operation}: accepted short {field}")

            setattr(opt, operation, short)
            stream = io.BytesIO(data)
            ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
            if ns["main"]() != 4 or exhausted[-1:] != [(operation, field)]:
                raise ValueError(f"unreached shortage for {operation}.{field}")
        setattr(opt, operation, original)
    # A packed load witnesses a scalar address. Retain the witness
    # and change the lane kind to one of equal width.
    tested = []
    for operation, name in (("loop_vectors", "copy"), ("step_vectors", "steps-load")):
        original = getattr(opt, operation)

        def corrupt(w, t, dest, objective, level, work, seen, queue):
            changed = original(w, t, dest, objective, level, work, seen, queue)
            index = next(i for i in range(dest.used[3])
                         if dest.values[i].op == 14 and dest.values[i].lanes)
            load = dest.values[index]
            wrong = {8: 18, 19: 9}[load.lane_type]
            if not load.payload or not changed:
                raise ValueError(f"{operation}: missing address witness")
            dest.values[index] = load._replace(lane_type=wrong)
            if ns["verifier"].check(w, dest, seen, queue):
                raise ValueError(f"{operation}: accepted incorrect lane")
            dest.values[index] = load
            tested.append(operation)
            return changed

        setattr(opt, operation, corrupt)
        data = (65424).to_bytes(2, "big") + frame(host(cases[name]))
        stream = io.BytesIO(data)
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
        if ns["main"]() or tested[-1:] != [operation]:
            raise ValueError(f"unreached witness test for {operation}")
        setattr(opt, operation, original)
    # Change the address slot's array length without changing the lanes
    # of the load or its consumers. Both widths are valid on x86-64.
    original = opt.loop_vectors

    def wrong_array(w, t, dest, objective, level, work, seen, queue):
        load = next(t.values[i] for i in range(t.used[3])
                    if t.values[i].op == 14 and t.values[i].lanes)
        address = t.values[t.operands[load.start] - 1]
        slot = t.slots[address.payload - 1]
        shape = w.rows[slot.shape]
        if load.payload or not slot.address or shape.length != load.lanes:
            raise ValueError("missing whole-array access")
        w.rows[slot.shape] = shape._replace(length=8)
        if ns["verifier"].check(w, t, seen, queue):
            raise ValueError("accepted wrong array length")
        w.rows[slot.shape] = shape
        tested.append("array")
        return original(w, t, dest, objective, level, work, seen, queue)

    opt.loop_vectors = wrong_array
    data = (65424).to_bytes(2, "big") + frame(host(cases["array-indirect"]))
    stream = io.BytesIO(data)
    ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
    if ns["main"]() or tested[-1:] != ["array"]:
        raise ValueError("unreached array test")
    opt.loop_vectors = original
    print(reader.name, len(exhausted), "short arrays and three invalid accesses rejected",
          flush=True)
