"""Check the two final rewrites of simplification in isolation."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import random

import lowering_cases


def expressions():
    for name, expr in (
            ("majority", "(a & b) ^ (a & c) ^ (b & c)"),
            ("either", "(b & a) | (a & c)"),
            ("choice", "(a & b) ^ (~a & c)"),
            ("reverse", "(c & ~a) ^ (b & a)"),
            ("twice", "((a & b) ^ (~a & c)) | ((b & a) ^ (~b & c))"),
            ("wrong", "(a & b) ^ (~c & b)"),
            ("checked", "(a & (b + c)) ^ (a & c)"),
            ("sum", "(a & b) + (a & c)"),
            ("turn", "(a << 3) ^ (b << 9)"),
            ("equal", "(a << 9) & (b << 9)"),
            ("chain", "(a << 17) | (b << 9) | (c << 3)"),
            ("zero", "(a << 0) | (b << 9)"),
            ("wide", "(a << 40) | (b << 3)"),
            ("word", "(a << 5) ^ (b << 7)")):
        kind = {"wide": "u64", "word": "usize"}.get(name, "u32")
        yield name, f"""public f: (a: {kind}, b: {kind}, c: {kind}) -> (r: {kind}) =
    r = {expr}
end f
"""


def views():
    for a, b in (("f32", "u32"), ("u32", "f32"), ("f64", "u64"), ("u64", "f64")):
        yield f"view-{a}", f"""public f: (a: {a}) -> (r: {b}) =
    view: ptr {b} = ptr(usize(addr a))
    r = view.val
end f
"""
    for count in (4, 5):
        # The pointer conversion itself contributes the last conversion.
        address = "usize(" * (count - 1) + "addr a" + ")" * (count - 1)
        yield f"depth-{count}", f"""public f: (a: f32) -> (r: u32) =
    view: ptr u32 = ptr({address})
    r = view.val
end f
"""
    for name, kind, before, read in (
            ("narrow", "u32", "", "view.val"),
            ("reused", "u64", "", "view.val +% view.val"),
            ("barrier", "u64", "observe()", "view.val"),
            ("changed", "u64", "x = 2.0", "view.val")):
        prefix = "extern(c) observe: () -> none\n" if before == "observe()" else ""
        yield name, prefix + f"""public f: (a: f64) -> (r: {kind}) =
    mut x: f64 = a
    view: ptr {kind} = ptr(usize(addr x))
    {before}
    r = {read}
end f
"""
    yield "two-views", """public f: (a: f64, b: f64) -> (r: u64) =
    x: ptr u64 = ptr(usize(addr a))
    y: ptr u64 = ptr(usize(addr b))
    r = x.val ^ y.val
end f
"""


def inputs(host):
    for name, text in (*expressions(), *views()):
        yield name, host(text), False, range(3, 6)
    yield "intervening-call", host("""extern(c) other: () -> (v: u32)
public f: (a: u32, b: u32) -> (r: u32) =
    r = (a & other()) ^ (a & b)
end f
"""), False, range(3, 6)
    yield "two-bodies", host("""public f: (a: u32, b: u32, c: u32) -> (r: u32) =
    r = (a & b) ^ (~a & c)
end f
public g: (x: u64, y: u64, z: u64) -> (r: u64) =
    r = (y & x) ^ (z & ~x)
end g
"""), False, range(3, 6)
    yield "inline", host("""choose: (a: u32, b: u32, c: u32) -> (r: u32) =
    r = (a & b) ^ (~a & c)
end choose
public main: () -> (code: i32) = i32(choose(1, 2, 3)) end main
"""), False, (0, 1, 2, 6)
    yield "join", host("""public f: (flag: bool, a: u32, b: u32) -> (r: u32) =
    mut local: u32 = a
    if flag then
        local = a + b
    else
        local = a - b
    end if
    r = local
