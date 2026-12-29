"""Compare one isolated inlining pass with both verifiers enabled."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path

import lowering_cases


def extra():
    for path in (
            "runtime/inline-copies-trap-in-place", "runtime/r490-generic-inline-struct",
            "runtime/multiple-named-returns", "runtime/declared-errors-direct-and-inferred",
            "runtime/r230-composition", "runtime/r491-function-final-values",
            "positive/r440-origin-forwarding-positions", "runtime/escaping-into-group-state",
            "runtime/r490-generic-recovery-frontier"):
        source, = (Path("compiler/tests/fixtures") / path).glob("*.ldn")
        yield source.parent.name, source.read_text()
    errors = """odd: atom
large: atom
half: (value: u32) -> (result: u32) ! odd | large =
    fail odd when value % 2 == 1
    fail large when value > 1000
    result = value / 2
end half
"""
    yield "recover-atom-arg", errors + """name: (p: odd | large) -> (v: u32) = v = if p == odd then 1 else 2 end if end name
public main: () -> (code: i32) =
    mut d: u32 = 0
    d = half(7) else (problem)
        name(problem)
    end
    code = i32(d)
end main
"""
    shared = errors + """show: (t: type, value: t) -> (r: t) = value end show
keep: (t: type, value: t) -> (n: u32) = _ = value n = 1 end keep
late: (value: u32) -> (result: u32) ! ... = result = try half(value) end late
"""
    for first, second in (("late", "half"), ("half", "late")):
        yield f"shared-{first}", shared + f"""public main: () -> (code: i32) =
    a: u32 = {first}(7) else (problem)
        keep(show(problem))
    end
    b: u32 = {second}(7) else (problem)
        keep(show(problem))
    end
    code = i32(a + b)
end main
"""
    yield "shared-result", shared + """other: (x: u32) -> (y: u32) ! ... = y = try half(x) end other
use: (t: type, x: t) -> (code: i32) =
    _ = x
    a: u32 = late(7) else (problem)
        tmp := show(problem)
        keep(tmp)
    end
    b: u32 = other(7) else (problem)
        tmp := show(problem)
        keep(tmp)
    end
    code = i32(a + b)
end use
public main: () -> (code: i32) = code = use(2) end main
"""
    paired = shared + """third: (x: u32) -> (y: u32) ! odd | large =
    fail large when x > 10
    fail odd when x == 3
    y = x
end third
"""
    main = "public main: () -> (code: i32) = code = i32(one() + two()) end main\n"
    for outer in ("late", "half"):
        yield f"inside-{outer}", paired + f"""one: () -> (n: u32) =
    a: u32 = {outer}(7) else (p)
        _ = p
        c: u32 = third(7) else (q)
            keep(show(q))
        end
        c
    end
    b: u32 = half(7) else (problem)
        keep(show(problem))
    end
    n = a + b
end one
two: () -> (n: u32) = n = half(7) else (p) 1 end end two
""" + main
    via = """via: (t: type, x: t) -> (r: u32) =
    _ = x
    r = half(7) else (problem)
        keep(show(problem))
    end
end via
"""
    through = via + "one: () -> (n: u32) = n = via(7) end one\n"
    direct = """two: () -> (n: u32) =
    n = third(7) else (problem)
        keep(show(problem))
    end
end two
"""
    yield "via-first", paired + through + direct + main
    yield "via-last", paired + direct + through + main
    yield "via-sibling", paired + via + """public main: () -> (code: i32) =
    a: u32 = third(7) else (problem)
        keep(show(problem))
    end
    b: u32 = via(7)
    code = i32(a + b)
end main
"""
    yield from frontier_cases(paired, via)
    yield from provider_cases(paired)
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
    yield "assembly-reload", """step: (i: f64) -> (v: f64) = v = i + 1.0 end step
public main: () -> (code: i32) =
    mut x: f64 = 4.0
    unchecked begin
        y := compiler.fused_multiply_add(
            assembler.block("sqrtsd {x}, {r}", in x: f64 at float = x, out r: f64 at float),
            step(x), x)
        code = i32(y)
    end unchecked
