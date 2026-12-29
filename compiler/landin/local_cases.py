"""Compare the local decisions before proofs and the verified packed unit."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io

import slot_cases


def probes():
    for other in ("limit", "8"):
        yield f"late-{other}", f"""limit: u32 = 8
g: (a: u32, yes: bool) -> (r: u32) =
    n: u32 = limit
    r = 0
    if yes then
        r = (a * n) + (a * {other})
    end if
end g
public f: (a: u32, yes: bool) -> (r: u32) =
    r = g(a, yes)
end f
"""
    yield "constants", """first: u32 = 17
second: u32 = first + 2
yes: bool = true
mut changing: u32 = 3
public f: (a: u32) -> (r: u32) =
    if yes then
        r = (second * 2) + changing
    else
        r = a / changing
    end if
end f
"""
    yield "factory", """handler: type = (x: i32) -> (r: i32)
maker: type = () -> (r: handler)
inc_one: (x: i32) -> (r: i32) = x + 1 end inc_one
make: () -> (r: handler) = inc_one end make
call: (f: maker, x: i32) -> (r: i32) =
    g: handler = f()
    r = g(x)
end call
public main: () -> (code: i32) = call(make, 41) end main
"""
    yield "checked", """public f: (a: u32) -> (r: u32) =
    x: u32 = 4294967295
    mut z: u32 = x + 1
    z = a / (x - x)
    z = 2
    r = z
end f
"""
    yield "wrapping", """public f: (a: u64) -> (r: u32) =
    x: u32 = 4294967295
    unchecked begin
        r = u32(a & 4294967295) + (x * x)
    end unchecked
end f
"""
    yield "signed", """public f: (a: i32) -> (r: i32) =
    x: i32 = -77
    r = (x / 3) + (x % 3) + (x >> 2) + (a >> 32)
end f
"""
    yield "repeat", """public f: (a: u32) -> (r: u32) =
    x: u32 = 3 * a
    y: u32 = a * 3
    r = (x + y) | (x + y)
end f
"""
    yield "observed", """extern(c) other: () -> none
public f: (a: u32) -> (r: u32) =
    mut x: u32 = 1
    x = a
    other()
    x = 7
    r = x
end f
"""
    yield "merge", """public f: (a: u32, yes: bool) -> (r: u32) =
    x: u32 = 17
    mut y: u32 = a
    if yes then
        y = x
    else
        y = a + x
    end if
    r = y + x
end f
"""
    yield "through", """public f: (inout a: u32, x: u32) -> (r: u32) =
    a = x
    r = a
end f
"""
    yield "through-call", """extern(c) other: () -> none
public f: (inout a: u32, x: u32) -> (r: u32) =
    a = x
    other()
    r = a
end f
"""
    yield "rotation", """public f: (a: u32) -> (r: u32) =
    r = (a >> 19) ^ (a << 13)
end f
"""
    yield "lane-index", """public f: (a: [4]u32) -> (r: u32) =
    b: [4]u32 = a +% a
    x: usize = 1
    r = b[x + 1]
end f
"""
    for bits in (32, 64):
        half = bits // 2
        mask = 2**half - 1
        for wrong in (False, True):
            yield f"product-{bits}-{int(wrong)}", f"""public f: (x: u{bits}, y: u{bits}) -> (r: u{bits}) =
    xl := x & {mask}
    yl := y & {mask}
    xh := x >> {half}
    yh := y >> {half}
    t := xh * yl + ((xl * yl) >> {half})
    w := (t & {mask}) + xl * {'xh' if wrong else 'yh'}
    r = (t >> {half}) + (xh * yh + (w >> {half}))
