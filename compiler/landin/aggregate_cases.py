"""Whole-unit escape facts, argument copies and parameter homes."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io


PAIR = "pair: type = struct x: i32 y: i32 end pair\n"
WRITE = "set_x: (inout q: pair) -> none = q.x = 9 end set_x\n"
FOREIGN = "extern(c) touch: (p: ptr mut pair) -> none\n"


def probes():
    def caller(body, prefix="", params="", args="", other="b"):
        return PAIR + prefix + f"""read: (p: pair, inout q: pair{params}) -> (n: i32) =
    {body}
end read
public main: () -> (code: i32) =
    mut a: pair = (x: 4, y: 1)
    mut b: pair = zeroed
    code = read(a, {other}{args})
end main
"""

    for other in ("a", "b"):
        suffix = "overlap" if other == "a" else "apart"
        yield "before-" + suffix, caller("q.x = 9 n = p.x", other=other)
        yield "after-" + suffix, caller("n = p.x q.x = 9", other=other)
        yield "direct-" + suffix, caller("set_x(q) n = p.x", WRITE, other=other)
        yield "branch-" + suffix, caller("if q.x == 4 then q.x = 9 end if n = p.x", other=other)
        yield "indirect-" + suffix, caller("f(q) n = p.x", WRITE,
                                         ", f: (inout x: pair) -> none", ", set_x", other)
        yield "recursive-" + suffix, caller(
            "if k == 0 then q.x = 9 else n = read(p, q, k - 1) end if n = p.x",
            params=", k: i32", args=", 2", other=other)
        yield "foreign-" + suffix, caller("touch(addr q) n = p.x", FOREIGN, other=other)
    yield "indirect-retain", caller("f(q) n = p.x", FOREIGN +
        "relay: (inout r: pair) -> none = touch(addr r) end relay\n",
        ", f: (inout x: pair) -> none", ", relay", "a")
    yield "retained", caller("relay(q) n = p.x", FOREIGN +
        "relay: (inout r: pair) -> none = touch(addr r) end relay\n", other="a")
    yield "recursive-retain", caller("relay(q, 2) n = p.x", FOREIGN + """
relay: (inout r: pair, k: i32) -> none =
    if k == 0 then touch(addr r) else relay(r, k - 1) end if
end relay
""", other="a")
    yield "zero", PAIR + """read: (p: pair) -> (n: i32) = n = p.x end read
public main: () -> (code: i32) = code = read(zeroed) end main
"""
    yield "two", PAIR + """public both: (a: pair, b: pair) -> (n: i32) = n = a.x + b.y end both
"""
    yield "array", """public first: (a: [4]i32) -> (n: i32) = n = a[0] end first
"""
    yield "forward", PAIR + """read: (p: pair) -> (n: i32) = n = p.x end read
public relay: (p: pair) -> (n: i32) = n = read(p) end relay
"""
    yield "generic", PAIR + """identity: (t: type, x: t) -> (r: t) = x end identity
public test: (p: pair) -> (n: i32) = q := identity(p) n = q.x end test
"""
    yield "address", PAIR + """public read: (p: pair) -> (n: i32) =
    ptr_p := addr p
    n = ptr_p.val.x
end read
"""
    yield "result", PAIR + """copy: (p: pair) -> (q: pair) = q = p end copy
public read: (p: pair) -> (n: i32) = q := copy(p) n = q.x end read
"""
    yield "slice", """length: (s: []u8) -> (n: usize) = n = lenof s end length
public relay: (s: []u8) -> (n: usize) = n = length(s) end relay
"""
    yield "slice-barrier", """both: (s: []u8, k: usize) -> (n: usize) = n = lenof s + k end both
shorten: (inout s: []u8) -> (n: usize) = s = s[0..<1] n = 0 end shorten
public relay: (inout s: []u8) -> (n: usize) = n = both(s, shorten(s)) end relay
"""
    for width in (2, 4, 8):
        yield f"loop-{width}", f"""public scan: (a: [{width}]i32, k: usize) -> (n: i32) =
    n = 0
    for i in 0..<k do n = n + a[i] end for
end scan
"""
    leaf = PAIR + """mut mark: i32 = 0
read: (p: pair) -> (n: i32) = mark = 1 n = p.x end read
"""
    for count in (16, 17):
        yield f"bound-{count}", leaf + """relay: (inout p: pair) -> (n: i32) = n = read(p) end relay
public main: () -> (code: i32) =
    code = 0
""" + "".join(f"    mut a{i}: pair = (x: {i}, y: 0) code = code + relay(a{i})\n"
              for i in range(count)) + "end main\n"
    for name, call in (("seeded", "left(a, 2)"), ("unseeded", "read(a)")):
        yield name, leaf + f"""left: (inout p: pair, k: i32) -> (n: i32) =
    if k == 0 then n = read(p) else n = right(p, k - 1) end if
end left
right: (inout p: pair, k: i32) -> (n: i32) = n = left(p, k) end right
public main: () -> (code: i32) =
    mut a: pair = zeroed
    code = {call}