end main
"""
    yield "arguments", """pair: type = struct a: i32 end pair
mut total: i32 = 0
take: (x: pair) -> (v: i32) = inc total v = x.a end take
through: (inout p: pair) -> (v: i32) = v = take(p) end through
public main: () -> (code: i32) =
    mut p: pair = zeroed
    code = through(p)
end main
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


def frontier_cases(paired, via):
    # Equal atom sets can have different storage. Compete for the
    # same specialization from two places with different prerequisites.
    sibling = """    b: u32 = half(7) else (p)
        keep(show(p))
    end
    code = i32(a + b)
end main
"""
    main = "public main: () -> (code: i32) =\n"
    yield "frontier-round", paired + """relay: (t: type, x: t, v: u32) -> (r: u32) ! odd | large =
    _ = x
    r = try half(v)
end relay
slow: (v: u32) -> (r: u32) ! ... =
    r = late(v) else (p)
        try relay(p, v)
    end
end slow
""" + main + """    a: u32 = slow(7) else (p)
        keep(show(p))
    end
""" + sibling.replace("half(7)", "late(7)")
    yield "frontier-loop", paired + main + """    a: u32 = late(7) else (p)
        mut s: u32 = 0
        for i in 0..<keep(p) do
            c: u32 = third(7) else (q)
                keep(show(q))
            end
            s = s + c + i
        end for
        s
    end
""" + sibling
    yield "frontier-call", paired + """pick: (t: type, x: t) -> (r: u32) ! odd | large =
    _ = x
    r = try third(7)
end pick
""" + main + """    a: u32 = late(7) else (p)
        c: u32 = pick(p) else (q)
            keep(show(q))
        end
        c
    end
""" + sibling
    argument = """third(7) else (q)
        keep(show(q))
    end"""
    extra = via.replace("x: t)", "x: t, k: u32)").replace("half(7)", "half(k)")
    for name, routine, args in (
            ("deduced", via, argument), ("ordinary", extra, "5, " + argument),
            ("nested", extra + via.replace("via", "other").replace("half", "third"),
             "5, other(7)")):
        yield f"frontier-{name}", paired + routine + main + f"""    a: u32 = via({args})
    code = i32(a)
end main
"""
    yield "frontier-local", paired + extra + main + f"""    c: u32 = {argument}
    a := via(5, {argument})
    code = i32(a + c)
end main
"""
    yield "frontier-tail", paired + main + """    a: u32 = third(7) else (p)
        c: u32 = keep(7)
        _ = c
        keep(show(p))
    end
    code = i32(a)
end main
"""