end f
"""


def requests(host, frame):
    for name, text in probes():
        for profile in ((4,) if name.startswith("late-") else range(4)):
            for bits in (64, 32):
                tag = 65456 - 2 * profile - int(bits == 32)
                yield name, bits, profile, False, tag.to_bytes(2, "big") + frame(host(text))
    for name, bits, profile, negative, data in slot_cases.requests(host, frame):
        if profile == 4:
            continue
        profile = min(profile, 4)
        tag = 65456 - 2 * profile - int(bits == 32)
        yield name, bits, profile, negative, tag.to_bytes(2, "big") + data[2:]


def coverage(name, width, profile, rows):
    """Require the named probes to reach their decisions, even on a match."""
    code = [r for r in rows if r[0] == 4]
    ops = Counter(r[2] for r in code)
    choices = [r for r in rows if r[0] == 19]
    enabled = profile != 0
    key = f"{name}-{width}-{profile}"

    def require(ok):
        if not ok:
            raise ValueError(f"{key}: missing local decision")

    require(code and (enabled or not choices))
    if name.startswith("product-"):
        selected = enabled and name == f"product-{width}-0"
        require(ops[52] == int(selected))
        require(sum(r[4] for r in code if r[2] in (38, 42)) == 7 * int(selected))
    elif name == "rotation":
        require(ops[51] == int(enabled and width == 64))
    elif name == "constants" and enabled:
        require(not ops[77] and not ops[39] and [r[5] for r in code if r[2] == 16] == [1, 4])
        require(any(r[2] == 0 and r[5] == 38 for r in code))
        require(any(r[6] == 39 for r in choices))
    elif name.startswith("late-"):
        # Inlining copies a local initialized from a nonzero datum.
        # Its value class matches the datum but not the plain literal.
        require(ops[38] == (4 - int(name == "late-limit") if width == 64 else 2))
        require(any(r[0] == 11 for r in rows) == (width == 64))
    elif name == "factory" and enabled:
        calls = [r for r in choices if r[6] == 67]
        require(ops[67] == len(calls) == 2 and calls[1][7] == calls[0][1])
    elif name == "repeat" and enabled:
        require(ops[38] == 1 and ops[42] == 1 and not ops[50])
        require(any(r[2] == 42 and r[5] == r[6] for r in code))
    elif name == "checked":
        # Discard both overwritten stores, keep both possible traps
        # and their original operation spans even with retained locals.
        sites = [(r[2], r[4], r[-2:]) for r in code if r[2] in (42, 39)]
        require(sites == [(42, 0, [74, 79]), (39, 0, [88, 98])])
        if enabled:
            require(sum(r[2] == 4 and r[5] == 4 for r in code) == int(profile == 3))
    elif name == "observed" and enabled:
        require(ops[66] == 1 and ops[4] == (3 if profile == 3 else 1))
        if profile == 3:
            require([r[2] for r in code if r[2] in (4, 66)] == [4, 66, 4, 4])
    elif name == "merge" and enabled:
        require(ops[77] == 1 and any(r[2] == 3 and r[5] == 5 for r in code))
    elif name in ("through", "through-call") and enabled:
        require(ops[15] == 1 and ops[14] == int(name == "through-call"))
    elif name == "lane-index" and enabled:
        require(any(r[0] == 17 and r[3] for r in rows) == (width == 64))
    elif name == "signed" and enabled:
        require(any(r[2] == 0 and r[5:7] == [47, 1] for r in code))
    elif name == "wrapping" and enabled:
        require(not ops[38] and any(r[2] == 9 and r[4] and code[r[5] - 1][2] == 3 for r in code))
    elif name == "inline-pieces" and profile == 4 and width == 64:
        require(any(r[0] == 14 and r[3] for r in rows))
    elif name == "ranged-checks-at-their-edges":
        require(any(r[0] == 17 and r[2] for r in rows))
    return Counter(choices=len(choices), aliases=sum(r[1] != r[2] for r in choices),
                   dropped=sum(not r[5] for r in choices))


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, width, profile, negative, data = request
        key = f"local-{name}-{width}-{profile}"
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        status, *lines = expected.splitlines()
        if bool(int(status)) != negative or (negative and len(lines) != int(status)):
            raise ValueError(f"{key}: unexpected Ada status {status}")
        counts = Counter(refused=1) if negative else Counter(verified=1)
        if not negative:
            rows = [list(map(int, row.split())) for row in lines]
            counts.update(coverage(name, width, profile, rows))
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
        return counts, expected

    cases = list(requests(host, frame))
    if len({r[:3] for r in cases}) != len(cases):
        raise ValueError("duplicate local comparison")
    digest = hashlib.sha256()
    totals = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, response in pool.map(check, cases):
            totals.update(counts)
            digest.update(response)
    print("local", len(cases), "requests", totals, digest.hexdigest(), flush=True)


def controls(reader, host, frame):
    """Exhaust each scratch slice and start again from the verified input."""
    src, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("not a translated reader")
    ns = {}
    exec(compile(src, str(reader), "exec"), ns)
    opt = ns["optimization"]
    original = opt.local_rewrites
    tested = []

    def exercise(name):
        inline = name == "late_nodes"
        text = dict(slot_cases.extra())["inline-pieces"] if inline else dict(probes())["constants"]
        tag = 65448 if inline else 65452
        stream = io.BytesIO(tag.to_bytes(2, "big") + frame(host(text)))
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
        return ns["main"]()

    for field in [k for k in opt.local_work._fields if k != "fold"] + [
            "fold." + k for k in opt.fold_work._fields]:
        def short(w, t, objective, debug, work):
            if field.startswith("fold."):
                smaller = work._replace(fold=work.fold._replace(**{field[5:]: []}))
            else:
                smaller = work._replace(**{field: []})
            try:
                original(w, t, objective, debug, smaller)
            except ns["Failure"] as reason:
                if reason.args != (ns["syntax"].no_room,):
                    raise
                tested.append(field)
                raise
            raise ValueError(f"accepted short {field}")

        opt.local_rewrites = short
        if exercise(field) != 4 or not tested or tested[-1] != field:
            raise ValueError(f"missed short {field}")
    opt.local_rewrites = original
    if exercise("late_nodes") or exercise("fold"):
        raise ValueError("retry with fresh storage failed")
    print("short local work", len(tested), flush=True)

    # Mutate producers only after forwarding has exposed them. Each
    # replacement is well formed in isolation but invalid for its use.
    verify = ns["verifier"].check
    packed = False
    rejected = []

    def mark(w, t, objective, debug, work):
        nonlocal packed
        original(w, t, objective, debug, work)
        packed = True

    def mutate(w, t, seen, queue):
        if not packed:
            return verify(w, t, seen, queue)
        if not verify(w, t, seen, queue):
            raise ValueError(f"{name}: invalid before mutation")
        for i in range(t.used[0]):
            r = t.items[i]
            for j in range(r.value_base, r.value_base + r.values):
                call = t.values[j]
                if not call.count:
                    continue
                at = r.value_base + t.operands[call.start] - 1
                source = t.values[at]
                if call.op == 61 and source.op == 0:
                    t.values[at] = source._replace(payload=0)
                elif call.op == source.op == 65:
                    t.values[at] = source._replace(extra=2)
                elif call.op == source.op == 67:
                    # Use the factory itself where its result is required.
                    t.operands[call.start] = t.operands[source.start]
                else:
                    continue
                if verify(w, t, seen, queue):
                    raise ValueError(f"{name}: accepted wrong producer")
                rejected.append((name, width))
                return False
        raise ValueError(f"{name}: no forwarded producer")

    opt.local_rewrites = mark
    ns["verifier"].check = mutate
    for name, width, profile, _, data in requests(host, frame):
        if profile == 2 and name in ("code-address", "any-converts-to-parents", "factory"):
            packed = False
            stream = io.BytesIO(data)
            ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
            if ns["main"]() != 2 or not rejected or rejected[-1] != (name, width):
                raise ValueError(f"{name}: missed mutation on {width}")
    if len(rejected) != 6:
        raise ValueError("missing forwarded producer cases")
    print("malformed local inputs rejected", len(rejected), flush=True)