end main
"""


def coverage(name, objective, narrow, data):
    from aggregate_execution import execute

    rows = [list(map(int, row.split())) for row in data.splitlines()]
    if rows[:1] != [[0]] or rows.count([26]) != 1 or rows.count([27]) != 1:
        raise ValueError(f"{name}: missing verified unit")
    start = rows.index([26])
    split = rows.index([27])
    inlined = objective == 3
    if inlined != (start > 1) or any(row[0] != 10 for row in rows[1:start]):
        raise ValueError(f"{name}: unexpected inline decisions")
    facts = [r for r in rows if r[0] == 28]
    fences = [r for r in rows if r[0] == 29]
    homes = [r for r in rows if r[0] == 30 and r[3]]
    before = [r for r in rows[start+1:split] if r[0] < 28]
    after = [r for r in rows[split+1:] if r[0] < 28]
    if not facts or len(facts) != len(fences) or len(facts) != sum(r[0] == 2 for r in before):
        raise ValueError(f"{name}: incomplete facts")
    if inlined:
        aliases = [r for r in before if r[0] == 12]
        moved = [r for r in after if r[0] == 12]
        if not aliases or len(aliases) != len(moved):
            raise ValueError(f"{name}: missing aliases")
        if name == "forward" and not (aliases[0][6] == 1 and moved[0][6] == 2):
            raise ValueError("inlined alias did not move to the incoming address")
    if not objective and (homes or before != after):
        raise ValueError(f"{name}: disabled pass changed unit")
    if name in ("seeded", "unseeded", "bound-16", "bound-17"):
        safe = name in ("seeded", "bound-16")
        if facts[0][4] != int(not safe) or fences[0][2] != int(safe):
            raise ValueError(f"{name}: wrong conflict or fence")
    if name == "bound-16" and len(facts[0][6:]) != 16:
        raise ValueError("lost a private root")
    if name == "bound-17" and not facts[0][5]:
        raise ValueError("missing widening")
    if name in ("retained", "recursive-retain", "indirect-retain") and sum(r[2] for r in facts) != 2:
        raise ValueError(f"{name}: missing retention")
    expected = 0
    if name.startswith("loop-"):
        expected = int(int(name[5:]) > (2 if narrow else 4))
    elif name == "generic":
        expected = 1 + int(objective == 2)
    elif name in ("two", "result", "slice", "forward"):
        expected = 2
    elif name in ("zero", "array", "slice-barrier") or name.startswith("after-"):
        expected = 1
    elif name in ("seeded", "bound-16") or (name.endswith("-apart") and not name.startswith("recursive-")):
        expected = int(objective == 2)
    if len(homes) != (expected if objective else 0):
        raise ValueError(f"{name}/{objective}/{narrow}: unexpected homes {homes}")

    def copies(unit):
        return sum(r[0] == 4 and r[2] == 22 for r in unit)
    if name.startswith("slice") and (not copies(before) or copies(before) - copies(after) != int(name == "slice" and objective != 0)):
        raise ValueError(f"{name}: wrong copy decision")
    runs = 0
    if name.endswith(("-apart", "-overlap")) or name in ("zero", "retained", "recursive-retain", "indirect-retain"):
        result = execute(before)
        writes = [] if name in ("zero", "branch-apart") else [9]
        if result != (0 if name == "zero" else 4, writes) or result != execute(rows[split+1:]):
            raise ValueError(f"{name}: changed execution {result}")
        runs = 1
    return Counter(homes=len(homes), fenced=sum(r[2] for r in fences),
                   retained=sum(r[2] for r in facts), executions=runs)


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, source, tag = request
        data = tag.to_bytes(2, "big") + frame(host(source))
        key = f"aggregates-{name}-{tag}"
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        counts = coverage(name, (65416 - tag) // 2, tag % 2, expected)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
        return counts, expected

    cases = [(name, source, tag) for name, source in probes() for tag in range(65411, 65417)]
    cases.extend((name, source, 65410) for name, source in probes()
                 if name in ("forward", "before-apart", "direct-apart"))
    digest = hashlib.sha256()
    totals = Counter()
    with ThreadPoolExecutor(max_workers=10) as pool:
        for counts, response in pool.map(check, cases):
            totals.update(counts)
            digest.update(response)
    print("aggregates", len(cases), "requests", totals, digest.hexdigest(), flush=True)


def controls(reader, host, frame):
    """Reuse the translated probe with one shortened pool or bad home."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("not a translated reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    original = opt.in_place
    cases = dict(probes())
    tested = []

    def drive(name, hook, expected):
        opt.in_place = hook
        stream = io.BytesIO((65412).to_bytes(2, "big") + frame(host(cases[name])))
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
        if ns["main"]() != expected:
            raise ValueError(f"{name}: unexpected control result")

    for field in (*opt.aggregate_work._fields, "homes"):
        def short(w, t, objective, work, seen, queue):
            if field == "homes":
                t = t._replace(slots=ns["view"](t.slots, 0, t.used[1]))
            else:
                work = work._replace(**{field: []})
            try:
                original(w, t, objective, work, seen, queue)
            except ns["Failure"] as reason:
                if reason.args != (ns["syntax"].no_room,):
                    raise
                tested.append(field)
                raise
            raise ValueError(f"accepted short {field}")

        drive("slice", short, 4)
        if tested[-1:] != [field]:
            raise ValueError(f"unreached shortage for {field}")

    def corrupt(w, t, objective, work, seen, queue):
        original(w, t, objective, work, seen, queue)
        cell = t.slots[0]
        if not cell.home or not t.slots[1].home:
            raise ValueError("missing homes")
        for home in (0, t.items[0].slots + 1, t.slots[1].home, 1):
            t.slots[0] = cell._replace(home=home)
            if ns["verifier"].check(w, t, seen, queue):
                raise ValueError(f"accepted invalid home {home}")
            tested.append(home)
        t.slots[0] = cell

    drive("two", corrupt, 0)
    if len(tested) != len(opt.aggregate_work._fields) + 5:
        raise ValueError("unreached controls")
    print("aggregate controls", reader.name, tested, flush=True)