def provider_cases(paired):
    # One type has two conformances. Instantiating one must not
    # supply a witness for an unrelated dynamic selection.
    definitions = """box: type (t: type) = struct
    value: t
end box
display: type = concept (t: type)
    code: (self: ptr t) -> (value: u32)
end display
see: type = concept (t: type)
    read: (self: ptr t) -> (value: u32)
end see
box_code: (t: type, self: ptr box(t)) -> (value: u32) =
    value = keep(show(self.val.value))
end box_code
box_read: (t: type, self: ptr box(t)) -> (value: u32) =
    value = keep(show(self.val.value))
end box_read
(t: type) box(t) is display (code: box_code)
(t: type) box(t) is see (read: box_read)
look: (t: type is see, k: ptr t) -> (value: u32) = value = t.read(k) end look
use: (d: any display) -> (value: u32) = value = d.code() end use
apply: (t: type, x: t, d: any display) -> (value: u32) = _ = x value = d.code() end apply
"""
    program = paired + definitions + """oops: type = odd | large
shown: type = any display
public main: () -> (code: i32) =
    a: u32 = half(7) else (p)
        held: box(oops) = (value: p)
"""
    for name, expr in (
            ("bound", "d: any display = any(addr held)\n        d.code()"),
            ("alias", "d: shown = any(addr held)\n        d.code()"),
            ("inferred", "w := use(any(addr held))\n        w"),
            ("inferred-generic", "w := apply(7, any(addr held))\n        w"),
            ("argument", "use(any(addr held))"),
            ("generic", "apply(7, any(addr held))"),
            ("static", "look(addr held)")):
        yield f"provider-{name}", program + f"""        {expr}
    end
    b: u32 = third(7) else (q)
        keep(show(q))
    end
    code = i32(a + b)
end main
"""
    yield "mixed-evidence", program + """        use(any(addr held))
    end
    b: u32 = third(7) else (q)
        other: box(oops) = (value: q)
        look(addr other)
    end
    code = i32(a + b)
end main
"""
    yield "mixed-plain", definitions.replace("keep(show(self.val.value))", "u32(sizeof t)") + """public main: () -> (code: i32) =
    a: box(u16) = (value: 1)
    b: box(u16) = (value: 2)
    x: u32 = use(any(addr a))
    y: u32 = look(addr b)
    code = i32(x + y)
end main
"""
    witnesses = """public main: () -> (code: i32) =
    a: box(u16) = (value: 1)
    b: box(u8) = (value: 2)
    x: u32 = use(any(addr a))
    e: any display = any(addr b)
    code = i32(x + e.code())
end main
"""
    yield "two-witnesses", paired + definitions + witnesses
    yield "unused-witness", paired + definitions + """solid: type = struct
    value: u16
end solid
solid_code: (self: ptr solid) -> (value: u32) = value = 7 end solid_code
solid is display (code: solid_code)
""" + witnesses
    yield "deferred-provider", paired + definitions + """read_box: (t: type, x: t) -> (n: u32) =
    held: box(t) = (value: x)
    w := use(any(addr held))
    n = w
end read_box
public main: () -> (code: i32) =
    a: u32 = late(7) else (p)
        read_box(p)
    end
    b: box(u16) = (value: 2)
    code = i32(a + use(any(addr b)))
end main
"""
    yield "provider-body", paired + definitions + """read_box: (t: type, x: t) -> (n: u32) =
    held: box(t) = (value: x)
    d: any display = any(addr held)
    n = d.code()
end read_box
public main: () -> (code: i32) =
    a: u32 = half(7) else (p)
        read_box(p)
    end
    b: u32 = third(7) else (q)
        keep(show(q))
    end
    code = i32(a + b)
end main
"""
    yield "provider-initializers", paired + """one: () -> (n: u32) =
    x := keep(1)
    c: u32 = third(7) else (q)
        y := keep(u8(7))
        y + keep(show(q))
    end
    _ = x + c
    half(7) else (p)
        z := keep(u16(7))
        z + keep(show(p))
    end
end one
public main: () -> (code: i32) = code = i32(one()) end main
"""


def requests(host, frame):
    groups = [(name, host(text), False) for name, text in extra()]
    matrix = {name for name, *_ in groups}
    groups.extend((name, host(text), negative)
                  for name, text, negative in lowering_cases.cases())
    groups.extend(lowering_cases.projects(host))
    if len({name for name, *_ in groups}) != len(groups):
        raise ValueError("duplicate inlining case")
    hosted = lowering_cases.HOST_ONLY | {"assembly-reload"}
    for name, source, negative in groups:
        for profile in (range(3) if name in matrix else (2,)):
            for width in (64, 32):
                tag = 65488 - 2 * profile - int(width == 32)
                yield (name, width, profile, negative or width == 32 and name in hosted,
                       tag.to_bytes(2, "big") + frame(source))


def trap(rows):
    """Follow main until the checked byte add traps. This witness has no branches."""
    values, slots, sites, blocks = {}, {}, {}, {}
    item = 0
    block = 1
    sums = []
    for line in rows:
        row = list(map(int, line.split()))
        if row[0] == 11 and row[1] == 2:
            sites[row[2]] = row[-3:]
        elif row[0] == 14 and row[1] == 2:
            blocks[row[2]] = row[3]
        elif row[0] == 1:
            item += 1
        elif row[0] == 4 and item == 2:
            _, current, op, _, _, *args = row[:-3]
            if current != block:
                raise ValueError("unexpected control flow before trap")
            value = None
            if op == 0:
                value = args[0]
            elif op == 3:
                value = slots[args[0]]
            elif op == 4:
                slots[args[0]] = values[args[1]]
            elif op == 76:
                block = args[0]
            elif op == 42:
                value = values[args[0]] + values[args[1]]
                sums.append((value, blocks[block]))
                if value > 255:
                    if sums != [(250, 1), (450, 2)] or sites[1] == sites[2]:
                        raise ValueError("wrong trap or inline site")
                    return
            else:
                raise ValueError(f"unexpected opcode {op} before trap")
            values[len(values) + 1] = value
    raise ValueError("missing byte overflow")