end f
"""), False, (0, 1, 2)
    for name, text, negative in lowering_cases.cases():
        yield name, host(text), negative, (2,)
    for name, group, negative in lowering_cases.projects(host):
        yield name, group, negative, (2,)


def evaluate(code, args, bits):
    """Single-block probes only. Keep float inputs as unmodified bits."""
    slots = dict(enumerate(args, 1))
    v = [None]
    mask = (1 << bits) - 1
    for row in code:
        op = row[2]
        operands = row[5:-3]
        if op == 0:
            value = row[5]
        elif op == 3:
            value = slots[row[5]]
        elif op == 4:
            slots[row[5]] = v[row[6]]
            value = None
        elif op == 6:
            value = row[6]  # nonzero frame slot id stands for its address
        elif op in (9, 10, 11, 12):
            value = v[operands[-1]]
            if op == 11 and not row[6] <= value <= row[8]:
                return ("trap", *row[-3:])
        elif op == 14:
            value = slots[v[row[6]]]
        elif op == 34:
            value = ~v[row[5]] & mask
        elif op == 78:
            return ("return", v[row[5]])
        else:
            x, y = (v[i] for i in operands)
            if op == 42:
                value = x + y
                if value > mask and not row[4]:
                    return ("trap", *row[-3:])
                value &= mask
            elif op == 48:
                value = x & y
            elif op == 49:
                value = x ^ y
            elif op == 50:
                value = x | y
            elif op == 51:
                value = ((x << y) | (x >> (bits - y))) & mask
            else:
                raise ValueError(f"unhandled operation {row}")
        v.append(value)
    raise ValueError("no return")


def decisions(name, width, profile, rows):
    code = [r for r in rows if r[0] == 4]
    ops = Counter(r[2] for r in code)
    if not code:
        raise ValueError(f"{name}: no verified code")
    if name == "join" and (ops[77], ops[42], ops[43]) != (1, 1, 1):
        raise ValueError("lost branch or trapping operation")
    if name == "inline" and profile == 6:
        sites = [r for r in rows if r[0] == 11]
        if len(sites) != int(width == 64):
            raise ValueError("wrong number of inline sites")
        if sites:
            owner, site = sites[0][1:3]
            block, = [r[2] for r in rows if r[0] == 14 and r[1] == owner and r[3] == site]
            copied = [r for r in code if r[1] == block]
            if [r[2] for r in copied if r[2] in (34, 48, 49)] != [49, 48, 49]:
                raise ValueError("missing choice rewrite inside the inline site")
            insertion, = [r for r in copied if r[2] == 48]
            result = next(r for r in reversed(copied) if r[2] == 49)
            if insertion[-3:] != result[-3:]:
                raise ValueError("inserted AND lost the inlined expression's span")
    if profile < 3 or profile == 6:
        return Counter(verified=1), None
    enabled = profile != 3
    if name == "intervening-call":
        if (ops[48], ops[66]) != (2, 1):
            raise ValueError("factored loads across a call")
        return Counter(verified=1), None
    if name == "two-bodies":
        if (ops[48], ops[34]) != ((2, 0) if enabled else (4, 2)):
            raise ValueError("missing per-routine insertion")
        return Counter(verified=1), None
    casts = 1 if name.startswith("view-") or name == "depth-4" else 2 if name == "two-views" else 0
    if name == "depth-5" and (ops[14], ops[11], ops[9]) != (1, 1, 5):
        raise ValueError("exhausted address proof did not keep the original chain")
    if ops[10] != (casts if enabled and width == 64 else 0):
        raise ValueError(f"{name}: wrong bit cast decision {ops}")
    if casts and (ops[14] + ops[10] != casts or ops[11] != ops[14]):
        raise ValueError(f"{name}: wrong indirect load or null check count")
    if name in ("narrow", "barrier", "changed", "reused"):
        if ops[14] != (2 if name == "reused" else 1) or not ops[11]:
            raise ValueError(f"{name}: missing observable load")
        if name == "barrier" and ops[66] != 1:
            raise ValueError("lost call")
        return Counter(verified=1), None
    products = {"majority": 3, "either": 2, "choice": 2, "reverse": 2,
                "twice": 4, "wrong": 2, "checked": 2, "sum": 2}
    if name in products:
        removed = {"twice": 2, "sum": 0}.get(name, 1) if enabled else 0
        if ops[48] != products[name] - removed:
            raise ValueError(f"{name}: wrong factorization {ops}")
        if name in ("choice", "reverse", "twice", "wrong"):
            if ops[34] != (int(name == "wrong") if enabled else products[name] // 2):
                raise ValueError(f"{name}: wrong complement decision")
    if name in ("turn", "equal", "chain", "zero", "wide", "word"):
        expected = 3 if name == "chain" else 2
        if ops[51] != expected - int(enabled and name == "equal"):
            raise ValueError(f"{name}: wrong rotation count")
        if enabled and name != "zero" and code[-4][2] != 51:
            raise ValueError(f"{name}: missing final rotation")
    bits = width if name == "word" else 64 if name in ("wide", "two-views", "view-u64", "view-f64") else 32
    rng = random.Random(2448)
    mask = (1 << bits) - 1
    data = [(0, 0, 0), (mask, mask, mask), (mask, 1, mask),
            (1 << (bits - 1), mask, 0), (mask - 1, 1, 1)]
    data.extend(tuple(rng.getrandbits(bits) for _ in range(3)) for _ in range(128))
    answers = [evaluate(code, args, bits) for args in data]
    traps = sum(x[0] == "trap" for x in answers)
    if (name in ("checked", "sum")) != bool(traps):
        raise ValueError(f"{name}: wrong overflow behaviour")
    return Counter(verified=1, casts=ops[10], traps=traps, returns=len(data)-traps), answers


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, width, negative, profiles, source = request
        baseline = None
        counts = Counter()
        responses = []
        for profile in profiles:
            tag = 65470 - 2 * profile - int(width == 32)
            data = tag.to_bytes(2, "big") + frame(source)
            key = f"bits-{name}-{width}-{profile}"
            (output / f"{key}.in").write_bytes(data)
            expected = run([reference], output / f"{key}.ada", data)
            status, *lines = expected.splitlines()
            if bool(int(status)) != negative or (negative and len(lines) != int(status)):
                raise ValueError(f"{key}: unexpected Ada status {status}")
            if negative:
                counts.update(refused=1)
            else:
                stats, answers = decisions(name, width, profile,
                                           [list(map(int, row.split())) for row in lines])
                counts.update(stats)
                if profile == 3:
                    baseline = answers
                elif answers != baseline:
                    raise ValueError(f"{key}: result or trap site changed")
            for label, command in programs.items():
                path = output / f"{key}.{label}"
                if run(command, path, data) != expected:
                    raise ValueError(f"{path} differs from Ada")
            responses.append(expected)
        return counts, responses

    requests = [(name, width, negative or width == 32 and name in lowering_cases.HOST_ONLY,
                 profiles, source) for name, source, negative, profiles in inputs(host)
                for width in (64, 32)]
    if len({(r[0], r[1]) for r in requests}) != len(requests):
        raise ValueError("duplicate bit case")
    digest = hashlib.sha256()
    totals = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, responses in pool.map(check, requests):
            totals.update(counts)
            for data in responses:
                digest.update(data)
    print("bits", len(requests) // 2, "groups", sum(len(r[3]) for r in requests),
          "requests", totals, digest.hexdigest(), flush=True)


def controls(reader, host, frame):
    """Retry each short workspace from a fresh verified unit."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("expected translated comparison reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    original = opt.bit_casts
    identities = opt.identities
    tested = []

    def exercise(text):
        data = (65460).to_bytes(2, "big") + frame(host(text))
        stream = io.BytesIO(data)
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
        return ns["main"]()

    for name, function, text in (
            ("bit_casts", original, dict(views())["view-u64"]),
            ("identities", identities, dict(expressions())["choice"])):
        for field in opt.bit_work._fields:
            if name == "identities" and field == "slots":
                continue

            def short(w, t, objective, work):
                try:
                    function(w, t, objective, work._replace(**{field: []}))
                except ns["Failure"] as reason:
                    if reason.args != (ns["syntax"].no_room,):
                        raise
                    tested.append((name, field))
                    raise
                raise ValueError(f"{name}: accepted short {field}")

            setattr(opt, name, short)
            if exercise(text) != 4 or not tested or tested[-1] != (name, field):
                raise ValueError(f"{name}: missing short {field} control")
            setattr(opt, name, function)
        if exercise(text) != 0:
            raise ValueError(f"{name}: failed after short fill")

    # A range test on an address can be stricter than a null check.
    # This verified mutation is local to the translated reader.
    def narrower(w, t, objective, work):
        index = next(i for i in range(t.used[3]) if t.values[i].op == 11)
        t.values[index] = t.values[index]._replace(upper=17)
        if not ns["verifier"].check(w, t, [0], [0]):
            raise ValueError("invalid range witness")
        original(w, t, objective, work)
        if t.values[index].op != 11 or t.values[index].upper != 17:
            raise ValueError("removed a trapping range check")
        tested.append("narrower")

    opt.bit_casts = narrower
    if exercise(dict(views())["view-u64"]) or tested[-1] != "narrower":
        raise ValueError("missing range control")

    # Value numbering can give both rotations the same Number id. Its
    # last use moves from the second rotation to the final result.
    def shared_count(w, t, objective, work):
        early, late = [t.values[i] for i in range(t.used[3]) if t.values[i].op == 51]
        t.operands[late.start + 1] = t.operands[early.start + 1]
        if not ns["verifier"].check(w, t, [0], [0]):
            raise ValueError("invalid shared count witness")
        identities(w, t, objective, work)
        turned, = [t.values[i] for i in range(t.used[3]) if t.values[i].op == 51]
        count = t.values[t.operands[turned.start + 1] - 1]
        if count.op != 0 or count.payload != 9:
            raise ValueError("lost shared rotation count")
        tested.append("shared")

    opt.bit_casts = original
    opt.identities = shared_count
    if exercise(dict(expressions())["equal"]) or tested[-1] != "shared":
        raise ValueError("missing shared count control")