def coverage(key, expected, name, width, profile, negative):
    status, *lines = expected.splitlines()
    if (int(status) != 0) != negative:
        raise ValueError(f"{key}: unexpected Ada status {status}")
    if negative:
        if len(lines) != int(status):
            raise ValueError(f"{key}: missing refusal")
        return Counter(refused=1)
    counts = Counter(verified=1)
    decisions, sites, calls, checks, aliases = [], [], [], [], []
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
            aliases.append(row)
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
        if copies:
            trap(lines)
    if name == "forward":
        targets = [5, 1, 1, 4] if width == 64 and profile else [6, 2, 3, 4]
        if (copies and calls) or (not copies and calls[-4:] != targets):
            raise ValueError(f"{key}: incorrect forwarding")
    if copies:
        if name == "multiple-named-returns" and not all(
                any(d[2] == target and d[3] == 2 for d in decisions) for target in (6, 8)):
            raise ValueError(f"{key}: copied anonymous result bundle")
        if name in ("recover-atom-arg", "escaping-into-group-state"):
            if not sites or any(row.startswith(b" 12 ") and int(row.split()[4])
                                for row in lines):
                raise ValueError(f"{key}: unexpected parameter alias or missing copy")
        if name == "r490-generic-recovery-frontier" and counts["bindings"] != 12:
            raise ValueError(f"{key}: lost atom set identity across instances")
        if name in ("shared-half", "shared-late"):
            # Only show on the declared arm can use the recovered slot.
            target = (1, 5) if name == "shared-half" else (3, 9)
            if [(r[2], r[7]) for r in aliases if r[1] == 3] != [target]:
                raise ValueError(f"{key}: wrong recovery supplied the shared instance")
        if name == "shared-result":
            # The first show can read through. Both results can feed keep.
            if [r[2] for r in aliases if r[1] == 5] != [1, 2, 4]:
                raise ValueError(f"{key}: shared instance lost its result descriptor")
        if name in ("inside-half", "inside-late", "via-first", "via-last"):
            # Compare the first caller's alias with the one reached through
            # the instance. A count alone cannot identify the winning set.
            expected_sites = {
                "inside-half": [(4, 1, 9)], "inside-late": [(4, 1, 9)],
                "via-first": [(4, 2, 6), (6, 4, 12), (7, 1, 5)],
                "via-last": [(4, 1, 4), (6, 6, 7)],
            }
            if [(r[1], r[2], r[7]) for r in aliases if r[1] >= 4] != expected_sites[name]:
                raise ValueError(f"{key}: wrong nested recovery or instance order")
        if name == "via-sibling":
            targets = [d[2] for d in decisions if d[1] == 4 and d[6] == 0]
            if targets != [3, 5, 6, 7]:
                raise ValueError(f"{key}: later sibling claimed a recovery symbol")
        if name.startswith("frontier-"):
            # Routine 5 is main in the round test, 4 in the rest.
            caller = 5 if name == "frontier-round" else 4
            wanted = {
                "round": [(3, 9)], "loop": [(4, 18)], "call": [(3, 13)],
                "deduced": [(3, 4), (4, 14)],
                "ordinary": [(3, 3), (3, 5), (4, 16)],
                "nested": [(2, 3), (3, 8)],
                "local": [(5, 7), (5, 9), (6, 25)], "tail": [(2, 5)],
            }
            if [(r[2], r[7]) for r in aliases if r[1] == caller] != wanted[name[9:]]:
                raise ValueError(f"{key}: wrong recovery site or argument storage")
            if name == "frontier-tail" and [
                    d[2] for d in decisions if d[1] == caller and d[6] == 0] != [3, 7, 5, 6]:
                raise ValueError(f"{key}: recovery tail discovered after its statements")
        if name == "deferred-provider":
            # The argument in read_box needs its provider before the
            # argument in main, even though main is lowered first.
            builds = [list(map(int, line.split())) for line in lines
                      if line.startswith(b" 4 ")]
            if [r[5] for r in builds if r[2] == 62] != [2, 4, 2]:
                raise ValueError(f"{key}: wrong provider in copied initializer")
        if name in ("mixed-evidence", "mixed-plain", "two-witnesses", "unused-witness"):
            # The static constraint gets table 1 before the contextual
            # argument gets its plain and erased tables, 2 and 3.
            projections = [list(map(int, line.split())) for line in lines
                           if line.startswith(b" 4 ")]
            # With two implementations of one interface, both
            # projections must use the first concrete shape witness.
            tables = {2} if name in ("two-witnesses", "unused-witness") else {1, 3}
            if {r[5] for r in projections if r[2] == 63} != tables:
                raise ValueError(f"{key}: static and erased tables out of order")
        if name.startswith("provider-"):
            # The argument and its provider compete for the same
            # specialization. Check both the chosen slot and call order.
            wanted = {
                "bound": ([], [1, 3, 7, 8]),
                "alias": ([], [1, 3, 7, 8]),
                "body": ([(1, 5)], [1, 6, 3, 8, 9]),
                "inferred": ([(1, 8)], [1, 4, 3, 7, 8]),
                "inferred-generic": ([(1, 8), (1, 9)], [1, 6, 3, 8, 9]),
                "argument": ([(1, 7), (2, 11)], [1, 4, 3, 6, 7]),
                "generic": ([(1, 7), (1, 8), (2, 12)], [1, 6, 3, 7, 8]),
                "static": ([], [1, 9, 3, 7, 8]),
                "initializers": ([(6, 12)], [6, 3, 7, 9, 10, 1, 8, 9, 10]),
            }
            caller = 4 if name == "provider-initializers" else 5
            reads = [(r[2], r[7]) for r in aliases if r[1] == caller]
            targets = [d[2] for d in decisions if d[1] == caller and d[6] == 0]
            if (reads, targets) != wanted[name.removeprefix("provider-")]:
                raise ValueError(f"{key}: wrong provider or initializer order")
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
                                       "reason 4", "reason 5", "reason 6", "reason 7", "reason 9")):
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

    # Lowering saves addresses before calls. Move a zero-argument
    # call past an address producer to exercise the crossing barrier
    # on verified IR without changing any source-level evaluation.
    def crossing(w, t, dest, objective, firmware, work):
        main = t.items[t.used[0] - 1]
        start = main.value_base
        call, address, use = (t.values[start + j] for j in (2, 3, 4))
        if (call.op, call.count, address.op, address.count, use.op) != (66, 0, 6, 0, 66):
            raise ValueError("unexpected address witness")
        t.values[start + 2] = address
        t.values[start + 3] = call
        t.operands[use.start] = 3
        if not ns["verifier"].check(w, t, [0] * t.used[2], [0] * t.used[2]):
            raise ValueError("invalid crossing input")
        result = original(w, t, dest, objective, firmware, work)
        if not any(work.rows[i].reason == 8 and work.rows[i].callee == call.payload
                   for i in range(work.counts[0])):
            raise ValueError("copied across a live address")
        tested.append(True)
        return result

    opt.inline_calls = crossing
    program = """idle: () -> none = return end idle
bump: (inout x: i32) -> none = inc x end bump
public main: () -> (code: i32) =
    mut n: i32 = zeroed
    idle()
    bump(n)
    code = n
end main
"""
    stream = io.BytesIO((65484).to_bytes(2, "big") + frame(host(program)))
    if ns["batch"]() or len(tested) != 2:
        raise ValueError("inlining crossing control failed")
